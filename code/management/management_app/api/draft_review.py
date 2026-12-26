"""Read-only drafts API of the disposable editor host: `GET /draft/v1/drafts` and one draft.

Every editor may read every draft of the host. Each call checks the session and the editor role
again, and errors are `application/problem+json` that never contain draft content or a name.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import Document
from management_app.api.configuration import ERROR_CODES, problem
from management_app.observability import draft_alert, sanitize_correlation_id
from management_app.security import DraftScope
from management_app.services.draft_review import HISTORY_MAX, HISTORY_SIZE, DraftReview

NUMBER = re.compile(r"[1-9][0-9]{0,3}")
HISTORY = "history"


def _history_limit(request: Request) -> int:
    values = request.query_params.getlist(HISTORY)
    if not values:
        return HISTORY_SIZE
    if len(values) > 1 or not NUMBER.fullmatch(values[0]):
        raise HTTPException(422)
    limit = int(values[0])
    if not HISTORY_SIZE <= limit <= HISTORY_MAX:
        raise HTTPException(422)
    return limit


def create_router(service: DraftReview) -> APIRouter:
    router = APIRouter()

    async def answer(
        request: Request,
        read: Callable[[DraftScope], Awaitable[Document]],
        parameters: frozenset[str] = frozenset(),
    ) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout(10):
                scope = service.access.require(request, parameters=parameters)
                response = JSONResponse(
                    await read(scope), headers={"X-Correlation-ID": correlation}
                )
        except HTTPException as error:
            if error.status_code in (401, 403):
                draft_alert("denied")
            response = problem(
                error.status_code if error.status_code in ERROR_CODES else 503, correlation
            )
        except TimeoutError:
            response = problem(504, correlation)
        except Exception:
            response = problem(503, correlation)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @router.get("/draft/v1/drafts")
    async def drafts(request: Request) -> JSONResponse:
        async def read(scope: DraftScope) -> Document:
            return service.list(scope)

        return await answer(request, read)

    @router.get("/draft/v1/drafts/{draft_id}")
    async def draft(request: Request, draft_id: str) -> JSONResponse:
        async def read(scope: DraftScope) -> Document:
            return await service.read(scope, draft_id, limit=_history_limit(request))

        return await answer(request, read, frozenset({HISTORY}))

    return router
