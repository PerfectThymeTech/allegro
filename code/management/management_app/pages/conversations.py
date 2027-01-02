"""Conversations at `/conversations` in Console v2: no content but a short summary, for editors."""

from collections.abc import Callable
from typing import Any, cast

import reflex as rx

from management_app.components.audible_column import AUDIBLE, audible
from management_app.components.control_toast import toast_region
from management_app.components.controls import button, chip
from management_app.components.conversation_panel import conversation_panel
from management_app.components.display import card, page_header
from management_app.components.frame import Delayed
from management_app.components.icons import icon
from management_app.components.states import (
    empty_state,
    error_state,
    inline_notice,
    loading_state,
    records_off,
)
from management_app.components.table import TableColumn, TableRow, data_table
from management_app.components.time_display import time_display, zone_name
from management_app.state.conversation_export import FAILED, ConversationExportState
from management_app.state.conversation_insights import (
    INSIGHTS,
    ConversationInsightsState,
    Insight,
)
from management_app.state.conversations import (
    ALL,
    MORE,
    NUMBER,
    PERIODS,
    SEARCH,
    TABLE,
    ConversationsState,
    Option,
    Row,
)
from management_app.theme import var

COLUMNS = (
    TableColumn(rx.fragment("Started · ", zone_name())),
    TableColumn("Channel"),
    TableColumn("Length", numeric=True),
    AUDIBLE,
    TableColumn("Path"),
    TableColumn("Outcome"),
)
EDITOR_COLUMNS = (COLUMNS[0], TableColumn("Reason"), *COLUMNS[1:])
EXPORT = "conversations-export"
RECORDS_OFF = "Conversations aren't set up here"
_RETRY = [rx.set_focus(TABLE), ConversationsState.load, ConversationsState.load_options]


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
    """The last two agents; a tooltip and the text for screen readers name them all."""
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
        row.key,
        (
            time_display(row.start, mode="datetime"),
            _whole(_channel(row)),
            row.duration,
            audible(row),
            _path(row),
            _whole(_outcome(row)),
        ),
    )


def _editor_row(row: Any) -> TableRow:
    """The row with the reason after the start."""
    start, *rest = _row(row).cells
    reason = rx.el.div(row.reason, min_width="130px", overflow_wrap="anywhere")
    return TableRow(row.key, (start, reason, *rest))


def _rows(columns: tuple[TableColumn, ...], render_row: Callable[[Any], TableRow]) -> rx.Component:
    return data_table(
        "Conversations",
        columns,
        cast(rx.Var[list[Row]], ConversationsState.rows),
        empty="",
        render_row=render_row,
        selected=cast(rx.Var[str], ConversationsState.selected),
        on_select=cast(Any, ConversationsState.select),
    )


def _found() -> Any:
    """What the search text offers, as buttons that the Tab key reaches next."""
    return rx.el.div(
        rx.foreach(
            cast(rx.Var[list[Option]], ConversationsState.matches),
            lambda match: rx.el.button(
                rx.el.span(match.label, overflow_wrap="anywhere"),
                rx.el.span(match.kind, color=var("fg-muted"), font_size=var("fs-12")),
                type="button",
                on_click=cast(Any, ConversationsState.pick)(match.key),
                class_name="allegro-control allegro-option",
                display="flex",
                justify_content="space-between",
                gap=f"{var('v-8')} {var('sp-8')}",
                width="100%",
                text_align="start",
            ),
        ),
        role="group",
        aria_label="Matching agents and tools",
        class_name="allegro-popup",
        position="absolute",
        z_index="20",
        top="calc(100% + 4px)",
        inset_inline="0",
        max_height="280px",
        overflow_y="auto",
    )


def _search() -> Any:
    """The field keeps its own text, so a slow answer can't undo newer typing."""
    found = cast(Any, ConversationsState.matches).length()
    return rx.el.div(
        rx.el.div(
            icon("i-search", size=14),
            rx.el.input(
                id=SEARCH,
                key=ConversationsState.search_reset,
                type="text",
                default_value=ConversationsState.search,
                on_change=cast(Any, ConversationsState.search_for),
                placeholder="Search agent, tool or id",
                aria_label="Search agent, tool or id",
                auto_complete="off",
                spell_check=False,
                class_name="allegro-control allegro-editor allegro-input",
            ),
            class_name="allegro-input-wrap",
        ),
        rx.el.span(
            rx.cond(found > 0, f"{found} matching agents or tools", ""),
            role="status",
            class_name="allegro-sr-only",
        ),
        rx.cond(found > 0, _found()),
        position="relative",
        flex="1 1 220px",
        max_width="320px",
        min_width="0",
    )


