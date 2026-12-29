"""State of the Overview cards Voice and text and Where calls go.

`OverviewKpiState` reads for all cards of the range and hands each result, or the failure, to
`hand_over`.
"""

from collections.abc import AsyncIterator, Mapping
from typing import Any, Final

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.services.area_points import Area, Moment, finished
from management_app.services.overview_traffic import OverviewTraffic, TrafficCards

# The ids of the cards, which take the focus from a control that disappears.
TRAFFIC, ROUTING = "overview-traffic", "overview-routing"
TRAFFIC_UNAVAILABLE: Final = "Traffic data unavailable"
ROUTING_UNAVAILABLE: Final = "Routing data unavailable"
NOT_ROUTED: Final = "No routed conversations in this period"
_NO_AREA: Final = Area(
    lower="",
    upper="",
    band="",
    gutter="",
    peak=finished(""),
    peak_at="",
    peak_height="",
    ticks=[],
    times=[],
    rows=[],
)


def keep_focus(*cards: str) -> str:
    """The card takes the focus first when the control inside it is about to disappear."""
    selector = ", ".join(f"#{card}" for card in cards)
    return f"document.activeElement?.closest('{selector}')?.focus({{preventScroll: true}})"


def leave(*parts: str) -> str:
    """The page takes the focus first when the parts that may hold it are about to disappear."""
    selector = ", ".join(f"#{part}" for part in parts)
    return (
        f"document.activeElement?.closest('{selector}') && "
        "document.getElementById('caller-content')?.focus({preventScroll: true})"
    )


def _said(cards: TrafficCards) -> Moment:
    """The peak and the largest share, or nothing when a card is unavailable."""
    if cards.traffic is None or cards.routes is None:
        return finished("")
    drawn = cards.traffic["area"]
    chart = drawn["peak"] if drawn else cards.traffic["text"]
    share = NOT_ROUTED
    if cards.routes:
        most = max(cards.routes, key=lambda row: row["percent"])
        share = f"{'' if most['muted'] else 'most to '}{most['label']}, {most['percent']}%"
    text = f"Voice and text: {chart['text']}. Where calls go: {share}."
    return Moment(instant=chart["instant"], text=text)


def _service() -> OverviewTraffic:
    api = RegistrationContext.ensure_context().app.api_transformer
    service = getattr(getattr(api, "state", None), "overview_traffic", None)
    if not isinstance(api, FastAPI) or not isinstance(service, OverviewTraffic):
        raise RuntimeError("overview_unavailable")
    return service


class OverviewTrafficState(rx.State):
    # The range the values belong to. The cards are loading while another one is selected.
    shown_for: str = ""
    text: dict[str, Any] = dict(finished(""))
    summary: dict[str, Any] = dict(finished(""))
    area: dict[str, Any] = dict(_NO_AREA)
    routes: list[dict[str, Any]] = []
    traffic_error: str = ""
    routing_error: str = ""
    announcement: dict[str, Any] = dict(finished(""))
    _newest: int = 0

    def _begin(self, *, clear: bool) -> int:
        """Outdate every earlier load, and hide its values unless this is a silent refresh."""
        if clear:
            self._show("", TrafficCards(), finished(""))
        self._newest += 1
        return self._newest

    def _show(self, key: str, cards: TrafficCards, said: Moment) -> None:
        traffic, routes = cards.traffic, cards.routes
        self.shown_for, self.announcement = key, dict(said)
        self.text = dict(traffic["text"] if traffic else finished(""))
        self.summary = dict(traffic["summary"] if traffic else finished(""))
        self.area = dict(traffic["area"] or _NO_AREA) if traffic else dict(_NO_AREA)
        self.routes = [dict(row) for row in routes or []]
        self.traffic_error = "" if traffic else TRAFFIC_UNAVAILABLE
        self.routing_error = "" if routes is not None else ROUTING_UNAVAILABLE

    def _losing(self, cards: TrafficCards) -> list[str]:
        """The cards whose Retry, or Show data with the chart, is about to disappear."""
        traffic = cards.traffic
        drawn = traffic is not None and traffic["area"] is not None
        return [
            card
            for card, gone in (
                (TRAFFIC, self.traffic_error and traffic is not None),
                (TRAFFIC, self.summary["text"] and not drawn),
                (ROUTING, self.routing_error and cards.routes is not None),
            )
            if self.shown_for and gone
        ]


async def is_current(page: Any, number: int, key: str) -> bool:
    """Whether no newer load is on the way, for this range or for another one.

    Call it under the lock of `page`. All cards of the range write only while it is true.
    """
    state = await page.get_state(OverviewTrafficState)
    return bool(state._newest == number and page.range == key)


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
        losing = state._losing(cards) if await is_current(page, number, key) else []
    if losing:
        yield rx.call_script(keep_focus(*losing))
    async with page:
        if not await is_current(page, number, key):
            return
        state = await page.get_state(OverviewTrafficState)
        if answer is not None:
            try:
                _service().authorize(*who)
            except Exception:
                cards = TrafficCards()
        state._show(key, cards, _said(cards) if announce else finished(""))
