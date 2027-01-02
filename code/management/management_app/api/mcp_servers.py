"""MCP server API: `POST /v2/mcp-servers/tools`, for editors in the console's own pages.

It contacts a server by its address and saves nothing. Every problem is one fixed code without text
from the server, and a name that leads to an inner address gets the same answer as an unknown one.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, ValidationError
from starlette.responses import JSONResponse

from management_app.api.capabilities import payload
from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.models.capabilities import ConfigurationModel
from management_app.observability import sanitize_correlation_id
from management_app.services.capability_gateway import McpProblem
from management_app.services.configuration_validation import encoded

# The server has 10 seconds of these; the rest is for reading the request.
TIME_LIMIT = 15.0
DENIED = {401: "authentication_required", 403: "permission_denied"}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...


class ServersPort(Protocol):
    async def server_tools(self, address: str) -> list[dict[str, Any]]: ...


class ServerAddress(ConfigurationModel):
    address: str = Field(max_length=2048)


def create_router(*, gateway: ServersPort, identity: IdentityPort, audit: DenialAudit) -> APIRouter:
    router = APIRouter()

    async def answer(
        request: Request, invalid: str, work: Callable[[bytes], Awaitable[dict[str, Any]]]
    ) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        deadline = asyncio.get_running_loop().time() + TIME_LIMIT
        try:
            async with asyncio.timeout_at(deadline):
                if request.headers.getlist("authorization"):
                    raise HTTPException(401)
                await identity.require_manager(request)
                return JSONResponse(
                    await work(encoded(await payload(request))),
                    headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                )
        except McpProblem as error:
            status, code = error.status, error.code
        except HTTPException as error:
            denied = error.status_code in DENIED
            status = error.status_code if denied else 422
            code = DENIED.get(status, invalid)
            if denied:
                await record_denial(audit, correlation, None, deadline)
        except ValidationError:
            status, code = 422, invalid
        except TimeoutError:
            status, code = 504, "mcp_too_slow"
        except Exception:
            status, code = 503, "mcp_not_reachable"
        return problem_response(status, correlation, code)

    @router.post("/v2/mcp-servers/tools")
    async def tools(request: Request) -> JSONResponse:
        async def work(body: bytes) -> dict[str, Any]:
            address = ServerAddress.model_validate_json(body).address
            return {"tools": await gateway.server_tools(address)}

        return await answer(request, "mcp_address_refused", work)

    return router