def _select(name: str, shown: Any, value: Any, items: Any, on_change: Any) -> Any:
    return rx.select.root(
        rx.select.trigger(
            rx.el.span(
                shown,
                icon("i-chev-d", size=14),
                display="flex",
                align_items="center",
                gap=f"{var('v-6')} {var('sp-6')}",
            ),
            aria_label=name,
            class_name="allegro-control allegro-select",
        ),
        rx.select.content(items, position="popper", align="start", class_name="allegro-popup"),
        value=value,
        on_change=on_change,
    )


def _item(label: Any, value: Any) -> Any:
    return rx.select.item(label, value=value, class_name="allegro-control allegro-option")


def _menu(name: str, kind: str) -> Any:
    chosen = cast(Any, ConversationsState.chosen)[kind]
    options = cast(Any, ConversationsState.options)[kind]
    return rx.cond(
        options.length() > 0,
        _select(
            f"{name}: {chosen.label}",
            rx.fragment(
                rx.el.span(name, color=var("fg-muted")),
                rx.el.span(chosen.label, font_weight=var("fw-650")),
            ),
            chosen.key,
            rx.fragment(
                _item(ALL.label, ALL.key),
                rx.foreach(options, lambda option: _item(option.label, option.key)),
            ),
            lambda key: cast(Any, ConversationsState.choose)(kind, key),
        ),
    )


def _filters() -> tuple[Any, ...]:
    period = ConversationsState.period
    return (
        _search(),
        _menu("Channel", "channel"),
        _menu("Outcome", "outcome"),
        _menu("Community", "community"),
        _menu("Revision", "revision"),
        _select(
            f"Time: {period}",
            rx.fragment(icon("i-clock", size=14), period),
            period,
            rx.fragment(*(_item(label, label) for label in PERIODS)),
            ConversationsState.choose_time,
        ),
    )


def _search_note() -> Any:
    """Announced under the filters: why they have no effect, or why nothing is offered."""
    return rx.el.div(
        rx.cond(
            ConversationsState.by_id,
            "Searching this id in the last 30 days. The other filters are not applied.",
            rx.cond(ConversationsState.no_match, "No agent or tool matches this text.", ""),
        ),
        role="status",
        flex_basis="100%",
        color=var("fg-muted"),
        font_size=var("fs-13"),
    )


def _number() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.span(
                ConversationsState.count,
                id=NUMBER,
                role="status",
                tab_index=-1,
                color=var("fg-muted"),
            ),
            rx.cond(
                ConversationsState.count_failed,
                button("Retry", size="sm", on_click=cast(Any, _RETRY)),
            ),
            display="flex",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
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
            gap=f"{var('v-8')} {var('sp-8')}",
            padding_top=var("v-12"),
        ),
    )


def _results() -> Any:
    return rx.fragment(
        rx.cond(
            ConversationsState.incomplete,
            inline_notice(
                "info",
                "This result may be incomplete. Some matching conversations can be missing.",
            ),
        ),
        rx.match(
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
                    rx.cond(
                        ConversationsState.incomplete,
                        "No matching conversations found",
                        "No conversations match these filters",
                    ),
                    "Clear the filters to see the last 30 days.",
                    action=button(
                        "Clear filters",
                        on_click=cast(Any, [rx.set_focus(TABLE), ConversationsState.clear_filters]),
                    ),
                ),
            ),
            rx.fragment(
                rx.cond(
                    ConversationsState.summaries,
                    _rows(EDITOR_COLUMNS, _editor_row),
                    _rows(COLUMNS, _row),
                ),
                _more(),
            ),
        ),
    )


