"""Local qualification: actual writer, reconciliation and reads against synthetic Cosmos."""

import asyncio
import gc
import json
import random
import statistics
import struct
import time
from collections import Counter
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import datetime, timedelta
from functools import partial
from itertools import pairwise
from types import SimpleNamespace

import pytest
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from fastapi import WebSocket

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.adapters.text_history_repository import TextHistoryRepository
from caller_runtime.api import voice as voice_api
from caller_runtime.api.records import PATH, create_router
from caller_runtime.api.voice import AudioFlow
from caller_runtime.domain.conversation import TestAuthority
from caller_runtime.domain.latency import Latency
from caller_runtime.observability import Telemetry
from caller_runtime.services import conversation as conversation_service
from caller_runtime.services.idle_question import IdleQuestion
from caller_runtime.services.record_writer import MAX_PENDING, RecordWriter
from caller_runtime.services.speech_parts import greeting_parts
from caller_runtime.services.text_conversation import TextConversationService, TurnRecording
from tests.contract.test_status_endpoint import AUTH, Workload, build, counting
from tests.contract.test_text_endpoint import (
    admission_case as admission_case,
)
from tests.contract.test_text_endpoint import (
    authority_store as authority_store,
)
from tests.contract.test_text_endpoint import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.contract.test_text_endpoint import (
    signed_test_permit as signed_test_permit,
)
from tests.contract.test_text_endpoint import (
    text_execution_case as text_execution_case,
)
from tests.contract.test_text_endpoint import text_runtime
from tests.record_doubles import RecordStore, assert_content_free
from tests.unit.test_metrics import measured as measured
from tests.unit.test_record_telemetry import counts as metric_counts
from tests.unit.test_record_writer import anyio_backend as anyio_backend
from tests.unit.test_record_writer import start


def pair(store, name, **options):
    replica = store.replica(name)
    repo = RecordRepository(container=replica, utc_now=store.clock.utc_now)
    return replica, repo, RecordWriter(repo, utc_now=store.clock.utc_now, **options)


@pytest.fixture
async def virtual(monkeypatch):
    """Advance asyncio deadlines, pacing, and Cosmos time together, not perf_counter_ns."""
    store = RecordStore()
    loop = asyncio.get_running_loop()
    epoch = loop.time()
    with monkeypatch.context() as patch:
        patch.setattr(loop, "time", lambda: epoch + store.clock.monotonic())
        yield store


@pytest.fixture
def conversation_clock(virtual):
    return virtual.clock


class AuthorityStore:
    """One JSON item, without the contract double's deep-copied audit trail per operation."""

    version = 0

    async def read_item(self, item, partition_key, *, initial_headers):
        assert item == partition_key == "browser-test-authority-v1"
        assert initial_headers["x-ms-consistency-level"] == "Strong"
        if not self.version:
            raise CosmosHttpResponseError(status_code=404)
        return json.loads(self.content)

    async def create_item(self, body, **kwargs):
        if self.version:
            raise CosmosHttpResponseError(status_code=409)
        return self._commit(body)

    async def replace_item(self, item, body, *, etag, match_condition, **kwargs):
        assert item == body["id"] == "browser-test-authority-v1"
        assert match_condition == MatchConditions.IfNotModified
        if etag != f'"cosmos-{self.version}"':
            raise CosmosHttpResponseError(status_code=412)
        return self._commit(body)

    def _commit(self, body):
        self.version += 1
        self.content = json.dumps({**body, "_etag": f'"cosmos-{self.version}"'})
        return json.loads(self.content)


@pytest.fixture
def timed_text(
    reviewed_runtime_options,
    signed_test_permit,
    admission_case,
    text_execution_case,
    runtime_revision_v2,
    virtual,
    monkeypatch,
):
    def build_runtime(records):
        # Start each flow's fractional credit clock at exactly zero on both sides.
        clock = virtual.clock
        start_ns = clock.monotonic_ns()
        monkeypatch.setattr(
            voice_api,
            "AudioFlow",
            partial(AudioFlow, monotonic=lambda: (clock.monotonic_ns() - start_ns) / 1e9),
        )
        requests, controls = text_execution_case[3:5]
        requests.clear()
        runtime, history, _ = text_runtime(
            reviewed_runtime_options,
            signed_test_permit,
            AuthorityStore(),
            text_execution_case,
            runtime_revision_v2,
            records,
        )
        return runtime, history, admission_case[4], requests, controls

    return build_runtime


async def advance(store, seconds):
    # Yield to all four workers and timer callbacks between clock ticks.
    for _ in range(round(seconds * 100)):
        store.clock.advance(0.01)
        for _ in range(3):
            await asyncio.sleep(0)


@asynccontextmanager
async def running(store, writer):
    writer.start()
    try:
        yield
    finally:
        closing = asyncio.create_task(writer.close())
        while not closing.done():
            await advance(store, 0.01)
        await closing


def peak(store, operation=None):
    times = [a.time for a in store.attempts if operation is None or a.operation == operation]
    left = maximum = 0
    for right, tick in enumerate(times):
        while times[left] + 1 <= tick:
            left += 1
        maximum = max(maximum, right - left + 1)
    assert 0 < maximum <= 20
    return maximum


def write_sizes(versions):
    return [len(json.dumps(v.document, separators=(",", ":")).encode()) for v in versions]


def visibility(store, versions):
    epoch = store.clock.utc_now().timestamp() - store.clock.monotonic()
    for previous, update in pairwise(versions):
        if previous.document["running"]:
            deadline = datetime.fromisoformat(previous.document["dueAt"]).timestamp() - epoch
            assert update.visible_at < deadline, "missed liveness deadline"


