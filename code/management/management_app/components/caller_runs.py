"""The cards Run and Latest run: run all callers, follow the run and read what came out."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK, message_bubble
from management_app.components.configuration_graph import Interval
from management_app.components.control_selection import stepper
from management_app.components.controls import button, chip
from management_app.components.display import MeterSegment, card, facts, meter, section_label
from management_app.components.evaluation_page import ask
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display
from management_app.services.evaluation_runs import CONVERSATIONS
from management_app.state.caller_runs import LATEST_CARD, RUN_BUTTON, CallerRunsState
from management_app.state.callers import CallersState
from management_app.theme import var

SECONDS_BETWEEN_READS = 5
LIST = {**STACK, "margin": "0", "padding": "0", "list_style": "none"}
PER_CALLER = "Conversations for each caller"


def _unread(message: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            message,
            rx.el.div(
                inline_notice("danger", message),
                button("Try again", size="sm", on_click=cast(Any, CallerRunsState.read_runs)),
                style=STACK,
                justify_items="start",
            ),
        ),
    )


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
                            ("ready", "No run is going on."),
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
                    _unread(shown["unread"].to(str)),
                    rx.cond(
                        CallerRunsState.follows,
                        Interval.create(
                            seconds=SECONDS_BETWEEN_READS,
                            visible_only=True,
                            on_tick=cast(Any, CallerRunsState.read_runs),
                        ),
                    ),
                    style=STACK,
                    justify_items="start",
                ),
                title="Run",
            ),
            aria_label="Run",
            min_width="0",
        ),
    )


def _judge(row: Any) -> rx.Component:
    text = row["text"].to(str)
    percent = row["percent"].to(float)
    missing = "Doesn't apply to these conversations"
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.strong(row["name"].to(str), overflow_wrap="anywhere"),
            rx.cond(
                row["gate"].to(bool),
                meter(
                    text,
                    [MeterSegment(percent)],
                    target=row["threshold"].to(float),
                    missing_label=missing,
                ),
                meter(text, [MeterSegment(percent)], missing_label=missing),
            ),
            key=row["id"].to(str),
        ),
    )


def _failure(row: Any) -> rx.Component:
    position = row["position"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.el.strong(row["caller"].to(str)), " · ", row["judge"].to(str), min_width="0"
            ),
            rx.el.div(row["reason"].to(str), overflow_wrap="anywhere"),
            button(
                "Open conversation",
                size="sm",
                accessible_name=f"Open conversation with {row['caller'].to(str)}",
                on_click=cast(Any, CallerRunsState.open_conversation)(position),
                element_id=f"run-failure-{position}",
            ),
            key=position,
            style=STACK,
            justify_items="start",
        ),
    )


def _result(shown: Any) -> rx.Component:
    failures = cast(Any, CallerRunsState.failures)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.p(shown["sentence"].to(str), role="status", margin="0"),
            rx.el.div(shown["passed"].to(str), font_size=var("fs-15"), font_weight=var("fw-650")),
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
            rx.el.ul(
                rx.foreach(CallerRunsState.run_judges, _judge), aria_label="Judges", style=LIST
            ),
            rx.cond(
                failures.length() > 0,
                rx.fragment(
                    section_label("Failed conversations"),
                    rx.el.ul(
                        rx.foreach(CallerRunsState.failures, _failure),
                        aria_label="Failed conversations",
                        style=LIST,
                    ),
                    rx.cond(shown["others"], rx.el.p(shown["others"].to(str), style=NOTE)),
                ),
            ),
        ),
    )


def _latest_card() -> rx.Component:
    shown = cast(Any, CallerRunsState.latest_run)
    state, label = shown["state"].to(str), shown["label"].to(str)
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
                            _unread(f"The results of run {shown['number'].to(str)} can't be read."),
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
                        rx.match(
                            shown["verdict"].to(str),
                            ("passed", chip("Passed", variant="ok", size="sm")),
                            ("failed", chip("Failed", variant="danger", size="sm")),
                            chip(label, size="sm"),
                        ),
                    ),
                ),
            ),
            id=LATEST_CARD,
            tab_index=-1,
            aria_label="Latest run",
            min_width="0",
        ),
    )


def _score(row: Any) -> rx.Component:
    outcome = row["outcome"].to(str)
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.el.strong(row["name"].to(str)),
                rx.match(
                    row["tone"].to(str),
                    ("ok", chip(outcome, variant="ok", size="sm")),
                    ("danger", chip(outcome, variant="danger", size="sm")),
                    chip(outcome, size="sm"),
                ),
                rx.el.span(row["gate"].to(str), style=NOTE),
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=f"{var('v-8')} {var('sp-8')}",
            ),
            rx.el.div(row["reason"].to(str), overflow_wrap="anywhere"),
        ),
    )


def _conversation() -> rx.Component:
    shown = cast(Any, CallerRunsState.dialog)
    state = shown["state"].to(str)
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(rx.cond(state == "shown", shown["caller"].to(str), "Conversation")),
                rx.dialog.description(
                    rx.match(
                        state,
                        ("shown", shown["sentence"].to(str)),
                        ("failed", shown["unread"].to(str)),
                        "Reading the conversation…",
                    )
                ),
                rx.el.div(
                    rx.cond(
                        state == "shown",
                        rx.fragment(
                            rx.el.ol(
                                rx.foreach(CallerRunsState.transcript, message_bubble),
                                aria_label="Messages",
                                style=LIST,
                            ),
                            section_label("Results"),
                            rx.el.ul(
                                rx.foreach(CallerRunsState.scores, _score),
                                aria_label="Results",
                                style=LIST,
                            ),
                        ),
                    ),
                    rx.el.div(
                        button(
                            "Close", on_click=cast(Any, CallerRunsState.close_conversation)(False)
                        ),
                        display="flex",
                        justify_content="flex-end",
                    ),
                    style=STACK,
                    margin_top=var("v-14"),
                ),
                max_width="640px",
                on_close_auto_focus=cast(Any, CallerRunsState.focus_opener),
            ),
            open=cast(rx.Var[bool], rx.cond(state, True, False)),
            on_open_change=cast(Any, CallerRunsState.close_conversation),
        ),
    )


def caller_runs() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _run_card(),
            _latest_card(),
            ask(
                "Cancel this run?",
                "Conversations that wait never start, and those that go on end after their "
                "current turn. What has finished stays.",
                "Keep running",
                "Cancel run",
                on_go=cast(Any, CallerRunsState.cancel_run),
                is_open=cast(rx.Var[bool], CallerRunsState.asks_to_cancel),
                on_keep=cast(Any, CallerRunsState.keep_run),
                on_closed=cast(Any, CallerRunsState.focus_run_button),
            ),
            _conversation(),
            # A stored change of a caller also changes what a run has, so the cards read again.
            rx.el.span(
                key=CallersState.message_id,
                hidden=True,
                on_mount=cast(Any, CallerRunsState.read_runs),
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
