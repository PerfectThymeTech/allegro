"""Speaks the text of a test case for the management app. Never echo any content."""

import asyncio
from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from caller_runtime.adapters.identity import JudgePermitVerifier
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.api.judge import HEADERS, STATUS, permitted_body, record
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.domain.speech import SpeechRefused, parse_request
from caller_runtime.services.speech import SpeechService

PATH: Final = "/v1/evaluation/speech"


def create_router(
    *, workload_identity: WorkloadIdentity, permits: JudgePermitVerifier, service: SpeechService
) -> APIRouter:
    router = APIRouter()

    @router.post(PATH)
    async def speech(request: Request) -> Response:
        started = asyncio.get_running_loop().time()
        kind: dict[str, str] = {}
        try:
            _, body = await permitted_body(request, workload_identity, permits, "x-speech-permit")
            sound = await service.speak(parse_request(body))
        except JudgeRefused as refusal:
            code = refusal.code
            if isinstance(refusal, SpeechRefused):
                kind = {"difference": refusal.difference}
        except Exception:
            code = "upstream_unavailable"
        else:
            record(request, "evaluation.speech", started, "spoken", success=True)
            return Response(sound, media_type="audio/pcm", headers=HEADERS)
        record(request, "evaluation.speech", started, code, success=False, fields=kind)
        error = {"code": code, **kind}
        return JSONResponse({"error": error}, status_code=STATUS[code], headers=HEADERS)

    return router