class OfferedWork:
    """Observe offers before buffering and compare them with Cosmos versions after drain."""

    def __init__(self):
        self.starts = set()
        self.checkpoints = set()
        self.superseded = set()
        self.sweeps = self.sweeps_done = 0
        self.models = 0

    def watch(self, writer):
        enqueue, dispatch = writer.enqueue, writer._dispatch

        def offer(job):
            if job.kind in ("create", "running"):
                self.starts.add(job.observer.nonce)
            elif job.kind == "periodic":
                # Only an older checkpoint still pending for this turn is superseded.
                nonce = job.observer.nonce
                self.checkpoints.add((nonce, job.sequence))
                for old in writer._queue:
                    if old.kind == "periodic" and old.observer is job.observer:
                        self.superseded.add((nonce, old.sequence))
            elif job.kind == "sweep":
                self.sweeps += 1
            elif job.kind == "model":
                self.models += 1
            enqueue(job)

        async def dispatched(job, budget):
            await dispatch(job, budget)
            if job.kind == "sweep":
                # A competing write can make the sweep unnecessary; no commit is due.
                self.sweeps_done += 1

        writer.enqueue, writer._dispatch = offer, dispatched

    def reconcile(self, store, writers, expected, metrics):
        assert len(self.starts) == expected
        admitted, finished, persisted = set(), set(), set()
        commits = sweeps = models = 0
        for versions in store._versions.values():
            for version in versions:
                commits += 1
                row = version.document
                if row["kind"] == "model":
                    models += 1
                    continue
                nonce = row["turnId"]
                if row.get("endReason") in ("runtime_restart", "idle"):
                    sweeps += 1
                elif row["sequence"] == 1:
                    assert nonce not in admitted
                    admitted.add(nonce)
                elif not row["running"]:
                    assert nonce not in finished
                    finished.add(nonce)
                else:
                    persisted.add((nonce, row["sequence"]))
        assert finished <= admitted <= self.starts
        # A failed admission cancels its dependent snapshots: one loss for that
        # turn/session, not a loss for every transition it could no longer apply.
        due = {p for p in self.checkpoints - self.superseded if p[0] in admitted}
        assert persisted <= due
        lost = expected - len(finished) + len(due - persisted) + self.sweeps - self.sweeps_done
        assert models <= self.models
        lost += self.models - models
        print(
            "turns offered/completed, checkpoints offered/superseded/due/persisted,",
            "sweeps offered/done/committed, logical losses",
            expected,
            len(finished),
            len(self.checkpoints),
            len(self.superseded),
            len(due),
            len(persisted),
            self.sweeps,
            self.sweeps_done,
            sweeps,
            lost,
            "model summaries offered/committed",
            self.models,
            models,
        )
        totals = sum((w.counts for w in writers), Counter())
        assert totals["written"] == metrics["written"] == commits
        assert totals["dropped"] == metrics["dropped"] == lost
        assert totals["failed"] == metrics["failed"]


async def paired_turn(store, writer, index, age, release):
    """Run the scheduled text transition, not extra traffic, with and without recording."""
    question = f"question-{index}-{age}"

    async def run(records):
        calls, events = [], []
        service = text_service(
            store, records, calls, session=(index, age), release=release, goodbye=age == 49
        )

        async def emit(event):
            events.append((event["type"], event.get("text")))

        result = await service.run(
            SimpleNamespace(actor_key="sentinel-private"),
            text=question,
            conversation_id=None,
            emit=emit,
        )
        assert result.completed
        return events, calls

    disabled, enabled = await asyncio.gather(run(None), run(writer))
    assert enabled == disabled
    assert enabled == ([("conversation", None), ("text.completed", question)], [question])


class SyntheticLive:
    """One synthetic Live segment. Delegate each capture and speak each model reply."""

    def __init__(self):
        self.current = self
        self.intent = SimpleNamespace(generation=1)
        self.events = asyncio.Queue()
        self.audio, self.replies = [], []

    async def next_event(self):
        return 1, await self.events.get()

    async def send_audio(self, pcm):
        self.audio.append(pcm)
        self.events.put_nowait(
            {
                "type": "session.delegation.created",
                "delegation": {"id": f"request-{len(self.audio)}", "target": "client"},
            }
        )

    async def append_context(self, delegation, text):
        self.replies.append((delegation, text))
        self.events.put_nowait(
            {
                "type": "session.output_transcript.delta",
                "delta": text,
                "start_ms": 0,
                "end_ms": 20,
            }
        )
        pcm = struct.pack("<h", 1000 + len(self.replies)) * 480
        self.events.put_nowait({"type": "session.output_audio.delta", "pcm": pcm})


class TimedLive(SyntheticLive):
    def __init__(self, clock_ns):
        super().__init__()
        self.clock_ns = clock_ns
        self.delivered = []

    async def send_audio(self, pcm):
        await super().send_audio(pcm)
        self.delivered.append(self.clock_ns())


