"""Conversation time and outcomes are independent of retained event detail."""

import json
from datetime import timedelta

import pytest

from caller_runtime.domain.records import Facts, Revision
from tests.unit.test_record_model import NOW, START, record


def at(seconds):
    return NOW + timedelta(seconds=seconds)


@pytest.mark.parametrize(
    ("reason", "facts", "expected"),
    [
        ("lost_client", Facts(tool_timeout=True), "error"),
        ("upstream_unavailable", Facts(tool_timeout=True), "error"),
        ("inactivity", Facts(tool_timeout=True, routed_goodbye=True), "tool_timeout"),
        ("stopped", Facts(routed_goodbye=True), "ended_at_routing"),
        ("stopped", Facts(), "caller_left"),
        ("inactivity", Facts(community_answer=True, working=True), "caller_left"),
        ("ended_by_server", Facts(community_answer=True, last_answer=True), "resolved"),
        ("time_limit", Facts(community_answer=True), "unresolved"),
    ],
)
def test_first_match_never_replaces_reason(reason, facts, expected):
    closed = record("voice").finish(at(1), reason, facts)
    assert closed.outcome == expected and closed.end_reason == reason
    assert closed.finish(at(2), "stopped", Facts()) == closed


def test_waiting_reopen_and_success_after_failure():
    waiting = record(idle_seconds=60).wait(at(10), Facts(), failure="lost_client")
    assert waiting.effective(at(69.999)).status == "active"
    ended = waiting.effective(at(70))
    assert (ended.end_reason, ended.outcome, ended.ended_at) == ("idle", "error", at(10))
    assert ended.length_seconds == 10
    revision = Revision(id="r2", number=2)
    resumed = waiting.resume(at(100), revision, 30)
    assert resumed == ended.resume(at(100), revision, 30)
    assert resumed.running and resumed.status == "active"
    assert resumed.revision == START and resumed.revisions_used[-1] == revision
    assert (
        resumed.ended_at is resumed.length_seconds is resumed.outcome is resumed.end_reason is None
    )
    assert resumed.reopen_offsets_ms == (100000,)
    assert resumed.failed_turns[0].code == "lost_client"
    closed = resumed.finish(at(115.125), "goodbye", Facts(community_answer=True, last_answer=True))
    assert closed.length_seconds == 25.125 and closed.outcome == "resolved"
    assert closed.resume(at(120), START, 60) == closed


def test_delayed_reopen_corrects_only_the_current_interval_after_idle_close():
    initial = record(idle_seconds=30).wait(at(2), Facts())
    first = initial.resume(at(40), START, 30).wait(at(43), Facts())
    ended = first.resume(at(101), START, 30).wait(at(104), Facts()).effective(at(134))
    assert ended.reconcile_reopen(at(41)) == ended
    assert ended.reconcile_reopen(at(72.999)) == ended
    corrected = ended.reconcile_reopen(at(99))
    assert corrected.reopen_offsets_ms == (40_000, 99_000)
    assert corrected.length_seconds == 10 and corrected.ended_at == at(104)
    assert corrected.reopen_count == 2 and corrected.end_reason == "idle"
    assert corrected == type(ended).model_validate_json(corrected.model_dump_json(by_alias=True))


@pytest.mark.parametrize("channel", ["voice", "text"])
def test_restart_uses_last_evidence_not_sweep_time(channel):
    running = record(channel).checkpoint(at(10))
    assert running.effective(at(39.999)).running
    expired = running.effective(at(40))
    assert expired.ended_at == at(10) and expired.length_seconds == 10
    assert expired.end_reason == "runtime_restart" and expired.outcome == "error"
    if channel == "text":
        resumed = expired.resume(at(60), START, 30)
        assert resumed.wait(at(61), Facts()).effective(at(91)).length_seconds == 11


