"""Reservation, fencing and attempt accounting for the one active test per manager.

`TestAdmissionService` is the only writer of the authority document (strong single partition,
ETag-conditioned). It admits a start permit once, tracks the epoch and generation of each slot, and
records every external attempt before it is dispatched and its settlement afterwards, so cleanup can
prove nothing was left running. Failures raise `AdmissionError` with an internal code; callers map
it to a public code and never see storage detail. There is no force-clear: a slot is released with
verified cleanup evidence, or by the sweep (`recovery.py`) once it was fenced 20 s ago or its
owner's heartbeat is 20 s old. Every write by an owner that holds a slot refreshes its heartbeat.
"""

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import suppress
from contextvars import Context, ContextVar, copy_context
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal, Protocol, Self, TypeVar
from uuid import uuid4

from pydantic import model_validator

from caller_runtime.adapters.admission_repository import (
    OWNER_RETENTION,
    OWNER_STALE,
    AuthorityConflict,
    AuthoritySnapshot,
    AuthorityUnavailable,
    TestAdmissionRepository,
    UnansweredCause,
)
from caller_runtime.adapters.workload_identity import IdentityUnavailable
from caller_runtime.domain.configuration import RevisionCache, RevisionSnapshot, encoded
from caller_runtime.domain.conversation import (
    MAX_WORK_SECONDS,
    UNCONFIRMED_PREFIX,
    AttemptIntent,
    CleanupEvidence,
    ClosingReason,
    ClosureReceipt,
    Identifier,
    Metadata,
    Mode,
    ResourceKind,
    StartPermit,
    TestAuthority,
    TestSlot,
    WorkBudget,
    cleanup_kind,
    closing_deadline,
    utc,
)
from caller_runtime.domain.records import Origin, validate_linkage
from caller_runtime.recovery import Released, candidates, release
from caller_runtime.services.cleanup import CleanupReceiptVerifier

OperationResult = TypeVar("OperationResult")
# The contract allows media rechecks at most every second; frames arrive every 20 ms.
MEDIA_RECHECK_SECONDS = 0.5
# Output waits this long for a new read, then it goes out on the last confirmed state.
MEDIA_WAIT_SECONDS = 0.1
# The watcher rechecks once per second; one check (read plus workload identity) shares this.
WATCH_CHECK_SECONDS = 0.9
# A running call ends after this time without a successful check. It stays far below the 20 s after
# which another replica takes over the slots of a silent one.
UNCONFIRMED_SECONDS = 5.0
REPEAT_PAUSE_SECONDS = 0.25
# All calls write one record, and a write that loses to another one is tried again. A call that
# ends writes twice, so with five calls the others can win eight times first: nine tries are
# needed, and one is spare. The deadline of each operation still limits the time.
AUTHORITY_ATTEMPTS = 10


class AdmissionError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SettlementObserver(Protocol):
    def record(
        self, intent: AttemptIntent, settlement_ref: str, *, closure: ClosureReceipt | None = None
    ) -> None: ...


class RecordSource(Metadata):
    """Trusted admission metadata: only the signed permit can name an origin, never the caller."""

    origin: Origin
    run_id: Identifier | None = None
    item_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        validate_linkage(self.origin, self.run_id, self.item_id)
        return self

    @classmethod
    def of(cls, permit: StartPermit) -> Self:
        return cls(origin=permit.origin or CONSOLE_TEST.origin)


CONSOLE_TEST: Final = RecordSource(origin="console_test")


@dataclass(frozen=True, slots=True)
class _State:
    """A confirmed state: `begun` is the place of its read or write in the order of all of them."""

    snapshot: AuthoritySnapshot
    begun: int
    at: float


@dataclass(slots=True)
class _Lost:
    """A write without an answer, and the slots that it was to leave (None: removed)."""

    ended: int
    changed: dict[str, TestSlot | None]


class _Reading:
    """One read that the checks of several calls wait for."""

    def __init__(self, began: float) -> None:
        self.began = began
        self.state: _State | None = None
        # The calls that wait for it, each with its own trace.
        self.sessions: dict[str, Context] = {}
        self.task: asyncio.Task[None]


# Writes how a disturbance ended: the reason, the last cause and the seconds it lasted.
CheckEnd = Literal["recovered", "stopped", "unavailable"]
CheckReport = Callable[[CheckEnd, UnansweredCause, float], None]


class _Repeat:
    """The repeated check of one running call, which all its parts share."""

    def __init__(
        self, began: float, cause: UnansweredCause, report: CheckReport | None, context: Context
    ) -> None:
        self.began, self.cause = began, cause
        # Another call may end the repeat, so the report keeps the trace of its own call.
        self.report, self.context = report, context.copy()
        self.over = asyncio.Event()
        self.state: _State | None = None
        self.error: Exception | None = None
        self.task: asyncio.Task[None]


class _Watcher:
    """The once-per-second check of a call, which also verifies the identity."""

    def __init__(self, observed: Callable[[TestSlot], Awaitable[None]]) -> None:
        self.observed = observed
        self.repeated = asyncio.Event()


# The open work of the text conversation that this task belongs to.
_OPEN_WORK: ContextVar[asyncio.Future[Exception] | None] = ContextVar("open_work", default=None)


