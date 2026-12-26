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
from management_app.services.configuration_validation import ACTION_LIMIT
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document, EditorServices

CHECKING = "Checking"
ADD_BUTTON = "agent-tools-add"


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
    def other_tools(self) -> Document:
        """Today's form for the configured tools that the agent doesn't have."""
        agent = self.selected_assignment
        return agent and {
            **agent,
            "tools": [tool for tool in agent["tools"] if not tool["assigned"]],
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
            self._capability_change(lambda: draft.set_action(agent, tool_id, action, permitted))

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
