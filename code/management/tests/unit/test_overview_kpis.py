"""The Overview figures: periods, calculation, and the shared reader behind the role check."""

import asyncio
from datetime import UTC, datetime, timedelta
from itertools import zip_longest
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from management_app.adapters.record_client import RecordsOff
from management_app.observability import Telemetry
from management_app.services.overview_kpis import (
    KpisOff,
    KpisUnavailable,
    OverviewKpis,
    figures,
    periods,
)

NOON = datetime(2026, 12, 26, 12, 30, 15, tzinfo=UTC)
MIDNIGHT = datetime(2026, 12, 26, tzinfo=UTC)
WIDTHS = {"5m": timedelta(minutes=5), "hour": timedelta(hours=1), "day": timedelta(days=1)}


def counts(total=0, ended=0, resolved=0):
    outcomes = {"resolved": resolved, "advisor": ended - resolved}
    return {"total": total, "byOutcome": {key: n for key, n in outcomes.items() if n}}


def answer(params, *rows):
    """A complete answer whose intervals start with `rows` and are empty after them."""
    width = WIDTHS[params["bucket"]]
    start, end = (datetime.fromisoformat(params[key]) for key in ("from", "to"))
    start -= (start - datetime(1970, 1, 1, tzinfo=UTC)) % width
    buckets = []
    while start < end:
        row = rows[len(buckets)] if len(buckets) < len(rows) else ()
        buckets.append({"start": start.isoformat().replace("+00:00", "Z"), "counts": counts(*row)})
        start += width
    return {
        "bucket": params["bucket"],
        "buckets": buckets,
        "totals": counts(*(sum(column) for column in zip_longest(*rows, fillvalue=0))),
        "potentiallyIncomplete": False,
    }


def with_latency(found, turns=200, p95=1900):
    """Add waits to the totals of an answer; without turns nobody called."""
    waits = {"turns": turns, "estimated": 0, "p50Ms": 1200, "p95Ms": p95, "p99Ms": 2600}
    found["totals"]["latency"] = {"audible": waits if turns else None}
    found["totals"]["byChannel"] = {"voice": 9} if turns else {}
    return found


def shown(now_rows, earlier_rows=(), *, key="24h", now=NOON):
    current, earlier = periods(key, now)
    return figures(
        key, now, answer(current.params, *now_rows), answer(earlier.params, *earlier_rows)
    )


@pytest.mark.parametrize(
    "key,now,current,earlier,intervals",
    [
        ("1h", NOON, ("26T11:30:15", "26T12:30:15"), ("26T10:30:15", "26T11:30:15"), 13),
        ("1h", MIDNIGHT, ("25T23:00:00", "26T00:00:00"), ("25T22:00:00", "25T23:00:00"), 12),
        (
            "24h",
            MIDNIGHT - timedelta(seconds=1),
            ("25T00:00:00", "25T23:59:59"),
            ("24T00:00:00", "24T23:59:59"),
            24,
        ),
        ("24h", MIDNIGHT, ("26T00:00:00", "26T00:00:01"), ("25T00:00:00", "25T00:00:01"), 1),
        (
            "24h",
            MIDNIGHT + timedelta(seconds=9),
            ("26T00:00:00", "26T00:00:09"),
            ("25T00:00:00", "25T00:00:09"),
            1,
        ),
        (
            "7d",
            MIDNIGHT - timedelta(seconds=1),
            ("19T00:00:00", "25T23:59:59"),
            ("12T00:00:00", "18T23:59:59"),
            7,
        ),
        (
            "7d",
            MIDNIGHT + timedelta(seconds=1),
            ("20T00:00:00", "26T00:00:01"),
            ("13T00:00:00", "19T00:00:01"),
            7,
        ),
    ],
)
def test_each_range_covers_its_period_and_the_one_before(key, now, current, earlier, intervals):
    found = periods(key, now)
    assert [(p.params["from"], p.params["to"]) for p in found] == [
        tuple(f"2026-12-{edge}.000000Z" for edge in pair) for pair in (current, earlier)
    ]
    assert len(found[0].starts) == intervals


