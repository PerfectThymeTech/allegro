"""Judges how the agent sounds in one call, for the management app. Never echo any content.

A call's sound is far larger than what the other judges read. So everything that can be refused
without it is checked before it is read."""

import asyncio
import hashlib
import hmac

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from caller_runtime.adapters.identity import JudgePermitVerifier
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.api.judge import HEADERS, STATUS, record, require_console
from caller_runtime.domain.judging import JudgeRefused, RefusalCode
from caller_runtime.domain.listening import MAX_LISTEN_BYTES
from caller_runtime.services.speech_judging import ListenService

PATH = "/v1/evaluation/listen"
BODY_SECONDS = 20


def _size(request: Request) -> int:
    given = request.headers.get("content-length", "")
    if not (given.isascii() and given.isdecimal() and len(given) <= 20 and int(given)):
        raise JudgeRefused("invalid_request")
    if int(given) > MAX_LISTEN_BYTES:
        raise JudgeRefused("too_long")
    return int(given)


async def _body(request: Request, size: int) -> bytearray:
    body = bytearray()
    try:
        async with asyncio.timeout(BODY_SECONDS):
            async for chunk in request.stream():
                if len(body) + len(chunk) > size:
                    raise JudgeRefused("too_long")
                body.extend(chunk)
    except TimeoutError:
        raise JudgeRefused("invalid_request") from None
    return body


def create_router(
    *,
    workload_identity: WorkloadIdentity,
    permits: JudgePermitVerifier,
    service: ListenService,
) -> APIRouter:
    router = APIRouter()

    async def answer(request: Request) -> JSONResponse:
        await require_console(request, workload_identity)
        try:
            permit = permits.open(request.headers.get("x-listen-permit", ""))
        except PermissionError:
            raise JudgeRefused("invalid_permit") from None
        size = _size(request)
        async with service.place():
            body = await _body(request, size)
            digest = (await asyncio.to_thread(hashlib.sha256, body)).hexdigest()
            if not hmac.compare_digest(permit.body_sha256, digest):
                raise JudgeRefused("invalid_permit")
            verdict, model = await service.listen(body)
        return JSONResponse(verdict.model_dump() | {"model": model}, headers=HEADERS)

    @router.post(PATH)
    async def listen(request: Request) -> JSONResponse:
        started = asyncio.get_running_loop().time()
        code: RefusalCode | None = None
        try:
            response = await answer(request)
        except JudgeRefused as refusal:
            code = refusal.code
        except Exception:
            code = "upstream_unavailable"
        if code is not None:
            response = JSONResponse(
                {"error": {"code": code}}, status_code=STATUS[code], headers=HEADERS
            )
        record(request, "evaluation.listen", started, code or "judged", success=code is None)
        return response

    return router
