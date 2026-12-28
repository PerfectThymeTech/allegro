"""Header action of Test Lab where an editor makes a simulated caller from the test."""

from typing import Any, cast

import reflex as rx

from management_app.components.icons import icon
from management_app.components.states import inline_notice
from management_app.components.turn_judging import LINE, NOTE
from management_app.state.session_caller import NO_ANSWER, SessionCallerState

WRITING = "Writing the caller… Opening the form ends this test."


def session_caller() -> rx.Component:
    """The page's script listens for both buttons, because it reads the conversation."""
    state = cast(Any, SessionCallerState)
    return cast(
        rx.Component,
        rx.cond(
            state.offered,
            rx.el.div(
                rx.el.button(
                    icon("i-sim"),
                    "Make simulated caller",
                    type="button",
                    id="test-write-caller",
                    aria_disabled=~state.answered | state.writing,
                    aria_busy=state.writing,
                    aria_describedby="test-write-caller-reason",
                    class_name=(
                        "allegro-control allegro-button allegro-button-default allegro-size-default"
                    ),
                ),
                rx.el.span(
                    rx.cond(state.answered, "", NO_ANSWER),
                    id="test-write-caller-reason",
                    style=NOTE,
                ),
                rx.el.span(rx.cond(state.writing, WRITING, ""), role="status", style=NOTE),
                rx.el.div(
                    rx.cond(
                        state.error != "",
                        rx.el.div(
                            inline_notice("danger", state.error),
                            rx.el.button(
                                "Try again",
                                type="button",
                                id="test-write-again",
                                class_name=(
                                    "allegro-control allegro-button allegro-button-default "
                                    "allegro-size-sm"
                                ),
                            ),
                            style=LINE,
                        ),
                    ),
                    role="alert",
                ),
                style=LINE,
            ),
        ),
    )
