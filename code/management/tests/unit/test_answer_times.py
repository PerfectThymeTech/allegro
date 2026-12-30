"""How long callers wait for the answer in a run, with a handover and without."""

from datetime import UTC, datetime

import pytest

from management_app.models.answer_limits import SUGGESTED
from management_app.models.evaluation_runs import AnswerGroup, CallerItem, RunAnswers, RunFigures
from management_app.services.answer_times import answers_of, judged_by
from management_app.services.run_figures import figures

CALLER = {"id": f"caller-{1:032x}", "version": 1}
NOW = datetime(2026, 1, 1, tzinfo=UTC)
NONE = AnswerGroup(count=0)


def call(position, *answers, untimed=0, **fields):
    """A finished call from (time in ms, with a handover) or (time, handover, estimated)."""
    times = [
        {"turn": turn, "answer_ms": wait, "handover": handover, "estimated": bool(estimated)}
        for turn, (wait, handover, *estimated) in enumerate(answers, 1)
    ]
    ended = {"state": "finished", "ending": "goal_reached", "ended_at": NOW}
    kept = {"answers": times, "untimed": untimed} | fields
    return CallerItem.model_validate(
        {"position": position, "simulated_caller": CALLER, "channel": "voice"} | ended | kept
    )


def direct(*waits):
    return [(wait, False) for wait in waits]


@pytest.mark.parametrize(
    ("waits", "half", "most"),
    [
        (range(100, 1000, 100), None, None),
        # The 5th and the 9th of 10, and the 6th and the 10th of 11.
        (range(100, 1100, 100), 500, 900),
        (range(100, 1200, 100), 600, 1000),
        ([700] * 10, 700, 700),
        ([100] * 9 + [9000], 100, 100),
        ([100] * 8 + [9000] * 2, 100, 9000),
    ],
)
def test_a_group_has_the_times_that_half_and_90_percent_of_its_answers_keep(waits, half, most):
    listed = list(waits)
    # In two calls and with the slowest first, as the order says nothing.
    found = answers_of([call(0, *direct(*listed[:3:-1])), call(1, *direct(*listed[3::-1]))])
    assert (found.direct.count, found.direct.half_ms, found.direct.most_ms) == (
        len(listed),
        half,
        most,
    )
    assert found.direct.slowest_ms == max(listed) and found.handover == NONE


def test_each_group_counts_alone_and_names_the_first_of_its_slowest_conversations():
    calls = [
        call(2, (900, True), (400, False), untimed=2),
        call(4, (8400, True, True), (2000, False)),
        call(7, (8400, True), (300, False, True), untimed=1),
    ]
    assert answers_of(reversed(calls)) == RunAnswers(
        handover=AnswerGroup(count=3, slowest=4, slowest_ms=8400),
        direct=AnswerGroup(count=3, slowest=4, slowest_ms=2000),
        untimed=3,
        estimated=2,
    )


def test_a_call_without_any_time_is_counted_and_an_older_one_makes_the_run_not_measured():
    silent = call(0, untimed=4)
    assert answers_of([silent]) == RunAnswers(handover=NONE, direct=NONE, untimed=4, estimated=0)
    older = call(1, answers=None, untimed=None)
    assert answers_of([silent, older]) is None
    assert answers_of([]) is None


def test_a_run_without_these_times_keeps_its_form():
    assert "answers" not in figures((1, 1), []).model_dump(mode="json", by_alias=True)


GROUP = {"count": 10, "halfMs": 500, "mostMs": 900, "slowest": 0, "slowestMs": 1000}


@pytest.mark.parametrize(
    "wrong",
    [
        {"count": 9},
        {"count": 0},
        {"halfMs": None},
        {"mostMs": 400},
        {"slowestMs": 800},
        {"slowest": None},
    ],
)
def test_values_that_dont_fit_together_are_damage(wrong):
    kept = {"passRate": 1, "responseMs": None, "voiceTurns": 0}
    answers = {"handover": GROUP, "direct": {"count": 0}, "untimed": 0, "estimated": 10}
    assert RunFigures.model_validate(kept | {"answers": answers})
    for damaged in (answers | {"handover": GROUP | wrong}, answers | {"estimated": 11}):
        with pytest.raises(ValueError, match="invalid_run_figures"):
            RunFigures.model_validate(kept | {"answers": damaged})


@pytest.mark.parametrize(
    ("measured", "state"), [(5999, "kept"), (6000, "kept"), (6001, "missed"), (None, "open")]
)
def test_a_limit_is_kept_missed_or_open_by_the_exact_time(measured, state):
    half = None if measured is None else 100
    group = AnswerGroup(
        count=10 if measured else 9, half_ms=half, most_ms=measured, slowest=3, slowest_ms=9000
    )
    answers = RunAnswers(handover=group, direct=NONE, untimed=0, estimated=0)
    found = judged_by(SUGGESTED, answers)
    named = [(one.group, one.share, one.limit_ms) for one in found]
    assert named == [
        ("handover", 50, 4000),
        ("handover", 90, 6000),
        ("direct", 50, 2500),
        ("direct", 90, 4000),
    ]
    assert (found[1].state, found[1].measured_ms, found[1].slowest) == (state, measured, 3)
    assert [one.state for one in found[2:]] == ["open", "open"]


def test_limits_without_times_are_open_and_a_run_without_limits_has_none():
    assert [one.state for one in judged_by(SUGGESTED, None)] == ["open"] * 4
    assert judged_by(None, None) == []
