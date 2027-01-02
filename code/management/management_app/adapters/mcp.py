"""Lists the tools of an MCP server and executes one call, over the pinned public transport.

The tool list is paged (at most 4 pages of 256) and the reviewed action must match exactly one
advertised tool; an unlisted, duplicated or paginated-away action fails with
`reviewed_mcp_action_unavailable`. What a server advertises never grants authority: the call runs
only after the capability policy authorized it. A tool of a server from the console must also be the
same as the allowed one, or the call is refused before it reaches the tool. Server log output is
discarded and results are decoded under the same size and shape limits as plain public reads. A
refused request, also one in the background, fails the call when the client closes. An editor's list
and try open the connection in the same way; the server's own instructions are never read.
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any, cast

import httpx2 as httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, PaginatedRequestParams, RequestParamsMeta, Tool
from pydantic import BaseModel, ValidationError

from management_app.adapters.public_tools import (
    CapabilityRefused,
    PublicReadTransport,
    decode_result,
)
from management_app.models.capabilities import (
    RESULT_BYTES,
    RESULT_LENGTH,
    SERVER_TOOL_LIMIT,
    TOOL_DESCRIPTION_LIMIT,
    TOOL_INPUT_LIMIT,
    same_offer,
    shown,
)
from management_app.services.capability_gateway import HeaderKey, McpProblem
from management_app.services.capability_policy import AuthorizedCapability, editor_request
from management_app.services.configuration_validation import (
    encoded,
    fits,
    invalid_schema,
    slow_schema,
)

# The inputs of a try, and whether the editor confirmed that the tool only reads.
type Attempt = tuple[dict[str, Any], bool]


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
    elif (
        tool.name != (tool.name.strip() or None)
        or slow_schema(tool.input_schema)
        or invalid_schema(tool.input_schema)
        or shown(names := "".join((tool.name, *tool.input_schema.get("properties", {})))) != names
    ):
        problem = "invalid_inputs"
    offer = {"name": tool.name, "description": description, "inputSchema": tool.input_schema}
    return offer | {"mark": mark} | ({"problem": problem} if problem else {})


def list_problem(tools: list[Tool] | None) -> str | None:
    if tools is None or len(tools) > SERVER_TOOL_LIMIT:
        return "mcp_too_many_tools"
    if not tools:
        return "mcp_no_tools"
    return None if len({tool.name for tool in tools}) == len(tools) else "mcp_not_a_server"


def try_problem(
    tools: list[Tool], name: str, inputs: dict[str, Any], confirmed: bool
) -> str | None:
    """Why an editor can't try this tool, decided before the tool is reached."""
    tool = next((offered(tool) for tool in tools if tool.name == name), None)
    if tool is None:
        return "mcp_tool_gone"
    if tool["mark"] == "changes":
        return "mcp_tool_changes_data"
    valid = "problem" not in tool and (confirmed or tool["mark"] == "reads")
    return None if valid and fits(tool["inputSchema"], inputs) else "mcp_inputs_invalid"


def repeated(key: HeaderKey | None, text: str) -> bool:
    """Whether the key is in a text, as it is or as JSON writes it."""
    secret = key.secret.get_secret_value() if key is not None else ""
    return bool(secret) and (secret in text or json.dumps(secret)[1:-1] in text)


def repeated_in(key: HeaderKey | None, parts: Sequence[BaseModel]) -> bool:
    """The same for all names, texts and numbers of an answer, however deep they are."""
    return key is not None and repeated(
        key, json.dumps([part.model_dump(mode="json") for part in parts], ensure_ascii=False)
    )


def one_text(result: CallToolResult, key: HeaderKey | None = None) -> dict[str, str]:
    """A result as an agent gets it: one text, cut at the limit, and a note if a part is missing."""
    if repeated_in(key, [result]):
        raise McpProblem("mcp_key_repeated")
    texts = [part.text for part in result.content if part.type == "text"]
    text = "\n".join(texts)
    notes = ["The tool reported an error."] if result.is_error else []
    if result.structured_content is not None:
        text = json.dumps(result.structured_content, ensure_ascii=False)
    elif len(texts) < len(result.content):
        notes.append("Parts of the result that aren't text are missing.")
    # JSON needs six bytes for each of these characters, and the limits count one.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    if repeated(key, text):
        raise McpProblem("mcp_key_repeated")
    cut = text[:RESULT_LENGTH].encode("utf-8", "ignore")[:RESULT_BYTES].decode("utf-8", "ignore")
    if cut != text:
        notes.append("The result was longer. The rest is missing.")
    return {"result": cut} | ({"note": " ".join(notes)} if notes else {})


