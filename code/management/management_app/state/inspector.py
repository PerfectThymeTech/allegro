"""What the Studio inspector adds to the editor: the open tab and the text of the header."""

from typing import Final, cast

import reflex as rx
from reflex.event import EventHandler

from management_app.services import graph_view
from management_app.services.draft_changes import targets
from management_app.services.handover_rows import handover_rows
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document

AGENT_TABS: Final = ("instructions", "handovers", "tools", "history")
COMMUNITY_TABS: Final = ("settings", "connections")
COMMUNITY_WORDS: Final = {
    "invalid": "Community invalid",
    "unreachable": "Community unreachable",
    "disabled": "Community disabled",
}


def _count(number: int, noun: str) -> str:
    """For example "2 tools"; nothing for zero, so the label is hidden."""
    return f"{number} {noun}{'' if number == 1 else 's'}" if number else ""


class InspectorState(Editor):
    agent_tab: str = AGENT_TABS[0]
    community_tab: str = COMMUNITY_TABS[0]

    @rx.var(cache=False)
    def agent_role(self) -> str:
        """For example "Specialist · Entry agent of Billing"."""
        if not self.authorized or self._draft is None:
            return ""
        for community in graph_view.project(self._draft.graph)["communities"]:
            if self.selected_agent_id in community["agentIds"]:
                kind = "Pre-defined" if community["fixed"] else "Specialist"
                entry = self.selected_agent_id == community["entryAgentId"]
                place = "Entry agent of" if entry else "Agent in"
                return f"{kind} · {place} {community['name']}"
        return ""

    def _graph(self) -> Document | None:
        return self._draft.graph if self.authorized and self._draft is not None else None

    @rx.var(cache=False)
    def agent_states(self) -> list[str]:
        """Why callers may not reach the agent, in words."""
        graph = self._graph()
        view = graph_view.cards(graph) if graph else {"agents": {}, "communities": {}}
        if self.selected_agent_id not in view["agents"]:
            return []
        words = ["Disabled"] if view["agents"][self.selected_agent_id]["states"] else []
        community = next(
            row["communityId"]
            for row in graph_view.project(cast(Document, graph))["communities"]
            if self.selected_agent_id in row["agentIds"]
        )
        states = view["communities"][community]["states"]
        return words + [word for state, word in COMMUNITY_WORDS.items() if state in states]

    @rx.var(cache=False)
    def agent_tools(self) -> str:
        graph = self._graph()
        card = graph_view.cards(graph)["agents"].get(self.selected_agent_id) if graph else None
        return _count(card["tools"], "tool") if card else ""

    @rx.var(cache=False)
    def agent_handovers(self) -> str:
        """The handovers that the editor can remove, whether callers are offered them or not."""
        graph = self._graph()
        rows = handover_rows(graph, self.selected_agent_id) if graph else []
        return _count(sum(row["removable"] for row in rows), "handover")

    @rx.var(cache=False)
    def agent_switch_reason(self) -> str:
        """Why a pre-defined agent can't be switched off; other rules answer the attempt."""
        graph = self._graph()
        refusal = (
            graph_view.check_agent_change(graph, self.selected_agent_id, "disable")
            if graph
            else None
        )
        return refusal[1] if refusal and refusal[0] == "predefined_agent" else ""

    @rx.var(cache=False)
    async def agent_changed(self) -> bool:
        """The agent's own settings or tools differ from the loaded or the published ones."""
        return await self._differs(f"Agent:agents:{self.selected_agent_id}")

    @rx.var(cache=False)
    def community_role(self) -> str:
        """For example "Custom community · 2 agents"."""
        graph = self._graph()
        for community in graph_view.project(graph)["communities"] if graph else []:
            if community["communityId"] == self.selected_community_id:
                kind = "Default" if community["fixed"] else "Custom"
                agents = _count(len(community["agentIds"]), "agent") or "No agents"
                return f"{kind} community · {agents}"
        return ""

    @rx.var(cache=False)
    def community_states(self) -> list[str]:
        """Whether Routing offers a custom community, and what keeps callers out of it."""
        graph = self._graph()
        row = self.selected_community_row
        if graph is None or not row:
            return []
        states = graph_view.cards(graph)["communities"][self.selected_community_id]["states"]
        words = [state.capitalize() for state in COMMUNITY_WORDS if state in states]
        return ["Routable", *words] if row["routable"] else words

    @rx.var(cache=False)
    async def community_changed(self) -> bool:
        """The community's own settings differ; its connections and agents don't count."""
        return await self._differs(f"Community:communities:{self.selected_community_id}")

    async def _differs(self, key: str) -> bool:
        graph = self._graph()
        current = targets(graph).get(key) if graph else None
        if current is None:
            return False
        # The editor removes an emptied text; a stored empty one means the same.
        loaded = {name: value for name, value in self._loaded.get(key, {}).items() if value != ""}
        current = {name: value for name, value in current.items() if value != ""}
        if current != loaded:
            return True
        if not self._personal:
            return False
        # Shipped builds have no personal drafts and must not load their state.
        from management_app.state.drafts import DraftState

        return any(row["key"] == key for row in (await self.get_state(DraftState)).markers)

    @rx.event
    def open_agent_tab(self, tab: str) -> None:
        if tab in AGENT_TABS:
            self.agent_tab = tab

    @rx.event
    def open_community_tab(self, tab: str) -> None:
        if tab in COMMUNITY_TABS:
            self.community_tab = tab

    @rx.event
    def delete_selected_agent(self, identifier: str) -> None:
        """Delete by today's rules and close the inspector unless they refused it."""
        cast(EventHandler, Editor.delete_agent).fn(self, identifier)
        if not self.selected_agent_id:
            self.selected_community_id = ""
