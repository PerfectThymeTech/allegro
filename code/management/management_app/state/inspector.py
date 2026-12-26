"""What the Studio inspector adds to the editor: the open tab and the text of the header."""

from typing import Final, cast

import reflex as rx
from reflex.event import EventHandler

from management_app.services import graph_view
from management_app.state.configuration_editor import ConfigurationEditorState as Editor

AGENT_TABS: Final = ("instructions", "handovers", "tools")


class InspectorState(Editor):
    agent_tab: str = AGENT_TABS[0]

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

    @rx.event
    def open_agent_tab(self, tab: str) -> None:
        if tab in AGENT_TABS:
            self.agent_tab = tab

    @rx.event
    def delete_selected_agent(self, identifier: str) -> None:
        """Delete by today's rules and close the inspector unless they refused it."""
        cast(EventHandler, Editor.delete_agent).fn(self, identifier)
        if not self.selected_agent_id:
            self.selected_community_id = ""
