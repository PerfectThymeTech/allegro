"""Agent Studio at `/studio` in the v2 console: the canvas with the settings beside it.

The page fills the window below the top bar. The studio bar holds the view, the status and the
actions. The outline opens from the toolbar at the left of the canvas and the inspector shows the
settings of the selected item, or Tools when nothing is selected. New items come from the Add menu
(`components/studio_menu.py`). All panels, rules and events are those of the legacy page
(`community_agent.py`).
"""

from typing import Any, cast

import reflex as rx

from management_app.components.configuration_graph import ConfigurationLeaveGuard, Interval
from management_app.components.frame import page_content, saved_changes
from management_app.components.studio import CANVAS_CSS, StudioCanvas, StudioInspector
from management_app.components.studio_menu import MENU_CSS, add_dialogs, add_menu, test_agent
from management_app.components.studio_standard import STANDARD_CSS, standard_bar
from management_app.components.studio_view import view_control
from management_app.components.studio_warnings import (
    WARNINGS_CSS,
    warnings_announcer,
    warnings_bar,
)
from management_app.pages.community_agent import (
    NOTICE_SECONDS,
    OUTLINE_CSS,
    draft_status,
    message_lines,
    outline,
    publish_actions,
)
from management_app.pages.studio_inspector import INSPECTOR_CSS, selected_item
from management_app.pages.studio_inspector.instructions import STACK_CSS
from management_app.pages.studio_inspector.manage_tools import manage_tools
from management_app.pages.studio_inspector.prompt_review import REVIEW_CSS
from management_app.services import graph_view
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.configuration_editor import node_id
from management_app.state.prompt_review import PromptReviewState
from management_app.theme import var

PAGE_CSS = f"""
#caller-content:has(.studio-page) {{ display: flex; flex-direction: column;
  height: calc(100dvh - {var("top-h")}); }}
.studio-page {{ flex: 1; min-height: 0; display: flex; flex-direction: column; }}
.studio-page > .rt-Box {{ flex: 1; min-height: 0; display: flex; flex-direction: column; }}
.studio-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: {var("v-8")} 12px;
  padding: {var("v-8")} 16px; border-bottom: 1px solid {var("line")};
  background: {var("surface")}; }}
.studio-bar > [role="status"] {{ flex: 1; min-width: 0; }}
.studio-messages {{ display: grid; gap: {var("v-6")} 6px; padding: {var("v-8")} 16px;
  max-height: 30%; overflow: auto;
  border-bottom: 1px solid {var("line")}; }}
.studio-messages:not(:has(> :not(:empty))) {{ display: none; }}
.studio-body {{ position: relative; flex: 1; min-height: 0; display: flex; }}
.studio-background {{ flex: 1; min-width: 0; display: flex; }}
.studio-outline {{ width: 240px; flex: none; overflow-y: auto; padding: {var("v-14")} 12px;
  border-right: 1px solid {var("line")}; background: {var("surface")}; }}
.studio-outline li {{ list-style: none; overflow-wrap: anywhere; }}
.studio-inspector {{ box-sizing: border-box; width: 400px; flex: none; overflow-y: auto;
  padding: {var("v-14")} 16px {var("v-24")}; border-left: 1px solid {var("line")};
  background: {var("surface")};
  overflow-wrap: anywhere; }}
.studio-inspector > header {{ display: flex; align-items: center; justify-content: space-between;
  min-height: 34px; margin-bottom: {var("v-8")}; }}
.studio-inspector form, .studio-inspector .rt-Grid {{
  grid-template-columns: minmax(0, 1fr) !important; }}
.studio-bar > .studio-narrow {{ display: none; }}
@media (max-width: 1199px) {{ .studio-inspector {{ width: 340px; }} }}
@media (max-width: 959px) {{
  .studio-bar > .studio-narrow {{ display: inline-flex; }}
  .studio-inspector {{ position: absolute; inset: 0 0 0 auto; z-index: 10;
    width: min(420px, 100%); box-shadow: {var("shadow")}; }}
  .studio-inspector[data-open="false"] {{ display: none; }}
}}
"""


