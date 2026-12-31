"""The Last conversation panel: try the caller once, watch the messages and read how it ended."""

from typing import Any, cast

import reflex as rx

from management_app.components.caller_listen_js import ListenIn
from management_app.components.configuration_graph import Interval
from management_app.components.controls import button, chip
from management_app.components.display import card, facts
from management_app.components.evaluation_page import reader
from management_app.components.formatted_text_js import MessageText
from management_app.components.lab_recordings import call_recording, delete_recordings
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display
from management_app.state.caller_try import CallerTryState
from management_app.theme import var

NOTE = {"margin": "0", "font_size": var("fs-12"), "color": var("fg-muted")}
STACK = {
    "display": "grid",
    "grid_template_columns": "minmax(0, 1fr)",
    "gap": f"{var('v-10')} {var('sp-10')}",
    "font_size": var("fs-13"),
}
SECONDS_BETWEEN_READS = 2


def call_waits(shown: Any) -> rx.Component:
    """The slowest first sound and the slowest answer of a call that has ended."""
    return cast(
        rx.Component,
        rx.cond(
            shown["answer"],
            facts(
                ("First sound", shown["first_sound"].to(str)), ("Answer", shown["answer"].to(str))
            ),
        ),
    )


def message_bubble(message: Any) -> rx.Component:
    caller = message["speaker"].to(str) == "caller"
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.div(
                rx.el.strong(message["name"].to(str), color=var("fg")),
                " · ",
                time_display(message["at"].to(str), mode="second"),
                style=NOTE,
            ),
            MessageText.create(text=message["text"].to(str), tree=message["tree"].to(dict)),
            key=message["position"].to(str),
            max_width="88%",
            justify_self=rx.cond(caller, "end", "start"),
            padding="8px 12px",
            border_radius=var("r-10"),
            border=f"1px solid {var('line')}",
            background=rx.cond(caller, var("surface-2"), var("surface")),
        ),
    )


def _transcript() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.ol(
                rx.foreach(CallerTryState.messages, message_bubble),
                style=STACK,
                margin="0",
                padding="0",
                list_style="none",
            ),
            role="log",
            aria_label="Messages",
            aria_live=cast(Any, CallerTryState.panel)["announce"].to(str),
            tab_index=0,
            max_height="min(480px, 60vh)",
            overflow_y="auto",
            # Reversed, a browser keeps the newest message in view until the reader scrolls up.
            display="flex",
            flex_direction="column-reverse",
        ),
    )


def record_choice(state: Any, name: str) -> rx.Component:
    """The choice to record the voice calls of one start."""
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.label(
                rx.el.input(
                    type="checkbox",
                    id=name,
                    checked=state.record,
                    on_change=state.choose_recording,
                    aria_describedby=f"{name}-note",
                ),
                "Record the calls",
                display="flex",
                align_items="center",
                gap=f"{var('v-8')} 8px",
            ),
            rx.el.p("The recordings are deleted after 30 days.", id=f"{name}-note", style=NOTE),
        ),
    )


def _controls() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(CallerTryState.off != "", rx.el.p(CallerTryState.off, style=NOTE)),
            rx.cond(
                CallerTryState.offers_recording, record_choice(CallerTryState, "caller-record")
            ),
            button(
                cast(Any, CallerTryState.action_label),
                on_click=cast(Any, CallerTryState.act)(CallerTryState.action),
                disabled=cast(Any, CallerTryState.off != ""),
                busy=cast(Any, CallerTryState.busy),
                element_id="caller-try",
            ),
            style=STACK,
            justify_items="start",
        ),
    )


def caller_try() -> rx.Component:
    panel = cast(Any, CallerTryState.panel)
    state, result = panel["state"].to(str), panel["result"].to(str)
    running = state == "running"
    talked = running | (state == "ended")
    refused, unread = panel["refused"].to(str), panel["unread"].to(str)
    started_by = panel["by"].to(str)
    known = (
        ("Caller", panel["version"].to(str)),
        ("Live version", panel["revision"].to(str)),
        ("Started", time_display(panel["started"].to(str), mode="stamp")),
    )
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.div(
                    rx.el.div(
                        rx.cond(CallerTryState.can_edit, _controls()),
                        rx.cond(
                            CallerTryState.spoken,
                            ListenIn.create(
                                path=panel["sound"].to(str),
                                on_listen=cast(Any, CallerTryState.listen),
                            ),
                        ),
                        display="flex",
                        flex_wrap="wrap",
                        align_items="center",
                        gap=f"{var('v-10')} {var('sp-16')}",
                    ),
                    rx.cond(
                        CallerTryState.only_text,
                        rx.el.p("Only the transcript is kept.", style=NOTE),
                    ),
                    rx.el.div(
                        rx.cond(refused, inline_notice("danger", refused)),
                        role="alert",
                    ),
                    rx.cond(
                        unread,
                        rx.el.div(
                            inline_notice("danger", unread),
                            button(
                                "Read again",
                                size="sm",
                                on_click=cast(Any, CallerTryState.read_again),
                            ),
                            style=STACK,
                            justify_items="start",
                        ),
                    ),
                    rx.el.p(
                        rx.match(
                            state,
                            (
                                "starting",
                                rx.cond(
                                    CallerTryState.spoken,
                                    "Starting the call…",
                                    "Starting the conversation…",
                                ),
                            ),
                            ("none", "This caller has had no conversation yet."),
                            ("loading", rx.cond(unread, "", "Loading…")),
                            panel["sentence"].to(str),
                        ),
                        role="status",
                        margin="0",
                    ),
                    rx.cond(
                        talked,
                        rx.fragment(
                            rx.cond(
                                running,
                                rx.el.p(
                                    panel["agent"].to(str),
                                    " is answering · ",
                                    panel["length"].to(str),
                                    style=NOTE,
                                ),
                            ),
                            rx.cond(
                                started_by,
                                facts(*known, ("Started by", started_by)),
                                facts(*known),
                            ),
                            call_waits(panel),
                            rx.cond(
                                panel["channel"].to(str) == "voice",
                                call_recording(
                                    panel["recording"].to(str),
                                    panel["started"].to(str),
                                    ended=~running,
                                    left=panel["left"].to(str),
                                ),
                            ),
                            _transcript(),
                            rx.cond(
                                panel["deletable"],
                                delete_recordings(panel["deletable"].to(str)),
                            ),
                        ),
                    ),
                    rx.cond(
                        running,
                        Interval.create(
                            seconds=SECONDS_BETWEEN_READS,
                            visible_only=True,
                            on_tick=cast(Any, CallerTryState.read_again),
                        ),
                    ),
                    style=STACK,
                ),
                title="Last conversation",
                right=cast(
                    rx.Component,
                    rx.cond(
                        talked,
                        rx.match(
                            result,
                            ("running", chip("Running", variant="agent", size="sm", dot=True)),
                            ("goal_reached", chip("Goal reached", variant="ok", size="sm")),
                            ("error", "caller_silent", chip("Error", variant="danger", size="sm")),
                            chip(panel["label"].to(str), size="sm"),
                        ),
                    ),
                ),
            ),
            reader(
                key=CallerTryState.selected,
                on_shown=cast(Any, CallerTryState.open_panel)(CallerTryState.selected),
            ),
            aria_label="Last conversation",
            min_width="0",
        ),
    )
