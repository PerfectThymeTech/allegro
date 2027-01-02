"""Write observations survive dispatch, but never carry conversation metadata."""

import asyncio
import json
from functools import partial

import pytest

from caller_runtime.adapters.foundry_judge import Tokens
from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.observability import Telemetry
from caller_runtime.services.conversation_summary import ConversationSummaries
from caller_runtime.services.record_writer import RecordWriter, Snapshot
from tests.record_doubles import RecordStore
from tests.unit.test_judging import entry
from tests.unit.test_metrics import measured as measured
from tests.unit.test_metrics import points
from tests.unit.test_record_writer import anyio_backend as anyio_backend
from tests.unit.test_record_writer import start

pytestmark = pytest.mark.anyio
USABLE = json.dumps(
    {
        "reason": "Invoice charged twice",
        "result": "Refund promised",
        "next_step": None,
        "open_question": None,
        "mood": "good",
    }
)


@pytest.fixture
def observed(measured):
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    store = RecordStore(deletion_delay=60)
    replica = store.replica("local")
    now = store.clock.utc_now
    repo = RecordRepository(container=replica, utc_now=now, test_ttl_seconds=60)
    writer = RecordWriter(repo, utc_now=now, telemetry=telemetry)
    yield store, replica, writer, telemetry, reader
    telemetry.close()


def counts(reader):
    return {point.attributes["result"]: point.value for point in points(reader)["caller.records"]}


async def test_deferred_flush_keeps_source_context_and_only_fixed_fields(observed):
    store, replica, writer, telemetry, reader = observed
    replica.failures.append(429)
    async with writer:
        with telemetry.span("http.request"):
            parent = telemetry.headers()["traceparent"].split("-")
            writer.begin(start(store, "private-id"), new=True, correlation_id="corr").end("stopped")
        await writer.flush()
    assert writer.counts["retry"] == 1
    assert counts(reader) == {"written": 2}
    assert len(telemetry.events) == 2
    for event in telemetry.events:
        assert event["trace_id"] == parent[1] and event["correlation_id"] == "corr"
        assert event["event"] == "conversation_record.write"
        assert event["outcome"] == "success" and event["reason_code"] == "written"
        assert event["measurement"] == "latency_ms" and float(event["value"]) >= 0
        assert "private-id" not in str(event)
    writes = [s for s in telemetry.spans if s.name == "conversation_record.write"]
    assert len(writes) == 2 and all(s.parent.span_id == int(parent[2], 16) for s in writes)
    assert points(reader)["caller.record.duration"][0].count == 2


async def test_terminal_failure_and_checkpoint_eviction_count_once_each(observed, monkeypatch):
    store, replica, writer, telemetry, reader = observed
    monkeypatch.setattr("caller_runtime.services.record_writer.MAX_PENDING", 1)
    async with writer:
        voice = writer.begin(start(store), new=True)
        await writer.flush()
        store.clock.advance(10)
        writer.tick()
        replica.failures.extend([503, 503])
        voice.end("stopped")
        await asyncio.wait_for(writer.flush(), 3)
        assert writer.counts["failed"] == 1 and writer.counts["dropped"] == 2
    assert counts(reader) == {"written": 1, "failed": 1, "dropped": 2}
    assert [e["reason_code"] for e in telemetry.events].count("dropped") == 2
    assert (
        points(reader)["caller.dependency.failures"][0].attributes["dependency"] == "record_store"
    )
    assert points(reader)["caller.saturation"][0].attributes == {"resource": "record_queue"}


async def test_rejected_final_releases_empty_queue_once_without_logging_inline(
    observed, monkeypatch
):
    store, _, writer, telemetry, reader = observed
    monkeypatch.setattr("caller_runtime.services.record_writer.MAX_PENDING", 1)
    async with writer:
        turn = writer.begin(start(store), new=True, correlation_id="sk-private")
        assert points(reader)["caller.saturation"][0].value == 1
        turn.end("stopped")
        assert not telemetry.events
        await asyncio.wait_for(writer.flush(), 0.5)
        assert points(reader)["caller.saturation"][0].value == 0
    assert counts(reader) == {"dropped": 1}
    assert len(telemetry.events) == 1 and "sk-private" not in str(telemetry.events)


async def test_rejected_final_and_failing_inflight_create_are_one_logical_loss(
    observed, monkeypatch
):
    store, replica, writer, telemetry, reader = observed
    monkeypatch.setattr("caller_runtime.services.record_writer.MAX_PENDING", 1)
    entered, release = asyncio.Event(), asyncio.Event()
    create = replica.create_item

    async def held(*args, **kwargs):
        entered.set()
        await release.wait()
        return await create(*args, **kwargs)

    monkeypatch.setattr(replica, "create_item", held)
    replica.failures.extend([503, 503])
    async with writer:
        turn = writer.begin(start(store, "chat"), new=True)
        await asyncio.wait_for(entered.wait(), 1)
        now = store.clock.utc_now()
        writer.enqueue(Snapshot("chat", "sweep", now, now))
        turn.end("stopped")
        assert writer.counts["dropped"] == 1
        release.set()
        await asyncio.wait_for(writer.flush(), 7)
    assert len(store.attempts) == 2
    assert counts(reader) == {"failed": 1, "dropped": 1}
    assert [event["reason_code"] for event in telemetry.events].count("dropped") == 1


