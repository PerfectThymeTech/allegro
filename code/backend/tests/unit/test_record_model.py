"""Closed record metadata and the shared wire/storage detail budget."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from caller_runtime.adapters.record_repository import RecordRepository, RecordUnavailable
from caller_runtime.domain.latency import LIMITS, MAX_COUNT, Histogram, Latency
from caller_runtime.domain.records import (
    DETAIL_BYTES,
    ROW_BYTES,
    Facts,
    FailedTurn,
    Handover,
    Record,
    Revision,
    ToolCall,
)
from caller_runtime.domain.summary import Summary
from tests.record_doubles import RecordStore

NOW = datetime(2026, 12, 1, tzinfo=UTC)
START = Revision(id="r1", number=1)
LONG = Summary(
    reason="ä" * 60, result="ä" * 160, nextStep="ä" * 160, openQuestion="ä" * 160, mood="not_clear"
)


def record(channel="text", **kwargs):
    return Record.start(
        id="c1", channel=channel, revision=START, entry_agent_id="welcome", at=NOW, **kwargs
    )


def tool(action="lookup"):
    return ToolCall(
        tool_id="billing", action_name=action, offset_ms=10, duration_ms=4, outcome="ok"
    )


def handover(result="applied"):
    return Handover(
        from_agent_id="routing",
        to_agent_id="desk",
        community_id="billing",
        path="routing",
        result=result,
        offset_ms=5,
    )


def test_closed_identity_and_position():
    initial = record()
    assert initial.origin == "console_test"
    assert initial.channels == ("text",) and initial.switches == () and not initial.switch_count
    assert initial.current_agent_id == initial.entry_agent_id == "welcome"
    assert initial.started_at == NOW and initial.revisions_used == (START,)
    assert initial.schema_version == "1.0.0"
    with pytest.raises(ValidationError):
        record(origin="production", run_id="r")
    assert record(origin="quality_run", run_id="r", item_id="i").item_id == "i"
    for changes in (
        {"id": "model:text"},
        {"channels": ["text", "voice"]},
        {"origin": "browser"},
        {"startedAt": "2026-12-01T00:00:00"},
        {"switches": [1]},
        {"handoverCount": True},
        {"switchCount": 1},
    ):
        with pytest.raises(ValidationError):
            Record.model_validate(initial.model_dump(by_alias=True) | changes)


@pytest.mark.parametrize(
    "field",
    [
        "transcript",
        "audio",
        "prompt",
        "arguments",
        "resultText",
        "actorId",
        "tenantId",
        "phoneNumber",
        "permit",
        "token",
        "ipAddress",
        "modelOutput",
    ],
)
def test_content_cannot_enter_records_or_nested_rows(field):
    for value in (record(), START, handover(), tool(), FailedTurn(offset_ms=0, code="lost_client")):
        with pytest.raises(ValidationError) as error:
            type(value).model_validate(value.model_dump() | {field: "synthetic-private-value"})
        assert "synthetic-private-value" not in str(error.value)


def test_revision_overflow_keeps_start_and_seven_most_recent_others():
    current = record()
    for number in range(2, 9):
        current = current.use_revision(Revision(id=f"r{number}", number=number))
    assert not current.truncated
    current = current.use_revision(Revision(id="r2", number=2)).use_revision(
        Revision(id="r9", number=9)
    )
    assert current.truncated and current.revision == START
    assert [r.number for r in current.revisions_used] == [1, 4, 5, 6, 7, 8, 2, 9]


def test_revision_recency_tracks_reuse_across_skew_and_preserves_legacy_order():
    from caller_runtime.services.record_queries import Query

    current = record()
    for sequence, number in enumerate([2, 3, 4, 5, 6, 7, 8, 2, 9], 1):
        current = current.resume(
            NOW + timedelta(milliseconds=1000 - sequence * 50),
            Revision(id=f"r{number}", number=number),
            30,
            nonce=f"{sequence:032x}",
            ordered=True,
        )
    current = Record.model_validate_json(current.model_dump_json(by_alias=True))
    assert [r.number for r in current.revisions_used] == [1, 4, 5, 6, 7, 8, 2, 9]
    assert Query("", "", {"revisionId": "r2"}, 10).retained(current)
    assert not Query("", "", {"revisionId": "r3"}, 10).retained(current)
    delayed = current.use_revision(
        Revision(id="r2", number=2), at=NOW + timedelta(seconds=2), nonce="0" * 32, ordered=True
    )
    assert delayed == current
    legacy = record().use_revision(Revision(id="r2", number=2), at=NOW, nonce="f" * 32)
    legacy = legacy.use_revision(
        Revision(id="r3", number=3), at=NOW + timedelta(seconds=1), nonce="1" * 32
    )
    assert [r.number for r in legacy.revisions_used] == [1, 2, 3]


def test_all_rows_share_one_limit_and_dropped_rows_still_update_facts():
    current = record().add_handover(handover("refused_graph")).add_tool(tool())
    assert current.current_agent_id == "welcome" and current.first_community_id is None
    current = current.add_failure(FailedTurn(offset_ms=11, code="lost_client"))
    for offset in range(253):
        current = current.add_reopen(20 + offset)
    assert not current.truncated and current.reopen_count == 253
    current = current.add_handover(handover()).add_tool(tool()).add_reopen(300)
    assert current.truncated and current.current_agent_id == "desk"
    assert current.first_community_id == current.current_community_id == "billing"
    assert current.handover_count == current.tool_call_count == 2
    assert len(current.handovers) == len(current.tool_calls) == 1
    assert len(current.reopen_offsets_ms) == 253 and current.reopen_count == 254
    voice = record("voice")
    for offset in range(257):
        voice = voice.add_interrupt(offset)
    assert voice.interrupt_count == 257 and voice.interrupt_offsets_ms == tuple(range(256))
    assert voice.truncated
    with pytest.raises(ValueError):
        voice.add_interrupt(-1)
    with pytest.raises(ValueError):
        voice.add_tool({"arguments": "forbidden"})
    with pytest.raises(ValueError):
        voice.add_failure(FailedTurn(offset_ms=0, code="lost_client"))


def test_exact_escaped_byte_boundary_and_latched_overflow():
    current = record()
    large = tool('雪"\\' * 42)
    size = len(large.model_dump_json(by_alias=True).encode())
    remaining = ROW_BYTES
    while remaining > size + 200:
        current = current.add_tool(large)
        remaining -= size + (current.tool_call_count > 1)
    # Fill the remaining space exactly, including commas and escaped characters.
    overhead = len(tool("x").model_dump_json(by_alias=True).encode()) + 1
    while remaining > overhead + 126:
        current = current.add_tool(tool("x"))
        remaining -= overhead
    exact = current.add_tool(tool("x" * (remaining - overhead + 1)))
    assert not exact.truncated
    assert len(b",".join(t.model_dump_json(by_alias=True).encode() for t in exact.tool_calls)) == (
        ROW_BYTES
    )
    assert len(exact.model_dump_json(by_alias=True).encode()) <= 32768
    overflow = current.add_tool(tool("x" * (remaining - overhead + 2))).add_reopen(1)
    assert overflow.truncated and overflow.tool_calls == current.tool_calls
    assert overflow.reopen_count == 1 and not overflow.reopen_offsets_ms


@pytest.mark.parametrize("voice", [None, "x" * 64], ids=["text", "voice"])
def test_the_largest_record_with_timing_fits_in_one_document(voice):
    name = "x" * 128
    details = (
        {"channel": "voice", "origin": "simulated_caller", "voice": voice}
        if voice
        else {"origin": "quality_run"}
    )
    steps = len(LIMITS) + 1
    full = Histogram(counts=(MAX_COUNT,) * steps, estimated=MAX_COUNT * steps)
    timing = Latency(steps=1, audible=full, reply=full)
    current = record(run_id=name, item_id=name, **details).add_latency(timing)
    # Counts stay at their maximum.
    current = current.add_latency(timing)
    assert current.latency == timing
    while not current.truncated:
        current = current.add_tool(tool("x" * 128))
    assert current._detail_bytes > ROW_BYTES - 400
    order = "f" * 32
    last = NOW + timedelta(days=90)
    # Only a text conversation keeps the order of its turns.
    current = current.visit_community(name, 2**63 - 1, order=None if voice else order).model_copy(
        update={
            "id": name,
            "entry_agent_id": name,
            "current_agent_id": name,
            "current_community_id": name,
            "tool_call_count": 2**63 - 1,
            "recent": (order,) * 16,
            "turn_id": order,
            "ordered": True,
            "sequence": 2**63 - 1,
            "periodic_at": last,
        }
    )
    for number in range(8):
        revision = Revision(id=f"{number}{name[1:]}", number=2**63 - 1)
        current = current.use_revision(revision, at=last, nonce=order, ordered=True)
    current = current.finish(last, "settings_not_supported", current.facts)
    body = current.model_dump_json(by_alias=True)
    assert Record.model_validate_json(body, by_name=False) == current
    storage = len('"kind":"record","ttl":2147483647,"mutationId":"",') + 32
    assert len(body.encode()) + storage <= 32 * 1024
    # A summary doesn't displace details. Without room for it, the record stays without one.
    store = RecordStore()
    repository = RecordRepository(container=store.replica("a"), utc_now=store.clock.utc_now)
    with pytest.raises(RecordUnavailable):
        asyncio.run(
            repository.save(current.model_copy(update={"summary": LONG}), mutation_id=order)
        )
    assert not store.attempts


def test_only_a_record_with_a_summary_has_the_field():
    plain = record().finish(NOW, "goodbye", Facts())
    assert "summary" not in plain.model_dump(by_alias=True)
    assert Record.model_validate_json(plain.model_dump_json(by_alias=True)) == plain
    summed = plain.model_copy(update={"summary": LONG})
    body = summed.model_dump(mode="json", by_alias=True)
    assert set(body["summary"]) == {"reason", "result", "nextStep", "openQuestion", "mood"}
    assert Record.model_validate_json(summed.model_dump_json(by_alias=True)) == summed
    assert LONG.result not in repr(summed)
    with pytest.raises(ValidationError):
        Record.model_validate(plain.model_dump(by_alias=True) | {"summary": {"text": "x"}})


@pytest.mark.parametrize("revision", [START, Revision(id="r2", number=2)])
def test_going_on_with_a_conversation_removes_its_summary(revision):
    idle = record().wait(NOW, Facts()).effective(NOW + timedelta(minutes=5))
    assert idle.end_reason == "idle"
    summed = idle.model_copy(update={"summary": LONG})
    assert summed.effective(NOW + timedelta(minutes=6)).summary == LONG
    resumed = summed.resume(NOW + timedelta(minutes=6), revision, 120)
    assert resumed.status == "active" and resumed.summary is None


def test_timing_adds_up_and_a_record_without_it_keeps_its_form():
    before = record()
    assert "latency" not in before.model_dump(by_alias=True)
    first, second = (Latency.of("reply", wait, estimated=False) for wait in (400, 9_000))
    current = before.add_latency(first).add_latency(second)
    assert current.latency == first.plus(second)
    assert Record.model_validate_json(current.model_dump_json(by_alias=True)) == current


def test_a_voice_conversation_keeps_the_voice_that_answered():
    spoken = record(channel="voice", voice="nuri")
    assert spoken.model_dump(by_alias=True)["voice"] == "nuri"
    assert Record.model_validate_json(spoken.model_dump_json(by_alias=True)) == spoken
    assert spoken.finish(NOW, "stopped", spoken.facts).voice == "nuri"
    # A record from before the voice was stored, and a text conversation, keep their form.
    for older in (record(channel="voice"), record()):
        assert older.voice is None and "voice" not in older.model_dump(by_alias=True)
        assert Record.model_validate_json(older.model_dump_json(by_alias=True)) == older
    for channel, voice in (("text", "nuri"), ("voice", ""), ("voice", "Nuri"), ("voice", "x" * 65)):
        with pytest.raises(ValidationError):
            record(channel=channel, voice=voice)


def test_an_old_record_whose_rows_use_the_room_for_timing_stays_valid_without_it():
    row = tool("x" * 128)
    size = len(row.model_dump_json(by_alias=True)) + 1
    rows = (DETAIL_BYTES + 1) // size
    assert rows * size - 1 > ROW_BYTES
    old = record().model_copy(update={"tool_calls": (row,) * rows, "tool_call_count": rows})
    old = Record.model_validate_json(old.model_dump_json(by_alias=True))
    assert old.add_latency(Latency.of("reply", 400, estimated=False)) is old
    more = old.add_tool(row)
    assert more.truncated and more.tool_calls == old.tool_calls
    assert more.tool_call_count == rows + 1