class VoiceSession:
    """Test-only permit, admission and executor ports for the actual WebSocket handler."""

    working = context_limit = ended = False

    def __init__(self, store, key, records):
        self.store, self.records = store, records
        self.policy = self.admission = self
        self.snapshot = SimpleNamespace(revision_number=1)
        expiry = store.clock.utc_now() + timedelta(minutes=2)
        self.slot = SimpleNamespace(
            mode="speech",
            session_id=key,
            generation=1,
            owner_epoch=1,
            revision_id="revision",
            active_agent_id="welcome",
            auth_expires_at=expiry,
            expires_at=expiry,
            idle_expires_at=expiry,
        )
        self.speech_segments = SyntheticLive()
        self.calls, self.observations = [], []
        self.request = None
        self.delegations = set()
        self.timing = conversation_service.TurnTiming("speech", log=lambda *_, **__: None)
        self.idle_question = IdleQuestion()

    async def send_timing(self, emit):
        assert self.timing.take() == []

    async def verify(self, raw):
        return SimpleNamespace(
            request_id=raw,
            actor_key=raw,
            mode="speech",
            recording_requested=False,
            caller_sha256=None,
            admission_deadline_utc=self.store.clock.utc_now() + timedelta(seconds=10),
        )

    async def start(self, permit, *, emit):
        assert permit.request_id == self.slot.session_id
        return self

    async def check_output(self, key, epoch, *, generation):
        assert (key, epoch, generation) == (self.slot.session_id, 1, 1)

    async def watch(self, key, epoch, *, stopped, observed):
        await stopped.wait()

    async def renew_idle(self, key, epoch, *, generation):
        return self.slot

    def observe(self, records, key, *, new):
        self.observations.append((records, key, new))
        if records:
            return records.begin(start(self.store, key), new=new)

    async def greeting_text(self, mode, budget, *, limit=None):
        self.calls.append("greeting")
        return "Welcome."

    def record_greeting(self, text):
        assert text == "Welcome."

    async def leave_welcome(self, emit):
        pass

    async def accept_transcript(self, event, **kwargs):
        pass

    def after_request(self, generation, end_ms):
        return True

    def interrupt_speech(self):
        pass

    async def submit_delegation(self, segment, event, **kwargs):
        request = event["delegation"]["id"]
        duplicate = request in self.delegations
        if not duplicate:
            self.delegations.add(request)
            self.request = request
        return SimpleNamespace(duplicate=duplicate)

    async def process_next(self, *, emit):
        if self.request is None:
            return False
        request, self.request = self.request, None
        self.calls.append(request)
        await self.speech_segments.append_context(request, f"Answer {request}.")
        return False

    def fence(self):
        self.ended = True

    async def close(self, **kwargs):
        return True


class VoiceClient:
    def __init__(self, group, store, key, writer):
        self.key = key
        self.started = store.clock.utc_now()
        self.session = VoiceSession(store, key, writer)
        self.inbox = asyncio.Queue()
        self.output = []
        self.inbox.put_nowait({"type": "websocket.connect"})
        self.control(type="authenticate", requestId=key, permit=key)
        router = voice_api.create_router(
            service=self.session,
            workload_identity=Workload(),
            permits=self.session,
            telemetry=SimpleNamespace(event=lambda *args, **kwargs: None),
            utc_now=store.clock.utc_now,
        )
        socket = WebSocket(
            {
                "type": "websocket",
                "app": SimpleNamespace(state=SimpleNamespace()),
                "scheme": "wss",
                "query_string": b"",
                "subprotocols": [voice_api.SUBPROTOCOL],
                "headers": [(b"authorization", AUTH["Authorization"].encode())],
            },
            self.inbox.get,
            self.receive,
        )
        self.handler = group.create_task(router.routes[0].endpoint(socket))

    def control(self, **event):
        self.inbox.put_nowait({"type": "websocket.receive", "text": json.dumps(event)})

    async def receive(self, message):
        if "bytes" in message:
            frame = message["bytes"]
            _, generation, sequence = struct.unpack(">BII", frame[:9])
            self.control(
                type="audio.played",
                sessionId=self.key,
                sequence=sequence,
                generation=generation,
                audioSequence=sequence,
            )
            self.output.append(frame)
        elif "text" in message:
            event = json.loads(message["text"])
            if event["type"] == "ready":
                # The virtual clock advances between paired runs. Compare relative expiries.
                for field in ("expiresAt", "idleExpiresAt"):
                    event[field] = datetime.fromisoformat(event[field]) - self.started
                    assert event[field] == timedelta(minutes=2)
            if event["type"] == "ended":
                assert event.pop("correlationId")
            self.output.append(event)
        else:
            self.output.append(message)

    def capture(self, sequence):
        frame = struct.pack(">BII", 1, 1, sequence) + struct.pack("<h", sequence) * 480
        self.inbox.put_nowait({"type": "websocket.receive", "bytes": frame})

    async def timed_capture(self, store, sequence, pcm):
        provider = self.session.speech_segments
        frame = struct.pack(">BII", 1, 1, sequence) + pcm
        before = provider.clock_ns()
        self.inbox.put_nowait({"type": "websocket.receive", "bytes": frame})
        await advance(store, 0.05)
        assert len(provider.delivered) == sequence and provider.audio[-1] == pcm
        return provider.delivered[-1] - before

    def stop(self, captures=50):
        self.control(type="stop", sessionId=self.key, sequence=captures + 2)

    def completed(self, expected_audio=None):
        assert self.handler.done()
        self.handler.result()
        provider = self.session.speech_segments
        assert self.session.observations == [(self.session.records, self.key, True)]
        assert self.output[0]["type"] == "websocket.accept" and self.output[1]["type"] == "ready"
        assert self.output[-1] == {"type": "websocket.close", "code": 1000, "reason": "stopped"}
        ended = self.output[-2]
        assert (ended["type"], ended["code"], ended["cleanupStatus"]) == (
            "ended",
            "stopped",
            "complete",
        )
        if expected_audio is None:
            expected_audio = [struct.pack("<h", n) * 480 for n in range(1, 51)]
        requests = [f"request-{n}" for n in range(1, len(expected_audio) + 1)]
        assert self.session.calls == ["greeting", *requests]
        assert provider.audio == expected_audio
        (greeting,) = greeting_parts("Welcome.")
        assert provider.replies == [(None, greeting)] + [(r, f"Answer {r}.") for r in requests]
        controls = [e for e in self.output if isinstance(e, dict)]
        assert [e["fragment"] for e in controls if e["type"] == "transcript.delta"] == [
            text for _, text in provider.replies
        ]
        assert [e for e in self.output if isinstance(e, bytes)] == [
            struct.pack(">BII", 1, 1, n) + struct.pack("<h", 1000 + n) * 480
            for n in range(1, len(expected_audio) + 2)
        ]
        return self.output, self.session.calls, provider.audio, provider.replies


