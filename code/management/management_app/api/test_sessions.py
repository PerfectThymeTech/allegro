"""Console gateway: `POST /v1/console/tickets` and the `WS /v1/console/sessions` socket.

A signed-in manager (cookie, origin and CSRF checked) requests a short-lived ticket for text or
voice testing; the browser then opens the console socket with it (subprotocol `caller.console.v1`)
and the session relays to the backend endpoints. Tickets are single use, tied to the console
session and bounded in number, and no model or backend resource is allocated until the relay
authenticates.
"""

import asyncio
import hashlib
import json
import math
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from weakref import WeakValueDictionary

from fastapi import APIRouter, HTTPException, Request, WebSocket
from starlette.responses import JSONResponse
from starlette.websockets import WebSocketDisconnect, WebSocketState

from management_app.adapters.runtime_status_client import STATUS_SECONDS
from management_app.api.configuration import unique_object
from management_app.api.problems import problem_response
from management_app.api.status import CACHE_SECONDS
from management_app.models.test_session import (
    Authenticate,
    RecordingRequest,
    RevisionChoice,
    StartPermit,
    TicketRequest,
    TicketResponse,
    utc,
)
from management_app.observability import Telemetry, sanitize_correlation_id
from management_app.security import IdentityService, ServerSession, TestPermitSigner
from management_app.services.test_revisions import CONFLICT, Verdict

MAX_CONTROL_BYTES = 8192
ERROR_CODES = {
    401: "authentication_required",
    403: "test_permission_denied",
    409: "test_request_conflict",
    413: "test_control_too_large",
    422: "invalid_test_request",
    503: "test_unavailable",
    504: "test_deadline_exceeded",
}
# After that the copy's own expiry removes it.
COPY_CLEANUP_SECONDS = 5
REVISION_CODES = frozenset({"test_revision_rejected", "test_revision_not_found"})


@dataclass(slots=True)
class IssuedTicket:
    claims: StartPermit = field(repr=False)
    response: TicketResponse | None = field(repr=False)
    started_tick: float
    revision: RevisionChoice | None = None
    conversation_id: str | None = None
    consumed: bool = False


class RelayPort(Protocol):
    async def run(
        self,
        socket: WebSocket,
        *,
        permit: StartPermit,
        signed_permit: str,
        validate_current: Callable[[], ServerSession],
        deadline: float,
        conversation_id: str | None = None,
    ) -> None: ...


class ChoicePort(Protocol):
    async def check(
        self, choice: RevisionChoice, *, application: bool, editor: bool, session: str
    ) -> Verdict: ...

    async def record(
        self, verdict: Verdict, choice: RevisionChoice, actor: str, correlation: str
    ) -> None: ...

    async def freeze(self, copy: dict[str, Any], session: str) -> None: ...

    def require_editor(self, session: str) -> None: ...

    async def discard(self, identifier: str) -> None: ...


