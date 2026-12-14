"""Synthetic layout and data-display examples for the fixture gallery."""

import reflex as rx

from management_app.components import (
    KpiDelta,
    TableColumn,
    TableRow,
    card,
    card_grid,
    data_table,
    icon_tile,
    kpi_card,
    large_number,
    page_container,
    page_header,
    section_label,
    separator,
)
from management_app.components.theme_toggle import theme_toggle
from management_app.theme import var


def display_header() -> rx.Component:
    compact = rx.client_state(False)
    return page_header(
        "Component gallery",
        inline=section_label(rx.cond(compact.value, "Compact", "Regular")),
        subtitle="Preview the shared Console components.",
        actions=[
            rx.button(
                "Compact header",
                variant="outline",
                aria_pressed=compact.value,
                on_click=compact.set(~compact.value),
            ),
            theme_toggle(),
        ],
        compact=compact.value,
    )


def _metrics() -> rx.Component:
    return rx.el.div(
        card_grid(
            kpi_card(
                "Conversations",
                "1,284",
                "i-conv",
                delta=KpiDelta("up", "8%", "better", "vs. yesterday"),
            ),
            kpi_card(
                "Median response",
                "1.2 s",
                "i-clock",
                delta=KpiDelta("down", "0.2 s", "better", "vs. yesterday"),
            ),
            kpi_card(
                "Handoffs",
                "64",
                "i-handover",
                delta=KpiDelta("up", "3%", "worse", "vs. yesterday"),
            ),
            kpi_card(
                "Resolution rate",
                "91%",
                "i-check",
                delta=KpiDelta("down", "2%", "worse", "vs. yesterday"),
            ),
        ),
        role="group",
        aria_label="KPI cards",
        id="metrics",
    )


def _cards() -> rx.Component:
    return rx.el.div(
        card_grid(
            card(
                rx.text("Sample dataset: GPT-Live samples"),
                title="Sample dataset",
                tile=icon_tile("i-dataset", tone="text"),
                subtext="Updated just now",
                right=rx.el.a(
                    "View metrics",
                    href="#metrics",
                    color=var("voice-ink"),
                    text_decoration="underline",
                ),
                span=2,
            ),
            card(large_number("12"), title="Live now"),
            card(
                rx.el.div(
                    section_label("Last turn · text · 00:38"),
                    separator(),
                    rx.text("What time does the service desk open?"),
                    display="grid",
                    gap=var("sp-10"),
                ),
                span=2,
            ),
            kpi_card("Active agents", "6", "i-bot"),
            columns=3,
        ),
        role="group",
        aria_label="Card layouts",
    )


def _queue_grid() -> rx.Component:
    samples = [
        {"key": "bill", "name": "Billing", "calls": "124", "group": "Accounts and payments"},
        {"key": "help", "name": "Support", "calls": "58", "group": "Technical support"},
        {"key": "back", "name": "Returns", "calls": "7", "group": "Refunds and exchanges"},
    ]
    queues = rx.client_state(samples)
    selected = rx.client_state("help")
    count = rx.client_state(0)
    return card(
        rx.el.div(
            rx.el.span(f"Queue activations: {count.value}"),
            rx.button(
                "Reset queues",
                variant="outline",
                on_click=[queues.set(samples), selected.set("help"), count.set(0)],
            ),
            rx.button(
                "Reverse queues", variant="outline", on_click=queues.set(queues.value.reverse())
            ),
            rx.button(
                "Remove selected queue",
                variant="outline",
                aria_disabled=selected.value == "",
                on_click=[
                    queues.set(queues.value.filter(lambda row: row["key"] != selected.value)),
                    selected.set(""),
                ],
            ),
            display="flex",
            align_items="center",
            flex_wrap="wrap",
            gap=var("sp-8"),
            margin_bottom=var("sp-14"),
        ),
        data_table(
            "Queues",
            [
                TableColumn("Queue"),
                TableColumn("Calls", numeric=True),
                TableColumn("Routing group"),
            ],
            queues.value,
            render_row=lambda row: TableRow(
                row["key"], [rx.el.strong(row["name"]), row["calls"], row["group"]]
            ),
            empty="No queues left",
            selected=selected.value,
            on_select=lambda key: [selected.set(key), count.set(count.value + 1)],
        ),
        title="Queues",
        subtext="Move with ↑ or ↓. Press Enter or Space to select a row.",
    )


def _channel_grid() -> rx.Component:
    selected = rx.client_state("")
    return card(
        data_table(
            "Channels",
            [TableColumn("Channel"), TableColumn("Sessions", numeric=True)],
            [TableRow("voice", ["Voice", 42]), TableRow("text", ["Text", 16])],
            empty="No channels",
            selected=selected.value,
            on_select=selected.set,
        ),
        title="Channels",
        subtext="Independent selection · no initial choice",
    )


def _read_only_tables() -> rx.Component:
    return card_grid(
        card(
            data_table(
                "Queue notes",
                [TableColumn("Queue"), TableColumn("Note")],
                [
                    TableRow(
                        "bill",
                        [
                            "Billing",
                            "Forward international payment questions to the accounts team.",
                        ],
                    )
                ],
                empty="No notes",
                wrap=True,
            ),
            title="Queue notes",
            subtext="Read-only · wrapping cells",
        ),
        card(
            data_table(
                "Archived queues",
                [TableColumn("Queue"), TableColumn("Calls", numeric=True)],
                [],
                empty="No archived queues",
            ),
            title="Archived queues",
            subtext="Read-only · empty",
        ),
        columns=2,
    )


def display_section() -> rx.Component:
    return rx.el.section(
        rx.heading("Layout and data display", as_="h2", id="display-title", size="4"),
        section_label("KPI cards · four to two columns"),
        _metrics(),
        section_label("Card layouts · flush container · three to one column"),
        rx.el.div(page_container(_cards(), flush=True), data_testid="flush-example"),
        section_label("Tables · single selection"),
        _queue_grid(),
        _channel_grid(),
        section_label("Tables · read-only"),
        _read_only_tables(),
        aria_labelledby="display-title",
        display="grid",
        grid_template_columns="minmax(0, 1fr)",
        gap=var("sp-14"),
    )
