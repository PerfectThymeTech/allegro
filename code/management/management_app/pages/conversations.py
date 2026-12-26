"""Conversations at `/conversations` in Console v2: running and past ones, without content."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button, chip
from management_app.components.display import card, page_header
from management_app.components.frame import Delayed
from management_app.components.icons import icon
from management_app.components.states import (
    empty_state,
    error_state,
    inline_notice,
    loading_state,
)
from management_app.components.table import TableColumn, TableRow, data_table
from management_app.state.conversations import MORE, TABLE, ConversationsState, Row
from management_app.theme import var

COLUMNS = (
    TableColumn("Started (UTC)"),
    TableColumn("Channel"),
    TableColumn("Length", numeric=True),
    TableColumn("Path"),
    TableColumn("Outcome"),
)
_RETRY = [rx.set_focus(TABLE), ConversationsState.load]


def _whole(label: Any) -> Any:
    """Keep a chip at its own width; the table scrolls instead."""
    return rx.el.div(label, width="max-content")


def _channel(row: Any) -> Any:
    return rx.match(
        row.channel,
        ("Voice", chip("Voice", variant="voice", icon="i-mic", size="sm")),
        ("Text", chip("Text", variant="text", icon="i-chat", size="sm")),
        chip(row.channel, size="sm"),
    )


def _outcome(row: Any) -> Any:
    return rx.match(
        row.outcome,
        ("Resolved", chip("Resolved", variant="ok", size="sm")),
        ("Tool timeout", chip("Tool timeout", variant="danger", size="sm")),
        ("Error", chip("Error", variant="danger", size="sm")),
        ("Running", chip("Running", variant="voice", dot=True, size="sm")),
        chip(row.outcome, size="sm"),
    )


def _path(row: Any) -> Any:
    """The last two agents; a row that hides others is focusable and names them all."""
    shown = rx.fragment(
        rx.cond(
            row.previous != "",
            rx.el.span(row.previous, " › ", color=var("fg-muted")),
        ),
        rx.el.span(row.last, font_weight=var("fw-650")),
    )
    everyone = rx.cond(row.incomplete, f"{row.agents} (some agents may be missing)", row.agents)
    return rx.cond(
        row.hides,
        rx.tooltip(
            rx.el.span(
                rx.el.span(shown, aria_hidden="true"),
                rx.el.span(everyone, class_name="allegro-sr-only"),
                tab_index=0,
                position="relative",
                border_radius=var("r-6"),
            ),
            content=everyone,
            class_name="allegro-tooltip",
        ),
        shown,
    )


def _row(row: Any) -> TableRow:
    return TableRow(
        row.key, (row.start, _whole(_channel(row)), row.duration, _path(row), _whole(_outcome(row)))
    )


def _number() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.span(ConversationsState.count, role="status", color=var("fg-muted")),
            rx.cond(
                ConversationsState.count_failed,
                button("Retry", size="sm", on_click=cast(Any, _RETRY)),
            ),
            display="flex",
            align_items="center",
            gap=var("sp-8"),
            margin_left="auto",
        ),
    )


def _more() -> rx.Component:
    """Below the table, and the place that gets the focus once the button is gone."""
    shown = cast(Any, ConversationsState.rows).length()
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.span(f"{shown} conversations shown", role="status", class_name="allegro-sr-only"),
            rx.cond(
                ConversationsState.more_failed,
                rx.el.p("More conversations unavailable. Try again.", role="alert", margin="0"),
            ),
            rx.cond(
                ConversationsState.more,
                button(
                    "Show 50 more",
                    on_click=cast(Any, ConversationsState.load_more),
                    busy=cast(rx.Var[bool], ConversationsState.more_loading),
                ),
            ),
            rx.cond(
                ConversationsState.limited,
                rx.el.p(
                    "Narrow the filters to see older conversations.",
                    margin="0",
                    color=var("fg-muted"),
                ),
            ),
            id=MORE,
            role="group",
            aria_label="More conversations",
            tab_index=-1,
            position="relative",
            display="grid",
            justify_items="center",
            gap=var("sp-8"),
            padding_top=var("sp-12"),
        ),
    )


def _results() -> Any:
    return rx.match(
        ConversationsState.empty,
        (
            "none",
            empty_state(
                "i-conv", "No conversations yet", "Conversations appear here once they start."
            ),
        ),
        (
            "no_match",
            empty_state(
                "i-filter",
                "No conversations match these filters",
                "Clear the filters to see the last 30 days.",
                action=button(
                    "Clear filters",
                    on_click=cast(Any, [rx.set_focus(TABLE), ConversationsState.clear_filters]),
                ),
            ),
        ),
        rx.fragment(
            rx.cond(
                ConversationsState.incomplete,
                inline_notice(
                    "info",
                    "This result may be incomplete. Some matching conversations can be missing.",
                ),
            ),
            data_table(
                "Conversations",
                COLUMNS,
                cast(rx.Var[list[Row]], ConversationsState.rows),
                empty="",
                render_row=_row,
            ),
            _more(),
        ),
    )


def _table() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.p(
                    rx.el.span(icon("i-shield", size=14), color=var("ok-ink")),
                    "Events, timings and outcomes only. Production transcripts are not stored. "
                    "Test transcripts stay with their owner for 30 days.",
                    display="grid",
                    grid_template_columns="auto minmax(0, 1fr)",
                    align_items="center",
                    gap=var("sp-8"),
                    margin="0 0 12px",
                    color=var("fg-muted"),
                ),
                Delayed.create(
                    loading_state(card_sized=True),
                    active=cast(rx.Var[bool], ConversationsState.loading),
                    delay=1000,
                ),
                rx.cond(
                    ConversationsState.failed,
                    error_state("Conversations unavailable", on_retry=_RETRY),
                    rx.cond(~cast(Any, ConversationsState.loading), _results()),
                ),
            ),
            id=TABLE,
            aria_label="Conversations",
            aria_busy=ConversationsState.loading,
            tab_index=-1,
            min_width="0",
            font_size=var("fs-13"),
        ),
    )


@rx.memo
def conversations_content() -> rx.Component:
    """Start the reads when the access gate mounts the page, not on route load."""
    return cast(
        rx.Component,
        rx.fragment(
            page_header(
                "Conversations",
                subtitle=(
                    "Every voice and text conversation, with timings and handovers. "
                    "Content-safe by default."
                ),
            ),
            rx.el.div(
                _number(),
                display="flex",
                align_items="center",
                flex_wrap="wrap",
                gap=var("sp-8"),
                margin_bottom=var("sp-12"),
            ),
            _table(),
            on_mount=ConversationsState.load,
        ),
    )
