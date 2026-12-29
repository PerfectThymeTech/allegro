"""State of the Overview's time range and its reads, with the cards that share them."""

from collections.abc import AsyncIterator, Mapping
from typing import Any, Final

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.services.audible_latency import Latency
from management_app.services.overview_kpis import (
    KEEP_SECONDS,
    RANGES,
    Figure,
    KpisOff,
    OverviewKpis,
)
from management_app.state.overview_traffic import (
    OverviewTrafficState,
    hand_over,
    is_current,
    keep_focus,
    leave,
)

# The label of the Conversations card, and what both changes are compared with.
TEXTS: Final[dict[str, tuple[str, str]]] = {
    "1h": ("Conversations, last hour", "vs. previous hour"),
    "24h": ("Conversations today", "vs. yesterday"),
    "7d": ("Conversations, last 7 days", "vs. previous 7 days"),
}
RESOLVED: Final = "Resolved by agents"
UNAVAILABLE: Final = "Metrics unavailable"
EMPTY: Final[dict[str, str]] = dict.fromkeys((*Figure.__annotations__, "note"), "")
LATENCY: Final = "Audible latency, p95"
LATENCY_UNAVAILABLE: Final = "Latency data unavailable"
NO_LATENCY: Final[dict[str, Any]] = EMPTY | {"percentiles": [], "marker": 0}
UNREAD_LATENCY: Final[dict[str, Any]] = NO_LATENCY | {"value": "—"}


def _note(figure: Figure | Latency, comparison: str) -> dict[str, str]:
    """What follows the change: the comparison, or why there is nothing to compare."""
    compared = figure["direction"] or figure["amount"] == "No change"
    return {"note": figure["explanation"] or (comparison if compared else "")}


def _shown(figure: Figure, comparison: str) -> dict[str, str]:
    shown = EMPTY | {name: str(value) for name, value in figure.items()}
    return shown | _note(figure, comparison)


def _said(label: str, shown: Mapping[str, Any]) -> str:
    judged = shown["judgement"] in ("better", "worse")
    change = [shown["direction"], shown["amount"] + (f", {shown['judgement']}" if judged else "")]
    return f"{label}: {shown['value']}, {' '.join(filter(None, [*change, shown['note']]))}."


def _reader() -> OverviewKpis:
    api = RegistrationContext.ensure_context().app.api_transformer
    reader = getattr(getattr(api, "state", None), "overview_kpis", None)
    if not isinstance(api, FastAPI) or not isinstance(reader, OverviewKpis):
        raise RuntimeError("overview_unavailable")
    return reader


async def forget(page: Any) -> None:
    """Records are off: no figure from before shows again, also none that is still being read."""
    page._clear()
    page.off = True
    (await page.get_state(OverviewTrafficState))._begin(clear=True)


async def _read(page: Any, *, announce: bool) -> AsyncIterator[Any]:
    async with page:
        key, session = page.range, page.router.session
        if announce:
            page._clear()
        cards = await page.get_state(OverviewTrafficState)
        number = cards._begin(clear=announce)
        # A refresh that overtakes a load announces the result in its place.
        announce = announce or cards.shown_for != key
    who = (session.session_id, session.client_token)
    off = False
    try:
        found, answer, seconds = await _reader().read(*who, key)
    except Exception as error:
        found, answer, seconds = None, None, KEEP_SECONDS
        off = isinstance(error, KpisOff)
    async with page:
        newest = await is_current(page, number, key)
        leaving = off and newest and not page.off
        current = found is not None and newest
        recovered = ["kpi-conversations", "kpi-resolved"] if current and page.error else []
        if current and page.latency_error and found and found["latency"]:
            recovered.append("kpi-latency")
    if leaving:
        yield rx.call_script(leave("overview-records", "overview-range"))
    if recovered:
        yield rx.call_script(keep_focus(*recovered))
    async with page:
        if not await is_current(page, number, key):
            return
        page.off = off
        if found is None:
            page._clear()
            page.error, page.latency_error = UNAVAILABLE, LATENCY_UNAVAILABLE
            page.latency = dict(UNREAD_LATENCY)
        else:
            label, comparison = TEXTS[key]
            page.error = ""
            page.conversations = _shown(found["conversations"], comparison)
            page.resolved = _shown(found["resolved"], comparison)
            said = [_said(label, page.conversations), _said(RESOLVED, page.resolved)]
            latency = found["latency"]
            page.latency_error = "" if latency else LATENCY_UNAVAILABLE
            page.latency = dict(UNREAD_LATENCY)
            if latency:
                page.latency = {**latency, **_note(latency, comparison)}
                said.append(_said(LATENCY, page.latency))
            # A silent refresh drops the text, which would name outdated figures.
            page.announcement = " ".join(said) if announce else ""
        page.seconds, page.loading = seconds, False
    async for sent in hand_over(page, number, key, who, answer, announce=announce):
        yield sent


class OverviewKpiState(rx.State):
    range: str = "24h"
    conversations: dict[str, str] = EMPTY
    resolved: dict[str, str] = EMPTY
    latency: dict[str, Any] = NO_LATENCY
    loading: bool = True
    error: str = ""
    latency_error: str = ""
    # The runtime has no conversation records. Only an answer changes it, never a new read.
    off: bool = False
    seconds: int = KEEP_SECONDS
    announcement: str = ""

    def _clear(self) -> None:
        self.conversations, self.resolved = dict(EMPTY), dict(EMPTY)
        self.latency, self.latency_error = dict(NO_LATENCY), ""
        self.loading, self.error, self.announcement = True, "", ""

    @rx.event
    def choose(self, key: str) -> Any:
        if key not in RANGES or key == self.range:
            return None
        self.range = key
        self._clear()
        return OverviewKpiState.load

    # In the background, so that a slow read cannot hold up the rest of the page.
    @rx.event(background=True)
    async def load(self) -> AsyncIterator[Any]:
        async for sent in _read(self, announce=True):
            yield sent

    @rx.event(background=True)
    async def refresh(self) -> AsyncIterator[Any]:
        """Keep the figures until the new ones arrive, and announce nothing."""
        async for sent in _read(self, announce=False):
            yield sent
