"""The Handovers tab: where the selected agent can hand over to, and why.

`services/handover_rows.py` decides the rows. This module adds their text and controls.
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.components.controls import chip
from management_app.components.display import list_row, row_group
from management_app.components.states import inline_notice
from management_app.pages.community_agent import handover_form
from management_app.services.handover_rows import handover_rows
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document
from management_app.theme import var


def _detail(row: Document) -> str:
    entry = " · entry agent " + row["entry"] if row["entry"] else ""
    return row["reason"] + entry + ("" if row["removable"] else " · can't be removed")


class HandoversState(Editor):
    """The rows of the selected agent; the legacy console never imports this module."""

    def _rows(self) -> list[Document]:
        if not self.authorized or self._draft is None:
            return []
        return handover_rows(self._draft.graph, self.selected_agent_id)

    @rx.var(cache=False)
    def handovers(self) -> list[Document]:
        return [
            {
                "key": row["kind"] + (row["itemId"] or row["agentId"]),
                "id": row["itemId"],
                "name": row["name"],
                "symbol": "agent"
                if row["kind"] == "peer"
                else ("community" if row["removable"] else "fixed"),
                "detail": _detail(row),
                "blocked": row["blocked"][:1].lower() + row["blocked"][1:],
            }
            for row in self._rows()
        ]

    @rx.var(cache=False)
    def closed(self) -> str:
        """Why callers are offered none of the rows; only then not even Goodbye is offered."""
        rows = self._rows()
        if not rows or rows[-1]["kind"] != "lifecycle" or not rows[-1]["blocked"]:
            return ""
        return "None of these handovers is offered to callers. " + rows[-1]["blocked"] + "."


def _remove_button(row: ObjectVar[dict[str, Any]]) -> rx.Component:
    label = "Remove handover to " + row["name"].to(str)
    return cast(
        rx.Component,
        rx.icon_button(
            rx.icon("trash-2", size=16),
            aria_label=label,
            title=label,
            variant="ghost",
            color_scheme="red",
            on_click=cast(EventHandler, Editor.delete_relationship)(row["id"].to(str)),
        ),
    )


def _row(row: ObjectVar[dict[str, Any]]) -> rx.Component:
    name, blocked = row["name"].to(str), row["blocked"].to(str)
    # Wraps, so that the narrow panel never cuts off a reason.
    detail = cast(
        rx.Component,
        rx.el.span(
            row["detail"].to(str),
            rx.cond(
                blocked != "",
                rx.el.span(
                    "Not offered to callers: " + blocked, display="block", color=var("warn-ink")
                ),
            ),
            white_space="normal",
            overflow_wrap="anywhere",
        ),
    )
    return cast(
        rx.Component,
        rx.fragment(
            rx.match(
                row["symbol"].to(str),
                (
                    "agent",
                    list_row("i-bot", name, detail, tone="agent", right=_remove_button(row)),
                ),
                ("community", list_row("i-layers", name, detail)),
                list_row(
                    "i-handover", name, detail, right=chip("Locked", size="sm", icon="i-lock")
                ),
            ),
            key=row["key"].to(str),
        ),
    )


def handovers_tab() -> rx.Component:
    rows, closed = cast(Any, HandoversState.handovers), HandoversState.closed
    return cast(
        rx.Component,
        rx.vstack(
            rx.cond(closed != "", inline_notice("warning", closed)),
            rx.cond(
                rows.length() > 0,
                row_group("Handovers", rx.foreach(rows, _row), variant="bordered"),
                rx.text("Goodbye hands over to no one.", color=var("fg-muted")),
            ),
            rx.cond(~Editor.selected_agent_row["protected"].to(bool), handover_form()),
            align="stretch",
            gap=var("sp-12"),
        ),
    )
