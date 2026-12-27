"""The tools of the selected agent in the Studio inspector, with what their calls would meet."""

import copy
import json
from typing import Any
from urllib.parse import quote

import reflex as rx
from fastapi import FastAPI
from reflex.istate.data import SessionData
from reflex_base.registry import RegistrationContext

from management_app.services import agent_tools, graph_view
from management_app.services.configuration_validation import ACTION_LIMIT, TOOL_LIMIT
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document, EditorServices

CHECKING = "Checking"
ADD_BUTTON = "agent-tools-add"
ADD_FILTER = "agent-tools-filter"
PENDING = "agent-tools-pending"


async def _read(session: SessionData, agent_id: str) -> tuple[Document, list[str]]:
    """What is blocked for the agent, and the names of the destinations the server knows."""
    api = RegistrationContext.ensure_context().app.api_transformer
    services = getattr(getattr(api, "state", None), "editor_services", None)
    if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
        raise RuntimeError("blocked_tools_unavailable")
    path = f"/v2/agents/{quote(agent_id, safe='')}/blocked-tools"
    response = await services.request(session.session_id, session.client_token, "GET", path=path)
    if response.status_code != 200:
        raise ValueError("blocked_tools_unavailable")
    return response.json(), sorted(services.destinations)


class AgentToolsState(Editor):
    states_agent: str = ""
    states_loading: bool = False
    states_failed: bool = False
    open_tool: str = ""
    action_message: str = ""
    constraints_error: str = ""
    adding: bool = False
    tool_filter: str = ""
    # A chosen tool with several actions. It joins the draft with its first action.
    pending_tool: str = ""
    # "<count>:<element>": the count moves the focus again to an element that had it before.
    focus: str = ""
    _blocked: Document = {}
    _destinations: list[str] = []
    # Only the answer to the latest request counts.
    _states_request: int = 0

    async def _published(self) -> set[str]:
        """The tools whose publication may block something, for the selected agent."""
        key = f"Agent:agents:{self.selected_agent_id}"
        published = {
            item["toolId"] for item in self._loaded.get(key, {}).get("capabilityAssignments", [])
        }
        if self._personal and self._draft is not None:
            # Shipped builds have no personal drafts and must not load their state.
            from management_app.state.drafts import DraftState

            if any(row["key"] == key for row in (await self.get_state(DraftState)).markers):
                # The loaded draft can lack a published tool, so every tool counts as published.
                published |= {tool["toolId"] for tool in self._draft.graph["tools"]}
        return published

    @rx.var(cache=False)
    async def agent_tool_rows(self) -> list[dict[str, Any]]:
        if not self.authorized or self._draft is None or not self.selected_agent_id:
            return []
        checked = self.states_agent == self.selected_agent_id and not self.states_loading
        blocks = None
        if checked and not self.states_failed:
            blocks = agent_tools.Blocks(
                tools=frozenset(self._blocked["toolIds"]),
                connections=frozenset(self._blocked["connectionIds"]),
                actions=frozenset(
                    (item["toolId"], item["actionName"]) for item in self._blocked["assignments"]
                ),
            )
        rows = agent_tools.rows(
            # A plain copy: the models refuse the state's proxies.
            copy.deepcopy(self._draft.graph),
            self.selected_agent_id,
            reviewed=self._draft.reviewed,
            destinations=self._destinations,
            blocks=blocks,
            published=await self._published(),
        )
        given = {item["toolId"]: item for item in self._assignments()}
        for row in rows:
            row["open"] = row["id"] == self.open_tool
            row["constraints"] = json.dumps(
                given[row["id"]]["allowedInputConstraints"], sort_keys=True
            )
        return rows if checked else [{**row, "state": CHECKING, "detail": ""} for row in rows]

    @rx.var(cache=False)
    def add_refusal(self) -> str:
        """Why the agent can't get another tool."""
        used = sum(len(item["permittedActionNames"]) for item in self._assignments())
        if used < ACTION_LIMIT:
            return ""
        return f"This agent reached the limit of {ACTION_LIMIT} tools and actions."

    @rx.var(cache=False)
    def offered_tools(self) -> list[Document]:
        """The reviewed tools the agent doesn't have, each with why it can't be added."""
        if not self.authorized or self._draft is None or not self.adding:
            return []
        draft = self._draft
        assigned = {item["toolId"] for item in self._assignments()}
        configured = {tool["toolId"] for tool in draft.graph["tools"]}
        connections = {item["connectionId"] for item in draft.graph["mcpConnections"]}
        words = self.tool_filter.casefold().split()
        offered = []
        for tool in draft.reviewed.tools:
            identifier, connection, refusal = tool["toolId"], tool["mcpConnectionId"], ""
            text = f"{tool['name']} {tool['description']}".casefold()
            if identifier in assigned or not all(word in text for word in words):
                continue
            if connection is not None and connection not in connections:
                name = draft.reviewed.connection(connection)["name"]
                refusal = f"Add the connection {name} first."
            elif identifier not in configured and len(configured) >= TOOL_LIMIT:
                refusal = f"The configuration reached the limit of {TOOL_LIMIT} tools."
            elif not draft.addable_actions(identifier):
                refusal = "It has no reviewed action that can be permitted."
            offered.append(
                {
                    "id": identifier,
                    "name": tool["name"],
                    "description": tool["description"],
                    "refusal": refusal,
                }
            )
        return offered

    @rx.var(cache=False)
    def pending(self) -> Document:
        if not self.authorized or self._draft is None or not self.pending_tool:
            return {"name": "", "actions": []}
        return {
            "name": self._draft.reviewed.tool(self.pending_tool)["name"],
            "actions": self._draft.addable_actions(self.pending_tool),
        }

    def _assignments(self) -> list[Document]:
        agents = self._draft.graph["agents"] if self._draft is not None else []
        return next(
            (
                agent["capabilityAssignments"]
                for agent in agents
                if agent["agentId"] == self.selected_agent_id
            ),
            [],
        )

    def _show(self, tool_id: str) -> None:
        self.open_tool, self.action_message, self.constraints_error = tool_id, "", ""

    def _focus(self, element: str) -> None:
        self.focus = f"{int(self.focus.partition(':')[0] or 0) + 1}:{element}"

    def _allowed(self) -> bool:
        """Check the role and the rules for the agent, and forget earlier messages."""
        self._show(self.open_tool)
        return not self._refuse(
            graph_view.check_agent_change(self._editing().graph, self.selected_agent_id, "tools"),
            "tool",
        )

    @rx.event
    def close_tools(self) -> None:
        self._show("")
        self._close_adding()

    def _close_adding(self) -> None:
        self.adding, self.tool_filter, self.pending_tool = False, "", ""

    @rx.event
    def toggle_adding(self) -> None:
        opened = not self.adding and not self.pending_tool
        self._close_adding()
        self._show("")
        self.adding = opened
        self._focus(ADD_FILTER if opened else ADD_BUTTON)

    @rx.event
    def filter_tools(self, text: str) -> None:
        self.tool_filter = text

    @rx.event
    def choose_tool(self, tool_id: str) -> None:
        """Add a tool with a single action. Ask for the first action of another one."""
        if not self._allowed():
            return
        if any(item["id"] == tool_id and item["refusal"] for item in self.offered_tools):
            return
        try:
            actions = self._editing().addable_actions(tool_id)
        except ValueError:
            return
        if len(actions) == 1:
            self._add(tool_id, actions[0])
        elif actions:
            self._close_adding()
            self.pending_tool = tool_id
            self._focus(PENDING)

    @rx.event
    def choose_action(self, action: str, _permitted: bool) -> None:
        if self._allowed() and self.pending_tool:
            self._add(self.pending_tool, action)

    def _add(self, tool_id: str, action: str) -> None:
        draft, agent = self._editing(), self.selected_agent_id
        self._capability_change(lambda: draft.assign_tool(agent, tool_id, action))
        if any(item["toolId"] == tool_id for item in self._assignments()):
            self._close_adding()
            self._show(tool_id)
            self._focus(f"agent-tool-{tool_id}")

    @rx.event
    def toggle_tool(self, tool_id: str) -> None:
        self._show("" if self.open_tool == tool_id else tool_id)

    @rx.event
    def change_action(self, tool_id: str, action: str, permitted: bool) -> None:
        if not self._allowed():
            return
        given = {item["toolId"]: item["permittedActionNames"] for item in self._assignments()}
        if not permitted and given.get(tool_id) == [action]:
            self.action_message = "A tool needs at least one action. Remove the tool instead."
        elif permitted and sum(map(len, given.values())) >= ACTION_LIMIT:
            self.action_message = f"An agent can use at most {ACTION_LIMIT} actions."
        else:
            draft, agent = self._editing(), self.selected_agent_id
            self._capability_change(
                lambda: (
                    draft.permit_action(agent, tool_id, action)
                    if permitted
                    else draft.set_action(agent, tool_id, action, False)
                )
            )

    @rx.event
    def apply_constraints(self, data: dict[str, Any]) -> None:
        if not self._allowed():
            return
        try:
            self._editing().edit_constraints(
                self.selected_agent_id, str(data.get("tool", "")), str(data.get("constraints", ""))
            )
            self._changed()
        except ValueError as error:
            self.constraints_error = (
                "Enter a JSON object of at most 4096 bytes that is a valid JSON Schema."
                if str(error) == "invalid_input_constraints"
                else "The constraints can't be changed. The tool no longer matches its review."
            )

    @rx.event
    def remove_tool(self, tool_id: str) -> None:
        if not self._allowed():
            return
        tools = [item["toolId"] for item in self._assignments()]
        if tool_id not in tools:
            return
        self._editing().remove_assignment(self.selected_agent_id, tool_id)
        self._changed()
        self._show("")
        place = tools.index(tool_id)
        tools.remove(tool_id)
        self._focus(f"agent-tool-{tools[min(place, len(tools) - 1)]}" if tools else ADD_BUTTON)

    # In the background, so that a slow answer can't hold up the editor.
    @rx.event(background=True)
    async def load_states(self, agent_id: str) -> None:
        async with self:
            self._states_request += 1
            request, session = self._states_request, self.router.session
            self.states_agent, self._blocked = agent_id, {}
            self.states_loading, self.states_failed = True, False
        try:
            answer = await _read(session, agent_id)
        except Exception:
            answer = None
        async with self:
            if request != self._states_request:
                return
            self.states_loading, self.states_failed = False, answer is None
            if answer is not None:
                self._blocked, self._destinations = answer
