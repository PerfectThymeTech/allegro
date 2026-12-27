"""State of the Overview cards Voice and text and Where calls go.

`OverviewKpiState` reads for all four cards and hands each result, or the failure, to `hand_over`.
"""

from collections.abc import AsyncIterator, Mapping
from typing import Any, Final

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.services.area_points import Area
from management_app.services.overview_traffic import OverviewTraffic, TrafficCards

# The ids of the cards, which take the focus from a Retry that disappears.
TRAFFIC, ROUTING = "overview-traffic", "overview-routing"
TRAFFIC_UNAVAILABLE: Final = "Traffic data unavailable"
ROUTING_UNAVAILABLE: Final = "Routing data unavailable"
NOT_ROUTED: Final = "No routed conversations in this period"
_NO_AREA: Final = Area(
    lower="",
    upper="",
    band="",
    gutter="",
    peak="",
    peak_at="",
    peak_height="",
    ticks=[],
    times=[],
    rows=[],
)


def keep_focus(*cards: str) -> str:
    """Retry disappears with the failure, so its card takes the focus first."""
    selector = ", ".join(f"#{card}" for card in cards)
    return f"document.activeElement?.closest('{selector}')?.focus({{preventScroll: true}})"


def _said(cards: TrafficCards) -> str:
    """The peak and the largest share, or nothing when a card is unavailable."""
    if cards.traffic is None or cards.routes is None:
        return ""
    drawn = cards.traffic["area"]
    chart = drawn["peak"] if drawn else cards.traffic["text"]
    share = NOT_ROUTED
    if cards.routes:
        most = max(cards.routes, key=lambda row: row["percent"])
        share = f"{'' if most['muted'] else 'most to '}{most['label']}, {most['percent']}%"
    return f"Voice and text: {chart}. Where calls go: {share}."


def _service() -> OverviewTraffic:
    api = RegistrationContext.ensure_context().app.api_transformer
    service = getattr(getattr(api, "state", None), "overview_traffic", None)
    if not isinstance(api, FastAPI) or not isinstance(service, OverviewTraffic):
        raise RuntimeError("overview_unavailable")
    return service


class OverviewTrafficState(rx.State):
    # The range the values belong to. The cards are loading while another one is selected.
    shown_for: str = ""
    text: str = ""
    summary: str = ""
    area: dict[str, Any] = dict(_NO_AREA)
    routes: list[dict[str, Any]] = []
    traffic_error: str = ""
    routing_error: str = ""
    announcement: str = ""
    _newest: int = 0

    def _begin(self, *, clear: bool) -> int:
        """Outdate every earlier load, and hide its values unless this is a silent refresh."""
        if clear:
            self._show("", TrafficCards(), "")
        self._newest += 1
        return self._newest

    def _show(self, key: str, cards: TrafficCards, said: str) -> None:
        traffic, routes = cards.traffic, cards.routes
        self.shown_for, self.announcement = key, said
        self.text = traffic["text"] if traffic else ""
        self.summary = traffic["summary"] if traffic else ""
        self.area = dict(traffic["area"] or _NO_AREA) if traffic else dict(_NO_AREA)
        self.routes = [dict(row) for row in routes or []]
        self.traffic_error = "" if traffic else TRAFFIC_UNAVAILABLE
        self.routing_error = "" if routes is not None else ROUTING_UNAVAILABLE

    def _recovered(self, cards: TrafficCards) -> list[str]:
        """The cards whose Retry is about to disappear."""
        return [
            card
            for card, error, found in (
                (TRAFFIC, self.traffic_error, cards.traffic),
                (ROUTING, self.routing_error, cards.routes),
            )
            if self.shown_for and error and found is not None
        ]


async def hand_over(
    page: Any,
    number: int,
    key: str,
    who: tuple[str, str],
    answer: Mapping[str, Any] | None,
    *,
    announce: bool,
) -> AsyncIterator[Any]:
    """Show the `answer` that load `number` has read for `key`; None is a failed read.

    `page` is the background state of that load. Its lock is free while the names are looked up,
    so the role is checked once more under the lock.
    """
    cards = TrafficCards()
    if answer is not None:
        try:
            cards = await _service().read(*who, key, answer)
        except Exception:
            cards = TrafficCards()
    async with page:
        state = await page.get_state(OverviewTrafficState)
        recovered = state._recovered(cards) if state._newest == number else []
    if recovered:
        yield rx.call_script(keep_focus(*recovered))
    async with page:
        state = await page.get_state(OverviewTrafficState)
        # A newer load is on the way, for this range or for another one.
        if state._newest != number or page.range != key:
            return
        if answer is not None:
            try:
                _service().authorize(*who)
            except Exception:
                cards = TrafficCards()
        state._show(key, cards, _said(cards) if announce else "")