def create_router(
    *,
    identity: IdentityService,
    signer: TestPermitSigner,
    test_role: str,
    telemetry: Telemetry,
    utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
    monotonic: Callable[[], float],
    max_clock_skew_seconds: float,
    relay: RelayPort | None = None,
    fetch_status: Callable[[], Awaitable[dict[str, Any]]] | None = None,
    fetch_voices: Callable[[], Awaitable[dict[str, Any]]] | None = None,
    choices: ChoicePort | None = None,
) -> APIRouter:
    if (
        any(port is None for port in (identity, signer, telemetry, utc_now, monotonic))
        or not isinstance(test_role, str)
        or not test_role
        or len(test_role) > 128
        or type(max_clock_skew_seconds) not in (int, float)
        or not math.isfinite(max_clock_skew_seconds)
        or not 0 <= max_clock_skew_seconds <= 1
    ):
        raise ValueError("explicit_browser_test_ports_required")
    router = APIRouter()
    issued: dict[tuple[str, str, str], IssuedTicket] = {}
    # A repeated request waits for the first one, so both get one ticket and one audit record.
    turns: WeakValueDictionary[tuple[str, str, str], asyncio.Lock] = WeakValueDictionary()
    observed: tuple[datetime, float] | None = None
    pending = 0
    pending_by_actor: dict[str, int] = {}

    def clock() -> tuple[datetime, float]:
        nonlocal observed
        now, tick = utc(utc_now()), monotonic()
        if not math.isfinite(tick):
            raise HTTPException(503, "test_clock_unavailable")
        if observed is not None:
            previous, prior_tick = observed
            elapsed = (now - previous).total_seconds()
            if (
                elapsed < 0
                or tick < prior_tick
                or abs(elapsed - (tick - prior_tick)) > max_clock_skew_seconds
            ):
                raise HTTPException(503, "test_clock_unavailable")
        observed = now, tick
        return now, tick

    def time_left(started: datetime, started_tick: float, now: datetime, tick: float) -> float:
        return (
            min((started + timedelta(seconds=10) - now).total_seconds(), 10 - (tick - started_tick))
            - max_clock_skew_seconds
        )

    def remaining(started: datetime, started_tick: float) -> tuple[datetime, float]:
        now, tick = clock()
        budget = time_left(started, started_tick, now, tick)
        if budget <= 0:
            raise HTTPException(504, "test_deadline_exceeded")
        return now, budget

    def purge(now: datetime) -> None:
        for key, record in tuple(issued.items()):
            if record.claims.auth_expires_at <= now:
                issued.pop(key, None)
            elif now.timestamp() >= record.claims.expires_epoch:
                record.response = None

    @router.get("/v1/console/recording-availability")
    async def availability(request: Request) -> JSONResponse:
        headers = {"Cache-Control": "no-store"}
        try:
            if request.url.scheme != "https" or request.query_params:
                raise HTTPException(403, "test_permission_denied")
            if request.headers.getlist("authorization"):
                await identity.require_test_principal(request, mutation=False, test_role=test_role)
            else:
                # Same-origin browser GETs can omit Origin, unlike ticket mutations.
                origins = request.headers.getlist("origin")
                sites = request.headers.getlist("sec-fetch-site")
                if (
                    origins not in ([], [identity.policy.origin])
                    or sites not in ([], ["same-origin"])
                    or not (origins or sites)
                    or len(request.headers.getlist("cookie")) != 1
                ):
                    raise HTTPException(403, "test_permission_denied")
                session = identity.browser_session(request, mutation=False)
                if test_role not in session.principal.roles:
                    raise HTTPException(403, "test_permission_denied")
        except HTTPException as error:
            return JSONResponse(
                {"available": False}, status_code=error.status_code, headers=headers
            )
        available = False
        if fetch_status is not None:
            try:
                async with asyncio.timeout(STATUS_SECONDS):
                    voice = (await fetch_status())["voice"]
                checked_at = utc(datetime.fromisoformat(voice["checkedAt"]))
                age = (utc(utc_now()) - checked_at).total_seconds()
                available = (
                    voice.get("testRecordingAvailable") is True
                    and -max_clock_skew_seconds <= age < CACHE_SECONDS
                )
            except Exception:
                available = False
        return JSONResponse({"available": available}, headers=headers)

    @router.post("/v1/console/tickets")
    async def ticket(request: Request) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        mode, code = "text", None
        turn: asyncio.Lock | None = None
        try:
            started, started_tick = clock()
            deadline = asyncio.get_running_loop().time() + 10
            async with asyncio.timeout_at(deadline):
                session = await identity.require_test_principal(
                    request, mutation=True, test_role=test_role
                )
                now, budget = remaining(started, started_tick)
                deadline = min(deadline, asyncio.get_running_loop().time() + budget)
                if request.query_params:
                    raise HTTPException(422, "invalid_test_request")
                body = bytearray()
                async with asyncio.timeout_at(deadline):
                    async for chunk in request.stream():
                        if len(body) + len(chunk) > MAX_CONTROL_BYTES:
                            raise HTTPException(413, "test_control_too_large")
                        body.extend(chunk)
                import json

                try:
                    document = json.loads(body, object_pairs_hook=unique_object)
                    control = TicketRequest.model_validate_json(
                        json.dumps(document, allow_nan=False)
                    )
                except Exception:
                    raise HTTPException(422, "invalid_test_request") from None
                mode = control.mode
                if control.revision is not None and choices is None:
                    raise HTTPException(503, "test_unavailable")
                if control.voice is not None or control.language is not None:
                    if fetch_voices is None:
                        raise HTTPException(503, "test_unavailable")
                    try:
                        async with asyncio.timeout(STATUS_SECONDS):
                            catalog = (await fetch_voices())["supportedVoices"]
                    except TimeoutError:
                        # Only the catalog was too slow; 504 is for the limit of the request.
                        raise HTTPException(503, "test_unavailable") from None
                    if control.voice not in {None, *(voice["id"] for voice in catalog)} or (
                        control.language is not None
                        and control.language not in {voice["language"] for voice in catalog}
                    ):
                        raise HTTPException(422, "invalid_test_request")
                waiting = turns.setdefault(
                    (session.principal.tenant_id, session.principal.actor_id, control.request_id),
                    asyncio.Lock(),
                )
                await waiting.acquire()
                turn = waiting
                now, _budget = remaining(started, started_tick)
                session = await identity.require_test_principal(
                    request, mutation=True, test_role=test_role
                )
                now, _budget = remaining(started, started_tick)
                purge(now)
                principal = session.principal
                session_digest = identity.test_digest(request)
                key = principal.tenant_id, principal.actor_id, control.request_id
                previous = issued.get(key)
                if previous is not None:
                    if (
                        previous.claims.management_session_digest != session_digest
                        or previous.claims.mode != mode
                        or (previous.claims.recording is not None) != control.record
                        or previous.claims.voice != control.voice
                        or previous.claims.language != control.language
                        or previous.revision != control.revision
                        or previous.conversation_id != control.conversation_id
                        or previous.consumed
                    ):
                        if control.revision is not None and choices is not None:
                            await choices.record(
                                CONFLICT, control.revision, principal.actor_id, correlation
                            )
                        raise HTTPException(409, "test_request_conflict")
                    remaining(previous.claims.admission_started_at, previous.started_tick)
                    if previous.response is None:
                        raise HTTPException(504, "test_deadline_exceeded")
                    return JSONResponse(
                        previous.response.model_dump(mode="json", by_alias=True),
                        headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                    )
                if len(issued) >= 100:
                    raise HTTPException(503, "test_ticket_capacity")
                extension: dict[str, Any] = (
                    {"recording": RecordingRequest(v=1, requested=True, source="test_lab")}
                    if control.record
                    else {}
                )
                if control.voice is not None:
                    extension["voice"] = control.voice
                if control.language is not None:
                    extension["language"] = control.language
                if control.revision is not None and choices is not None:
                    verdict = await choices.check(
                        control.revision,
                        application=bool(request.headers.getlist("authorization")),
                        editor=identity.policy.manager_role in principal.roles,
                        session=session_digest,
                    )
                    session = await identity.require_test_principal(
                        request, mutation=True, test_role=test_role
                    )
                    principal = session.principal
                    remaining(started, started_tick)
                    await choices.record(verdict, control.revision, principal.actor_id, correlation)
                    if verdict.named is None:
                        raise HTTPException(verdict.status, verdict.code)
                    if verdict.copy is not None:
                        await choices.freeze(verdict.copy, session_digest)
                    extension["revision"] = verdict.named
                    now, _budget = remaining(started, started_tick)
                expiry = datetime.fromtimestamp(min(session.expires_at, principal.expires_at), UTC)
                claims = StartPermit(
                    iss=signer.issuer,
                    aud=signer.audience,
                    iat=int(now.timestamp()),
                    exp=min(int(now.timestamp()) + 30, int(expiry.timestamp())),
                    issuedAt=now,
                    admissionStartedAt=started,
                    admissionDeadlineUtc=started + timedelta(seconds=10),
                    tenantId=principal.tenant_id,
                    actorId=principal.actor_id,
                    mode=mode,
                    managementSessionDigest=session_digest,
                    requestId=control.request_id,
                    nonce=secrets.token_hex(32),
                    authExpiresAt=expiry,
                    **extension,
                )
                raw = signer.sign(claims)
                remaining(started, started_tick)
                response = TicketResponse(
                    permit=raw,
                    mode=mode,
                    requestId=control.request_id,
                    socketPath="/v1/console/sessions",
                    expiresAt=datetime.fromtimestamp(claims.expires_epoch, UTC),
                    admissionDeadlineUtc=claims.admission_deadline_utc,
                )
                issued[key] = IssuedTicket(
                    claims, response, started_tick, control.revision, control.conversation_id
                )
                return JSONResponse(
                    response.model_dump(mode="json", by_alias=True),
                    headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                )
        except HTTPException as error:
            status = error.status_code if error.status_code in ERROR_CODES else 503
            code = error.detail if error.detail in REVISION_CODES else None
        except TimeoutError:
            status = 504
        except Exception:
            status = 503
        finally:
            if turn is not None:
                turn.release()
        telemetry.event(
            "test.admission",
            "failure",
            mode=mode,
            reason="deadline"
            if status == 504
            else "denied"
            if status in {401, 403, 409}
            else "unavailable",
        )
        return problem_response(status, correlation, code or ERROR_CODES[status])

    @router.websocket("/v1/console/sessions")
    async def test_socket(socket: WebSocket) -> None:
        nonlocal pending
        actor_key: str | None = None
        counted = False
        copy: str | None = None
        try:
            if (
                socket.scope.get("scheme") != "wss"
                or socket.query_params
                or socket.scope.get("subprotocols", []).count("caller.console.v1") != 1
            ):
                raise PermissionError("test_permission_denied")
            session = await identity.require_test_principal(
                socket, mutation=False, test_role=test_role
            )
            principal = session.principal
            actor_key = hashlib.sha256(
                (principal.tenant_id + "\0" + principal.actor_id).encode()
            ).hexdigest()
            if pending >= 10 or pending_by_actor.get(actor_key, 0) >= 2:
                await socket.close(code=1013, reason="test_pressure")
                return
            pending += 1
            pending_by_actor[actor_key] = pending_by_actor.get(actor_key, 0) + 1
            counted = True
            now, tick = clock()
            session_digest = identity.test_digest(socket)
            # Which ticket this connection uses is known only after signing in, so the one with
            # the most time left sets the limit. The used ticket's own time is checked below.
            longest = max(
                (
                    time_left(record.claims.admission_started_at, record.started_tick, now, tick)
                    for record in issued.values()
                    if record.claims.actor_key == actor_key
                    and record.claims.management_session_digest == session_digest
                    and not record.consumed
                ),
                default=0,
            )
            if longest <= 0:
                raise PermissionError("unissued_test_permit")
            first_deadline = asyncio.get_running_loop().time() + min(3, longest)
            await socket.accept(
                subprotocol="caller.console.v1", headers=[(b"cache-control", b"no-store")]
            )
            async with asyncio.timeout_at(first_deadline):
                message = await socket.receive()
                if message["type"] == "websocket.disconnect":
                    return
                raw = message.get("text")
                if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_CONTROL_BYTES:
                    raise PermissionError("invalid_test_authentication")
                auth = Authenticate.model_validate_json(
                    json.dumps(json.loads(raw, object_pairs_hook=unique_object), allow_nan=False)
                )
                session = await identity.require_test_principal(
                    socket, mutation=False, test_role=test_role
                )
                principal = session.principal
                permit = signer.verify(
                    auth.permit,
                    management_session_digest=session_digest,
                    tenant_id=principal.tenant_id,
                    actor_id=principal.actor_id,
                )
                key = principal.tenant_id, principal.actor_id, auth.request_id
                record = issued.get(key)
                if (
                    record is None
                    or record.consumed
                    or record.claims != permit
                    or permit.request_id != auth.request_id
                ):
                    raise PermissionError("unissued_test_permit")
                now, budget = remaining(permit.admission_started_at, record.started_tick)
                record.consumed = True
                record.response = None
                drafted = record.revision is not None and record.revision.kind == "draft"
                if drafted and permit.revision is not None:
                    copy = permit.revision.id
            pending -= 1
            pending_by_actor[actor_key] -= 1
            if not pending_by_actor[actor_key]:
                pending_by_actor.pop(actor_key, None)
            counted = False
            if relay is None:
                await socket.close(code=1013, reason="test_unavailable")
                return

            held = session

            def validate_current() -> ServerSession:
                if socket.headers.getlist("authorization"):
                    # An application token was verified when the socket authenticated.
                    current = held
                    if current.expires_at <= time.time():
                        raise PermissionError("test_identity_changed")
                else:
                    current = identity.require_test_manager(
                        socket, mutation=False, test_role=test_role
                    )
                if (
                    current.principal.tenant_id != permit.tenant_id
                    or current.principal.actor_id != permit.actor_id
                    or identity.test_digest(socket) != permit.management_session_digest
                ):
                    raise PermissionError("test_identity_changed")
                if copy is not None and choices is not None:
                    choices.require_editor(session_digest)
                return current

            operation = relay.run(
                socket,
                permit=permit,
                signed_permit=auth.permit,
                validate_current=validate_current,
                deadline=asyncio.get_running_loop().time() + budget,
                **({"conversation_id": record.conversation_id} if record.conversation_id else {}),
            )
            message.clear()
            raw = ""
            del auth
            await operation
        except WebSocketDisconnect:
            pass
        except HTTPException, PermissionError, ValueError:
            if socket.application_state != WebSocketState.DISCONNECTED:
                await socket.close(code=1008, reason="test_permission_denied")
        except TimeoutError:
            if socket.application_state != WebSocketState.DISCONNECTED:
                await socket.close(code=1008, reason="test_authentication_deadline")
        except Exception:
            if socket.application_state != WebSocketState.DISCONNECTED:
                await socket.close(code=1011, reason="test_unavailable")
        finally:
            if copy is not None and choices is not None:
                try:
                    async with asyncio.timeout(COPY_CLEANUP_SECONDS):
                        await choices.discard(copy)
                except Exception:
                    telemetry.event("test.session", "failure", reason="unavailable")
            if counted:
                pending -= 1
                if actor_key is not None:
                    pending_by_actor[actor_key] -= 1
                    if not pending_by_actor[actor_key]:
                        pending_by_actor.pop(actor_key, None)

    return router
