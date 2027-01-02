"""Simulated callers page at `/callers` (v2 shell): who calls like a customer, and the editor."""

from functools import partial
from typing import Any, cast

import reflex as rx

from management_app.components.attack_set import (
    attacks_button,
    attacks_subtitle,
    attacks_warning,
)
from management_app.components.caller_editor import caller_editor
from management_app.components.caller_runs import caller_runs, latest_result
from management_app.components.caller_try import caller_try
from management_app.components.configuration_graph import ConfigurationLeaveGuard
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip
from management_app.components.display import card, page_header, row_group, selectable_row
from management_app.components.evaluation_page import CountProbe, LeaveQuestion, ask
from management_app.components.frame import page_content
from management_app.components.states import empty_state, inline_notice
from management_app.state.callers import NEW, NEW_BUTTON, CallersState
from management_app.theme import var

GONE = "This simulated caller doesn't exist or was archived."
ARCHIVE_NOTE = "This can't be undone. Earlier versions stay stored for past results."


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
                    gap=f"{var('v-14')} {var('sp-14')}",
                    grid_template_columns="repeat(auto-fit, minmax(min(100%, 150px), 1fr))",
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
            latest_result(caller["id"].to(str)),
            display="inline-flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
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
                rx.cond(
                    cast(Any, CallersState.rows).length() > 0,
                    row_group("Simulated callers", rx.foreach(CallersState.rows, _row)),
                ),
                title="All callers",
                subtext=cast(rx.Var[str], CallersState.total),
            ),
            rx.cond(
                CallersState.selected != "",
                rx.el.div(
                    caller_editor(),
                    caller_try(),
                    display="grid",
                    align_items="start",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    grid_template_columns="minmax(0, 1fr)",
                    style={
                        "@media (min-width: 1440px)": {
                            "grid_template_columns": "minmax(0, 1fr) minmax(300px, 400px)"
                        }
                    },
                ),
                rx.cond(
                    CallersState.unknown_link,
                    inline_notice("info", f"{GONE} Pick another one in the list."),
                ),
            ),
            display="grid",
            align_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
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
                cast(
                    rx.Var[str],
                    rx.cond(
                        CallersState.can_edit,
                        "Choose New caller to describe the first one.",
                        "An editor can add the first one.",
                    ),
                ),
            ),
            display="grid",
            gap=f"{var('v-14')} {var('sp-14')}",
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
                caller_runs(),
                rx.cond(
                    (cast(Any, CallersState.rows).length() > 0) | (CallersState.selected != ""),
                    _library(),
                    rx.cond(CallersState.status == "ready", _empty()),
                ),
                display="grid",
                grid_template_columns="minmax(0, 1fr)",
                gap=f"{var('v-14')} {var('sp-14')}",
            ),
        ),
    )


def _questions() -> rx.Component:
    dialog = partial(ask, on_keep=CallersState.keep, on_closed=CallersState.restore_focus)
    question = cast(rx.Var[str], CallersState.question)
    name = cast(Any, CallersState.saved)["name"].to(str)
    discard = dialog(
        "Discard your unsaved changes?",
        "What you typed for this simulated caller isn't stored yet.",
        "Keep editing",
        "Discard changes",
        on_go=cast(Any, CallersState.discard),
        is_open=(question == "select") | (question == "current"),
    )
    archive = dialog(
        f"Archive {name}?",
        cast(
            rx.Var[str],
            rx.cond(
                CallersState.dirty,
                f"{ARCHIVE_NOTE} Your unsaved changes are lost.",
                ARCHIVE_NOTE,
            ),
        ),
        "Keep caller",
        "Archive caller",
        on_go=cast(Any, CallersState.archive),
        is_open=question == "archive",
    )
    return cast(rx.Component, rx.fragment(discard, archive))


def callers_content() -> rx.Component:
    # It stays while the list loads, because a button can have the focus.
    changeable = CallersState.can_edit & (
        (CallersState.status == "ready") | (CallersState.status == "loading")
    )
    return cast(
        rx.Component,
        rx.el.div(
            page_header(
                "Simulated callers",
                subtitle=attacks_subtitle(
                    "Agents that call or write to Allegro like a customer.", changeable
                ),
                actions=(
                    attacks_button(CallersState, changeable),
                    cast(
                        rx.Component,
                        rx.cond(
                            changeable,
                            button(
                                "New caller",
                                icon="i-plus",
                                on_click=cast(Any, CallersState.select)(NEW),
                                element_id=NEW_BUTTON,
                            ),
                        ),
                    ),
                ),
            ),
            attacks_warning(CallersState),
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
            LeaveQuestion.create(
                dirty=CallersState.dirty,
                pending=CallersState.waiting_for_form,
                on_leave=cast(Any, CallersState.leave),
            ),
            CountProbe.create(page="", title_stem="", key=CallersState.count),
            width="100%",
        ),
    )
