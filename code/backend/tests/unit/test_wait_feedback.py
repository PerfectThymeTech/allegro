"""Spoken remarks while a voice delegation waits (feature 008, US3, R10, FR-024 to FR-029).

The scheduler runs on a fake clock: the first remark at 2.5 s, then one every 10 s after the last
remark or agent progress report, never over the caller's or GPT-Live's words.
"""

import asyncio
import inspect
import json

import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services.wait_feedback import (
    END_REASONS,
    FIRST_REMARK_SECONDS,
    MAX_REMARKS,
    REMARK_CUES,
    REMARK_EVERY_SECONDS,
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


def test_the_timetable_is_a_first_remark_at_2_5_s_then_one_every_10_s():
    assert (FIRST_REMARK_SECONDS, REMARK_EVERY_SECONDS, SPEAKING_SECONDS, MAX_REMARKS) == (
        2.5,
        10.0,
        0.5,
        10,
    )
    wait = WaitFeedback(started=0.0)
    said = remarks_until(wait, 30.0)
    assert [at for at, _cue in said] == [2.5, 12.5, 22.5]
    assert [cue for _at, cue in said] == list(REMARK_CUES[:3])


def test_an_agent_progress_report_restarts_the_timer():
    wait = WaitFeedback(started=0.0)
    wait.progress(1.0)
    assert remarks_until(wait, 10.75) == []
    assert wait.remark(11.0) == REMARK_CUES[0]
    wait.progress(15.0)
    assert wait.remark(21.0) is None
    assert wait.remark(25.0) == REMARK_CUES[1]


def test_the_first_words_of_gpt_live_count_as_the_first_remark():
    # Words, and the remarks that follow: words after the first remark don't move the next one.
    for words, expected in (
        ([], [2.5, 12.5, 22.5]),
        ([1.0], [11.0, 21.0]),
        ([-0.5], [9.5, 19.5]),
        ([-9.0], [2.5, 12.5, 22.5]),
        ([1.0, 2.0], [12.0, 22.0]),
        ([5.0], [2.5, 12.5, 22.5]),
    ):
        wait, said, now = WaitFeedback(started=0.0), [], -10.0
        while now <= 25.0:
            if now in words:
                wait.words(now)
            if now >= 0 and wait.remark(now) is not None:
                said.append(now)
            now += 0.25
        assert said == expected, words


def test_words_from_before_a_late_transcript_are_no_first_remark():
    wait = WaitFeedback(started=0.0)
    wait.words(-1.0)
    wait.caller(0.5)
    assert wait.ready_at() == 2.5
    wait.words(1.0)
    wait.caller(1.5)
    assert wait.ready_at() == 11.0


def test_no_remark_while_the_caller_or_gpt_live_speaks_words():
    wait = WaitFeedback(started=0.0)
    # The caller is speaking when the first remark is due: it waits until 0.5 s of quiet.
    wait.caller(2.25)
    assert wait.remark(2.5) is None
    assert wait.remark(2.7) is None
    assert wait.remark(2.75) == REMARK_CUES[0]
    # GPT-Live speaks words (an output transcript delta) when the next one is due.
    wait.words(12.5)
    assert wait.remark(12.75) is None
    assert wait.remark(13.0) == REMARK_CUES[1]
    # Both quiet: the timetable continues from the last remark.
    assert wait.remark(22.75) is None
    assert wait.remark(23.0) == REMARK_CUES[2]


def test_only_words_hold_a_remark_back():
    """Output audio without a transcript is no input at all: the scheduler learns only of
    transcript words, caller speech and progress reports."""
    for name in ("caller", "words", "progress"):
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
    later = WaitFeedback(started=0.0, cue=wait.next_cue)
    assert later.remark(2.5) != said[-1]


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
        wait.progress(51.0)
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
        "cue",
        "telemetry",
        "correlation_id",
    ]


def test_the_runner_speaks_on_the_timetable_and_ends_at_the_budget():
    clock = Clock()
    said = []

    async def say(cue):
        said.append((round(clock.now - 100.0, 3), cue))

    async def scenario():
        wait = WaitFeedback(started=clock.now)
        await wait.run(clock, say, sleep=clock.sleep, over=lambda: clock.now >= 130.0)
        return wait

    wait = asyncio.run(scenario())
    assert said == [(2.5, REMARK_CUES[0]), (12.5, REMARK_CUES[1]), (22.5, REMARK_CUES[2])]
    assert wait.report is not None
    assert (wait.report.reason, wait.report.remarks) == ("budget", 3)


def test_the_runner_stops_at_the_end_and_survives_a_failed_remark():
    clock = Clock()
    said = []
    wait = WaitFeedback(started=clock.now)

    async def say(cue):
        said.append(cue)
        if len(said) == 1:
            raise PermissionError("live_context_unavailable")
        # The answer arrives right after the second remark.
        wait.end("answer", clock.now + 0.5)

    asyncio.run(wait.run(clock, say, sleep=clock.sleep, over=lambda: False))
    assert said == list(REMARK_CUES[:2])
    assert wait.report is not None
    assert (wait.report.reason, wait.report.remarks) == ("answer", 2)
