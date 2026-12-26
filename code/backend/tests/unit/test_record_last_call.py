"""Only terminal model results update the two durable, content-free last-call pairs."""

import asyncio
import json
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from caller_runtime.adapters.gpt_live import GptLiveAdapter
from caller_runtime.adapters.record_repository import (
    LastCall,
    RecordConflict,
    RecordRepository,
    RecordUnavailable,
)
from caller_runtime.adapters.status_probe import StatusProbe
from caller_runtime.services.record_writer import RecordWriter
from tests.contract.test_status_endpoint import Credential, counting
from tests.load.test_record_capacity import advance, running
from tests.load.test_record_capacity import virtual as virtual
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_conversation import text_execution_case as text_execution_case
from tests.unit.test_record_writer import anyio_backend as anyio_backend

pytestmark = pytest.mark.anyio


def instance(store, name):
    replica = store.replica(name)
    repository = RecordRepository(container=replica, utc_now=store.clock.utc_now)
    probe = StatusProbe(
        credential=Credential,
        hosts={"text": "text.example", "voice": "voice.example"},
        telemetry=lambda: None,
        utc_now=store.clock.utc_now,
        monotonic=store.clock.monotonic,
        connect=counting()[0],
    )
    writer = RecordWriter(repository, utc_now=store.clock.utc_now)
    probe.writer = writer
    return probe, writer, replica


async def test_only_calls_write_and_latest_flushes_without_new_traffic(virtual):
    store = virtual
    probe, writer, _ = instance(store, "a")
    async with running(store, writer):
        await probe.check("text")
        await probe.check("voice")
        assert probe.last_call("text") == (None, None) and not store.attempts
        probe.record_call("text", True)
        assert not store.attempts
        assert probe.last_call("text") == ("success", "2026-12-01T00:00:00Z")
        await advance(store, 0.5)
        first = store._container.records["model:text"]
        assert {k: v for k, v in first.items() if not k.startswith("_")} == {
            "kind": "model",
            "id": "model:text",
            "ttl": -1,
            "lastCallAt": "2026-12-01T00:00:00.000000Z",
            "lastCallOutcome": "success",
        }
        await advance(store, 19.5)
        probe.record_call("voice", True)
        probe.record_call("text", True)
        await advance(store, 1)
        for _ in range(100):
            probe.record_call("text", False)
        assert probe.last_call("text") == ("failure", "2026-12-01T00:00:21Z")
        await advance(store, 39)
        assert len(store.attempts) == 2
        assert store._container.records["model:voice"]["lastCallOutcome"] == "success"
        await advance(store, 0.3)
        last = store._container.records["model:text"]
        assert last["lastCallOutcome"] == "failure"
        assert last["lastCallAt"] == "2026-12-01T00:00:21.000000Z"
        assert len(store.attempts) == 3
        assert 60 <= store.attempts[-1].time - store.attempts[0].time < 60.3
        await probe.check("text")
        await advance(store, 61)
        assert len(store.attempts) == 3


@pytest.mark.parametrize("first_write", [True, False])
async def test_create_and_replace_conflicts_retain_newest_until_next_slot(virtual, first_write):
    store = virtual
    a, first, replica = instance(store, "a")
    b, second, _ = instance(store, "b")
    async with running(store, first), running(store, second):
        if not first_write:
            a.record_call("text", True)
            await advance(store, 61)
        replica.propagation_delay = 2
        a.record_call("text", True)
        await advance(store, 0.5)
        b.record_call("text", False)
        await advance(store, 1)
        assert store._container.records["model:text"]["lastCallOutcome"] == "success"
        assert len([w for w in store.attempts if w.replica == "b"]) == 1
        await advance(store, 60)
        attempts = [w for w in store.attempts if w.replica == "b"]
        assert len(attempts) == 2 and attempts[1].time - attempts[0].time >= 60
        assert store._container.records["model:text"]["lastCallOutcome"] == "failure"
        assert not second.counts["dropped"]


async def test_newer_completion_during_write_is_not_cleared_by_old_commit(virtual):
    probe, writer, replica = instance(virtual, "a")
    replica.commit_delay = 0.5
    async with running(virtual, writer):
        probe.record_call("voice", False)
        await advance(virtual, 0.25)
        probe.record_call("voice", True)
        await advance(virtual, 61)
        assert [v.document["lastCallOutcome"] for v in virtual._versions["model:voice"]] == [
            "failure",
            "success",
        ]


