"""Section of the Trace tab where an editor asks the judges about the shown turn."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.icons import icon
from management_app.components.states import inline_notice
from management_app.state.turn_judging import Row, TurnJudgingState
from management_app.theme import var

NOTE = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
LINE = {
    "display": "flex",
    "flex_wrap": "wrap",
    "align_items": "center",
    "gap": f"{var('v-8')} {var('sp-8')}",
}


def _row(row: rx.Var[Row]) -> rx.Component:
    found = cast(Any, row)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.span(
                rx.match(
                    found["state"],
                    ("running", icon("i-clock", size=14)),
                    ("pass", icon("i-check", size=14)),
                    ("fail", icon("i-x", size=14)),
                    ("unsure", icon("i-help", size=14)),
                    ("error", icon("i-warn", size=14)),
                    icon("i-judge", size=14),
                ),
                rx.el.strong(found["result"]),
                style=LINE,
                color=rx.match(
                    found["state"],
                    ("pass", var("ok-ink")),
                    ("fail", var("danger-ink")),
                    ("error", var("danger-ink")),
                    var("fg"),
                ),
            ),
            rx.el.span(found["name"], min_width="0", overflow_wrap="anywhere"),
            rx.cond(
                found["state"] == "error",
                rx.el.button(
                    "Retry",
                    type="button",
                    aria_label="Retry " + found["name"].to(str),
                    class_name="allegro-control allegro-button allegro-size-sm",
                    margin_left="auto",
                ),
            ),
            rx.cond(
                found["reason"] != "",
                rx.el.p(found["reason"], margin="0", flex="1 0 100%", overflow_wrap="anywhere"),
            ),
            custom_attrs={"data-judge": found["id"]},
            tab_index=-1,
            style=LINE,
        ),
    )


def _action() -> rx.Component:
    """The page's script listens for the button, because it reads the conversation."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.button(
                "Judge this turn",
                type="button",
                id="test-judge-turn",
                aria_disabled=TurnJudgingState.off != "",
                aria_busy=TurnJudgingState.judging,
                aria_describedby="test-judge-turn-reason",
                class_name="allegro-control allegro-button allegro-button-default allegro-size-sm",
            ),
            rx.el.span(TurnJudgingState.off, id="test-judge-turn-reason", style=NOTE),
            style=LINE,
        ),
    )


def turn_judging() -> rx.Component:
    state = cast(Any, TurnJudgingState)
    judged = state.rows.length() > 0
    return cast(
        rx.Component,
        rx.cond(
            state.offered & (state.turn > 0),
            rx.el.section(
                rx.el.div(
                    rx.el.h3(
                        "Judges on this turn",
                        id="test-judges-title",
                        margin="0",
                        font_size=var("fs-14-5"),
                    ),
                    rx.el.span(state.summary, margin_left="auto", style=NOTE),
                    style=LINE,
                ),
                rx.cond(
                    state.unfit & ~judged,
                    rx.el.div(
                        rx.el.p("No judge fits this turn.", style=NOTE),
                        button("Open Judges", href="/judges", size="sm"),
                        style=LINE,
                    ),
                    _action(),
                ),
                rx.el.div(
                    rx.cond(state.notice != "", inline_notice("danger", state.notice)),
                    role="alert",
                ),
                rx.cond(
                    judged,
                    rx.el.ul(
                        rx.foreach(state.rows, _row),
                        role="list",
                        aria_labelledby="test-judges-title",
                        style={
                            "list_style": "none",
                            "margin": "0",
                            "padding": "0",
                            "display": "grid",
                            "grid_template_columns": "minmax(0, 1fr)",
                            "gap": var("v-10"),
                        },
                    ),
                ),
                rx.el.p(state.announced, role="status", class_name="allegro-sr-only"),
                aria_labelledby="test-judges-title",
                custom_attrs={"data-turn": state.turn.to_string()},
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=var("v-10"),
                font_size=var("fs-13"),
                margin_top=var("v-14"),
                padding_top=var("v-14"),
                border_top=f"1px solid {var('line')}",
            ),
        ),
    )
