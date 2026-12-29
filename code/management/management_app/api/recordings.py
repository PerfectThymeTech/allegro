"""Recording request boundary: authenticated identity, private responses and audited effects."""

import asyncio
import hashlib
import re
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import suppress

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from management_app.adapters.recording_audit import Advanced, AuditUnavailable, Reservation
from management_app.adapters.recording_store import CorruptRecording
from management_app.api.audio_stream import (
    PRIVATE,
    WRITE_TIMEOUT,
    AudioStream,
    byte_range,
    decimal,
    range_headers,
)
from management_app.models.recording import RECORDING, RUN, Action, Outcome, Reason
from management_app.observability import Telemetry
from management_app.security import IdentityService
from management_app.services.recording_playback import RATE, length
from management_app.services.recordings import (
    STEP_MS,
    Actor,
    Grant,
    InvalidRunRequest,
    Recordings,
    RunGoesOn,
)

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
        self,
        action: Action,
        target: str,
        reason: Reason,
        reservation: Reservation | None,
        *,
        progressed: bool = False,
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
            # The request can fail while the owner's durable operation remains pending.
            if (
                reservation.record.checkpoint is not None
                and reservation.record.outcome == "pending"
            ):
                fields["owner_pending"] = 1
                fields["progress"] = int(progressed)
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
            error = failure(status)
            if status == 416:
                span = response.headers.get("Content-Range", "")
                if re.fullmatch(r"bytes \*/[0-9]{1,8}", span):
                    error.headers["Content-Range"] = span
            return error, FAILURES[status]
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
        *,
        valid_request: Callable[[], Awaitable[bool]] | None = None,
    ) -> Response:
        actor = None
        reservation = None
        progressed = False
        reason: Reason = "not_found"
        try:
            try:
                actor = await self._actor(request, action in {"delete", "delete_run"})
                grant = (
                    await self.service.authorize(actor, action, target, valid_request=valid_request)
                    if actor
                    else None
                )
                if grant is None:
                    response = failure(404)
                else:
                    reservation = grant.audit
                    try:
                        if action == "delete_run" and reservation.record.outcome == "success":
                            response, reason = Response(status_code=204), action
                        else:
                            response, reason = await self._perform(action, grant, operation)
                    finally:
                        progressed = (
                            reservation.record.checkpoint != grant.audit.record.checkpoint
                            or reservation.record.deleted_count != grant.audit.record.deleted_count
                        )
                        reservation = grant.audit
                    if isinstance(response, _Audio):
                        # ASGI sends the body only after dispatch has returned.
                        return response
            except InvalidRunRequest:
                response, reason = failure(400), "invalid_request"
            except RunGoesOn:
                response, reason = failure(409), "conflict"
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
                        self._event(
                            action, target, "audit_unavailable", reservation, progressed=progressed
                        )
                    else:
                        self._event(
                            action, target, "interrupted", reservation, progressed=progressed
                        )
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
            if action != "delete_run" or reservation.record.outcome != "success":
                reservation = await self.service.timed(
                    "audit", self.service.audit.complete(reservation, outcome, reason)
                )
        except Advanced as race:
            done = race.saved.record.outcome == "success"
            self._event(
                action,
                target,
                "delete_run" if done else "pending",
                race.saved,
                progressed=progressed,
            )
            return Response(status_code=204 if done else 202, headers=PRIVATE)
        except AuditUnavailable:
            self._event(action, target, "audit_unavailable", reservation, progressed=progressed)
            return failure(503)
        self._event(action, target, reason, reservation, progressed=progressed)
        response.headers.update(PRIVATE)
        return response

    async def finish_stream(self, reservation: Reservation, reason: Reason) -> Reason:
        try:
            await self.service.timed(
                "audit",
                self.service.audit.complete(
                    reservation, "success" if reason == "play" else "failure", reason
                ),
            )
        except AuditUnavailable:
            reason = "audit_unavailable"
        self._event("play", reservation.record.recording_id or "", reason, reservation)
        return reason