def test_late_reply_bridges_only_the_last_idle_gap_and_preserves_an_actual_prior_gap():
    original = record(idle_seconds=30).wait(at(2), Facts())
    first = original.resume(at(40), START, 30).wait(at(42), Facts())
    last = first.resume(at(73), START, 30).wait(at(74), Facts()).effective(at(104))
    bridged = last.reconcile_reopen(at(70), completed=at(71), idle_seconds=30)
    assert bridged.reopen_offsets_ms == (40_000,) and bridged.reopen_count == 1
    assert bridged.active_since == at(40) and bridged.length_seconds == 36
    assert bridged.ended_at == at(74) and bridged.end_reason == "idle"
    assert type(last).model_validate_json(bridged.model_dump_json(by_alias=True)) == bridged
    separate = last.reconcile_reopen(at(42), completed=at(43), idle_seconds=30)
    assert separate.reopen_offsets_ms == (40_000, 73_000) and separate.length_seconds == 6
    assert separate.reopen_floor == at(73)


def test_restart_repair_requires_the_checkpoint_owner_and_preserves_prior_intervals():
    nonce = "a" * 32
    first = record(idle_seconds=30).wait(at(2), Facts())
    running = first.resume(at(40), START, 30).model_copy(update={"turn_id": nonce})
    checkpoint = running.checkpoint(at(50))
    ended = checkpoint.resume(at(81), START, 30).wait(at(82), Facts()).effective(at(112))
    assert (
        ended.reconcile_reopen(at(40), completed=at(79), idle_seconds=30, nonce="b" * 32) == ended
    )
    assert ended.reconcile_reopen(at(40), completed=at(80), idle_seconds=30, nonce=nonce) == ended
    legacy = ended.model_dump(mode="json", by_alias=True)
    legacy.pop("priorRestart")
    old = type(ended).model_validate_json(json.dumps(legacy), by_name=False)
    assert old.reconcile_reopen(at(40), completed=at(79), idle_seconds=30, nonce=nonce) == old

    joined = ended.reconcile_reopen(at(40), completed=at(79), idle_seconds=30, nonce=nonce)
    assert joined.length_seconds == 44 and joined.active_since == at(40)
    assert joined.reopen_count == 1 and joined.reopen_offsets_ms == (40_000,)
    assert joined.sum_previous_active_ms == 2000 and joined.reopen_floor == at(32)
    assert joined.prior_restart is None and joined.end_reason == "idle"
    assert type(ended).model_validate_json(joined.model_dump_json(by_alias=True)) == joined

    # A timely reply whose own idle deadline is reached still leaves a real gap.
    separate = ended.reconcile_reopen(at(40), completed=at(51), idle_seconds=30, nonce=nonce)
    assert separate.length_seconds == 14 and separate.reopen_floor == at(81)
    assert separate.reopen_offsets_ms == (40_000, 81_000) and separate.prior_restart is None


def test_predecessor_checkpoints_require_matching_unfinished_turn_and_current_deadline():
    nonce = "a" * 32
    running = record(idle_seconds=30).model_copy(update={"turn_id": nonce})
    ended = running.resume(at(51), START, 30).wait(at(52), Facts()).effective(at(82))

    def advance(row, seconds, owner=nonce):
        return row.reconcile_reopen(NOW, checkpoint=at(seconds), nonce=owner)

    assert advance(ended, 20, "b" * 32) == ended
    assert advance(ended, 30) == advance(ended, 31) == ended
    legacy = ended.model_copy(update={"prior_restart": None})
    assert advance(legacy, 20) == legacy
    idle = running.wait(at(1), Facts()).resume(at(51), START, 30)
    assert advance(idle, 20) == idle
    goodbye = running.resume(at(51), START, 30).finish(at(52), "goodbye", Facts())
    assert advance(goodbye, 20) == goodbye
    extended = advance(ended, 20)
    assert extended.length_seconds == 21 and extended.reopen_offsets_ms == (51_000,)
    assert extended.reopen_floor == at(50) and extended.prior_restart.checkpoint == at(20)
    assert advance(extended, 20) == advance(extended, 50) == extended
    assert type(ended).model_validate_json(extended.model_dump_json(by_alias=True)) == extended
    joined = advance(extended, 40)
    assert joined.length_seconds == 52 and joined.reopen_count == 0
    assert not joined.reopen_offsets_ms and joined.prior_restart is None
    assert joined.ended_at == ended.ended_at and joined.due_at == ended.due_at
