"""The Overview's chart and shares: what they show, and who may get them."""

import asyncio
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from management_app.observability import Telemetry
from management_app.services import overview_traffic as module
from management_app.services.overview_kpis import KpisUnavailable, periods
from management_app.services.overview_traffic import (
    OverviewTraffic,
    TrafficCards,
    routes,
    shares,
    traffic,
)

NOON = datetime(2026, 12, 26, 12, 30, tzinfo=UTC)
NAMES = {"c-1": "Billing", "c-2": "Address", "c-3": "Moving", "c-4": "Tariffs", "c-5": "Outage"}


def answer(key, *rows, now=NOON, communities=None, ended=0):
    """The accepted answer whose intervals start with (voice, text) `rows`."""
    starts = periods(key, now)[0].starts
    rows = [*rows, *[(0, 0)] * (len(starts) - len(rows))]
    return {
        "buckets": [
            {
                "start": start.isoformat().replace("+00:00", "Z"),
                # The runtime leaves a channel without conversations out.
                "counts": {
                    "total": voice + text,
                    "byChannel": {k: n for k, n in (("voice", voice), ("text", text)) if n},
                },
            }
            for start, (voice, text) in zip(starts, rows, strict=True)
        ],
        "totals": {
            "byFirstCommunity": communities or {},
            "byOutcome": {"ended_at_routing": ended} if ended else {},
        },
    }


@pytest.mark.parametrize(
    "key,rows,times,summary",
    [
        (
            "1h",
            [(1, 0), (0, 0), (2, 3)],
            ("2026-12-26T11:30:00+00:00", "2026-12-26T12:25:00+00:00"),
            "6 conversations: 3 voice, 3 text. Peak 5 at {time}.",
        ),
        (
            "24h",
            [(0, 0), (900, 101), (1001, 0)],
            ("2026-12-26T00:00:00+00:00", "2026-12-26T12:00:00+00:00"),
            "2,002 conversations: 1,901 voice, 101 text. Peak 1,001 at {time}.",
        ),
        (
            "7d",
            [(0, 0), (0, 1)],
            ("20 Dec", "26 Dec"),
            "1 conversation: 0 voice, 1 text. Peak 1 on 21 Dec.",
        ),
    ],
)
def test_each_range_names_its_times_and_its_first_peak(key, rows, times, summary):
    found = traffic(key, answer(key, *rows))
    table = found["area"]["rows"]
    shown = [row["time"]["instant"] or row["time"]["text"] for row in table]
    assert (shown[0], shown[-1]) == times
    peak = shown[[row["total"] for row in table].index(found["area"]["peak"]["text"].split()[1])]
    assert found["summary"]["instant"] == ("" if key == "7d" else peak)
    assert len(table) == len(periods(key, NOON)[0].starts)
    assert (found["summary"]["text"], found["text"]["text"]) == (summary, "")
    assert (table[-1]["lower"], table[-1]["upper"], table[-1]["total"]) == ("0", "0", "0")


def test_one_interval_and_no_conversation_are_said_in_words():
    early = NOON.replace(hour=0, minute=3)
    found = traffic("24h", answer("24h", (12, 5), now=early))
    assert found["text"] == {
        "instant": "2026-12-26T00:00:00+00:00",
        "text": "17 conversations since {time}: 12 voice, 5 text",
    }
    assert found["area"] is None
    assert traffic("24h", answer("24h"))["text"]["text"] == "No conversations in this period"


@pytest.mark.parametrize(
    "counts,expected",
    [
        ([1, 1, 1], [34, 33, 33]),
        ([1, 1, 1, 1, 1, 1], [17, 17, 17, 17, 16, 16]),
        ([7], [100]),
        ([999, 1, 0], [100, 0, 0]),
        ([2, 1, 0], [67, 33, 0]),
    ],
)
def test_shares_add_up_to_a_hundred(counts, expected):
    assert shares(counts) == expected and sum(expected) == 100


