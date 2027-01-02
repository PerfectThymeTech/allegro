import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import HTTPException

from management_app.observability import Telemetry
from management_app.services.conversation_insights import (
    ConversationInsights,
    InsightsUnavailable,
    Talk,
    interruptions,
    moves,
)

pytestmark = pytest.mark.quick

NOON = datetime(2026, 12, 26, 12, tzinfo=UTC)
ROUTING, BILLING, SUPPORT, SALES = "a-routing", "a-billing", "a-support", "a-sales"
LIVE: dict[str, Any] = {
    "id": "revision-13",
    "revisionNumber": 13,
    "createdAt": "2026-12-20T08:00:00.000000Z",
    "agents": [
        {"agentId": ROUTING, "name": "Routing", "role": "routing", "communityId": None},
        {"agentId": BILLING, "name": "Billing Desk", "role": "specialist", "communityId": "c-b"},
        {"agentId": SUPPORT, "name": "Help Desk", "role": "specialist", "communityId": "c-s"},
    ],
    "communities": [
        {"communityId": "c-b", "name": "Billing"},
        {"communityId": "c-s", "name": "Technical Support"},
    ],
}


def to(agent, at=1000, path="peer", result="applied"):
    community = {BILLING: "c-b", SUPPORT: "c-s", SALES: "c-gone"}.get(agent)
    return {
        "fromAgentId": ROUTING,
        "toAgentId": agent,
        "communityId": community,
        "path": path,
        "result": result,
        "offsetMs": at,
    }


def record(*handovers, entry=ROUTING, interrupts=(), revision="revision-13", **changes):
    return {
        "id": "f" * 32,
        "origin": "production",
        "revision": {"id": revision, "number": 13},
        "revisionsUsed": [{"id": revision, "number": 13}],
        "truncated": False,
        "entryAgentId": entry,
        "handovers": list(handovers),
        "interruptOffsetsMs": list(interrupts),
    } | changes


def voice(count, interrupts, **changes):
    """Conversations with Billing; the first one has all interruptions."""
    first = record(entry=BILLING, interrupts=range(interrupts), **changes)
    return [first, *[record(entry=BILLING, **changes)] * (count - 1)] if count else []


ROUTED = to(BILLING, 1000, "routing")
MOVED = record(ROUTED, to(SUPPORT, 2000))


def talks(records):
    return [Talk.of(item) for item in records]


def sentences(found):
    return [finding.sentence for finding in found]


SEVERAL = {"revisionsUsed": [{"id": "revision-13"}, {"id": "revision-12"}]}


@pytest.mark.parametrize(
    ("this_week", "week_before", "percent"),
    [
        (voice(50, 55), voice(50, 50), 10),
        (voice(1000, 1099), voice(1000, 1000), None),
        (voice(50, 56), voice(50, 50), 12),
        (voice(49, 98), voice(50, 50), None),
        (voice(50, 100), voice(49, 49), None),
        (voice(50, 100), [], None),
        (voice(50, 100), voice(50, 0), None),
        # Only a part of these is known, or they belong to two revisions.
        ([*voice(49, 98), record(entry=BILLING, truncated=True)], voice(50, 50), None),
        ([*voice(49, 98), record(entry=BILLING, **SEVERAL)], voice(50, 50), None),
        # One real conversation on either side leaves out the tests on both.
        (voice(50, 100, origin="simulated_caller"), voice(50, 50, origin="console_test"), 100),
        (voice(50, 100), voice(50, 50, origin="console_test"), None),
    ],
)
def test_interruptions_at_their_limits(this_week, week_before, percent):
    expected = [] if percent is None else [f"Interruptions on Billing Desk up {percent}% since R13"]
    assert sentences(interruptions(LIVE, talks(this_week), talks(week_before))) == expected


@pytest.mark.parametrize(("more", "name"), [(999, "Billing Desk"), (1000, "Help Desk")])
def test_an_interruption_counts_for_the_agent_that_has_the_conversation(more, name):
    refused = to(ROUTING, 500, result="refused_graph")

    def week(interrupts):
        return talks([record(refused, to(SUPPORT), entry=BILLING, interrupts=interrupts)] * 50)

    found = interruptions(LIVE, week((999, 1000, more)), week((999, 1000)))
    assert sentences(found) == [f"Interruptions on {name} up 100% since R13"]
    assert found[0].effect == 50


def test_a_finding_leads_to_the_community_or_to_an_agent_without_one():
    def target(agent):
        before, now = record(entry=agent, interrupts=[1]), record(entry=agent, interrupts=[1, 2])
        return interruptions(LIVE, talks([now] * 50), talks([before] * 50))[0].filters

    live = ("revision-13", "R13")
    assert target(BILLING) == {"community": ("c-b", "Billing"), "revision": live}
    assert target(ROUTING) == {"agent": (ROUTING, "Routing"), "revision": live}


