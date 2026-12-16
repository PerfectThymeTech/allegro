"""Closed record metadata and the shared wire/storage detail budget."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from caller_runtime.domain.records import (
    DETAIL_BYTES,
    FailedTurn,
    Handover,
    Record,
    Revision,
    ToolCall,
)

NOW = datetime(2026, 12, 1, tzinfo=UTC)
START = Revision(id="r1", number=1)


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
    remaining = DETAIL_BYTES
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
        DETAIL_BYTES
    )
    assert len(exact.model_dump_json(by_alias=True).encode()) <= 32768
    overflow = current.add_tool(tool("x" * (remaining - overhead + 2))).add_reopen(1)
    assert overflow.truncated and overflow.tool_calls == current.tool_calls
    assert overflow.reopen_count == 1 and not overflow.reopen_offsets_ms