def test_running_conversations_count_as_conversations_but_not_in_the_share():
    result = shown([(4, 2, 1), (1300, 7, 6)], [(1200, 10, 9)])
    assert result["conversations"] | {"line": "", "line_text": ""} == {
        "value": "1,304",
        "direction": "up",
        "amount": "9%",
        "judgement": "neutral",
        "explanation": "",
        "line": "",
        "line_text": "",
    }
    resolved = result["resolved"]
    assert (resolved["value"], resolved["direction"], resolved["amount"]) == (
        "78%",
        "down",
        "12 pts",
    )
    assert resolved["judgement"] == "worse"


@pytest.mark.parametrize(
    "rows,earlier,conversations,resolved",
    [
        ([], [(9, 9, 9)], ("0", "", "No conversations in this period"), ("—", "", "same")),
        ([(3,)], [(3, 3, 3)], ("3", "No change", ""), ("—", "", "No conversation has ended yet")),
        ([(3, 2, 1)], [], ("3", "No earlier data", ""), ("50%", "No earlier data", "")),
        ([(3, 2, 1)], [(2,)], ("3", "50%", ""), ("50%", "No earlier data", "")),
        ([(1001, 1000, 501)], [(1000, 2, 1)], ("1,001", "No change", ""), ("50%", "No change", "")),
        ([(201, 200, 1)], [(200, 1, 0)], ("201", "1%", ""), ("1%", "1 pt", "")),
        ([(8, 8, 1)], [(8, 8, 0)], ("8", "No change", ""), ("13%", "13 pts", "")),
    ],
)
def test_missing_and_rounded_values_are_said_in_words(rows, earlier, conversations, resolved):
    result = shown(rows, earlier)
    if resolved[2] == "same":
        resolved = (*resolved[:2], conversations[2])
    for name, expected in (("conversations", conversations), ("resolved", resolved)):
        figure = result[name]
        assert (figure["value"], figure["amount"], figure["explanation"]) == expected
        assert bool(figure["line"]) == bool(figure["line_text"]) == (not figure["explanation"])


@pytest.mark.parametrize(
    "rows,text",
    [
        ([(1,), (4,), (9,)], "Per 5 minutes: first 1, last 9, lowest 1, highest 9"),
        ([(9,), (4,), (1,)], "Per 5 minutes: first 9, last 1, lowest 1, highest 9"),
        ([(3,), (3,), (3,)], "Per 5 minutes: 3"),
    ],
)
def test_the_line_text_tells_rising_falling_and_flat_apart(rows, text):
    current, earlier = periods("1h", datetime(2026, 12, 26, 1, tzinfo=UTC))
    rows += [rows[-1]] * (len(current.starts) - 3)
    result = shown(rows, key="1h", now=datetime(2026, 12, 26, 1, tzinfo=UTC))
    assert result["conversations"]["line_text"] == text


def test_the_share_line_skips_intervals_without_an_end_and_one_point_stays_a_point():
    result = shown([(2, 2, 1), (1, 0, 0), (4, 4, 4)], now=MIDNIGHT + timedelta(hours=3))
    assert result["resolved"]["line"] == "0,100 100,0"
    assert result["conversations"]["line"] == "0,66.6667 50,100 100,0"
    assert result["resolved"]["line_text"] == (
        "Per hour: first 50%, last 100%, lowest 50%, highest 100%"
    )
    single = shown([(1,), (2, 2, 1), (1,)], now=MIDNIGHT + timedelta(hours=3))["resolved"]
    assert (single["line"], single["line_text"]) == ("50,50", "Per hour: 50%")
    first = shown([(14,)], now=MIDNIGHT + timedelta(minutes=3))["conversations"]
    assert (first["line"], first["line_text"]) == ("50,50", "Per hour: 14")


