"""Overview at `/` in Console v2: what is live and whether the services answer."""

from typing import cast

import reflex as rx

from management_app.components.display import card_grid, page_header
from management_app.components.live_now import live_now
from management_app.components.service_health import service_health
from management_app.state.overview import OverviewState
from management_app.state.status import StatusState


@rx.memo
def overview_content() -> rx.Component:
    """Start both reads when the access gate mounts the Overview, not on route load."""
    return cast(
        rx.Component,
        rx.fragment(
            page_header("Overview", subtitle=cast(rx.Var[str], OverviewState.headline)),
            card_grid(live_now(), service_health(), columns=4),
            on_mount=[OverviewState.load, StatusState.load],
        ),
    )
