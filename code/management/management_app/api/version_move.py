"""`POST /v1/move/...` for the workflow that moves a version, mounted only if the setting is there.

Every call needs the one role of its route. Errors have a fixed code; only a file that a rule
refuses comes with plain sentences, which never repeat a value.
"""

import asyncio
import json
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import DraftConflict
from management_app.api.configuration import ERROR_CODES, problem, read_graph
from management_app.api.drafts import IMPORT_LIMIT
from management_app.api.problems import record_denial
from management_app.observability import sanitize_correlation_id
from management_app.security import IdentityService
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.issue_wording import sentences
from management_app.services.version_move import VersionMove

CHECK_ROLE, PUBLISH_ROLE = "Caller.Version.Check", "Caller.Version.Publish"


class MoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    run: Annotated[str, Field(pattern=r"^[0-9]{1,20}$")]
    number: Annotated[int, Field(ge=1, le=999_999_999)] | None = None
    file: str | None = None
    result: str | None = None
    live_etag: str | None = Field(default=None, alias="liveEtag")


def create_router(move: VersionMove, identity: IdentityService) -> APIRouter:
    router = APIRouter()

    def add(name: str, role: str) -> None:
        """One step with its role. Neither is ever read from the address of a request."""

        @router.post(f"/v1/move/{name}")
        async def step(request: Request) -> JSONResponse:
            correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
            deadline = asyncio.get_running_loop().time() + 10
            try:
                async with asyncio.timeout_at(deadline):
                    principal = await identity.verifier.verify_move(request, role=role)
                    body = MoveRequest.model_validate(await read_graph(request, IMPORT_LIMIT))
                    if name == "export":
                        answer = await move.export(principal, body.run, body.number)
                    elif body.file is None:
                        raise ValueError("file_required")
                    elif name == "check":
                        answer = await move.check(principal, body.run, body.file)
                    else:
                        answer = await move.publish(
                            principal, body.run, body.file, result=body.result, etag=body.live_etag
                        )
                    response = JSONResponse(answer)
            except HTTPException as error:
                if error.status_code in (401, 403) and move.drafts.log is not None:
                    await record_denial(move.drafts.log, correlation, None, deadline)
                known = error.status_code in ERROR_CODES
                response = problem(error.status_code if known else 503, correlation)
            except DraftConflict:
                response = problem(409, correlation)
            except ConfigurationRejected as rejected:
                codes = {issue["code"] for issue in rejected.issues}
                large = bool(codes & {"configuration_too_large", "publication_too_large"})
                response = problem(413 if large else 422, correlation, rejected.issues)
                if not large and not codes & {"file_damaged", "file_newer"}:
                    body = json.loads(bytes(response.body)) | {
                        "sentences": sentences(rejected.issues)
                    }
                    response = JSONResponse(body, 422, media_type=response.media_type)
            except ValueError:
                response = problem(422, correlation)
            except Exception:
                response = problem(503, correlation)
            response.headers["Cache-Control"] = "private, no-store"
            return response

    add("export", CHECK_ROLE)
    add("check", CHECK_ROLE)
    add("publish", PUBLISH_ROLE)
    return router