async def test_diagnostic_failures_never_abort_recording(observed, monkeypatch):
    store, _, writer, telemetry, _ = observed

    def unavailable(*args, **kwargs):
        raise RuntimeError("sentinel-private")

    monkeypatch.setattr(telemetry, "headers", unavailable)
    monkeypatch.setattr(telemetry, "event", unavailable)
    monkeypatch.setattr(telemetry.metrics, "record", unavailable)
    async with writer:
        writer.begin(start(store), new=True).end("stopped")
    assert writer.counts["written"] == 2 and not writer.counts["dropped"]
    assert not telemetry.events


@pytest.mark.parametrize("queued_final", [False, True])
async def test_confirmed_periodic_expiry_retires_the_whole_turn_once(observed, queued_final):
    store, replica, _, telemetry, reader = observed
    now = store.clock.utc_now
    repo = RecordRepository(container=replica, utc_now=now, test_ttl_seconds=1)
    async with RecordWriter(repo, utc_now=now, telemetry=telemetry) as writer:
        writer.begin(start(store, "chat", "text"), new=True).waiting()
        await writer.flush()
        turn = writer.begin(start(store, "chat", "text"), new=False)
        await writer.flush()
        before = telemetry.events
        store.clock.advance(10)
        writer.tick()
        if queued_final:
            turn.end("goodbye")
        await writer.flush()
        store.clock.advance(10)
        writer.tick()
        turn.end("goodbye")
        await writer.flush()
        assert writer.counts["missing"] == 1
        assert turn.discard and turn not in writer.active
        assert telemetry.events == before
        assert len(store.attempts) == len(store._versions["chat"]) == 3
    assert counts(reader) == {"written": 3, "missing": 1}


async def test_late_and_missing_are_metric_only_and_uncertainty_is_one_drop(observed):
    store, _, writer, telemetry, reader = observed
    async with writer:
        text = start(store, "private", "text")
        writer.begin(text, new=True).waiting()
        writer.begin(text, new=False).end("goodbye")
        await writer.flush()
        assert counts(reader) == {"written": 4}
        before = telemetry.events
        writer.begin(text, new=False).waiting()
        await writer.flush()
        store.clock.advance(60)
        writer.begin(text, new=False).waiting()
        await writer.flush()
        assert before == telemetry.events
        writer.begin(start(store, "unknown", "text"), new=False).waiting()
        await writer.flush()
    assert counts(reader) == {"written": 4, "late": 1, "missing": 1, "dropped": 1}
    assert telemetry.events[-1]["reason_code"] == "dropped"
    assert len(telemetry.events) == len(before) + 1
    for point in points(reader)["caller.records"]:
        expected = {"result": point.attributes["result"]}
        if expected["result"] == "late":
            expected["origin"] = "console_test"
        assert point.attributes == expected


@pytest.mark.parametrize("answer", ["{}", USABLE])
async def test_a_summary_has_an_entry_that_leads_to_no_other(observed, answer):
    store, replica, writer, telemetry, reader = observed
    repository = RecordRepository(container=replica, utc_now=store.clock.utc_now)

    class Judge:
        async def summary(self, question):
            return answer, Tokens(120, 30)

    async def opened():
        return repository

    async def words():
        return [entry("user_text", "Hello", agent=None)]

    summaries = ConversationSummaries(
        Judge(), opened, utc_now=store.clock.utc_now, telemetry=telemetry
    )
    async with writer:
        with telemetry.span("http.request"):
            turn = writer.begin(start(store, "private-id"), new=True, correlation_id="corr")
            turn.summarize = partial(summaries.ended, words)
            turn.end("goodbye")
        [(*_, task)] = summaries._tasks.values()
        await writer.flush()
        await asyncio.wait_for(task, 5)
    [event] = [e for e in telemetry.events if e["event"] == "conversation_record.summary"]
    others = [e for e in telemetry.events if e["event"] != event["event"]]
    [span] = [s for s in telemetry.spans if s.name == "conversation_record.summary"]
    assert others and span.parent is None and not span.links
    assert all(event["trace_id"] != other["trace_id"] for other in others)
    assert all(event["correlation_id"] != other["correlation_id"] for other in others)
    assert event["reason_code"] == ("written" if answer == USABLE else "failed")
    assert (event["question_tokens"], event["answer_tokens"]) == ("120", "30")
    assert event["measurement"] == "latency_ms" and "private-id" not in str(event)
    # Its failure is no failure of the record store, and its duration no write.
    assert "caller.dependency.failures" not in points(reader)
    durations = points(reader)["caller.record.duration"]
    assert sum(point.count for point in durations) == len(others)


async def test_record_vocabulary_rejects_free_text(measured):
    metrics, _ = measured
    telemetry = Telemetry("caller-runtime", "local")
    try:
        for name in (
            "conversation_record.write",
            "conversation_record.read",
            "conversation_record.summary",
        ):
            with pytest.raises(ValueError):
                telemetry.event(name, "failure", reason="private")
        with pytest.raises(ValueError):
            metrics.record("private")
        with pytest.raises(ValueError):
            metrics.record("late", origin="private")
        assert not telemetry.events
    finally:
        telemetry.close()