@pytest.mark.anyio
@pytest.mark.parametrize("cycles", [4, 7], ids=["steady", "overload"])
async def test_staggered_two_replica_pressure(virtual, cycles, monkeypatch, measured):
    store = virtual
    monkeypatch.setattr(voice_api, "AudioFlow", partial(AudioFlow, monotonic=store.clock.monotonic))
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    replicas = [pair(store, name, telemetry=telemetry) for name in ("a", "b")]
    writers = [w for _, _, w in replicas]
    work = OfferedWork()
    sessions = 120 if cycles == 4 else 300
    period = 12 if cycles == 4 else 7
    waits = range(2, cycles * period, period)
    resumes = range(period, cycles * period + 1, period)
    voice, text, backlog = {}, {}, []
    finishing = []
    answers = frames = completed = 0

    def begin(index, age):
        writer = writers[1 - index % 2]
        if cycles == 4:
            return writer.begin(start(store, f"t{index}", "text"), new=not age)
        release = asyncio.Event()
        return release, asyncio.create_task(paired_turn(store, writer, index, age, release))

    def finish(turn, goodbye=False):
        if cycles == 4:
            if goodbye:
                turn.end("goodbye")
            else:
                turn.waiting()
        else:
            release, task = turn
            release.set()
            finishing.append(task)

    async with AsyncExitStack() as stack, asyncio.TaskGroup() as handlers:
        stack.callback(telemetry.close)
        for replica, _, writer in replicas:
            work.watch(writer)
            replica.propagation_delay = 0.2
            replica.failures.append(429)
            await stack.enter_async_context(running(store, writer))
        if cycles == 7:
            # Offset the arrivals from the writer's automatic quarter-second tick.
            await advance(store, 0.1)
        for second in range(sessions + 50):
            stopping = None
            if second >= 50:
                leaving = voice.pop(second - 50)
                if cycles == 7:
                    stopping = leaving
                    for client in stopping:
                        client.stop()
                else:
                    leaving.end("stopped")
                finish(text.pop(second - 50), goodbye=True)
            if second < sessions:
                writer = writers[second % 2]
                key = f"v{second}"
                if cycles == 7:
                    voice[second] = [VoiceClient(handlers, store, key, w) for w in (None, writer)]
                else:
                    voice[second] = writer.begin(start(store, key), new=True)
                text[second] = begin(second, 0)
            if cycles == 7:
                for index, clients in voice.items():
                    for client in clients:
                        client.capture(second - index + 1)
                    frames += 1
            for age in waits:
                if (i := second - age) in text:
                    finish(text[i])
            for age in resumes:
                if (i := second - age) in text:
                    text[i] = begin(i, age)
            if cycles == 7:
                # Run ready and stop at the scheduled instant, before tick(). Otherwise
                # the handler's scheduling delay can add a fifth checkpoint at +50 s.
                arriving = voice.get(second, ())
                for _ in range(20):
                    if all(c.session.observations for c in arriving) and (
                        not stopping or all(c.handler.done() for c in stopping)
                    ):
                        break
                    await asyncio.sleep(0)
                else:
                    pytest.fail("Voice start/stop did not settle at the session boundary")
            for writer in writers:
                writer.tick()
                assert len(writer._queue) <= MAX_PENDING and len(writer._busy) <= 4
            await advance(store, 1)
            if stopping:
                disabled, enabled = stopping
                assert enabled.completed() == disabled.completed()
                completed += 1
            for task in finishing:
                assert task.done()
                await task
                answers += 1
            finishing.clear()
            if 50 <= second < sessions:
                assert len(voice) == len(text) == 50
                backlog.append(sum(len(w._queue) + len(w._busy) for w in writers))
        await advance(store, 22)
        assert all(w._empty.is_set() for w in writers)
    totals = sum((w.counts for w in writers), Counter())
    work.reconcile(store, writers, sessions * (cycles + 2), Counter(metric_counts(reader)))
    print(
        "cycles, demand/s, peak, max backlog, results",
        cycles,
        8 + 2 * cycles,
        peak(store),
        max(backlog),
        totals,
    )
    if cycles == 7:
        assert all(seq <= 5 for _, seq in work.checkpoints)
        # Under overload competing sweeps may target the same ETag. Only one
        # succeeds; the loser needn't retry if the new version is already final.
        updates = [
            (key, data["etag"]) for op, key, data in store._container.calls if op == "replace"
        ]
        conflicts = len(updates) - len(set(updates))
        assert totals["written"] == sum(map(len, store._versions.values()))
        assert len(store.attempts) == totals["written"] + 2 + conflicts
        assert 2 <= totals["retry"] <= 2 + conflicts
        assert totals["dropped"] > 0 and max(backlog) > 100
        assert answers == sessions * (cycles + 1)
        assert completed == sessions and frames == sessions * 50
        assert any(key.startswith("v") for key in store._versions)
        print("paired text answers, voice sessions, frames", answers, completed, frames)
        print("competing writes", conflicts)
        return
    assert totals["retry"] == 2
    assert len(store.attempts) == totals["written"] + totals["retry"]
    assert max(backlog) < 20 and max(backlog[-20:]) <= max(backlog[:20])
    assert not totals["dropped"] and not totals["sweep"]
    assert totals["written"] == sessions * 16
    assert len(store._versions) == sessions * 2
    delays = []
    costs = {"voice": [], "text": []}
    for key, versions in store._versions.items():
        assert len(versions) == (6 if key.startswith("v") else 10)
        sizes = write_sizes(versions)
        assert max(sizes) <= 32 * 1024
        costs[versions[0].document["channels"][0]].append(sum(sizes))
        assert [v.document["status"] for v in versions].count("ended") == 1
        assert versions[-1].document["status"] == "ended"
        visibility(store, versions)
        for row in versions:
            stamp = datetime.fromisoformat(row.document["lastCheckpointAt"])
            age = (store.clock.utc_now() - stamp).total_seconds()
            delays.append(row.visible_at + age - store.clock.monotonic())
    print("max visibility delay (s)", max(delays))
    for channel, totals_bytes in costs.items():
        assert len(totals_bytes) == sessions
        print(
            channel,
            "committed bytes per conversation, min/max",
            min(totals_bytes),
            max(totals_bytes),
        )