@pytest.mark.parametrize(
    "communities,ended,expected",
    [
        # A deleted community counts under the others, a renamed one keeps its share.
        (
            {"c-5": 10, "c-4": 10, "c-3": 10, "c-2": 20, "c-1": 30, "deleted": 10},
            10,
            [
                ("Billing", 30),
                ("Address", 20),
                ("Moving", 10),
                ("Outage", 10),
                ("Other communities", 20),
                ("Ended at routing", 10),
            ],
        ),
        ({"c-1": 3}, 0, [("Billing", 100), ("Ended at routing", 0)]),
        ({"deleted": 1}, 1, [("Other communities", 50), ("Ended at routing", 50)]),
        ({}, 2, [("Ended at routing", 100)]),
        # One conversation that was handed back counts in both rows.
        ({"c-1": 1}, 1, [("Billing", 50), ("Ended at routing", 50)]),
        ({}, 0, []),
    ],
)
def test_the_list_shows_the_top_communities_the_others_and_routing(communities, ended, expected):
    found = routes(answer("24h", communities=communities, ended=ended)["totals"], NAMES)
    assert [(row["label"], row["percent"]) for row in found] == expected
    assert [row["label"] for row in found if not row["muted"]] == [
        label for label, _ in expected if label in NAMES.values()
    ]


class Host:
    """The published revision, and a role that can go away during the lookup."""

    def __init__(self):
        self.lookups, self.allowed, self.lose = 0, True, False
        self.published = ({"communities": [{"communityId": "c-1", "name": "Billing"}]}, "etag")
        self.telemetry = Telemetry("management", "local")
        self.service = OverviewTraffic(
            authorize=self.authorize, read_active=self.read_active, telemetry=self.telemetry
        )

    def authorize(self, sid, token):
        if not self.allowed:
            raise HTTPException(403, "permission_denied")

    async def read_active(self):
        self.lookups += 1
        self.allowed = not self.lose
        if isinstance(self.published, Exception):
            raise self.published
        if self.published == "slow":
            await asyncio.sleep(60)
        return self.published

    def read(self, found):
        return asyncio.run(self.service.read("sid", "token", "24h", found))

    @property
    def outcomes(self):
        return [event["outcome"] for event in self.telemetry.events]


def test_names_come_from_the_published_revision_and_only_when_needed():
    host = Host()
    cards = host.read(answer("24h", (2, 1), communities={"c-1": 3}))
    assert [row["label"] for row in cards.routes] == ["Billing", "Ended at routing"]
    assert "c-1" not in str(cards)
    assert host.read(answer("24h", (2, 1))).routes == [] and host.lookups == 1
    assert host.outcomes == ["success", "success"]


@pytest.mark.parametrize("published", [RuntimeError("Synthetic failure"), None, "slow"])
def test_missing_names_leave_the_chart(monkeypatch, published):
    monkeypatch.setattr(module, "NAMES_SECONDS", 0.01)
    host = Host()
    host.published = published
    cards = host.read(answer("24h", (2, 1), communities={"c-1": 3}))
    assert cards.routes is None and cards.traffic["area"] is not None
    assert host.outcomes == ["failure"]


def test_channels_that_contradict_the_total_make_both_cards_unavailable():
    found = answer("24h", (2, 1), communities={"c-1": 3})
    found["buckets"][0]["counts"]["total"] = 4
    with pytest.raises(KpisUnavailable):
        traffic("24h", found)
    host = Host()
    assert host.read(found) == TrafficCards() and host.lookups == 0
    assert host.outcomes == ["failure"]


@pytest.mark.parametrize("before", [True, False], ids=["without-role", "lost-during-lookup"])
def test_without_the_role_nothing_leaves_the_service(before):
    host = Host()
    host.allowed, host.lose = not before, True
    with pytest.raises(HTTPException) as refused:
        host.read(answer("24h", (2, 1), communities={"c-1": 3}))
    assert refused.value.status_code == 403
    assert host.lookups == (not before) and host.outcomes == []
