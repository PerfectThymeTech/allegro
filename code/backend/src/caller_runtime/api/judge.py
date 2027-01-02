"""Judges one conversation of an evaluation run, writes a simulated caller and its next message, and
reviews a prompt, for the management app. Never echo any content."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from caller_runtime.adapters.identity import JudgePermitVerifier
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.domain.caller_turn import CallerTurnRequest, parse_turn
from caller_runtime.domain.judging import (
    JudgePermit,
    JudgeRefused,
    JudgeRequest,
    RefusalCode,
    parse_request,
)
from caller_runtime.domain.prompt_review import PromptReviewRequest, parse_review
from caller_runtime.domain.written_caller import WrittenCallerRequest, parse_conversation
from caller_runtime.observability import Telemetry
from caller_runtime.services.judging import JudgeService

PATH = "/v1/evaluation/judge"
CALLER_PATH = "/v1/evaluation/caller-turn"
WRITTEN_PATH = "/v1/evaluation/written-caller"
REVIEW_PATH = "/v1/evaluation/prompt-review"
HEADERS = {"Cache-Control": "no-store"}
MAX_REQUEST_BYTES = 1024 * 1024
BODY_SECONDS = 3
STATUS: Final[dict[RefusalCode, int]] = {
    "invalid_request": 400,
    "unauthorized": 401,
    "invalid_permit": 403,
    "trace_gone": 409,
    "trace_shortened": 409,
    "too_long": 413,
    "unusable_answer": 502,
    "refused": 502,
    "capacity_unavailable": 503,
    "upstream_unavailable": 503,
}


async def read_body(request: Request, limit: int, seconds: float) -> bytearray:
    body = bytearray()
    try:
        async with asyncio.timeout(seconds):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    raise JudgeRefused("too_long")
                body.extend(chunk)
    except TimeoutError:
        raise JudgeRefused("invalid_request") from None
    return body


async def signed_in(request: Request, workload_identity: WorkloadIdentity, header: str) -> str:
    """The permit in this header, still unchecked, of the console's identity over HTTPS."""
    if request.url.scheme != "https":
        raise JudgeRefused("unauthorized")
    try:
        principal = await workload_identity.require_runtime(request)
    except Exception:
        raise JudgeRefused("unauthorized") from None
    if not isinstance(principal, str) or not principal.strip() or len(principal) > 128:
        raise JudgeRefused("unauthorized")
    raw = request.headers.get(header)
    if raw is None:
        raise JudgeRefused("invalid_permit")
    return raw


async def permitted_body(
    request: Request,
    workload_identity: WorkloadIdentity,
    verifier: JudgePermitVerifier,
    header: str,
) -> tuple[JudgePermit, bytes]:
    """The protection of a small request: sign-in, a permit for exactly this body, the limits."""
    raw = await signed_in(request, workload_identity, header)
    body = bytes(await read_body(request, MAX_REQUEST_BYTES, BODY_SECONDS))
    try:
        permit = verifier.verify(raw, body)
    except PermissionError:
        raise JudgeRefused("invalid_permit") from None
    return permit, body


def record(
    request: Request,
    event: str,
    started: float,
    reason: str,
    *,
    success: bool,
    fields: Mapping[str, str] | None = None,
) -> None:
    telemetry = getattr(request.app.state, "telemetry", None)
    if isinstance(telemetry, Telemetry):
        telemetry.event(
            event,
            outcome="success" if success else "failure",
            correlation_id=getattr(request.state, "correlation_id", None),
            reason=reason,
            fields=fields,
            measurement="latency_ms",
            value=(asyncio.get_running_loop().time() - started) * 1000,
        )


def create_router(
    *,
    workload_identity: WorkloadIdentity,
    permits: JudgePermitVerifier,
    caller_permits: JudgePermitVerifier,
    service: JudgeService,
) -> APIRouter:
    router = APIRouter()

    async def answer[
        Asked: (JudgeRequest, CallerTurnRequest, WrittenCallerRequest, PromptReviewRequest)
    ](
        request: Request,
        verifier: JudgePermitVerifier,
        header: str,
        parse: Callable[[bytes], Asked],
        ask: Callable[[JudgePermit, Asked], Awaitable[dict[str, Any]]],
    ) -> tuple[JSONResponse, RefusalCode | None, Asked | None]:
        asked: Asked | None = None
        code: RefusalCode
        try:
            permit, body = await permitted_body(request, workload_identity, verifier, header)
            asked = parse(body)
            return JSONResponse(await ask(permit, asked), headers=HEADERS), None, asked
        except JudgeRefused as refusal:
            code = refusal.code
        except Exception:
            code = "upstream_unavailable"
        refused = JSONResponse({"error": {"code": code}}, status_code=STATUS[code], headers=HEADERS)
        return refused, code, asked

    async def ask_judge(permit: JudgePermit, asked: JudgeRequest) -> dict[str, Any]:
        verdict, model = await service.judge(permit, asked)
        return verdict.model_dump() | {"model": model}

    async def ask_caller(permit: JudgePermit, asked: CallerTurnRequest) -> dict[str, Any]:
        turn, model = await service.caller_turn(permit, asked)
        return turn.model_dump() | {"model": model}

    async def ask_written(_permit: JudgePermit, asked: WrittenCallerRequest) -> dict[str, Any]:
        return (await service.written_caller(asked)).model_dump(by_alias=True)

    async def ask_review(_permit: JudgePermit, asked: PromptReviewRequest) -> dict[str, Any]:
        return (await service.prompt_review(asked)).model_dump(by_alias=True)

    @router.post(PATH)
    async def judge(request: Request) -> JSONResponse:
        started = asyncio.get_running_loop().time()
        response, code, asked = await answer(
            request, permits, "x-judge-permit", parse_request, ask_judge
        )
        kind = {"judge": asked.kind if asked else "unknown"}
        reason = code or "judged"
        record(request, "evaluation.judge", started, reason, success=code is None, fields=kind)
        return response

    @router.post(CALLER_PATH)
    async def caller_turn(request: Request) -> JSONResponse:
        started = asyncio.get_running_loop().time()
        response, code, _ = await answer(
            request, caller_permits, "x-caller-permit", parse_turn, ask_caller
        )
        reason = code or "written"
        record(request, "evaluation.caller_turn", started, reason, success=code is None)
        return response

    @router.post(WRITTEN_PATH)
    async def written_caller(request: Request) -> JSONResponse:
        started = asyncio.get_running_loop().time()
        response, code, _ = await answer(
            request, caller_permits, "x-caller-permit", parse_conversation, ask_written
        )
        reason = code or "written"
        record(request, "evaluation.written_caller", started, reason, success=code is None)
        return response

    @router.post(REVIEW_PATH)
    async def prompt_review(request: Request) -> JSONResponse:
        started = asyncio.get_running_loop().time()
        response, code, _ = await answer(
            request, caller_permits, "x-caller-permit", parse_review, ask_review
        )
        reason = code or "reviewed"
        record(request, "evaluation.prompt_review", started, reason, success=code is None)
        return response

    return router
