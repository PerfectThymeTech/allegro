"""The Overview cards Voice and text and Where calls go, for the range of its header."""

from typing import Any, Final, cast

import reflex as rx

from management_app.components.charts import area_plot, legend, percentage_bars
from management_app.components.display import card
from management_app.components.frame import page_content
from management_app.components.time_display import moment_text, zone_name
from management_app.state.overview_kpis import OverviewKpiState
from management_app.state.overview_traffic import (
    NOT_ROUTED,
    ROUTING,
    TRAFFIC,
    OverviewTrafficState,
)
from management_app.theme import var

_SERIES: Final = (("Voice", "voice"), ("Text", "text"))
_SUBTITLES: Final = {
    "1h": "Conversations per 5 minutes, last hour",
    "24h": "Conversations per hour, today (UTC)",
    "7d": "Conversations per day, last 7 days (UTC)",
}
_NOTE: Final = (
    "Each conversation counts for the first community it was handed to. One that ended before "
    "that counts only if the Routing agent said goodbye itself."
)


def _body(name: str, title: str, error: Any, content: rx.Component) -> rx.Component:
    """Show the values and errors of the selected range only."""
    current = OverviewTrafficState.shown_for == OverviewKpiState.range
    return cast(
        rx.Component,
        rx.el.div(
            page_content(
                loading=cast(rx.Var[bool], ~current),
                error=cast(rx.Var[str], rx.cond(current, error, "")),
                # Retry disappears when pressed, so focus moves to the card first.
                on_retry=[rx.set_focus(name), OverviewKpiState.load],
                content=rx.cond(current & (error == ""), content),
                card_sized=True,
            ),
            id=name,
            role="group",
            aria_label=title,
            tab_index=-1,
            min_height="96px",
        ),
    )


def _text(value: Any) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.p(value, margin="0", font_size=var("fs-12-5"), color=var("fg-muted")),
    )


def overview_traffic() -> tuple[rx.Component, rx.Component]:
    """Two columns and one. `OverviewKpiState.load` loads them with its own cards."""
    chart = rx.cond(
        cast(Any, OverviewTrafficState.text)["text"] != "",
        _text(moment_text(OverviewTrafficState.text)),
        area_plot(
            cast(Any, OverviewTrafficState.area).to(dict),
            _SERIES,
            title="Voice and text",
            summary=cast(rx.Var[dict[str, str]], OverviewTrafficState.summary),
        ),
    )
    rows = cast(rx.Var[list[dict[str, Any]]], OverviewTrafficState.routes)
    shares = rx.cond(
        cast(Any, rows).length() > 0,
        rx.el.div(
            percentage_bars(rows, name="Share of conversations"),
            rx.el.p(
                _NOTE,
                margin=f"{var('sp-10')} 0 0",
                font_size=var("fs-12"),
                color=var("fg-subtle"),
            ),
        ),
        _text(NOT_ROUTED),
    )
    traffic, routing = OverviewTrafficState.traffic_error, OverviewTrafficState.routing_error
    return (
        card(
            _body(TRAFFIC, "Voice and text", traffic, cast(rx.Component, chart)),
            rx.el.div(
                rx.cond(
                    OverviewTrafficState.shown_for == OverviewKpiState.range,
                    moment_text(OverviewTrafficState.announcement),
                    "",
                ),
                role="status",
                class_name="allegro-sr-only",
            ),
            title="Voice and text",
            subtext=rx.fragment(
                rx.match(OverviewKpiState.range, *_SUBTITLES.items(), ""),
                # The points of 7 days are whole UTC days.
                rx.cond(
                    OverviewKpiState.range == "7d", "", rx.fragment(" · times in ", zone_name())
                ),
            ),
            right=legend(_SERIES),
            span=2,
        ),
        card(
            _body(ROUTING, "Where calls go", routing, cast(rx.Component, shares)),
            title="Where calls go",
            subtext="After routing",
        ),
    )
