"""The selected conversation beside the table: its summary, four values and its timeline."""

from typing import Any, Final, cast

import reflex as rx
from reflex.vars.function import FunctionVar

from management_app.components.controls import button
from management_app.components.display import (
    EventTone,
    card,
    tile_group,
    timeline,
    timeline_event,
)
from management_app.components.frame import Delayed
from management_app.components.save_case import save_case_dialog, save_case_result
from management_app.components.states import error_state
from management_app.components.time_display import time_display, zone_name
from management_app.state.conversation_panel import PANEL
from management_app.state.conversation_timeline import Entry, Line, Timeline
from management_app.state.conversations import ConversationsState
from management_app.state.save_case import SaveCaseState
from management_app.theme import var

_OPENER: Final = "conversation-save-case"
_BESIDE: Final = "@media (min-width: 1181px)"
_COPY: Final = rx.Var(
    "(async (id) => { try { await navigator.clipboard.writeText(id); return [id, 'copied']; } "
    "catch { return [id, 'refused']; } })"
).to(FunctionVar)
_RETRY: Final = [rx.set_focus(PANEL), ConversationsState.read_again]
_OTHER: Final = [rx.set_focus(PANEL), ConversationsState.open_other]


def _entry(entry: rx.Var[Entry]) -> Any:
    shown = cast(Any, entry)
    time = rx.cond(shown.instant != "", time_display(shown.instant), shown.time)
    other = button("Open the other part", size="sm", on_click=cast(Any, _OTHER))
    detail = cast(Any, rx.cond(shown.link != "", other, shown.detail))

    def event(tone: EventTone) -> rx.Component:
        return timeline_event(cast(Any, time), shown.title, detail, tone=tone, relative=True)

    return rx.match(
        shown.tone, ("warning", event("warn")), ("error", event("danger")), event("neutral")
    )


def _times(conversation: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            "Times in ",
            zone_name(),
            " · ",
            time_display(conversation.start),
            rx.cond(conversation.duration != "", rx.fragment(" · ", conversation.duration)),
        ),
    )


def _line(line: rx.Var[Line]) -> Any:
    shown = cast(Any, line)
    return rx.fragment(
        rx.el.dt(shown.label, color=var("fg-subtle")), rx.el.dd(shown.value, margin="0")
    )


def _summary(conversation: Any) -> rx.Component:
    lines = cast(Any, conversation["summary"])
    muted = {"margin": "0", "color": var("fg-muted"), "font_size": var("fs-12")}
    return card(
        rx.cond(
            lines.length() > 0,
            rx.fragment(
                rx.el.dl(
                    rx.foreach(lines, _line),
                    margin=f"0 0 {var('v-10')}",
                    display="grid",
                    grid_template_columns="96px minmax(0, 1fr)",
                    gap=f"{var('v-8')} {var('sp-8')}",
                    font_size=var("fs-12-5"),
                ),
                rx.el.p("Written by a model. It can be wrong.", **muted),
            ),
            rx.el.p("No summary", **muted),
        ),
        title="Summary",
    )


def _shown(conversation: Any) -> Any:
    entries = cast(rx.Var[list[Entry]], conversation["entries"])  # .entries is a Reflex method
    return rx.fragment(
        tile_group(
            "Timings and counts",
            "metric",
            ("p50", conversation.p50),
            ("p95", conversation.p95),
            ("Interrupts", conversation.interrupts.to_string()),
            ("Tools", conversation.tools.to_string()),
        ),
        rx.el.div(
            timeline(cast(rx.Component, rx.foreach(entries, _entry))),
            role="group",
            aria_label="Events",
            tab_index=0,
            margin_top=var("v-12"),
            style={
                _BESIDE: {"max_height": "max(160px, calc(100vh - 340px))", "overflow_y": "auto"}
            },
        ),
    )


def _actions(shown: Any) -> rx.Component:
    state, record = ConversationsState, ConversationsState.conversation_id
    copy = rx.run_script(cast(Any, _COPY).call(record), callback=state.show_copy_result)
    refused = cast(Any, state.copy_result) == "refused"
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                shown & SaveCaseState.offered,
                button(
                    "Turn into test case",
                    icon="i-dataset",
                    size="sm",
                    element_id=_OPENER,
                    on_click=cast(Any, SaveCaseState.open_conversation),
                ),
            ),
            button("Copy id", icon="i-copy", size="sm", on_click=copy),
            rx.el.span(
                rx.match(
                    state.copy_result,
                    ("copied", "Id copied"),
                    ("refused", "Couldn't copy. Select the id and copy it."),
                    "",
                ),
                role="status",
            ),
            rx.cond(refused, rx.el.code(record, user_select="all", overflow_wrap="anywhere")),
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            margin_top=var("v-12"),
            font_size=var("fs-12"),
        ),
    )


def conversation_panel(table: rx.Component, *, channel: Any) -> rx.Component:
    """The table with the panel beside it, or below it when narrow.

    The table announces a selection, so only a failed read or a missing record is announced here.
    """
    conversation = cast(rx.Var[Timeline], ConversationsState.timeline)
    state = ConversationsState.panel
    shown = cast(Any, state) == "shown"
    summarized = cast(Any, conversation).summarized
    panel = rx.el.section(
        rx.cond(summarized, _summary(conversation)),
        card(
            rx.match(
                state,
                ("shown", _shown(conversation)),
                (
                    "loading",
                    Delayed.create(
                        rx.el.p("Loading", margin="0", color=var("fg-muted")),
                        active=cast(rx.Var[bool], cast(Any, state) == "loading"),
                        delay=1000,
                    ),
                ),
                (
                    "gone",
                    rx.el.p("This conversation is no longer available.", role="alert", margin="0"),
                ),
                ("failed", error_state("Timeline unavailable", on_retry=_RETRY)),
                rx.el.p(
                    "Select a conversation to see its timeline.",
                    margin="0",
                    color=var("fg-muted"),
                ),
            ),
            rx.cond(cast(Any, ConversationsState.conversation_id) != "", _actions(shown)),
            save_case_result(),
            title=cast(rx.Component, rx.cond(shown, "Conversation", "Timeline")),
            subtext=cast(rx.Component, rx.cond(shown, _times(conversation))),
            right=rx.cond(shown, channel),
        ),
        id=PANEL,
        aria_label="Selected conversation",
        aria_busy=cast(Any, state) == "loading",
        tab_index=-1,
        min_width="0",
        display="grid",
        grid_template_columns="minmax(0, 1fr)",
        gap=var("v-14"),
        style={
            _BESIDE: {
                "position": "sticky",
                "top": f"calc({var('top-h')} + {var('v-14')})",
                # With the summary, the panel can be higher than the window.
                "max_height": rx.cond(
                    summarized, f"calc(100vh - {var('top-h')} - 2 * {var('v-14')})", "none"
                ),
                "overflow_y": rx.cond(summarized, "auto", "visible"),
            }
        },
    )
    return cast(
        rx.Component,
        rx.el.div(
            table,
            panel,
            save_case_dialog(_OPENER),
            display="grid",
            align_items="start",
            gap=f"{var('v-14')} {var('sp-14')}",
            grid_template_columns="minmax(0, 1fr)",
            style={_BESIDE: {"grid_template_columns": "minmax(0, 1fr) minmax(280px, 340px)"}},
        ),
    )