@pytest.mark.parametrize(
    "damage",
    [
        lambda body: body.update(potentiallyIncomplete=True),
        lambda body: body["buckets"].pop(),
        lambda body: body["buckets"].reverse(),
        lambda body: body.update(buckets=[]),
        lambda body: body["totals"].update(total=6),
        lambda body: body["totals"].update(byOutcome={"advisor": 2}),
        lambda body: body["buckets"][0]["counts"].update(byOutcome={"resolved": 9}),
    ],
)
@pytest.mark.parametrize("which", [0, 1])
def test_an_incomplete_or_contradicting_answer_is_never_a_number(damage, which):
    answers = [answer(period.params, (5, 2, 1)) for period in periods("7d", NOON)]
    damage(answers[which])
    with pytest.raises(KpisUnavailable):
        figures("7d", NOON, *answers)


class Runtime:
    """Counts reads and holds them until released."""

    def __init__(self):
        self.reads, self.active, self.most = 0, 0, 0
        self.gate, self.fail, self.waits = asyncio.Event(), False, False
        self.clock = 100.0
        self.refused_sessions: set[str] = set()
        self.telemetry = Telemetry("management", "local")
        self.reader = OverviewKpis(
            authorize=self.authorize,
            aggregates=self.aggregates,
            telemetry=self.telemetry,
            utc_now=lambda: NOON,
            monotonic=lambda: self.clock,
        )

    def authorize(self, sid, token):
        if sid in self.refused_sessions:
            raise HTTPException(403, "permission_denied")

    async def aggregates(self, params):
        self.reads += 1
        self.active += 1
        self.most = max(self.most, self.active)
        try:
            await self.gate.wait()
            if self.fail:
                raise RuntimeError("Synthetic failure")
            found = answer(params, (5, 2, 1))
            return with_latency(found) if self.waits else found
        finally:
            self.active -= 1

    def read(self, key="24h", *, sid="sid"):
        return self.reader.read(sid, "token", key)

    @property
    def events(self):
        return [
            tuple(event[key] for key in ("event", "range", "outcome", "duration"))
            for event in self.telemetry.events
        ]


async def settle():
    for _ in range(20):
        await asyncio.sleep(0)


def test_many_callers_share_one_read_for_sixty_seconds_from_its_start():
    async def scenario():
        runtime = Runtime()
        callers = [asyncio.create_task(runtime.read()) for _ in range(20)]
        await settle()
        runtime.clock += 1.5
        runtime.gate.set()
        results = await asyncio.gather(*callers)
        assert runtime.reads == 2 and all(result == results[0] for result in results)
        assert results[0][2] == 59
        # The answer behind the figures is the one of the current period, also from a kept result.
        assert results[0][1] == answer(periods("24h", NOON)[0].params, (5, 2, 1))
        runtime.clock = 159.9
        assert await runtime.read() == (*results[0][:2], 1) and runtime.reads == 2
        runtime.clock = 160
        assert (await runtime.read())[2] == 60 and runtime.reads == 4
        assert runtime.events == [
            ("overview.kpis", "24h", "success", "1s_to_5s"),
            ("overview.kpis", "24h", "success", "under_1s"),
        ]

    asyncio.run(scenario())


def test_the_ranges_are_read_one_after_the_other():
    async def scenario():
        runtime = Runtime()
        callers = [asyncio.create_task(runtime.read(key)) for key in ("1h", "24h", "7d")]
        await settle()
        assert runtime.reads == 2
        runtime.gate.set()
        await asyncio.gather(*callers)
        assert (runtime.reads, runtime.most) == (6, 2)

    asyncio.run(scenario())


def test_a_failure_is_not_kept():
    async def scenario():
        runtime = Runtime()
        runtime.fail = True
        runtime.gate.set()
        with pytest.raises(KpisUnavailable):
            await runtime.read()
        runtime.fail = False
        assert (await runtime.read())[0]["conversations"]["value"] == "5"
        assert [event[2] for event in runtime.events] == ["failure", "success"]

    asyncio.run(scenario())


