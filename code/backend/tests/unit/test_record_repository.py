"""Record persistence is conditional, bounded and independent of text history."""

import asyncio
from datetime import timedelta

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from caller_runtime.adapters.record_repository import (
    RecordConflict,
    RecordExpired,
    RecordRepository,
    RecordUnavailable,
)
from caller_runtime.domain.latency import Latency
from caller_runtime.domain.records import Record, Revision
from caller_runtime.domain.summary import Summary
from tests.record_doubles import RecordStore

pytestmark = pytest.mark.anyio
FIRST, NEXT, STALE = "a" * 32, "b" * 32, "c" * 32


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def store():
    return RecordStore(deletion_delay=30)


def repository(store, name="a"):
    return RecordRepository(
        container=store.replica(name),
        utc_now=store.clock.utc_now,
        production_ttl_seconds=90,
        test_ttl_seconds=30,
    )


def initial(store, origin="console_test", key="c1"):
    return Record.start(
        id=key,
        channel="text",
        at=store.clock.utc_now(),
        entry_agent_id="welcome",
        revision=Revision(id="r1", number=1),
        origin=origin,
    )


async def test_goodbye_replay_is_idempotent_and_cannot_refresh_expiry(store):
    repo = repository(store)
    row = initial(store)
    final = row.finish(row.started_at, "goodbye", row.facts)
    committed = await repo.save(final, mutation_id=FIRST)
    store.clock.advance(1)
    assert await repo.save(final, previous=committed, mutation_id=FIRST) == committed
    with pytest.raises(RecordConflict):
        await repo.save(final, previous=committed, mutation_id=NEXT)
    assert len(store.attempts) == 1
    assert await repo.load(row.id) == committed


@pytest.mark.parametrize("reason", ["goodbye", "stopped"])
async def test_an_ended_record_accepts_a_new_summary_and_keeps_its_expiry(store, reason):
    repo = repository(store)
    row = initial(store)
    ended = await repo.save(row.finish(row.started_at, reason, row.facts), mutation_id=FIRST)
    store.clock.advance(5.5)
    summary = Summary(reason="Late invoice", result="Sent again.", mood="good")
    summed = ended.record.model_copy(update={"summary": summary})
    stored = await repo.save(summed, previous=ended, mutation_id=NEXT)
    assert await repo.load(row.id) == stored
    assert stored.record.summary == summary and stored.expires_at == ended.expires_at
    # Another writer still holds the version from before the summary.
    with pytest.raises(RecordConflict):
        await repo.save(summed, previous=ended, mutation_id=STALE)
    assert await repo.load(row.id) == stored
    store.clock.advance(24.5)
    with pytest.raises(RecordExpired):
        await repo.load(row.id)


async def test_a_summary_after_the_waiting_time_keeps_the_expiry_until_the_last_second(store):
    repo = repository(store)
    row = initial(store)
    waiting = await repo.save(row.wait(row.started_at, row.facts), mutation_id=FIRST)
    store.clock.advance(29.9)
    idle = waiting.record.effective(row.started_at + timedelta(days=1))
    assert idle.end_reason == "idle"
    summary = Summary(reason="Late invoice", result="Sent again.", mood="good")
    stored = await repo.save(
        idle.model_copy(update={"summary": summary}), previous=waiting, mutation_id=NEXT
    )
    assert stored.expires_at == waiting.expires_at


async def test_a_goodbye_record_accepts_nothing_but_a_new_summary(store):
    repo = repository(store)
    row = initial(store)
    ended = await repo.save(row.finish(row.started_at, "goodbye", row.facts), mutation_id=FIRST)
    summary = Summary(reason="Late invoice", result="Sent again.", mood="good")
    summed = ended.record.model_copy(update={"summary": summary})
    with pytest.raises(RecordConflict):
        await repo.save(summed.add_reopen(1), previous=ended, mutation_id=NEXT)
    stored = await repo.save(summed, previous=ended, mutation_id=NEXT)
    for changed in (summed, ended.record, summed.add_reopen(1)):
        with pytest.raises(RecordConflict):
            await repo.save(changed, previous=stored, mutation_id=STALE)
    assert await repo.load(row.id) == stored


