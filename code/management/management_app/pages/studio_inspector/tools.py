"""The Tools tab: the tools and actions that the selected agent may use."""

from typing import cast

import reflex as rx

from management_app.pages.tools import assignment_group
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var


def tools_tab() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            Editor.selected_agent_row["protected"].to(bool),
            rx.text("Pre-defined agents cannot receive tools.", color=var("fg-muted")),
            assignment_group(Editor.selected_assignment),
        ),
    )
