"""The Handovers tab: the handover paths of the selected agent and the form for a new one."""

from typing import cast

import reflex as rx

from management_app.pages.community_agent import handover_form
from management_app.pages.relationships import relationship_row
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.theme import var


def handovers_tab() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            Editor.selected_agent_row["protected"].to(bool),
            rx.text("Default communities have no handovers.", color=var("fg-muted")),
            rx.vstack(
                rx.foreach(Editor.selected_handovers, relationship_row),
                handover_form(),
                align="stretch",
            ),
        ),
    )
