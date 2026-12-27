"""When conversations took place and where they went, from the totals the Overview has read.

`OverviewTraffic` reads no conversations itself. It checks the role, looks up the names of the
published communities and returns finished texts, points and shares without any identifier.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, TypedDict

from management_app.observability import Telemetry
from management_app.services.area_points import TIME, Area, Moment, area, finished
from management_app.services.overview_kpis import KpisUnavailable, duration

NAMES_SECONDS: Final = 5
MAX_COMMUNITIES: Final = 4
NOTHING: Final = "No conversations in this period"


class Traffic(TypedDict):
    """`text` replaces the chart when there are fewer than two intervals or no conversation."""

    text: Moment
    summary: Moment
    area: Area | None


class Route(TypedDict):
    """`muted` marks a row that isn't a single community."""

    label: str
    percent: int
    muted: bool


@dataclass(frozen=True, slots=True)
class TrafficCards:
    """What both cards show; None where a card is unavailable."""

    traffic: Traffic | None = None
    routes: list[Route] | None = None


def traffic(key: str, answer: Mapping[str, Any]) -> Traffic:
    """The chart of the accepted answer, or its numbers in words."""
    starts = [datetime.fromisoformat(bucket["start"]) for bucket in answer["buckets"]]
    counts = [bucket["counts"] for bucket in answer["buckets"]]
    voice, text = (
        [row["byChannel"].get(channel, 0) for row in counts] for channel in ("voice", "text")
    )
    if [a + b for a, b in zip(voice, text, strict=True)] != [row["total"] for row in counts]:
        raise KpisUnavailable
    total = sum(voice) + sum(text)
    if not total:
        return Traffic(text=finished(NOTHING), summary=finished(""), area=None)
    said = f"{total:,} conversation{'' if total == 1 else 's'}"
    channels = f"{sum(voice):,} voice, {sum(text):,} text"
    if len(starts) == 1:
        since = Moment(instant=starts[0].isoformat(), text=f"{said} since {TIME}: {channels}")
        return Traffic(text=since, summary=finished(""), area=None)
    if key == "7d":
        days = [f"{start.day} {start:%b}" for start in starts]
        drawn = area(days, voice, text, preposition="on")
    else:
        drawn = area([start.isoformat() for start in starts], voice, text, clock=True)
    peak = drawn["peak"]
    summary = Moment(instant=peak["instant"], text=f"{said}: {channels}. P{peak['text'][1:]}.")
    return Traffic(text=finished(""), summary=summary, area=drawn)


def shares(counts: Sequence[int]) -> list[int]:
    """Whole percent that add up to 100: the largest remainders get the missing points."""
    whole = sum(counts)
    found = [100 * count // whole for count in counts]
    by_remainder = sorted(range(len(counts)), key=lambda i: -(100 * counts[i] % whole))
    for i in by_remainder[: 100 - sum(found)]:
        found[i] += 1
    return found


def routes(totals: Mapping[str, Any], names: Mapping[str, str]) -> list[Route]:
    """The communities with the most conversations, the others together, and routing itself."""
    reached = {key: count for key, count in totals["byFirstCommunity"].items() if count}
    ended = totals["byOutcome"].get("ended_at_routing", 0)
    if not reached and not ended:
        return []
    known = sorted(reached.keys() & names.keys(), key=lambda key: (-reached[key], names[key], key))
    rows = [(names[key], reached[key], False) for key in known[:MAX_COMMUNITIES]]
    others = sum(reached.values()) - sum(count for _, count, _ in rows)
    if others:
        rows.append(("Other communities", others, True))
    rows.append(("Ended at routing", ended, True))
    return [
        Route(label=label, percent=percent, muted=muted)
        for (label, _, muted), percent in zip(
            rows, shares([count for _, count, _ in rows]), strict=True
        )
    ]


class OverviewTraffic:
    def __init__(
        self,
        *,
        authorize: Callable[[str, str], object],
        read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]],
        telemetry: Telemetry,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.authorize, self._read_active, self._telemetry = authorize, read_active, telemetry
        self._monotonic = monotonic

    async def read(self, sid: str, token: str, key: str, answer: Mapping[str, Any]) -> TrafficCards:
        """Both cards for an accepted `answer`. The caller checks the role again to show them."""
        self.authorize(sid, token)
        started = self._monotonic()
        try:
            chart = traffic(key, answer)
        except Exception:
            cards = TrafficCards()
        else:
            try:
                cards = TrafficCards(chart, routes(answer["totals"], await self._names(answer)))
            except Exception:
                cards = TrafficCards(chart)
        self.authorize(sid, token)
        self._telemetry.record(
            "overview.traffic",
            range=key,
            outcome="failure" if None in (cards.traffic, cards.routes) else "success",
            duration=duration(self._monotonic() - started),
        )
        return cards

    async def _names(self, answer: Mapping[str, Any]) -> dict[str, str]:
        if not any(answer["totals"]["byFirstCommunity"].values()):
            return {}
        async with asyncio.timeout(NAMES_SECONDS):
            publication = await self._read_active()
        if publication is None:
            raise KpisUnavailable
        return {item["communityId"]: item["name"] for item in publication[0]["communities"]}