class StudioState(Editor):
    """The canvas data of the v2 page.

    The legacy console never imports this module, so a fault here can't reach its editor.
    """

    @rx.var(cache=False)
    def studio_nodes(self) -> list[dict[str, Any]]:
        """The nodes of the editor with the content of their cards."""
        if not self.authorized or self._draft is None:
            return []
        cards = graph_view.cards(self._draft.graph)
        content = {
            node_id(kind, identifier): card
            for kind, group in (("community", "communities"), ("agent", "agents"))
            for identifier, card in cards[group].items()
        }
        return [
            node | {"data": node["data"] | {"card": content[node["id"]]}}
            for node in self.graph_nodes
        ]

    @rx.var(cache=False)
    def studio_paths(self) -> list[dict[str, Any]]:
        """The edges of the canvas; it styles them by `kind`."""
        if not self.authorized or self._draft is None:
            return []
        rows = []
        for path in graph_view.paths(self._draft.graph):
            item = "agent" if path["kind"] == "handover" else "community"
            rows.append(
                {
                    "id": path["kind"] + "-" + path["id"],
                    "source": node_id(item, path["source"]),
                    "target": node_id(item, path["target"]),
                    "data": {"kind": path["kind"]},
                    "deletable": False,
                }
            )
        return rows


def _bar(lens: Any, *, personal: bool = False) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.heading("Agent Studio", size="5"),
            rx.cond(Editor.authorized, view_control(lens)),
            draft_status(),
            manage_tools(
                rx.button(
                    rx.icon("wrench", size=16),
                    "Tools",
                    variant="outline",
                    class_name="studio-narrow",
                )
            ),
            rx.cond(Editor.authorized, rx.fragment(add_menu(), add_dialogs())),
            test_agent(),
            *publish_actions(personal=personal),
            class_name="studio-bar",
        ),
    )


def _inspector() -> rx.Component:
    return cast(
        rx.Component,
        StudioInspector.create(
            rx.el.header(
                rx.heading("Inspector", size="3"),
                rx.cond(
                    Editor.selection_kind != "",
                    rx.icon_button(
                        rx.icon("x", size=16),
                        aria_label="Close inspector",
                        title="Close inspector",
                        variant="ghost",
                        on_click=Editor.close_community,
                    ),
                ),
            ),
            rx.cond(
                Editor.selection_kind != "",
                selected_item(),
                rx.vstack(
                    rx.text("Select an agent or a community to edit it.", size="2"),
                    manage_tools(),
                ),
            ),
            open=Editor.selection_kind != "",
            selection=rx.Var.create(f"{Editor.selected_community_id}/{Editor.selected_agent_id}"),
            on_close=Editor.close_community,
        ),
    )


def studio_content(*, personal: bool = False) -> rx.Component:
    lens, outline_open = rx.client_state("structure"), rx.client_state(False)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.style(
                CANVAS_CSS
                + PAGE_CSS
                + INSPECTOR_CSS
                + OUTLINE_CSS
                + MENU_CSS
                + WARNINGS_CSS
                + STACK_CSS
                + REVIEW_CSS
                + STANDARD_CSS
            ),
            ConfigurationLeaveGuard.create(dirty=Editor.dirty),
            None
            if personal
            else Interval.create(seconds=NOTICE_SECONDS, on_tick=Editor.check_revision),
            _bar(lens, personal=personal),
            warnings_announcer(),
            page_content(
                loading=cast(rx.Var[bool], Editor.loading),
                error=rx.cond(Editor.authorized, "", Editor.error),
                on_retry=Editor.load,
                content=rx.cond(
                    Editor.authorized,
                    rx.fragment(
                        rx.el.div(
                            *message_lines(),
                            *(
                                (saved_changes("studio", Editor.busy | Editor.dirty),)
                                if personal
                                else ()
                            ),
                            class_name="studio-messages",
                        ),
                        rx.el.div(
                            rx.el.div(
                                rx.cond(
                                    outline_open.value,
                                    rx.el.div(outline(), class_name="studio-outline"),
                                ),
                                rx.el.div(
                                    StudioCanvas.create(
                                        nodes=StudioState.studio_nodes,
                                        edges=StudioState.studio_paths,
                                        actor=Editor.actor_ref,
                                        lens=lens.value,
                                        on_lens=lens.set,
                                        outline_open=outline_open.value,
                                        on_outline=outline_open.set,
                                        on_link=Editor.link,
                                        on_pick=Editor.pick,
                                    ),
                                    standard_bar(),
                                    warnings_bar(),
                                    class_name="studio-main",
                                ),
                                class_name="studio-background",
                            ),
                            _inspector(),
                            class_name="studio-body",
                        ),
                    ),
                ),
            ),
            on_mount=PromptReviewState.leave_review,
            on_unmount=PromptReviewState.leave_review,
            class_name="studio-page",
        ),
    )
