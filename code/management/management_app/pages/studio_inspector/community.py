"""The two community tabs: Settings with today's fields and Connections."""

from typing import cast

import reflex as rx

from management_app.pages.communities import community_connection_row, community_fields
from management_app.pages.community_agent import add_agent_form, connection_form
from management_app.state.configuration_editor import ConfigurationEditorState as Editor


def settings_tab() -> rx.Component:
    return cast(
        rx.Component,
        rx.vstack(
            *community_fields(Editor.selected_community_row),
            rx.heading("Add an agent", size="3"),
            add_agent_form(),
            align="stretch",
            spacing="4",
        ),
    )


def connections_tab() -> rx.Component:
    return cast(
        rx.Component,
        rx.vstack(
            rx.el.ul(
                rx.foreach(Editor.community_connection_rows, community_connection_row),
                padding="0",
                margin="0",
                list_style_type="none",
            ),
            connection_form(),
            align="stretch",
            spacing="4",
        ),
    )