@pytest.mark.parametrize(("origin", "ttl"), [("console_test", 30), ("production", 90)])
async def test_conditional_create_and_expiry_before_cosmos_cleanup(store, origin, ttl):
    repo = repository(store)
    record = initial(store, origin)
    assert await repo.load(record.id) is None
    created = await repo.save(record, mutation_id=FIRST)
    assert await repository(store, "b").load(record.id) == created
    raw = await store.replica("a").read_item("c1", "c1")
    assert raw["ttl"] == ttl and raw["kind"] == "record"
    assert raw["startedAt"] < "2026-12-01T00:00:00.000001Z"
    with pytest.raises(RecordConflict):
        await repo.save(record, mutation_id=NEXT)
    store.clock.advance(ttl)
    with pytest.raises(RecordExpired):
        await repo.load("c1")
    with pytest.raises(RecordExpired):
        await repo.save(record, previous=created, mutation_id=NEXT)
    assert len(store.attempts) == 2


async def test_stale_sweep_cannot_replace_a_resume_and_reopen_refreshes_ttl(store):
    first, second = repository(store), repository(store, "b")
    created = await first.save(initial(store), mutation_id=FIRST)
    stale = await second.load("c1")
    store.clock.advance(29)
    resumed = await first.save(created.record.add_reopen(29000), previous=created, mutation_id=NEXT)
    with pytest.raises(RecordConflict):
        await second.save(stale.record, previous=stale, mutation_id=STALE)
    store.clock.advance(1)
    assert await second.load("c1") == resumed
    assert resumed.record.reopen_count == 1 and resumed.etag != created.etag
    assert resumed.expires_at == created.expires_at + timedelta(seconds=29)


@pytest.mark.parametrize("operation", ["create_item", "replace_item"])
async def test_lost_response_recovers_the_committed_mutation_without_replaying(store, operation):
    container = store.replica("a")
    repo = RecordRepository(container=container, utc_now=store.clock.utc_now)
    previous = None
    record = initial(store)
    if operation == "replace_item":
        previous = await repo.save(record, mutation_id=FIRST)
        record = record.add_reopen(1)
    write = getattr(container, operation)

    async def lost_response(*args, **kwargs):
        await write(*args, **kwargs)
        raise CosmosHttpResponseError(status_code=503, message="private-store-details")

    setattr(container, operation, lost_response)
    recovered = await repo.save(record, previous=previous, mutation_id=NEXT)
    assert recovered.record == record
    assert recovered == await repo.load("c1")
    assert len(store.attempts) == (2 if previous else 1)


async def test_throttling_has_one_retry_and_one_dispatch_deadline(store):
    container = store.replica("a")
    repo = RecordRepository(container=container, utc_now=store.clock.utc_now)
    container.failures.extend([429, 429])
    with pytest.raises(RecordUnavailable):
        await repo.save(initial(store), mutation_id=FIRST)
    assert len(store.attempts) == 2
    container.commit_delay = 5
    with pytest.raises(RecordUnavailable):
        await repo.save(
            initial(store), mutation_id=NEXT, deadline=asyncio.get_running_loop().time() + 0.1
        )
    assert len(store.attempts) == 3
    assert await repo.load("c1") is None


async def test_retry_after_cannot_extend_the_budget(store):
    container = store.replica("a")
    repo = RecordRepository(container=container, utc_now=store.clock.utc_now)
    attempts = []

    async def throttle(**kwargs):
        attempts.append(kwargs)
        error = CosmosHttpResponseError(status_code=429)
        error.headers["x-ms-retry-after-ms"] = "5000"
        raise error

    container.create_item = throttle
    with pytest.raises(RecordUnavailable):
        await repo.save(initial(store), mutation_id=FIRST)
    assert len(attempts) == 1


async def test_each_retry_is_paced_and_checks_expiry_after_waiting(store):
    container = store.replica("a")
    created = await repository(store).save(initial(store), mutation_id=FIRST)
    container.failures.append(429)
    permits = []

    async def pace():
        permits.append(store.clock.utc_now())
        store.clock.advance(15)

    repo = RecordRepository(container=container, utc_now=store.clock.utc_now, before_attempt=pace)
    with pytest.raises(RecordExpired):
        await repo.save(created.record.add_reopen(1), previous=created, mutation_id=NEXT)
    assert len(permits) == 2
    assert len(store.attempts) == 2


async def test_retry_cannot_change_identity_or_replay_a_committed_snapshot(store):
    repo = repository(store)
    created = await repo.save(initial(store), mutation_id=FIRST)
    assert await repo.save(created.record, previous=created, mutation_id=FIRST) == created
    with pytest.raises(RecordConflict):
        await repo.save(initial(store, "production"), previous=created, mutation_id=NEXT)
    with pytest.raises(RecordConflict):
        await repo.save(created.record.add_reopen(10), previous=created, mutation_id=FIRST)
    assert len(store.attempts) == 1