@pytest.mark.parametrize("refused", [1, 2], ids=["one period", "both periods"])
def test_records_off_drop_every_kept_range(refused):
    async def scenario():
        runtime = Runtime()
        runtime.gate.set()
        await runtime.read("1h")
        replies = [RecordsOff("records_off")] * refused + [RuntimeError()] * (2 - refused)
        with patch.object(runtime.reader, "_aggregates", AsyncMock(side_effect=replies)):
            with pytest.raises(KpisOff):
                await runtime.read("24h")
        runtime.fail = True
        with pytest.raises(KpisUnavailable) as failed:
            await runtime.read("1h")
        assert failed.type is KpisUnavailable
        assert [event[2] for event in runtime.events] == ["success", "failure", "failure"]

    asyncio.run(scenario())


def test_a_read_goes_on_when_the_caller_who_started_it_leaves():
    async def scenario():
        runtime = Runtime()
        first, second = (asyncio.create_task(runtime.read()) for _ in range(2))
        await settle()
        first.cancel()
        await settle()
        runtime.gate.set()
        assert (await second)[0]["conversations"]["value"] == "5"
        assert first.cancelled() and runtime.reads == 2

    asyncio.run(scenario())


@pytest.mark.parametrize("without", ["current", "earlier"])
def test_missing_waits_leave_the_other_figures(without):
    period, before = periods("24h", NOON)
    answers = {"current": answer(period.params, (5, 2, 1)), "earlier": answer(before.params)}
    for name, found in answers.items():
        if name != without:
            with_latency(found)
    found = figures("24h", NOON, answers["current"], answers["earlier"])
    assert found["latency"] is None
    assert (found["conversations"]["value"], found["resolved"]["value"]) == ("5", "50%")
    with_latency(answers[without])
    found = figures("24h", NOON, answers["current"], answers["earlier"])
    assert found["latency"] and found["latency"]["value"] == "1.9 s"


def test_a_period_without_conversations_has_no_waits():
    period, before = periods("24h", NOON)
    current = with_latency(answer(period.params), turns=0)
    found = figures("24h", NOON, current, with_latency(answer(before.params)))["latency"]
    assert found and found["explanation"] == "No voice calls in this period"


def test_a_session_revoked_while_waiting_receives_no_figures():
    async def scenario():
        runtime = Runtime()
        runtime.waits = True
        revoked = asyncio.create_task(runtime.read())
        allowed = asyncio.create_task(runtime.read(sid="other-session"))
        await settle()
        assert runtime.active == 2 and not revoked.done() and not allowed.done()

        runtime.refused_sessions.add("sid")
        runtime.gate.set()

        with pytest.raises(HTTPException) as refused:
            await revoked
        assert refused.value.status_code == 403
        found = (await allowed)[0]
        assert found["conversations"]["value"] == "5"
        assert found["latency"] and found["latency"]["value"] == "1.9 s"
        assert runtime.reads == 2

    asyncio.run(scenario())


def test_a_refused_user_or_range_reads_nothing_even_with_a_kept_result():
    async def scenario():
        runtime = Runtime()
        runtime.gate.set()
        await runtime.read()
        for key in ("30d", "", None, "24H"):
            with pytest.raises(ValueError, match="invalid_range"):
                await runtime.read(key)
        runtime.refused_sessions.add("sid")
        for key in ("24h", "1h", "30d"):
            with pytest.raises(HTTPException) as refused:
                await runtime.read(key)
            assert refused.value.status_code == 403
        assert runtime.reads == 2 and len(runtime.events) == 1

    asyncio.run(scenario())


def test_a_missing_record_client_is_unavailable_and_writes_no_event():
    async def scenario():
        runtime = Runtime()
        runtime.reader = OverviewKpis(
            authorize=runtime.authorize,
            aggregates=None,
            telemetry=runtime.telemetry,
            utc_now=lambda: NOON,
        )
        with pytest.raises(KpisUnavailable):
            await runtime.read()
        assert runtime.events == []

    asyncio.run(scenario())
