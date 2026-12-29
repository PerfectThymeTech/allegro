"""The Overview's time range and its cards, Conversations and Resolved by agents."""

from typing import Final, cast

import reflex as rx
from reflex.vars import ObjectVar

from management_app.components.charts import sparkline
from management_app.components.configuration_graph import Interval
from management_app.components.control_selection import Choice, segmented
from management_app.components.display import KpiDelta, kpi_card
from management_app.components.frame import page_content
from management_app.components.icons import IconName
from management_app.state.live_now import LiveNowState
from management_app.state.overview_kpis import RESOLVED, TEXTS, OverviewKpiState

_RANGES: Final = (Choice("1h", "1 h"), Choice("24h", "24 h"), Choice("7d", "7 days"))


RECORDS_OFF: Final = "Conversation figures aren't set up here"


def records_are_off() -> rx.Var[bool]:
    """Either reader is enough: one card then takes the place of all that need records."""
    return cast(rx.Var[bool], LiveNowState.live.off | OverviewKpiState.off)


def time_range() -> rx.Component:
    """The range of all cards that use it, with their refresh and its announcement."""
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.div(
                rx.cond(
                    ~records_are_off(),
                    segmented(
                        "Time range",
                        _RANGES,
                        cast(rx.Var[str], OverviewKpiState.range),
                        on_change=lambda key: OverviewKpiState.choose(key),
                    ),
                ),
                id="overview-range",
            ),
            rx.el.div(
                rx.cond(records_are_off(), RECORDS_OFF, OverviewKpiState.announcement),
                role="status",
                class_name="allegro-sr-only",
            ),
            Interval.create(
                seconds=OverviewKpiState.seconds,
                on_tick=OverviewKpiState.refresh,
                visible_only=True,
            ),
        ),
    )


def _card(
    name: str, label: str | rx.Var[str], symbol: IconName, figure: ObjectVar[dict[str, str]]
) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            kpi_card(
                label,
                figure["value"],
                symbol,
                delta=KpiDelta(
                    figure["direction"], figure["amount"], figure["judgement"], figure["note"]
                ),
                line=page_content(
                    loading=cast(rx.Var[bool], OverviewKpiState.loading),
                    error=cast(rx.Var[str], OverviewKpiState.error),
                    # Retry disappears when pressed, so focus moves to the card first.
                    on_retry=[rx.set_focus(name), OverviewKpiState.load],
                    content=rx.cond(
                        figure["line"] != "",
                        sparkline(figure["line"], tone="agent", summary=figure["line_text"]),
                    ),
                    card_sized=True,
                ),
            ),
            id=name,
            role="group",
            aria_label=label,
            tab_index=-1,
            align_self="start",
            min_width="0",
        ),
    )


def overview_kpis() -> tuple[rx.Component, rx.Component]:
    """One column each. Load them with `OverviewKpiState.load`; a visible page refreshes them."""
    labels = [(key, label) for key, (label, _) in TEXTS.items()]
    conversations = cast(rx.Var[str], rx.match(OverviewKpiState.range, *labels, "Conversations"))
    return (
        _card(
            "kpi-conversations",
            conversations,
            "i-conv",
            cast(ObjectVar[dict[str, str]], OverviewKpiState.conversations),
        ),
        _card(
            "kpi-resolved",
            RESOLVED,
            "i-check",
            cast(ObjectVar[dict[str, str]], OverviewKpiState.resolved),
        ),
    )
