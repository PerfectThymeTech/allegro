"""MCP server API: `POST /v2/mcp-servers/tools` and `/try`, for editors in the console's own pages.

Both contact a server by its address and save nothing. `/key`, `/key/delete` and `/keys` change and
list the keys of servers and never return one. Every problem is one fixed code without text
from the server, and a name that leads to an inner address gets the same answer as an unknown one.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, JsonValue, ValidationError
from starlette.responses import JSONResponse

from management_app.api.capabilities import payload
from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.models.capabilities import ConfigurationModel
from management_app.observability import sanitize_correlation_id
from management_app.services.capability_gateway import MCP_ERRORS, McpProblem, SignIn
from management_app.services.configuration_validation import encoded
from management_app.services.tool_keys import KeyDelete, KeyEntry, ToolKeys

# The server has 10 seconds of these; the rest is for reading the request.
TIME_LIMIT = 15.0
# A change of a key has 30 seconds of these, and its second audit record 2.
KEY_TIME_LIMIT = 35.0
DENIED = {401: "authentication_required", 403: "permission_denied"}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...

    def display_name(self, request: Request) -> str: ...


class ServersPort(Protocol):
    async def server_tools(self, address: str, *, sign_in: SignIn) -> list[dict[str, Any]]: ...

    async def try_tool(
        self,
        address: str,
        name: str,
        inputs: dict[str, Any],
        *,
        confirmed: bool,
        sign_in: SignIn,
    ) -> dict[str, Any]: ...


class ServerAddress(ConfigurationModel):
    address: str = Field(max_length=2048)
    sign_in: SignIn = Field(default=None, alias="signIn")


class ServerTry(ServerAddress):
    tool: str = Field(max_length=128)
    inputs: dict[str, JsonValue]
    confirmed: bool


class NoFields(ConfigurationModel):
    pass


def create_router(
    *,
    gateway: ServersPort,
    identity: IdentityPort,
    audit: DenialAudit,
    keys: ToolKeys | None = None,
) -> APIRouter:
    router = APIRouter()

    async def answer(
        request: Request,
        invalid: str,
        work: Callable[[bytes, str, str], Awaitable[dict[str, Any]]],
        *,
        limit: float = TIME_LIMIT,
        slow: str = "mcp_too_slow",
        failed: str = "mcp_not_reachable",
    ) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        deadline = asyncio.get_running_loop().time() + limit
        try:
            async with asyncio.timeout_at(deadline):
                if request.headers.getlist("authorization"):
                    raise HTTPException(401)
                actor = await identity.require_manager(request)
                return JSONResponse(
                    await work(encoded(await payload(request)), actor, correlation),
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
            status, code = MCP_ERRORS[slow], slow
        except Exception:
            status, code = MCP_ERRORS[failed], failed
        return problem_response(status, correlation, code)

    @router.post("/v2/mcp-servers/tools")
    async def tools(request: Request) -> JSONResponse:
        async def work(body: bytes, *_: str) -> dict[str, Any]:
            asked = ServerAddress.model_validate_json(body)
            return {"tools": await gateway.server_tools(asked.address, sign_in=asked.sign_in)}

        return await answer(request, "mcp_address_refused", work)

    @router.post("/v2/mcp-servers/try")
    async def try_tool(request: Request) -> JSONResponse:
        async def work(body: bytes, *_: str) -> dict[str, Any]:
            asked = ServerTry.model_validate_json(body)
            return await gateway.try_tool(
                asked.address,
                asked.tool,
                asked.inputs,
                confirmed=asked.confirmed,
                sign_in=asked.sign_in,
            )

        return await answer(request, "mcp_inputs_invalid", work)

    async def key_answer(
        request: Request,
        invalid: str,
        work: Callable[[ToolKeys, bytes, dict[str, str]], Awaitable[dict[str, Any]]],
    ) -> JSONResponse:
        async def checked(body: bytes, actor: str, correlation: str) -> dict[str, Any]:
            if keys is None:
                raise McpProblem("mcp_keys_off")
            who = {"actor": actor, "by": identity.display_name(request), "correlation": correlation}
            return await work(keys, body, who)

        store = "mcp_key_store"
        return await answer(
            request, invalid, checked, limit=KEY_TIME_LIMIT, slow=store, failed=store
        )

    @router.post("/v2/mcp-servers/key")
    async def enter_key(request: Request) -> JSONResponse:
        async def work(keys: ToolKeys, body: bytes, who: dict[str, str]) -> dict[str, Any]:
            return await keys.change(KeyEntry.model_validate_json(body), **who)

        return await key_answer(request, "mcp_key_invalid", work)

    @router.post("/v2/mcp-servers/key/delete")
    async def delete_key(request: Request) -> JSONResponse:
        async def work(keys: ToolKeys, body: bytes, who: dict[str, str]) -> dict[str, Any]:
            return await keys.change(KeyDelete.model_validate_json(body), **who)

        return await key_answer(request, "mcp_address_refused", work)

    @router.post("/v2/mcp-servers/keys")
    async def list_keys(request: Request) -> JSONResponse:
        async def work(keys: ToolKeys, body: bytes, _: dict[str, str]) -> dict[str, Any]:
            NoFields.model_validate_json(body)
            return {"keys": await keys.list()}

        return await key_answer(request, "mcp_key_invalid", work)

    return router
