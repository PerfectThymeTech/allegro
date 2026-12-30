"""Recorder faults never control the voice wire, admission slots or call cleanup (US7)."""

import asyncio
import base64
import json
import struct
import threading
import time
import zlib
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, patch

import pytest
from azure.core.exceptions import HttpResponseError, ResourceExistsError

from caller_runtime.adapters import recording_store
from caller_runtime.adapters.recording_store import RecordingStore, StoreError
from caller_runtime.domain.recording import RecordingStart
from caller_runtime.services import recording, recording_media
from caller_runtime.services.recording import RecordingPool
from tests.contract.test_permit_vector import PERMITS
from tests.contract.test_recording_media import index, window
from tests.contract.test_voice_endpoint import admission_case as admission_case
from tests.contract.test_voice_endpoint import (
    authority_slots,
    general_commentary,
    next_event,
    provider_event,
    stop,
    wait_for,
)
from tests.contract.test_voice_endpoint import authority_store as authority_store
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import live_case as live_case
from tests.contract.test_voice_endpoint import reviewed_runtime_options as reviewed_runtime_options
from tests.contract.test_voice_endpoint import signed_test_permit as signed_test_permit
from tests.contract.test_voice_endpoint import text_execution_case as text_execution_case

PCM = b"\x07\x10" * 480
ITEM = RecordingStart(
    id="t_" + "1" * 32,
    session_id="one",
    owner_key="b" * 64,
    source="test_lab",
    revision_id="r",
    revision_number=1,
)


def capture_pool(store, telemetry, clock):
    pool = RecordingPool(
        "https://synthetic.blob.core.windows.net", lambda: datetime.now(UTC), clock
    )
    pool.open(store, telemetry)
    return pool


