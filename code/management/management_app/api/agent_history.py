"""Agent history API: `GET /v2/agents/{id}/revisions`, for managers.

It lists the published revisions that changed one agent, newest first, by following the record that
every revision keeps for each agent (`publication.agentStamps`). It only reads and is mounted only
for the v2 shell. Answers and errors contain no configuration content and no account identifiers.
"""

import asyncio
import re
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import Document, Publication
from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.observability import sanitize_correlation_id

PAGE_SIZE = 10
# Revisions read at once where a revision has no record for the agent.
SEARCH_SIZE = 50
NUMBER = re.compile(r"[1-9][0-9]{0,8}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    422: "invalid_revision_request",
    503: "configuration_unavailable",
}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...


class RepositoryPort(Protocol):
    async def read_active(self) -> Publication | None: ...

    async def list_revisions(
        self, *, before: int, limit: int, exclude: str = ""
    ) -> list[Document]: ...


def _before(request: Request) -> int | None:
    items = request.query_params.multi_items()
    if not items:
        return None
    if len(items) > 1 or items[0][0] != "before" or not NUMBER.fullmatch(items[0][1]):
        raise HTTPException(422)
    return int(items[0][1])


def _contains(revision: Document, agent_id: str) -> bool:
    return any(agent["agentId"] == agent_id for agent in revision["agents"])


def _stamp(revision: Document, agent_id: str) -> Document | None:
    stamps = (revision.get("publication") or {}).get("agentStamps") or {}
    stamp: Document | None = stamps.get(agent_id)
    return stamp


async def _older(repository: RepositoryPort, number: int, limit: int) -> list[Document]:
    """Return the revisions before a number, newest first."""
    if number <= 1:
        return []
    found = await repository.list_revisions(before=number, limit=limit)
    # Numbers have no gaps, so another number means that the history can't be trusted.
    if [item["revisionNumber"] for item in found] != list(
        range(number - 1, max(number - 1 - limit, 0), -1)
    ):
        raise HTTPException(503)
    return found


async def _last_change(
    repository: RepositoryPort, revision: Document, agent_id: str
) -> tuple[Document, Document | None]:
    """Return the last change up to a revision, and the revision before it if it has the agent."""
    pending: list[Document] = []
    while (stamp := _stamp(revision, agent_id)) is None:
        # Without a record only the creation is known: the first revision that has the agent.
        if not pending:
            pending = await _older(repository, revision["revisionNumber"], SEARCH_SIZE)
        if not pending or not _contains(pending[0], agent_id):
            return {
                "number": revision["revisionNumber"],
                "publishedAt": revision["createdAt"],
                "author": (revision.get("publication") or {}).get("publishedByName") or "",
                "created": True,
            }, None
        revision = pending.pop(0)
    if stamp["revisionNumber"] > revision["revisionNumber"]:
        raise HTTPException(503)
    older = await _older(repository, stamp["revisionNumber"], 1)
    previous = older[0] if older and _contains(older[0], agent_id) else None
    return {
        "number": stamp["revisionNumber"],
        "publishedAt": stamp["changedAt"],
        "author": stamp.get("changedByName") or "",
        "created": previous is None,
    }, previous


def create_router(
    *, repository: RepositoryPort, identity: IdentityPort, audit: DenialAudit
) -> APIRouter:
    if any(port is None for port in (repository, identity, audit)):
        raise ValueError("agent_history_ports_required")
    router = APIRouter()

    async def read(request: Request, agent_id: str) -> Document:
        before = _before(request)
        if not IDENTIFIER.fullmatch(agent_id):
            raise HTTPException(422)
        active = await repository.read_active()
        if active is None:
            raise HTTPException(503)
        revision: Document | None = active[0]
        if before is not None and before <= active[0]["revisionNumber"]:
            revision = next(iter(await _older(repository, before, 1)), None)
        if revision is not None and not _contains(revision, agent_id):
            revision = None
        entries: list[Document] = []
        while revision is not None and len(entries) < PAGE_SIZE:
            entry, revision = await _last_change(repository, revision, agent_id)
            entries.append(entry)
        return {"revisions": entries, "next": entries[-1]["number"] if revision else None}

    @router.get("/v2/agents/{agent_id}/revisions")
    async def history(request: Request, agent_id: str) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout_at(deadline):
                await identity.require_manager(request)
                return JSONResponse(
                    await read(request, agent_id),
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
