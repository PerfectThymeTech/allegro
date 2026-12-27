"""Revision history API: `GET /v2/revisions` and `GET /v2/revisions/{id}/changes`, for managers.

The list pages through the published revisions, live first; the changes compare two of them. Both
only read and are mounted only for the v2 shell. Like the configuration API, errors are
`application/problem+json` with a fixed code and never contain configuration content.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import Document, Publication
from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.observability import sanitize_correlation_id
from management_app.services.revision_changes import compare, revision_row

PAGE_SIZE = 20
NUMBER = re.compile(r"[1-9][0-9]{0,8}")
# Other documents of the store, such as the active pointer, are not revisions.
IDENTIFIER = re.compile(r"revision-[A-Za-z0-9-]{1,64}")
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    404: "revision_not_found",
    422: "invalid_revision_request",
    503: "configuration_unavailable",
}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...


class RepositoryPort(Protocol):
    async def read_active(self) -> Publication | None: ...

    async def read_revision(self, revision_id: str) -> Document | None: ...

    async def list_revisions(
        self, *, before: int, limit: int, exclude: str = ""
    ) -> list[Document]: ...


def _parameter(request: Request, name: str) -> str | None:
    """Return the one supported query parameter, and refuse any other or repeated one."""
    items = request.query_params.multi_items()
    if len(items) > 1 or any(key != name for key, _value in items):
        raise HTTPException(422)
    return items[0][1] if items else None


def create_router(
    *, repository: RepositoryPort, identity: IdentityPort, audit: DenialAudit
) -> APIRouter:
    if any(port is None for port in (repository, identity, audit)):
        raise ValueError("revision_ports_required")
    router = APIRouter()

    async def answer(request: Request, read: Callable[[], Awaitable[Document]]) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout_at(deadline):
                await identity.require_manager(request)
                return JSONResponse(
                    await read(),
                    headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                )
        except HTTPException as error:
            status = error.status_code if error.status_code in ERROR_CODES else 503
            if status in (401, 403):
                await record_denial(audit, correlation, None, deadline)
        except Exception:
            status = 503
        return problem_response(status, correlation, ERROR_CODES[status])

    async def live() -> Document:
        current = await repository.read_active()
        if current is None:
            raise HTTPException(503)
        return current[0]

    async def revision(identifier: str) -> Document:
        found = None
        if IDENTIFIER.fullmatch(identifier):
            found = await repository.read_revision(identifier)
        if found is None:
            raise HTTPException(404)
        return found

    @router.get("/v2/revisions")
    async def history(request: Request) -> JSONResponse:
        async def read() -> Document:
            before = _parameter(request, "before")
            if before is not None and not NUMBER.fullmatch(before):
                raise HTTPException(422)
            active = await live()
            first = [active] if before is None else []
            size = PAGE_SIZE - len(first)
            earlier = await repository.list_revisions(
                before=active["revisionNumber"] if before is None else int(before),
                limit=size + 1,
                exclude=active["id"],
            )
            shown = [*first, *earlier[:size]]
            return {
                "revisions": [revision_row(item, active["id"]) for item in shown],
                "next": shown[-1]["revisionNumber"] if len(earlier) > size else None,
            }

        return await answer(request, read)

    @router.get("/v2/revisions/{revision_id}/changes")
    async def changes(request: Request, revision_id: str) -> JSONResponse:
        async def read() -> Document:
            other = _parameter(request, "against")
            if other == revision_id:
                raise HTTPException(422)
            active = await live()
            after = await revision(revision_id)
            number = after["revisionNumber"]
            if other is None and number > 1:
                previous = await repository.list_revisions(before=number, limit=1)
                # Numbers have no gaps, so another number means that the history can't be trusted.
                if not previous or previous[0]["revisionNumber"] != number - 1:
                    raise HTTPException(503)
                other = previous[0]["id"]
            before = await revision(other) if other is not None else None
            note = (after.get("publication") or {}).get("releaseNote")
            return {
                "revision": revision_row(after, active["id"]) | ({"note": note} if note else {}),
                "against": revision_row(before, active["id"]) if before is not None else None,
                "changes": await asyncio.to_thread(compare, before, after) if before else [],
            }

        return await answer(request, read)

    return router
