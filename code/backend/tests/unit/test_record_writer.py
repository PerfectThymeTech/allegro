"""Worker ordering, pacing, failure isolation and competing finalization."""

import asyncio
from time import monotonic, monotonic_ns

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Record
from caller_runtime.observability import Telemetry
from caller_runtime.services.record_writer import RecordWriter
from tests.record_doubles import RecordStore
from tests.unit.test_metrics import measured as measured
from tests.unit.test_metrics import points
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


async def test_queued_snapshots_keep_their_own_answer_and_work_facts():
    store = RecordStore()
    async with worker(store) as writer:
        turn = writer.begin(start(store), new=True)
        turn.answered(community=True)
        turn.answered(community=False)
        turn.facts(working=True)
        store.clock.advance(10)
        writer.tick()
        turn.facts(working=False)
        turn.answered(community=True)
        turn.end("time_limit")

    opened, busy, ended = [version.document for version in store._versions["v"]]
    assert not opened["facts"]["community_answer"] and not opened["facts"]["working"]
    assert busy["facts"]["working"] and busy["facts"]["community_answer"]
    assert not busy["facts"]["last_answer"]
    assert not ended["facts"]["working"] and ended["outcome"] == "resolved"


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


@pytest.mark.parametrize("sweep_first", [False, True])
@pytest.mark.parametrize("stamp", [29, 30, 31])
@pytest.mark.parametrize("kind", ["periodic", "waiting", "lost_client", "final"])
async def test_restart_deadline_uses_snapshot_time_in_either_sweep_order(
    sweep_first, stamp, kind, monkeypatch, measured
):
    store = RecordStore()
    now = store.clock.utc_now
    origin = now()
    channel = "text" if kind in ("waiting", "lost_client") else "voice"
    repo = RecordRepository(container=store.replica("a"), utc_now=now)
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)

    def metric_counts():
        return {p.attributes["result"]: p.value for p in points(reader)["caller.records"]}

    async with (
        RecordWriter(repo, utc_now=now, telemetry=telemetry) as writer,
        worker(store, "b") as sweeper,
    ):
        turn = writer.begin(start(store, "chat", channel), new=True)
        await writer.flush()
        # No checkpoint has committed since admission. Queue evidence without yielding
        # and deliver it at +31, either before or after the competing replica's sweep.
        pending = []
        store.clock.advance(stamp)
        turn.position("desk", "billing")
        with monkeypatch.context() as patch:
            patch.setattr(writer, "enqueue", pending.append)
            if kind == "final":
                turn.end("stopped")
            elif kind == "lost_client":
                turn.waiting("lost_client")
            else:
                turn.submit(kind)
        (job,) = pending
        store.clock.advance(31 - stamp)
        if sweep_first:
            await sweeper.sweep()
            await sweeper.flush()
        writer.enqueue(job)
        await writer.flush()
        if not sweep_first:
            await sweeper.sweep()
            await sweeper.flush()
        row = (await repo.load("chat")).record
        if stamp >= 30:
            assert turn.discard and turn not in writer.active
            turn.end("stopped")
            await writer.flush()
            assert metric_counts() == {"written": 1, "dropped": 1}
            assert [e["reason_code"] for e in telemetry.events].count("dropped") == 1
            assert row.end_reason == "runtime_restart" and row.outcome == "error"
            assert row.last_checkpoint_at == row.ended_at == origin
            assert not row.failed_turns and not row.failed_turn_count
            assert row.current_agent_id == "welcome" and len(store._versions["chat"]) == 2
        else:
            writer.enqueue(job)
            await writer.flush()
            assert metric_counts() == {"written": 2}
            assert row.current_agent_id == "desk"
            if kind == "periodic":
                assert row.running and row.last_checkpoint_at == job.at
            elif kind in ("waiting", "lost_client"):
                assert not row.running and row.status == "active" and row.last_reply_at == job.at
                assert row.failed_turn_count == int(kind == "lost_client")
            else:
                assert row.end_reason == "stopped" and row.ended_at == job.at
    telemetry.close()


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
        stale.answered(community=True)
        stale.waiting(failure="lost_client")
        await a.flush()
        row = store._container.records["t"]
        assert not row["running"] and row["failedTurnCount"] == 0
        assert not row["failedTurns"] and stale.nonce not in row["recent"]
        assert a.counts["dropped"] == 1 and stale.discard
        assert not row["facts"]["community_answer"] and row["reopenOffsetsMs"] == [30_000]
        store.clock.advance(30)
        await asyncio.gather(a.sweep(), b.sweep())
        await asyncio.gather(a.flush(), b.flush())
        assert store._container.records["t"]["endReason"] == "idle"
        assert store._container.records["t"]["outcome"] != "error"
        assert len([v for v in store._versions["t"] if v.document.get("endReason") == "idle"]) == 1


