"""The button in the row of a text case, and its dialog on the Datasets page."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK
from management_app.components.control_selection import Choice, segmented
from management_app.components.controls import button
from management_app.components.run_view import (
    cancel_question,
    conversation_dialog,
    follow_run,
    refusal,
    unread_notice,
    verdict_chip,
)
from management_app.components.time_display import time_display
from management_app.state.case_form import CHANNELS
from management_app.state.datasets import DatasetsState
from management_app.state.single_run import RUN_BUTTON, SingleRunState
from management_app.theme import var

_ROW = {
    "display": "flex",
    "flex_wrap": "wrap",
    "align_items": "center",
    "gap": f"{var('v-8')} {var('sp-8')}",
}


def case_row(case: Any, place: Any, shown: rx.Component) -> rx.Component:
    """The case with **Run this case** beside it, or below it where the page is narrow."""
    runnable = (
        (SingleRunState.status == "ready")
        & ~cast(Any, DatasetsState.read_only)
        & (case["channel"].to(str) != CHANNELS["voice"])
    )
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(shown, flex="1 1 240px", min_width="0"),
            rx.cond(
                runnable,
                button(
                    "Run this case",
                    on_click=cast(Any, SingleRunState.open_case)(place),
                    size="sm",
                    icon="i-test",
                    accessible_name=f"Run this case: {case['name'].to(str)}",
                    element_id=f"run-case-{case['key'].to(str)}",
                ),
            ),
            style=_ROW | {"align_items": "flex-start"},
        ),
    )


def _choice() -> rx.Component:
    """What the case runs on. While it runs there is nothing to choose."""
    labels = cast(Any, SingleRunState.choices)
    return cast(
        rx.Component,
        rx.cond(
            SingleRunState.run_action == "start",
            rx.cond(
                labels["draft"],
                segmented(
                    "Run on",
                    [Choice(key, cast(str, labels[key].to(str))) for key in ("draft", "live")],
                    cast(rx.Var[str], SingleRunState.target),
                    on_change=cast(Any, SingleRunState.choose),
                ),
                rx.el.p(labels["live"].to(str), margin="0"),
            ),
        ),
    )


def _answer() -> rx.Component:
    shown = cast(Any, SingleRunState.answer)
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(
                verdict_chip(shown["state"].to(str), shown["label"].to(str)),
                rx.cond(
                    shown["target"],
                    rx.el.span(
                        shown["target"].to(str),
                        " · ",
                        time_display(shown["at"].to(str), mode="stamp"),
                        style=NOTE,
                    ),
                ),
                style=_ROW,
            ),
            rx.el.div(shown["sentence"].to(str), overflow_wrap="anywhere"),
            style=STACK,
        ),
    )


def _above() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            follow_run(SingleRunState),
            refusal(SingleRunState),
            rx.cond(SingleRunState.is_read, _choice()),
            rx.foreach(
                cast(Any, SingleRunState.notes), lambda text: rx.el.p(text.to(str), style=NOTE)
            ),
            rx.el.div(
                rx.cond(
                    SingleRunState.is_read,
                    _answer(),
                    rx.cond(SingleRunState.unread, None, "Reading the last result…"),
                ),
                role="status",
            ),
            unread_notice(SingleRunState, SingleRunState.unread),
        ),
    )


def _run_button() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(
                SingleRunState.is_read,
                button(
                    cast(Any, SingleRunState.run_label),
                    on_click=cast(Any, SingleRunState.act_on_run)(SingleRunState.run_action),
                    busy=cast(Any, SingleRunState.run_busy),
                    element_id=RUN_BUTTON,
                ),
            ),
            cancel_question(SingleRunState),
        ),
    )


def single_run_dialog() -> rx.Component:
    return conversation_dialog(SingleRunState, above=_above(), action=_run_button())
