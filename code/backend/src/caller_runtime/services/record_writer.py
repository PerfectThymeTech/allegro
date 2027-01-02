"""Bounded, per-conversation ordered persistence outside admission and media processing."""

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable
from contextlib import suppress
from contextvars import Context
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from time import monotonic, monotonic_ns
from types import TracebackType
from typing import Concatenate, Literal, Self
from uuid import uuid4, uuid7

from caller_runtime.adapters.record_repository import (
    WRITE_BUDGET,
    AmbiguousCommit,
    LastCall,
    Model,
    RecordConflict,
    RecordExpired,
    RecordRepository,
    RecordUnavailable,
    StaleRecordRead,
)
from caller_runtime.adapters.text_history_repository import HistoryOrder
from caller_runtime.domain import latency
from caller_runtime.domain.conversation import TextOrder
from caller_runtime.domain.records import (
    EndReason,
    FailedTurn,
    Failure,
    Handover,
    Record,
    Revision,
    ToolCall,
    ToolOutcome,
    milliseconds,
)
from caller_runtime.domain.shared_history import Handover as Decision
from caller_runtime.observability import Telemetry, sanitize_correlation_id
from caller_runtime.services.admission import RecordSource

Kind = Literal["create", "running", "periodic", "waiting", "final", "sweep", "model"]
PERIOD = timedelta(seconds=10)
MAX_PENDING = 256


@dataclass(frozen=True, slots=True)
class Snapshot:
    key: str
    kind: Kind
    at: datetime
    expires: datetime
    observer: Observer | None = None
    delta: Record | None = None
    sequence: int = 0
    reason: EndReason | None = None
    failure: Failure | None = None
    queued_at: float = field(default_factory=monotonic, compare=False)
    model: Model | None = None


def _isolated[**P](
    operation: Callable[Concatenate[Observer, P], None],
) -> Callable[Concatenate[Observer, P], None]:
    def observe(self: Observer, /, *args: P.args, **kwargs: P.kwargs) -> None:
        if self.closed or self.discard:
            return
        try:
            operation(self, *args, **kwargs)
        except Exception:
            self.writer.observe("failed", self, deferred=True)
            self.writer.observe("dropped", self, deferred=True)
            self.discard = True
            self.writer.active.discard(self)

    return observe