@pytest.mark.parametrize(
    ("records", "count"),
    [
        ([MOVED] * 5, 5),
        ([MOVED] * 4, None),
        # A conversation counts once, for the first community and the next other one.
        ([record(ROUTED, to(ROUTING, 1500), to(SUPPORT, 2000), to(BILLING, 3000))] * 5, 5),
        ([record(ROUTED, to(ROUTING, 1500), to(BILLING, 2000))] * 9, None),
        ([record(ROUTED, to(SUPPORT, 2000, result="refused_graph"))] * 9, None),
        ([record(to(BILLING), to(SUPPORT, 2000))] * 9, None),
        # The live revision doesn't have this community any more.
        ([record(ROUTED, to(SALES, 2000))] * 9, None),
        ([MOVED | {"truncated": True}] * 9, None),
        ([MOVED | {"origin": "console_test"}] * 5, 5),
        ([*[MOVED | {"origin": "console_test"}] * 9, record()], None),
        ([record(*MOVED["handovers"], revision="draft-1", origin="console_test")] * 9, None),
    ],
)
def test_moves_at_their_limit(records, count):
    found = moves(LIVE, talks(records))
    expected = f"{count} conversations moved from Billing to Technical Support"
    assert sentences(found) == ([] if count is None else [expected])
    assert all((item.effect, item.routing) == (count, ROUTING) for item in found)


class Runtime:
    """Answers each read with the next page of its week, and fails on a second read at once."""

    def __init__(self):
        self.live, self.clock, self.seconds = LIVE, 100.0, 0.0
        self.weeks = {
            "revision-13": [voice(50, 60)],
            "revision-12": [voice(50, 50, revision="revision-12")],
            None: [[MOVED] * 5, [MOVED] * 4],
        }
        self.gate = asyncio.Event()
        self.gate.set()
        self.steps, self.reading, self.refused = [], False, set()
        self.fail = self.incomplete = False
        self.telemetry = Telemetry("management", "local")
        self.insights = ConversationInsights(
            authorize=self.authorize,
            list_records=self.list_records,
            read_active=self.read_active,
            list_revisions=self.list_revisions,
            telemetry=self.telemetry,
            utc_now=lambda: NOON,
            monotonic=lambda: self.clock,
            sleep=self.sleep,
        )

    def authorize(self, sid, token):
        if sid in self.refused:
            raise HTTPException(403)

    async def read_active(self):
        return None if self.live is None else (self.live, "etag")

    async def list_revisions(self, *, before, limit):
        assert (before, limit) == (self.live["revisionNumber"], 1)
        return [{"id": "revision-12", "revisionNumber": 12}]

    async def list_records(self, params, *, summaries=False):
        assert not self.reading, "two reads at once"
        assert not summaries, "the insights need no summary"
        self.reading = True
        self.steps.append(params)
        await self.gate.wait()
        self.clock += self.seconds
        self.reading = False
        if self.fail:
            raise RuntimeError("record_store_unavailable")
        pages = self.weeks.get(params.get("revisionId"), [[]])
        page = int(params.get("continuationToken", "0"))
        following = str(page + 1) if page + 1 < len(pages) else None
        return {
            "items": pages[page],
            "continuationToken": following,
            "potentiallyIncomplete": self.incomplete,
        }

    async def sleep(self, seconds):
        self.steps.append("pause")

    @property
    def reads(self):
        return len(self.steps) - self.steps.count("pause")

    async def read(self, sid="sid", **options):
        return await self.insights.read(sid, "token", **options)

    @property
    def events(self):
        return [
            tuple(event[key] for key in ("event", "rule", "outcome", "findings"))
            for event in self.telemetry.events
        ]


async def settle():
    for _ in range(20):
        await asyncio.sleep(0)


def test_the_weeks_are_read_one_page_after_the_other():
    async def scenario():
        runtime = Runtime()
        found = await runtime.read()
        assert sentences(found.findings) == [
            "Interruptions on Billing Desk up 20% since R13",
            "9 conversations moved from Billing to Technical Support",
        ]
        voice_only = {"channel": "voice", "pageSize": "100"}
        this_week = {"from": "2026-12-19T12:00:00.000000Z", "to": "2026-12-26T12:00:00.000000Z"}
        before = {"from": "2026-12-13T08:00:00.000000Z", "to": "2026-12-20T08:00:00.000000Z"}
        assert runtime.steps == [
            {**this_week, **voice_only, "revisionId": "revision-13"},
            "pause",
            {**before, **voice_only, "revisionId": "revision-12"},
            "pause",
            {**this_week, "pageSize": "100"},
            "pause",
            {**this_week, "pageSize": "100", "continuationToken": "1"},
            "pause",
        ]

    asyncio.run(scenario())