def _table() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.section(
            card(
                rx.el.p(
                    rx.el.span(icon("i-shield", size=14), color=var("ok-ink")),
                    rx.cond(
                        ConversationsState.summaries,
                        "Events, timings, outcomes and, if summaries are on, a short summary. ",
                        "Events, timings and outcomes only. ",
                    ),
                    "Production transcripts are not stored. "
                    "Only their owner can see test transcripts, "
                    "and they are deleted automatically.",
                    display="grid",
                    grid_template_columns="auto minmax(0, 1fr)",
                    align_items="center",
                    gap=f"{var('v-8')} {var('sp-8')}",
                    margin=f"0 0 {var('v-12')}",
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


def _export() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            ConversationExportState.export_offered,
            button(
                "Export events",
                icon="i-dataset",
                on_click=cast(Any, ConversationExportState.export),
                disabled=cast(Any, ConversationsState.loading)
                | (cast(Any, ConversationsState.rows).length() == 0)
                | cast(Any, ConversationsState.by_id),
                busy=cast(rx.Var[bool], ConversationExportState.exporting),
                element_id=EXPORT,
            ),
        ),
    )


def _export_problem() -> rx.Component:
    """Why there is no file, until the next export or other filters."""
    problem = cast(rx.Var[str], ConversationExportState.export_problem)
    return cast(
        rx.Component,
        rx.cond(
            problem != "",
            rx.el.div(
                rx.cond(
                    problem == FAILED,
                    error_state(
                        problem, on_retry=[rx.set_focus(EXPORT), ConversationExportState.export]
                    ),
                    rx.el.div(inline_notice("warning", problem), role="alert"),
                ),
                margin_bottom=var("v-12"),
            ),
        ),
    )


def _insight(insight: Any, position: Any) -> Any:
    return rx.el.li(
        rx.cond(
            insight.shows,
            icon("i-mic", size=14),
            icon("i-handover", size=14),
        ),
        rx.el.span(insight.sentence, flex="1 1 200px", min_width="0", overflow_wrap="anywhere"),
        rx.cond(
            insight.shows,
            button(
                "Show conversations",
                size="sm",
                on_click=cast(Any, ConversationsState.show_insight)(position),
                accessible_name=f"Show conversations: {insight.sentence}",
            ),
        ),
        rx.cond(
            insight.routing != "",
            button(
                "Open Routing",
                size="sm",
                href=f"/studio?agent={insight.routing}",
                accessible_name=f"Open Routing: {insight.sentence}",
            ),
        ),
        display="flex",
        align_items="center",
        flex_wrap="wrap",
        gap=f"{var('v-8')} {var('sp-8')}",
    )


def _insights() -> Any:
    """Findings above the list, with one announcement when they are there."""
    insights = cast(rx.Var[list[Insight]], ConversationInsightsState.insights)
    found = cast(Any, insights).length()
    failed = cast(Any, ConversationInsightsState.failed)
    answered = cast(Any, ConversationsState.answered)
    loading = cast(Any, ConversationInsightsState.loading) | (failed & ~answered)
    return rx.el.section(
        card(
            rx.el.div(
                rx.cond(
                    loading,
                    "Looking for patterns…",
                    rx.cond(
                        found > 0,
                        rx.el.span(f"Insights: {found}", class_name="allegro-sr-only"),
                        rx.cond(failed, "", "Nothing unusual in this week's conversations."),
                    ),
                ),
                role="status",
                position="relative",
                color=var("fg-muted"),
            ),
            rx.cond(
                failed & answered,
                error_state(
                    "Insights unavailable",
                    on_retry=[rx.set_focus(INSIGHTS), ConversationInsightsState.retry],
                ),
            ),
            rx.cond(
                found > 0,
                rx.el.ul(
                    rx.foreach(insights, _insight),
                    display="grid",
                    gap=f"{var('v-10')} {var('sp-10')}",
                    margin="0",
                    padding="0",
                    list_style="none",
                    # Safari drops the list role without list markers.
                    role="list",
                ),
            ),
            title="Insights",
            right=rx.el.span("Last 7 days", font_size=var("fs-12"), color=var("fg-subtle")),
        ),
        id=INSIGHTS,
        aria_label="Insights",
        aria_busy=loading,
        tab_index=-1,
        margin_bottom=var("v-12"),
        font_size=var("fs-13"),
    )


@rx.memo
def conversations_content() -> rx.Component:
    """Start the reads when the access gate mounts the page, not on route load."""
    off = cast(rx.Var[bool], ConversationsState.off)
    return cast(
        rx.Component,
        rx.fragment(
            page_header(
                "Conversations",
                subtitle=(
                    "Every voice and text conversation, with timings and handovers. "
                    "Content-safe by default."
                ),
                actions=[rx.cond(~off, _export())],
            ),
            rx.el.div(rx.cond(off, RECORDS_OFF, ""), role="status", class_name="allegro-sr-only"),
            rx.cond(
                off,
                card(records_off(RECORDS_OFF)),
                rx.fragment(
                    _export_problem(),
                    _insights(),
                    rx.el.div(
                        *_filters(),
                        _number(),
                        _search_note(),
                        display="flex",
                        align_items="center",
                        flex_wrap="wrap",
                        gap=f"{var('v-8')} {var('sp-8')}",
                        margin_bottom=var("v-12"),
                    ),
                    conversation_panel(_table(), channel=_channel(ConversationsState.timeline)),
                    toast_region(
                        cast(rx.Var[int], ConversationExportState.export_id),
                        cast(rx.Var[str], ConversationExportState.export_ready),
                    ),
                ),
            ),
            on_mount=[
                ConversationExportState.arrive,
                ConversationsState.enter,
                ConversationsState.load,
                ConversationsState.load_options,
                ConversationInsightsState.load,
            ],
            on_unmount=ConversationExportState.leave,
        ),
    )