class Observer:
    """Only metadata enters here. Frozen cumulative snapshots make coalescing lossless."""

    def __init__(
        self,
        writer: RecordWriter,
        record: Record,
        correlation_id: str | None,
        order: TextOrder | None = None,
    ) -> None:
        self.writer = writer
        self.correlation_id = sanitize_correlation_id(correlation_id)
        self.traceparent = ""
        if writer.telemetry:
            with suppress(Exception):
                self.traceparent = writer.telemetry.headers().get("traceparent", "")
        self.delta = record
        self._fact_changes: dict[str, bool] = {}
        self.nonce = order.nonce if order else uuid7().hex
        self.ordered = order is not None
        self.predecessors = order.predecessors if order else ()
        self.verify_history: Callable[[], Awaitable[HistoryOrder]] | None = None
        self.confirm_goodbye: Callable[[], Awaitable[HistoryOrder]] | None = None
        self.uncertain_goodbye = False
        self._saved: asyncio.Event | None = None
        self.verified = True
        self.late = False
        self.started_ns = monotonic_ns()
        self.sequence = 0
        self.evidence = record.started_at
        self.submitted_at = record.started_at
        self.previous = record
        self.acknowledged = 0
        self.unconfirmed_etag: str | None = None
        # Takes this turn and the time of its end, and only if summaries are on.
        self.summarize: Callable[[Observer, datetime], None] | None = None
        self._reply_at: datetime | None = None
        self._disconnect_at: datetime | None = None
        self.closed = self.discard = False

    @_isolated
    def replied(self) -> None:
        self._reply_at = self.writer.utc_now()
        self.writer.active.discard(self)

    @_isolated
    def disconnected(self, *, saving_goodbye: bool) -> None:
        self._disconnect_at = self._disconnect_at or self.writer.utc_now()
        if not saving_goodbye:
            self.waiting("lost_client")

    @_isolated
    def submit(
        self, kind: Kind, *, reason: EndReason | None = None, failure: Failure | None = None
    ) -> None:
        now = self.writer.utc_now()
        if failure == "lost_client" and self._disconnect_at:
            now = self._disconnect_at
        if self._reply_at and not failure and kind in ("waiting", "final"):
            now = self._reply_at
        # Freeze facts once per snapshot, not once per work/answer notification.
        if self._fact_changes:
            facts = self.delta.facts.model_copy(update=self._fact_changes)
            self.delta = self.delta.model_copy(update={"facts": facts})
            self._fact_changes.clear()
        self.sequence += 1
        self.writer.enqueue(
            Snapshot(
                self.delta.id,
                kind,
                now,
                self.evidence + timedelta(seconds=30),
                self,
                self.delta,
                self.sequence,
                reason,
                failure,
            )
        )
        if kind == "periodic":
            self.submitted_at = now
        if kind in ("waiting", "final"):
            self.closed = True
            self.writer.active.discard(self)
            if self.summarize and not self.discard:
                idle = self.delta.idle_seconds if kind == "waiting" else 0
                with suppress(Exception):
                    self.summarize(self, now + timedelta(seconds=idle))
            self.summarize = None

    def waiting(self, failure: Failure | None = None) -> None:
        self.submit("waiting", failure=failure)

    @_isolated
    def link(self, identifier: str) -> None:
        self.delta = self.delta.model_copy(update={"linked_id": identifier})

    @_isolated
    def restored(self, agent: str, community: str | None, *, linked: str | None = None) -> None:
        self.position(agent, community)
        if linked:
            self.link(linked)
            # Without an entry yet, it starts with the agent that goes on.
            self.previous = self.previous.model_copy(update={"entry_agent_id": agent})
        self.writer.active.add(self)
        self.submit("running")

    def end(self, reason: EndReason) -> None:
        self.submit("final", reason=reason)

    @_isolated
    def position(self, agent: str, community: str | None) -> None:
        if self.delta.current_agent_id == agent and self.delta.current_community_id == community:
            return
        self.delta = self.delta.model_copy(
            update={"current_agent_id": agent, "current_community_id": community}
        )

    @_isolated
    def facts(self, /, **values: bool) -> None:
        for key, value in values.items():
            if getattr(self.delta.facts, key) is value:
                self._fact_changes.pop(key, None)
            else:
                self._fact_changes[key] = value

    def offset(self) -> int:
        return milliseconds(self.delta.started_at, self.writer.utc_now())

    @_isolated
    def interrupt(self) -> None:
        self.delta = self.delta.add_interrupt(self.offset())

    @_isolated
    def timed(self, kind: latency.Kind, wait_ms: int, *, estimated: bool) -> None:
        self.delta = self.delta.add_latency(latency.Latency.of(kind, wait_ms, estimated=estimated))

    @_isolated
    def handover(self, row: Decision, *, application_forced: bool = False) -> None:
        self.delta = self.delta.add_handover(
            Handover(
                fromAgentId=row.source_agent_id,
                toAgentId=row.destination_agent_id,
                # Routing receives a pending destination, not a community visit.
                communityId=None if row.destination_role == "routing" else row.target_community_id,
                result=row.reason,
                path=row.path,
                offsetMs=self.offset(),
            )
        )
        if (
            not application_forced
            and row.reason == "applied"
            and row.source_role == "routing"
            and row.destination_role == "goodbye"
        ):
            self.facts(routed_goodbye=True)

    @_isolated
    def tool(self, tool_id: str, action: str, started: int, outcome: ToolOutcome) -> None:
        self.delta = self.delta.add_tool(
            ToolCall(
                toolId=tool_id,
                actionName=action,
                outcome=outcome,
                offsetMs=(started - self.started_ns) // 1_000_000,
                durationMs=(monotonic_ns() - started) // 1_000_000,
            )
        )
        self.facts(tool_timeout=outcome == "timeout")

    def answered(self, *, community: bool) -> None:
        if community:
            self.facts(tool_timeout=False, last_answer=True, community_answer=True)
        else:
            self.facts(tool_timeout=False, last_answer=False)

    def precedes(self, current: Record) -> bool:
        # Legacy turn ids are random UUIDs, not comparable to admission orders.
        if self.ordered and (current.ordered or current.turn_id in (self.predecessors or ())):
            return self.nonce < current.turn_id
        return (self.delta.started_at, self.nonce) < (current.turn_at, current.turn_id)

    def history_saved(self) -> None:
        self.verified = True
        self.verify_history = None
        if self._saved:
            self._saved.set()

    async def verify_order(self, deadline: float, *, rechecked: bool) -> bool:
        """Share one recheck with record visibility and wake immediately on conditional save."""
        if self.late or self.verified:
            return rechecked
        self._saved = asyncio.Event()
        verify, self.verify_history = self.verify_history, None
        while verify and not self.verified:
            try:
                async with asyncio.timeout_at(deadline - (0.25 if rechecked else 0.5)):
                    proof = await verify()
            except Exception:
                self.writer.observe("failed", self)
            else:
                self.late = proof.goodbye is not None and proof.goodbye < self.nonce
                # A later save can advance savedOrder but cannot replace the first goodbye.
                self.verified = (
                    self.verified or proof.current or self.nonce in (proof.saved, proof.goodbye)
                )
            if self.verified or self.late or rechecked:
                break
            with suppress(TimeoutError):
                async with asyncio.timeout_at(deadline - 0.5):
                    await self._saved.wait()
            if not self.verified:
                rechecked = True
        if not self.verified and not self.late:
            # The enclosing dispatch timeout is the only remaining deadline.
            await self._saved.wait()
        return rechecked


