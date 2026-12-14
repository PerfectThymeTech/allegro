"""Synthetic layout and data-display examples for the fixture gallery."""

import reflex as rx

from management_app.components import (
    KpiDelta,
    card,
    card_grid,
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


def display_section() -> rx.Component:
    return rx.el.section(
        rx.heading("Layout and data display", as_="h2", id="display-title", size="4"),
        section_label("KPI cards · four to two columns"),
        _metrics(),
        section_label("Card layouts · flush container · three to one column"),
        rx.el.div(page_container(_cards(), flush=True), data_testid="flush-example"),
        aria_labelledby="display-title",
        display="grid",
        grid_template_columns="minmax(0, 1fr)",
        gap=var("sp-14"),
    )
