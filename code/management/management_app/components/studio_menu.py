"""The Add menu of the v2 Agent Studio with one dialog per kind of item, and Test agent.

Every dialog calls the editor action that the forms of the legacy page call, so the rules, their
messages and the server-side role check are the same. The dialog closes only when the action
changed the draft; otherwise it keeps its entries and shows the message of the refused rule.
"""

from typing import Any, Final, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.components.frame import gate
from management_app.components.icons import icon
from management_app.models.configuration import ConfigurationGraph
from management_app.pages.tools import INPUT
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

MENU_CSS = f"""
.studio-add-item.rt-BaseMenuItem {{ height: auto; min-height: 32px; padding-block: {var("v-6")};
  max-width: 300px; }}
.studio-add-item > span {{ display: grid; }}
.studio-add-item[aria-disabled="true"] {{ color: {var("fg-muted")}; }}
.studio-add-item[aria-disabled="true"][data-highlighted] {{ color: {var("fg")};
  background: {var("hover")}; }}
.studio-add-reason {{ font-size: {var("fs-12")}; line-height: 1.35; white-space: normal; }}
.studio-dialog-field {{ display: grid; gap: {var("v-6")} 6px; }}
.studio-test-unavailable[aria-disabled="true"] {{ color: {var("fg-muted")};
  cursor: not-allowed; }}
.studio-test-reason {{ font-size: {var("fs-12")}; color: {var("fg-muted")}; }}
"""
LABELS: Final = {
    "community": "Community",
    "agent": "Agent",
    "handover": "Handover",
    "connection": "Community connection",
    "routing": "Routing link",
}


def _limit(field: str) -> int:
    metadata = ConfigurationGraph.model_fields[field].metadata
    return int(next(item.max_length for item in metadata if hasattr(item, "max_length")))


MAX_COMMUNITIES: Final = _limit("communities")
MAX_AGENTS: Final = _limit("agents")
MAX_LINKS: Final = _limit("relationships")


class StudioMenuState(Editor):
    """The open dialog and why it refused; the legacy console never imports this module."""

    adding: str = ""
    add_error: str = ""

    def _selected_custom_community(self) -> bool:
        return self._draft is not None and any(
            row["communityId"] == self.selected_community_id
            for row in self._draft.graph["communities"]
        )

    def _unavailable(self, kind: str) -> str:
        """Why an item of this kind can't be added now, or an empty text."""
        if not self.authorized or self._draft is None:
            return "Configuration unavailable."
        graph = self._draft.graph
        if kind == "community" and len(graph["communities"]) >= MAX_COMMUNITIES:
            return f"The limit of {MAX_COMMUNITIES} communities is reached."
        if kind == "agent" and not self._selected_custom_community():
            return "Select a custom community first."
        if kind in {"community", "agent"} and len(graph["agents"]) >= MAX_AGENTS:
            return f"The limit of {MAX_AGENTS} agents is reached."
        if kind == "handover":
            if not self.selected_agent_id:
                return "Select an agent first."
            if not self.relationship_destinations:
                return "The selected agent has no possible handover target."
        if kind == "connection":
            if not self._selected_custom_community():
                return "Select a custom community first."
            if not self.connection_targets:
                return "The selected community has no possible connection target."
        links = len(graph["relationships"]) + len(graph["communityConnections"])
        if kind in {"handover", "connection"} and links >= MAX_LINKS:
            return f"The limit of {MAX_LINKS} handovers and connections is reached."
        if kind == "routing" and not self.routing_targets:
            return "There is no community without a link from Routing."
        return ""

    @rx.var(cache=False)
    def add_entries(self) -> list[dict[str, str]]:
        return [
            {"kind": kind, "label": label, "reason": self._unavailable(kind)}
            for kind, label in LABELS.items()
        ]

    @rx.var(cache=False)
    def routing_targets(self) -> list[dict[str, str]]:
        """Custom communities that Routing doesn't link to."""
        if not self.authorized or self._draft is None:
            return []
        return [
            {"id": row["communityId"], "name": row["name"]}
            for row in self._draft.graph["communities"]
            if not row.get("routable", True)
        ]

    @rx.event
    def open_add(self, kind: str) -> None:
        if kind in LABELS and not self._unavailable(kind):
            self.adding, self.add_error = kind, ""

    @rx.event
    def close_add(self) -> None:
        self.adding = self.add_error = ""

    @rx.event
    def save_add(self, data: dict[str, Any]) -> None:
        """Run today's action; an accepted edit moves the generation of the draft on."""
        kind, generation, shown = self.adding, self.generation, self.error
        self.error = ""
        try:
            if kind == "community":
                cast(EventHandler, Editor.add_community).fn(self, data)
            elif kind == "agent":
                cast(EventHandler, Editor.add_agent).fn(self, data)
            elif kind == "handover":
                cast(EventHandler, Editor.add_relationship).fn(self, data)
            elif kind == "connection":
                cast(EventHandler, Editor.add_community_connection).fn(self, data)
                selected = self.selected_community_id
            elif kind == "routing":
                selected = str(data.get("target", ""))
                cast(EventHandler, Editor.link).fn(self, "c-default-routing", "c-" + selected)
        except ValueError:
            self.error = "Community change unavailable"
        if self.generation == generation:
            self.add_error, self.error = self.error, shown
            return
        if kind in {"connection", "routing"}:
            cast(EventHandler, Editor.pick).fn(self, "c-" + selected)
        self.adding = self.add_error = ""


