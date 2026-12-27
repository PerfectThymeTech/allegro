"""Request boundary of the audio clips: the role is checked before the first byte is read."""

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from management_app.api.recordings import PRIVATE
from management_app.security import IdentityService
from management_app.services.evaluation_clips import MAX_BYTES, ClipRefused, Clips

STATUS = {
    "signed_out": 401,
    "forbidden": 403,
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


def create_router(identity: IdentityService, clips: Clips | None) -> APIRouter:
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

    return router