@pytest.mark.anyio
async def test_checkpoint_loss_excludes_supersession_retry_and_losing_sweep(virtual, measured):
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    first, _, writer = pair(virtual, "first", telemetry=telemetry)
    second, _, rival = pair(virtual, "second", telemetry=telemetry)
    work = OfferedWork()
    work.watch(writer)
    work.watch(rival)
    async with AsyncExitStack() as stack:
        stack.callback(telemetry.close)
        await stack.enter_async_context(running(virtual, writer))
        await stack.enter_async_context(running(virtual, rival))
        voice = writer.begin(start(virtual), new=True)
        await advance(virtual, 1)
        first.failures.extend([503, 503])
        for seconds in (9, 10):
            virtual.clock.advance(seconds)
            writer.tick()
        await advance(virtual, 1)
        assert len(virtual.attempts) == 3 and writer.counts["retry"] == 1
        virtual.clock.advance(8.9)
        voice.end("stopped")
        virtual.clock.advance(0.1)
        first.commit_delay, second.commit_delay = 0.1, 0.25
        await rival.sweep()
        await advance(virtual, 1)
    assert len(virtual.attempts) == 5 and len(virtual._versions["v"]) == 2
    assert virtual._versions["v"][-1].document["endReason"] == "stopped"
    assert metric_counts(reader) == {"written": 2, "failed": 1, "dropped": 1}
    work.reconcile(virtual, [writer, rival], 1, Counter(metric_counts(reader)))


@pytest.mark.anyio
async def test_synchronized_bursts(virtual):
    store = virtual
    writers = [pair(store, name)[2] for name in ("a", "b")]
    async with running(store, writers[0]), running(store, writers[1]):
        turns = [writers[i % 2].begin(start(store, f"v{i}"), new=True) for i in range(100)]
        await advance(store, 7)
        assert len(store._versions) == 100 and all(w._empty.is_set() for w in writers)
        for turn in turns:
            turn.end("stopped")
        await advance(store, 7)
        assert all(w._empty.is_set() and not w.counts["dropped"] for w in writers)
        for index, (operation, origin) in enumerate((("create", 0), ("replace", 7))):
            commits = [rows[index].visible_at - origin for rows in store._versions.values()]
            assert max(commits) <= 20
            print(
                "burst, drain seconds, combined peak",
                operation,
                max(commits),
                peak(store, operation),
            )
        assert len(store.attempts) == 200


@pytest.mark.anyio
@pytest.mark.parametrize("pressure,commit,lag", [(90, 0, 2), (6, 0.3, 18), (30, 0, 20)])
async def test_visibility_under_pressure_and_competing_sweeps(virtual, pressure, commit, lag):
    from caller_runtime.services.record_queries import live

    store = virtual
    replica, local, writer = pair(store, "a")
    _, other, sweeper = pair(store, "b")
    async with running(store, writer), running(store, sweeper):
        turn = writer.begin(start(store), new=True)
        await advance(store, 9.99)
        for i in range(pressure):
            writer.begin(start(store, f"other{i}"), new=True)
        replica.commit_delay, replica.propagation_delay = commit, lag
        await advance(store, 0.01)
        writer.tick()
        await advance(store, 19.99)
        versions = store._versions["v"]
        assert len(versions) >= 2 and versions[1].visible_at - lag < 30
        if lag == 20:
            with pytest.raises(AssertionError, match="missed liveness"):
                visibility(store, versions[:2])
        else:
            visibility(store, versions[:2])
        await advance(store, 0.01)
        a, b, first, second, _, _ = await asyncio.gather(
            live(local, store.clock.utc_now),
            live(other, store.clock.utc_now),
            local.load("v"),
            other.load("v"),
            writer.sweep(),
            sweeper.sweep(),
        )
        assert "v" in {r["id"] for r in a.data}
        assert ("v" in {r["id"] for r in b.data}) == (lag < 20)
        if lag < 20:
            assert all(
                r.record.effective(store.clock.utc_now()).status == "active"
                for r in (first, second)
            )
            assert not writer.counts["dropped"] and not sweeper.counts["sweep"]
        turn.end("stopped")
        await advance(store, 6)


@pytest.mark.anyio
@pytest.mark.parametrize("lag", [0.25, 3])
async def test_conditional_retry_waits_for_the_other_replicas_waiting_write(virtual, lag):
    store = virtual
    a, _, first = pair(store, "a")
    b, _, second = pair(store, "b")
    reads = []
    read = b.read_item

    async def observed(**kwargs):
        document = await read(**kwargs)
        reads.append(document["_etag"])
        return document

    b.read_item = observed
    async with running(store, first), running(store, second):
        turn = first.begin(start(store, "chat", "text"), new=True)
        await advance(store, 1)
        a.propagation_delay = lag
        turn.waiting("lost_client")
        await advance(store, 0.15)
        started = store.clock.monotonic()
        continuation = second.begin(start(store, "chat", "text"), new=False)
        continuation.waiting("internal_error")
        await advance(store, 0.2)
        assert len(reads) >= 2 and len(set(reads)) == 1
        assert len(store.attempts) == 3  # create, waiting, stale replace (412)
        await advance(store, 1.85)
        assert second._empty.is_set()
        assert all(a.operation == "replace" and a.time - started < 2 for a in store.attempts[2:])
        versions = store._versions["chat"]
        if lag > 2:
            assert second.counts == Counter(failed=1, dropped=1)
            assert len(versions) == 2 and len(store.attempts) == 3
        else:
            assert second.counts == Counter(written=2, running=1, waiting=1, retry=1)
            assert len(versions) == 4 and len(store.attempts) == 5
            assert [row["code"] for row in versions[-1].document["failedTurns"]] == [
                "lost_client",
                "internal_error",
            ]


