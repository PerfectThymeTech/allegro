"""The Instructions tab: name, community and the texts of the selected agent."""

from typing import cast

import reflex as rx

from management_app.pages.agents import agent_fields
from management_app.state.configuration_editor import ConfigurationEditorState as Editor


def instructions_tab() -> rx.Component:
    return cast(
        rx.Component,
        rx.vstack(*agent_fields(Editor.selected_agent_row), align="stretch", spacing="4"),
    )
