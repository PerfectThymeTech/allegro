"""Overview figures: conversations, the resolved share and the waits, from the record counts.

`OverviewKpis` checks the role on every call, reads a range at most once per 60 seconds for all
users and returns finished texts and a line. The answer behind them goes to the server's own
`OverviewTraffic` only, never to a browser.
"""

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, TypedDict

from management_app.adapters.record_client import RecordsOff
from management_app.observability import Telemetry
from management_app.services.audible_latency import Latency, card

KEEP_SECONDS: Final = 60
_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)
# The bucket of the contract, its width and how the line's text names it.
RANGES: Final[dict[str, tuple[str, timedelta, str]]] = {
    "1h": ("5m", timedelta(minutes=5), "Per 5 minutes"),
    "24h": ("hour", timedelta(hours=1), "Per hour"),
    "7d": ("day", timedelta(days=1), "Per day"),
}


class KpisUnavailable(Exception):
    """The counts can't be read or aren't complete; it carries no detail."""


class KpisOff(KpisUnavailable):
    """The runtime has no conversation records, so there is nothing to count."""


class Figure(TypedDict):
    """What one card shows. `line` holds scaled points, a single one for a dot."""

    value: str
    direction: str
    amount: str
    judgement: str
    explanation: str
    line: str
    line_text: str


class Figures(TypedDict):
    conversations: Figure
    resolved: Figure
    latency: Latency | None


@dataclass(frozen=True, slots=True)
class Period:
    params: dict[str, str]
    starts: list[datetime]


@dataclass(frozen=True, slots=True)
class _Counts:
    total: int
    ended: int
    resolved: int


def periods(key: str, now: datetime) -> tuple[Period, Period]:
    """The period of a range up to `now` and the one it is compared with, both in UTC."""
    bucket, width, _ = RANGES[key]
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if key == "1h":
        start, end, back = now - timedelta(hours=1), now, timedelta(hours=1)
    elif key == "24h":
        # The contract refuses an empty period, which this is at exactly 00:00.
        start, end, back = midnight, max(now, midnight + timedelta(seconds=1)), timedelta(days=1)
    else:
        start, end, back = midnight - timedelta(days=6), now, timedelta(days=7)

    def period(start: datetime, end: datetime) -> Period:
        starts = [start - (start - _EPOCH) % width]
        while starts[-1] + width < end:
            starts.append(starts[-1] + width)
        edges = (
            edge.isoformat(timespec="microseconds").replace("+00:00", "Z") for edge in (start, end)
        )
        return Period(dict(zip(("from", "to"), edges, strict=True)) | {"bucket": bucket}, starts)

    return period(start, end), period(start - back, end - back)


def _counts(row: Mapping[str, Any]) -> _Counts:
    outcomes = row["byOutcome"]
    counts = _Counts(row["total"], sum(outcomes.values()), outcomes.get("resolved", 0))
    if counts.ended > counts.total:
        raise KpisUnavailable
    return counts


def _accepted(body: Mapping[str, Any], starts: list[datetime]) -> tuple[_Counts, list[_Counts]]:
    """A partial or contradicting answer would look like a real, lower number, so refuse it."""
    buckets = body["buckets"]
    if (
        body["potentiallyIncomplete"]
        or [datetime.fromisoformat(bucket["start"]) for bucket in buckets] != starts
    ):
        raise KpisUnavailable
    totals, rows = _counts(body["totals"]), [_counts(bucket["counts"]) for bucket in buckets]
    if totals != _Counts(
        *(sum(getattr(row, name) for row in rows) for name in ("total", "ended", "resolved"))
    ):
        raise KpisUnavailable
    return totals, rows


def duration(seconds: float) -> str:
    """The band that the log holds in place of the exact time."""
    return "under_1s" if seconds < 1 else "1s_to_5s" if seconds <= 5 else "over_5s"


def _percent(part: int, whole: int) -> int:
    """Whole percent from exact counts, halves away from zero."""
    size = (200 * abs(part) + whole) // (2 * whole)
    return size if part >= 0 else -size


def _change(change: int, unit: str, *, judged: bool) -> dict[str, str]:
    if not change:
        return {"amount": "No change"}
    up = change > 0
    return {
        "direction": "up" if up else "down",
        "amount": f"{abs(change):,}{unit}",
        "judgement": ("better" if up else "worse") if judged else "neutral",
    }


def trend_line(values: Sequence[float | None], unit: str, name: str) -> dict[str, str]:
    points = [(at, value) for at, value in enumerate(values) if value is not None]
    seen = [value for _, value in points]
    low, high = min(seen), max(seen)
    text = {
        what: f"{value:,}{unit}"
        for what, value in zip(
            ("first", "last", "lowest", "highest"), (seen[0], seen[-1], low, high), strict=True
        )
    }
    if len(points) == 1:
        line = "50,50"
    else:
        line = " ".join(
            f"{100 * at / (len(values) - 1):g},"
            f"{50 if low == high else 100 * (high - value) / (high - low):g}"
            for at, value in points
        )
    said = text["first"] if low == high else ", ".join(f"{k} {v}" for k, v in text.items())
    return {"line": line, "line_text": f"{name}: {said}"}


