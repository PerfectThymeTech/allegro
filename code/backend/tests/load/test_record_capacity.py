"""Local qualification: actual writer, reconciliation and reads against synthetic Cosmos."""

import asyncio
import json
import random
import statistics
import struct
import time
from collections import Counter
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import datetime
from itertools import pairwise
from types import SimpleNamespace

import pytest

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.api.records import PATH, create_router
from caller_runtime.api.voice import AudioFlow
from caller_runtime.metrics import RuntimeMetrics
from caller_runtime.observability import Telemetry
from caller_runtime.services.record_writer import MAX_PENDING, RecordWriter
from caller_runtime.services.text_conversation import TextConversationService
from tests.contract.test_status_endpoint import AUTH, Workload, build, counting
from tests.record_doubles import RecordStore, assert_content_free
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


@pytest.mark.anyio
@pytest.mark.parametrize("cycles", [4, 7], ids=["steady", "overload"])
async def test_staggered_two_replica_pressure(virtual, cycles):
    store = virtual
    replicas = [pair(store, name) for name in ("a", "b")]
    writers = [w for _, _, w in replicas]
    sessions = 120 if cycles == 4 else 300
    period = 12 if cycles == 4 else 7
    waits = range(2, cycles * period, period)
    resumes = range(period, cycles * period + 1, period)
    voice, text, backlog = {}, {}, []
    audio = {}
    finishing = []
    answers = frames = 0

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

    async with AsyncExitStack() as stack:
        for replica, _, writer in replicas:
            replica.propagation_delay = 0.2
            replica.failures.append(429)
            await stack.enter_async_context(running(store, writer))
        for second in range(sessions + 50):
            if second >= 50:
                voice.pop(second - 50).end("stopped")
                finish(text.pop(second - 50), goodbye=True)
                if cycles == 7:
                    del audio[second - 50]
            if second < sessions:
                voice[second] = writers[second % 2].begin(start(store, f"v{second}"), new=True)
                text[second] = begin(second, 0)
                if cycles == 7:
                    audio[second] = [
                        AudioFlow(generation=1, monotonic=store.clock.monotonic) for _ in range(2)
                    ]
            for index, (disabled, enabled) in audio.items():
                frame = struct.pack(">BII", 1, 1, second - index + 1) + bytes(960)
                assert enabled.input(frame) == disabled.input(frame) is not None
                frames += 1
            for age in waits:
                if (i := second - age) in text:
                    finish(text[i])
            for age in resumes:
                if (i := second - age) in text:
                    text[i] = begin(i, age)
            for writer in writers:
                writer.tick()
                assert len(writer._queue) <= MAX_PENDING and len(writer._busy) <= 4
            await advance(store, 1)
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
    print(
        "cycles, demand/s, peak, max backlog, results",
        cycles,
        8 + 2 * cycles,
        peak(store),
        max(backlog),
        totals,
    )
    if cycles == 7:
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
        assert answers == sessions * (cycles + 1) and frames == sessions * 50
        print("paired answers, submissions, frames, conflicts", answers, answers, frames, conflicts)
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

    async def admit(permit, emit):
        controller = Controller()
        controller.policy = controller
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


async def traffic(store, mode, seed, telemetry):
    replica, _, writer = pair(store, "traffic", telemetry=telemetry)
    rng = random.Random(seed)
    samples, frames, events, calls = [], [], [], []
    if mode == "delayed":
        replica.commit_delay = 3
    if mode in ("failed", "recovering"):
        replica.failures.extend([503] * 200)

    async def emit(event):
        events.append((event["type"], event.get("text")))

    service = text_service(store, writer if mode else None, calls)
    async with running(store, writer):
        audio = AudioFlow(generation=1, monotonic=store.clock.monotonic)
        if mode == "overloaded":
            for n in range(MAX_PENDING + 1):
                writer.begin(start(store, f"load{n}"), new=True).end("stopped")
            assert len(writer._queue) == MAX_PENDING
        voice = writer.begin(start(store), new=True) if mode else None
        for i in range(24):
            if mode == "recovering" and i == 8:
                replica.failures.clear()
                recovered = store.clock.monotonic()
            question = str(rng.randrange(1000))
            before = time.perf_counter_ns()
            await service.run(
                SimpleNamespace(actor_key="sentinel-private"),
                text=question,
                conversation_id=None,
                emit=emit,
            )
            samples.append(time.perf_counter_ns() - before)
            for seq in range(10 * i + 1, 10 * i + 11):
                frame = struct.pack(">BII", 1, 1, seq) + rng.randbytes(960)
                before = time.perf_counter_ns()
                result = audio.input(frame)
                await asyncio.sleep(0)
                frames.append(time.perf_counter_ns() - before)
                events.append(result)
                await advance(store, 0.05)
        if voice:
            voice.end("stopped")
        replica.failures.clear()
        replica.commit_delay = 0
        await advance(store, 28)
        assert writer._empty.is_set(), (
            writer.counts,
            len(writer._busy),
            Counter(j.kind for j in writer._queue),
        )
    if mode == "healthy":
        assert not writer.counts["dropped"] and writer.counts["written"] == 51
    elif mode:
        assert writer.counts["dropped"] > 0
        if mode == "recovering":
            assert min(rows[0].visible_at for rows in store._versions.values()) - recovered < 30
    return (events, calls), (p95(samples, 24), p95(frames, 240))


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["healthy", "delayed", "failed", "recovering", "overloaded"])
async def test_paired_latency_and_caller_parity(virtual, mode):
    assert time.get_clock_info("perf_counter").resolution < 0.0001
    paired = []
    metrics = RuntimeMetrics(mode="local")
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    try:
        for seed in range(5):
            baseline, disabled = await traffic(
                RecordStore(clock=virtual.clock), None, seed, telemetry
            )
            observed, enabled = await traffic(
                RecordStore(clock=virtual.clock), mode, seed, telemetry
            )
            assert observed == baseline
            paired.append(tuple((a - b) / 1e6 for a, b in zip(enabled, disabled, strict=True)))
    finally:
        telemetry.close()
        metrics.close()
    for path, values, limit in zip(
        ("turn", "frame"), zip(*paired, strict=True), (1, 0.1), strict=True
    ):
        assert len(values) == 5
        print(mode, path, "paired p95 ms, spread", values, max(values) - min(values))
        assert statistics.median(values) <= limit


@pytest.mark.anyio
async def test_seven_day_read_latency():
    store = RecordStore()
    replica, repo, _ = pair(store, "index")
    now = store.clock.utc_now
    start_time = now()
    for index in range(7 * 24 * 100):
        record = start(store, f"v{index}")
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
                response = client.get(path, params=params, headers=AUTH)
                timings.append(time.perf_counter() - before)
                assert response.status_code == 200
                data = response.json()
                assert_content_free(data)
                if path == PATH:
                    assert len(data["items"]) == 100
                else:
                    assert data["totals"]["total"] == 16800
                    assert all(b["counts"]["total"] == 100 for b in data["buckets"])
            print(
                path,
                len(rows),
                "100 queries perf_counter p95, stdev",
                p95(timings, 100),
                statistics.stdev(timings),
            )
            assert p95(timings, 100) < limit
