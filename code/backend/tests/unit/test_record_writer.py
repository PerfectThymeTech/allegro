"""Worker ordering, pacing, failure isolation and competing finalization."""

import asyncio
from time import monotonic, monotonic_ns

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Record
from caller_runtime.services.record_writer import RecordWriter
from tests.record_doubles import RecordStore
from tests.unit.test_record_model import START, handover

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def start(store, key="v", channel="voice"):
    return Record.start(
        id=key,
        channel=channel,
        at=store.clock.utc_now(),
        revision=START,
        entry_agent_id="welcome",
        idle_seconds=30,
    )


def worker(store, name="a"):
    now = store.clock.utc_now
    return RecordWriter(RecordRepository(container=store.replica(name), utc_now=now), utc_now=now)


@pytest.mark.parametrize("stale_first_read", [False, True])
async def test_lost_checkpoint_response_cannot_replay_evidence_on_a_later_turn(stale_first_read):
    store = RecordStore()
    replica = store.replica("a")
    repo = RecordRepository(container=replica, utc_now=store.clock.utc_now)
    async with RecordWriter(repo, utc_now=store.clock.utc_now) as a, worker(store, "b") as b:
        turn = a.begin(start(store, "chat", "text"), new=True)
        await a.flush()
        before = await replica.read_item("chat", "chat")
        write, read = replica.replace_item, replica.read_item
        lost = False

        async def lost_after_commit(*args, **kwargs):
            nonlocal lost
            await write(*args, **kwargs)
            store.clock.advance(1)
            b.begin(start(store, "chat", "text"), new=False).waiting()
            await b.flush()
            lost = True
            raise CosmosHttpResponseError(status_code=503)

        async def visibility(*args, **kwargs):
            nonlocal lost
            if lost and stale_first_read:
                lost = False
                return before
            return await read(*args, **kwargs)

        replica.replace_item, replica.read_item = lost_after_commit, visibility
        turn.tool("tool", "lookup", monotonic_ns(), "ok")
        turn.delta = turn.delta.add_handover(handover())
        store.clock.advance(10)
        a.tick()
        turn.waiting()
        await a.flush()
        row = store._container.records["chat"]
        assert row["toolCallCount"] == row["handoverCount"] == 1
        assert len(row["toolCalls"]) == len(row["handovers"]) == 1
        assert turn.discard and a.counts["dropped"] == 1
        assert len(store._versions["chat"]) == 4


async def test_no_io_per_event_coalesce_only_periodic_and_drain_finals():
    store = RecordStore()
    async with worker(store) as writer:
        voice = writer.begin(start(store), new=True)
        for _ in range(3):
            voice.interrupt()
        assert not store.attempts
        await writer.flush()
        store.clock.advance(9.99)
        writer.tick()
        await writer.flush()
        assert len(store.attempts) == 1
        store.clock.advance(0.01)
        writer.tick()
        store.clock.advance(10)
        voice.interrupt()
        writer.tick()
        await writer.flush()
        assert len(store.attempts) == 2
        assert store._container.records["v"]["interruptCount"] == 4
        voice.end("stopped")
        voice.interrupt()
        voice.end("lost_client")
        for i in range(3):
            writer.begin(start(store, "t", "text"), new=i == 0).waiting()
    assert [v.document["running"] for v in store._versions["t"]] == [True, False] * 3
    assert len(store._versions["v"]) == 3
    assert store._container.records["v"]["interruptCount"] == 4
    assert not writer.counts["dropped"]


async def test_later_community_answer_supersedes_timeout_even_after_truncation():
    store = RecordStore()
    async with worker(store) as writer:
        voice = writer.begin(start(store), new=True)
        for _ in range(256):
            voice.interrupt()
        voice.tool("tool", "lookup", monotonic_ns(), "timeout")
        voice.answered(community=True)
        voice.end("stopped")
    final = store._container.records["v"]
    assert final["truncated"] and not final["toolCalls"] and final["toolCallCount"] == 1
    assert final["outcome"] == "resolved"


@pytest.mark.parametrize("completion", ["waiting", "goodbye", "lost_client"])
async def test_reply_stops_checkpoints_but_not_completion_or_failure(completion):
    store = RecordStore()
    async with worker(store) as writer:
        turn = writer.begin(start(store, "chat", "text"), new=True)
        await writer.flush()
        store.clock.advance(9.9)
        turn.replied()
        reply_at = store.clock.utc_now().isoformat(timespec="microseconds").replace("+00:00", "Z")
        store.clock.advance(0.2)
        writer.tick()
        await writer.flush()
        if completion == "goodbye":
            turn.end("goodbye")
        else:
            turn.waiting("lost_client" if completion == "lost_client" else None)
    assert len(store._versions["chat"]) == 2
    row = store._container.records["chat"]
    if completion == "lost_client":
        assert row["failedTurns"] == [{"offsetMs": 10100, "code": "lost_client"}]
    else:
        assert row["lastReplyAt"] == reply_at
    if completion == "goodbye":
        assert row["endedAt"] == reply_at and row["lengthSeconds"] == 9.9


