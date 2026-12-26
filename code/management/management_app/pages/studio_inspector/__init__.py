"""The selected item in the Studio inspector: a header, tabs and the open tab.

Each tab is one function in its own module. Every control and rule is that of the legacy page.
Closed tabs stay mounted, so input that isn't applied yet survives a tab change; each tab is
keyed by agent, so it never carries over to another one.
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.components import Choice, chip, icon_tile, switch
from management_app.components import tabs as tab_bar
from management_app.pages.agents import ENABLE_AGENT, delete_control
from management_app.pages.community_agent import settings_panel
from management_app.pages.studio_inspector.handovers import handovers_tab
from management_app.pages.studio_inspector.history import history_tab, last_published
from management_app.pages.studio_inspector.instructions import instructions_tab
from management_app.pages.studio_inspector.tools import tools_tab
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.inspector import InspectorState
from management_app.theme import var

# Only the open tab scrolls. In a very low window the tabs keep a usable height and the whole
# inspector scrolls instead.
INSPECTOR_CSS = f"""
.studio-inspector:has(> .studio-item) {{ display: flex; flex-direction: column;
  padding-bottom: 12px; }}
.studio-inspector > header {{ flex: none; }}
.studio-item {{ flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 12px; }}
.studio-item-header {{ flex: none; display: flex; flex-wrap: wrap; align-items: center;
  gap: 8px 12px; }}
.studio-item-title {{ flex: 1 1 100px; min-width: 0; }}
.studio-item-labels {{ flex: none; display: flex; flex-wrap: wrap; gap: 6px; }}
.studio-item-labels:empty {{ display: none; }}
.studio-item > .allegro-tabs {{ flex: 1; min-height: 240px; display: flex;
  flex-direction: column; }}
.studio-item .allegro-tab-list {{ flex: none; }}
.studio-item [role="tabpanel"] {{ flex: 1; min-height: 0; overflow-y: auto; padding: 14px 4px; }}
.studio-item-footer {{ flex: none; padding-top: 10px; border-top: 1px solid {var("line")}; }}
"""

DELETE = cast(EventHandler, InspectorState.delete_selected_agent)
AGENT_CHOICES = (
    Choice("instructions", "Instructions"),
    Choice("handovers", "Handovers"),
    Choice("tools", "Tools"),
    Choice("history", "History"),
)


def _state(word: rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.match(
            word,
            ("Disabled", chip(word, size="sm")),
            ("Community invalid", chip(word, variant="danger", size="sm")),
            chip(word, variant="warn", size="sm"),
        ),
    )


def _agent_labels() -> rx.Component:
    tools, handovers = InspectorState.agent_tools, InspectorState.agent_handovers
    changed = InspectorState.agent_changed
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(changed, chip("Changed in draft", variant="draft", size="sm")),
            rx.foreach(InspectorState.agent_states, _state),
            rx.cond(tools != "", chip(tools, variant="tool", size="sm")),
            rx.cond(handovers != "", chip(handovers, size="sm", icon="i-handover")),
            class_name="studio-item-labels",
        ),
    )


def _agent() -> rx.Component:
    agent: ObjectVar[dict[str, Any]] = Editor.selected_agent_row
    identifier = agent["agentId"].to(str)
    panels = {
        "instructions": instructions_tab(),
        "handovers": handovers_tab(),
        "tools": tools_tab(),
        "history": history_tab(),
    }
    return cast(
        rx.Component,
        rx.el.section(
            rx.el.div(
                icon_tile("i-bot", tone="agent"),
                rx.el.div(
                    rx.heading(agent["name"].to(str), size="3"),
                    rx.text(InspectorState.agent_role, size="1", color=var("fg-muted")),
                    class_name="studio-item-title",
                ),
                switch(
                    "Enabled",
                    agent["enabled"].to(bool),
                    on_change=ENABLE_AGENT(identifier),
                    disabled=agent["protected"].to(bool),
                    described_by="agent-switch-reason",
                ),
                delete_control(agent, DELETE),
                class_name="studio-item-header",
            ),
            rx.cond(
                InspectorState.agent_switch_reason != "",
                rx.text(
                    InspectorState.agent_switch_reason,
                    id="agent-switch-reason",
                    size="1",
                    color=var("fg-muted"),
                ),
            ),
            _agent_labels(),
            tab_bar(
                "Agent settings",
                AGENT_CHOICES,
                InspectorState.agent_tab,
                panels={key: rx.el.div(panel, key=identifier) for key, panel in panels.items()},
                on_change=InspectorState.open_agent_tab,
                keep_mounted=True,
            ),
            rx.el.div(last_published(), class_name="studio-item-footer"),
            data_testid="agent-settings",
            aria_label="Agent settings",
            class_name="studio-item",
        ),
    )


def selected_item() -> rx.Component:
    return cast(rx.Component, rx.cond(Editor.selection_kind == "agent", _agent(), settings_panel()))