def _append(record: Record, delta: Record, before: Record, order: str | None) -> Record:
    """Apply only the increment since this turn's last acknowledged snapshot."""
    if delta is before and not delta.truncated and delta.first_community_id is None:
        return record
    shift = milliseconds(record.started_at, delta.started_at)
    counts = {
        "handover_count": record.handover_count + delta.handover_count - before.handover_count,
        "tool_call_count": record.tool_call_count + delta.tool_call_count - before.tool_call_count,
        "interrupt_count": record.interrupt_count + delta.interrupt_count - before.interrupt_count,
    }
    rows: list[Handover | ToolCall | int] = [
        *delta.handovers[len(before.handovers) :],
        *delta.tool_calls[len(before.tool_calls) :],
        *delta.interrupt_offsets_ms[len(before.interrupt_offsets_ms) :],
    ]
    for row in sorted(rows, key=lambda r: r if isinstance(r, int) else r.offset_ms):
        if isinstance(row, int):
            record = record.add_interrupt(shift + row)
        elif isinstance(row, Handover):
            record = record.add_handover(
                row.model_copy(update={"offset_ms": shift + row.offset_ms}), order=order
            )
        else:
            record = record.add_tool(row.model_copy(update={"offset_ms": shift + row.offset_ms}))
    if delta.latency and (turns := delta.latency.minus(before.latency)):
        record = record.add_latency(turns)
    if delta.first_community_id is not None and delta.first_community_offset_ms is not None:
        record = record.visit_community(
            delta.first_community_id, shift + delta.first_community_offset_ms, order=order
        )
    return record.model_copy(update={**counts, "truncated": record.truncated or delta.truncated})