def recording_events(endpoint):
    return [
        event
        for event in endpoint.runtime._telemetry.events
        if event["event"].startswith("recording.")
    ]


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
@pytest.mark.parametrize("fault", ["storage_timeout", "storage_unavailable", "codec", "disconnect"])
def test_live_call_exchanges_audio_and_frees_slot_despite_failure(
    endpoint, fault, monkeypatch, caplog
):
    store = AsyncMock()
    if fault == "storage_timeout":
        # The fault outlasts the call, and the recording ends 2 seconds after its release.
        store, blob = store_with_faults(dict.fromkeys(range(1, 999), "lost"), monkeypatch, FAULT=30)
        monkeypatch.setattr(recording, "DRAIN_SECONDS", 2)
    pool = capture_pool(store, endpoint.runtime._telemetry, lambda: 0)
    endpoint.recorder.reserve.side_effect = pool.reserve
    if fault == "storage_unavailable":
        store.create.side_effect = StoreError(fault)
    elif fault == "codec":
        monkeypatch.setattr(
            recording_media.Encoder, "push", Mock(side_effect=ValueError("synthetic-codec-detail"))
        )

    try:
        with endpoint.connect() as socket:
            socket.send_json(endpoint.message(1, permit=PERMITS["test_lab"]))
            ready = socket.receive_json()
            assert ready["recording"]["active"]
            next_event(socket, "audio.credit")
            provider = endpoint.provider_sockets[0]
            wait_for(lambda: general_commentary(provider))
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + PCM)
            wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
            if fault in {"codec", "storage_unavailable"}:
                wait_for(lambda: len(recording_events(endpoint)) == 2)
            elif fault == "storage_timeout":
                wait_for(lambda: blob.requests > 1)  # the call goes on during repeated writes
            provider_event(
                endpoint,
                {"type": "session.output_audio.delta", "delta": base64.b64encode(PCM).decode()},
            )
            while not (frame := socket.receive()).get("bytes"):
                assert json.loads(frame["text"])["type"] in {"agent.changed", "audio.credit"}
            assert frame["bytes"][9:] == PCM
            assert len(authority_slots(endpoint)) == 1
            if fault == "disconnect":
                socket.close()
                wait_for(lambda: len(recording_events(endpoint)) == 2)
            else:
                stop(socket, ready)
        wait_for(lambda: not authority_slots(endpoint))
        if fault == "storage_timeout":
            assert len(recording_events(endpoint)) == 1  # slot released before storage timeout
        wait_for(lambda: len(recording_events(endpoint)) == 2)
        started, failure = recording_events(endpoint)
        assert failure["event"] == "recording.failed" and failure["reason_code"] == fault
        assert failure["recording_ref"] == started["recording_ref"]
        logs = caplog.text + json.dumps(recording_events(endpoint))
        assert "synthetic-codec-detail" not in logs
        assert ready["recording"]["id"] not in logs and base64.b64encode(PCM).decode() not in logs
        if fault == "storage_timeout":
            assert not blob.created
            assert failure["duration_ms"] == "0"  # no acknowledged media
        if fault == "disconnect":
            data, seal = store.create.return_value.append.await_args_list
            assert window(data.args[0])["assistant"]["pcm"] == PCM
            assert index(seal.args[0])["state"] == "incomplete"
    finally:
        endpoint.client.portal.call(pool.close)


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
@pytest.mark.parametrize("fault", [None, "capacity", "codec", "storage_unavailable"])
def test_a_simulated_call_is_the_same_without_a_recording_and_with_a_failed_one(
    endpoint, fault, monkeypatch, caplog
):
    store = AsyncMock()
    pool = capture_pool(store, endpoint.runtime._telemetry, lambda: 0)
    endpoint.recorder.reserve.side_effect = pool.reserve
    if fault == "capacity":
        assert all(pool.reserve(ITEM, metrics=None) for _ in range(recording.MAX_WORKERS))
    elif fault == "codec":
        monkeypatch.setattr(
            recording_media.Encoder, "push", Mock(side_effect=ValueError("synthetic-codec-detail"))
        )
    elif fault == "storage_unavailable":
        store.create.side_effect = StoreError(fault)
    claims = {name: PERMITS["quality_run"][name] for name in ("mode", "origin")}
    try:
        with endpoint.connect() as socket:
            permit = PERMITS["quality_run"] if fault else claims
            socket.send_json(endpoint.message(1, permit=permit))
            ready = socket.receive_json()
            assert ready.get("recording", {}).get("active") is {None: None, "capacity": False}.get(
                fault, True
            )
            provider = endpoint.provider_sockets[0]
            wait_for(lambda: general_commentary(provider))
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + PCM)
            wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
            said = []
            for side, speaker in (("input", "user"), ("output", "assistant")):
                provider_event(
                    endpoint,
                    {
                        "type": f"session.{side}_transcript.delta",
                        "delta": f"Private words of the {speaker}",
                        "start_ms": 0,
                        "end_ms": 20,
                        "event_id": f"event_{side}",
                    },
                )
                event = next_event(socket, "transcript.delta")
                said.append((event["speaker"], event["fragment"]))
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            ended = next_event(socket, "ended")
        assert said == [
            ("user", "Private words of the user"),
            ("assistant", "Private words of the assistant"),
        ]
        assert (ended["code"], ended["cleanupStatus"]) == ("stopped", "complete")
        wait_for(lambda: not authority_slots(endpoint))
        logs = caplog.text + json.dumps(endpoint.runtime._telemetry.events)
        assert "Private words" not in logs
        assert PERMITS["quality_run"]["recording"]["ownerId"] not in logs
    finally:
        endpoint.client.portal.call(pool.close)


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
@pytest.mark.parametrize("sending", [False, True])
def test_a_recording_is_complete_when_the_console_closes_right_after_its_stop(endpoint, sending):
    store = AsyncMock()
    pool = capture_pool(store, endpoint.runtime._telemetry, lambda: 0)
    endpoint.recorder.reserve.side_effect = pool.reserve
    app, closed = endpoint.client.app, threading.Event()

    async def console(scope, receive, send):
        async def received():
            message = await receive()
            if '"stop"' in (message.get("text") or ""):
                closed.set()
            return message

        async def sent(message):
            # Like the real server, once the other side has closed.
            if closed.is_set():
                raise OSError
            await send(message)

        await app(scope, received, sent)

    try:
        endpoint.client._transport.app = console
        with endpoint.connect() as socket:
            socket.send_json(endpoint.message(1, permit=PERMITS["quality_run"]))
            ready = socket.receive_json()
            wait_for(lambda: general_commentary(endpoint.provider_sockets[0]))
            for _ in range(5 if sending else 1):
                provider_event(
                    endpoint,
                    {"type": "session.output_audio.delta", "delta": base64.b64encode(PCM).decode()},
                )
            while not sending and socket.receive().get("bytes") is None:
                pass
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            wait_for(lambda: not authority_slots(endpoint))
        wait_for(lambda: len(recording_events(endpoint)) == 2)
        assert [event["event"] for event in recording_events(endpoint)] == [
            "recording.started",
            "recording.finished",
        ]
        assert index(store.create.return_value.append.await_args.args[0])["state"] == "complete"
        events = endpoint.runtime._telemetry.events
        assert not any(event["event"] == "test.session.failure" for event in events)
        assert not any(event.get("failure") for event in events)
    finally:
        endpoint.client.portal.call(pool.close)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def capture():
    store, telemetry, clock = AsyncMock(), Mock(), Mock(return_value=0)
    pool = capture_pool(store, telemetry, clock)
    worker = pool.reserve(ITEM, metrics=None)
    worker.start()
    try:
        yield pool, worker, clock, store, telemetry
    finally:
        await pool.close()