def test_the_three_largest_effects_of_both_rules_are_shown():
    async def scenario():
        runtime = Runtime()
        names = ("Billing", "Technical Support", "Sales")
        runtime.live = LIVE | {
            "communities": [
                {"communityId": key, "name": name}
                for key, name in zip(("c-b", "c-s", "c-gone"), names, strict=True)
            ]
        }
        runtime.weeks[None] = [
            [MOVED] * 5
            + [record(ROUTED, to(SALES, 2000))] * 11
            + [record(to(SALES, 1000, "routing"), to(BILLING, 2000))] * 7
        ]
        assert sentences((await runtime.read()).findings) == [
            "11 conversations moved from Billing to Sales",
            "Interruptions on Billing Desk up 20% since R13",
            "7 conversations moved from Sales to Billing",
        ]

    asyncio.run(scenario())


def test_everybody_shares_one_calculation_for_an_hour_and_one_live_revision():
    async def scenario():
        runtime = Runtime()
        runtime.gate.clear()
        first, *others = (asyncio.create_task(runtime.read()) for _ in range(20))
        await settle()
        # The calculation goes on for the others.
        first.cancel()
        runtime.gate.set()
        results = await asyncio.gather(*others)
        assert runtime.reads == 4 and all(result is results[0] for result in results)
        runtime.clock += 3599
        assert await runtime.read(again=True) is results[0] and runtime.reads == 4
        runtime.clock += 1
        await runtime.read()
        assert runtime.reads == 8
        runtime.live = LIVE | {"id": "revision-14", "revisionNumber": 14}
        await runtime.read()
        assert runtime.reads == 12

    asyncio.run(scenario())


def test_a_rule_that_takes_too_long_is_skipped_and_only_retry_repeats_it():
    async def scenario():
        runtime = Runtime()
        runtime.seconds = 60
        # The page that takes too long still ends; the one after it is never asked for.
        found = await runtime.read()
        assert (found.findings, found.skipped, runtime.reads) == ((), True, 2)
        assert runtime.events == [
            ("conversations.insights", "interruptions", "skipped", "0"),
            ("conversations.insights", "moves", "skipped", "0"),
        ]
        runtime.weeks[None] = [[MOVED] * 5]
        assert await runtime.read() is found
        found = await runtime.read(again=True)
        assert sentences(found.findings) == [
            "5 conversations moved from Billing to Technical Support"
        ]
        # With a finding there is nothing to retry.
        assert found.skipped and await runtime.read(again=True) is found

    asyncio.run(scenario())


def test_a_failure_is_not_kept():
    async def scenario():
        runtime = Runtime()
        runtime.fail = True
        with pytest.raises(InsightsUnavailable):
            await runtime.read()
        assert runtime.events == [("conversations.insights", "interruptions", "failure", "0")]
        runtime.fail = False
        assert len((await runtime.read()).findings) == 2

    asyncio.run(scenario())


def test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept():
    async def scenario():
        runtime = Runtime()
        runtime.incomplete = True
        with pytest.raises(InsightsUnavailable):
            await runtime.read()
        runtime.incomplete = False
        assert len((await runtime.read()).findings) == 2

    asyncio.run(scenario())


def test_without_a_live_revision_nothing_is_found():
    async def scenario():
        runtime = Runtime()
        runtime.live = None
        found = await runtime.read()
        assert (found.findings, found.skipped, runtime.reads) == ((), False, 0)

    asyncio.run(scenario())


def test_a_user_without_the_role_is_refused_before_and_after_waiting():
    async def scenario():
        runtime = Runtime()
        runtime.gate.clear()
        waiting = asyncio.create_task(runtime.read())
        await settle()
        runtime.refused.add("sid")
        runtime.gate.set()
        with pytest.raises(HTTPException):
            await waiting
        await runtime.read("other")
        with pytest.raises(HTTPException):
            await runtime.read()
        assert runtime.reads == 4

    asyncio.run(scenario())


def test_the_log_has_only_the_rule_the_outcome_the_number_and_the_duration(caplog):
    caplog.set_level("INFO", logger="management.events")
    telemetry = Telemetry("management", "local")
    valid = {"rule": "moves", "outcome": "skipped", "seconds": 60.5, "findings": 0}
    try:
        telemetry.conversations_insights(**valid)
        event = json.loads(caplog.records[-1].getMessage())
        assert (event["event"], event["rule"]) == ("conversations.insights", "moves")
        assert (event["outcome"], event["duration_ms"], event["findings"]) == (
            "skipped",
            "60500",
            "0",
        )
        for unsafe in ({"rule": "f" * 32}, {"outcome": "x"}, {"findings": "id"}):
            with pytest.raises(ValueError, match="unsafe_conversations"):
                telemetry.conversations_insights(**valid | unsafe)
        with pytest.raises(ValueError, match="unsafe_conversations"):
            telemetry.conversations_export(outcome="skipped", seconds=1, count=None)
    finally:
        telemetry.close()
