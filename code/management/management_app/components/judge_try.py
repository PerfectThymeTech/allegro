"""The Try it card: judge one finished test conversation with what is in the editor now."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button, chip
from management_app.components.display import card
from management_app.components.states import inline_notice
from management_app.state.judge_try import JudgeTryState
from management_app.theme import var

NOTE = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
STACK = {
    "display": "grid",
    "grid_template_columns": "minmax(0, 1fr)",
    "justify_items": "start",
    "gap": f"{var('v-10')} {var('sp-10')}",
    "font_size": var("fs-13"),
}


def _form() -> rx.Component:
    shown = cast(Any, JudgeTryState.shown)
    state = shown["state"].to(str)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.label(
                "Test conversation",
                html_for="judge-try-conversation",
                font_size=var("fs-12"),
                font_weight=var("fw-600"),
            ),
            rx.el.select(
                rx.foreach(
                    JudgeTryState.conversations,
                    lambda choice: rx.el.option(choice["label"], value=choice["value"]),
                ),
                id="judge-try-conversation",
                class_name="allegro-control",
                value=JudgeTryState.conversation,
                on_change=cast(Any, JudgeTryState.choose_conversation),
                width="100%",
                font_size=var("fs-13"),
                padding=f"{var('v-7')} 8px",
                background=var("surface"),
                border_radius=var("r-8"),
            ),
            button("Try it", on_click=cast(Any, JudgeTryState.try_judge)),
            rx.el.div(
                rx.cond(state == "judging", rx.el.p("Judging…", style=NOTE)),
                rx.cond(
                    state == "done",
                    rx.el.div(
                        rx.el.strong(shown["result"].to(str)),
                        rx.el.p(shown["reason"].to(str), margin="0", overflow_wrap="anywhere"),
                        rx.el.p(shown["time"].to(str), style=NOTE),
                        style=STACK,
                    ),
                ),
                role="status",
            ),
            rx.el.div(
                rx.cond(state == "refused", inline_notice("danger", shown["reason"].to(str))),
                role="alert",
            ),
            style=STACK,
        ),
    )


def judge_try() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.cond(
                    JudgeTryState.conversations_failed,
                    rx.el.div(
                        inline_notice("danger", "The test conversations can't be read right now."),
                        button(
                            "Read again",
                            size="sm",
                            on_click=cast(Any, JudgeTryState.read_conversations),
                        ),
                        style=STACK,
                    ),
                    rx.cond(
                        cast(Any, JudgeTryState.conversations).length() > 0,
                        _form(),
                        rx.cond(
                            JudgeTryState.conversations_read,
                            rx.el.p(
                                "There is no finished test conversation yet. Run a test first.",
                                style=NOTE,
                            ),
                            rx.el.p("Loading…", style=NOTE),
                        ),
                    ),
                ),
                title="Try it",
                right=cast(
                    rx.Component,
                    rx.cond(JudgeTryState.dirty, chip("Unsaved", variant="draft", size="sm")),
                ),
            ),
            aria_label="Try it",
            min_width="0",
            on_mount=cast(Any, JudgeTryState.read_conversations),
        ),
    )