class _Audio(AudioStream):
    """Own the stream slot and the pending audit through the last ASGI write."""

    interrupted = "recording_stream_interrupted"

    def __init__(
        self,
        access: RecordingAccess,
        reservation: Reservation,
        chunks: AsyncGenerator[bytes],
        status: int,
        headers: dict[str, str],
        started: float,
    ) -> None:
        super().__init__(chunks, status, headers, WRITE_TIMEOUT)
        self.access, self.reservation = access, reservation
        self.started = started
        self.reason: Reason = "interrupted"

    def unavailable(self) -> Response:
        return failure(503)

    def sent(self) -> None:
        if self.started:
            metrics = self.access.service.metrics
            if metrics:
                with suppress(Exception):
                    metrics.recording_latency("first_byte", time.monotonic() - self.started)
            self.started = 0

    def ended(self, error: Exception | None) -> None:
        if error is None:
            self.reason = "play"
        elif isinstance(error, TimeoutError):
            self.reason = "timeout"
        elif not isinstance(error, OSError):
            self.reason = (
                "corrupt" if isinstance(error, CorruptRecording) else "storage_unavailable"
            )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        service = self.access.service
        if not service.playback.acquire():
            reason = await self.access.finish_stream(self.reservation, "overload")
            await failure(429 if reason == "overload" else 503)(scope, receive, send)
            return
        try:
            await super().__call__(scope, receive, send)
        finally:
            service.playback.release()
            await self.access.finish_stream(self.reservation, self.reason)


def create_router(access: RecordingAccess) -> APIRouter:
    router = APIRouter()

    # Match runs first and validate the entire decoded locator, including stray slashes.
    @router.delete("/v1/recordings/runs/{target:path}")
    async def delete_run(request: Request, target: str) -> Response:
        deadline = asyncio.get_running_loop().time() + 25

        async def empty_request() -> bool:
            if request.query_params:
                return False
            async with asyncio.timeout_at(deadline):
                async for part in request.stream():
                    if part:
                        return False
            return True

        async def advance(grant: Grant) -> Response:
            return Response(status_code=await access.service.delete_run(grant, deadline))

        try:
            async with asyncio.timeout(30):
                return await access.dispatch(
                    request, "delete_run", target, advance, valid_request=empty_request
                )
        except TimeoutError:
            return failure(503)

    @router.delete("/v1/recordings/{target:path}")
    async def delete(request: Request, target: str) -> Response:
        async def remove(grant: Grant) -> Response:
            if request.query_params:
                return failure(400)
            return Response(status_code=await access.service.delete(grant))

        return await access.dispatch(request, "delete", target, remove)

    @router.get("/v1/recordings/{target:path}/peaks")
    async def peaks(request: Request, target: str) -> Response:
        async def select(grant: Grant) -> Response:
            query = request.query_params
            if set(query) != {"track", "fromMs", "toMs"} or len(query.multi_items()) != 3:
                return failure(400)
            track, start, stop = query["track"], query["fromMs"], query["toMs"]
            if track not in {"caller", "assistant"} or not all(
                re.fullmatch("[0-9]+", value) for value in (start, stop)
            ):
                return failure(400)
            try:
                first, end = int(start), int(stop)
            except ValueError:
                return failure(400)
            if not 0 < end - first <= 600_000:
                return failure(400)
            media = grant.media
            if media is None:
                return failure(404)
            service = access.service
            if not service.playback.acquire():
                return failure(429)
            try:
                values = await service.peaks(media, track, first, end)
                return JSONResponse(
                    {
                        "track": track,
                        "durationMs": (media.samples * 1000 + RATE - 1) // RATE,
                        "state": media.state,
                        "stepMs": STEP_MS,
                        "firstBin": first // STEP_MS,
                        "peaks": values,
                    }
                )
            finally:
                service.playback.release()

        return await access.dispatch(request, "peaks", target, select)

    @router.get("/v1/recordings/{target:path}/audio")
    async def audio(request: Request, target: str) -> Response:
        started = time.monotonic()

        async def play(grant: Grant) -> Response:
            query = request.query_params
            track = query.get("track", "both")
            start = query.get("startMs", "0")
            if (
                set(query) - {"track", "startMs"}
                or len(query.multi_items()) != len(query)
                or track not in {"caller", "assistant", "both"}
                or not re.fullmatch("[0-9]+", start)
            ):
                return failure(400)
            media = grant.media
            if media is None:
                return failure(404)
            headers = {
                "X-Recording-State": media.state,
                "X-Recording-Incomplete": "false" if media.state == "complete" else "true",
            }
            if not media.samples:
                return Response(status_code=204, headers=headers)
            offset = decimal(start)
            size = length(media, offset)
            ranges = request.headers.getlist("range")
            span = byte_range(ranges, size)
            if span is None:
                return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
            first, stop = span
            headers |= range_headers(ranges, first, stop, size)
            service = access.service
            chunks = service.playback.chunks(service, media, track, offset, first, stop)
            return _Audio(access, grant.audit, chunks, 206 if ranges else 200, headers, started)

        return await access.dispatch(request, "play", target, play)

    return router