def assert_ended(pool, worker, telemetry, reason):
    assert not pool._workers and worker.task.done()
    assert not worker._frames and worker._queued == 0
    started, failed = telemetry.event.call_args_list
    assert started.args == ("recording.started", "success")
    assert failed.args == ("recording.failed", "failure") and failed.kwargs["reason"] == reason


@pytest.mark.anyio
@pytest.mark.parametrize("size,count", [(2, 6144), (960, 3 * 1024**2 // 960)])
async def test_saturation_seals_only_the_fifo_prefix(capture, size, count):
    pool, worker, clock, store, telemetry = capture
    for n in range(count + 2):
        clock.return_value = n * 20 * 10**6
        worker.offer("caller", struct.pack("<H", n) * (size // 2))
    assert len(worker._frames) == count and worker._queued == count * size
    worker.release()
    await pool.close()
    assert_ended(pool, worker, telemetry, "queue_full")
    *data, seal = store.create.return_value.append.await_args_list
    assert index(seal.args[0])["state"] == "incomplete"
    assert b"".join(window(block.args[0])["caller"]["pcm"] for block in data) == b"".join(
        (struct.pack("<H", n) * (size // 2)).ljust(960, b"\0") for n in range(count)
    )


@pytest.mark.anyio
@pytest.mark.parametrize("reason", ["duration_limit", "size_limit", "cancelled", "model_failure"])
async def test_bounds_and_abnormal_release_preserve_a_playable_prefix(capture, reason, monkeypatch):
    pool, worker, clock, store, telemetry = capture
    worker.offer("caller", PCM)
    if reason == "duration_limit":
        clock.return_value = 600 * 10**9
        worker.offer("assistant", PCM)
    elif reason == "size_limit":
        monkeypatch.setattr(recording_media, "TRACK_LIMIT", len(zlib.compress(PCM, 1)))
    else:
        worker.release(reason)
    worker.release()
    await pool.close()
    assert_ended(pool, worker, telemetry, reason)
    *data, seal = store.create.return_value.append.await_args_list
    assert window(data[0].args[0])["caller"]["pcm"].startswith(PCM)
    commit = index(seal.args[0])
    assert commit["state"] == "incomplete"
    assert commit["samples"] == (14_400_000 if reason == "duration_limit" else 480)
    assert commit["callerBytes"] <= recording_media.TRACK_LIMIT


@pytest.mark.anyio
async def test_codec_failure_seals_only_the_last_confirmed_window(capture, monkeypatch):
    pool, worker, clock, store, telemetry = capture
    worker.offer("caller", PCM)
    clock.return_value = 5 * 10**9
    worker.offer("assistant", PCM)
    append = store.create.return_value.append

    async def after_first(block):
        if append.await_count == 1:
            monkeypatch.setattr(recording_media._Track, "encode", Mock(side_effect=ValueError()))

    append.side_effect = after_first
    worker.release()
    await pool.close()
    assert_ended(pool, worker, telemetry, "codec")
    data, seal = append.await_args_list
    assert index(seal.args[0]) == index(data.args[0]) | {"state": "incomplete"}


@pytest.mark.anyio
async def test_cancel_during_encoding_never_seals_unwritten_media(capture, monkeypatch):
    pool, worker, clock, store, telemetry = capture
    prepared, resume = threading.Event(), threading.Event()
    flush = recording_media.Encoder._flush

    def stall_second_window(encoder, samples):
        for block in flush(encoder, samples):
            if encoder.samples > recording_media.WINDOW:
                prepared.set()
                assert resume.wait(5)
            yield block

    monkeypatch.setattr(recording_media.Encoder, "_flush", stall_second_window)
    worker.offer("caller", PCM)
    clock.return_value = 5 * 10**9
    worker.offer("assistant", PCM)
    worker.release()
    try:
        assert await asyncio.to_thread(prepared.wait, 3)
        worker.task.cancel()
        async with asyncio.timeout(1):
            await pool.close()
        assert_ended(pool, worker, telemetry, "cancelled")
        data, seal = store.create.return_value.append.await_args_list
        assert index(seal.args[0]) == index(data.args[0]) | {"state": "incomplete"}
        fields = telemetry.event.call_args.kwargs["fields"]
        assert fields["duration_ms"] == 5000
        assert fields["size_bytes"] == len(data.args[0]) + len(seal.args[0])
    finally:
        resume.set()


@pytest.mark.anyio
async def test_cancel_before_first_worker_tick_releases_buffers_and_capacity():
    store, telemetry = AsyncMock(), Mock()
    pool = capture_pool(store, telemetry, lambda: 0)
    worker = pool.reserve(ITEM, metrics=None)
    worker.start()
    worker.offer("caller", PCM)
    worker.task.cancel()
    await pool.close()
    assert_ended(pool, worker, telemetry, "cancelled")
    store.create.assert_not_called()


@pytest.mark.anyio
async def test_detached_finalizer_deadline_does_not_replay_an_uncertain_append(
    capture, monkeypatch
):
    pool, worker, _, store, telemetry = capture
    assert recording.DRAIN_SECONDS == 15
    monkeypatch.setattr(recording, "DRAIN_SECONDS", 0.1)
    entered = asyncio.Event()

    async def stalled(block):
        entered.set()
        await asyncio.Event().wait()

    append = store.create.return_value.append
    append.side_effect = stalled
    worker.offer("caller", PCM)
    worker.release()
    async with asyncio.timeout(2):
        await entered.wait()
        await asyncio.wait({worker.task})
    assert_ended(pool, worker, telemetry, "drain")
    append.assert_awaited_once()


@pytest.mark.anyio
async def test_cancelled_shutdown_can_be_rejoined_and_closes_store_once(capture):
    pool, worker, _, store, telemetry = capture
    reserved = [pool.reserve(ITEM, metrics=None) for _ in range(4)]
    assert all(reserved) and pool.reserve(ITEM, metrics=None) is None
    entered, resume = asyncio.Event(), asyncio.Event()

    async def write(block):
        entered.set()
        await resume.wait()

    store.create.return_value.append.side_effect = write
    worker.offer("caller", PCM)
    closing = asyncio.create_task(pool.close())
    async with asyncio.timeout(3):
        await entered.wait()
        closing.cancel()
        await asyncio.gather(closing, return_exceptions=True)
        resume.set()
        await asyncio.gather(pool.close(), pool.close())
    store.close.assert_awaited_once()
    assert_ended(pool, worker, telemetry, "drain")
    assert index(store.create.return_value.append.await_args.args[0])["state"] == "incomplete"
    assert pool.reserve(ITEM, metrics=None) is None


def http_error(status, code=None):
    error = HttpResponseError("synthetic")
    error.status_code, error.error_code = status, code
    return error


class AppendBlob:
    """Storage with a fault for some requests: lost, arrived without an answer, or 503."""

    def __init__(self, faults):
        self.faults, self.requests = faults, 0
        self.created, self.blocks = False, []

    async def _answer(self, store):
        self.requests += 1
        fault = self.faults.get(self.requests)
        if fault == "503":
            raise http_error(503)
        if fault != "lost":
            store()
        if fault:
            await asyncio.Event().wait()

    async def create_append_blob(self, **_):
        def store():
            if self.created:
                raise ResourceExistsError("synthetic")
            self.created = True

        await self._answer(store)

    async def append_block(self, block, *, appendpos_condition):
        def store():
            if appendpos_condition != sum(map(len, self.blocks)):
                raise http_error(412, "AppendPositionConditionNotMet")
            self.blocks.append(block)

        await self._answer(store)


def store_with_faults(faults, monkeypatch, **seconds):
    """The real store with short times, in front of a synthetic blob."""
    for name, value in ({"ATTEMPT": 0.05, "PAUSE": 0.02, "FAULT": 0.4} | seconds).items():
        monkeypatch.setattr(recording_store, f"{name}_SECONDS", value, raising=False)
    blob = AppendBlob(faults)
    with patch.object(recording_store, "ContainerClient") as client:
        client.return_value.get_blob_client = Mock(return_value=blob)
        client.return_value.close = AsyncMock()
        return RecordingStore("https://synthetic.blob.core.windows.net", Mock(), Mock()), blob


def record_with_faults(faults, monkeypatch, **seconds):
    """Start a recording of three windows and offer all its sound."""
    store, blob = store_with_faults(faults, monkeypatch, **seconds)
    telemetry, clock = Mock(), Mock(return_value=0)
    pool = capture_pool(store, telemetry, clock)
    worker = pool.reserve(ITEM, metrics=None)
    worker.start()
    sound = [struct.pack("<H", n) * 480 for n in (1, 2, 3)]
    for n, pcm in enumerate(sound):
        clock.return_value = n * 6 * 10**9
        worker.offer("caller", pcm)
    return pool, worker, blob, telemetry, sound


@pytest.mark.anyio
@pytest.mark.parametrize(
    "faults",
    [
        pytest.param({2: "lost"}, id="append-lost"),
        pytest.param({2: "503"}, id="append-refused"),
        pytest.param({2: "arrived"}, id="append-arrived"),
        pytest.param({1: "arrived"}, id="create-arrived"),
        pytest.param({2: "arrived", 5: "lost"}, id="two-faults"),
    ],
)
async def test_a_short_storage_fault_leaves_the_recording_complete(faults, monkeypatch):
    pool, worker, blob, telemetry, sound = record_with_faults(faults, monkeypatch)
    worker.release()
    async with asyncio.timeout(5):
        await asyncio.wait({worker.task})
    await pool.close()
    assert telemetry.event.call_args.args == ("recording.finished", "success")
    assert blob.requests > max(faults)
    *data, seal = blob.blocks
    assert index(seal)["state"] == "complete"
    stored = b"".join(window(block)["caller"]["pcm"] for block in data)
    # The three parts start at 0, 6 and 12 seconds of the call, with silence between them.
    silence = bytes(6 * 48_000 - len(PCM))
    assert stored == silence.join(sound)


REAL = {"ATTEMPT": 2, "PAUSE": 1, "FAULT": 30}


@pytest.fixture
async def seconds(monkeypatch):
    """Stop the time of the loop, so that only the test moves it."""
    loop, now = asyncio.get_running_loop(), [0.0]
    monkeypatch.setattr(loop, "time", lambda: now[0])

    async def until(end, task):
        """Go on in quarters of a second; return when the task ended, or None."""
        while not task.done() and now[0] < end:
            now[0] += 0.25
            for _ in range(20):
                await asyncio.sleep(0)
        return now[0] if task.done() else None

    return until


async def reached(blob, request):
    """Wait for the encoder's thread, which needs real time."""
    for _ in range(5000):
        if blob.requests >= request:
            return
        await asyncio.to_thread(time.sleep, 0.001)
    raise AssertionError(f"request {request} missing")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("faults", "reason", "ended"),
    [
        pytest.param(dict.fromkeys(range(3, 999), "lost"), "storage_timeout", 32, id="lost"),
        pytest.param(dict.fromkeys(range(3, 999), "503"), "storage_unavailable", 29, id="refused"),
        # The attempt at 29 seconds would get no answer until 31.
        pytest.param(
            dict.fromkeys(range(3, 32), "503") | dict.fromkeys(range(32, 999), "lost"),
            "storage_timeout",
            30,
            id="last-attempt-cut",
        ),
    ],
)
async def test_a_lasting_storage_fault_ends_the_recording_with_its_stored_part(
    faults, reason, ended, monkeypatch, seconds
):
    pool, worker, blob, telemetry, sound = record_with_faults(faults, monkeypatch, **REAL)
    await reached(blob, 3)
    # The time counts from the first failed attempt: at 2 seconds without an answer, at 0 with 503.
    assert await seconds(40, worker.task) == ended  # the call itself goes on
    await pool.close()
    assert_ended(pool, worker, telemetry, reason)
    (block,) = blob.blocks
    assert window(block)["caller"]["pcm"].startswith(sound[0])
    assert index(block)["samples"] == recording_media.WINDOW


@pytest.mark.anyio
@pytest.mark.parametrize("recovers", [True, False])
async def test_a_write_under_way_may_use_all_the_time_after_the_call(
    recovers, monkeypatch, seconds
):
    # One attempt each second from 0. Request 17, at 14 seconds after the call, is stored or
    # gets no answer.
    faults = dict.fromkeys(range(3, 17), "503") | ({} if recovers else {17: "lost"})
    pool, worker, blob, telemetry, sound = record_with_faults(faults, monkeypatch, **REAL)
    worker.release()
    await reached(blob, 3)
    assert await seconds(13.75, worker.task) is None
    if recovers:
        assert await seconds(14, worker.task) is None
        await reached(blob, 19)
        await asyncio.wait({worker.task})
        await pool.close()
        assert telemetry.event.call_args.args == ("recording.finished", "success")
        *data, seal = blob.blocks
        assert index(seal)["state"] == "complete"
        stored = b"".join(window(block)["caller"]["pcm"] for block in data)
        assert stored == bytes(6 * 48_000 - len(PCM)).join(sound)
    else:
        assert await seconds(20, worker.task) == 15
        await pool.close()
        assert_ended(pool, worker, telemetry, "storage_unavailable")
        (block,) = blob.blocks
        assert window(block)["caller"]["pcm"].startswith(sound[0])


@pytest.mark.anyio
async def test_a_closing_block_that_can_be_written_ends_the_recording_at_13_seconds(
    capture, monkeypatch, seconds
):
    pool, worker, _, store, telemetry = capture
    encoding, resume = threading.Event(), threading.Event()

    def stalled(*_):
        encoding.set()
        assert resume.wait(5)
        yield from ()

    monkeypatch.setattr(recording_media.Encoder, "push", stalled)
    worker.offer("caller", PCM)
    worker.release()
    try:
        assert await asyncio.to_thread(encoding.wait, 3)
        assert await seconds(20, worker.task) == 13
        assert_ended(pool, worker, telemetry, "drain")
        (seal,) = store.create.return_value.append.await_args_list
        assert index(seal.args[0])["state"] == "failed"  # no sound was stored
    finally:
        resume.set()
