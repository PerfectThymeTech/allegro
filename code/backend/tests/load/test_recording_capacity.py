"""Local five-slot comparison with synthetic audio; deployed SC-004 qualification is separate."""

import asyncio
import base64
import json
import math
import struct
import threading
import time
from contextlib import ExitStack
from unittest.mock import AsyncMock, Mock

import pytest

from caller_runtime.services import recording
from tests.contract.test_permit_vector import PERMITS
from tests.contract.test_recording_media import index
from tests.contract.test_voice_endpoint import admission_case as admission_case
from tests.contract.test_voice_endpoint import authority_slots, general_commentary, stop, wait_for
from tests.contract.test_voice_endpoint import authority_store as authority_store
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import live_case as live_case
from tests.contract.test_voice_endpoint import reviewed_runtime_options as reviewed_runtime_options
from tests.contract.test_voice_endpoint import signed_test_permit as signed_test_permit
from tests.contract.test_voice_endpoint import text_execution_case as text_execution_case
from tests.integration.test_recording_failures import (
    ITEM,
    PCM,
    REAL,
    AppendBlob,
    capture_pool,
    recording_events,
    store_with_faults,
)
from tests.integration.test_voice_session_end import forwarded
from tests.load.test_greeting_capacity import LATENCIES, SLOTS, provider_event

FRAMES = 8


def batch(endpoint, first, *, requested, active, measure=False):
    if measure:
        endpoint.controls["greeting_delays"] = list(LATENCIES)
    latencies = []
    sent = received = 0
    with ExitStack() as stack:
        calls = []
        for actor in range(SLOTS):
            socket = stack.enter_context(endpoint.connect())
            socket.send_json(
                endpoint.message(
                    first + actor,
                    actor=f"manager-{actor}",
                    permit=PERMITS["test_lab"] if requested else None,
                )
            )
            ready = socket.receive_json()
            started = time.monotonic()
            assert ready["type"] == "ready"
            if requested:
                assert ready["recording"]["active"] is active
            else:
                assert "recording" not in ready
            calls.append((socket, ready, started, len(endpoint.provider_sockets) - 1))
        assert len(authority_slots(endpoint)) == SLOTS
        for socket, ready, _, _ in calls:
            for n in range(1, FRAMES + 1):
                socket.send_bytes(struct.pack(">BII", 1, ready["generation"], n) + PCM)
        for socket, ready, started, provider_index in calls:
            provider = endpoint.provider_sockets[provider_index]
            wait_for(lambda provider=provider: general_commentary(provider))
            wait_for(lambda provider=provider: forwarded(provider) == FRAMES)
            sent += forwarded(provider)
            provider_event(
                endpoint,
                provider_index,
                {
                    "type": "session.output_audio.delta",
                    "delta": base64.b64encode(PCM * FRAMES).decode(),
                },
            )
            for n in range(1, FRAMES + 1):
                while not (packet := socket.receive()).get("bytes"):
                    assert json.loads(packet["text"])["type"] in {"agent.changed", "audio.credit"}
                raw = packet["bytes"]
                assert raw == struct.pack(">BII", 1, ready["generation"], n) + PCM
                if n == 1:
                    latencies.append(time.monotonic() - started)
                received += 1
            socket.send_json(
                {
                    "type": "audio.played",
                    "sequence": 1,
                    "sessionId": ready["sessionId"],
                    "generation": ready["generation"],
                    "audioSequence": FRAMES,
                }
            )
        for socket, ready, _, _ in calls:
            stop(socket, ready, sequence=2)
    wait_for(lambda: not authority_slots(endpoint))
    assert len(latencies) == SLOTS and max(latencies) <= 5
    p95 = sorted(latencies)[math.ceil(0.95 * SLOTS) - 1]
    return p95, tuple(1 - count / (SLOTS * FRAMES) for count in (sent, received))


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
def test_five_slots_keep_audio_and_recover_while_recorders_are_finalizing(endpoint, monkeypatch):
    store, resume = AsyncMock(), asyncio.Event()
    pool = capture_pool(store, endpoint.runtime._telemetry, time.monotonic_ns)
    endpoint.recorder.reserve.side_effect = pool.reserve
    writers = []

    async def create(item):
        writer = AsyncMock()
        writers.append(writer)
        await resume.wait()
        return writer

    store.create.side_effect = create
    # Storage that gives none of the five recordings an answer for longer than every greeting.
    faulty_store, _ = store_with_faults({}, monkeypatch, **REAL)
    blobs = [AppendBlob({1: "lost", 2: "lost"}) for _ in range(SLOTS)]
    faulty_store._container.get_blob_client.side_effect = blobs
    faulty = capture_pool(faulty_store, endpoint.runtime._telemetry, time.monotonic_ns)
    waiting = []
    offer = recording._Capture.offer

    def watched(worker, direction, pcm):
        offer(worker, direction, pcm)
        waiting.append((len(worker._frames), worker._queued))

    portal = endpoint.client.portal
    try:
        portal.call(resume.set)
        baseline, loss = batch(endpoint, 1, requested=False, active=False, measure=True)
        assert loss == (0, 0) and not writers
        recorded, recorded_loss = batch(endpoint, 6, requested=True, active=True, measure=True)
        assert abs(recorded / baseline - 1) <= 0.10
        assert all(abs(a - b) <= 0.001 for a, b in zip(loss, recorded_loss, strict=True))
        wait_for(lambda: not pool._workers)
        assert len(writers) == SLOTS
        portal.call(resume.clear)
        assert batch(endpoint, 11, requested=True, active=True)[1] == loss
        assert len(pool._workers) == SLOTS
        for worker in pool._workers:
            assert len(worker._frames) == 2 * FRAMES <= 512
            assert worker._queued == 2 * FRAMES * len(PCM) <= 256 * 1024
        for first in (16, 21):
            assert batch(endpoint, first, requested=True, active=False)[1] == loss
            assert len(writers) == 2 * SLOTS and len(pool._workers) == SLOTS
        assert sum(e["reason_code"] == "capacity" for e in recording_events(endpoint)) == 10
        portal.call(resume.set)
        wait_for(lambda: not pool._workers)
        store.create.side_effect = recording.StoreError("storage_unavailable")
        assert batch(endpoint, 26, requested=True, active=True)[1] == loss
        wait_for(lambda: not pool._workers)
        assert (
            sum(e["reason_code"] == "storage_unavailable" for e in recording_events(endpoint))
            == SLOTS
        )
        store.create.side_effect = create
        assert batch(endpoint, 31, requested=True, active=True)[1] == loss
        wait_for(lambda: not pool._workers)
        assert len(writers) == 3 * SLOTS
        for writer in writers:
            assert index(writer.append.await_args.args[0])["state"] == "complete"
        endpoint.recorder.reserve.side_effect = faulty.reserve
        monkeypatch.setattr(recording._Capture, "offer", watched)
        repeated, repeated_loss = batch(endpoint, 36, requested=True, active=True, measure=True)
        assert abs(repeated / baseline - 1) <= 0.10
        assert all(abs(a - b) <= 0.001 for a, b in zip(loss, repeated_loss, strict=True))
        frames, size = map(max, zip(*waiting, strict=True))
        assert frames == 2 * FRAMES <= 6144 and size == frames * len(PCM) <= 3 * 1024**2
        wait_for(lambda: not faulty._workers)
        for blob in blobs:
            assert blob.requests > 2 and index(blob.blocks[-1])["state"] == "complete"
    finally:
        portal.call(resume.set)
        portal.call(pool.close)
        portal.call(faulty.close)


