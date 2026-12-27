"""The dialog for the configured tools and connections of all agents."""

from typing import cast

import reflex as rx

from management_app.components.states import inline_notice
from management_app.pages.tools import tools
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var

TITLE = "Manage tools and connections"


def manage_tools(opener: rx.Component | None = None) -> rx.Component:
    """The dialog with its own opener, which gets the focus back."""
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.trigger(opener or rx.button(TITLE, variant="outline", justify_self="start")),
            rx.dialog.content(
                rx.flex(
                    rx.dialog.title(TITLE, margin="0"),
                    rx.dialog.close(rx.button("Close", variant="outline")),
                    justify="between",
                    align="start",
                    gap=f"{var('v-10')} {var('sp-10')}",
                ),
                rx.dialog.description(
                    "The reviewed tools and connections that agents can use.", size="2"
                ),
                inline_notice(
                    "warning",
                    "Publishing blocks a tool or connection that is off or was removed for "
                    "every agent, for good.",
                ),
                rx.cond(
                    Editor.error != "",
                    rx.text(Editor.error, role="alert", color=var("danger-ink")),
                ),
                tools(),
                # The badges of today's section have too little contrast on the light dialog.
                style={
                    "& .rt-Badge": {"color": var("fg")},
                    "& > * + *": {"margin_top": var("v-12")},
                },
                max_width="min(960px, 95vw)",
            ),
        ),
    )
