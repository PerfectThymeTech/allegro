"""Bounded host recovery of committed draft receipts (FR-009).

One task per host runs a pass at start and then every `interval` seconds on one injected
clock. A pass snapshots at most `capacity` pending receipts across owners, oldest deadline
first, and attempts each in order under a hard per-attempt timeout and a hard pass budget. An
attempt reads the receipt with the host's identity binding, reads only a publish's committed
revision metadata, appends create-or-read to the audit sink and acknowledges on the receipt's
ETag. It never uses `access`, reads a draft, owner marker or configuration graph, or extends a
session or TTL. Alerts carry fixed reason codes and at most a count.

The builder of the host makes this over its `DraftStore`, and nothing here starts the task. The
in-process fixtures that start it, or that run only its teardown, end it through `teardown`.
"""

import asyncio
import contextlib
import math
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import astuple, dataclass
from typing import Literal, Protocol

from azure.cosmos.exceptions import CosmosBatchOperationError

from management_app.adapters.audit_repository import AuditIdentityConflict, DraftAuditRepository
from management_app.adapters.configuration_repository import (
    PENDING_CAPACITY,
    DraftStore,
    GuardedConfigurationRepository,
    PendingEntry,
)
from management_app.adapters.draft_repository import DraftReceiptConflict, DraftRepository
from management_app.observability import draft_alert

RETENTION_MINIMUM = 3600

Outcome = Literal["delivered", "conflict", "pending", "skipped"]
TeardownOutcome = Literal["teardown_clean", "teardown_pending", "teardown_unknown"]