def _entry(row: ObjectVar[dict[str, str]]) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            row["reason"] == "",
            rx.dropdown_menu.item(
                row["label"],
                on_select=cast(EventHandler, StudioMenuState.open_add)(row["kind"]),
                class_name="studio-add-item",
            ),
            rx.dropdown_menu.item(
                rx.el.span(row["label"], rx.el.span(row["reason"], class_name="studio-add-reason")),
                # Radix skips a disabled item with the keyboard, which would hide its reason.
                aria_disabled=True,
                # Without a selection the menu stays open, so that the reason can be read.
                on_select=rx.prevent_default,
                class_name="studio-add-item",
            ),
        ),
    )


def add_menu() -> rx.Component:
    return cast(
        rx.Component,
        rx.dropdown_menu.root(
            rx.dropdown_menu.trigger(
                rx.button(
                    rx.icon("plus", size=16),
                    "Add",
                    rx.icon("chevron-down", size=16),
                    variant="outline",
                    id="studio-add",
                )
            ),
            rx.dropdown_menu.content(
                rx.foreach(StudioMenuState.add_entries, _entry),
                align="end",
                # The menu ends its closing animation after the dialog has opened. Focusing the
                # button then would make the dialog select the text that is typed already.
                on_close_auto_focus=rx.cond(
                    StudioMenuState.adding != "", rx.prevent_default, rx.noop()
                ),
            ),
        ),
    )


def test_agent(text: str = "Test agent", *, reason_id: str = "studio-test-reason") -> rx.Component:
    """Open the Test Lab with a full page load, so that the browser warns about unsaved changes."""
    label = (icon("i-test", size=14), text)
    return cast(
        rx.Component,
        rx.fragment(
            gate(
                "has_page",
                rx.button(
                    rx.el.a(*label, href="/test", reload_document=True),
                    as_child=True,
                    variant="outline",
                ),
                page="test",
            ),
            gate(
                "role_required",
                rx.button(
                    *label,
                    variant="outline",
                    aria_disabled=True,
                    aria_describedby=reason_id,
                    class_name="studio-test-unavailable",
                ),
                rx.el.span(
                    "Needs the tester role.",
                    id=reason_id,
                    class_name="studio-test-reason",
                ),
                page="test",
            ),
        ),
    )


def _field(label: str, control: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.label(rx.el.span(label), control, class_name="studio-dialog-field"),
    )


def _text(name: str, label: str) -> rx.Component:
    return _field(label, cast(rx.Component, rx.el.input(name=name, required=True, **INPUT)))


def _target(label: str, options: rx.Var[list[dict[str, Any]]]) -> rx.Component:
    return _field(
        label,
        cast(
            rx.Component,
            rx.el.select(
                rx.el.option("Select", value=""),
                rx.foreach(
                    options,
                    lambda item: rx.el.option(item["name"].to(str), value=item["id"].to(str)),
                ),
                name="target",
                required=True,
                **INPUT,
            ),
        ),
    )


def _dialog(kind: str, description: str | rx.Var[str], *fields: rx.Component) -> rx.Component:
    title = "Add " + LABELS[kind].lower() if kind != "routing" else "Add Routing link"
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(title),
                rx.dialog.description(description, size="2"),
                rx.el.form(
                    *fields,
                    rx.el.div(
                        rx.cond(
                            StudioMenuState.add_error != "",
                            rx.el.span(StudioMenuState.add_error, data_testid="add-error"),
                        ),
                        role="alert",
                        color=var("danger-ink"),
                    ),
                    rx.flex(
                        rx.dialog.close(rx.button("Cancel", type="button", variant="soft")),
                        rx.button("Add", type="submit"),
                        justify="end",
                        gap=f"{var('v-10')} 10px",
                    ),
                    on_submit=StudioMenuState.save_add,
                    display="grid",
                    gap=f"{var('v-14')} 14px",
                    margin_top=var("v-16"),
                ),
                max_width="480px",
                overflow_wrap="anywhere",
                on_close_auto_focus=rx.set_focus("studio-add"),
            ),
            open=StudioMenuState.adding == kind,
            on_open_change=StudioMenuState.close_add,
        ),
    )


def add_dialogs() -> rx.Component:
    community = Editor.selected_community_row["name"].to(str)
    return cast(
        rx.Component,
        rx.fragment(
            _dialog(
                "community",
                "Callers reach it from Routing. It starts with one entry agent.",
                _text("name", "Community name"),
                _text("description", "Routing description"),
                _text("entry", "Entry agent name"),
                _text("prompt", "Entry agent prompt"),
            ),
            _dialog(
                "agent",
                "The agent joins " + community + ".",
                _text("name", "Agent name"),
                _text("prompt", "Prompt"),
            ),
            _dialog(
                "handover",
                "From " + Editor.selected_agent_row["name"].to(str) + ".",
                _target("Handover target", cast(Any, Editor.relationship_destinations)),
            ),
            _dialog(
                "connection",
                "From " + community + ".",
                _target("Destination community", cast(Any, Editor.connection_targets)),
            ),
            _dialog(
                "routing",
                "Routing can then send callers to this community.",
                _target("Community", cast(Any, StudioMenuState.routing_targets)),
            ),
        ),
    )
