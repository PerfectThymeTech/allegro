"""The content of one test: `GET /v2/runtime/test-revisions/{id}`, for the backend workload only.

The answer has the shape of `GET /v2/runtime/configuration`, but names one revision and is never
cached. Traces carry the route's template, never the id, and failures are fixed
`application/problem+json` codes.
"""

import asyncio
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import Document
from management_app.api.capabilities import RuntimeIdentityPort
from management_app.api.problems import problem_response
from management_app.api.runtime_configuration import ERROR_CODES
from management_app.observability import Telemetry, sanitize_correlation_id

CODES = ERROR_CODES | {404: "test_revision_not_found"}


class ContentPort(Protocol):
    async def content(self, identifier: str) -> Document | None: ...


def create_router(
    *, revisions: ContentPort, identity: RuntimeIdentityPort, telemetry: Telemetry
) -> APIRouter:
    router = APIRouter()

    @router.get("/v2/runtime/test-revisions/{revision_id}")
    async def revision(request: Request, revision_id: str) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        route = {"http.route": "/v2/runtime/test-revisions/{id}"}
        with telemetry.span("http.request", route, headers=request.headers):
            try:
                async with asyncio.timeout(10):
                    await identity.require_runtime(request)
                    if request.query_params:
                        raise HTTPException(422, "unsupported_parameters")
                    async for chunk in request.stream():
                        if chunk:
                            raise HTTPException(422, "unexpected_revision_body")
                    content = await revisions.content(revision_id)
                    if content is None:
                        raise HTTPException(404, "test_revision_not_found")
                    telemetry.event("request", "success", correlation_id=correlation)
                    return JSONResponse(
                        content,
                        headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                    )
            except HTTPException as error:
                status = error.status_code if error.status_code in CODES else 503
            except TimeoutError:
                status = 504
            except Exception:
                status = 503
            telemetry.event("request", "failure", correlation_id=correlation)
            return problem_response(status, correlation, CODES[status])

    return router