async def _first_of(*events: asyncio.Event, within: float | None = None) -> None:
    waiting = {asyncio.create_task(event.wait()) for event in events}
    try:
        await asyncio.wait(waiting, timeout=within, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in waiting:
            task.cancel()


class TestAdmissionService:
    __test__ = False

    def __init__(
        self,
        *,
        repository: TestAdmissionRepository,
        configuration: RevisionCache,
        owner_id: str,
        utc_now: Callable[[], datetime],
        monotonic: Callable[[], float] = time.monotonic,
        max_clock_skew_seconds: float,
        cleanup_verifier: CleanupReceiptVerifier | None = None,
        settlement_observer: SettlementObserver | None = None,
        check_report: Callable[[str], CheckReport | None] | None = None,
    ) -> None:
        if (
            repository is None
            or configuration is None
            or not owner_id
            or len(owner_id) > 128
            or type(max_clock_skew_seconds) not in (int, float)
            or not math.isfinite(max_clock_skew_seconds)
            or not 0 <= max_clock_skew_seconds <= 1
        ):
            raise ValueError("explicit_test_admission_ports_required")
        self.repository, self.configuration, self.owner_id = repository, configuration, owner_id
        self._utc_now, self._monotonic, self._skew = utc_now, monotonic, max_clock_skew_seconds
        self._last_clock: tuple[datetime, float] | None = None
        self._locks: dict[str, asyncio.Lock] = {}
        self._terminal: dict[str, asyncio.Event] = {}
        # When each session of this owner ended locally, for the sweep (feature 008, R7).
        self._ended: dict[str, datetime] = {}
        # Sessions in `closing` whose goodbye may still use the text model (feature 008, R9).
        self._goodbye: set[str] = set()
        self._startup: dict[str, datetime] = {}
        self._pins: dict[str, RevisionSnapshot] = {}
        self._cleanup_verifier = cleanup_verifier
        self._settlement_observer = settlement_observer
        # Asked when a disturbance of this call begins, because the call may be gone at its end.
        self._check_report = check_report
        self._dispatched: dict[tuple[str, ResourceKind], str] = {}
        # Settlements of attempts that were never sent; a cancel of their caller spares them.
        self._unsent: set[asyncio.Task[None]] = set()
        # The order in which reads and own writes begin and end.
        self._order = 0
        # Own writes: how often one began or ended, how many are under way, the newest confirmed
        # one with the end of the last one, and those without an answer.
        self._writes = self._under_way = 0
        self._written: _State | None = None
        self._written_at = 0
        self._lost: dict[int, _Lost] = {}
        # The last confirmed state, and a read that began during an own write.
        self._kept: _State | None = None
        self._during: _State | None = None
        self._reading: _Reading | None = None
        # Running calls: since when (in the order above) and with which epoch.
        self._running: dict[str, tuple[int, int]] = {}
        self._confirmed_at: dict[str, float] = {}
        self._repeats: dict[str, _Repeat] = {}
        self._watchers: dict[str, _Watcher] = {}
        self._open_work: dict[str, asyncio.Future[Exception]] = {}
        # Why a call may never go on: given up, or its slot is released, fenced or taken over.
        self._over: dict[str, str] = {}

    async def _replace(
        self, current: AuthoritySnapshot, candidate: TestAuthority, *, deadline: float
    ) -> AuthoritySnapshot:
        begun, at = self._next(), self._monotonic()
        self._writes += 1
        self._under_way += 1
        self._during = None
        sent = self._heartbeat(current, candidate)
        try:
            written = await self.repository.replace(
                current, sent, deadline=deadline, writer=self.owner_id
            )
        except BaseException as error:
            changed = {} if isinstance(error, AuthorityConflict) else self._changed(current, sent)
            self._lost[begun] = _Lost(self._next(), changed)
            raise
        else:
            self._keep_written(_State(written, begun, at))
            return written
        finally:
            self._writes += 1
            self._under_way -= 1
            self._during = None

    def _next(self) -> int:
        self._order += 1
        return self._order

    @staticmethod
    def _changed(current: AuthoritySnapshot, sent: TestAuthority) -> dict[str, TestSlot | None]:
        before = {slot.session_id: slot for slot in current.authority.slots}
        after = {slot.session_id: slot for slot in sent.slots}
        return {
            session_id: after.get(session_id)
            for session_id in before.keys() | after.keys()
            if before.get(session_id) != after.get(session_id)
        }

    async def _read(self, *, deadline: float) -> _State:
        """Read the store and remember what the answer says about the calls of this runtime."""
        begun, at, writes = self._next(), self._monotonic(), self._writes
        state = _State(await self.repository.read(deadline=deadline), begun, at)
        confirmed = [place for place, lost in self._lost.items() if lost.ended < begun]
        places = []
        for place in confirmed:
            changed = self._lost.pop(place).changed
            if changed and all(state.snapshot.slot(key) == slot for key, slot in changed.items()):
                places.append(place)
        if places:
            # This read confirms a write whose answer was lost and takes its place.
            self._keep_written(_State(state.snapshot, max(places), at))
        if writes == self._writes:
            if self._under_way:
                self._during = state
            else:
                self._keep(state, since=begun)
        for session_id, (since, epoch) in tuple(self._running.items()):
            if begun < since or session_id in self._over:
                continue
            slot = state.snapshot.slot(session_id)
            if slot is None or slot.owner_id != self.owner_id or slot.owner_epoch != epoch:
                self._end(session_id, "stale_owner")
            elif slot.terminal_fence:
                self._end(session_id, "terminal")
        return state

    def _keep_written(self, state: _State) -> None:
        self._written_at = self._next()
        if self._written is None or state.begun > self._written.begun:
            self._written = state
        self._keep(state, since=self._written_at)

    def _keep(self, state: _State, *, since: int) -> None:
        if self._kept is None or state.begun > self._kept.begun:
            self._kept = state
        for session_id in self._locks.keys() - self._running.keys():
            slot = state.snapshot.slot(session_id)
            if slot is not None and slot.owner_id == self.owner_id and slot.ready_at is not None:
                self._running[session_id] = since, slot.owner_epoch

    def _fresh(self) -> _State | None:
        """A state that the store confirmed so recently that no new read is needed."""
        state = self._during if self._under_way else None if self._lost else self._kept
        if state is None or not 0 <= self._monotonic() - state.at < MEDIA_RECHECK_SECONDS:
            return None
        return state

    def _slot(self, state: _State, session_id: str, epoch: int) -> TestSlot:
        """This call's slot, with the values of an own write that ended since the read began."""
        self._require_allowed(session_id)
        if self._written is not None and state.begun < self._written_at:
            state = self._written
        return self._owned(state.snapshot, session_id, self.owner_id, epoch)

    def _require_allowed(self, session_id: str) -> None:
        """Refuse what this runtime knows without the store: the call is over or stopped."""
        if session_id in self._over:
            raise AdmissionError(self._over[session_id])
        terminal = self._terminal.get(session_id)
        if terminal is not None and terminal.is_set():
            raise AdmissionError("terminal")

    def _end(self, session_id: str, code: str) -> None:
        self._over[session_id] = code
        self._finish(session_id, AdmissionError(code))

    def _finish(
        self, session_id: str, error: Exception | None = None, state: _State | None = None
    ) -> None:
        """End the repeat of this call; with an error, the call ends too."""
        repeat = self._repeats.pop(session_id, None)
        if repeat is None:
            return
        repeat.error, repeat.state = error, state
        repeat.over.set()
        if repeat.task is not asyncio.current_task():
            repeat.task.cancel()
        if repeat.report is not None:
            reason: CheckEnd = "recovered"
            if error is not None:
                reason = "unavailable" if self.given_up(session_id) else "stopped"
            lasted = max(0.0, asyncio.get_running_loop().time() - repeat.began)
            # The log must never decide whether a call goes on.
            with suppress(Exception):
                repeat.context.run(repeat.report, reason, repeat.cause, lasted)
        open_work = self._open_work.get(session_id)
        if error is not None and open_work is not None and not open_work.done():
            open_work.set_result(error)

    def _stop(self, session_id: str) -> None:
        """Mark the call as stopped, which also ends the repeat and the open work at once."""
        terminal = self._terminal.get(session_id)
        if terminal is None:
            return
        terminal.set()
        self._ended_now(session_id)
        if _OPEN_WORK.get() is not None and _OPEN_WORK.get() is self._open_work.get(session_id):
            # The work itself ends the call, so it goes on to its own end and keeps its reason.
            self._open_work.pop(session_id)
        self._finish(session_id, AdmissionError("terminal"))

    def given_up(self, session_id: str) -> bool:
        """Whether the call ends because no check succeeded for `UNCONFIRMED_SECONDS`."""
        return self._over.get(session_id) == "authority_unavailable"

    async def while_allowed(
        self, session_id: str, work: Coroutine[Any, Any, OperationResult]
    ) -> OperationResult:
        """Run `work`, but cancel it once a repeated check finds that the call may not go on."""
        ended: asyncio.Future[Exception] = asyncio.get_running_loop().create_future()
        self._open_work[session_id] = ended
        context = copy_context()
        context.run(_OPEN_WORK.set, ended)
        task = asyncio.create_task(work, context=context)
        try:
            waiting: set[asyncio.Future[Any]] = {task, ended}
            await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        finally:
            if self._open_work.get(session_id) is ended:
                self._open_work.pop(session_id)
            cancelled = not task.done()
            if cancelled:
                task.cancel()
                await asyncio.wait({task})
        if ended.done() and (cancelled or task.cancelled()):
            raise ended.result()
        return task.result()

    def _join(self, session_id: str) -> _Reading:
        """Wait for the shared read with the other calls, or begin it."""
        reading = self._reading
        if reading is None:
            reading = self._reading = _Reading(asyncio.get_running_loop().time())
            reading.task = asyncio.create_task(self._shared_read(reading))
        reading.sessions.setdefault(session_id, copy_context())
        return reading

    async def _shared_read(self, reading: _Reading) -> None:
        cause: UnansweredCause | None = None
        try:
            reading.state = await self._read(deadline=reading.began + WATCH_CHECK_SECONDS)
        except AuthorityUnavailable as error:
            cause = error.cause
        finally:
            self._reading = None
        for session_id, context in reading.sessions.items():
            if cause is not None:
                self._unanswered(session_id, reading.began, cause, context)
            elif reading.state is not None and session_id not in self._watchers:
                self._confirmed(session_id, reading.state)

    def _confirmed(self, session_id: str, state: _State) -> None:
        """A whole check of this call succeeded."""
        self._confirmed_at[session_id] = asyncio.get_running_loop().time()
        self._finish(session_id, state=state)

    def _unanswered(
        self, session_id: str, began: float, cause: UnansweredCause, context: Context
    ) -> None:
        """A check of this call was slow or failed: repeat it, unless the call is over."""
        try:
            self._require_allowed(session_id)
        except AdmissionError:
            return
        if session_id not in self._running or began < self._confirmed_at.get(session_id, began):
            return
        repeat = self._repeats.get(session_id)
        if repeat is not None:
            repeat.cause = cause
            return
        report = self._check_report(session_id) if self._check_report is not None else None
        repeat = self._repeats[session_id] = _Repeat(began, cause, report, context)
        repeat.task = asyncio.create_task(self._repeated(session_id, repeat), context=context)
        watcher = self._watchers.get(session_id)
        if watcher is not None:
            watcher.repeated.set()

    async def _repeated(self, session_id: str, repeat: _Repeat) -> None:
        loop = asyncio.get_running_loop()
        limit, following = repeat.began + UNCONFIRMED_SECONDS, loop.time() + REPEAT_PAUSE_SECONDS
        epoch = self._running[session_id][1]
        try:
            while loop.time() < limit:
                # A stop and the end of the time count without the store.
                end = loop.time() + self._remaining(session_id, epoch)
                if loop.time() < following:
                    await asyncio.sleep(max(0.0, min(following, limit, end) - loop.time()))
                    continue
                own = loop.time() + WATCH_CHECK_SECONDS
                try:
                    state = await self._check(session_id, epoch, until=min(own, limit, end))
                except AuthorityUnavailable as error:
                    if loop.time() < min(limit, end) or own <= min(limit, end):
                        repeat.cause = error.cause
                    following = loop.time() + REPEAT_PAUSE_SECONDS
                else:
                    self._confirmed(session_id, state)
                    return
            self._end(session_id, "authority_unavailable")
        except Exception as error:
            self._finish(session_id, error)

    def _remaining(self, session_id: str, epoch: int) -> float:
        """Seconds until the call's time is over; raises once it is over or the call stopped."""
        if self._kept is None:
            return math.inf
        slot, now = self._slot(self._kept, session_id, epoch), self._now()
        self._business(slot, now, None, media=True)
        return max(0.001, (self._ends_at(slot) - now).total_seconds() - self._skew)

    async def _check(self, session_id: str, epoch: int, *, until: float) -> _State:
        """One whole check: the store, the local limits and, where it is watched, the identity."""
        state = await self._read(deadline=until)
        slot = self._slot(state, session_id, epoch)
        self._business(
            slot, self._checked_now(state.snapshot), None, media=slot.ready_at is not None
        )
        watcher = self._watchers.get(session_id)
        if watcher is not None:
            try:
                async with asyncio.timeout_at(until):
                    await watcher.observed(slot)
            except TimeoutError, IdentityUnavailable:
                raise AuthorityUnavailable("sign_in_unavailable") from None
        return state

    def _heartbeat(self, current: AuthoritySnapshot, candidate: TestAuthority) -> TestAuthority:
        """Refresh this owner's heartbeat while it holds a slot, and prune the others."""
        high = candidate.utc_high_water
        holders = current.slot_owner_ids
        owners = {
            owner: seen
            for owner, seen in candidate.owners.items()
            if owner != self.owner_id
            and seen >= high - OWNER_RETENTION
            and (owner in holders or seen >= high - OWNER_STALE)
        }
        if any(slot.owner_id == self.owner_id for slot in candidate.slots):
            owners[self.owner_id] = high
        if owners == candidate.owners:
            return candidate
        return candidate.model_copy(update={"owners": owners})

    def _now(self) -> datetime:
        try:
            now, tick = utc(self._utc_now()), self._monotonic()
            if not math.isfinite(tick):
                raise ValueError("invalid_clock")
            if self._last_clock is not None:
                previous, prior_tick = self._last_clock
                elapsed = (now - previous).total_seconds()
                if (
                    elapsed < 0
                    or tick < prior_tick
                    or abs(elapsed - (tick - prior_tick)) > self._skew
                ):
                    raise ValueError("untrusted_clock")
            self._last_clock = (now, tick)
            return now
        except ValueError, TypeError, AttributeError, OverflowError:
            raise AdmissionError("clock_unavailable") from None

    def _deadline(
        self, boundary: datetime | None = None, *, expired_code: str = "admission_deadline_exceeded"
    ) -> float:
        now = self._now()
        remaining = (
            10.0
            if boundary is None
            else min(10.0, (utc(boundary) - now).total_seconds() - self._skew)
        )
        if remaining <= 0:
            raise AdmissionError(expired_code)
        return asyncio.get_running_loop().time() + remaining

    def _checked_now(self, current: AuthoritySnapshot) -> datetime:
        now = self._now()
        if current.high_water > now + timedelta(seconds=self._skew):
            raise AdmissionError("clock_unavailable")
        return now

    def _candidate(
        self, current: AuthoritySnapshot, authority: TestAuthority | None = None
    ) -> tuple[TestAuthority, datetime]:
        now = self._checked_now(current)
        # The view owns its mutable collections. Validate the complete document
        # once in the repository, after the slot change and heartbeat are applied.
        authority = authority if authority is not None else current.authority
        if now > current.high_water:
            authority = authority.model_copy(update={"utc_high_water": now})
        return authority, now

    @staticmethod
    def _owned_authority(
        authority: TestAuthority, session_id: str, owner_id: str, epoch: int
    ) -> TestSlot:
        for slot in authority.slots:
            if slot.session_id == session_id:
                if slot.owner_id != owner_id or slot.owner_epoch != epoch:
                    break
                return slot
        raise AdmissionError("stale_owner")

    @staticmethod
    def _owned(current: AuthoritySnapshot, session_id: str, owner_id: str, epoch: int) -> TestSlot:
        slot = current.slot(session_id)
        if slot is not None and slot.owner_id == owner_id and slot.owner_epoch == epoch:
            return slot
        raise AdmissionError("stale_owner")

    def _track(self, slot: TestSlot, revision: RevisionSnapshot) -> TestSlot:
        if (
            slot.revision_id != revision.revision_id
            or slot.graph_hash != revision.graph_hash
            or slot.policy_hash != revision.policy_hash
        ):
            raise AdmissionError("authority_unavailable")
        self._locks.setdefault(slot.session_id, asyncio.Lock())
        self._terminal.setdefault(slot.session_id, asyncio.Event())
        self._startup[slot.session_id] = slot.admission_deadline_utc
        self._pins[slot.session_id] = revision
        return slot

    def snapshot_for(self, slot: TestSlot) -> RevisionSnapshot:
        revision = self._pins.get(slot.session_id)
        if (
            revision is None
            or slot.owner_id != self.owner_id
            or slot.session_id not in self._startup
            or self._terminal[slot.session_id].is_set()
            or slot.revision_id != revision.revision_id
            or slot.graph_hash != revision.graph_hash
            or slot.policy_hash != revision.policy_hash
        ):
            raise AdmissionError("stale_owner")
        return revision

    def _prune(self, authority: TestAuthority) -> None:
        present = {slot.session_id for slot in authority.slots}
        for session_id in tuple(self._startup):
            if session_id not in present:
                terminal = self._terminal.get(session_id)
                if terminal is not None:
                    terminal.set()
                self._forget(session_id)

    def _permit_current(self, permit: StartPermit, now: datetime) -> None:
        checked = now + timedelta(seconds=self._skew)
        if checked < permit.admission_started_at or checked >= permit.admission_deadline_utc:
            raise AdmissionError("admission_deadline_exceeded")
        if checked >= min(
            permit.auth_expires_at, datetime.fromtimestamp(permit.expires_epoch, UTC)
        ):
            raise AdmissionError("permit_expired")

    def _pinned(self, permit: StartPermit, tested: RevisionSnapshot | None) -> RevisionSnapshot:
        """The live revision, or exactly the content the permit names; never one for the other."""
        live = self.configuration.pin()
        named = permit.revision
        if named is None and tested is None:
            return live
        if (
            named is None
            or tested is None
            or (tested.revision_id, tested.policy_hash) != (named.id, named.fingerprint)
            or not tested.available
        ):
            raise PermissionError("configuration_unavailable")
        return tested

    async def reserve(
        self,
        permit: StartPermit,
        *,
        text_id: str | None = None,
        tested: RevisionSnapshot | None = None,
    ) -> TestSlot:
        boundary = min(
            permit.admission_deadline_utc,
            permit.auth_expires_at,
            datetime.fromtimestamp(permit.expires_epoch, UTC),
        )
        deadline = self._deadline(boundary)
        desired_id = "test-" + uuid4().hex
        try:
            for _attempt in range(AUTHORITY_ATTEMPTS):
                current = (await self._read(deadline=deadline)).snapshot
                authority, now = self._candidate(current)
                self._permit_current(permit, now)
                self._prune(authority)
                if permit.nonce_digest in authority.consumed_nonces:
                    raise AdmissionError("permit_replayed")
                try:
                    revision = self._pinned(permit, tested)
                    graph = revision.for_runtime()
                except ValueError, PermissionError:
                    raise AdmissionError("configuration_unavailable") from None
                nonces = {
                    digest: expiry
                    for digest, expiry in authority.consumed_nonces.items()
                    if expiry > now
                }
                if len(nonces) >= 100:
                    raise AdmissionError("capacity_unavailable")
                nonces[permit.nonce_digest] = datetime.fromtimestamp(permit.expires_epoch, UTC)
                candidate = authority.model_copy(update={"consumed_nonces": nonces})
                denial = (
                    "manager_busy"
                    if any(slot.actor_key == permit.actor_key for slot in authority.slots)
                    else "capacity_unavailable"
                    if len(authority.slots) >= 5
                    else None
                )
                if denial is None:
                    welcome = next(
                        agent["agentId"] for agent in graph["agents"] if agent["role"] == "welcome"
                    )
                    idle = int(revision.conversation_settings().get("idleTimeoutSeconds", 120))
                    slot = TestSlot(
                        sessionId=desired_id,
                        textOrder=authority.next_order(text_id, now) if text_id else None,
                        actorKey=permit.actor_key,
                        requestId=permit.request_id,
                        mode=permit.mode,
                        ownerId=self.owner_id,
                        ownerEpoch=1,
                        revisionId=revision.revision_id,
                        graphHash=revision.graph_hash,
                        policyHash=revision.policy_hash,
                        startedAt=now,
                        # Management's clock can be slightly ahead; a slot allows ten seconds.
                        admissionDeadlineUtc=min(
                            permit.admission_deadline_utc, now + timedelta(seconds=10)
                        ),
                        authExpiresAt=permit.auth_expires_at,
                        expiresAt=now + timedelta(seconds=600),
                        idleExpiresAt=now + timedelta(seconds=idle),
                        idleSeconds=idle,
                        activeAgentId=welcome,
                        activeCommunityId=None,
                    )
                    candidate.slots.append(slot)
                try:
                    await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = (await self._read(deadline=deadline)).snapshot
                    if permit.nonce_digest not in observed.authority.consumed_nonces:
                        raise
                    if denial is not None:
                        raise AdmissionError(denial) from None
                    confirmed = self._owned(observed, desired_id, self.owner_id, 1)
                    self._permit_current(permit, self._now())
                    return self._track(confirmed, revision)
                if denial is not None:
                    raise AdmissionError(denial)
                observed = (await self._read(deadline=deadline)).snapshot
                confirmed = self._owned(observed, desired_id, self.owner_id, 1)
                self._permit_current(permit, self._now())
                return self._track(confirmed, revision)
            raise AdmissionError("authority_conflict")
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    def _business(
        self, slot: TestSlot, now: datetime, work: WorkBudget | None, *, media: bool = False
    ) -> None:
        terminal = self._terminal.get(slot.session_id)
        if slot.terminal_fence or (terminal is not None and terminal.is_set()):
            raise AdmissionError("terminal")
        checked = now + timedelta(seconds=self._skew)
        closing = slot.closing if slot.phase == "closing" else None
        if checked >= self._ends_at(slot):
            raise AdmissionError("session_expired")
        if (
            closing is not None
            and work is not None
            and (slot.session_id not in self._goodbye or work.work_accepted_at < closing.started_at)
        ):
            raise AdmissionError("session_closing")
        if slot.ready_at is None:
            if media:
                raise AdmissionError("session_not_ready")
            if checked >= slot.admission_deadline_utc:
                raise AdmissionError("admission_deadline_exceeded")
        elif work is None and not media:
            raise AdmissionError("work_deadline_required")
        if work is not None:
            if (
                checked < work.work_accepted_at
                or checked >= work.work_deadline_utc
                or not timedelta(0)
                < work.work_deadline_utc - work.work_accepted_at
                <= timedelta(seconds=MAX_WORK_SECONDS)
            ):
                raise AdmissionError("work_deadline_exceeded")

    @staticmethod
    def _ends_at(slot: TestSlot) -> datetime:
        # A graceful end runs until `closeBy`, past the idle limit; only the goodbye's work may
        # start in it (feature 008, R9).
        closing = slot.closing if slot.phase == "closing" else None
        limit = slot.idle_expires_at if closing is None else closing.close_by
        return min(slot.auth_expires_at, slot.expires_at, limit)

    def expired(self, slot: TestSlot) -> bool:
        """Whether the session is over because it expired; an end marked before that comes first."""
        try:
            self._business(slot, self._now(), None, media=True)
        except AdmissionError as error:
            return error.code == "session_expired"
        return False

    async def _change(
        self,
        session_id: str,
        epoch: int,
        deadline: float,
        transform: Callable[[TestSlot, datetime], TestSlot],
    ) -> TestSlot:
        try:
            for _attempt in range(AUTHORITY_ATTEMPTS):
                current = (await self._read(deadline=deadline)).snapshot
                authority = current.authority
                slot = self._owned_authority(authority, session_id, self.owner_id, epoch)
                candidate, now = self._candidate(current, authority)
                candidate_slot = transform(slot, now)
                if candidate_slot == slot:
                    return slot
                candidate.slots[candidate.slots.index(slot)] = candidate_slot
                try:
                    written = await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = (await self._read(deadline=deadline)).snapshot
                    confirmed = self._owned(observed, session_id, self.owner_id, epoch)
                    if confirmed == candidate_slot:
                        return confirmed
                    raise
                observed = (await self._read(deadline=deadline)).snapshot
                confirmed = self._owned(observed, session_id, self.owner_id, epoch)
                # A newer ETag means a later write (unlocked caller activity) built on this one.
                if confirmed != candidate_slot and observed.etag == written.etag:
                    raise AdmissionError("authority_unavailable")
                return confirmed
            raise AdmissionError("authority_conflict")
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def begin_attempt(
        self,
        session_id: str,
        owner_epoch: int,
        *,
        kind: ResourceKind,
        binding_hash: str,
        generation: int,
        work: WorkBudget | None = None,
        replaces: AttemptIntent | None = None,
    ) -> AttemptIntent:
        """Record an attempt before it is dispatched.

        `replaces` names the failed first voice attempt of the call, whose socket is closed. The
        same write settles it as unconfirmed, so a running call never lacks an open attempt.

        If the caller is cancelled or the call ends once the attempt may be stored, nobody else
        knows it. It is then confirmed within its deadline and settled as unsent before the
        cancellation or the refusal goes on. If its deadline passes first, it is settled in the
        background.
        """
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        boundary = work.work_deadline_utc if work is not None else self._startup[session_id]
        deadline = self._deadline(
            boundary,
            expired_code="work_deadline_exceeded"
            if work is not None
            else "admission_deadline_exceeded",
        )
        attempt_id, provenance = "attempt-" + uuid4().hex, "source-" + uuid4().hex
        writing = False

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            nonlocal writing
            self._business(slot, now, work)
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            if kind == "live" and slot.mode != "speech":
                raise AdmissionError("mode_mismatch")
            if slot.phase == "closing" and kind != "model":
                raise AdmissionError("session_closing")
            progress = slot.resources[kind]
            settlement: dict[str, Any] = {}
            if replaces is not None:
                if kind != "live" or progress.attempt != replaces or progress.settled:
                    raise AdmissionError("stale_attempt")
                settlement = {
                    "settled": replaces.number,
                    "settlement_ref": UNCONFIRMED_PREFIX + attempt_id,
                }
            elif progress.attempted != progress.settled:
                # One unsettled attempt per resource kind keeps cleanup evidence unambiguous.
                raise AdmissionError("work_busy")
            intent = AttemptIntent(
                number=slot.attempted_through + 1,
                kind=kind,
                sessionId=session_id,
                attemptId=attempt_id,
                ownerId=self.owner_id,
                ownerEpoch=owner_epoch,
                generation=generation,
                bindingHash=binding_hash,
                provenanceRef=provenance,
                recordedAt=now,
            )
            resources = slot.resources.copy()
            resources[kind] = progress.model_copy(
                update={"attempted": intent.number, "attempt": intent} | settlement
            )
            first = min(p.attempted for p in resources.values() if p.attempted > p.settled)
            writing = True
            return slot.model_copy(
                update={
                    "resources": resources,
                    "attempted_through": intent.number,
                    "settled_through": first - 1,
                    "live_ever_attempted": slot.live_ever_attempted or kind == "live",
                    # A new Live attempt invalidates any earlier closure receipt.
                    "closure_receipt": None if kind == "live" else slot.closure_receipt,
                }
            )

        async with self._locks[session_id]:
            recording = asyncio.create_task(self._change(session_id, owner_epoch, deadline, mutate))
            try:
                await asyncio.wait({recording})
                result = recording.result()
                terminal = self._terminal.get(session_id)
                if terminal is None or terminal.is_set():
                    raise AdmissionError("terminal")
            except (asyncio.CancelledError, AdmissionError) as error:
                reason: BaseException = error
                if not writing:
                    recording.cancel()
                withdrawal = asyncio.create_task(
                    self._withdraw(
                        recording, kind, attempt_id, session_id, owner_epoch, writing=writing
                    )
                )
                while not withdrawal.done():
                    try:
                        await asyncio.wait({withdrawal})
                    except asyncio.CancelledError as cancelled:
                        reason = cancelled
                raise reason from None
            intent = result.resources[kind].attempt
            if intent is None or intent.attempt_id != attempt_id:
                raise AdmissionError("authority_unavailable")
            return intent

    async def _withdraw(
        self,
        recording: asyncio.Task[TestSlot],
        kind: ResourceKind,
        attempt_id: str,
        session_id: str,
        owner_epoch: int,
        *,
        writing: bool,
    ) -> None:
        """Settle an attempt that no caller got; the caller holds the session's lock.

        If the write can't be confirmed in time, the attempt is looked up again in the
        background, so that the caller doesn't wait any longer.
        """
        try:
            try:
                slot = await recording
            except AdmissionError:
                if writing:
                    self.finish_unsent(
                        self._withdraw_late(kind, attempt_id, session_id, owner_epoch)
                    )
                return
            settlement_ref = self._unsent_ref(kind)
            await self._settle_recorded(slot, kind, attempt_id, settlement_ref, self._deadline())
        except Exception:
            pass

    async def _withdraw_late(
        self, kind: ResourceKind, attempt_id: str, session_id: str, owner_epoch: int
    ) -> None:
        """Try to settle the attempt until one deadline ends.

        The session's lock is kept between the tries, so that a stop waits for the settlement.
        All tries share one reference, because the cleanup accepts only one for an attempt.
        """
        settlement_ref = self._unsent_ref(kind)
        try:
            async with self._locks[session_id]:
                deadline = self._deadline()
                async with asyncio.timeout_at(deadline):
                    while True:
                        try:
                            current = (await self._read(deadline=deadline)).snapshot
                            slot = self._owned(current, session_id, self.owner_id, owner_epoch)
                            await self._settle_recorded(
                                slot, kind, attempt_id, settlement_ref, deadline
                            )
                            return
                        except AuthorityUnavailable:
                            pass
                        except AdmissionError as error:
                            if error.code not in {"authority_unavailable", "authority_conflict"}:
                                raise
                        await asyncio.sleep(0.25)
        except Exception:
            pass

    @staticmethod
    def _unsent_ref(kind: ResourceKind) -> str:
        # Without a receipt, the store accepts only an unconfirmed end of a voice attempt.
        return (UNCONFIRMED_PREFIX if kind == "live" else f"{kind}-unsent-") + uuid4().hex

    async def _settle_recorded(
        self,
        slot: TestSlot,
        kind: ResourceKind,
        attempt_id: str,
        settlement_ref: str,
        deadline: float,
    ) -> None:
        intent = slot.resources[kind].attempt
        if intent is None or intent.attempt_id != attempt_id:
            return
        if self._settlement_observer is not None:
            self._settlement_observer.record(intent, settlement_ref)
        if kind == "live":
            # Such an end counts only behind the fence, and the start of this call has failed.
            self.fence_local(intent.session_id)
            await self._change(intent.session_id, intent.owner_epoch, deadline, self._ending)
        await self._settle(intent, settlement_ref, None, deadline)

    def finish_unsent(self, settlement: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Run the settlement of an unsent attempt in its own task, which no caller cancels."""
        task = asyncio.create_task(settlement)
        self._unsent.add(task)
        task.add_done_callback(self._unsent.discard)
        return task

    @staticmethod
    def _restart_idle(slot: TestSlot, now: datetime) -> TestSlot:
        return slot.model_copy(
            update={
                "last_user_at": now,
                "idle_expires_at": min(now + timedelta(seconds=slot.idle_seconds), slot.expires_at),
            }
        )

    async def user_activity(
        self, session_id: str, owner_epoch: int, *, generation: int, mode: Mode
    ) -> TestSlot:
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        deadline = min(self._deadline(), asyncio.get_running_loop().time() + 1)

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            self._business(slot, now, None, media=True)
            if slot.mode != mode:
                raise AdmissionError("mode_mismatch")
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            return self._restart_idle(slot, now)

        return await self._change(session_id, owner_epoch, deadline, mutate)

    async def renew_idle(self, session_id: str, owner_epoch: int, *, generation: int) -> TestSlot:
        """Restart a voice test's idle clock (`lastUserAt` = now); refused once it is closing.

        Called on caller speech, on each change from busy to listening and every 10 s while busy
        (R8). Text keeps `user_activity`.
        """
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        deadline = min(self._deadline(), asyncio.get_running_loop().time() + 1)

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            if slot.phase == "closing":
                raise AdmissionError("session_closing")
            self._business(slot, now, None, media=True)
            if slot.mode != "speech" or slot.phase != "active":
                raise AdmissionError("mode_mismatch")
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            return self._restart_idle(slot, now)

        return await self._change(session_id, owner_epoch, deadline, mutate)

    async def begin_closing(
        self,
        session_id: str,
        owner_epoch: int,
        *,
        reason: ClosingReason,
        close_by: datetime | None = None,
    ) -> TestSlot:
        """`active` → `closing`: no new work but the goodbye's, which must end by `closeBy`.

        `closeBy` follows the slot's rules (`closing_deadline`); a given one may only be earlier.
        """
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        deadline = min(self._deadline(), asyncio.get_running_loop().time() + 2)

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            terminal = self._terminal.get(session_id)
            if slot.terminal_fence or (terminal is not None and terminal.is_set()):
                raise AdmissionError("terminal")
            if slot.phase != "active":
                raise AdmissionError("session_not_active")
            ends = closing_deadline(slot, reason, now)
            if close_by is not None:
                ends = min(ends, utc(close_by))
            checked = now + timedelta(seconds=self._skew)
            if checked >= min(slot.auth_expires_at, slot.expires_at, ends):
                raise AdmissionError("session_expired")
            document = slot.model_dump(mode="json", by_alias=True)
            document.update(
                phase="closing",
                closing={
                    "reason": reason,
                    "startedAt": now.isoformat(),
                    "closeBy": ends.isoformat(),
                },
            )
            try:
                return TestSlot.model_validate_json(encoded(document))
            except ValueError:
                raise AdmissionError("invalid_closing") from None

        async with self._locks[session_id]:
            closed = await self._change(session_id, owner_epoch, deadline, mutate)
        self._goodbye.add(session_id)
        return closed

    def goodbye_done(self, session_id: str) -> None:
        """The goodbye has its text: no more work may start in this closing session."""
        self._goodbye.discard(session_id)

    async def transition(
        self,
        session_id: str,
        owner_epoch: int,
        *,
        source_agent_id: str,
        source_agent_epoch: int,
        target_agent_id: str,
        target_community_id: str | None,
        work: WorkBudget,
    ) -> TestSlot:
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        deadline = self._deadline(work.work_deadline_utc, expired_code="work_deadline_exceeded")

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            self._business(slot, now, work)
            if slot.active_agent_id != source_agent_id or slot.agent_epoch != source_agent_epoch:
                raise AdmissionError("stale_agent_epoch")
            # Speech keeps one Live session and one generation for the whole test (feature 007);
            # the agent epoch alone fences work of the agent before the change.
            speech = slot.mode == "speech"
            if not speech and slot.generation >= 2**32 - 1:
                raise AdmissionError("generation_exhausted")
            return slot.model_copy(
                update={
                    "active_agent_id": target_agent_id,
                    "active_community_id": target_community_id,
                    "agent_epoch": slot.agent_epoch + 1,
                    "generation": slot.generation if speech else slot.generation + 1,
                }
            )

        async with self._locks[session_id]:
            return await self._change(session_id, owner_epoch, deadline, mutate)

    async def retire_generation(
        self, session_id: str, owner_epoch: int, *, generation: int, work: WorkBudget
    ) -> TestSlot:
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        deadline = self._deadline(work.work_deadline_utc, expired_code="work_deadline_exceeded")

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            self._business(slot, now, work)
            if slot.mode != "speech" or slot.generation != generation:
                raise AdmissionError("stale_generation")
            if slot.generation >= 2**32 - 1:
                raise AdmissionError("generation_exhausted")
            document = slot.model_dump(mode="json", by_alias=True)
            document["generation"] = slot.generation + 1
            return TestSlot.model_validate_json(encoded(document))

        async with self._locks[session_id]:
            return await self._change(session_id, owner_epoch, deadline, mutate)

    async def perform(
        self,
        intent: AttemptIntent,
        operation: Callable[[], Awaitable[OperationResult]],
        *,
        work: WorkBudget | None = None,
    ) -> OperationResult:
        session_id = intent.session_id
        if intent.owner_id != self.owner_id or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        lock = self._locks.get(session_id)
        if lock is None:
            raise AdmissionError("stale_owner")
        boundary = work.work_deadline_utc if work is not None else self._startup[session_id]
        deadline = self._deadline(
            boundary,
            expired_code="work_deadline_exceeded"
            if work is not None
            else "admission_deadline_exceeded",
        )
        async with asyncio.timeout_at(deadline):
            async with lock:
                try:
                    current = (await self._read(deadline=deadline)).snapshot
                except AuthorityUnavailable:
                    raise AdmissionError("authority_unavailable") from None
                slot = self._owned(current, session_id, self.owner_id, intent.owner_epoch)
                now = self._checked_now(current)
                self._business(slot, now, work)
                progress = slot.resources[intent.kind]
                if (
                    slot.generation != intent.generation
                    or progress.attempt != intent
                    or progress.settled == progress.attempted
                ):
                    raise AdmissionError("stale_attempt")
                key = (session_id, intent.kind)
                if self._dispatched.get(key) == intent.attempt_id:
                    raise AdmissionError("attempt_already_dispatched")
                # Marked before awaiting so a retry can never dispatch the same attempt twice.
                self._dispatched[key] = intent.attempt_id
                return await operation()

    async def mark_ready(self, session_id: str, owner_epoch: int) -> TestSlot:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        deadline = self._deadline(self._startup[session_id])

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            self._business(slot, now, None, media=slot.ready_at is not None)
            if slot.ready_at is not None:
                return slot
            return slot.model_copy(update={"phase": "active", "ready_at": now})

        async with self._locks[session_id]:
            return await self._change(session_id, owner_epoch, deadline, mutate)

    async def bind_live_session(
        self, intent: AttemptIntent, *, provider_session_id: str
    ) -> AttemptIntent:
        session_id = intent.session_id
        if (
            intent.kind != "live"
            or intent.owner_id != self.owner_id
            or session_id not in self._locks
            or self._dispatched.get((session_id, "live")) != intent.attempt_id
        ):
            raise AdmissionError("stale_attempt")
        deadline = self._deadline()

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            progress = slot.resources["live"]
            if progress.attempt != intent or progress.attempted == progress.settled:
                raise AdmissionError("stale_attempt")
            if intent.provider_session_id is not None:
                if intent.provider_session_id != provider_session_id:
                    raise AdmissionError("provider_session_conflict")
                return slot
            document = slot.model_dump(mode="json", by_alias=True)
            document["resources"]["live"]["attempt"]["providerSessionId"] = provider_session_id
            return TestSlot.model_validate_json(encoded(document))

        async with self._locks[session_id]:
            slot = await self._change(session_id, intent.owner_epoch, deadline, mutate)
            bound = slot.resources["live"].attempt
            if bound is None or bound.provider_session_id != provider_session_id:
                raise AdmissionError("authority_unavailable")
            return bound

    async def settle_attempt(
        self, intent: AttemptIntent, *, settlement_ref: str, closure: ClosureReceipt | None = None
    ) -> TestSlot:
        if intent.owner_id != self.owner_id:
            raise AdmissionError("stale_owner")
        if intent.session_id not in self._locks:
            raise AdmissionError("stale_owner")
        deadline = self._deadline()
        async with self._locks[intent.session_id]:
            return await self._settle(intent, settlement_ref, closure, deadline)

    async def _settle(
        self,
        intent: AttemptIntent,
        settlement_ref: str,
        closure: ClosureReceipt | None,
        deadline: float,
    ) -> TestSlot:
        """Store a settlement; the caller holds the session's lock."""

        def mutate(slot: TestSlot, now: datetime) -> TestSlot:
            progress = slot.resources[intent.kind]
            if progress.attempt != intent:
                raise AdmissionError("stale_attempt")
            if progress.settled == progress.attempted:
                if progress.settlement_ref != settlement_ref:
                    raise AdmissionError("settlement_conflict")
                return slot
            # Without a receipt, a Live attempt is settled only at release, behind the fence.
            unconfirmed = settlement_ref.startswith(UNCONFIRMED_PREFIX)
            if (intent.kind == "live" and closure is None and not unconfirmed) or (
                intent.kind != "live" and closure is not None
            ):
                raise AdmissionError("closure_evidence_required")
            if unconfirmed and not slot.terminal_fence:
                raise AdmissionError("terminal_fence_required")
            resources = slot.resources.copy()
            resources[intent.kind] = progress.model_copy(
                update={"settled": intent.number, "settlement_ref": settlement_ref}
            )
            first = min(
                (p.attempted for p in resources.values() if p.attempted > p.settled),
                default=slot.attempted_through + 1,
            )
            if closure is not None and closure.observed_at > now + timedelta(seconds=self._skew):
                raise AdmissionError("invalid_cleanup_evidence")
            return slot.model_copy(
                update={
                    "resources": resources,
                    "settled_through": first - 1,
                    "closure_receipt": closure or slot.closure_receipt,
                    "closed_through_generation": (
                        closure.generation if closure else slot.closed_through_generation
                    ),
                }
            )

        return await self._change(intent.session_id, intent.owner_epoch, deadline, mutate)

    def _cleanup_matches(self, slot: TestSlot, evidence: CleanupEvidence, now: datetime) -> bool:
        return (
            slot.terminal_fence
            and evidence.kind == cleanup_kind(slot)
            and evidence.session_id == slot.session_id
            and evidence.mode == slot.mode
            and evidence.owner_id == slot.owner_id
            and evidence.owner_epoch == slot.owner_epoch
            and evidence.attempt_watermark == slot.attempted_through
            and slot.settled_through == slot.attempted_through
            and slot.started_at <= evidence.observed_at <= now + timedelta(seconds=self._skew)
            and (not slot.live_ever_attempted or evidence.closure == slot.closure_receipt)
        )

    async def _verified_cleanup(
        self, slot: TestSlot, evidence: CleanupEvidence, now: datetime, deadline: float
    ) -> bool:
        if self._cleanup_verifier is None or not self._cleanup_matches(slot, evidence, now):
            return False
        try:
            async with asyncio.timeout_at(deadline):
                return await self._cleanup_verifier.verify(slot, evidence, deadline) == "verified"
        except Exception:
            return False

    @staticmethod
    def _fenced(slot: TestSlot, now: datetime) -> TestSlot:
        return slot.model_copy(
            update={
                "phase": "ending",
                "terminal_fence": True,
                "fenced_at": now,
                "generation": min(slot.generation + 1, 2**32 - 1),
            }
        )

    @classmethod
    def _ending(cls, slot: TestSlot, now: datetime) -> TestSlot:
        return slot if slot.terminal_fence else cls._fenced(slot, now)

    async def fence_for_cleanup(self, session_id: str, owner_epoch: int) -> TestSlot:
        if self._cleanup_verifier is None:
            raise AdmissionError("cleanup_authority_required")
        deadline = self._deadline()
        self._stop(session_id)
        try:
            for _attempt in range(AUTHORITY_ATTEMPTS):
                current = (await self._read(deadline=deadline)).snapshot
                slot = current.slot(session_id)
                if slot is None or slot.owner_epoch != owner_epoch:
                    raise AdmissionError("stale_owner")
                if slot.terminal_fence:
                    return slot
                candidate, now = self._candidate(current)
                candidate.slots[candidate.slots.index(slot)] = self._fenced(slot, now)
                try:
                    await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = (await self._read(deadline=deadline)).snapshot
                    fenced = observed.slot(session_id)
                    if (
                        fenced is None
                        or fenced.owner_epoch != owner_epoch
                        or not fenced.terminal_fence
                    ):
                        raise
                    return fenced
                observed = (await self._read(deadline=deadline)).snapshot
                fenced = observed.slot(session_id)
                if fenced is None or fenced.owner_epoch != owner_epoch or not fenced.terminal_fence:
                    raise AdmissionError("authority_unavailable")
                return fenced
            raise AdmissionError("authority_conflict")
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def release(self, session_id: str, owner_epoch: int, evidence: CleanupEvidence) -> bool:
        deadline = self._deadline()
        if session_id not in self._locks:
            try:
                observed = (await self._read(deadline=deadline)).snapshot
                authority = observed.authority
                self._prune(authority)
                if all(slot.session_id != session_id for slot in authority.slots):
                    return True
            except AuthorityUnavailable:
                return False
        lock = self._locks.setdefault(session_id, asyncio.Lock())
        if len(self._locks) > 5 and session_id not in self._startup:
            self._locks.pop(session_id, None)
            raise AdmissionError("capacity_unavailable")
        try:
            async with lock:
                for _attempt in range(AUTHORITY_ATTEMPTS):
                    current = (await self._read(deadline=deadline)).snapshot
                    candidate, now = self._candidate(current)
                    slot = next(
                        (entry for entry in candidate.slots if entry.session_id == session_id),
                        None,
                    )
                    if slot is None:
                        self._forget(session_id)
                        return True
                    if slot.owner_epoch != owner_epoch:
                        return False
                    if not await self._verified_cleanup(slot, evidence, now, deadline):
                        return False
                    if slot.cleanup_evidence != evidence:
                        candidate.slots[candidate.slots.index(slot)] = slot.model_copy(
                            update={
                                "phase": "cleanup_pending",
                                "terminal_fence": True,
                                "cleanup_evidence": evidence,
                            }
                        )
                        try:
                            await self._replace(current, candidate, deadline=deadline)
                        except AuthorityConflict:
                            continue
                        except AuthorityUnavailable:
                            observed = (await self._read(deadline=deadline)).snapshot
                            persisted = observed.slot(session_id)
                            if persisted is None:
                                self._forget(session_id)
                                return True
                            if persisted.cleanup_evidence != evidence:
                                return False
                        current = (await self._read(deadline=deadline)).snapshot
                        candidate, now = self._candidate(current)
                        slot = next(
                            (entry for entry in candidate.slots if entry.session_id == session_id),
                            None,
                        )
                        if slot is None:
                            self._forget(session_id)
                            return True
                        if slot.cleanup_evidence != evidence or not self._cleanup_matches(
                            slot, evidence, now
                        ):
                            return False
                    candidate.slots.remove(slot)
                    try:
                        await self._replace(current, candidate, deadline=deadline)
                    except AuthorityConflict:
                        continue
                    except AuthorityUnavailable:
                        observed = (await self._read(deadline=deadline)).snapshot
                        if observed.slot(session_id) is not None:
                            return False
                        self._forget(session_id)
                        return True
                    observed = (await self._read(deadline=deadline)).snapshot
                    if observed.slot(session_id) is not None:
                        return False
                    self._forget(session_id)
                    return True
                return False
        except AuthorityUnavailable:
            return False
        finally:
            if session_id not in self._startup:
                self._locks.pop(session_id, None)

    def _forget(self, session_id: str) -> None:
        self._startup.pop(session_id, None)
        self._ended.pop(session_id, None)
        self._goodbye.discard(session_id)
        self._pins.pop(session_id, None)
        self._terminal.pop(session_id, None)
        self._locks.pop(session_id, None)
        self._finish(session_id, AdmissionError("stale_owner"))
        self._running.pop(session_id, None)
        self._confirmed_at.pop(session_id, None)
        self._over.pop(session_id, None)
        for key in tuple(self._dispatched):
            if key[0] == session_id:
                self._dispatched.pop(key, None)

    async def check_work(
        self, session_id: str, owner_epoch: int, *, generation: int, work: WorkBudget
    ) -> TestSlot:
        """Check the call right before a tool or a model request, which never use an old state."""
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        self._require_allowed(session_id)
        # Bounded by the work budget: a 1-s cap failed starts whenever one read stalled.
        deadline = self._deadline(work.work_deadline_utc, expired_code="work_deadline_exceeded")
        try:
            if session_id in self._running:
                state = await self._confirmed_state(session_id, deadline)
            else:
                state = await self._read(deadline=deadline)
            slot = self._slot(state, session_id, owner_epoch)
            now = self._checked_now(state.snapshot)
            self._business(slot, now, work)
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            return slot
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def _confirmed_state(self, session_id: str, deadline: float) -> _State:
        """A fresh state, or the next one that the store confirms before the work's time is over."""
        try:
            async with asyncio.timeout_at(deadline):
                while True:
                    self._require_allowed(session_id)
                    repeat = self._repeats.get(session_id)
                    if repeat is not None:
                        await repeat.over.wait()
                        if repeat.error is not None:
                            raise repeat.error
                        if repeat.state is not None:
                            return repeat.state
                    state = self._fresh()
                    if state is not None:
                        return state
                    reading = self._join(session_id)
                    await asyncio.wait({reading.task})
                    if reading.state is not None and session_id not in self._repeats:
                        return reading.state
        except TimeoutError:
            raise AdmissionError("work_deadline_exceeded") from None

    async def _output_state(self, session_id: str) -> _State:
        """The state for output, which hardly waits: a running call goes on with the last one."""
        running = session_id in self._running and self._kept is not None
        state = self._kept if running and session_id in self._repeats else self._fresh()
        if state is not None:
            return state
        reading = self._join(session_id)
        wait = reading.began + MEDIA_WAIT_SECONDS - asyncio.get_running_loop().time()
        if not running or wait > 0:
            await asyncio.wait({reading.task}, timeout=wait if running else None)
        state = reading.state or (self._kept if running else None)
        if state is None:
            raise AuthorityUnavailable()
        return state

    async def check_media(self, session_id: str, owner_epoch: int, *, generation: int) -> TestSlot:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        self._require_allowed(session_id)
        try:
            state = await self._output_state(session_id)
            slot = self._slot(state, session_id, owner_epoch)
            now = self._checked_now(state.snapshot)
            self._business(slot, now, None, media=True)
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            return slot
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def check_output(self, session_id: str, owner_epoch: int, *, generation: int) -> TestSlot:
        return await self.check_media(session_id, owner_epoch, generation=generation)

    async def watch(
        self,
        session_id: str,
        owner_epoch: int,
        *,
        stopped: asyncio.Event,
        observed: Callable[[TestSlot], Awaitable[None]],
    ) -> None:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        loop = asyncio.get_running_loop()
        watcher = self._watchers[session_id] = _Watcher(observed)
        try:
            while not stopped.is_set():
                started = loop.time()
                watcher.repeated.clear()
                self._require_allowed(session_id)
                if session_id not in self._repeats:
                    try:
                        # A 0.1-s budget lost live sessions to one slow read or a signing-key
                        # refresh.
                        state = await self._check(
                            session_id, owner_epoch, until=started + WATCH_CHECK_SECONDS
                        )
                    except AuthorityUnavailable as error:
                        if session_id not in self._running:
                            raise AdmissionError("authority_unavailable") from None
                        self._unanswered(session_id, started, error.cause, copy_context())
                    except Exception as error:
                        self._finish(session_id, error)
                        raise
                    else:
                        self._confirmed(session_id, state)
                repeat = self._repeats.get(session_id)
                if repeat is not None:
                    await _first_of(stopped, repeat.over)
                    if repeat.error is not None and not stopped.is_set():
                        raise repeat.error
                if not stopped.is_set():
                    await _first_of(
                        stopped, watcher.repeated, within=max(0.0, started + 1 - loop.time())
                    )
        finally:
            if self._watchers.get(session_id) is watcher:
                self._watchers.pop(session_id)

    def fence_local(self, session_id: str) -> None:
        self._stop(session_id)

    def _ended_now(self, session_id: str) -> None:
        if session_id not in self._ended:
            try:
                self._ended[session_id] = utc(self._utc_now())
            except ValueError, TypeError, AttributeError, OverflowError:
                pass

    async def heartbeat(self) -> bool:
        """Write this owner's heartbeat; False when it holds no slot and has no entry to clear."""
        deadline = self._deadline()
        try:
            for _attempt in range(AUTHORITY_ATTEMPTS):
                current = (await self._read(deadline=deadline)).snapshot
                if self.owner_id not in current.known_owner_ids:
                    return False
                candidate, _now = self._candidate(current)
                try:
                    await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                return True
            raise AdmissionError("authority_conflict")
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def sweep(self) -> list[Released]:
        """Release slots fenced 20 s ago and slots of owners not seen for 20 s (any replica)."""
        deadline = self._deadline()
        try:
            current = (await self._read(deadline=deadline)).snapshot
            now = self._checked_now(current)
            chosen = candidates(current.authority, now, alive=self.owner_id, ended=self._ended)
            if not chosen:
                return []
            for session_id in chosen:
                # A swept session of this owner must stop at once; its close finds it released.
                self.fence_local(session_id)
            return await release(self.repository, self._replace, now=now, chosen=chosen)
        except AuthorityConflict:
            raise AdmissionError("authority_conflict") from None
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def mark_terminal(self, session_id: str, owner_epoch: int) -> TestSlot:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        self._stop(session_id)
        deadline = self._deadline()
        async with self._locks[session_id]:
            return await self._change(session_id, owner_epoch, deadline, self._ending)