def waits(row):
    """Counted and estimated turns for each kind in a stored record."""
    kinds = row.get("latency", {"steps": 1})
    assert kinds["steps"] == 1
    return {k: (sum(v["counts"]), v["estimated"]) for k, v in kinds.items() if k != "steps"}


async def test_latency_of_voice_and_text_travels_with_the_existing_writes():
    store = RecordStore()
    async with worker(store) as writer:
        voice = writer.begin(start(store, "chat"), new=True)
        await writer.flush()
        assert "latency" not in store._container.records["chat"]
        voice.timed("audible", 800, estimated=True)
        voice.timed("audible", 900, estimated=False)
        assert len(store.attempts) == 1
        store.clock.advance(10)
        writer.tick()
        await writer.flush()
        assert waits(store._container.records["chat"]) == {"audible": (2, 1)}
        voice.timed("audible", 1000, estimated=False)
        voice.waiting()
        voice.timed("audible", 1000, estimated=False)  # After the end of the turn.
        await writer.flush()
        store.clock.advance(1)
        text = writer.begin(start(store, "chat", "text"), new=False)
        text.timed("reply", 2000, estimated=False)
        text.waiting()
        await writer.flush()
    assert waits(store._container.records["chat"]) == {"audible": (3, 1), "reply": (1, 0)}
    assert not writer.counts["dropped"] and not writer.counts["failed"]


async def test_a_repeated_write_counts_a_turn_once():
    store = RecordStore()
    replica = store.replica("a")
    now = store.clock.utc_now
    async with RecordWriter(
        RecordRepository(container=replica, utc_now=now), utc_now=now
    ) as writer:
        turn = writer.begin(start(store, "chat", "text"), new=True)
        await writer.flush()
        write = replica.replace_item

        async def lost_after_commit(*args, **kwargs):
            replica.replace_item = write
            await write(*args, **kwargs)
            raise CosmosHttpResponseError(status_code=503)

        replica.replace_item = lost_after_commit
        turn.timed("reply", 700, estimated=False)
        turn.waiting()
        await writer.flush()
        store.clock.advance(5)
        writer.tick()
        await writer.flush()
    assert waits(store._container.records["chat"]) == {"reply": (1, 0)}


async def test_a_truncated_or_older_record_still_counts_its_turns():
    store = RecordStore()
    async with worker(store) as writer:
        voice = writer.begin(start(store), new=True)
        for _ in range(400):
            voice.tool("t" * 100, "a" * 100, monotonic_ns(), "ok")
        voice.timed("audible", 800, estimated=False)
        voice.end("stopped")
        writer.begin(start(store, "chat", "text"), new=True).waiting()
        await writer.flush()
        assert "latency" not in store._container.records["chat"]
        store.clock.advance(1)
        later = writer.begin(start(store, "chat", "text"), new=False)
        later.timed("reply", 800, estimated=False)
        later.waiting()
    long = store._container.records["v"]
    assert long["truncated"] and waits(long) == {"audible": (1, 0)}
    assert waits(store._container.records["chat"]) == {"reply": (1, 0)}


@pytest.mark.parametrize("misses", [0, 1, 3])
async def test_text_after_a_call_has_one_entry_however_late_the_first_one_is_seen(misses):
    store = RecordStore()
    async with worker(store, "a") as a:
        first = a.begin(start(store, "chat", "text"), new=False, restoring=True)
        first.restored("billing", "beta", linked="call-1")
        first.waiting("internal_error")
        await a.flush()
    began = store._container.records["chat"]["startedAt"]
    store.clock.advance(5)
    replica = store.replica("b")
    read, missed = replica.read_item, 0

    async def late(*args, **kwargs):
        nonlocal missed
        if missed < misses:
            missed += 1
            raise CosmosHttpResponseError(status_code=404)
        return await read(*args, **kwargs)

    replica.read_item = late
    repository = RecordRepository(container=replica, utc_now=store.clock.utc_now)
    async with RecordWriter(repository, utc_now=store.clock.utc_now) as b:
        second = b.begin(start(store, "chat", "text"), new=False, restoring=True)
        second.restored("billing", "beta", linked="call-1")
        second.waiting()
        await b.flush()
        assert not b.counts["dropped"] and not b.counts["unresolved"]
    assert missed == misses
    entry = store._container.records["chat"]
    assert (entry["startedAt"], entry["linkedId"]) == (began, "call-1")
    assert (entry["entryAgentId"], entry["currentAgentId"]) == ("billing", "billing")
    assert (entry["failedTurnCount"], len(entry["recent"])) == (1, 2)
