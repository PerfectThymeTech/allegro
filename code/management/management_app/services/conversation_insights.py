"""Findings over many conversations, from two fixed rules and stored numbers only."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from management_app.observability import Telemetry

Document = dict[str, Any]

# The limits, described in docs/management-frontend.md.
RISE_PERCENT = 10
MIN_VOICE_CONVERSATIONS = 50
MIN_MOVES = 5
MAX_FINDINGS = 3

WEEK = timedelta(days=7)
KEEP_SECONDS = 3600
RULE_SECONDS = 60
PAGE_SIZE = 100
# Other reads get the runtime's place between two pages.
PAUSE_SECONDS = 0.2
REVISION_SECONDS = 5


class InsightsUnavailable(Exception):
    """The findings can't be calculated now."""


class _TooLong(Exception):
    """A rule has more to read than its time allows."""


@dataclass(frozen=True, slots=True)
class Handover:
    at: int
    path: str
    agent: str
    community: str | None


@dataclass(frozen=True, slots=True)
class Talk:
    """What the rules keep of one conversation: no id, no text and no caller data."""

    real: bool
    complete: bool
    revisions: tuple[str, ...]
    entry: str
    # Only applied ones, in the order of time.
    handovers: tuple[Handover, ...]
    interruptions: tuple[int, ...]

    @classmethod
    def of(cls, record: Mapping[str, Any]) -> Talk:
        applied = [row for row in record["handovers"] if row["result"] == "applied"]
        return cls(
            record["origin"] == "production",
            not record["truncated"],
            tuple(row["id"] for row in record["revisionsUsed"]),
            record["entryAgentId"],
            tuple(
                Handover(row["offsetMs"], row["path"], row["toAgentId"], row["communityId"])
                for row in sorted(applied, key=lambda row: row["offsetMs"])
            ),
            tuple(record["interruptOffsetsMs"]),
        )

    def agent_at(self, offset: int) -> str:
        """The agent that has the conversation; from its handover on, that is the new one."""
        reached = [handover.agent for handover in self.handovers if handover.at <= offset]
        return reached[-1] if reached else self.entry


@dataclass(frozen=True, slots=True)
class Finding:
    sentence: str
    effect: float
    # The (id, name) per filter of the list, or the Routing agent to open.
    filters: Mapping[str, tuple[str, str]] = field(default_factory=dict, repr=False)
    routing: str = field(default="", repr=False)


@dataclass(frozen=True, slots=True)
class Insights:
    findings: tuple[Finding, ...] = ()
    skipped: bool = False

    @property
    def unknown(self) -> bool:
        """Nothing was found, but a rule is missing."""
        return self.skipped and not self.findings


def _rates(talks: Iterable[Talk]) -> dict[str, tuple[int, int]]:
    """Per agent, the conversations it took part in and its interruptions."""
    rates: dict[str, tuple[int, int]] = {}
    for talk in talks:
        interrupted = [talk.agent_at(offset) for offset in talk.interruptions]
        for agent in {talk.entry, *(handover.agent for handover in talk.handovers)}:
            conversations, interruptions = rates.get(agent, (0, 0))
            rates[agent] = conversations + 1, interruptions + interrupted.count(agent)
    return rates


def interruptions(live: Document, this_week: list[Talk], week_before: list[Talk]) -> list[Finding]:
    """Agents that callers interrupt more often than on the revision before."""
    real = any(talk.real for talk in [*this_week, *week_before])
    now, before = (
        _rates(
            talk
            for talk in talks
            if talk.real == real and talk.complete and len(talk.revisions) == 1
        )
        for talks in (this_week, week_before)
    )
    communities = {row["communityId"]: row["name"] for row in live.get("communities", [])}
    release = f"R{live['revisionNumber']}"
    found = []
    for agent in live["agents"]:
        key, name, community = agent["agentId"], agent["name"], agent.get("communityId")
        talks, count = now.get(key, (0, 0))
        talks_before, count_before = before.get(key, (0, 0))
        if min(talks, talks_before) < MIN_VOICE_CONVERSATIONS or not count_before:
            continue
        # Whole numbers, so that exactly the limit counts.
        percent, whole = 100 * count * talks_before, count_before * talks
        if percent < (100 + RISE_PERCENT) * whole:
            continue
        target = (
            {"community": (community, communities[community])}
            if community in communities
            else {"agent": (key, name)}
        )
        found.append(
            Finding(
                f"Interruptions on {name} up {round(percent / whole - 100):,}% since {release}",
                count - talks * count_before / talks_before,
                filters={**target, "revision": (live["id"], release)},
            )
        )
    return found


def _move(talk: Talk) -> tuple[str, str] | None:
    """The community that Routing chose, and the next other one."""
    handovers = iter(talk.handovers)
    first = next((row.community for row in handovers if row.path == "routing"), None)
    if first is None:
        return None
    second = next((row.community for row in handovers if row.community not in {None, first}), None)
    return None if second is None else (first, second)


def moves(live: Document, talks: list[Talk]) -> list[Finding]:
    """Pairs of communities where Routing's choice often didn't last."""
    real = any(talk.real for talk in talks)
    counts: dict[tuple[str, str], int] = {}
    for talk in talks:
        # Any other revision is a draft that somebody tested.
        published = all(key.startswith("revision-") for key in talk.revisions)
        if talk.real == real and talk.complete and published and (move := _move(talk)):
            counts[move] = counts.get(move, 0) + 1
    names = {row["communityId"]: row["name"] for row in live.get("communities", [])}
    routing = next((row["agentId"] for row in live["agents"] if row["role"] == "routing"), "")
    return [
        Finding(
            f"{count:,} conversations moved from {names[first]} to {names[second]}",
            count,
            routing=routing,
        )
        for (first, second), count in counts.items()
        if count >= MIN_MOVES and first in names and second in names
    ]


