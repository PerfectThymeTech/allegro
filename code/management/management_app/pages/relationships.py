"""Policy-filtered handover paths between two agents of one community.

Each row is one handover path. The server offers only the sources and targets the relationship
rules allow. Relationships that a lifecycle role requires are shown as required and cannot be
removed. The per-path context fields are no longer edited: every agent sees the whole
conversation (feature 007, FR-021), and stored values stay unchanged.
"""

from typing import Any, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar

from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

REMOVE = cast(EventHandler, Editor.delete_relationship)


def relationship_row(relationship: ObjectVar[dict[str, Any]]) -> rx.Component:
    identifier = relationship["id"].to(str)
    label = relationship["source"].to(str) + " to " + relationship["target"].to(str)
    return cast(
        rx.Component,
        rx.el.fieldset(
            rx.el.legend(
                label,
                font_weight=var("fw-600"),
                font_size=var("fs-legacy-16"),
                overflow_wrap="anywhere",
            ),
            rx.flex(
                rx.cond(
                    relationship["required"].to(bool), rx.badge("Required", color_scheme="gray")
                ),
                rx.spacer(),
                rx.cond(
                    relationship["required"].to(bool),
                    rx.icon_button(
                        rx.icon("trash-2", size=16),
                        aria_label="Remove relationship",
                        disabled=True,
                        title="Required lifecycle relationship",
                        variant="ghost",
                        color_scheme="gray",
                    ),
                    rx.alert_dialog.root(
                        rx.alert_dialog.trigger(
                            rx.icon_button(
                                rx.icon("trash-2", size=16),
                                aria_label="Remove relationship",
                                title="Remove relationship",
                                variant="ghost",
                                color_scheme="red",
                            )
                        ),
                        rx.alert_dialog.content(
                            rx.alert_dialog.title("Remove relationship?"),
                            rx.alert_dialog.description(
                                "Only this configured transfer path will be removed."
                            ),
                            rx.flex(
                                rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                                rx.alert_dialog.action(
                                    rx.button(
                                        "Remove relationship",
                                        color_scheme="red",
                                        on_click=REMOVE(identifier),
                                    )
                                ),
                                justify="end",
                                gap="10px",
                                margin_top="20px",
                            ),
                        ),
                    ),
                ),
                align="center",
            ),
            rx.cond(
                relationship["error"].to(str) != "",
                rx.el.span(
                    "Invalid transfer fields", id=identifier + "-error", color=var("danger-ink")
                ),
            ),
            aria_label="Relationship " + label,
            aria_invalid=relationship["error"].to(str) != "",
            aria_describedby=rx.cond(
                relationship["error"].to(str) != "", identifier + "-error", ""
            ),
            border=f"1px solid {var('line')}",
            border_radius=var("r-6"),
            padding="18px",
            margin="0",
            display="flex",
            flex_direction="column",
            gap="14px",
            min_width="0",
        ),
    )