def reconcile(current: Record, job: Snapshot) -> Record | None:
    """Return unchanged state for duplicates, None for work rejected by a restart."""
    turn, delta = job.observer, job.delta
    assert turn is not None and delta is not None
    same = current.turn_id == turn.nonce
    older = not same and turn.precedes(current)
    if turn.nonce in current.recent or (same and current.sequence >= job.sequence):
        return current
    if same and current.sequence != turn.acknowledged:
        # A response was lost and a later read cannot establish the committed delta.
        raise RecordUnavailable
    if current.end_reason == "goodbye":
        return current
    # A sweep or successor may have persisted this cutoff before the owner flushed.
    # Failed waiting snapshots have the same deadline as successful completions.
    cutoff = None
    if same and (current.running or current.end_reason == "runtime_restart"):
        cutoff = current.due_at
    elif older and current.prior_restart and current.prior_restart.turn_id == turn.nonce:
        cutoff = current.reopen_floor
    if cutoff is not None and job.at >= cutoff:
        return None
    if same and current.end_reason == "runtime_restart":
        # A delayed transition admitted before the sweep supersedes its projection.
        current = current.model_copy(
            update={
                "status": "active",
                "running": True,
                "ended_at": None,
                "length_seconds": None,
                "end_reason": None,
                "outcome": None,
            }
        )
    if job.kind == "periodic":
        if not same and cutoff is None:
            return current
        if current.periodic_at:
            spacing = job.at - current.periodic_at
            if (abs(spacing) if older else spacing) < PERIOD:
                return current
    if not same and not older and job.kind != "create":
        current = current.resume(
            delta.started_at,
            delta.revision,
            delta.idle_seconds,
            nonce=turn.nonce,
            ordered=turn.ordered,
        )
    if older:
        repaired = current.reconcile_reopen(
            delta.started_at,
            completed=job.at if job.kind == "waiting" else None,
            checkpoint=job.at if job.kind == "periodic" else None,
            idle_seconds=delta.idle_seconds,
            nonce=turn.nonce,
        )
        if job.kind == "periodic":
            if repaired is current:
                return current
            repaired = repaired.model_copy(
                update={"periodic_at": max(job.at, current.periodic_at or job.at)}
            )
        current = repaired
    updated = _append(current, delta, turn.previous, turn.nonce if turn.ordered else None)
    if delta.linked_id:
        updated = updated.model_copy(update={"linked_id": delta.linked_id})
    latest, earlier = (current, delta) if older else (delta, current)
    facts = latest.facts
    if earlier.facts.community_answer and not facts.community_answer:
        facts = facts.model_copy(update={"community_answer": True})
    if older:
        # Delayed evidence contributes metadata, not position or last-turn facts.
        updated = updated.use_revision(
            delta.revision, at=delta.started_at, nonce=turn.nonce, ordered=turn.ordered
        )
        if job.failure:
            updated = updated.add_failure(
                FailedTurn(offsetMs=milliseconds(current.started_at, job.at), code=job.failure)
            )
        updated = updated.model_copy(
            update={
                "current_agent_id": current.current_agent_id,
                "current_community_id": current.current_community_id,
                "facts": facts,
                "outcome": facts.outcome(current.end_reason) if current.end_reason else None,
            }
        )
    else:
        updated = updated.model_copy(
            update={
                "turn_at": max(delta.started_at, current.turn_at),
                "turn_id": turn.nonce,
                "ordered": turn.ordered,
                "sequence": job.sequence,
                "facts": facts,
                "current_agent_id": delta.current_agent_id,
                "current_community_id": delta.current_community_id,
            }
        )
        if job.kind == "waiting":
            updated = updated.wait(job.at, facts, failure=job.failure)
        elif job.reason is not None:
            updated = updated.finish(job.at, job.reason, facts)
        elif job.kind == "periodic":
            updated = updated.checkpoint(job.at).model_copy(update={"periodic_at": job.at})
    if job.kind in ("waiting", "final"):
        updated = updated.model_copy(update={"recent": (*current.recent[-15:], turn.nonce)})
    return updated


