"""Blocked tools API: `GET /v2/agents/{id}/blocked-tools`, for managers.

It lists what the permission record blocks for one agent: tools and connections, which are blocked
for every agent, and this agent's actions. It only reads and is mounted only for the v2 shell.
Answers and errors contain identifiers only, never those of another agent, who changed the record
or its version.
"""

import asyncio
import json
import re
from typing import Final, Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.models.permissions import PermissionAuthority
from management_app.observability import sanitize_correlation_id

TIME_LIMIT: Final = 10.0
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    422: "invalid_blocked_tools_request",
    503: "configuration_unavailable",
}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...


class RepositoryPort(Protocol):
    async def read_authority(self) -> dict[str, object]: ...


def create_router(
    *, repository: RepositoryPort, identity: IdentityPort, audit: DenialAudit
) -> APIRouter:
    if any(port is None for port in (repository, identity, audit)):
        raise ValueError("agent_tools_ports_required")
    router = APIRouter()

    async def read(request: Request, agent_id: str) -> dict[str, object]:
        if request.query_params or not IDENTIFIER.fullmatch(agent_id):
            raise HTTPException(422)
        record = PermissionAuthority.model_validate_json(
            json.dumps(await repository.read_authority())
        )
        return {
            "toolIds": list(record.disabled_tool_ids),
            "connectionIds": list(record.disabled_connection_ids),
            "assignments": [
                {"toolId": item.tool_id, "actionName": item.action_name}
                for item in record.revoked_assignments
                if item.agent_id == agent_id
            ],
        }

    @router.get("/v2/agents/{agent_id}/blocked-tools")
    async def blocked_tools(request: Request, agent_id: str) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + TIME_LIMIT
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
