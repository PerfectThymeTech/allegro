"""Test-only recording admission. Reservation and release must not perform I/O."""

import asyncio
import secrets
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from caller_runtime.adapters.recording_store import RecordingStore, StoreError, Writer
from caller_runtime.domain.conversation import StartPermit, TestSlot
from caller_runtime.domain.recording import Recording, RecordingStart
from caller_runtime.metrics import RuntimeMetrics
from caller_runtime.observability import Telemetry
from caller_runtime.services.recording_media import LIMIT, RATE, WINDOW, Direction, Encoder


class Reservation(Protocol):
    def start(self) -> None: ...
    def offer(self, direction: Direction, pcm: bytes) -> None: ...
    def release(self, reason: str | None = None) -> None: ...


class Recorder(Protocol):
    def reserve(
        self, start: RecordingStart, *, metrics: RuntimeMetrics | None
    ) -> Reservation | None: ...


@dataclass(frozen=True, slots=True)
class Decision:
    reason: str
    reservation: Reservation | None = None
    recording_id: str | None = None

    def ready(self) -> dict[str, bool | str]:
        if self.recording_id is None:
            return {"active": False}
        return {"active": True, "id": self.recording_id}


@dataclass(frozen=True, slots=True)
class RecordingPolicy:
    enabled: bool = False
    environment: str | None = None
    origin: str | None = None
    recorder: Recorder | None = None

    def refusal(self) -> str | None:
        if self.enabled is not True:
            return "disabled"
        if self.environment != "int":
            return "environment"
        if self.origin != "test":
            return "origin"
        if self.recorder is None:
            return "capacity"
        return None

    def decide(
        self,
        permit: StartPermit,
        slot: TestSlot,
        revision_number: int,
        *,
        metrics: RuntimeMetrics | None = None,
    ) -> Decision | None:
        if not permit.recording_requested:
            return None
        reason = self.refusal()
        if reason is not None:
            return Decision(reason)
        request = permit.recording
        if (
            request is None
            or permit.mode != "speech"
            or slot.mode != "speech"
            or slot.actor_key != permit.actor_key
            or slot.request_id != permit.request_id
        ):
            return Decision("invalid_request")
        prefix = f"r_{request.run_id}_" if request.run_id else "t_"
        try:
            start = RecordingStart(
                id=prefix + secrets.token_hex(16),
                session_id=slot.session_id,
                owner_key=permit.actor_key,
                source=request.source,
                run_id=request.run_id,
                revision_id=slot.revision_id,
                revision_number=revision_number,
            )
            reservation = self.recorder.reserve(start, metrics=metrics) if self.recorder else None
        except Exception:
            return Decision("capacity")
        if reservation is None:
            return Decision("capacity")
        return Decision("accepted", reservation, start.id)


DISABLED = RecordingPolicy()