@pytest.mark.anyio
async def test_unresolved_turn_when_one_clock_tick_crosses_the_deadline(virtual):
    _, _, writer = pair(virtual, "a")
    async with running(virtual, writer):
        writer.begin(start(virtual, "pending", "text"), new=False).waiting()
        await advance(virtual, 1.95)
        assert not writer.counts
        virtual.clock.advance(0.1)
        await advance(virtual, 0.02)
        assert writer.counts == Counter(unresolved=1, dropped=1)
        assert writer._empty.is_set() and not virtual.attempts


@pytest.mark.anyio
async def test_cost_of_short_intervals_and_retry(virtual):
    replica, _, writer = pair(virtual, "a")
    replica.failures.append(429)
    async with running(virtual, writer):
        for interval in range(3):
            writer.begin(start(virtual, "text", "text"), new=not interval).waiting()
            await advance(virtual, 31)
            await writer.sweep()
            await advance(virtual, 1)
    versions = virtual._versions["text"]
    sizes = write_sizes(versions)
    assert len(sizes) == 9 and max(sizes) <= 32 * 1024
    assert writer.counts == Counter(create=1, running=2, waiting=3, sweep=3, written=9, retry=1)
    assert len(virtual.attempts) == 10
    print("three intervals: bytes, attempts/s peak, counts", sizes, peak(virtual), writer.counts)


def test_store_unavailable_does_not_disable_status():
    async def unavailable():
        raise RuntimeError("sentinel-private")

    client, _, _ = build(counting()[0])
    client.app.include_router(
        create_router(
            workload_identity=Workload(),
            repository=unavailable,
            utc_now=RecordStore().clock.utc_now,
        )
    )
    query = {"from": "2026-12-01T00:00:00Z", "to": "2026-12-02T00:00:00Z"}
    with client:
        for suffix, params in (
            ("", query),
            ("/c1", {}),
            ("/aggregates", query | {"bucket": "hour"}),
            ("/live", {}),
        ):
            before = time.perf_counter()
            response = client.get(PATH + suffix, params=params, headers=AUTH)
            assert time.perf_counter() - before < 5
            assert response.status_code == 503
            assert response.json() == {"error": {"code": "records_unavailable"}}
        assert client.get("/v1/status", headers=AUTH).status_code == 200


