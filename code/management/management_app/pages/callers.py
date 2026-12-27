"""Simulated callers page at `/callers` (v2 shell): who calls like a customer, and the editor."""

from functools import partial
from typing import Any, cast

import reflex as rx

from management_app.components.caller_editor import caller_editor
from management_app.components.configuration_graph import ConfigurationLeaveGuard
from management_app.components.control_toast import toast_region
from management_app.components.controls import chip
from management_app.components.display import card, page_header, row_group, selectable_row
from management_app.components.evaluation_page import CountProbe, LeaveQuestion, ask
from management_app.components.frame import page_content
from management_app.components.states import empty_state, inline_notice
from management_app.state.callers import CallersState
from management_app.theme import var

GONE = "This simulated caller doesn't exist or was archived."


def _step(number: int, title: str, detail: str | rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(f"{number}. {title}", font_weight=var("fw-650"), font_size=var("fs-13")),
            rx.el.div(detail, font_size=var("fs-12"), color=var("fg-muted")),
            min_width="0",
        ),
    )


def _strip() -> rx.Component:
    """How simulated callers work, in the order in which it happens."""
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.ol(
                    _step(1, "Instructions", "Say what the caller wants and how they behave."),
                    _step(2, "Caller agent", "It plays the caller and calls or writes."),
                    _step(3, "Allegro", cast(rx.Var[str], CallersState.live)),
                    _step(4, "Judges", "They score the finished conversation."),
                    _step(5, "Quality and datasets", "Results count there."),
                    margin="0",
                    padding="0",
                    list_style="none",
                    display="grid",
                    gap=var("sp-14"),
                    grid_template_columns="repeat(auto-fit, minmax(min(100%, 150px), 1fr))",
                ),
                rx.el.p(
                    "You can't start a call here yet.",
                    margin=f"{var('sp-10')} 0 0",
                    font_size=var("fs-12"),
                    color=var("fg-muted"),
                ),
            ),
            aria_label="How simulated callers work",
            on_mount=CallersState.read_live,
        ),
    )


def _row(caller: Any) -> rx.Component:
    return selectable_row(
        "i-sim",
        caller["name"].to(str),
        rx.el.span(
            caller["summary"].to(str),
            chip(caller["channel"].to(str), size="sm"),
            display="inline-flex",
            flex_wrap="wrap",
            align_items="center",
            gap=var("sp-8"),
        ),
        key=caller["id"].to(str),
        selected=CallersState.selected,
        on_select=CallersState.select,
    )


def _library() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            card(
                row_group("Simulated callers", rx.foreach(CallersState.rows, _row)),
                title="All callers",
                subtext=cast(rx.Var[str], CallersState.total),
            ),
            rx.cond(
                cast(Any, CallersState.saved).length() > 0,
                # A second child, such as "Try it", gets its own column on a wide screen.
                rx.el.div(
                    caller_editor(),
                    display="grid",
                    align_items="start",
                    gap=var("sp-14"),
                    grid_template_columns="minmax(0, 1fr)",
                ),
                rx.cond(
                    CallersState.unknown_link,
                    inline_notice("info", f"{GONE} Pick another one in the list."),
                ),
            ),
            display="grid",
            align_items="start",
            gap=var("sp-14"),
            grid_template_columns="minmax(260px, 340px) minmax(0, 1fr)",
            style={"@media (max-width: 1180px)": {"grid_template_columns": "minmax(0, 1fr)"}},
        ),
    )


def _empty() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(CallersState.unknown_link, inline_notice("info", GONE)),
            empty_state(
                "i-sim",
                "No simulated callers yet",
                "A simulated caller calls or writes to Allegro like a customer.",
            ),
            display="grid",
            gap=var("sp-14"),
        ),
    )


def _content() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            CallersState.status == "missing",
            empty_state(
                "i-sim",
                "Simulated callers aren't set up here",
                "This environment has no storage for simulated callers. Ask the people who run it.",
            ),
            rx.el.div(
                _strip(),
                rx.cond(
                    cast(Any, CallersState.rows).length() > 0,
                    _library(),
                    rx.cond(CallersState.status == "ready", _empty()),
                ),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=var("sp-14"),
            ),
        ),
    )


def _questions() -> rx.Component:
    dialog = partial(ask, on_keep=CallersState.keep, on_closed=CallersState.restore_focus)
    question = cast(rx.Var[str], CallersState.question)
    return dialog(
        "Discard your unsaved changes?",
        "What you typed for this simulated caller isn't stored yet.",
        "Keep editing",
        "Discard changes",
        on_go=cast(Any, CallersState.discard),
        is_open=(question == "select") | (question == "current"),
    )


def callers_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Simulated callers",
                subtitle="Agents that call or write to Allegro like a customer.",
            ),
            page_content(
                loading=cast(rx.Var[bool], CallersState.status == "loading"),
                error=cast(rx.Var[str], CallersState.error),
                on_retry=CallersState.load,
                content=_content(),
            ),
            _questions(),
            toast_region(
                cast(rx.Var[int], CallersState.message_id), cast(rx.Var[str], CallersState.message)
            ),
            ConfigurationLeaveGuard.create(dirty=CallersState.dirty),
            LeaveQuestion.create(dirty=CallersState.dirty, on_leave=cast(Any, CallersState.leave)),
            CountProbe.create(page="", title_stem="", key=CallersState.count),
            width="100%",
        ),
    )
