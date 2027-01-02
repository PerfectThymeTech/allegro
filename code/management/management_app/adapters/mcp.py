"""Lists the tools of an MCP server and executes one call, over the pinned public transport.

The tool list is paged (at most 4 pages of 256) and the reviewed action must match exactly one
advertised tool; an unlisted, duplicated or paginated-away action fails with
`reviewed_mcp_action_unavailable`. What a server advertises never grants authority: the call runs
only after the capability policy authorized it. Server log output is discarded and results are
decoded under the same size and shape limits as plain public reads. A refused request, also one in
the background, fails the call when the client closes. An editor's list opens the connection in the
same way; the server's own instructions are never read.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, cast

import httpx2 as httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import PaginatedRequestParams, RequestParamsMeta, Tool
from pydantic import ValidationError

from management_app.adapters.public_tools import (
    CapabilityRefused,
    PublicReadTransport,
    decode_result,
)
from management_app.models.capabilities import (
    SERVER_TOOL_LIMIT,
    TOOL_DESCRIPTION_LIMIT,
    TOOL_INPUT_LIMIT,
    server_identifier,
)
from management_app.services.capability_gateway import McpProblem
from management_app.services.capability_policy import AuthorizedCapability
from management_app.services.configuration_validation import encoded, invalid_schema


def offered(tool: Tool) -> dict[str, Any]:
    """One tool as an editor sees it: what the server says, and why it can't be chosen."""
    hints, description = tool.annotations, tool.description or ""
    mark, problem = "unknown", None
    if hints is not None and (hints.read_only_hint is False or hints.destructive_hint):
        mark = "changes"
    elif hints is not None and hints.read_only_hint:
        mark = "reads"
    inputs = json.dumps(tool.input_schema, ensure_ascii=False).encode()
    if mark == "changes":
        problem = "changes_data"
    elif (
        len(tool.name) > 128
        or len(description) > TOOL_DESCRIPTION_LIMIT
        or len(inputs) > TOOL_INPUT_LIMIT
    ):
        problem = "too_large"
    elif not tool.name or tool.name != tool.name.strip() or invalid_schema(tool.input_schema):
        problem = "invalid_inputs"
    shown = {"name": tool.name, "description": description, "inputSchema": tool.input_schema}
    return shown | {"mark": mark} | ({"problem": problem} if problem else {})


class McpTransport(PublicReadTransport):
    body_limit = 512 * 1024

    @asynccontextmanager
    async def _session(
        self, selected: AuthorizedCapability, deadline: float, statuses: list[int]
    ) -> AsyncIterator[ClientSession]:
        """The one way to a server, for a list and for a call."""
        logger = logging.getLogger("mcp")
        if not logger.handlers:
            logger.addHandler(logging.NullHandler())
        logger.propagate = False

        async def discard_server_log(*args: Any, **kwargs: Any) -> None:
            return None

        async def note_status(response: httpx.Response) -> None:
            if response.request.method == "POST":
                statuses.append(response.status_code)

        async with self.pinned_client(selected, deadline) as client:
            client.event_hooks = {"response": [note_status]}
            async with streamable_http_client(selected.destination, http_client=client) as (
                reader,
                writer,
            ):
                async with ClientSession(
                    reader, writer, logging_callback=discard_server_log
                ) as session:
                    await session.initialize()
                    yield session

    @staticmethod
    async def _catalog(session: ClientSession) -> list[Tool] | None:
        """Every tool that the server offers, or nothing if there are more than four pages."""
        tools: list[Tool] = []
        cursor = None
        seen: set[str] = set()
        for _page in range(4):
            catalog = await session.list_tools(
                params=None if cursor is None else PaginatedRequestParams(cursor=cursor)
            )
            if len(catalog.tools) > 256:
                return None
            tools += catalog.tools
            cursor = catalog.next_cursor
            if cursor is None:
                return tools
            if cursor in seen:
                raise ValueError("invalid_mcp_pagination")
            seen.add(cursor)
        return None

    async def tools(self, address: str, *, deadline: float) -> list[dict[str, Any]]:
        """What a server offers now, or an `McpProblem` with the reason why there is no list."""
        selected = AuthorizedCapability(
            tool_id="",
            action_id="",
            destination=address,
            connection_id=server_identifier(address),
            credential_ref=None,
            output_allowlist=(),
            _inputs=b"{}",
        )
        statuses: list[int] = []
        connected = False
        try:
            async with asyncio.timeout_at(deadline):
                async with self._session(selected, deadline, statuses) as session:
                    connected = True
                    try:
                        tools = await self._catalog(session)
                    except ValidationError:
                        connected = False
                        raise
        except Exception as error:
            if isinstance(error, TimeoutError) or asyncio.get_running_loop().time() >= deadline:
                code = "mcp_too_slow"
            elif {401, 403} & set(statuses):
                code = "mcp_sign_in_needed"
            elif isinstance(error, CapabilityRefused) or connected or max(statuses or [500]) >= 500:
                code = "mcp_not_reachable"
            else:
                code = "mcp_not_a_server"
            raise McpProblem(code) from None
        if tools is None or len(tools) > SERVER_TOOL_LIMIT:
            raise McpProblem("mcp_too_many_tools")
        if not tools:
            raise McpProblem("mcp_no_tools")
        if len({tool.name for tool in tools}) != len(tools):
            raise McpProblem("mcp_not_a_server")
        return [offered(tool) for tool in tools]

    async def execute(
        self, selected: AuthorizedCapability, *, request_id: str, deadline: float
    ) -> dict[str, Any]:
        if selected.connection_id is None:
            raise RuntimeError("reviewed_mcp_connection_required")
        try:
            async with asyncio.timeout_at(deadline):
                async with self._session(selected, deadline, []) as session:
                    tools = await self._catalog(session)
                    if tools is None:
                        raise ValueError("oversized_mcp_catalog")
                    if sum(tool.name == selected.action_id for tool in tools) != 1:
                        raise ValueError("reviewed_mcp_action_unavailable")
                    meta = cast(RequestParamsMeta, {"requestId": request_id})
                    result = await session.call_tool(
                        selected.action_id, arguments=selected.inputs, meta=meta
                    )
                    if result.is_error:
                        raise ValueError("mcp_action_failed")
                    if result.structured_content is not None:
                        return decode_result(encoded(result.structured_content))
                    if len(result.content) == 1 and result.content[0].type == "text":
                        return decode_result(result.content[0].text.encode("utf-8"))
                    raise ValueError("unsupported_mcp_result")
        except TimeoutError:
            raise
        except Exception:
            # The library can report our deadline as an error of its own.
            if asyncio.get_running_loop().time() >= deadline:
                raise TimeoutError("capability_deadline_exceeded") from None
            raise RuntimeError("capability_transport_unavailable") from None