def p95(values, expected):
    assert len(values) == expected and min(values) > 0
    return sorted(values)[(95 * expected - 1) // 100]


def text_service(store, records, calls, *, session=None, release=None, goodbye=True):
    class Controller:
        timing = conversation_service.TurnTiming("text", log=lambda *_, **__: None)

        async def while_allowed(self, identifier, work):
            return await work

        def observe(self, records, key, *, new):
            if records:
                if session:
                    index, age = session
                    key, new = f"t{index}", not age
                return records.begin(start(store, key, "text"), new=new)

        async def submit_text(self, identifier, text):
            calls.append(text)

        async def process_next(self, *, emit):
            if release:
                await release.wait()
            await emit({"type": "text.completed", "text": calls[-1]})
            return False

        async def close(self, **kwargs):
            pass

    async def admit(permit, emit, *, text_id=None):
        controller = Controller()
        controller.policy = controller.admission = controller
        controller.slot = SimpleNamespace(session_id="synthetic-call")
        controller.at_goodbye = goodbye
        return controller

    async def save(*args, **kwargs):
        pass

    service = TextConversationService(
        runtime=SimpleNamespace(start=admit, records=records),
        history=save,
        telemetry=SimpleNamespace(),
        utc_now=store.clock.utc_now,
    )
    service._save = save
    return service


@pytest.mark.anyio
async def test_latency_samples_include_provider_admission_and_conditional_save(
    virtual, timed_text, measured, monkeypatch
):
    # Advance a separate sample clock *inside* the dependencies. A stopwatch ending
    # at parsing, before reservation or before the conditional save cannot pass.
    ticks = 0
    order, create, replace, send = (
        TestAuthority.next_order,
        TextHistoryRepository.create,
        TextHistoryRepository.replace,
        SyntheticLive.send_audio,
    )

    def reserve(*args, **kwargs):
        nonlocal ticks
        result = order(*args, **kwargs)
        ticks += 11
        return result

    async def save(operation, *args, **kwargs):
        nonlocal ticks
        result = await operation(*args, **kwargs)
        ticks += 23
        return result

    async def deliver(*args, **kwargs):
        nonlocal ticks
        await send(*args, **kwargs)
        ticks += 41

    monkeypatch.setattr(TestAuthority, "next_order", reserve)

    async def first_save(*args, **kwargs):
        return await save(create, *args, **kwargs)

    async def conditional_save(*args, **kwargs):
        return await save(replace, *args, **kwargs)

    monkeypatch.setattr(TextHistoryRepository, "create", first_save)
    monkeypatch.setattr(TextHistoryRepository, "replace", conditional_save)
    monkeypatch.setattr(SyntheticLive, "send_audio", deliver)
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    try:
        _, (disabled, disabled_frames) = await traffic(
            RecordStore(clock=virtual.clock),
            None,
            0,
            telemetry,
            reader,
            timed_text,
            clock_ns=lambda: ticks,
        )
        _, (turns, frames) = await traffic(
            virtual, "healthy", 0, telemetry, reader, timed_text, clock_ns=lambda: ticks
        )
    finally:
        telemetry.close()
    assert disabled == [23] * 24
    assert turns == [34] * 24
    assert disabled_frames == frames == [41] * 240


async def traffic(
    store,
    mode,
    seed,
    telemetry,
    reader,
    timed_text,
    *,
    clock_ns=time.perf_counter_ns,
    turn_timing=False,
):
    replica = store.replica("traffic")
    runtime, history, permit, requests, controls = timed_text(
        SimpleNamespace(replica=lambda name: replica) if mode else None
    )
    work = OfferedWork()
    if mode:
        # Metrics accumulate across runs; the reader has no data before the first write.
        previous = Counter(metric_counts(reader)) if reader.get_metrics_data() else Counter()
    rng = random.Random(seed)
    samples, frames, events, audio = [], [], [], []
    if mode == "delayed":
        replica.commit_delay = 3
    if mode in ("failed", "recovering"):
        replica.failures.extend([503] * 200)

    async def emit(event):
        events.append(event)

    async with (
        runtime.running(telemetry),
        AsyncExitStack() as cleanup,
        asyncio.TaskGroup() as handlers,
    ):
        service = runtime._text_service(lambda: telemetry)
        writer = runtime.records
        if mode:
            work.watch(writer)

            async def drain_on_failure():
                if not writer._empty.is_set():
                    await advance(store, 35)

            cleanup.push_async_callback(drain_on_failure)
        if mode == "overloaded":
            for n in range(MAX_PENDING + 1):
                writer.begin(start(store, f"load{n}"), new=True).end("stopped")
            assert len(writer._queue) == MAX_PENDING
        voice = VoiceClient(handlers, store, "v", writer)
        voice.session.speech_segments = TimedLive(clock_ns)
        # Admit voice at the same instant as the first text turn, before the
        # writer's first timer can drain a deliberately full queue.
        for _ in range(20):
            if voice.session.observations:
                break
            await asyncio.sleep(0)
        assert voice.session.observations == [(writer, "v", True)]
        if mode == "overloaded":
            assert len(writer._queue) == MAX_PENDING
        key = None
        for i in range(24):
            if mode == "recovering" and i == 8:
                replica.failures.clear()
                recovered = store.clock.monotonic()
            question = str(rng.randrange(1000))
            granted = permit(i + 1)
            controls["reply"] = question
            if key is not None:
                controls["wire_actions"] = [("handover_2", {})]
            before = clock_ns()
            result = await service.run(
                granted,
                text=question,
                conversation_id=key,
                emit=emit,
                recording=TurnRecording(turn_timing=turn_timing),
            )
            samples.append(clock_ns() - before)
            assert result.completed
            doc = history.records[result.conversation_id]
            assert ("savedOrder" in doc) == bool(mode)
            if key is not None:
                assert result.conversation_id == key
                assert ("goodbyeOrder" in doc) == bool(mode)
            key = result.conversation_id if key is None else None
            for seq in range(10 * i + 1, 10 * i + 11):
                pcm = rng.randbytes(960)
                audio.append(pcm)
                frames.append(await voice.timed_capture(store, seq, pcm))
        voice.stop(len(audio))
        await advance(store, 0.25)
        voice_result = voice.completed(audio)
        replica.failures.clear()
        replica.commit_delay = 0
        await advance(store, 28)
        if mode:
            assert writer._empty.is_set(), (writer.counts, len(writer._busy), len(writer._queue))
    assert Counter(op for op, _, _ in history.calls if op != "read") == {
        "create": 12,
        "replace": 12,
    }
    assert len(requests) == 36
    assert sum(e["type"] == "text.completed" for e in events) == 24
    # Preserve identity relationships as well as event order across random IDs.
    ids = {}
    for event in events:
        for field in ("conversationId", "messageId"):
            if field in event:
                assert event[field]
                event[field] = ids.setdefault(event[field], len(ids))
    if mode:
        offered = 25 + (MAX_PENDING + 1 if mode == "overloaded" else 0)
        work.reconcile(store, [writer], offered, Counter(metric_counts(reader)) - previous)
    if mode == "healthy":
        assert not writer.counts["dropped"] and writer.counts["written"] == 52
        assert len(store._versions["model:text"]) == 1
    elif mode:
        assert writer.counts["dropped"] > 0
        if mode == "recovering":
            assert min(rows[0].visible_at for rows in store._versions.values()) - recovered < 30
    return (events, list(requests), voice_result), (samples, frames)


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["healthy", "delayed", "failed", "recovering", "overloaded"])
async def test_paired_latency_and_caller_parity(virtual, mode, measured, timed_text, capsys):
    assert time.get_clock_info("perf_counter").resolution < 0.0001
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    try:
        # A busy runner only adds time, so one round inside both limits is enough.
        # Only the timing comparison repeats: every other assertion holds in each round.
        for attempt in range(1, 7):
            paired = []
            for seed in range(5):
                # Collect cycles left by earlier runtimes before *each* side. GC
                # remains enabled throughout all measured turns and frames.
                gc.collect()
                baseline, disabled = await traffic(
                    RecordStore(clock=virtual.clock), None, seed, telemetry, reader, timed_text
                )
                gc.collect()
                observed, enabled = await traffic(
                    RecordStore(clock=virtual.clock), mode, seed, telemetry, reader, timed_text
                )
                assert observed == baseline
                paired.append(
                    tuple(
                        (p95(a, size) - p95(b, size)) / 1e6
                        for a, b, size in zip(enabled, disabled, (24, 240), strict=True)
                    )
                )
            turns, frames = zip(*paired, strict=True)
            # Show every round in passing runs too, so that a slow trend stays visible.
            with capsys.disabled():
                for path, values in (("turn", turns), ("frame", frames)):
                    assert len(values) == 5
                    spread = max(values) - min(values)
                    label = f"\n{mode} {path} round {attempt} paired p95 ms, spread"
                    print(label, values, spread)
            if statistics.median(turns) <= 3 and statistics.median(frames) <= 0.1:
                break
    finally:
        telemetry.close()
    # SC-003 turn budget amended to 3 ms on 2026-12-21 (research R9); frames stay at 0.1 ms.
    assert statistics.median(turns) <= 3
    assert statistics.median(frames) <= 0.1


