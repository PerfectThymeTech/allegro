"""The steps that add a public MCP server by its address (#723).

Names, descriptions and inputs come from a stranger's server. They are only shown as text, and a
problem is one of the fixed sentences here.
"""

import asyncio
import copy
import json
from contextlib import suppress
from typing import Any
from urllib.parse import urlsplit

import reflex as rx
from reflex.event import EventSpec

from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document

# The request itself ends after 15 seconds.
SECONDS = 20
PROBLEMS = {
    "mcp_servers_off": "Servers can't be added in this environment.",
    "mcp_address_refused": (
        "This address can't be used. Enter a public https address without a key."
    ),
    "mcp_sign_in_needed": "The server needs a sign-in. Only servers without one can be added.",
    "mcp_not_a_server": "There is no MCP server at this address.",
    "mcp_no_tools": "The server offers no tools.",
    "mcp_too_many_tools": "The server offers more than 128 tools, which is too many.",
    "mcp_busy": "Other editors are using servers right now. Try again in a moment.",
    "mcp_not_reachable": "The server can't be reached. Check the address.",
    "mcp_too_slow": "The server didn't answer within 10 seconds. Try again.",
    "permission_denied": "Only editors can add servers.",
}
CATALOG = "reviewedCapabilityCatalog"
FAILED = "The console can't do this right now. Try again."
# One sentence for everything that can go wrong during a try.
NO_RESULT = "The tool gave no result. Check what you entered, or try again in a moment."
MARKS = {"reads": "Only reads", "changes": "Changes data", "unknown": "Not stated"}
REASONS = {
    "changes_data": "Can't be chosen. The server says that this tool changes or deletes data.",
    "too_large": "Can't be chosen. Its description or inputs are too long.",
    "invalid_inputs": "Can't be chosen. Its inputs are no valid JSON Schema or too complex.",
}
KINDS = {"string": "text", "integer": "whole number", "boolean": "true or false"}


def _inputs(schema: Document) -> list[dict[str, str]]:
    properties, required = schema.get("properties"), schema.get("required")
    found = []
    fields = properties.items() if isinstance(properties, dict) else ()
    for index, (name, value) in enumerate(fields):
        field = value if isinstance(value, dict) else {}
        kind = str(field.get("type", "any value"))
        needed = isinstance(required, list) and name in required
        found.append(
            {
                "field": str(index),
                "needed": "yes" if needed else "",
                "name": name,
                "kind": KINDS.get(kind, kind) + (", required" if needed else ""),
                "description": str(field.get("description", "")),
            }
        )
    return found


def _entered(schema: Document, form: dict[str, Any]) -> Document:
    """Text stays text; other kinds are read as JSON, and the server's schema decides the rest."""
    inputs: Document = {}
    for field in _inputs(schema):
        value = str(form.get(field["field"], ""))
        if not value:
            continue
        inputs[field["name"]] = value
        if not field["kind"].startswith("text"):
            with suppress(ValueError):
                inputs[field["name"]] = json.loads(value)
    return inputs


