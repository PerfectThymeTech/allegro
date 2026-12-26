"""Live is a complete projection of committed positions, not a page of record detail."""

import asyncio
from uuid import uuid4

import pytest

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Facts, Record
from tests.contract.test_record_reads import (
    AUTH,
    BASE,
    RANGE,
    check_error,
)
from tests.contract.test_record_reads import admission_case as admission_case
from tests.contract.test_record_reads import authority_store as authority_store
from tests.contract.test_record_reads import endpoint as endpoint
from tests.contract.test_record_reads import reviewed_runtime_options as reviewed_runtime_options
from tests.contract.test_record_reads import signed_test_permit as signed_test_permit
from tests.contract.test_record_schema import contract as contract
from tests.contract.test_record_schema import response_validator
from tests.unit.test_record_writer import start

LIVE = BASE + "/live"


def read(client):
    response = client.get(LIVE, headers=AUTH)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    return response.json()


def test_live_has_no_query_parameters_and_requires_the_workload(endpoint):
    client, _, factory = endpoint
    for headers in ({}, {"Authorization": "Bearer " + "other-role"}):
        check_error(client.get(LIVE + "?origin=production", headers=headers), 401, "unauthorized")
    check_error(client.get("http://runtime.fixture.example" + LIVE, headers=AUTH), 403, "forbidden")
    check_error(client.get(LIVE, params=RANGE, headers=AUTH), 400, "invalid_request")
    factory.assert_not_awaited()
    assert read(client) == []


def test_all_pages_and_origins_without_event_or_identity_fields(endpoint, contract):
    client, store, factory = endpoint
    replica = factory.return_value
    repo = RecordRepository(container=replica, utc_now=store.clock.utc_now)

    async def seed():
        for i in range(105):
            record = start(store, f"call{i}").model_copy(
                update={
                    "origin": ("production", "console_test", "quality_run", "simulated_caller")[
                        i % 4
                    ]
                }
            )
            await repo.save(record, mutation_id=uuid4().hex)

    asyncio.run(seed())
    query_items = replica.query_items
    queries = []

    async def observed(query, **kwargs):
        queries.append(query)
        async for row in query_items(query, **kwargs):
            yield row

    replica.query_items = observed
    store.clock.advance(1.25)
    rows = read(client)
    response_validator(contract, "/live").validate(rows)
    assert len(rows) == 105 and {r["id"] for r in rows} == {f"call{i}" for i in range(105)}
    assert all(r["elapsedSeconds"] == 1.25 and r["currentCommunityId"] is None for r in rows)
    assert queries and all(
        "c.status = 'active'" in q and "c.toolCalls" not in q and "VALUE c" not in q
        for q in queries
    )


@pytest.mark.parametrize("failure", [None, "lost_client"])
def test_short_turn_commits_waiting_idle_and_reopen_across_replicas(endpoint, failure):
    client, store, _ = endpoint
    clock = store.clock
    replica = store.replica("writer")
    replica.propagation_delay = 0.25
    repo = RecordRepository(container=replica, utc_now=clock.utc_now)
    record = Record.start(
        id="chat",
        channel="text",
        at=clock.utc_now(),
        revision=start(store).revision,
        entry_agent_id="welcome",
        idle_seconds=60,
    )
    initial = asyncio.run(repo.save(record, mutation_id=uuid4().hex))
    assert read(client) == []
    clock.advance(0.25)
    [running] = read(client)
    assert running["currentAgentId"] == "welcome"
    clock.advance(1.75)
    waiting = record.wait(clock.utc_now(), Facts(), failure=failure).model_copy(
        update={"current_agent_id": "desk", "current_community_id": "billing"}
    )
    saved = asyncio.run(repo.save(waiting, previous=initial, mutation_id=uuid4().hex))
    assert read(client)[0]["currentAgentId"] == "welcome"
    clock.advance(0.25)
    [position] = read(client)
    assert position == running | {
        "currentAgentId": "desk",
        "currentCommunityId": "billing",
        "elapsedSeconds": 2.25,
    }
    clock.advance(29.75)
    assert read(client) == [position | {"elapsedSeconds": 32}]
    clock.advance(30)
    assert read(client) == []
    assert client.get(BASE + "/chat", headers=AUTH).json()["endReason"] == "idle"
    clock.advance(38)
    reopened = waiting.resume(clock.utc_now(), record.revision, 60)
    asyncio.run(repo.save(reopened, previous=saved, mutation_id=uuid4().hex))
    assert read(client) == []
    clock.advance(1)
    assert read(client) == [position | {"elapsedSeconds": 3}]


def test_restart_reopen_has_no_start_time_cutoff_and_goodbye_is_terminal(endpoint):
    client, store, factory = endpoint
    clock = store.clock
    repo = RecordRepository(container=factory.return_value, utc_now=clock.utc_now)
    record = start(store, "old", "text").model_copy(update={"origin": "production"})
    saved = asyncio.run(repo.save(record, mutation_id=uuid4().hex))
    [initial] = read(client)
    clock.advance(32 * 86400)
    assert read(client) == []
    resumed = record.resume(clock.utc_now(), record.revision, 60)
    saved = asyncio.run(repo.save(resumed, previous=saved, mutation_id=uuid4().hex))
    assert read(client) == [initial]
    clock.advance(2)
    ended = resumed.finish(clock.utc_now(), "goodbye", Facts())
    asyncio.run(repo.save(ended, previous=saved, mutation_id=uuid4().hex))
    assert read(client) == []


def test_exact_restart_boundary_matches_detail_and_aggregates_without_sweep(endpoint):
    client, store, factory = endpoint
    repo = RecordRepository(container=factory.return_value, utc_now=store.clock.utc_now)
    for channel in ("voice", "text"):
        asyncio.run(repo.save(start(store, channel, channel), mutation_id=uuid4().hex))
    store.clock.advance(29.999)
    assert {r["id"] for r in read(client)} == {"voice", "text"}
    store.clock.advance(0.001)
    assert read(client) == []
    for channel in ("voice", "text"):
        assert (
            client.get(BASE + "/" + channel, headers=AUTH).json()["endReason"] == "runtime_restart"
        )
    totals = client.get(BASE + "/aggregates", params=RANGE | {"bucket": "day"}, headers=AUTH)
    assert totals.json()["totals"]["byOutcome"]["error"] == 2
    assert all(len(versions) == 1 for versions in store._versions.values())


@pytest.mark.parametrize("fault", ["expiry", "store", "size"])
def test_no_partial_live_data_after_expiry_failure_or_overflow(endpoint, monkeypatch, fault):
    client, store, factory = endpoint
    replica = factory.return_value
    repo = RecordRepository(container=replica, utc_now=store.clock.utc_now, test_ttl_seconds=1)
    asyncio.run(repo.save(start(store), mutation_id=uuid4().hex))
    query_items = replica.query_items

    async def interrupted(*args, **kwargs):
        async for row in query_items(*args, **kwargs):
            yield row
        if fault == "store":
            raise RuntimeError("sentinel-private")
        if fault == "expiry":
            store.clock.advance(1)

    replica.query_items = interrupted
    if fault == "size":
        monkeypatch.setattr("caller_runtime.api.records.MAX_BYTES", 24)
    check_error(client.get(LIVE, headers=AUTH), 503, "records_unavailable")
    if fault == "expiry":
        assert read(client) == []
