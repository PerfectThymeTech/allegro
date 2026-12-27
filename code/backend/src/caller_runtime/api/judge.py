"""Judges one conversation of an evaluation run for the management app. Never echo any content."""

import asyncio
from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from caller_runtime.adapters.identity import JudgePermitVerifier
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.domain.judging import JudgeRefused, RefusalCode, parse_request
from caller_runtime.observability import Telemetry
from caller_runtime.services.judging import JudgeService

PATH = "/v1/evaluation/judge"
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
    "capacity_unavailable": 503,
    "upstream_unavailable": 503,
}


async def _body(request: Request) -> bytes:
    body = bytearray()
    try:
        async with asyncio.timeout(BODY_SECONDS):
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > MAX_REQUEST_BYTES:
                    raise JudgeRefused("too_long")
    except TimeoutError:
        raise JudgeRefused("invalid_request") from None
    return bytes(body)


def create_router(
    *, workload_identity: WorkloadIdentity, permits: JudgePermitVerifier, service: JudgeService
) -> APIRouter:
    router = APIRouter()

    @router.post(PATH)
    async def judge(request: Request) -> JSONResponse:
        loop = asyncio.get_running_loop()
        started, kind = loop.time(), "unknown"
        code: RefusalCode | None = None
        try:
            if request.url.scheme != "https":
                raise JudgeRefused("unauthorized")
            try:
                principal = await workload_identity.require_runtime(request)
            except Exception:
                raise JudgeRefused("unauthorized") from None
            if not isinstance(principal, str) or not principal.strip() or len(principal) > 128:
                raise JudgeRefused("unauthorized")
            raw = request.headers.get("x-judge-permit")
            if raw is None:
                raise JudgeRefused("invalid_permit")
            body = await _body(request)
            try:
                permit = permits.verify(raw, body)
            except PermissionError:
                raise JudgeRefused("invalid_permit") from None
            asked = parse_request(body)
            kind = asked.kind
            verdict, model = await service.judge(permit, asked)
            response = JSONResponse(verdict.model_dump() | {"model": model}, headers=HEADERS)
        except JudgeRefused as refusal:
            code = refusal.code
        except Exception:
            code = "upstream_unavailable"
        if code is not None:
            response = JSONResponse(
                {"error": {"code": code}}, status_code=STATUS[code], headers=HEADERS
            )
        telemetry = getattr(request.app.state, "telemetry", None)
        if isinstance(telemetry, Telemetry):
            telemetry.event(
                "evaluation.judge",
                outcome="success" if code is None else "failure",
                correlation_id=getattr(request.state, "correlation_id", None),
                reason=code or "judged",
                fields={"judge": kind},
                measurement="latency_ms",
                value=(loop.time() - started) * 1000,
            )
        return response

    return router