async def test_prewrite_read_failure_retries_latest_pair_without_another_call(virtual):
    probe, writer, replica = instance(virtual, "a")
    read = replica.read_item
    failed = []

    async def fail_eligibility_once(*args, **kwargs):
        if kwargs.get("item") == "model:text" and not failed:
            failed.append(virtual.clock.monotonic_ns())
            raise CosmosHttpResponseError(status_code=503)
        return await read(*args, **kwargs)

    async with running(virtual, writer):
        probe.record_call("text", True)
        await advance(virtual, 1)
        probe.record_call("text", False)

        replica.read_item = fail_eligibility_once
        await advance(virtual, 60)
        (failed_at_ns,) = failed
        assert writer.counts["failed"] == 1 and not writer.counts["dropped"]
        assert len(virtual.attempts) == 1

        await advance(virtual, 5)
        assert len(virtual.attempts) == 2
        assert virtual.attempts[1].time_ns >= failed_at_ns + 5_000_000_000
        assert failed_at_ns >= virtual.attempts[0].time_ns + 60_000_000_000
        assert virtual._container.records["model:text"]["lastCallOutcome"] == "failure"


async def test_shutdown_drains_eligible_model_after_store_recovers(virtual):
    probe, writer, replica = instance(virtual, "a")
    replica.failures.append(503)
    async with running(virtual, writer):
        probe.record_call("text", True)
        await advance(virtual, 0.2)
        assert writer.counts["failed"] == 1
        probe.record_call("voice", True)
    assert [attempt.item for attempt in virtual.attempts] == ["model:text", "model:voice"]
    assert 5 <= round(virtual.attempts[1].time - virtual.attempts[0].time, 6) < 6
    assert writer.counts["written"] == writer.counts["dropped"] == 1


async def test_timed_out_attempt_cannot_drop_a_newer_pending_call(virtual):
    probe, writer, replica = instance(virtual, "a")
    replica.commit_delay = 5
    async with running(virtual, writer):
        probe.record_call("text", True)
        await advance(virtual, 1)
        probe.record_call("text", False)
        await advance(virtual, 2)
        assert writer.counts["failed"] == writer.counts["dropped"] == 1
        replica.commit_delay = 0
        await advance(virtual, 58)
        assert len(virtual.attempts) == 2
        assert virtual.attempts[1].time - virtual.attempts[0].time >= 60
        assert virtual._container.records["model:text"]["lastCallOutcome"] == "failure"


async def test_cold_replica_converges_without_replacing_a_newer_pair(virtual):
    """FR-025 eventual freshness (R5): a restarted replica may first read an older pair."""
    a, writer_a, replica_a = instance(virtual, "a")
    async with running(virtual, writer_a):
        a.record_call("text", True)
        await advance(virtual, 61)
        replica_a.propagation_delay = 2
        a.record_call("text", False)
        await advance(virtual, 1)
    latest = dict(virtual._container.records["model:text"])
    assert latest["lastCallOutcome"] == "failure"

    # A restarted replica has an empty local cache and has not yet seen the newest commit.
    cold, writer_b, replica_b = instance(virtual, "b")
    stale = await writer_b.load_call("text")
    assert stale is not None and stale.outcome == "success"
    assert cold.last_call("text", stale) == ("success", "2026-12-01T00:00:00Z")

    async def attempt():
        return None

    repository = RecordRepository(container=replica_b, utc_now=virtual.clock.utc_now)
    with pytest.raises(RecordConflict):
        await repository.save_call(
            "text", LastCall(stale.at + timedelta(seconds=1), "success"), attempt
        )
    assert virtual._container.records["model:text"] == latest

    cold.record_call("text", True)
    local = cold.last_call("text", stale)
    assert local[0] == "success" and local[1] != "2026-12-01T00:00:00Z"

    await advance(virtual, 2)
    converged = await writer_b.load_call("text")
    assert converged is not None and converged > stale and converged.outcome == "failure"
    assert cold.last_call("text", converged) == local


