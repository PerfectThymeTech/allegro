"""The Overview card for how long callers wait until they hear an answer."""

from typing import Any, cast

import reflex as rx
from reflex.vars import ObjectVar

from management_app.components.charts import percentile_meters
from management_app.components.display import KpiDelta, kpi_card
from management_app.components.frame import page_content
from management_app.state.overview_kpis import LATENCY, OverviewKpiState
from management_app.targets import VOICE_ANSWER_TARGET_SECONDS
from management_app.theme import var


def audible_latency() -> rx.Component:
    """One column. It shows what `OverviewKpiState.load` has read for the other cards."""
    shown = cast(ObjectVar[dict[str, Any]], OverviewKpiState.latency)
    percentiles = shown["percentiles"].to(list[dict[str, Any]])
    return cast(
        rx.Component,
        rx.el.div(
            kpi_card(
                LATENCY,
                shown["value"].to(str),
                "i-clock",
                delta=KpiDelta(
                    shown["direction"].to(str),
                    shown["amount"].to(str),
                    shown["judgement"].to(str),
                    shown["note"].to(str),
                ),
                line=page_content(
                    loading=cast(rx.Var[bool], OverviewKpiState.loading),
                    error=cast(rx.Var[str], OverviewKpiState.latency_error),
                    # Retry disappears when pressed, so focus moves to the card first.
                    on_retry=[rx.set_focus("kpi-latency"), OverviewKpiState.load],
                    content=rx.cond(
                        percentiles.length() > 0,
                        rx.fragment(
                            rx.el.p(
                                "Caller stops → first audio",
                                margin=f"0 0 {var('sp-10')}",
                                color=var("fg-muted"),
                                font_size=var("fs-12"),
                            ),
                            percentile_meters(
                                percentiles,
                                name="Audible latency",
                                target=VOICE_ANSWER_TARGET_SECONDS,
                                unit="s",
                                marker=shown["marker"].to(float),
                            ),
                        ),
                    ),
                    card_sized=True,
                ),
            ),
            id="kpi-latency",
            role="group",
            aria_label=LATENCY,
            tab_index=-1,
            align_self="start",
            min_width="0",
        ),
    )
