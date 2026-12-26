"""Overview at `/` in Console v2: what is live, the figures of a time range and Service health."""

from typing import cast

import reflex as rx

from management_app.components.display import card_grid, page_header
from management_app.components.overview_kpis import overview_kpis, time_range
from management_app.components.service_health import service_health
from management_app.state.overview import OverviewState
from management_app.state.overview_kpis import OverviewKpiState
from management_app.state.status import StatusState


@rx.memo
def overview_content() -> rx.Component:
    """Start all reads when the access gate mounts the Overview, not on route load."""
    return cast(
        rx.Component,
        rx.fragment(
            page_header(
                "Overview",
                subtitle=cast(rx.Var[str], OverviewState.headline),
                actions=[time_range()],
            ),
            card_grid(*overview_kpis(), service_health(), columns=4),
            on_mount=[OverviewState.load, StatusState.load, OverviewKpiState.load],
        ),
    )
