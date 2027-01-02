"""What each failed conversation of a draft did in the run of the live version, as one table."""

from datetime import UTC, datetime

import pytest

from management_app.models.evaluation_runs import (
    AnswerGroup,
    Counts,
    JudgeRef,
    RunAnswers,
    RunDetails,
)
from management_app.models.judging import Result
from management_app.services.quality_comparison import EarlierTimes, compare
from management_app.services.run_summary import ConversationSummary, RunSummary
from management_app.state.answer_times import answer_rows, compared_with

NOW = datetime(2026, 1, 1, tzinfo=UTC)
FIRST, SECOND = (f"judge-{digit:032x}" for digit in (1, 2))
CASE = {"dataset_id": f"dataset-{1:032x}", "dataset_version": 2, "case": 3}
CALLER = {"simulated_caller": {"id": f"caller-{1:032x}", "version": 2}}
OTHER = CASE | {"case": 0}


def run_of(*items):
    counts = {name: 0 for name in Counts.model_fields} | {"finished": len(items)}
    return RunDetails(
        number=1,
        state="finished",
        revision_id="made-up-revision",
        revision_number=4,
        datasets=[],
        started_at=NOW,
        started_by_name="Made-up Editor",
        ended_at=NOW,
        counts=counts,
        items=[{"position": place, "state": "finished"} | item for place, item in enumerate(items)],
    )


def said(judge=FIRST, version=1, item=1, **finding):
    tested = {"case": {"dataset_id": CASE["dataset_id"], "dataset_version": 2, "position": 3}}
    judged = {} if "cause" in finding else {"turn": 1, "reason": "Made up"}
    return Result(
        run=1,
        item=item,
        judge={"id": judge, "version": version},
        revision_id="made-up-revision",
        revision_number=4,
        at=NOW,
        **tested,
        **judged,
        **finding,
    )


PASSED, FAILED = said(outcome="pass"), said(outcome="fail")


@pytest.mark.parametrize("tested", [CASE, CALLER])
@pytest.mark.parametrize(
    ("changes", "results", "label"),
    [
        ({}, [PASSED], "new"),
        ({}, [said(outcome="score", score=4)], "new"),
        ({}, [FAILED], "also_live"),
        ({}, [said(outcome="unsure")], "also_live"),
        ({}, [said(outcome="score", score=3)], "also_live"),
        # Only the judge that the row names counts, in the same version.
        ({}, [PASSED, said(SECOND, outcome="fail")], "new"),
        ({}, [FAILED, said(SECOND, outcome="pass")], "also_live"),
        ({}, [said(SECOND, outcome="pass")], "not_compared"),
        ({}, [said(version=2, outcome="pass")], "not_compared"),
        ({}, [said(item=0, outcome="pass")], "not_compared"),
        ({}, [], "not_compared"),
        ({}, [said(outcome="error", cause="unavailable")], "not_compared"),
        ({}, [said(outcome="not_applicable", cause="channel")], "not_compared"),
        ({"state": "failed", "reason": "conversation_broke"}, [PASSED], "not_compared"),
        ({"state": "cancelled"}, [PASSED], "not_compared"),
        ({"version": 1}, [PASSED], "not_compared"),
        ({"gone": True}, [PASSED], "not_compared"),
    ],
)
def test_what_a_failure_of_the_draft_did_live(tested, changes, results, label):
    changes = dict(changes)
    there = dict(tested)
    if "version" in changes:
        version = changes.pop("version")
        there |= (
            {"dataset_version": version}
            if tested is CASE
            else {"simulated_caller": tested["simulated_caller"] | {"version": version}}
        )
    if changes.pop("gone", False):
        there = CASE | {"case": 9}
    failure = ConversationSummary(
        0, None, "failed", "First", judged_by=JudgeRef(id=FIRST, version=1)
    )
    passed = ConversationSummary(1, None, "passed")
    # In the live run the same conversation has another position.
    found = compare(
        run_of(tested, OTHER),
        RunSummary("failed", True, [failure, passed], [], {}),
        run_of(OTHER, there | changes),
        results,
    )
    assert found == {0: label}


def waits(half, most):
    """The times of a run whose other group has too few answers."""
    group = AnswerGroup(
        count=12 if half else 3, half_ms=half, most_ms=most, slowest=0, slowest_ms=9000
    )
    return RunAnswers(handover=group, direct=AnswerGroup(count=0), untimed=0, estimated=0)


@pytest.mark.parametrize(
    ("own", "other", "words"),
    [
        ((4149, 8400), (3600, 6400), ("0.5 s slower", "2.0 s slower")),
        ((3600, 6400), (4149, 8400), ("0.5 s faster", "2.0 s faster")),
        # Both look the same on the page, or differ there although they are close.
        ((4149, 6000), (4051, 6000), ("No change", "No change")),
        ((4151, 6000), (4149, 6000), ("0.1 s slower", "No change")),
        ((4149, 8400), (None, None), ("No value to compare", "No value to compare")),
        ((None, None), (4149, 8400), ("", "")),
        ((4149, 8400), None, ("", "")),
    ],
)
def test_words_say_how_much_slower_or_faster_the_answers_came(own, other, words):
    earlier = EarlierTimes(2, waits(*other) if other else None)
    handover, direct = answer_rows(waits(*own), [], earlier)
    assert (handover["half_change"], handover["most_change"]) == words
    assert (direct["half_change"], direct["most_change"]) == ("", "")


@pytest.mark.parametrize(
    ("own", "other", "words"),
    [
        (
            (4149, 8400),
            (3600, 6400),
            ("3.6 s with 1 call at a time", "6.4 s with 1 call at a time"),
        ),
        ((4149, 8400), (None, None), ("No value to compare", "No value to compare")),
        ((None, None), (3600, 6400), ("", "")),
        ((4149, 8400), None, ("", "")),
    ],
)
def test_the_times_of_a_run_with_another_number_of_calls_stand_there_without_a_difference(
    own, other, words
):
    earlier = EarlierTimes(2, waits(*other) if other else None, at_once=1)
    handover, _ = answer_rows(waits(*own), [], earlier, at_once=2)
    assert (handover["half_change"], handover["most_change"]) == words
    # A run without times says so, whatever its number was.
    missing = compared_with(EarlierTimes(2, None, at_once=1), "R13", draft=True, at_once=2)
    assert missing == "Not compared: run 2 on R13 has no times to the answer."


@pytest.mark.parametrize("draft", [True, False])
def test_a_note_names_the_other_run_or_says_why_there_is_none(draft):
    assert compared_with(EarlierTimes(2, waits(4149, 8400)), "R13", draft=draft) == (
        "Compared with run 2 on R13."
    )
    assert compared_with(EarlierTimes(2, None), "R13", draft=draft) == (
        "Not compared: run 2 on R13 has no times to the answer."
    )
    earlier = "" if draft else "earlier "
    assert compared_with(None, "R13", draft=draft) == (
        f"Not compared: no {earlier}finished run on R13 can be shown."
    )
    handover, _ = answer_rows(waits(4149, 8400), [], None)
    assert handover["half_change"] == ""