class Session(ClientSession):
    async def validate_tool_result(self, name: str, result: CallToolResult) -> None:
        """Nobody allowed the server's schema for results, and a check of it could take long."""


class McpTransport(PublicReadTransport):
    body_limit = 512 * 1024

    @asynccontextmanager
    async def _session(
        self,
        selected: AuthorizedCapability,
        deadline: float,
        statuses: list[int],
        key: HeaderKey | None = None,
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

        async with self.pinned_client(selected, deadline, key) as client:
            client.event_hooks = {"response": [note_status]}
            async with streamable_http_client(selected.destination, http_client=client) as (
                reader,
                writer,
            ):
                async with Session(reader, writer, logging_callback=discard_server_log) as session:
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

    async def _ask(
        self,
        address: str,
        deadline: float,
        key: HeaderKey | None,
        name: str = "",
        attempt: Attempt | None = None,
    ) -> tuple[list[dict[str, Any]], CallToolResult | None]:
        """An editor's request: the tools, and a result if one is tried, or an `McpProblem`."""
        statuses: list[int] = []
        connected, found, result = False, None, None
        offers: list[dict[str, Any]] = []
        code: str | None = None
        try:
            async with asyncio.timeout_at(deadline):
                async with self._session(
                    editor_request(address), deadline, statuses, key
                ) as session:
                    connected = True
                    try:
                        found = await self._catalog(session)
                    except ValidationError:
                        connected = False
                        raise
                    code = list_problem(found)
                    if code is None and attempt is None and repeated_in(key, found or []):
                        code = "mcp_key_repeated"
                    if code is None and attempt is not None:
                        code = try_problem(found or [], name, *attempt)
                        if code is None:
                            result = await session.call_tool(name, arguments=attempt[0])
                for tool in found or [] if code is None and attempt is None else []:
                    offers.append(offered(tool))
                    await asyncio.sleep(0)  # Others go on between the checks, and the time counts.
        except Exception as error:
            if isinstance(error, TimeoutError) or asyncio.get_running_loop().time() >= deadline:
                code = "mcp_too_slow"
            elif {401, 403} & set(statuses):
                code = "mcp_sign_in_needed" if key is None else "mcp_key_refused"
            elif isinstance(error, CapabilityRefused) or connected or max(statuses or [500]) >= 500:
                code = "mcp_not_reachable"
            else:
                code = "mcp_not_a_server"
        # Raised here, because the session would wrap it in an error of its own.
        if code is not None:
            raise McpProblem(code)
        return offers, result

    async def tools(
        self, address: str, *, deadline: float, key: HeaderKey | None = None
    ) -> list[dict[str, Any]]:
        """What a server offers now, or an `McpProblem` with the reason why there is no list."""
        return (await self._ask(address, deadline, key))[0]

    async def try_tool(
        self,
        address: str,
        name: str,
        inputs: dict[str, Any],
        *,
        confirmed: bool,
        deadline: float,
        key: HeaderKey | None = None,
    ) -> dict[str, str]:
        result = (await self._ask(address, deadline, key, name, (inputs, confirmed)))[1]
        return one_text(cast(CallToolResult, result), key)

    async def execute(
        self, selected: AuthorizedCapability, *, request_id: str, deadline: float
    ) -> dict[str, Any]:
        if selected.connection_id is None:
            raise RuntimeError("reviewed_mcp_connection_required")
        changed = False
        try:
            async with asyncio.timeout_at(deadline):
                async with self._session(selected, deadline, []) as session:
                    tools = await self._catalog(session)
                    if tools is None:
                        raise ValueError("oversized_mcp_catalog")
                    found = [tool for tool in tools if tool.name == selected.action_id]
                    if selected.allowed is not None:
                        changed = len(found) != 1 or not same_offer(
                            offered(found[0]), selected.allowed
                        )
                    if changed or len(found) != 1:
                        raise ValueError("reviewed_mcp_action_unavailable")
                    meta = cast(RequestParamsMeta, {"requestId": request_id})
                    result = await session.call_tool(
                        selected.action_id, arguments=selected.inputs, meta=meta
                    )
                    if selected.allowed is not None:
                        return one_text(result)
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
            # Decided here, because the session wraps an error that is raised inside it.
            if changed:
                raise PermissionError("capability_not_allowed") from None
            # The library can report our deadline as an error of its own.
            if asyncio.get_running_loop().time() >= deadline:
                raise TimeoutError("capability_deadline_exceeded") from None
            raise RuntimeError("capability_transport_unavailable") from None