def test_stuck_encoders_cannot_build_an_unbounded_executor_backlog(monkeypatch):
    release = threading.Event()
    entered = [threading.Event() for _ in range(SLOTS)]
    loop_thread = threading.get_ident()

    def stalled(self, observed, direction, pcm):
        assert threading.get_ident() != loop_thread
        entered[pcm[0]].set()
        assert release.wait(5)
        yield from ()

    async def run():
        pool = capture_pool(AsyncMock(), Mock(), lambda: 0)
        jobs = []
        submit = pool.executor.submit

        def track(*args, **kwargs):
            future = submit(*args, **kwargs)
            jobs.append(asyncio.wrap_future(future))
            return future

        monkeypatch.setattr(pool.executor, "submit", track)
        workers = [pool.reserve(ITEM, metrics=None) for _ in range(SLOTS)]
        try:
            for n, worker in enumerate(workers):
                worker.start()
                worker.offer("caller", bytes([n, 0]))
            async with asyncio.timeout(3):
                assert all(await asyncio.gather(*(asyncio.to_thread(e.wait, 2) for e in entered)))
                for worker in workers:
                    worker.task.cancel()
                await asyncio.wait({worker.task for worker in workers})
                assert not pool._workers
                for _ in range(20):
                    assert pool.reserve(ITEM, metrics=None) is None
                assert len(jobs) == SLOTS
                release.set()
                await asyncio.gather(*jobs)
                assert pool.reserve(ITEM, metrics=None) is not None
        finally:
            release.set()
            await pool.close()

    monkeypatch.setattr(recording.Encoder, "push", stalled)
    asyncio.run(run())