class RecoveryClock(Protocol):
    def now(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...

    def timeout(self, seconds: float) -> contextlib.AbstractAsyncContextManager[None]: ...


class SystemClock:
    """Wall-clock time; the browser host passes it only to satisfy the builder's signature."""

    now: Callable[[], float] = staticmethod(time.time)
    sleep = staticmethod(asyncio.sleep)

    @staticmethod
    @contextlib.asynccontextmanager
    async def timeout(seconds: float) -> AsyncIterator[None]:
        async with asyncio.timeout(seconds):
            yield


@dataclass(frozen=True, slots=True)
class RecoveryParameters:
    """`P`, `C`, `t`, `O`, `B` and `R_min` of the FR-009 plan; refused unless they hold."""

    interval: int = 300
    capacity: int = PENDING_CAPACITY
    attempt: int = 2
    overhead: int = 12
    budget: int = 60
    retention: int = RETENTION_MINIMUM

    def __post_init__(self) -> None:
        if (
            any(type(value) is not int or value <= 0 for value in astuple(self))
            or self.capacity != PENDING_CAPACITY
            or self.retention < RETENTION_MINIMUM
            or self.budget != self.capacity * self.attempt + self.overhead
            or not self.budget < self.interval
            or not 2 * self.gap <= self.retention / 2
        ):
            raise ValueError("recovery_parameters_invalid")

    @property
    def gap(self) -> int:
        """`G`: the worst-case gap between attempts on one receipt, under S and I."""
        return self.interval + self.budget


@dataclass(frozen=True, slots=True)
class PassReport:
    outcomes: tuple[Outcome, ...] = ()
    at_risk: int = 0
    unavailable: bool = False
    overrun: bool = False


class DraftRecovery:
    def __init__(
        self,
        *,
        repository: DraftRepository,
        audit: DraftAuditRepository,
        clock: RecoveryClock,
        environment_ref: str,
        tenant_id: str,
        parameters: RecoveryParameters,
    ) -> None:
        writer = getattr(repository, "writer", None)
        if (
            not isinstance(repository, DraftRepository)
            or not isinstance(writer, GuardedConfigurationRepository)
            or not isinstance(writer.container, DraftStore)
            or not isinstance(audit, DraftAuditRepository)
            or not isinstance(parameters, RecoveryParameters)
            or not all(callable(getattr(clock, name, None)) for name in ("now", "sleep", "timeout"))
            or clock.now != repository.clock
            or not isinstance(environment_ref, str)
            or not environment_ref
            or writer.container.environment_ref != environment_ref
            or not isinstance(tenant_id, str)
            or not tenant_id
        ):
            raise ValueError("isolated_draft_host_required")
        self.repository = repository
        self.partition: DraftStore = writer.container
        self.audit = audit
        self.clock = clock
        self.environment_ref = environment_ref
        self.tenant_id = tenant_id
        self.parameters = parameters
        self._task: asyncio.Task[None] | None = None
        self.torn_down = False

    async def _attempt(self, entry: PendingEntry) -> Outcome:
        # The store's cutoff is floor(deadline); the attempt's timeout keeps every call before it.
        if int(entry.deadline) - self.clock.now() < self.parameters.attempt:
            return "skipped"
        correlation = None
        try:
            async with self.clock.timeout(self.parameters.attempt):
                stored = await self.repository.host_command(
                    self.environment_ref, self.tenant_id, entry
                )
                if stored.acknowledged:
                    return "delivered"
                receipt = stored.receipt
                correlation = receipt.correlation_id
                revision = None
                if receipt.action == "draft.publish":
                    revision = await self.partition.revision_metadata(receipt.revision_id)
                    if revision is None:
                        raise AuditIdentityConflict()
                await self.audit.append(receipt, revision=revision)
                try:
                    await self.repository.acknowledge(stored)
                except CosmosBatchOperationError as error:
                    if error.status_code != 412:
                        raise
                    current = await self.repository.host_command(
                        self.environment_ref, self.tenant_id, entry
                    )
                    if not current.acknowledged:
                        raise
                return "delivered"
        except DraftReceiptConflict, AuditIdentityConflict:
            draft_alert("conflict", correlation)
            return "conflict"
        except Exception:
            # Retryable: a timeout or store error leaves the receipt for the next pass.
            draft_alert("pending", correlation)
            return "pending"

    async def run_pass(self) -> PassReport:
        """One pass under the hard budget `B`; a failure never ends the pass early."""
        outcomes: list[Outcome] = []
        at_risk = 0
        entries: list[PendingEntry] | None = None
        try:
            async with self.clock.timeout(self.parameters.budget):
                try:
                    earliest = self.clock.now() + self.parameters.attempt
                    entries = await self.partition.pending_snapshot(
                        self.parameters.capacity,
                        urgent_window=(
                            math.ceil(earliest),
                            math.ceil(earliest + self.parameters.gap),
                        ),
                    )
                except Exception:
                    draft_alert("unavailable")
                    return PassReport(unavailable=True)
                now = self.clock.now()
                at_risk = sum(
                    1 for entry in entries if int(entry.deadline) - now < 2 * self.parameters.gap
                )
                if at_risk:
                    draft_alert("at_risk", count=at_risk)
                for entry in entries:
                    outcomes.append(await self._attempt(entry))
        except TimeoutError:
            draft_alert("overrun")
            # A snapshot still unread when the budget ran out is as unreadable as a failed one.
            return PassReport(tuple(outcomes), at_risk, unavailable=entries is None, overrun=True)
        return PassReport(tuple(outcomes), at_risk)

    async def run(self) -> None:
        """Pass at `T0`, then at each `T0 + kP`; a tick missed by a running pass is skipped."""
        interval = self.parameters.interval
        origin = self.clock.now()
        tick = 0
        while True:
            delay = origin + tick * interval - self.clock.now()
            if delay > 0:
                await self.clock.sleep(delay)
            started = self.clock.now()
            await self.run_pass()
            ended = self.clock.now()
            last = math.floor((ended - origin) / interval)
            if last > math.floor((started - origin) / interval):
                draft_alert("overrun")
            # After a jump past several ticks, this was the one catch-up pass.
            tick = last + 1

    def start(self) -> asyncio.Task[None]:
        """Start the schedule on the running loop without waiting for the first pass."""
        if self._task is not None or self.torn_down:
            raise RuntimeError("draft_recovery_started")
        self._task = asyncio.get_running_loop().create_task(self.run())
        return self._task

    async def teardown(self) -> tuple[TeardownOutcome, int | None]:
        """Stop the schedule, run one final pass and read the pending count: at most `t + B + t`.

        Emits `teardown_clean`, `teardown_pending` with the count, or `teardown_unknown` when the
        schedule would not stop, the final pass could not read its snapshot or the count is
        unreadable. A readable count never stands in for an unread snapshot. Disposal belongs to
        the fixture that owns the partition and sink, and the task can never start again.
        """
        if self.torn_down:
            raise RuntimeError("draft_recovery_torn_down")
        self.torn_down = True
        if not await self.cancel():
            draft_alert("teardown_unknown")
            return "teardown_unknown", None
        if (await self.run_pass()).unavailable:
            draft_alert("teardown_unknown")
            return "teardown_unknown", None
        try:
            async with self.clock.timeout(self.parameters.attempt):
                count = await self.partition.pending_count()
        except Exception:
            draft_alert("teardown_unknown")
            return "teardown_unknown", None
        if count == 0:
            draft_alert("teardown_clean")
            return "teardown_clean", 0
        draft_alert("teardown_pending", count=min(count, self.parameters.capacity))
        return "teardown_pending", count

    async def cancel(self) -> bool:
        """Cancel the schedule; True once it has stopped within one attempt timeout."""
        task = self._task
        if task is None:
            return True
        if task.done():
            if not task.cancelled():
                task.exception()
            return True
        task.cancel()
        try:
            async with self.clock.timeout(self.parameters.attempt):
                await asyncio.wait({task})
        except TimeoutError:
            return False
        if not task.cancelled():
            task.exception()
        return True