def _week(end: datetime) -> dict[str, str]:
    return {
        name: at.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        for name, at in (("from", end - WEEK), ("to", end))
    }


@dataclass(frozen=True, slots=True)
class _Kept:
    revision: str
    insights: Insights
    started: float


class ConversationInsights:
    """Calculates the findings once an hour for everybody, with one read at a time."""

    def __init__(
        self,
        *,
        authorize: Callable[[str, str], object],
        list_records: Callable[[dict[str, str]], Awaitable[Document]] | None,
        read_active: Callable[[], Awaitable[tuple[Document, str] | None]],
        list_revisions: Callable[..., Awaitable[list[Document]]],
        telemetry: Telemetry,
        utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._authorize, self._list_records, self._telemetry = authorize, list_records, telemetry
        self._read_active, self._list_revisions = read_active, list_revisions
        self._utc_now, self._monotonic, self._sleep = utc_now, monotonic, sleep
        self._kept: _Kept | None = None
        self._reads: dict[str, asyncio.Task[_Kept]] = {}
        # A new live revision can start a calculation while the one before still reads.
        self._turn = asyncio.Lock()

    async def read(self, sid: str, token: str, *, again: bool = False) -> Insights:
        """The findings. `again` repeats a kept result only if it has none and lacks a rule."""
        self._authorize(sid, token)
        try:
            async with asyncio.timeout(REVISION_SECONDS):
                active = await self._read_active()
        except Exception:
            raise InsightsUnavailable from None
        insights = Insights() if active is None else await self._of(active[0], again)
        # The role can be lost while the findings are calculated.
        self._authorize(sid, token)
        return insights

    async def _of(self, live: Document, again: bool) -> Insights:
        key, kept = live["id"], self._kept
        if (
            kept is None
            or kept.revision != key
            or self._monotonic() - kept.started >= KEEP_SECONDS
            or (again and kept.insights.unknown)
        ):
            task = self._reads.get(key)
            if task is None:
                task = self._reads[key] = asyncio.create_task(self._calculate(live))
                task.add_done_callback(lambda done: self._finished(key, done))
            # Others may wait for the same calculation, so it goes on when this user leaves.
            kept = await asyncio.shield(task)
        return kept.insights

    def _finished(self, key: str, task: asyncio.Task[_Kept]) -> None:
        del self._reads[key]
        if not task.cancelled() and task.exception() is None:
            self._kept = task.result()

    async def _calculate(self, live: Document) -> _Kept:
        async with self._turn:
            started, end = self._monotonic(), self._utc_now()
            try:
                results = [
                    await self._run("interruptions", lambda until: self._compare(live, end, until)),
                    await self._run("moves", lambda until: self._follow(live, end, until)),
                ]
            except Exception:
                raise InsightsUnavailable from None
        found = [finding for result in results for finding in result or []]
        found.sort(key=lambda finding: (-finding.effect, finding.sentence))
        return _Kept(live["id"], Insights(tuple(found[:MAX_FINDINGS]), None in results), started)

    async def _run(
        self, rule: str, find: Callable[[float], Awaitable[list[Finding]]]
    ) -> list[Finding] | None:
        """The findings of one rule, or None if it takes too long."""
        started, outcome = self._monotonic(), "failure"
        found: list[Finding] | None = None
        try:
            found = await find(started + RULE_SECONDS)
            outcome = "success"
        except _TooLong:
            outcome = "skipped"
        finally:
            self._telemetry.conversations_insights(
                rule=rule,
                outcome=outcome,
                seconds=self._monotonic() - started,
                findings=len(found or []),
            )
        return found

    async def _compare(self, live: Document, end: datetime, until: float) -> list[Finding]:
        async with asyncio.timeout(REVISION_SECONDS):
            earlier = await self._list_revisions(before=live["revisionNumber"], limit=1)
        if not earlier:
            return []
        weeks = [
            await self._talks({**_week(week), "channel": "voice", "revisionId": revision}, until)
            for revision, week in (
                (live["id"], end),
                (earlier[0]["id"], datetime.fromisoformat(live["createdAt"])),
            )
        ]
        return interruptions(live, *weeks)

    async def _follow(self, live: Document, end: datetime, until: float) -> list[Finding]:
        return moves(live, await self._talks(_week(end), until))

    async def _talks(self, params: dict[str, str], until: float) -> list[Talk]:
        if self._list_records is None:
            raise InsightsUnavailable
        params = {**params, "pageSize": str(PAGE_SIZE)}
        talks: list[Talk] = []
        while True:
            # A page that has started is never cancelled: the runtime could still work on it.
            if self._monotonic() >= until:
                raise _TooLong
            answer = await self._list_records(params)
            if answer["potentiallyIncomplete"]:
                raise InsightsUnavailable
            talks += map(Talk.of, answer["items"])
            await self._sleep(PAUSE_SECONDS)
            if answer["continuationToken"] is None:
                return talks
            params = {**params, "continuationToken": answer["continuationToken"]}
