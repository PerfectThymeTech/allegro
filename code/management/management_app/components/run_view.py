"""What the pages that show a run share: its judges, its failed conversations and the dialogs."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_try import NOTE, STACK, call_waits, message_bubble
from management_app.components.configuration_graph import Interval
from management_app.components.control_selection import Choice, segmented
from management_app.components.controls import button, chip
from management_app.components.display import MeterSegment, meter, section_label
from management_app.components.evaluation_page import ask
from management_app.components.lab_recordings import call_recording
from management_app.components.states import inline_notice
from management_app.theme import var

SECONDS_BETWEEN_READS = 5
LIST = {**STACK, "margin": "0", "padding": "0", "list_style": "none"}


def unread_notice(state: Any, message: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            message,
            rx.el.div(
                inline_notice("danger", message),
                button("Try again", size="sm", on_click=state.read_runs),
                style=STACK,
                justify_items="start",
            ),
        ),
    )


def follow_run(state: Any) -> rx.Component:
    """Reads again while something can change without the reader."""
    return cast(
        rx.Component,
        rx.cond(
            state.follows,
            Interval.create(
                seconds=SECONDS_BETWEEN_READS, visible_only=True, on_tick=state.read_runs
            ),
        ),
    )


def target_choice(state: Any, *, alone: bool = False) -> rx.Component:
    """What to run on. During a run there is nothing to choose.

    Without a draft only the live version is left; `alone` names it all the same.
    """
    labels = state.choices
    return cast(
        rx.Component,
        rx.cond(
            state.run_action == "start",
            rx.cond(
                labels["draft"],
                segmented(
                    "Run on",
                    [Choice(key, cast(str, labels[key].to(str))) for key in ("draft", "live")],
                    cast(rx.Var[str], state.target),
                    on_change=state.choose,
                ),
                rx.el.p(labels["live"].to(str), margin="0") if alone else None,
            ),
        ),
    )


def verdict_chip(verdict: Any, label: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.match(
            verdict,
            ("passed", chip("Passed", variant="ok", size="sm")),
            ("failed", chip("Failed", variant="danger", size="sm")),
            chip(label, size="sm"),
        ),
    )


def judge_list(state: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.ul(rx.foreach(state.run_judges, _judge), aria_label="Judges", style=LIST),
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


def failure_list(state: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.ul(
            rx.foreach(state.failures, lambda row: _conversation(state, row, "failure")),
            aria_label="Failed conversations",
            style=LIST,
        ),
    )


def recorded_list(state: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.ul(
            rx.foreach(state.recorded_calls, lambda row: _conversation(state, row, "call")),
            aria_label="Recorded calls",
            style=LIST,
        ),
    )


def _conversation(state: Any, row: Any, listed: str) -> rx.Component:
    position = row["position"].to(str)
    label = row["label"].to(str)
    voice = cast(Any, rx.cond(row["voice"], ", Voice", ""))
    also = cast(Any, rx.cond(row["label"], f", {label}", ""))
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.el.strong(row["caller"].to(str)),
                rx.cond(row["voice"], rx.fragment(" ", chip("Voice", size="sm"))),
                rx.cond(
                    row["label"],
                    rx.fragment(
                        " ",
                        rx.cond(
                            label == "New in your draft",
                            chip(label, variant="danger", size="sm"),
                            chip(label, size="sm"),
                        ),
                    ),
                ),
                " · ",
                row["judge"].to(str),
                min_width="0",
            ),
            rx.el.div(row["reason"].to(str), overflow_wrap="anywhere"),
            button(
                "Open conversation",
                size="sm",
                accessible_name=f"Open conversation with {row['caller'].to(str)}{voice}{also}",
                on_click=state.open_conversation(position, listed),
                element_id=f"run-{listed}-{position}",
            ),
            key=position,
            style=STACK,
            justify_items="start",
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
            rx.cond(row["slowest"].to(str) != "", rx.el.div(row["slowest"].to(str), style=NOTE)),
        ),
    )


def cancel_question(
    state: Any,
    detail: str = "Conversations that wait never start, and those that go on end after their "
    "current turn. What has finished stays.",
) -> rx.Component:
    return ask(
        "Cancel this run?",
        detail,
        "Keep running",
        "Cancel run",
        on_go=state.cancel_run,
        is_open=state.asks_to_cancel,
        on_keep=state.keep_run,
        on_closed=state.focus_run_button,
    )


def refusal(state: Any) -> rx.Component:
    """Why the last start or cancel was refused and, for the owner, what is wrong in the draft."""
    refused, problems = state.run_refused, state.problems
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(refused, inline_notice("danger", refused)),
            rx.cond(
                problems.length() > 0,
                rx.el.ul(
                    rx.foreach(problems, lambda text: rx.el.li(text.to(str))),
                    aria_label="Problems of the draft",
                ),
            ),
            role="alert",
        ),
    )


def conversation_dialog(
    state: Any, *, above: rx.Component | None = None, action: rx.Component | None = None
) -> rx.Component:
    """A conversation and its results, with an optional part above them and beside **Close**.

    A state that names in `about` what the dialog is for keeps that as its description.
    """
    shown = state.dialog
    step = shown["state"].to(str)
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title(
                    rx.cond(shown["caller"], shown["caller"].to(str), "Conversation"),
                    overflow_wrap="anywhere",
                ),
                rx.dialog.description(
                    rx.cond(
                        shown["about"],
                        shown["about"].to(str),
                        rx.match(
                            step,
                            ("shown", shown["sentence"].to(str)),
                            ("failed", shown["unread"].to(str)),
                            "Reading the conversation…",
                        ),
                    )
                ),
                rx.el.div(
                    above,
                    rx.cond(
                        step == "shown",
                        rx.fragment(
                            rx.cond(
                                shown["channel"].to(str) == "voice",
                                call_recording(
                                    shown["recording"].to(str),
                                    shown["started"].to(str),
                                    ended=cast(Any, rx.Var.create(True)),
                                    left=shown["left"].to(str),
                                ),
                            ),
                            call_waits(shown),
                            rx.el.ol(
                                rx.foreach(state.transcript, message_bubble),
                                aria_label="Messages",
                                style=LIST,
                            ),
                            section_label("Results"),
                            rx.el.ul(
                                rx.foreach(state.scores, _score), aria_label="Results", style=LIST
                            ),
                        ),
                    ),
                    rx.el.div(
                        button("Close", on_click=state.close_conversation(False)),
                        action,
                        display="flex",
                        flex_wrap="wrap",
                        justify_content="flex-end",
                        gap=f"{var('v-8')} {var('sp-8')}",
                    ),
                    style=STACK,
                    margin_top=var("v-14"),
                ),
                max_width="640px",
                on_close_auto_focus=state.focus_opener,
            ),
            open=cast(rx.Var[bool], rx.cond(step, True, False)),
            on_open_change=state.close_conversation,
        ),
    )
