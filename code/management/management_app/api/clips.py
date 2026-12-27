"""Request boundary of the audio clips: the role is checked before the first byte is read."""

import re

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect
from starlette.types import Receive, Scope, Send

from management_app.api.audio_stream import PRIVATE, AudioStream, byte_range, range_headers
from management_app.models.evaluation import EvaluationRefused
from management_app.security import IdentityService
from management_app.services.evaluation_clips import MAX_BYTES, PLAYBACKS, ClipRefused, Clips

STATUS = {
    "signed_out": 401,
    "forbidden": 403,
    "not_found": 404,
    "time_limit": 408,
    "too_large": 413,
    "damaged": 422,
    "format": 422,
    "too_long": 422,
    "busy": 429,
    "unavailable": 503,
}


def _refused(code: str) -> Response:
    return JSONResponse({"code": code}, status_code=STATUS[code], headers=PRIVATE)


class _Playback(AudioStream):
    """Hold one of the few places until the last part is sent."""

    def __init__(
        self,
        clips: Clips,
        clip_id: str,
        span: tuple[int, int],
        status: int,
        headers: dict[str, str],
    ) -> None:
        super().__init__(clips.parts(clip_id, *span), status, headers)
        self.clips = clips

    def unavailable(self) -> Response:
        return _refused("unavailable")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.clips.playing >= PLAYBACKS:
            await _refused("busy")(scope, receive, send)
            return
        self.clips.playing += 1
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.clips.playing -= 1


def create_router(
    identity: IdentityService, test_role: str | None, clips: Clips | None
) -> APIRouter:
    router = APIRouter()

    @router.post("/v1/evaluation/clips")
    async def upload(request: Request) -> Response:
        try:
            roles = identity.browser_session(request, mutation=True).principal.roles
        except HTTPException as error:
            return _refused("signed_out" if error.status_code == 401 else "forbidden")
        if identity.policy.manager_role not in roles:
            return _refused("forbidden")
        if clips is None:
            return _refused("unavailable")
        declared = request.headers.get("content-length", "")
        if declared.isdecimal() and (len(declared) > 8 or int(declared) > MAX_BYTES):
            return _refused("too_large")
        try:
            clip = await clips.add(request.stream())
        except ClipRefused as error:
            return _refused(error.code)
        except ClientDisconnect:
            return _refused("damaged")
        return JSONResponse(
            {"id": clip.id, "durationMs": clip.duration_ms}, status_code=201, headers=PRIVATE
        )

    @router.get("/v1/evaluation/clips/{clip_id}/audio")
    async def play(request: Request, clip_id: str) -> Response:
        try:
            roles = identity.browser_session(request, mutation=False).principal.roles
        except HTTPException as error:
            return _refused("signed_out" if error.status_code == 401 else "forbidden")
        if not {identity.policy.manager_role, test_role} & set(roles):
            return _refused("forbidden")
        if clips is None:
            return _refused("unavailable")
        if not re.fullmatch(r"clip-[0-9a-f]{32}", clip_id):
            return _refused("not_found")
        try:
            found = await clips.find(clip_id)
        except EvaluationRefused:
            return _refused("unavailable")
        if found is None:
            return _refused("not_found")
        asked, size = request.headers.getlist("range"), found.size
        span = byte_range(asked, size)
        if span is None:
            unmet = PRIVATE | {"Content-Range": f"bytes */{size}"}
            return Response(status_code=416, headers=unmet)
        headers = range_headers(asked, *span, size)
        return _Playback(clips, clip_id, span, 206 if asked else 200, headers)

    return router