class NoTiming:
    """A collector that does nothing, to compare the real one with."""

    def __init__(self, *_, **__):
        pass

    def __getattr__(self, name):
        return lambda *_, **__: [] if name == "take" else 0.0


@pytest.mark.anyio
async def test_turn_timing_adds_little_to_a_turn_and_a_frame(
    virtual, measured, timed_text, monkeypatch
):
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    collector = conversation_service.TurnTiming
    try:
        # A busy runner only adds time, so one round inside both limits is enough.
        # Only the timing comparison repeats: every other assertion holds in each round.
        for attempt in range(1, 4):
            turns, frames = [], []
            for seed in range(5):
                p95s = []
                for timing in (NoTiming, collector):
                    monkeypatch.setattr(conversation_service, "TurnTiming", timing)
                    gc.collect()
                    (events, _, _), samples = await traffic(
                        RecordStore(clock=virtual.clock),
                        None,
                        seed,
                        telemetry,
                        reader,
                        timed_text,
                        turn_timing=True,
                    )
                    sent = sum(event["type"] == "turn.timing" for event in events)
                    assert sent == (24 if timing is collector else 0)
                    p95s.append(
                        [p95(values, n) / 1e6 for values, n in zip(samples, (24, 240), strict=True)]
                    )
                (turn_without, frame_without), (turn_with, frame_with) = p95s
                turns.append(turn_with - turn_without)
                frames.append(frame_with - frame_without)
            print(f"round {attempt} added p95 ms per text turn and caller frame", turns, frames)
            if statistics.median(turns) <= 3 and statistics.median(frames) <= 0.1:
                break
    finally:
        telemetry.close()
    # The answer's frames, which the traffic above doesn't have, and the rest of a voice turn.
    for attempt in range(1, 4):
        voice = collector("speech", log=lambda *_, **__: None, allowed=(30, 8))
        voice.asked = True
        spoken, answered = [], []
        for n in range(240):
            voice.clock = lambda now=float(n + 1): now
            before = time.perf_counter_ns()
            voice.caller_words(n * 1000, n * 1000 + 500, generation=1)
            voice.delegated(f"task{n}", offset_ms=n * 1000 + 600, generation=1, arrived=n + 1.0)
            voice.step(f"task{n}", "welcome")
            voice.handed_over(f"task{n}")
            spoken.append(time.perf_counter_ns() - before)
            before = time.perf_counter_ns()
            voice.audio_sent(voice.audio_received())
            answered.append(time.perf_counter_ns() - before)
            (event,) = voice.take()
            assert event["delegated"] and event["totalMs"] is not None
        voice_turn, answer_frame = p95(spoken, 240) / 1e6, p95(answered, 240) / 1e6
        print(f"round {attempt} p95 ms per voice turn and answer frame", voice_turn, answer_frame)
        if voice_turn <= 3 and answer_frame <= 0.1:
            break
    assert statistics.median(turns) <= 3 and voice_turn <= 3
    assert statistics.median(frames) <= 0.1 and answer_frame <= 0.1


@pytest.mark.anyio
async def test_seven_day_read_latency():
    store = RecordStore()
    replica, repo, _ = pair(store, "index")
    now = store.clock.utc_now
    start_time = now()
    for index in range(7 * 24 * 100):
        record = start(store, f"v{index}")
        record = record.add_latency(Latency.of("audible", 100 + index, estimated=False))
        record = record.finish(now(), "stopped", record.facts)
        await repo.save(record, mutation_id=f"{index:032x}")
        store.clock.advance(36)
    # Model a pre-sorted Cosmos range index, not a Python sort/deepcopy of every document per page.
    rows = list(reversed(store._container.records.values()))

    async def indexed(query, *, parameters, **kwargs):
        assert "ORDER BY c.startedAt DESC, c.id DESC" in query
        columns = query.removeprefix("SELECT ").partition(" FROM c ")[0]
        keys = [column.removeprefix("c.") for column in columns.split(", ")]
        for row in rows:
            yield row if columns == "VALUE c" else {key: row[key] for key in keys if key in row}

    replica.query_items = indexed

    async def repository():
        return repo

    client, _, _ = build(counting()[0])
    client.app.include_router(
        create_router(workload_identity=Workload(), repository=repository, utc_now=now)
    )
    query = {
        "from": start_time.isoformat().replace("+00:00", "Z"),
        "to": now().isoformat().replace("+00:00", "Z"),
    }
    with client:
        for path, params, limit in (
            (PATH, query | {"pageSize": "100"}, 1),
            (PATH + "/aggregates", query | {"bucket": "hour"}, 2),
        ):
            timings = []
            for _ in range(100):
                before = time.perf_counter()
                response = client.get(
                    path, params=params, headers=AUTH | {"Prefer": "turn-latency"}
                )
                timings.append(time.perf_counter() - before)
                assert response.status_code == 200
                data = response.json()
                assert_content_free(data)
                if path == PATH:
                    assert len(data["items"]) == 100
                else:
                    assert data["totals"]["total"] == 16800
                    assert data["totals"]["latency"]["audible"]["turns"] == 16800
                    assert len(data["buckets"]) == 168
                    assert all(b["counts"]["total"] == 100 for b in data["buckets"])
            print(
                path,
                len(rows),
                "100 queries perf_counter p95, stdev",
                p95(timings, 100),
                statistics.stdev(timings),
            )
            assert p95(timings, 100) < limit