class RecordWriter:
    """Per replica: four workers, a bounded queue and a single attempt pacer."""

    def __init__(
        self,
        repository: RecordRepository | Callable[[], Awaitable[RecordRepository]],
        *,
        utc_now: Callable[[], datetime],
        telemetry: Telemetry | None = None,
    ) -> None:
        self._repository = repository
        self.utc_now = utc_now
        self.telemetry = telemetry
        self.counts: Counter[str] = Counter()
        self.active: set[Observer] = set()
        self._queue: list[Snapshot] = []
        self._busy: dict[str, Snapshot] = {}
        self._ready = asyncio.Event()
        self._empty = asyncio.Event()
        self._empty.set()
        self._pace_lock = asyncio.Lock()
        self._next_attempt = 0.0
        self._probe_at: datetime | None = None
        self._probe_wake: asyncio.TimerHandle | None = None
        self._probing = False
        self._workers: list[asyncio.Task[None]] = []
        self._pending_calls: dict[Model, LastCall] = {}
        self._cooldown: dict[Model, asyncio.TimerHandle] = {}

    async def load_call(self, model: Model) -> LastCall | None:
        return await (await self._store()).load_call(model)

    def record_call(self, model: Model, call: LastCall) -> None:
        if model in self._pending_calls:
            self._pending_calls[model] = max(call, self._pending_calls[model])
            return
        self._pending_calls[model] = call
        if model not in self._cooldown and f"model:{model}" not in self._busy:
            self._queue_call(model)

    def _queue_call(self, model: Model) -> None:
        timer = self._cooldown.pop(model, None)
        if timer and asyncio.get_running_loop().time() < timer.when():
            # Event loops can wake a timer up to one clock tick early.
            self._cooldown[model] = asyncio.get_running_loop().call_at(
                timer.when(), self._queue_call, model, context=Context()
            )
            return
        if model in self._pending_calls:
            now = self.utc_now()
            self.enqueue(Snapshot(f"model:{model}", "model", now, now + PERIOD, model=model))

    async def _write_call(self, model: Model, started: float) -> None:
        # A completion during I/O belongs to the next slot, even if this attempt fails.
        call = self._pending_calls[model]
        consumed = False

        async def attempt() -> None:
            nonlocal consumed
            await self._pace()
            consumed = True
            self._cooldown[model] = asyncio.get_running_loop().call_later(
                60, self._queue_call, model, context=Context()
            )

        try:
            if await (await self._store()).save_call(model, call, attempt):
                self._probe_at = None
                self.observe("written", None, started=started)
            consumed = True  # An already-current pair also needs no further dispatch.
        except RecordConflict:
            # The competing pair may be older. Recompare at the next eligible slot.
            consumed = False
        finally:
            if consumed and self._pending_calls[model] == call:
                del self._pending_calls[model]
            if model not in self._cooldown and model in self._pending_calls:
                self._queue_call(model)

    def observe(
        self,
        result: str,
        turn: Observer | None,
        *,
        started: float | None = None,
        deferred: bool = False,
        origin: str | None = None,
    ) -> None:
        self.counts[result] += 1
        telemetry = self.telemetry
        if not telemetry:
            return
        if telemetry.metrics:
            with suppress(Exception):
                telemetry.metrics.record(result, origin=origin)
        if result in ("missing", "late"):
            return
        elapsed = monotonic() - started if started is not None else 0.0
        correlation = turn.correlation_id if turn else None
        parent = turn.traceparent if turn else ""

        def emit() -> None:
            with suppress(Exception):
                telemetry.record_event(
                    "write", result, elapsed, correlation_id=correlation, traceparent=parent
                )

        if deferred:
            # Eviction happens on the caller's path. Do not log or retain its context here.
            with suppress(RuntimeError):
                asyncio.get_running_loop().call_soon(emit, context=Context())
        else:
            emit()

    def _saturation(self) -> None:
        if self.telemetry and self.telemetry.metrics:
            with suppress(Exception):
                self.telemetry.metrics.saturation("record_queue", len(self._queue) / MAX_PENDING)

    async def _store(self) -> RecordRepository:
        if not isinstance(self._repository, RecordRepository):
            self._repository = await self._repository()
        return self._repository

    async def __aenter__(self) -> Self:
        self.start()
        return self

    def start(self) -> None:
        self._workers = [asyncio.create_task(self._worker()) for _ in range(4)]
        self._timer = asyncio.create_task(self._timers())

    async def __aexit__(
        self, exc: type[BaseException] | None, value: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.close()

    async def close(self) -> None:
        self._timer.cancel()
        try:
            async with asyncio.timeout(10):
                await self.flush()
        except TimeoutError:
            for job in (*self._busy.values(), *self._queue):
                if not job.observer or not job.observer.discard:
                    self._discard(job, "dropped")
        finally:
            for worker in self._workers:
                worker.cancel()
            await asyncio.gather(self._timer, *self._workers, return_exceptions=True)
            if self._probe_wake:
                self._probe_wake.cancel()
            self._queue.clear()
            for timer in self._cooldown.values():
                timer.cancel()
            self._cooldown.clear()
            self._pending_calls.clear()
            self._saturation()
            self.active.clear()

    async def flush(self) -> None:
        await self._empty.wait()

    def begin(
        self,
        record: Record,
        *,
        new: bool,
        correlation_id: str | None = None,
        restoring: bool = False,
        order: TextOrder | None = None,
    ) -> Observer:
        turn = Observer(self, record, correlation_id, order)
        if not restoring:
            self.active.add(turn)
            turn.submit("create" if new else "running")
        return turn

    def admit(
        self,
        key: str,
        channel: Literal["voice", "text"],
        *,
        new: bool,
        source: RecordSource,
        agent: str,
        revision_id: str,
        number: int,
        idle: int,
        correlation_id: str | None = None,
        restoring: bool = False,
        order: TextOrder | None = None,
        voice: str | None = None,
    ) -> Observer | None:
        try:
            record = Record.start(
                id=key,
                at=self.utc_now(),
                channel=channel,
                origin=source.origin,
                run_id=source.run_id,
                item_id=source.item_id,
                entry_agent_id=agent,
                revision=Revision(id=revision_id, number=number),
                idle_seconds=idle,
                voice=voice,
            )
            return self.begin(
                record, new=new, correlation_id=correlation_id, restoring=restoring, order=order
            )
        except Exception:
            self.observe("dropped", None, deferred=True)
            return None

    def tick(self) -> None:
        now = self.utc_now()
        if self._probe_at and now >= self._probe_at:
            self._ready.set()
        for turn in tuple(self.active):
            if now >= turn.submitted_at + PERIOD:
                turn.submit("periodic")

    async def sweep(self) -> None:
        started = monotonic()
        try:
            async with asyncio.timeout(WRITE_BUDGET):
                keys = await (await self._store()).due()
            now = self.utc_now()
            for key in keys:
                if key not in self._busy and not any(j.key == key for j in self._queue):
                    self.enqueue(Snapshot(key, "sweep", now, now + timedelta(seconds=30)))
        except Exception:
            self.observe("failed", None, started=started)

    async def _timers(self) -> None:
        loop = asyncio.get_running_loop()
        due = loop.time() + 5
        while True:
            await asyncio.sleep(0.25)
            self.tick()
            if loop.time() >= due:
                due += 5
                await self.sweep()

    def _discard(
        self,
        job: Snapshot,
        reason: str,
        *,
        deferred: bool = False,
        origin: str | None = None,
        discard_turn: bool = False,
    ) -> None:
        # A rejected final may already have accounted for an in-flight create or resume.
        if job.kind != "periodic" and job.observer and job.observer.discard:
            return
        if job.model is not None:
            self._pending_calls.pop(job.model, None)
        self.observe(reason, job.observer, started=job.queued_at, deferred=deferred, origin=origin)
        if job.observer and (job.kind != "periodic" or discard_turn):
            job.observer.discard = True
            self.active.discard(job.observer)
            self._queue[:] = [j for j in self._queue if j.observer is not job.observer]
            self._saturation()
            if not self._queue and not self._busy:
                self._empty.set()

    def enqueue(self, job: Snapshot) -> None:
        if job.kind == "periodic":
            for index, old in enumerate(self._queue):
                if old.observer is job.observer and old.kind == "periodic":
                    self._queue[index] = Snapshot(
                        job.key,
                        job.kind,
                        job.at,
                        old.expires,
                        job.observer,
                        job.delta,
                        job.sequence,
                    )
                    return
        if len(self._queue) >= MAX_PENDING:
            victim = next((i for i, j in enumerate(self._queue) if j.kind == "periodic"), None)
            if victim is None or job.kind == "periodic":
                self._discard(job, "dropped", deferred=True)
                return
            self._discard(self._queue.pop(victim), "dropped", deferred=True)
        self._queue.append(job)
        self._saturation()
        if not self._workers:
            self._empty.clear()
            self._ready.set()
        elif self._empty.is_set():
            # Batch an idle queue's first wake so caller cleanup runs before serialization.
            self._empty.clear()
            asyncio.get_running_loop().call_later(0.001, self._ready.set, context=Context())
        elif self._busy:
            self._ready.set()

    def _take(self) -> Snapshot | None:
        # Rank the head for each id by the most urgent work behind it.
        heads: dict[str, int] = {}
        best: tuple[datetime, bool, int] | None = None
        for i, job in enumerate(self._queue):
            if job.key in self._busy:
                continue
            index = heads.setdefault(job.key, i)
            rank = (job.expires, job.kind not in ("final", "sweep"), index)
            if best is None or rank < best:
                best = rank
        return None if best is None else self._queue.pop(best[2])

    async def _pace(self) -> None:
        async with self._pace_lock:
            loop = asyncio.get_running_loop()
            delay = self._next_attempt - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            self._next_attempt = loop.time() + 0.101

    def _wake_probe(self) -> None:
        # Shutdown stops periodic checkpoints, but the queue still needs its recovery probe.
        loop = asyncio.get_running_loop()
        if self._probe_wake and loop.time() < self._probe_wake.when():
            self._probe_wake = loop.call_at(
                self._probe_wake.when(), self._wake_probe, context=Context()
            )
        elif self._probe_at is not None:
            self._probe_at = self.utc_now()
            self._ready.set()

    async def _worker(self) -> None:
        while True:
            await self._ready.wait()
            if self._probing or (self._probe_at and self.utc_now() < self._probe_at):
                self._ready.clear()
                continue
            job = self._take()
            if job is None:
                self._ready.clear()
                continue
            self._busy[job.key] = job
            self._saturation()
            probe = self._probe_at is not None
            try:
                now = self.utc_now()
                if now - job.at >= timedelta(seconds=20):
                    self._discard(job, "dropped")
                    continue
                if probe:
                    self._probing = True
                    self._probe_at = None
                async with asyncio.timeout(WRITE_BUDGET) as budget:
                    if job.model is not None:
                        await self._write_call(job.model, job.queued_at)
                    else:
                        await self._dispatch(job, budget)
            except RecordExpired:
                if job.observer:
                    self._discard(job, "missing", discard_turn=True)
            except AmbiguousCommit:
                self.observe("failed", job.observer, started=job.queued_at)
                self._discard(job, "dropped", discard_turn=True)
            except Exception as error:
                if (
                    isinstance(error, TimeoutError)
                    and job.observer
                    and job.observer._saved
                    and not job.observer.verified
                ):
                    self.counts["unresolved"] += 1
                    self._discard(job, "dropped")
                    continue
                self.observe("failed", job.observer, started=job.queued_at)
                if job.model is not None:
                    if job.model in self._cooldown:
                        self.observe("dropped", None, started=job.queued_at)
                else:
                    if job.observer and not job.observer.verified:
                        self.counts["unresolved"] += 1
                    self._discard(job, "dropped")
                if isinstance(error, (RecordUnavailable, TimeoutError)):
                    self._probe_at = self.utc_now() + timedelta(seconds=5)
                    if self._probe_wake:
                        self._probe_wake.cancel()
                    self._probe_wake = asyncio.get_running_loop().call_later(
                        5, self._wake_probe, context=Context()
                    )
            finally:
                if probe:
                    self._probing = False
                del self._busy[job.key]
                self._ready.set()
                if not self._queue and not self._busy:
                    self._empty.set()

    async def _dispatch(self, job: Snapshot, budget: asyncio.Timeout) -> None:
        store = await self._store()
        deadline = budget.when()
        assert deadline is not None
        mutation = uuid4().hex
        attempts = 0
        rechecked = False
        rejected_etag = None
        turn = job.observer
        # Text after a call has no entry before its first message. If it has one that this replica
        # can't see yet, the store refuses the second, and the turn continues the first.
        unseen = bool(
            turn
            and not turn.acknowledged
            and job.delta
            and job.delta.linked_id
            and job.delta.channels == ("text",)
        )

        def unresolved() -> None:
            self.counts["unresolved"] += 1
            self._discard(job, "dropped")

        async def wait_for_visibility() -> None:
            # Reserve the last half-second for the re-read and paced write.
            await asyncio.sleep(max(0, deadline - asyncio.get_running_loop().time() - 0.5))

        async def pace() -> None:
            nonlocal attempts
            if attempts >= (1 if rechecked else 2):
                raise RecordConflict
            await self._pace()
            if attempts:
                self.counts["retry"] += 1
            attempts += 1

        for _ in range(2):
            previous = None
            starts = False
            if job.kind == "create":
                assert job.delta is not None
                current = job.delta
            else:
                previous = await store.load(job.key, deadline=deadline)
                if rejected_etag and (previous is None or previous.etag == rejected_etag):
                    raise RecordConflict
                starts = unseen and previous is None
                if previous is None and not starts:
                    if turn is None:
                        return
                    # Another replica's session may lag the create. A second miss
                    # still isn't evidence of expiry and never authorizes a create.
                    await wait_for_visibility()
                    rechecked = True
                    previous = await store.load(job.key, deadline=deadline)
                    if previous is None:
                        # No I/O remains. Use just one timer for the deadline so a coarse
                        # clock cannot classify this known double miss as a store timeout.
                        budget.reschedule(None)
                        await asyncio.sleep(max(0, deadline - asyncio.get_running_loop().time()))
                        unresolved()
                        return
                if previous is None:
                    assert turn is not None
                    current = turn.previous
                else:
                    current = previous.record
                    if turn and turn.unconfirmed_etag and previous.etag != turn.unconfirmed_etag:
                        raise AmbiguousCommit
            if turn and job.delta:
                if current.end_reason != "goodbye" and not turn.verified:
                    rechecked = await turn.verify_order(deadline, rechecked=rechecked)
                if turn.late or current.end_reason == "goodbye":
                    if turn.late or (turn.nonce != current.turn_id and not turn.precedes(current)):
                        self._discard(job, "late", origin=current.origin)
                    elif turn.nonce not in current.recent:
                        unresolved()
                    return
                if job.reason == "goodbye" and turn.uncertain_goodbye:
                    if turn.confirm_goodbye:
                        try:
                            async with asyncio.timeout_at(deadline - (0.25 if rechecked else 0.5)):
                                proof = await turn.confirm_goodbye()
                        except Exception:
                            self.observe("failed", turn, started=job.queued_at)
                        else:
                            # A later chat save may advance savedOrder, but never goodbyeOrder.
                            if proof.goodbye == turn.nonce:
                                turn.uncertain_goodbye = False
                            elif proof.goodbye and proof.goodbye < turn.nonce:
                                self._discard(job, "late", origin=current.origin)
                                return
                    if turn.uncertain_goodbye:
                        if rechecked or attempts or not turn.confirm_goodbye:
                            unresolved()
                            return
                        await wait_for_visibility()
                        rechecked = True
                        continue
                if job.reason == "goodbye" and (
                    turn.predecessors is None or not set(turn.predecessors).issubset(current.recent)
                ):
                    # A running snapshot isn't completion. Re-read only once, under this dispatch.
                    if rechecked or attempts or turn.predecessors is None:
                        unresolved()
                        return
                    await wait_for_visibility()
                    rechecked = True
                    continue
            result = current.effective(self.utc_now()) if turn is None else reconcile(current, job)
            if result is None:
                self._discard(job, "dropped", discard_turn=True)
                return
            if result == current:
                return
            prior_ambiguity = turn.unconfirmed_etag if turn else None
            try:
                if current.status == "active" and result.reopen_count > current.reopen_count:
                    # Admission beat the sweep. Commit the old interval first, then
                    # resume against its ETag under the same deadline and retry limit.
                    previous = await store.save(
                        current.effective(result.turn_at),
                        previous=previous,
                        mutation_id=uuid4().hex,
                        deadline=deadline,
                        before_attempt=pace,
                    )
                    self.observe("written", turn, started=job.queued_at)
                    self.counts["sweep"] += 1
                    rechecked = rechecked or attempts > 1
                    attempts = 0
                # A timed-out checkpoint may have committed. A later cumulative delta can
                # safely replace only the same base ETag until the outcome is established.
                if job.kind == "periodic" and turn and previous:
                    turn.unconfirmed_etag = previous.etag
                await store.save(
                    result,
                    previous=previous,
                    mutation_id=mutation,
                    deadline=deadline,
                    before_attempt=pace,
                )
            except RecordConflict as conflict:
                if starts:
                    unseen, attempts = False, 0
                    continue
                if job.kind == "periodic" and turn:
                    turn.unconfirmed_etag = prior_ambiguity
                if rechecked or attempts >= 2 or job.kind == "create":
                    raise
                if isinstance(conflict, StaleRecordRead) and previous:
                    rejected_etag = previous.etag
                    await wait_for_visibility()
                continue
            self._probe_at = None
            self.observe("written", turn, started=job.queued_at)
            self.counts[job.kind] += 1
            if turn and job.delta:
                turn.unconfirmed_etag = None
                turn.previous = job.delta
                turn.acknowledged = job.sequence
                turn.evidence = job.at
            return
        raise RecordConflict
