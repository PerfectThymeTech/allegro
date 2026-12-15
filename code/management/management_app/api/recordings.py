"""Recording request boundary: authenticated identity, private responses and audited effects."""

import asyncio
import hashlib
from collections.abc import Awaitable, Callable
from contextlib import suppress

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse

from management_app.adapters.recording_audit import AuditUnavailable, Reservation
from management_app.adapters.recording_store import CorruptRecording
from management_app.models.recording import RECORDING, RUN, Action, Outcome, Reason
from management_app.observability import Telemetry
from management_app.security import IdentityService
from management_app.services.recordings import Actor, Grant, Recordings

PRIVATE = {
    "Cache-Control": "private, no-store",
    "Cross-Origin-Resource-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}
FAILURES: dict[int, Reason] = {
    400: "invalid_request",
    404: "not_found",
    409: "conflict",
    416: "invalid_range",
    429: "overload",
    503: "storage_unavailable",
}


def failure(status: int) -> Response:
    return JSONResponse({"code": FAILURES[status]}, status_code=status, headers=PRIVATE)


class RecordingAccess:
    def __init__(
        self, identity: IdentityService, test_role: str, service: Recordings, telemetry: Telemetry
    ) -> None:
        self.identity, self.test_role = identity, test_role
        self.service, self.telemetry = service, telemetry

    async def _actor(self, request: Request, mutation: bool) -> Actor | None:
        headers = request.headers
        if (
            request.scope["scheme"] != "https"
            or request.method != ("DELETE" if mutation else "GET")
            or headers.getlist("origin") not in ([], [self.identity.policy.origin])
            or headers.getlist("sec-fetch-site")
            not in ([], ["same-origin"], ["same-site"], ["none"])
        ):
            return None
        try:
            if headers.getlist("authorization"):
                session = await self.identity.require_test_principal(
                    request, mutation=mutation, test_role=self.test_role
                )
            else:
                if len(headers.getlist("cookie")) != 1 or (
                    mutation and len(headers.getlist("x-csrf-token")) != 1
                ):
                    return None
                session = self.identity.browser_session(request, mutation=mutation)
        except HTTPException:
            return None
        principal = session.principal
        key = hashlib.sha256(f"{principal.tenant_id}\0{principal.actor_id}".encode()).hexdigest()
        return Actor(
            key,
            self.test_role in principal.roles,
            self.identity.policy.manager_role in principal.roles,
        )

    def _event(
        self, action: Action, target: str, reason: Reason, reservation: Reservation | None
    ) -> None:
        run = action == "delete_run"
        name = (
            "recording.run_deleted"
            if run
            else ("recording.deleted" if action == "delete" else "recording.played")
        )
        fields: dict[str, str | int] = {}
        if (RUN if run else RECORDING).fullmatch(target):
            fields["run_id" if run else "recording_id"] = target
        if run and reservation:
            fields["deleted_count"] = reservation.record.deleted_count or 0
        with suppress(Exception):
            self.telemetry.event(
                name,
                "success" if reason in {action, "pending"} else "failure",
                reason=reason,
                fields=fields,
                correlation_id=reservation.record.correlation_id if reservation else None,
            )

    async def _perform(
        self, action: Action, grant: Grant, operation: Callable[[Grant], Awaitable[Response]]
    ) -> tuple[Response, Reason]:
        response = await operation(grant)
        status = response.status_code
        if status in FAILURES:
            return failure(status), FAILURES[status]
        if action == "delete_run" and status == 202:
            return Response(status_code=202), "pending"
        if status == 204 or (action in {"play", "peaks"} and status in {200, 206}):
            return response, action
        return failure(503), "storage_unavailable"

    async def dispatch(
        self,
        request: Request,
        action: Action,
        target: str,
        operation: Callable[[Grant], Awaitable[Response]],
    ) -> Response:
        actor = None
        reservation = None
        reason: Reason = "not_found"
        try:
            try:
                actor = await self._actor(request, action in {"delete", "delete_run"})
                grant = await self.service.authorize(actor, action, target) if actor else None
                if grant is None:
                    response = failure(404)
                else:
                    reservation = grant.audit
                    if action == "delete_run" and reservation.record.outcome == "success":
                        self._event(action, target, action, reservation)
                        return Response(status_code=204, headers=PRIVATE)
                    response, reason = await self._perform(action, grant, operation)
            except AuditUnavailable:
                raise
            except asyncio.CancelledError:
                if reservation is not None:
                    try:
                        await self.service.timed(
                            "audit",
                            self.service.audit.complete(reservation, "failure", "interrupted"),
                        )
                    except AuditUnavailable:
                        self._event(action, target, "audit_unavailable", reservation)
                    else:
                        self._event(action, target, "interrupted", reservation)
                raise
            except Exception as error:
                reason = "corrupt" if isinstance(error, CorruptRecording) else "storage_unavailable"
                response = failure(503)
            if reservation is None:
                reservation = await self.service.timed(
                    "audit",
                    self.service.audit.reserve(action, target, actor.key if actor else "anonymous"),
                )
            outcome: Outcome = (
                "pending" if reason == "pending" else ("success" if reason == action else "failure")
            )
            reservation = await self.service.timed(
                "audit", self.service.audit.complete(reservation, outcome, reason)
            )
        except AuditUnavailable:
            self._event(action, target, "audit_unavailable", reservation)
            return failure(503)
        self._event(action, target, reason, reservation)
        response.headers.update(PRIVATE)
        return response
