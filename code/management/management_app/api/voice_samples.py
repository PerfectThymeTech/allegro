"""Voice sample API: `GET /v2/voices/{voice}/sample`, for managers.

The clips are files shipped with the app, one per voice. A requested voice is only looked up in the
list of those files, so it never becomes a path. Mounted only for the v2 shell. Errors are
`application/problem+json` with a fixed code.
"""

import asyncio
import os
from pathlib import Path
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import FileResponse, Response

from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.observability import sanitize_correlation_id

FOLDER = Path(__file__).parents[1] / "voice_samples"
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    404: "voice_sample_not_found",
    503: "voice_sample_unavailable",
}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...


def clips(folder: Path = FOLDER) -> dict[str, Path]:
    """The clip of each voice that has one; empty while the folder is missing."""
    try:
        entries = os.scandir(folder)
    except FileNotFoundError:
        return {}
    with entries:
        paths = (
            Path(entry.path) for entry in entries if entry.name.endswith(".wav") and entry.is_file()
        )
        return {path.stem: path for path in paths}


def _opened(folder: Path, voice: str) -> tuple[Path, os.stat_result] | None:
    """The clip and its size, opened once so that an unreadable file fails before the answer."""
    path = clips(folder).get(voice)
    if path is None:
        return None
    with path.open("rb") as file:
        return path, os.fstat(file.fileno())


def create_router(
    *, identity: IdentityPort, audit: DenialAudit, folder: Path = FOLDER
) -> APIRouter:
    router = APIRouter()

    @router.get("/v2/voices/{voice}/sample", response_class=FileResponse)
    async def sample(request: Request, voice: str) -> Response:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout_at(deadline):
                await identity.require_manager(request)
                found = await asyncio.to_thread(_opened, folder, voice)
            if found is None:
                raise HTTPException(404)
            path, size = found
            return FileResponse(
                path,
                stat_result=size,
                media_type="audio/wav",
                headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
            )
        except HTTPException as error:
            status = error.status_code if error.status_code in ERROR_CODES else 503
            if status in (401, 403):
                await record_denial(audit, correlation, None, deadline)
        except Exception:
            status = 503
        return problem_response(status, correlation, ERROR_CODES[status])

    return router
