"""The cards Run and Latest run: run all callers, follow the run and read what came out."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK
from management_app.components.control_selection import stepper
from management_app.components.controls import button
from management_app.components.display import MeterSegment, card, facts, meter, section_label
from management_app.components.evaluation_page import reader
from management_app.components.run_view import (
    cancel_question,
    conversation_dialog,
    failure_list,
    follow_run,
    judge_list,
    unread_notice,
    verdict_chip,
)
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display
from management_app.services.evaluation_runs import CONVERSATIONS
from management_app.state.caller_runs import LATEST_CARD, RUN_BUTTON, CallerRunsState
from management_app.state.callers import CallersState
from management_app.theme import var

PER_CALLER = "Conversations for each caller"


def _before_the_start(shown: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.cond(
                CallersState.can_edit,
                rx.el.div(
                    section_label(PER_CALLER),
                    stepper(
                        PER_CALLER,
                        cast(Any, CallerRunsState.conversations),
                        minimum=1,
                        maximum=CONVERSATIONS,
                        decrease="One conversation less",
                        increase="One conversation more",
                        on_change=cast(Any, CallerRunsState.choose_conversations),
                        reset_id=cast(rx.Var[int], CallerRunsState.number_id),
                        guarded=False,
                    ),
                    style=STACK,
                ),
            ),
            rx.el.p(shown["total"].to(str), margin="0"),
            rx.cond(shown["left_out"], rx.el.p(shown["left_out"].to(str), style=NOTE)),
            rx.cond(
                shown["off"],
                rx.el.p(shown["off"].to(str), style=NOTE),
                rx.el.p(
                    "A run uses the test slots. While it goes on, trying a caller can be refused.",
                    style=NOTE,
                ),
            ),
        ),
    )


def _run_card() -> rx.Component:
    shown = cast(Any, CallerRunsState.run_card)
    state = shown["state"].to(str)
    going_on = CallerRunsState.run_action == "cancel"
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.el.p(
                        rx.match(
                            state,
                            ("loading", rx.cond(shown["unread"], "", "Reading the runs…")),
                            ("ready", "No run of callers is going on."),
                            shown["sentence"].to(str),
                        ),
                        role="status",
                        margin="0",
                    ),
                    rx.cond(state == "ready", _before_the_start(shown)),
                    rx.cond(
                        going_on,
                        meter(shown["done"].to(str), [MeterSegment(shown["percent"].to(float))]),
                    ),
                    rx.cond(
                        CallersState.can_edit & (state != "loading"),
                        button(
                            cast(Any, rx.cond(going_on, "Cancel run", "Run all callers")),
                            on_click=cast(Any, CallerRunsState.act_on_run)(
                                CallerRunsState.run_action
                            ),
                            disabled=cast(Any, (state == "ready") & (shown["off"].to(str) != "")),
                            busy=cast(Any, CallerRunsState.run_busy),
                            element_id=RUN_BUTTON,
                        ),
                    ),
                    rx.el.div(
                        rx.cond(
                            shown["refused"], inline_notice("danger", shown["refused"].to(str))
                        ),
                        role="alert",
                    ),
                    unread_notice(CallerRunsState, shown["unread"].to(str)),
                    follow_run(CallerRunsState),
                    style=STACK,
                    justify_items="start",
                ),
                title="Run",
            ),
            aria_label="Run",
            min_width="0",
        ),
    )


def _result(shown: Any) -> rx.Component:
    failures = cast(Any, CallerRunsState.failures)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.p(shown["sentence"].to(str), role="status", margin="0"),
            rx.cond(
                shown["passed"],
                rx.el.div(
                    shown["passed"].to(str), font_size=var("fs-15"), font_weight=var("fw-650")
                ),
            ),
            rx.cond(shown["beside"], rx.el.p(shown["beside"].to(str), margin="0")),
            facts(
                ("Run", shown["number"].to(str)),
                ("Tested version", shown["revision"].to(str)),
                ("Ended", time_display(shown["ended"].to(str), mode="stamp")),
            ),
            rx.el.p(
                "This is only about the callers. The release gate is on the Quality page.",
                style=NOTE,
            ),
            judge_list(CallerRunsState),
            rx.cond(
                failures.length() > 0,
                rx.fragment(
                    section_label("Failed conversations"),
                    failure_list(CallerRunsState),
                    rx.cond(shown["others"], rx.el.p(shown["others"].to(str), style=NOTE)),
                ),
            ),
        ),
    )


def _latest_card() -> rx.Component:
    shown = cast(Any, CallerRunsState.latest_run)
    state = shown["state"].to(str)
    unread = cast(Any, CallerRunsState.run_card)["unread"].to(str)
    first = rx.cond(
        CallersState.can_edit,
        "No run yet. Choose Run all callers to start the first one.",
        "No run yet. An editor can start the first one.",
    )
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.match(
                        state,
                        ("shown", _result(shown)),
                        ("none", rx.el.p(first, margin="0")),
                        (
                            "damaged",
                            unread_notice(
                                CallerRunsState,
                                f"The results of run {shown['number'].to(str)} can't be read.",
                            ),
                        ),
                        rx.el.p(
                            rx.cond(unread, "The latest run can't be shown.", "Reading the runs…"),
                            margin="0",
                        ),
                    ),
                    style=STACK,
                ),
                title="Latest run",
                right=cast(
                    rx.Component,
                    rx.cond(
                        state == "shown",
                        verdict_chip(shown["verdict"].to(str), shown["label"].to(str)),
                    ),
                ),
            ),
            id=LATEST_CARD,
            tab_index=-1,
            aria_label="Latest run",
            min_width="0",
        ),
    )


def caller_runs() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _run_card(),
            _latest_card(),
            cancel_question(CallerRunsState),
            conversation_dialog(CallerRunsState),
            # A stored change of a caller also changes what a run has, so the cards read again.
            reader(
                key=cast(Any, CallersState.message_id).to(str),
                on_shown=cast(Any, CallerRunsState.read_runs),
            ),
            display="grid",
            align_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
            grid_template_columns="minmax(260px, 340px) minmax(0, 1fr)",
            style={"@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}},
        ),
    )


def latest_result(caller_id: Any) -> rx.Component:
    """What a caller of the list has in the latest run."""
    result = cast(Any, CallerRunsState.caller_results)[caller_id].to(str)
    return cast(rx.Component, rx.cond(result, rx.el.span(result)))
