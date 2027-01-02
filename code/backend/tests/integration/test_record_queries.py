"""Read committed records across replicas before a sweep or physical TTL deletion."""

import json
import random
from datetime import timedelta

import pytest

from caller_runtime.adapters.record_repository import RecordRepository, RecordUnavailable
from caller_runtime.domain.conversation import TextOrder
from caller_runtime.domain.latency import Latency
from caller_runtime.domain.records import Facts, Handover, Record, Revision, ToolCall
from caller_runtime.domain.shared_history import Handover as Decision
from caller_runtime.services.record_aggregates import aggregates, percentiles
from caller_runtime.services.record_queries import InvalidQuery, Query, detail, page
from caller_runtime.services.record_writer import RecordWriter
from tests.record_doubles import RecordStore

pytestmark = pytest.mark.anyio
RANGE = {"from": "2026-12-01T00:00:00Z", "to": "2026-12-02T00:00:00Z"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def store():
    return RecordStore(deletion_delay=300)


def start(store, key, *, offset=0, origin="console_test", channel="voice"):
    return Record.start(
        id=key,
        channel=channel,
        at=store.clock.utc_now() + timedelta(seconds=offset),
        entry_agent_id="entry",
        revision=Revision(id="r1", number=1),
        origin=origin,
    )


def repository(store, name="reader"):
    return RecordRepository(
        container=store.replica(name), utc_now=store.clock.utc_now, test_ttl_seconds=90
    )


async def seed(store, *rows):
    writer = repository(store, "writer")
    for index, row in enumerate(rows):
        await writer.save(row, mutation_id=f"{index:032x}")


async def read(store, **params):
    return (await page(repository(store), Query.parse(RANGE | params), store.clock.utc_now)).data


def ids(result):
    return [row["id"] for row in result["items"]]


async def test_counts_project_no_event_rows_and_recheck_expiry(store):
    await seed(store, start(store, "a").add_tool(call("lookup")).add_interrupt(0))
    replica = store.replica("reader")
    original = replica.query_items
    columns = []

    async def delayed(query, **options):
        columns.append(query.partition(" FROM c ")[0])
        async for row in original(query, **options):
            yield row
            store.clock.advance(90)

    replica.query_items = delayed
    now = store.clock.utc_now
    with pytest.raises(RecordUnavailable):
        await aggregates(
            RecordRepository(container=replica, utc_now=now),
            Query.parse(RANGE | {"bucket": "hour"}, aggregate=True),
            now,
        )
    assert store.clock.monotonic() == 90
    assert len(columns) == 1 and "c.interruptCount" in columns[0]
    assert not any(key in columns[0] for key in ("toolCalls", "handovers", "interruptOffsetsMs"))


async def test_latency_totals_count_turns_over_many_conversations(store):
    rng = random.Random(350)
    rows, turns = [], []
    for index in range(60):
        hour, channel = index % 3, ("voice", "text")[index % 2]
        row = start(store, f"c{index}", offset=hour * 3600, channel=channel)
        if index % 5:  # The others are records from before timing existed.
            tool = f"tool{index % 4}"
            row = row.add_tool(call(tool))
            # Short and long conversations wait differently, so averaged percentiles are wrong.
            length = rng.choice((1, 2, 40))
            for _ in range(length):
                wait_ms = rng.randint(100, 2000) if length > 2 else rng.randint(5000, 60_000)
                estimated = rng.random() < 0.2
                kind = "audible" if channel == "voice" else "reply"
                row = row.add_latency(Latency.of(kind, wait_ms, estimated=estimated))
                turns.append((hour, kind, tool, wait_ms, estimated))
        rows.append(row)
    await seed(store, *rows)

    def check(latency, **only):
        for kind in ("audible", "reply"):
            found = [
                t
                for t in turns
                if t[1] == kind
                and only.get("hour", t[0]) == t[0]
                and only.get("tool", t[2]) == t[2]
            ]
            if not found:
                assert latency[kind] is None
                continue
            assert latency[kind] == {
                "turns": len(found),
                "estimated": sum(t[4] for t in found),
                **{
                    f"{p}Ms": pytest.approx(value, rel=0.1)
                    for p, value in percentiles(t[3] for t in found).items()
                },
            }

    async def totals(**filters):
        query = Query.parse(RANGE | {"bucket": "hour"} | filters, aggregate=True)
        now = store.clock.utc_now
        plain = (await aggregates(repository(store), query, now)).data
        assert "latency" not in str(plain)
        result = (await aggregates(repository(store), query, now, latency=True)).data
        assert result["totals"]["total"] == plain["totals"]["total"]
        return result

    result = await totals()
    assert result["totals"]["total"] == 60
    check(result["totals"]["latency"])
    for hour, bucket in enumerate(result["buckets"]):
        check(bucket["counts"]["latency"], hour=hour)
    assert result["buckets"][3]["counts"]["latency"] == {"audible": None, "reply": None}
    check((await totals(channel="voice", toolId="tool2"))["totals"]["latency"], tool="tool2")
    empty = (await totals(recordId="c0"))["totals"]
    assert (empty["total"], empty["latency"]) == (1, {"audible": None, "reply": None})


async def test_aggregates_use_effective_idle_outcome_and_retained_evidence(store):
    now = store.clock.utc_now
    text = start(store, "text", channel="text").add_tool(call("lookup")).wait(now(), Facts())
    params = RANGE | {"bucket": "day", "outcome": "caller_left"}
    reader = RecordRepository(container=store.replica("reader"), utc_now=now)
    await reader.save(text, mutation_id="a" * 32)
    for filters in ({}, {"toolId": "lookup"}):
        query = Query.parse(params | filters, aggregate=True)
        assert (await aggregates(reader, query, now)).data["totals"]["total"] == 0
    store.clock.advance(120)
    for filters in ({}, {"toolId": "lookup"}):
        query = Query.parse(params | filters, aggregate=True)
        result = (await aggregates(reader, query, now)).data
        assert result["totals"]["byOutcome"] == {"caller_left": 1}
        assert result["buckets"][0]["counts"] == result["totals"]


@pytest.mark.parametrize(
    "change",
    [
        {"startedAt": "2026-12-01T00:00:00Z"},
        {"activeSince": "2026-12-01T00:00:00.000000+00:00"},
        {"lastCheckpointAt": "2026-12-01T00:00:00.0000001Z"},
        {"endedAt": None},
        {"dueAt": "2026-12-01T00:00:31.000000Z"},
        {"facts": {"failed": False}},
        {"switchCount": False},
        {"channels": "voice"},
    ],
)
async def test_aggregate_rejects_a_noncanonical_late_projection(store, change):
    await seed(store, start(store, "b"), start(store, "a"))
    store._container.records["a"].update(change)
    query = Query.parse(RANGE | {"bucket": "hour"}, aggregate=True)
    with pytest.raises(RecordUnavailable):
        await aggregates(repository(store), query, store.clock.utc_now)


async def test_keyset_ties_exact_range_and_query_binding(store):
    await seed(
        store,
        start(store, "early", offset=-1),
        start(store, "late", offset=86400),
        start(store, "newer", offset=1, origin="production"),
        *(start(store, f"c{i:03}") for i in range(100)),
    )
    first = await read(store)
    assert ids(first) == ["newer", *(f"c{i:03}" for i in range(99, 0, -1))]
    token = first["continuationToken"]
    assert token and token == (await read(store))["continuationToken"]
    second = await read(store, continuationToken=token, pageSize="100")
    assert ids(second) == ["c000"] and second["continuationToken"] is None
    assert not first["potentiallyIncomplete"] and not second["potentiallyIncomplete"]
    for changed in ({"origin": "production"}, {"pageSize": "1"}, {"to": "2026-12-03T00:00:00Z"}):
        with pytest.raises(InvalidQuery):
            await read(store, continuationToken=token, **changed)
    with pytest.raises(InvalidQuery):
        await read(store, continuationToken=token[:-2])


async def test_effective_outcome_before_matching_and_expiry_before_deletion(store):
    now = store.clock.utc_now
    text = start(store, "text", channel="text").wait(now(), Facts())
    await seed(store, text, start(store, "voice", origin="production"))
    assert not ids(await read(store, outcome="error"))
    store.clock.advance(30)
    assert ids(await read(store, outcome="error")) == ["voice"]
    assert (await detail(repository(store), "voice", now)).data["endReason"] == "runtime_restart"
    assert (await detail(repository(store), "text", now)).data["status"] == "active"
    store.clock.advance(60)
    assert "text" in store._container.records
    assert await detail(repository(store), "text", now) is None
    assert ids(await read(store)) == ["voice"]
    assert len(store.attempts) == 2


def move(agent, community, result="applied"):
    return Handover(
        fromAgentId="entry",
        toAgentId=agent,
        communityId=community,
        path="routing",
        result=result,
        offsetMs=0,
    )


def call(tool):
    return ToolCall(toolId=tool, actionName="check", outcome="ok", offsetMs=0, durationMs=1)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("truncated", [False, True])
@pytest.mark.parametrize("tracked", [False, True], ids=["legacy", "ordered"])
async def test_first_community_on_skewed_replicas(store, reverse, truncated, tracked):
    now = store.clock.utc_now
    async with (
        RecordWriter(repository(store, "fast"), utc_now=now) as fast,
        RecordWriter(repository(store, "slow"), utc_now=now) as slow,
    ):
        opening = fast.begin(start(store, "chat", channel="text"), new=True)
        if truncated:
            for _ in range(256):
                opening.delta = opening.delta.add_tool(call("lookup"))
        opening.waiting()
        await fast.flush()
        store.clock.advance(10)

        async def visit(writer, order, community, offset):
            turn = writer.begin(
                start(store, "chat", channel="text", offset=offset),
                new=False,
                order=TextOrder(key="chat", nonce=f"{order:032x}", predecessors=())
                if tracked
                else None,
            )
            turn.delta = turn.delta.add_handover(move("desk", community))
            turn.waiting()
            await writer.flush()

        visits = [(fast, 1, "billing", 0), (slow, 2, "sales", -1)]
        for visit_args in reversed(visits) if reverse else visits:
            await visit(*visit_args)

    expected = "billing" if tracked else "sales"
    row = (await repository(store).load("chat")).record
    assert row.first_community_id == expected
    assert row.first_community_offset_ms == (10_000 if tracked else 9_000)
    assert row.truncated is truncated and len(row.handovers) == (0 if truncated else 2)
    result = (await read(store))["items"][0]
    assert result["firstCommunityId"] == expected and "firstCommunityOrder" not in result
    query = Query.parse(RANGE | {"bucket": "hour"}, aggregate=True)
    counts = (await aggregates(repository(store), query, now)).data
    assert counts["totals"]["byFirstCommunity"] == {expected: 1}
    assert counts["buckets"][0]["counts"]["byFirstCommunity"] == {expected: 1}


async def test_pending_routing_target_is_not_a_community_visit(store):
    repo = repository(store)
    now = store.clock.utc_now
    query = Query.parse(RANGE | {"bucket": "day", "communityId": "billing"}, aggregate=True)
    async with RecordWriter(repo, utc_now=now) as writer:
        turn = writer.begin(start(store, "chat"), new=True)
        for entered, source, destination, role in (
            (False, "entry", "routing", "routing"),
            (True, "routing", "desk", "ordinary"),
        ):
            turn.handover(
                Decision(
                    sourceAgentId=source,
                    sourceRole="routing" if entered else "ordinary",
                    destinationAgentId=destination,
                    destinationRole=role,
                    targetCommunityId="billing",
                    path="routing",
                    reason="applied",
                    outcome="applied",
                )
            )
            store.clock.advance(10)
            writer.tick()
            await writer.flush()
            record = (await read(store))["items"][0]
            assert record["firstCommunityId"] == ("billing" if entered else None)
            assert record["handovers"][-1]["communityId"] == record["firstCommunityId"]
            assert ids(await read(store, communityId="billing")) == (["chat"] if entered else [])
            totals = (await aggregates(repo, query, now)).data["totals"]
            assert totals["total"] == int(entered)
            assert totals["byFirstCommunity"] == ({"billing": 1} if entered else {})


async def test_retained_matches_exclude_refusals_and_combine_with_and(store):
    row = start(store, "first").add_handover(move("desk", "billing"))
    row = row.add_handover(move("second", "support")).add_handover(
        move("no", "other", "refused_graph")
    )
    await seed(store, row.add_tool(call("lookup")), start(store, "last"))
    for filters in (
        {"agentId": "no"},
        {"communityId": "other"},
        {"recordId": "last", "agentId": "desk"},
        {"toolId": "other"},
        {"channel": "text"},
        {"revisionId": "r2"},
    ):
        result = await read(store, **filters)
        assert not ids(result) and not result["potentiallyIncomplete"]
    for agent in ("entry", "desk", "second"):
        assert ids(await read(store, agentId=agent, communityId="billing", toolId="lookup")) == [
            "first"
        ]


async def test_omissions_are_range_wide_but_respect_non_lossy_filters(store):
    row = start(store, "z")
    for _ in range(256):
        row = row.add_interrupt(0)
    row = row.add_tool(call("lost")).add_handover(move("a", "latched"))
    row = row.add_handover(move("lost", "lost")).add_handover(move("b", "current"))
    for n in range(2, 10):
        row = row.use_revision(Revision(id=f"r{n}", number=n))
    await seed(
        store,
        row,
        *(
            start(store, key, origin="production").add_tool(call("kept"))
            for key in ("a", "b", "zz")
        ),
    )
    for filters in (
        {"agentId": "lost"},
        {"communityId": "lost"},
        {"toolId": "lost"},
        {"revisionId": "r2"},
    ):
        result = await read(store, **filters)
        assert not ids(result) and result["potentiallyIncomplete"]
    for filters in (
        {"agentId": "b"},
        {"communityId": "latched"},
        {"communityId": "current"},
        {"revisionId": "r9"},
        {"revisionId": "r1"},
    ):
        result = await read(store, recordId="z", **filters)
        assert ids(result) == ["z"] and not result["potentiallyIncomplete"]
    first = await read(store, toolId="kept", pageSize="1")
    assert first["potentiallyIncomplete"] and ids(first) == ["zz"]
    for key in ("b", "a"):
        first = await read(
            store, toolId="kept", pageSize="1", continuationToken=first["continuationToken"]
        )
        assert first["potentiallyIncomplete"] and ids(first) == [key]
    for filters in (
        {"channel": "text"},
        {"origin": "production"},
        {"recordId": "b"},
        {"outcome": "error"},
    ):
        assert not (await read(store, toolId="lost", **filters))["potentiallyIncomplete"]
    assert not (await read(store))["potentiallyIncomplete"]
    store.clock.advance(90)
    assert not (await read(store, toolId="lost"))["potentiallyIncomplete"]


async def test_bad_late_row_fails_the_entire_page(store):
    await seed(store, start(store, "b"), start(store, "a"))
    store._container.records["a"]["unexpected"] = "private"
    with pytest.raises(RecordUnavailable):
        await read(store)


async def test_filter_values_are_parameters_and_expiry_is_checked_before_release(store):
    await seed(store, start(store, "a").add_tool(call("privateId")))
    replica = store.replica("reader")
    original = replica.query_items
    queries = []

    async def delayed(query, *, parameters, **options):
        queries.append((query, parameters))
        async for row in original(query, parameters=parameters, **options):
            yield row
            store.clock.advance(90)

    replica.query_items = delayed
    now = store.clock.utc_now
    with pytest.raises(RecordUnavailable):
        await page(
            RecordRepository(container=replica, utc_now=now),
            Query.parse(RANGE | {"toolId": "privateId"}),
            now,
        )
    assert store.clock.monotonic() == 90
    assert all("privateId" not in sql for sql, _ in queries)
    assert {"name": "@toolId", "value": "privateId"} in queries[-1][1]


async def test_the_link_is_read_only_in_the_detail_and_only_when_asked_for(store):
    now = store.clock.utc_now
    linked = start(store, "linked").model_copy(update={"linked_id": "text-1"})
    await seed(store, linked, start(store, "plain"))
    plain = (await detail(repository(store), "linked", now)).data
    assert "linkedId" not in plain
    asked = (await detail(repository(store), "linked", now, linked=True)).data
    assert asked == plain | {"linkedId": "text-1"}
    # An entry from before the field, or without a switch, reads as before.
    assert "linkedId" not in store._container.records["plain"]
    before = (await detail(repository(store), "plain", now)).data
    assert (await detail(repository(store), "plain", now, linked=True)).data == before
    assert "linkedId" not in json.dumps(await read(store))
