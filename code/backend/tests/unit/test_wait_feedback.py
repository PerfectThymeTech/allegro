"""Spoken remarks while a voice delegation waits (feature 008, US3, R10, FR-024 to FR-029).

The scheduler runs on a fake clock: the first remark at 2.5 s or 4 s after words of GPT-Live, then
one after 5, 6, 7 and 8 s without a word, never over the caller's or GPT-Live's words (feature 582).
"""

import asyncio
import inspect
import json
from collections import deque

import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services.wait_feedback import (
    AFTER_WORDS_SECONDS,
    END_REASONS,
    FIRST_REMARK_SECONDS,
    MAX_REMARKS,
    REMARK_CUES,
    REMARK_PAUSES_SECONDS,
    SPEAKING_SECONDS,
    WaitFeedback,
    WaitReport,
)


class Clock:
    """A fake monotonic clock whose sleep moves time forward."""

    def __init__(self, now=100.0):
        self.now = now

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds
        await asyncio.sleep(0)


def remarks_until(wait, end, step=0.25, start=0.0):
    """Ask for a remark every `step` seconds; returns (time, cue) for each one spoken."""
    said = []
    now = start
    while now <= end:
        cue = wait.remark(now)
        if cue is not None:
            said.append((now, cue))
        now = round(now + step, 6)
    return said


# Remarks of a 28 s wait, by what GPT-Live says: `words` at fixed times, `spoken` seconds of words
# after each remark.
TIMETABLE = {
    "no words": ([], 0, [2.5, 7.5, 13.5, 20.5]),
    "words after the request": ([1.0], 0, [5.0, 10.0, 16.0, 23.0]),
    "more words after the request": ([1.0, 2.0], 0, [6.0, 11.0, 17.0, 24.0]),
    "words right before the request": ([-0.5], 0, [3.5, 8.5, 14.5, 21.5]),
    "old words": ([-9.0], 0, [2.5, 7.5, 13.5, 20.5]),
    "words between two remarks": ([5.0], 0, [2.5, 10.0, 16.0, 23.0]),
    "each remark is spoken for 1 s": ([], 1, [2.5, 8.5, 15.5, 23.5]),
}


@pytest.mark.parametrize("answer", [3.0, 7.0, 15.0, 28.0])
@pytest.mark.parametrize("case", TIMETABLE)
def test_remarks_come_soon_at_first_and_then_at_growing_distances(case, answer):
    words, spoken, expected = TIMETABLE[case]
    wait, said, now = WaitFeedback(started=0.0), [], -10.0
    while now < answer:
        if now in words or (said and said[-1] < now <= said[-1] + spoken):
            wait.words(now)
        if now >= 0 and wait.remark(now) is not None:
            said.append(now)
        now += 0.25
    wait.end("answer", answer)
    assert said == [at for at in expected if at < answer]
    assert wait.report.remarks == len(said)
    assert wait.remark(answer + 60) is None


def test_the_pauses_stay_at_8_s_after_the_fourth_remark():
    assert (FIRST_REMARK_SECONDS, AFTER_WORDS_SECONDS, SPEAKING_SECONDS) == (2.5, 4.0, 0.5)
    assert REMARK_PAUSES_SECONDS == (5.0, 6.0, 7.0, 8.0)
    times = [at for at, _cue in remarks_until(WaitFeedback(started=0.0), 200.0)]
    pauses = [later - at for at, later in zip(times, times[1:], strict=False)]
    assert pauses == [5.0, 6.0, 7.0] + [8.0] * (MAX_REMARKS - 4)


def test_a_remark_for_another_request_counts_for_the_pauses_but_not_in_the_report():
    wait = WaitFeedback(started=0.0)
    wait.other_remark(1.0)
    assert wait.remark(5.75) is None
    assert wait.remark(6.0) == REMARK_CUES[0]
    wait.other_remark(8.0)
    assert wait.remark(14.75) is None
    assert wait.remark(15.0) == REMARK_CUES[1]
    assert wait.end("answer", 16.0).remarks == 2


def test_words_from_before_a_late_transcript_are_no_first_remark():
    wait = WaitFeedback(started=0.0)
    wait.words(-1.0)
    wait.caller(0.5)
    assert wait.ready_at() == 2.5
    wait.words(1.0)
    wait.caller(1.5)
    assert wait.ready_at() == 5.0


def test_no_remark_while_the_caller_or_gpt_live_speaks_words():
    wait = WaitFeedback(started=0.0)
    # The caller is speaking when the first remark is due: it waits until 0.5 s of quiet.
    wait.caller(2.25)
    assert wait.remark(2.5) is None
    assert wait.remark(2.7) is None
    assert wait.remark(2.75) == REMARK_CUES[0]
    wait.caller(7.5)
    assert wait.remark(7.75) is None
    assert wait.remark(8.0) == REMARK_CUES[1]
    # GPT-Live speaks words (an output transcript delta) when the next one is due: the whole
    # pause starts again after them.
    wait.words(14.0)
    assert wait.remark(14.0) is None
    assert wait.remark(19.75) is None
    assert wait.remark(20.0) == REMARK_CUES[2]


def test_only_words_hold_a_remark_back():
    """Output audio without a transcript is no input at all: the scheduler learns only of
    transcript words, caller speech and other remarks."""
    for name in ("caller", "words", "other_remark"):
        assert list(inspect.signature(getattr(WaitFeedback, name)).parameters) == ["self", "now"]
    assert not hasattr(WaitFeedback, "audio")


