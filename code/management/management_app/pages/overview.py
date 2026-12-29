"""Overview at `/` in Console v2: the figures of a time range, Service health, the release
and what needs attention."""

from typing import cast

import reflex as rx

from management_app.components.audible_latency import audible_latency
from management_app.components.display import card, card_grid, page_header
from management_app.components.live_now import live_now
from management_app.components.overview_kpis import (
    RECORDS_OFF,
    overview_kpis,
    records_are_off,
    time_range,
)
from management_app.components.overview_traffic import overview_traffic
from management_app.components.release_attention import needs_attention, release
from management_app.components.service_health import service_health
from management_app.components.states import records_off
from management_app.state.overview import OverviewState
from management_app.state.overview_kpis import OverviewKpiState
from management_app.state.status import StatusState


@rx.memo
def overview_content() -> rx.Component:
    """Start the reads when the access gate mounts the Overview, not on route load.

    The timer of the frame reads Live now.
    """
    return cast(
        rx.Component,
        rx.fragment(
            page_header(
                "Overview",
                subtitle=cast(rx.Var[str], OverviewState.headline),
                actions=[time_range()],
            ),
            card_grid(
                rx.el.div(
                    rx.cond(
                        records_are_off(),
                        rx.el.div(card(records_off(RECORDS_OFF)), grid_column="1 / -1"),
                        rx.fragment(
                            live_now(),
                            *overview_kpis(),
                            *overview_traffic(),
                            audible_latency(),
                        ),
                    ),
                    id="overview-records",
                    display="contents",
                ),
                service_health(),
                release(),
                needs_attention(),
                columns=4,
            ),
            on_mount=[OverviewState.load, StatusState.load, OverviewKpiState.load],
        ),
    )