async def test_earliest_evidence_precedes_new_admissions_even_under_pressure():
    store = RecordStore()
    async with worker(store) as writer:
        writer.begin(start(store), new=True)
        await writer.flush()
        store.clock.advance(10)
        for i in range(12):
            writer.begin(start(store, f"n{i}"), new=True)
        writer.tick()
        await writer.flush()
        assert store.attempts[1].item == "v"
        store.clock.advance(19)
        await writer.sweep()
        assert store._container.records["v"]["status"] == "active"


async def test_capacity_prefers_final_and_observer_never_breaks_the_call(monkeypatch):
    store = RecordStore()
    monkeypatch.setattr("caller_runtime.services.record_writer.MAX_PENDING", 2)
    async with worker(store) as writer:
        voice = writer.begin(start(store), new=True)
        await writer.flush()
        store.clock.advance(10)
        writer.tick()
        writer.begin(start(store, "busy"), new=True)
        voice.end("stopped")
        await writer.flush()
        assert writer.counts["dropped"] == 1 and not writer.counts["periodic"]
        assert store._container.records["v"]["endReason"] == "stopped"
        invalid = writer.begin(start(store, "invalid"), new=True)
        invalid.handover(None)
        assert writer.counts["failed"] == 1


async def test_conditional_retry_does_not_restart_dispatch_timeout(monkeypatch):
    store = RecordStore()
    replica = store.replica("a")
    replica.failures.append(429)
    replica.commit_delay = 10
    now = store.clock.utc_now
    monkeypatch.setattr("caller_runtime.services.record_writer.WRITE_BUDGET", 0.25)
    async with RecordWriter(
        RecordRepository(container=replica, utc_now=now), utc_now=now
    ) as writer:
        writer.begin(start(store), new=True)
        await asyncio.wait_for(writer.flush(), 0.6)
        assert len(store.attempts) == 2 and not store._container.records
        assert writer.counts["dropped"] == writer.counts["failed"] == 1


async def test_pace_retries_and_recover_without_replaying_discarded_work():
    store = RecordStore()
    replica = store.replica("a")
    replica.failures.extend([503, 503])
    times = []
    original = replica._write

    async def observed(*args, **kwargs):
        times.append(monotonic())
        return await original(*args, **kwargs)

    replica._write = observed
    now = store.clock.utc_now
    async with RecordWriter(
        RecordRepository(container=replica, utc_now=now), utc_now=now
    ) as writer:
        writer.begin(start(store, "lost"), new=True)
        await writer.flush()
        assert writer.counts["dropped"] and writer.counts["retry"] == 1
        assert len(times) == 2
        store.clock.advance(5)
        for i in range(11):
            writer.begin(start(store, f"v{i}"), new=True)
        await writer.flush()
        assert "lost" not in store._container.records and len(store._container.records) == 11
        assert all(times[i + 10] - t >= 1 for i, t in enumerate(times[:-10]))


async def test_sweep_race_and_stale_checkpoint_cannot_revert_a_new_turn():
    store = RecordStore()
    async with worker(store) as a, worker(store, "b") as b:
        stale = a.begin(start(store, "t", "text"), new=True)
        await a.flush()
        store.clock.advance(30)
        await b.sweep()
        await b.flush()
        assert store._container.records["t"]["endReason"] == "runtime_restart"
        current = b.begin(start(store, "t", "text"), new=False)
        await b.flush()
        a.tick()
        await a.flush()
        assert store._container.records["t"]["reopenCount"] == 1
        current.waiting()
        await b.flush()
        stale.waiting(failure="lost_client")
        await a.flush()
        row = store._container.records["t"]
        assert not row["running"] and row["failedTurnCount"] == 1
        store.clock.advance(30)
        await asyncio.gather(a.sweep(), b.sweep())
        await asyncio.gather(a.flush(), b.flush())
        assert store._container.records["t"]["endReason"] == "idle"
        assert store._container.records["t"]["outcome"] != "error"
        assert len([v for v in store._versions["t"] if v.document.get("endReason") == "idle"]) == 1