class McpServersState(Editor):
    adding_server: bool = False
    server_name: str = ""
    server_address: str = ""
    connecting: bool = False
    connected: bool = False
    server_problem: str = ""
    open_offer: str = ""
    trying: bool = False
    # The result, note and time of the latest try of the open tool, or its problem.
    tried: dict[str, str] = {}
    _chosen: list[str] = []
    _offers: list[Document] = []
    # Only the answer to the latest request counts.
    _server_request: int = 0

    @rx.var(cache=False)
    def offers(self) -> list[dict[str, Any]]:
        if not self.authorized:
            return []
        return [
            {
                "index": str(index),
                "name": tool["name"],
                "mark": MARKS[tool["mark"]],
                "unmarked": tool["mark"] == "unknown",
                "reason": REASONS.get(tool.get("problem", ""), ""),
                "chosen": tool["name"] in self._chosen,
                "open": tool["name"] == self.open_offer,
                # Only for the open tool, because all of them can be half a megabyte.
                "description": tool["description"] if tool["name"] == self.open_offer else "",
                "inputs": _inputs(tool["inputSchema"]) if tool["name"] == self.open_offer else [],
            }
            for index, tool in enumerate(self._offers)
        ]

    @rx.var
    def server_host(self) -> str:
        return urlsplit(self.server_address).hostname or "" if self.connected else ""

    @rx.var
    def any_chosen(self) -> bool:
        return bool(self._chosen)

    @rx.var(cache=False)
    def saved_name(self) -> str:
        """The name of the server in the draft that has this address."""
        return str(self._saved().get("name", "")) if self.authorized and self.connected else ""

    def _saved(self) -> Document:
        servers = self._draft.graph["mcpConnections"] if self._draft is not None else []
        same = (row for row in servers if row.get("address") == self.server_address)
        return next(same, {})

    def _forget_offers(self) -> None:
        self.connecting, self.connected, self.server_problem = False, False, ""
        self._offers, self._chosen = [], []
        self._open("")

    def _open(self, name: str) -> None:
        self._server_request += 1
        self.open_offer, self.trying, self.tried = name, False, {}

    @rx.event
    def toggle_server(self) -> None:
        self._forget_offers()
        self.adding_server = not self.adding_server
        self.server_name, self.server_address = "", ""

    @rx.event
    def change_address(self) -> None:
        self._forget_offers()

    @rx.event
    def name_server(self, name: str) -> None:
        self.server_name = name

    # In the background, so that a slow server can't hold up the editor.
    @rx.event(background=True)
    async def connect_server(self, form: dict[str, Any]) -> None:
        async with self:
            if self.connecting or self.connected:
                return
            self._forget_offers()
            self.server_name = str(form.get("name", "")).strip()
            self.server_address = str(form.get("address", "")).strip()
            if not self.server_name or not self.server_address:
                self.server_problem = "Enter a name and an address."
                return
            self.connecting = True
            number = self._server_request
        answer, problem = await self._ask("tools", {"address": self.server_address})
        async with self:
            if number == self._server_request:
                self.connecting, self.server_problem = False, problem
                self.connected = not problem
                self._offers = answer.get("tools", [])
                names = {item["actionName"] for item in self._saved().get(CATALOG, [])}
                self._chosen = [
                    tool["name"]
                    for tool in self._offers
                    if tool["name"] in names and "problem" not in tool
                ]

    async def _ask(self, request: str, body: Document) -> tuple[Document, str]:
        """The answer of the console's own API, or the sentence for its problem."""
        try:
            async with self:
                services, session = self._services(), self.router.session
            response = await services.request(
                session.session_id,
                session.client_token,
                "POST",
                graph=body,
                path="/v2/mcp-servers/" + request,
                seconds=SECONDS,
            )
            answer = response.json()
        except asyncio.CancelledError:
            raise
        except Exception:
            return {}, FAILED
        if response.status_code == 200:
            return answer, ""
        return {}, PROBLEMS.get(answer.get("code"), FAILED)

    @rx.event
    def open_tool(self, name: str) -> None:
        self._open("" if self.open_offer == name else name)

    @rx.event(background=True)
    async def try_tool(self, form: dict[str, Any]) -> None:
        async with self:
            tool = next((tool for tool in self._offers if tool["name"] == self.open_offer), None)
            if self.trying or tool is None:
                return
            self.trying, self.tried, number = True, {}, self._server_request
            body = {
                "address": self.server_address,
                "tool": tool["name"],
                "inputs": _entered(tool["inputSchema"], form),
                "confirmed": "confirmed" in form,
            }
        answer, problem = await self._ask("try", body)
        async with self:
            if number != self._server_request:
                return
            self.trying = False
            self.tried = (
                {"problem": NO_RESULT}
                if problem
                else {
                    "result": answer["result"],
                    "note": answer.get("note", ""),
                    "time": f"Took {answer['durationMs'] / 1000:.1f} seconds.",
                }
            )

    @rx.event
    def choose_offer(self, name: str, chosen: bool) -> None:
        self._editing()
        allowed = [tool["name"] for tool in self._offers if "problem" not in tool]
        picked = {*self._chosen, name} if chosen else {*self._chosen} - {name}
        self._chosen = [tool for tool in allowed if tool in picked]

    @rx.event
    def save_server(self, form: dict[str, Any]) -> EventSpec | None:
        """Put the server and the chosen tools into the draft; only publishing makes them live."""
        # A plain copy: a draft can't hold the state's proxies.
        offers = [tool for tool in copy.deepcopy(self._offers) if tool["name"] in self._chosen]
        if not offers or "confirmed" not in form:
            return None
        name, address = self.server_name or self.server_host, self.server_address
        self._capability_change(lambda: self._editing().save_server(name, address, offers))
        McpServersState.toggle_server.fn(self)
        return rx.set_focus("mcp-add")
