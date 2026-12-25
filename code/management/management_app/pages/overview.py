"""Overview at `/` in Console v2: what is live and whether the services answer."""

from typing import cast

import reflex as rx

from management_app.components.display import card_grid, page_header
from management_app.components.service_health import service_health
from management_app.state.overview import OverviewState


def overview_content() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            page_header("Overview", subtitle=cast(rx.Var[str], OverviewState.headline)),
            card_grid(service_health(), columns=4),
        ),
    )
