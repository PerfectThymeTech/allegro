"""Authorize a verified actor against this environment before reading any media index."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta

from management_app.adapters.recording_audit import RecordingAudit, Reservation
from management_app.adapters.recording_store import (
    WINDOW,
    BlobMissing,
    Location,
    Media,
    RecordingStore,
    ScopeMismatch,
    StoreTimeout,
    VersionConflict,
)
from management_app.metrics import ManagementMetrics
from management_app.models.recording import RECORDING, RUN, Action, Checkpoint, PendingDelete
from management_app.services.recording_playback import BIN_SAMPLES, RATE, Playback

STEP_MS = BIN_SAMPLES * 1000 // RATE
# So long after the end of a run, one of its recordings may still be on its way to the storage.
STORING = timedelta(seconds=60)


class InvalidRunRequest(ValueError):
    """An authorized but malformed request must not join the owner's operation."""


class RunGoesOn(Exception):
    """A deletion now would miss the recordings that are still to come."""


@dataclass(frozen=True, slots=True)
class Actor:
    key: str
    tester: bool
    editor: bool


@dataclass(slots=True)
class Grant:
    audit: Reservation
    media: Media | None


class Recordings:
    def __init__(
        self,
        store: RecordingStore,
        audit: RecordingAudit,
        environment: str,
        clock: Callable[[], datetime],
    ) -> None:
        self.store, self.audit, self.environment, self.clock = store, audit, environment, clock
        self.metrics: ManagementMetrics | None = None
        # Whether the run with these recordings goes on or ended after that time.
        self.goes_on: Callable[[str, datetime], Awaitable[bool]] | None = None
        self.playback = Playback(self._stream_saturation)

    async def read_window(self, media: Media, number: int) -> bytes:
        return await self.timed("store", self.store.read_window(media, number))

    async def peaks(self, media: Media, track: str, start_ms: int, stop_ms: int) -> list[int]:
        start = start_ms * (RATE // 1000)
        stop = min(media.samples, stop_ms * (RATE // 1000))
        if start >= stop:
            return []
        values: list[int] = []
        for number in range(start // WINDOW, (stop - 1) // WINDOW + 1):
            header = await self.timed("store", self.store.read_header(media, number))
            bins = await self.playback.window_peaks(header, media, number, track)
            offset = number * WINDOW
            first = max(0, start - offset) // BIN_SAMPLES
            end = (stop - offset + BIN_SAMPLES - 1) // BIN_SAMPLES
            values.extend(bins[first:end])
            del header
        return values

    def _stream_saturation(self, ratio: float) -> None:
        if self.metrics:
            with suppress(Exception):
                self.metrics.saturation("recording_streams", ratio)

    async def timed[T](self, dependency: str, operation: Awaitable[T]) -> T:
        start = time.monotonic()
        try:
            return await operation
        except BlobMissing, VersionConflict:
            raise
        except Exception:
            if self.metrics:
                with suppress(Exception):
                    self.metrics.dependency_failure(
                        "audit_store" if dependency == "audit" else "recording_store", "unavailable"
                    )
            raise
        finally:
            if self.metrics:
                with suppress(Exception):
                    self.metrics.recording_latency(dependency, time.monotonic() - start)

    def _member(self, item: Location, run_id: str) -> bool:
        return (
            item.environment == self.environment
            and item.source in {"quality_run", "simulated_caller"}
            and item.run_id == run_id
            and item.id.startswith(f"r_{run_id}_")
            and RECORDING.fullmatch(item.id) is not None
        )

    async def _owns_run(self, actor: Actor, target: str) -> bool:
        if not RUN.fullmatch(target):
            return False
        saved = await self.timed("audit", self.audit.run(target))
        if saved is not None:
            return saved.record.actor == actor.key
        first = await self.timed("store", self.store.first(target))
        return first is not None and self._member(first, target) and first.owner_key == actor.key

    async def authorize(
        self,
        actor: Actor,
        action: Action,
        target: str,
        *,
        valid_request: Callable[[], Awaitable[bool]] | None = None,
    ) -> Grant | None:
        if not (actor.tester or actor.editor):
            return None
        if action == "delete_run":
            if not await self._owns_run(actor, target):
                return None
            if valid_request and not await valid_request():
                raise InvalidRunRequest
            if self.goes_on and await self.goes_on(target, self.clock() - STORING):
                raise RunGoesOn
            audit = await self.timed(
                "audit", self.audit.reserve(action, target, actor.key, owner_run=True)
            )
            return Grant(audit, None)
        if not RECORDING.fullmatch(target):
            return None
        item = await self.timed("store", self.store.locate(target))
        if item is None or item.id != target or item.environment != self.environment:
            return None
        if item.source == "test_lab":
            if not (
                actor.tester
                and item.owner_key == actor.key
                and item.run_id is None
                and target.startswith("t_")
            ):
                return None
        elif not self._member(item, target[2:34]):
            return None
        elif action == "delete" and actor.key != item.owner_key:
            return None
        now = self.clock()
        if not timedelta(0) <= now - item.started_at < timedelta(days=30):
            return None
        try:
            media = await self.timed("store", self.store.open(item, now))
        except BlobMissing, VersionConflict:
            # Deletion or an append can invalidate the snapshot before finalization is known.
            return None
        if media.state not in {"complete", "incomplete", "failed"}:
            return None
        audit = await self.timed("audit", self.audit.reserve(action, target, actor.key))
        return Grant(audit, media)

    async def delete(self, grant: Grant) -> int:
        if grant.media is None:
            return 404
        try:
            removed = await self.timed("store", self.store.erase(grant.media.location))
        except VersionConflict:
            return 409
        return 204 if removed else 503

    async def _checkpoint(
        self, grant: Grant, progress: Checkpoint, *, removed: bool = False
    ) -> None:
        count = grant.audit.record.deleted_count or 0
        grant.audit = await self.timed(
            "audit",
            self.audit.complete(
                grant.audit,
                "pending",
                "pending",
                checkpoint=progress,
                deleted_count=count + int(removed),
            ),
        )

    async def _verify(self, item: Location, run_id: str, owner: str) -> None:
        if not self._member(item, run_id) or item.owner_key != owner:
            raise ScopeMismatch
        media = await self.timed("store", self.store.open(item, self.clock()))
        if media.state not in {"complete", "failed", "incomplete"}:
            raise VersionConflict

    async def delete_run(self, grant: Grant, deadline: float) -> int:
        run_id = grant.audit.record.run_id
        if not run_id:
            return 404
        owner = grant.audit.record.actor
        try:
            async with asyncio.timeout_at(deadline):
                for _ in range(256):
                    progress = grant.audit.record.checkpoint
                    if not progress or progress.phase == "done":
                        return 503
                    pending = progress.pending
                    if pending:
                        item = await self.timed("store", self.store.locate(pending.id, strict=True))
                        if item is not None:
                            if item.etag != pending.etag:
                                raise VersionConflict
                            await self._verify(item, run_id, owner)
                            # The resumed intent may come from another replica's stale read.
                            await self._checkpoint(grant, progress)
                    else:
                        page = await self.timed("store", self.store.page(run_id, progress.cursor))
                        if not page.items:
                            if progress.phase == "delete":
                                return 204
                            # Expiry or individual deletion can empty just the unverified tail.
                            await self._checkpoint(grant, Checkpoint(phase="delete"))
                            continue
                        cursor = page.cursor
                        item = page.items[0]
                        await self._verify(item, run_id, owner)
                        if progress.phase == "verify":
                            await self._checkpoint(
                                grant,
                                Checkpoint(phase="verify" if cursor else "delete", cursor=cursor),
                            )
                            continue
                        # Only a durable intent lets a retry count an already absent member.
                        await self._checkpoint(
                            grant,
                            Checkpoint(
                                phase="delete", pending=PendingDelete(id=item.id, etag=item.etag)
                            ),
                        )
                    if item is not None and not await self.timed("store", self.store.erase(item)):
                        return 202
                    await self._checkpoint(grant, Checkpoint(phase="delete"), removed=True)
        except ScopeMismatch:
            return 404
        except VersionConflict:
            return 409
        except TimeoutError, StoreTimeout:
            return 202
        return 202
