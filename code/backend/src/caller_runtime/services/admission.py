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
from collections.abc import AsyncGenerator, Awaitable, Callable, Coroutine
from contextlib import asynccontextmanager, suppress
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
    CheckCause,
    TestAdmissionRepository,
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
# A state older than this is read again next to the sound, whose frames arrive every 20 ms.
MEDIA_RECHECK_SECONDS = 0.5
# The watcher rechecks once per second; one check (read plus workload identity) shares this.
WATCH_CHECK_SECONDS = 0.9
# All calls write one record, and a write that loses to another one is tried again. A call that
# ends writes twice, so with five calls the others can win eight times first: nine tries are
# needed, and one is spare. The deadline of each operation still limits the time.
AUTHORITY_ATTEMPTS = 10
# A running call goes on with the last confirmed state for this long (issue 709).
CONFIRMED_SECONDS = 5.0
# The idle clock of a call is stored at most this often, but again at once after a failure.
IDLE_WRITE_SECONDS = 2.0
CHECK_RETRY_SECONDS = 0.25
# How a disturbance of the check once per second ended, with its cause and its length.
CheckReport = Callable[[str, Literal["recovered", "ended"], CheckCause, float], None]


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
        check_report: CheckReport | None = None,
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
        self._check_report = check_report or (lambda *_: None)
        self._dispatched: dict[tuple[str, ResourceKind], str] = {}
        # Settlements of attempts that were never sent; a cancel of their caller spares them.
        self._unsent: set[asyncio.Task[None]] = set()
        # The newest state that the store confirmed, when it was asked, and since when it counts
        # against another one of the same time: the start of a read or the end of a write.
        self._confirmed: tuple[AuthoritySnapshot, float, float] | None = None
        # The running or last read next to the sound, and when it began.
        self._recheck: tuple[asyncio.Task[AuthoritySnapshot], float] | None = None
        # The changes of this copy take turns, so they never conflict with each other.
        self._changes = asyncio.Lock()
        # When each caller was last active, and the running or last write of that and its start.
        self._heard: dict[str, datetime] = {}
        self._idle_writes: dict[str, tuple[asyncio.Task[TestSlot], float]] = {}

    async def _replace(
        self, current: AuthoritySnapshot, candidate: TestAuthority, *, deadline: float
    ) -> AuthoritySnapshot:
        tick = self._monotonic()
        written = await self.repository.replace(
            current, self._heartbeat(current, candidate), deadline=deadline, writer=self.owner_id
        )
        known = self._confirmed and self._confirmed[0]
        # With an equal time, any state but the one it started from is a later one of another copy.
        if not known or known.etag == current.etag or known.high_water < written.high_water:
            self._confirm(written, tick, self._monotonic())
        return written

    async def _read(self, *, deadline: float) -> AuthoritySnapshot:
        tick = self._monotonic()
        current = await self.repository.read(deadline=deadline)
        return self._confirm(current, tick, tick)

    def _confirm(self, state: AuthoritySnapshot, tick: float, since: float) -> AuthoritySnapshot:
        """The newest known state, which a late answer never replaces."""
        known = self._confirmed
        if known and (known[0].high_water, known[2]) > (state.high_water, since):
            return known[0]
        self._confirmed = (state, tick, since)
        return state

    @asynccontextmanager
    async def _turn(self, deadline: float) -> AsyncGenerator[None]:
        """One change of this copy at a time; waiting counts toward the limit of the change."""
        try:
            async with asyncio.timeout_at(deadline):
                await self._changes.acquire()
            try:
                yield
            finally:
                self._changes.release()
        except AuthorityConflict:
            raise AdmissionError("authority_conflict") from None
        except AuthorityUnavailable, TimeoutError:
            raise AdmissionError("authority_unavailable") from None

    async def _start(self, attempt: int, deadline: float) -> AuthoritySnapshot:
        """A change starts from the known state, and after a conflict from a new one."""
        return (not attempt and self._last_confirmed()) or await self._read(deadline=deadline)

    async def _read_for_work(self, *, deadline: float) -> AuthoritySnapshot:
        """Repeat a failed read while the work has time, for a few seconds at most."""
        loop = asyncio.get_running_loop()
        repeated = False
        while True:
            try:
                return await self._read(deadline=deadline)
            except AuthorityUnavailable:
                if not repeated:
                    # The first read has all the time of the work, and only its repeats have less.
                    repeated, deadline = True, min(deadline, loop.time() + CONFIRMED_SECONDS)
                if loop.time() + CHECK_RETRY_SECONDS >= deadline:
                    raise
            await asyncio.sleep(CHECK_RETRY_SECONDS)

    def _last_confirmed(self) -> AuthoritySnapshot | None:
        """The state that still counts while the store gives no answer."""
        if self._confirmed is None:
            return None
        current, tick, _ = self._confirmed
        return current if 0 <= self._monotonic() - tick < CONFIRMED_SECONDS else None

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

    async def _media_snapshot(self) -> AuthoritySnapshot:
        known, tick = self._last_confirmed(), self._monotonic()
        if known and self._confirmed and tick - self._confirmed[1] < MEDIA_RECHECK_SECONDS:
            return known
        read, began = self._recheck or (None, -math.inf)
        if read is None or (read.done() and (not known or tick - began >= MEDIA_RECHECK_SECONDS)):
            limit = min(self._deadline(), asyncio.get_running_loop().time() + 1)
            read = asyncio.create_task(self._read(deadline=limit))
            # Often nobody waits for it, and its failure is no news then.
            read.add_done_callback(lambda task: task.cancelled() or task.exception())
            self._recheck = (read, tick)
        if not known:
            await asyncio.wait([read])
        return known or self._last_confirmed() or read.result()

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

    def _owned(
        self, current: AuthoritySnapshot, session_id: str, owner_id: str, epoch: int
    ) -> TestSlot:
        slot = current.slot(session_id)
        if slot is not None and slot.owner_id == owner_id and slot.owner_epoch == epoch:
            return self._newest(slot)
        raise AdmissionError("stale_owner")

    def _newest(self, slot: TestSlot) -> TestSlot:
        """The slot with the caller's last activity, also while that isn't stored yet."""
        heard = self._heard.get(slot.session_id)
        if heard is None or slot.phase != "active" or heard == slot.last_user_at:
            return slot
        return self._restart_idle(slot, heard)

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
        async with self._turn(deadline):
            for _attempt in range(AUTHORITY_ATTEMPTS):
                # A known state may still hold a slot that another copy has just freed.
                current = await self._read(deadline=deadline)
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
                    observed = await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = await self._read(deadline=deadline)
                    if permit.nonce_digest not in observed.authority.consumed_nonces:
                        raise
                if denial is not None:
                    raise AdmissionError(denial)
                confirmed = self._owned(observed, desired_id, self.owner_id, 1)
                self._permit_current(permit, self._now())
                return self._track(confirmed, revision)
            raise AdmissionError("authority_conflict")

    def _stopped_here(self, session_id: str) -> bool:
        terminal = self._terminal.get(session_id)
        return terminal is not None and terminal.is_set()

    def _business(
        self, slot: TestSlot, now: datetime, work: WorkBudget | None, *, media: bool = False
    ) -> None:
        slot = self._newest(slot)
        if slot.terminal_fence or self._stopped_here(slot.session_id):
            raise AdmissionError("terminal")
        checked = now + timedelta(seconds=self._skew)
        closing = slot.closing if slot.phase == "closing" else None
        # A graceful end runs until `closeBy`, past the idle limit; only the goodbye's work may
        # start in it (feature 008, R9).
        limit = slot.idle_expires_at if closing is None else closing.close_by
        if checked >= min(slot.auth_expires_at, slot.expires_at, limit):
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
        async with self._turn(deadline):
            for attempt in range(AUTHORITY_ATTEMPTS):
                current = await self._start(attempt, deadline)
                authority = current.authority
                slot = self._owned_authority(authority, session_id, self.owner_id, epoch)
                candidate, now = self._candidate(current, authority)
                candidate_slot = transform(self._newest(slot), now)
                if candidate_slot == slot:
                    return slot
                candidate.slots[candidate.slots.index(slot)] = candidate_slot
                try:
                    observed = await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = await self._read(deadline=deadline)
                confirmed = self._owned(observed, session_id, self.owner_id, epoch)
                if observed.slot(session_id) != candidate_slot:
                    raise AdmissionError("authority_unavailable")
                return confirmed
            raise AdmissionError("authority_conflict")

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
                            current = await self._read(deadline=deadline)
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
        """Restart the idle clock at once, and store it next to the conversation."""
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        try:
            current = await self._media_snapshot()
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None
        slot = self._owned(current, session_id, self.owner_id, owner_epoch)
        now = self._checked_now(current)
        if slot.phase == "closing":
            raise AdmissionError("session_closing")
        self._business(slot, now, None, media=True)
        if slot.mode != mode or slot.phase != "active":
            raise AdmissionError("mode_mismatch")
        if slot.generation != generation:
            raise AdmissionError("stale_generation")
        self._heard[session_id] = now
        write, began = self._idle_writes.get(session_id, (None, -math.inf))
        tick = self._monotonic()
        if write is None or (
            write.done()
            and (tick - began >= IDLE_WRITE_SECONDS or write.cancelled() or write.exception())
        ):
            limit = asyncio.get_running_loop().time() + 1

            def store(newest: TestSlot, _now: datetime) -> TestSlot:
                """Every change stores the newest activity, so this one only counts from now."""
                self._idle_writes[session_id] = (own, self._monotonic())
                return newest

            own = asyncio.create_task(self._change(session_id, owner_epoch, limit, store))
            own.add_done_callback(lambda task: task.cancelled() or task.exception())
            self._idle_writes[session_id] = (own, tick)
        return self._newest(slot)

    async def renew_idle(self, session_id: str, owner_epoch: int, *, generation: int) -> TestSlot:
        """Restart a voice test's idle clock (`lastUserAt` = now); refused once it is closing.

        Called on caller speech, on each change from busy to listening and every 10 s while busy
        (R8). Text keeps `user_activity`.
        """
        return await self.user_activity(
            session_id, owner_epoch, generation=generation, mode="speech"
        )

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
                    read = self._read if work is None else self._read_for_work
                    current = await read(deadline=deadline)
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
        local_fence = self._terminal.get(session_id)
        if local_fence is not None:
            local_fence.set()
            self._ended_now(session_id)
        async with self._turn(deadline):
            for attempt in range(AUTHORITY_ATTEMPTS):
                current = await self._start(attempt, deadline)
                slot = current.slot(session_id)
                if slot is None or slot.owner_epoch != owner_epoch:
                    raise AdmissionError("stale_owner")
                if slot.terminal_fence:
                    return slot
                candidate, now = self._candidate(current)
                candidate.slots[candidate.slots.index(slot)] = self._fenced(slot, now)
                try:
                    observed = await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                except AuthorityUnavailable:
                    observed = await self._read(deadline=deadline)
                fenced = observed.slot(session_id)
                if fenced is None or fenced.owner_epoch != owner_epoch or not fenced.terminal_fence:
                    raise AdmissionError("authority_unavailable")
                return fenced
            raise AdmissionError("authority_conflict")

    async def release(self, session_id: str, owner_epoch: int, evidence: CleanupEvidence) -> bool:
        deadline = self._deadline()
        if session_id not in self._locks:
            try:
                observed = await self._read(deadline=deadline)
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
            async with lock, self._turn(deadline):
                for attempt in range(AUTHORITY_ATTEMPTS):
                    current = await self._start(attempt, deadline)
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
                            current = await self._replace(current, candidate, deadline=deadline)
                        except AuthorityConflict:
                            continue
                        except AuthorityUnavailable:
                            current = await self._read(deadline=deadline)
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
                        observed = await self._read(deadline=deadline)
                        if observed.slot(session_id) is not None:
                            return False
                    self._forget(session_id)
                    return True
                return False
        except AdmissionError as error:
            if error.code != "authority_unavailable":
                raise
            return False
        finally:
            if session_id not in self._startup:
                self._locks.pop(session_id, None)

    def _forget(self, session_id: str) -> None:
        self._startup.pop(session_id, None)
        self._ended.pop(session_id, None)
        self._goodbye.discard(session_id)
        self._pins.pop(session_id, None)
        self._heard.pop(session_id, None)
        self._idle_writes.pop(session_id, None)
        self._terminal.pop(session_id, None)
        self._locks.pop(session_id, None)
        for key in tuple(self._dispatched):
            if key[0] == session_id:
                self._dispatched.pop(key, None)

    async def check_work(
        self, session_id: str, owner_epoch: int, *, generation: int, work: WorkBudget
    ) -> TestSlot:
        if session_id not in self._locks or session_id not in self._startup:
            raise AdmissionError("stale_owner")
        try:
            # Bounded by the work budget: a 1-s cap failed starts whenever one read stalled.
            current = await self._read_for_work(
                deadline=self._deadline(
                    work.work_deadline_utc, expired_code="work_deadline_exceeded"
                )
            )
            slot = self._owned(current, session_id, self.owner_id, owner_epoch)
            now = self._checked_now(current)
            self._business(slot, now, work)
            if slot.generation != generation:
                raise AdmissionError("stale_generation")
            return slot
        except AuthorityUnavailable:
            raise AdmissionError("authority_unavailable") from None

    async def check_media(self, session_id: str, owner_epoch: int, *, generation: int) -> TestSlot:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        if self._stopped_here(session_id):
            raise AdmissionError("terminal")
        try:
            current = await self._media_snapshot()
            slot = self._owned(current, session_id, self.owner_id, owner_epoch)
            now = self._checked_now(current)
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
        succeeded = loop.time()
        # The cause and the start of the first bad check of a disturbance that isn't over.
        bad: tuple[CheckCause, float] | None = None
        try:
            while not stopped.is_set():
                if self._stopped_here(session_id):
                    raise AdmissionError("terminal")
                started = loop.time()
                # A 0.1-s budget lost live sessions to one slow read or a signing-key refresh.
                deadline = min(self._deadline(), started + WATCH_CHECK_SECONDS)
                try:
                    current = await self._read(deadline=deadline)
                    slot = self._owned(current, session_id, self.owner_id, owner_epoch)
                    now = self._checked_now(current)
                    self._business(slot, now, None, media=slot.ready_at is not None)
                    async with asyncio.timeout_at(deadline):
                        await observed(slot)
                    succeeded, pause = started, started + 1 - loop.time()
                    if bad is not None:
                        self._check_report(session_id, "recovered", bad[0], loop.time() - bad[1])
                        bad = None
                except (AuthorityUnavailable, TimeoutError, IdentityUnavailable) as error:
                    if bad is None:
                        store = error.cause if isinstance(error, AuthorityUnavailable) else None
                        bad = store or "sign_in_unavailable", started
                    known = self._last_confirmed()
                    last = None if known is None else known.slot(session_id)
                    if last is not None:
                        self._business(last, self._now(), None, media=last.ready_at is not None)
                    if loop.time() - succeeded >= CONFIRMED_SECONDS:
                        raise AdmissionError("authority_unavailable") from None
                    pause = CHECK_RETRY_SECONDS
                with suppress(TimeoutError):
                    await asyncio.wait_for(stopped.wait(), timeout=max(0.0, pause))
        finally:
            if bad is not None:
                self._check_report(session_id, "ended", bad[0], loop.time() - bad[1])

    def fence_local(self, session_id: str) -> None:
        terminal = self._terminal.get(session_id)
        if terminal is not None:
            terminal.set()
            self._ended_now(session_id)

    def _ended_now(self, session_id: str) -> None:
        if session_id not in self._ended:
            try:
                self._ended[session_id] = utc(self._utc_now())
            except ValueError, TypeError, AttributeError, OverflowError:
                pass

    async def heartbeat(self) -> bool:
        """Write this owner's heartbeat; False when it holds no slot and has no entry to clear."""
        deadline = self._deadline()
        async with self._turn(deadline):
            for attempt in range(AUTHORITY_ATTEMPTS):
                current = await self._start(attempt, deadline)
                if self.owner_id not in current.known_owner_ids:
                    return False
                candidate, _now = self._candidate(current)
                try:
                    await self._replace(current, candidate, deadline=deadline)
                except AuthorityConflict:
                    continue
                return True
            raise AdmissionError("authority_conflict")

    async def sweep(self) -> list[Released]:
        """Release slots fenced 20 s ago and slots of owners not seen for 20 s (any replica)."""
        deadline = self._deadline()
        async with self._turn(deadline), asyncio.timeout_at(deadline):
            current = await self._read(deadline=deadline)
            now = self._checked_now(current)
            chosen = candidates(current.authority, now, alive=self.owner_id, ended=self._ended)
            if not chosen:
                return []
            for session_id in chosen:
                # A swept session of this owner must stop at once; its close finds it released.
                self.fence_local(session_id)
            return await release(self.repository, self._replace, now=now, chosen=chosen)

    async def mark_terminal(self, session_id: str, owner_epoch: int) -> TestSlot:
        if session_id not in self._locks:
            raise AdmissionError("stale_owner")
        self._terminal[session_id].set()
        self._ended_now(session_id)
        deadline = self._deadline()
        async with self._locks[session_id]:
            return await self._change(session_id, owner_epoch, deadline, self._ending)