@pytest.mark.parametrize(
    "invalid",
    [
        {"id": "other"},
        {"ttl": -1},
        {"_ts": False},
        {"_etag": "bad"},
        {"kind": "model"},
        {"transcript": "private-store-details"},
        {"interruptCount": -1},
        {"schemaVersion": "2.0.0"},
        {"mutationId": "private-store-details"},
        {"toolCalls": [{"arguments": "private-store-details"}]},
    ],
)
async def test_malformed_storage_is_not_a_miss_or_a_diagnostic(store, invalid):
    container = store.replica("a")
    repo = RecordRepository(container=container, utc_now=store.clock.utc_now)
    await repo.save(initial(store), mutation_id=FIRST)
    read = container.read_item

    async def corrupt_response(**kwargs):
        return await read(**kwargs) | invalid

    container.read_item = corrupt_response
    with pytest.raises(RecordUnavailable) as error:
        await repo.load("c1")
    assert "private-store-details" not in str(error.value)


async def test_a_record_stored_with_a_longer_time_than_allowed_now_stays_readable(store):
    longer = RecordRepository(
        container=store.replica("a"), utc_now=store.clock.utc_now, test_ttl_seconds=2_592_001
    )
    created = await longer.save(initial(store), mutation_id=FIRST)
    assert await repository(store, "b").load("c1") == created


@pytest.mark.parametrize("reserved", ["model:text", "model:voice"])
async def test_model_ids_are_not_record_ids(store, reserved):
    with pytest.raises(ValueError):
        await repository(store).load(reserved)
    assert not store._container.calls


async def rows(repo, store, *, summary):
    return [
        row
        async for row, _ in repo.candidates(
            start="2026-01-01T00:00:00.000000Z",
            end="2027-01-01T00:00:00.000000Z",
            at=store.clock.utc_now(),
            filters={},
            summary=summary,
        )
    ]


@pytest.mark.parametrize("summary", [True, False])
async def test_other_work_gets_a_turn_after_at_most_ten_records(store, summary):
    repo = repository(store)
    for number in range(35):
        await repo.save(initial(store, key=f"c{number}"), mutation_id=FIRST)
    reading = asyncio.create_task(rows(repo, store, summary=summary))
    # Every record checks the time; a space is a turn of other work.
    steps, now = [], repo._utc_now
    repo._utc_now = lambda: steps.append("r") or now()
    while not reading.done():
        await asyncio.sleep(0)
        steps.append(" ")
    assert len(await reading) == 35 == steps.count("r")
    assert max(map(len, "".join(steps).split())) <= 10


async def test_timing_is_read_back_and_an_old_document_keeps_its_exact_form(store):
    repo = repository(store)
    old = await repo.save(initial(store), mutation_id=FIRST)
    raw = await store.replica("a").read_item("c1", "c1")
    assert "latency" not in raw
    assert [row.latency for row in await rows(repo, store, summary=True)] == [None]
    timing = Latency.of("reply", 700, estimated=True).plus(
        Latency.of("audible", 90, estimated=False)
    )
    timed = await repo.save(old.record.add_latency(timing), previous=old, mutation_id=NEXT)
    assert await repo.load("c1") == timed
    for summary in (True, False):
        assert [row.latency for row in await rows(repo, store, summary=summary)] == [timing]


@pytest.mark.parametrize(
    "change",
    [
        lambda timing: timing.update(steps=2),
        lambda timing: timing.pop("reply"),
        lambda timing: timing.update(reply=None),
        lambda timing: timing.update(reply=[1]),
        lambda timing: timing["reply"].pop("counts"),
        lambda timing: timing["reply"].update(counts="1" * 38),
        lambda timing: timing["reply"]["counts"].append(1),
        lambda timing: timing["reply"].update(estimated=5),
    ],
)
async def test_invalid_timing_makes_the_read_fail(store, change):
    repo = repository(store)
    timing = Latency.of("reply", 700, estimated=False)
    await repo.save(initial(store).add_latency(timing), mutation_id=FIRST)
    change(store._versions["c1"][-1].document["latency"])
    with pytest.raises(RecordUnavailable):
        await repo.load("c1")
    for summary in (True, False):
        with pytest.raises(RecordUnavailable):
            await rows(repo, store, summary=summary)
