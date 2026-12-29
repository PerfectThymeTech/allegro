"""The selected item in the Studio inspector: a header, tabs and the open tab.

Each tab is one function in its own module. Every control and rule is that of the legacy page.
Closed tabs stay mounted, so input that isn't applied yet survives a tab change; each tab is
keyed by its item, so it never carries over to another one.
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.components import Choice, chip, icon_tile, switch
from management_app.components import tabs as tab_bar
from management_app.components.studio import StudioMove
from management_app.pages.agents import ENABLE_AGENT, delete_control
from management_app.pages.communities import ENABLE_COMMUNITY, delete_community_control
from management_app.pages.studio_inspector.community import connections_tab, settings_tab
from management_app.pages.studio_inspector.handovers import handovers_tab
from management_app.pages.studio_inspector.history import history_tab, last_published
from management_app.pages.studio_inspector.instructions import instructions_tab
from management_app.pages.studio_inspector.tools import tools_tab
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.inspector import InspectorState
from management_app.theme import var

# Only the open tab scrolls. In a very low window the tabs keep a usable height and the whole
# inspector scrolls instead.
# A label that appears above the tabs makes the open tab lower. The scroll padding keeps the
# focused control visible then.
INSPECTOR_CSS = f"""
.studio-inspector:has(> .studio-item) {{ display: flex; flex-direction: column;
  padding-bottom: {var("v-12")}; }}
.studio-inspector > header {{ flex: none; }}
.studio-item {{ flex: 1; min-height: 0; display: flex; flex-direction: column;
  gap: {var("v-12")} 12px; }}
.studio-item-header {{ flex: none; display: flex; flex-wrap: wrap; align-items: center;
  gap: {var("v-8")} 12px; }}
.studio-item-title {{ flex: 1 1 100px; min-width: 0; }}
.studio-item-labels {{ flex: none; display: flex; flex-wrap: wrap; gap: {var("v-6")} 6px; }}
.studio-item-labels:empty {{ display: none; }}
.studio-item > .allegro-tabs {{ flex: 1; min-height: 240px; display: flex;
  flex-direction: column; }}
.studio-item .allegro-tab-list {{ flex: none; }}
.studio-item [role="tabpanel"] {{ flex: 1; min-height: 0; overflow-y: auto;
  padding: {var("v-14")} 4px; scroll-padding-bottom: 48px; }}
.studio-item-footer {{ flex: none; padding-top: {var("v-10")};
  border-top: 1px solid {var("line")}; }}
"""

DELETE = cast(EventHandler, InspectorState.delete_selected_agent)
AGENT_CHOICES = (
    Choice("instructions", "Instructions"),
    Choice("handovers", "Handovers"),
    Choice("tools", "Tools"),
    Choice("history", "History"),
)

COMMUNITY_CHOICES = (Choice("settings", "Settings"), Choice("connections", "Connections"))


def _state(word: rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.match(
            word,
            ("Disabled", chip(word, size="sm")),
            ("Routable", chip(word, variant="ok", size="sm")),
            ("Invalid", "Community invalid", chip(word, variant="danger", size="sm")),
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
            StudioMove.create(item="a-" + identifier),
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


def _community() -> rx.Component:
    community: ObjectVar[dict[str, Any]] = Editor.selected_community_row
    identifier = community["communityId"].to(str)
    panels = {"settings": settings_tab(), "connections": connections_tab()}
    return cast(
        rx.Component,
        rx.el.section(
            rx.el.div(
                icon_tile("i-layers"),
                rx.el.div(
                    rx.heading(community["name"].to(str), size="3"),
                    rx.text(InspectorState.community_role, size="1", color=var("fg-muted")),
                    class_name="studio-item-title",
                ),
                switch(
                    "Enabled",
                    community["enabled"].to(bool),
                    on_change=ENABLE_COMMUNITY(identifier),
                ),
                delete_community_control(community),
                class_name="studio-item-header",
            ),
            rx.el.div(
                rx.cond(
                    InspectorState.community_changed,
                    chip("Changed in draft", variant="draft", size="sm"),
                ),
                rx.foreach(InspectorState.community_states, _state),
                class_name="studio-item-labels",
            ),
            StudioMove.create(item="c-" + identifier),
            tab_bar(
                "Community settings",
                COMMUNITY_CHOICES,
                InspectorState.community_tab,
                panels={key: rx.el.div(panel, key=identifier) for key, panel in panels.items()},
                on_change=InspectorState.open_community_tab,
                keep_mounted=True,
            ),
            data_testid="community-settings",
            aria_label="Community settings",
            class_name="studio-item",
        ),
    )


def _default_community() -> rx.Component:
    default: ObjectVar[dict[str, Any]] = Editor.selected_default
    return cast(
        rx.Component,
        rx.el.section(
            rx.el.div(
                icon_tile("i-layers"),
                rx.el.div(
                    rx.heading(default["name"].to(str), size="3"),
                    rx.text(InspectorState.community_role, size="1", color=var("fg-muted")),
                    class_name="studio-item-title",
                ),
                chip("Fixed", size="sm", icon="i-lock"),
                class_name="studio-item-header",
            ),
            StudioMove.create(item="c-" + Editor.selected_community_id),
            rx.text("Entry agent: " + default["entry"].to(str)),
            rx.cond(default["note"].to(str) != "", rx.text(default["note"].to(str))),
            rx.text(
                "Default communities are fixed: they cannot be renamed, deleted, changed or "
                "given agents.",
                color=var("fg-muted"),
            ),
            data_testid="default-settings",
            aria_label="Default community settings",
            class_name="studio-item",
        ),
    )


def selected_item() -> rx.Component:
    return cast(
        rx.Component,
        rx.match(
            Editor.selection_kind,
            ("agent", _agent()),
            ("community", _community()),
            ("default", _default_community()),
            rx.fragment(),
        ),
    )
