"""Monitor durable run erasure and backstop delayed Blob expiry, independent of capture."""

import asyncio
from contextlib import suppress
from datetime import timedelta

from management_app.adapters.recording_audit import AuditUnavailable
from management_app.adapters.recording_store import Location
from management_app.models.recording import Reason
from management_app.observability import Telemetry
from management_app.services.recordings import Recordings

PASS_SECONDS = 50 * 60


class Expiry:
    def __init__(self, service: Recordings, telemetry: Telemetry) -> None:
        self.service, self.telemetry = service, telemetry
        self.cursor: str | None = None

    async def _remove(self, item: Location) -> bool:
        service = self.service
        reason: Reason = "storage_unavailable"
        reservation = None
        try:
            reservation = await service.timed(
                "audit", service.audit.expiry(item.id, item.started_at + timedelta(days=30))
            )
            if reservation.record.outcome != "pending":
                reason = "conflict"
                return False
            removed = await service.timed("store", service.store.erase(item))
            reason = "expired" if removed else "timeout"
            await service.timed(
                "audit",
                service.audit.complete(reservation, "success" if removed else "pending", reason),
            )
            return removed
        except AuditUnavailable:
            reason = "audit_unavailable"
        except Exception:
            reason = "storage_unavailable"
        finally:
            with suppress(Exception):
                self.telemetry.event(
                    "recording.deleted",
                    "success" if reason == "expired" else "failure",
                    reason=reason,
                    fields={"recording_id": item.id},
                    correlation_id=reservation.record.correlation_id if reservation else None,
                )
        return False

    async def sweep(self) -> None:
        service = self.service
        lag = 0
        reason = "complete"
        try:
            async with asyncio.timeout(PASS_SECONDS):
                while True:
                    page = await service.timed("store", service.store.page(None, self.cursor))
                    if page.invalid:
                        reason = "corrupt"
                    for item in page.items:
                        overdue = service.clock() - item.started_at - timedelta(days=30)
                        if overdue < timedelta(0):
                            continue
                        lag = max(lag, min(2**31 - 1, int(overdue.total_seconds())))
                        if not await self._remove(item):
                            reason = "storage_unavailable"
                    self.cursor = page.cursor
                    if not self.cursor:
                        break
        except TimeoutError:
            reason = "timeout"
        except Exception:
            reason = "storage_unavailable"
        with suppress(Exception):
            self.telemetry.event(
                "recording.sweep",
                "success" if reason == "complete" else "failure",
                reason=reason,
                fields={"lag_seconds": lag},
            )
        if service.metrics:
            with suppress(Exception):
                service.metrics.recording_sweep_lag(lag)

    async def check_pending(self) -> None:
        try:
            stalled = await self.service.timed("audit", self.service.audit.stalled())
        except AuditUnavailable:
            with suppress(Exception):
                self.telemetry.event("recording.run_check", "failure", reason="audit_unavailable")
        else:
            with suppress(Exception):
                self.telemetry.event(
                    "recording.run_check",
                    "success",
                    reason="complete",
                    fields={"stalled": int(stalled)},
                )

    async def _monitor(self) -> None:
        while True:
            next_check = asyncio.get_running_loop().time() + 60
            await self.check_pending()
            await asyncio.sleep(max(0, next_check - asyncio.get_running_loop().time()))

    async def _sweeps(self) -> None:
        while True:
            next_pass = asyncio.get_running_loop().time() + 3600
            await self.sweep()
            await asyncio.sleep(max(0, next_pass - asyncio.get_running_loop().time()))

    async def run(self) -> None:
        # A long expiry pass must not block the independent one-minute audit check.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._sweeps())
            tasks.create_task(self._monitor())