def _figure(value: str, **known: str) -> Figure:
    empty = Figure(
        value=value,
        direction="",
        amount="",
        judgement="",
        explanation="",
        line="",
        line_text="",
    )
    empty.update(known)  # type: ignore[typeddict-item]
    return empty


def figures(
    key: str, now: datetime, current: Mapping[str, Any], earlier: Mapping[str, Any]
) -> Figures:
    """Turn the two answers for `periods(key, now)` into what the cards show."""
    period, before = periods(key, now)
    totals, rows = _accepted(current, period.starts)
    old, _ = _accepted(earlier, before.starts)
    latency = card(current["totals"], earlier["totals"])
    name = RANGES[key][2]
    if not totals.total:
        nothing = "No conversations in this period"
        return Figures(
            conversations=_figure("0", explanation=nothing),
            resolved=_figure("—", explanation=nothing),
            latency=latency,
        )
    conversations = _figure(
        f"{totals.total:,}",
        **(
            _change(_percent(totals.total - old.total, old.total), "%", judged=False)
            if old.total
            else {"amount": "No earlier data"}
        ),
        **trend_line([row.total for row in rows], "", name),
    )
    if not totals.ended:
        resolved = _figure("—", explanation="No conversation has ended yet")
    else:
        change = {"amount": "No earlier data"}
        if old.ended:
            points = _percent(
                totals.resolved * old.ended - old.resolved * totals.ended,
                totals.ended * old.ended,
            )
            change = _change(points, " pt" if abs(points) == 1 else " pts", judged=True)
        shares = [_percent(row.resolved, row.ended) if row.ended else None for row in rows]
        resolved = _figure(
            f"{_percent(totals.resolved, totals.ended)}%", **change, **trend_line(shares, "%", name)
        )
    return Figures(conversations=conversations, resolved=resolved, latency=latency)


@dataclass(frozen=True, slots=True)
class _Kept:
    figures: Figures
    answer: dict[str, Any]
    started: float


class OverviewKpis:
    """The one reader of the figures. It keeps only successes, and reads one range at a time."""

    def __init__(
        self,
        *,
        authorize: Callable[[str, str], object],
        aggregates: Callable[[dict[str, str]], Awaitable[dict[str, Any]]] | None,
        telemetry: Telemetry,
        utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._authorize, self._aggregates, self._telemetry = authorize, aggregates, telemetry
        self._utc_now, self._monotonic = utc_now, monotonic
        self._kept: dict[str, _Kept] = {}
        self._reads: dict[str, asyncio.Task[_Kept]] = {}
        # The runtime serves few record reads at once for everyone, so ranges take turns.
        self._turn = asyncio.Lock()

    async def read(self, sid: str, token: str, key: str) -> tuple[Figures, dict[str, Any], int]:
        """The figures of a range, the answer behind them and how many seconds both stay valid."""
        self._authorize(sid, token)
        if key not in RANGES:
            raise ValueError("invalid_range")
        if self._aggregates is None:
            raise KpisUnavailable
        kept = self._kept.get(key)
        if kept is None or self._monotonic() - kept.started >= KEEP_SECONDS:
            task = self._reads.get(key)
            if task is None:
                task = self._reads[key] = asyncio.create_task(self._read(key, self._aggregates))
                task.add_done_callback(lambda done: self._finished(key, done))
            # Others may wait for the same read, so it goes on when this caller leaves.
            kept = await asyncio.shield(task)
            self._authorize(sid, token)
        left = math.ceil(KEEP_SECONDS - (self._monotonic() - kept.started))
        return kept.figures, kept.answer, min(KEEP_SECONDS, max(1, left))

    def _finished(self, key: str, task: asyncio.Task[_Kept]) -> None:
        del self._reads[key]
        if not task.cancelled() and task.exception() is None:
            self._kept[key] = task.result()

    async def _read(
        self, key: str, aggregates: Callable[[dict[str, str]], Awaitable[dict[str, Any]]]
    ) -> _Kept:
        async with self._turn:
            started, now = self._monotonic(), self._utc_now()
            try:
                answers = await self._both(aggregates, periods(key, now))
                found = figures(key, now, *answers)
            except Exception as error:
                self._record(key, "failure", started)
                if isinstance(error, ExceptionGroup) and error.subgroup(RecordsOff):
                    self._kept.clear()
                    raise KpisOff from None
                raise KpisUnavailable from None
            self._record(key, "success", started)
            return _Kept(found, answers[0], started)

    @staticmethod
    async def _both(
        aggregates: Callable[[dict[str, str]], Awaitable[dict[str, Any]]],
        both: tuple[Period, Period],
    ) -> list[dict[str, Any]]:
        async def one(period: Period) -> dict[str, Any]:
            return await aggregates(period.params)

        # A failure stops the other request too, so the next range never adds a third.
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(one(period)) for period in both]
        return [task.result() for task in tasks]

    def _record(self, key: str, outcome: str, started: float) -> None:
        band = duration(self._monotonic() - started)
        self._telemetry.record("overview.kpis", range=key, outcome=outcome, duration=band)