class RecordingPool:
    """Own the replica's encoding threads and reservations, including detached drains."""

    def __init__(
        self,
        endpoint: str,
        utc_now: Callable[[], datetime],
        clock: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self.endpoint, self.utc_now, self.clock = endpoint, utc_now, clock
        self._workers: set[_Capture] = set()
        self._store: RecordingStore | None = None
        self.executor = ThreadPoolExecutor(max_workers=5, thread_name_prefix="recording")

    def open(self, store: RecordingStore, telemetry: Telemetry) -> None:
        self._store, self.telemetry = store, telemetry

    def reserve(
        self, start: RecordingStart, *, metrics: RuntimeMetrics | None
    ) -> Reservation | None:
        if self._store is None or len(self._workers) >= 5:
            return None
        capture = _Capture(self, self._store, start, metrics)
        self._workers.add(capture)
        if metrics:
            with suppress(Exception):
                metrics.recording_workers(len(self._workers))
        return capture

    def discard(self, capture: _Capture) -> None:
        self._workers.discard(capture)
        if capture.metrics:
            with suppress(Exception):
                capture.metrics.recording_workers(len(self._workers))

    async def close(self) -> None:
        store, self._store = self._store, None
        workers = tuple(self._workers)
        for worker in workers:
            worker.release("drain")
        await asyncio.gather(*(w.task for w in workers if w.task), return_exceptions=True)
        self.executor.shutdown(wait=False, cancel_futures=True)
        if store:
            await store.close()


class _Capture:
    def __init__(
        self,
        pool: RecordingPool,
        store: RecordingStore,
        identity: RecordingStart,
        metrics: RuntimeMetrics | None,
    ) -> None:
        self.pool, self.store, self.identity, self.metrics = pool, store, identity, metrics
        self.task: asyncio.Task[None] | None = None
        self._frames: deque[tuple[int, Direction, bytes]] = deque()
        self._queued = self._size = self._count = 0
        self._wake = asyncio.Event()
        self._stop: int | None = None
        self._reason: str | None = None
        self._reaper: asyncio.TimerHandle | None = None

    def start(self) -> None:
        if self.task or self._stop is not None:
            return
        self._zero = self.pool.clock()
        item = Recording(**self.identity.model_dump(), started_at=self.pool.utc_now())
        self.task = asyncio.create_task(self._run(item))
        self._limit = asyncio.get_running_loop().call_later(600, self.release, "duration_limit")
        with suppress(Exception):
            self.pool.telemetry.event(
                "recording.started", "success", reason="accepted", fields={"recording_id": item.id}
            )
            if self.metrics:
                self.metrics.recording("started")

    def _elapsed(self) -> int:
        return (self.pool.clock() - self._zero) * RATE // 1_000_000_000

    def offer(self, direction: Direction, pcm: bytes) -> None:
        if self._stop is not None or self.task is None:
            return
        at = self._elapsed()
        if at >= LIMIT:
            self.release("duration_limit")
        elif len(self._frames) >= 512 or self._queued + len(pcm) > 256 * 1024:
            self.release("queue_full")
        else:
            self._frames.append((at, direction, pcm))
            self._queued += len(pcm)
            self._wake.set()

    def release(self, reason: str | None = None) -> None:
        if self._stop is not None:
            return
        if self.task is None:
            self._stop = 0
            self.pool.discard(self)
            return
        self._stop, self._reason = self._elapsed(), reason
        self._wake.set()
        self._reaper = asyncio.get_running_loop().call_later(15, self.task.cancel)

    async def _timed[T](self, operation: Awaitable[T]) -> T:
        start = time.monotonic()
        try:
            return await operation
        finally:
            if self.metrics:
                with suppress(Exception):
                    self.metrics.recording_store_duration(time.monotonic() - start)

    async def _write(self, writer: Writer, blocks: Iterator[bytes]) -> None:
        loop = asyncio.get_running_loop()
        while block := await loop.run_in_executor(self.pool.executor, next, blocks, None):
            await self._timed(writer.append(block))
            self._size += len(block)

    async def _run(self, item: Recording) -> None:
        encoder = Encoder()
        writer = None
        try:
            await self._wake.wait()
            if not self._frames:
                return
            writer = await self._timed(self.store.create(item))
            while not encoder.reason:
                if self._frames:
                    at, direction, pcm = self._frames.popleft()
                    self._queued -= len(pcm)
                    await self._write(writer, encoder.push(at, direction, pcm))
                    self._count += 1
                elif self._stop is not None:
                    break
                else:
                    self._wake.clear()
                    now = self._elapsed()
                    if now >= LIMIT:
                        self.release("duration_limit")
                        break
                    remaining = encoder.samples + WINDOW - now
                    if remaining <= 0:
                        await self._write(writer, encoder.advance(now))
                    else:
                        with suppress(TimeoutError):
                            async with asyncio.timeout(remaining / RATE):
                                await self._wake.wait()
            self.release(encoder.reason)
            assert self._stop is not None
            await self._write(writer, encoder.finish(self._stop, self._reason is None))
            self._reason = encoder.reason or self._reason
        except StoreError as error:
            self._reason = str(error)
        except asyncio.CancelledError:
            self._reason = "drain"
        except Exception:
            self._reason = "codec"
            if writer:
                with suppress(Exception):
                    await self._timed(writer.append(encoder.terminal(False)))
        finally:
            self._limit.cancel()
            if self._reaper:
                self._reaper.cancel()
            self._stop = encoder.samples
            self._frames.clear()
            self.pool.discard(self)
            action = "failed" if self._reason else "finished"
            with suppress(Exception):
                self.pool.telemetry.event(
                    f"recording.{action}",
                    "failure" if self._reason else "success",
                    reason=self._reason or ("complete" if self._count else "empty"),
                    fields={
                        "recording_id": item.id,
                        "duration_ms": encoder.samples // 24,
                        "size_bytes": self._size,
                        "frame_count": self._count,
                    },
                )
                if self.metrics:
                    self.metrics.recording(action)