@pytest.mark.parametrize(
    "change",
    [
        {"id": "model:voice"},
        {"kind": "record"},
        {"ttl": 10},
        {"lastCallOutcome": "ok"},
        {"lastCallAt": "2026-12-01"},
        {"content": "private"},
    ],
)
async def test_invalid_durable_metadata_is_never_accepted(change):
    store = RecordStore()
    probe, writer, replica = instance(store, "a")
    async with writer:
        probe.record_call("text", True)
        await writer.flush()
        store._container.records["model:text"].update(change)
        repo = RecordRepository(container=replica, utc_now=store.clock.utc_now)
        with pytest.raises(RecordUnavailable):
            await repo.load_call("text")


@pytest.mark.parametrize("result", ["start_failure", "closed", "lost", "unconfirmed"])
async def test_voice_observed_once_at_terminal_result_not_handshake(live_case, monkeypatch, result):
    _, _, _, socket, opened = live_case
    calls = []
    monkeypatch.setattr(GptLiveAdapter, "_observe_call", lambda self, ok: calls.append(ok))
    if result == "start_failure":
        socket.recv = AsyncMock(side_effect=OSError())
        with pytest.raises(PermissionError):
            await opened()
        assert calls == [False]
        return
    _, session = await opened()
    assert calls == []
    if result == "lost":
        await socket.events.put(json.dumps({"type": "error", "error": {"code": "failure"}}))
        with pytest.raises(PermissionError):
            await session.next_event()
        assert calls == [False]
    elif result == "unconfirmed":
        socket.recv = AsyncMock(side_effect=OSError())
    await asyncio.gather(session.close(), session.close())
    assert calls == [result == "closed"]


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("close_requested", "success"),
        ("expired", "success"),
        ("remote_hangup", "failure"),
        ("connection_lost", "failure"),
        ("content", "failure"),
    ],
)
async def test_voice_close_reports_one_outcome_and_still_settles(live_case, reason, expected):
    _, authority, _, socket, opened = live_case
    probe, writer, _ = instance(RecordStore(), "voice")
    calls = []

    def observe(ok):
        calls.append(ok)
        probe.record_call("voice", ok)

    async with writer:
        slot, session = await opened()
        session.adapter._call_observer = observe
        if reason != "close_requested":
            await socket.events.put(
                json.dumps({"type": "session.closed", "reason": reason, "usage": {"seconds": 3}})
            )
            event = await session.next_event()
            assert event["type"] == "session.closed" and event["reason"] == reason
            assert probe.last_call("voice")[0] == expected
        receipt, repeated = await asyncio.gather(session.close(), session.close())
        assert calls == [expected == "success"]
        assert probe.last_call("voice")[0] == expected
        assert receipt == repeated and receipt.reason == reason and receipt.authenticated
        assert receipt.voice_seconds == 3 and socket.closed == 1 and session.disposed
        current = await authority.read(deadline=asyncio.get_running_loop().time() + 1)
        settled = current.slot(slot.session_id)
        assert settled.closure_receipt == receipt
        assert settled.resources["live"].settled == settled.resources["live"].attempted == 1
        await writer.flush()
        assert (await writer.load_call("voice")).outcome == expected


@pytest.mark.parametrize("status", [200, 400])
async def test_text_stream_reports_one_terminal_provider_result(text_execution_case, status):
    setup, emit, _, _, controls, _, _, adapter = text_execution_case
    calls = []
    adapter._call_observer = calls.append
    controller = await setup()
    settle = adapter._settle
    observed_at_settlement = []

    async def observe(intent):
        observed_at_settlement.append(list(calls))
        await settle(intent)

    adapter._settle = observe
    if status != 200:
        controls["stream_status"] = status
    await controller.submit_text("text-1", "Synthetic question")
    await controller.process_next(emit=emit)
    assert calls == [status == 200]
    assert observed_at_settlement == [calls]
    await controller.close()


@pytest.mark.parametrize("dispatch", [False, True])
async def test_non_stream_call_is_observed_only_after_dispatch(text_execution_case, dispatch):
    setup, _, _, _, controls, _, _, adapter = text_execution_case
    controller = await setup()
    calls = []
    adapter._call_observer = calls.append
    controls["greeting"] = "Synthetic greeting"
    if not dispatch:
        adapter.credential.get_token = AsyncMock(side_effect=OSError())
    try:
        await adapter.greeting(
            controller.policy.slot, controller._budget(), instructions="Hello", prompt="Greet"
        )
    except PermissionError:
        assert not dispatch
    assert calls == ([True] if dispatch else [])
    await controller.close()