def test_cues_rotate_never_repeat_back_to_back_and_stop_after_ten():
    wait = WaitFeedback(started=0.0)
    said = [cue for _at, cue in remarks_until(wait, 200.0)]
    assert len(said) == MAX_REMARKS
    assert all(first != second for first, second in zip(said, said[1:], strict=False))
    assert set(said) == set(REMARK_CUES)
    assert wait.ready_at() is None
    # The next wait of the session continues the rotation.
    later = WaitFeedback(started=0.0, cues=wait.cues)
    assert later.remark(2.5) == REMARK_CUES[MAX_REMARKS % len(REMARK_CUES)] != said[-1]


def test_open_waits_share_the_rotation_and_only_a_sent_remark_moves_it_on():
    cues = deque(REMARK_CUES)
    first, second = (WaitFeedback(started=0.0, cues=cues) for _ in range(2))
    assert first.due(2.5) and second.due(2.5)
    assert first.remark(2.5) == REMARK_CUES[0]
    assert second.remark(2.5) == REMARK_CUES[1]
    assert (first.remarks, second.remarks) == (1, 1)


@pytest.mark.parametrize("reason", END_REASONS)
def test_each_end_is_reported_once_and_no_remark_follows(reason):
    telemetry = Telemetry("caller-runtime", "local")
    try:
        wait = WaitFeedback(started=0.0, telemetry=telemetry, correlation_id="wait-fixture")
        assert wait.remark(2.5) == REMARK_CUES[0]
        report = wait.end(reason, 7.0)
        assert report == WaitReport(
            reason=reason, remarks=1, wait_seconds=7.0, first_remark_seconds=2.5
        )
        assert wait.ended
        assert wait.end("answer", 8.0) is None
        assert wait.remark(50.0) is None
        wait.other_remark(51.0)
        assert wait.report is report
        [event] = [event for event in telemetry.events if event["event"] == "test.wait"]
        assert event["outcome"] == ("failure" if reason in {"failed", "budget"} else "success")
        assert (event["reason_code"], event["kind"], event["correlation_id"]) == (
            reason,
            "voice",
            "wait-fixture",
        )
        assert (event["measurement"], event["value"]) == ("wait_seconds", "7.0")
        assert (event["remarks"], event["first_remark_seconds"]) == ("1", "2.5")
        assert not any(cue in json.dumps(telemetry.events) for cue in REMARK_CUES)
    finally:
        telemetry.close()


def test_a_wait_answered_before_2_5_s_gets_no_remark():
    telemetry = Telemetry("caller-runtime", "local")
    try:
        wait = WaitFeedback(started=0.0, telemetry=telemetry)
        assert wait.remark(2.4) is None
        report = wait.end("answer", 2.4)
        assert (report.remarks, report.first_remark_seconds) == (0, None)
        assert wait.remark(2.5) is None
        [event] = [event for event in telemetry.events if event["event"] == "test.wait"]
        assert event["remarks"] == "0" and "first_remark_seconds" not in event
    finally:
        telemetry.close()


def test_cue_texts_are_short_constants_without_conversation_text():
    assert isinstance(REMARK_CUES, tuple) and len(REMARK_CUES) >= 4
    assert len(set(REMARK_CUES)) == len(REMARK_CUES)
    for cue in REMARK_CUES:
        assert isinstance(cue, str) and 0 < len(cue.encode("utf-8")) <= 500
        # Each cue is guidance: one short sentence, the conversation's language, new wording,
        # no results or promises (contracts/voice-session.md).
        assert "one short sentence" in cue and "language of the conversation" in cue
        assert "differently from your earlier remarks" in cue
        assert "no results" in cue and "no promises" in cue
    # The scheduler takes times only, so no caller or model text can reach a cue.
    assert list(inspect.signature(WaitFeedback).parameters) == [
        "started",
        "cues",
        "telemetry",
        "correlation_id",
    ]


def test_the_runner_speaks_on_the_timetable_and_ends_at_the_budget():
    clock = Clock()
    said = []
    wait = WaitFeedback(started=clock.now)

    async def say(cue):
        assert wait.remark(clock.now) == cue
        said.append((round(clock.now - 100.0, 3), cue))

    asyncio.run(wait.run(clock, say, sleep=clock.sleep, over=lambda: clock.now >= 130.0))
    assert said == list(zip([2.5, 7.5, 13.5, 20.5, 28.5], REMARK_CUES, strict=False))
    assert wait.report is not None
    assert (wait.report.reason, wait.report.remarks) == ("budget", 5)


def test_the_runner_stops_at_the_end_and_survives_a_failed_remark():
    clock = Clock()
    said = []
    wait = WaitFeedback(started=clock.now)

    async def say(cue):
        said.append((round(clock.now - 100.0, 3), cue))
        if len(said) == 1:
            raise PermissionError("live_context_unavailable")
        assert wait.remark(clock.now) == cue
        # The answer arrives right after the second remark.
        wait.end("answer", clock.now + 0.5)

    asyncio.run(wait.run(clock, say, sleep=clock.sleep, over=lambda: False))
    # The pause passes, but the remark that wasn't sent neither counts nor moves the rotation on.
    assert said == [(2.5, REMARK_CUES[0]), (7.5, REMARK_CUES[0])]
    assert wait.report is not None
    assert (wait.report.reason, wait.report.remarks) == ("answer", 1)


def test_the_runner_looks_again_after_a_withheld_remark():
    clock = Clock()
    offered = []
    wait = WaitFeedback(started=clock.now)

    async def say(cue):
        offered.append(round(clock.now - 100.0, 3))

    asyncio.run(wait.run(clock, say, sleep=clock.sleep, over=lambda: clock.now >= 103.0))
    assert offered[:3] == [2.5, 2.6, 2.7] and len(offered) <= 6
    assert (wait.report.reason, wait.report.remarks) == ("budget", 0)
