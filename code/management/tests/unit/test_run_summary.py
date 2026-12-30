"""What passed in a run, as one table of made-up conversations and results."""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from management_app.models.answer_limits import SUGGESTED
from management_app.models.evaluation import EvaluationDamaged, parse
from management_app.models.evaluation import summary as stored
from management_app.models.evaluation_runs import AnswerGroup, Counts, Run, RunAnswers, RunFigures
from management_app.models.judging import Finding, Result, unjudged_call
from management_app.services.judging import Talk
from management_app.services.run_reading import latest_of
from management_app.services.run_summary import summarize
from tests.evaluation_double import (
    HANDOVER_JUDGE,
    JUDGE,
    SPEECH_JUDGE,
    TOOL_USE_JUDGE,
    TURN_TAKING_JUDGE,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)
CALLERS = [f"caller-{digit:032x}" for digit in (1, 2)]
DATASET = {"id": f"dataset-{1:032x}", "version": 1}
JUDGES = {
    "gate": JUDGE | {"gate": True, "gateThreshold": 90},
    "strict": JUDGE | {"gate": True, "gateThreshold": 100},
    "advice": JUDGE,
    "voice": JUDGE | {"gate": True, "channels": "voice"},
    "handover": HANDOVER_JUDGE | {"gate": True},
    "cases": JUDGE | {"gate": True, "appliesTo": "datasets"},
    "text": JUDGE | {"gate": True, "channels": "text"},
    "grounded": JUDGE | {"gate": True, "reads": ["transcript", "trace"]},
    "tools": TOOL_USE_JUDGE | {"gate": True, "appliesTo": "both", "channels": "both"},
    "speech": SPEECH_JUDGE,
}
# These need the times of a call, so the table of what each judge is asked leaves them out.
TIMED = {"timed": TURN_TAKING_JUDGE, "timed gate": TURN_TAKING_JUDGE | {"gate": True}}
IDS = {name: f"judge-{digit:032x}" for digit, name in enumerate(JUDGES | TIMED)}
VERSIONS = {
    (IDS[name], 1): parse("judge", content | {"name": name})
    for name, content in (JUDGES | TIMED).items()
}


def made(
    judges, talks, *, state="finished", scored=True, cases=(), case_judges=(), kept=None, **call
):
    """A run with the talks of one caller, each a state or the outcomes by judge, then the cases.

    With `channel="voice"` the talks are calls. `kept` has the limits and the figures of the run.
    """
    items, results = [], []
    for position, talk in enumerate([*talks, *cases]):
        ended = talk if isinstance(talk, str) else "finished"
        caller = position < len(talks)
        tested = (
            {"simulated_caller": {"id": CALLERS[0], "version": 1}} | call
            if caller
            else {"dataset_id": DATASET["id"], "dataset_version": 1, "case": position}
        )
        reason = {"reason": "conversation_broke"} if ended == "failed" else {}
        ending = {"ending": "goal_reached"} if caller and ended == "finished" else {}
        items.append({"position": position, "state": ended} | tested | reason | ending)
        for name, outcome in {} if isinstance(talk, str) else talk.items():
            found = (
                {"outcome": "score", "score": outcome}
                if isinstance(outcome, int)
                else {"outcome": outcome}
            )
            found |= {
                "error": {"cause": "unavailable"},
                "not_applicable": {"cause": "no_times" if name in TIMED else "no_expected_agent"},
            }.get(outcome, {"turn": 0, "reason": f"{name} says so"})
            case = {"dataset_id": DATASET["id"], "dataset_version": 1, "position": position}
            results.append(
                Result(
                    run=1,
                    item=position,
                    judge={"id": IDS[name], "version": 1},
                    revision_id="made-up-revision",
                    revision_number=1,
                    at=NOW,
                    **(
                        {"simulated_caller": tested["simulated_caller"]}
                        if caller
                        else {"case": case}
                    ),
                    **found,
                )
            )
    going_on = state == "active"
    callers = [
        {"id": caller, "version": 1, "name": "Made up", "judges": refs}
        for caller, refs in zip(
            CALLERS, ([{"id": IDS[name], "version": 1} for name in judges], []), strict=True
        )
    ]
    run = Run(
        id="run-1",
        number=1,
        state=state,
        reason="revision_changed" if state == "stopped" else None,
        revision_id="made-up-revision",
        revision_number=1,
        datasets=[DATASET] if cases else [],
        started_at=NOW,
        started_by="made-up-editor-id",
        started_by_name="Made-up Editor",
        ended_at=None if going_on else NOW,
        judged_at=NOW if scored and not going_on else None,
        counts={
            name: [item["state"] for item in items].count(name) for name in Counts.model_fields
        },
        items=items,
        callers=callers,
        judges=[{"id": IDS[name], "version": 1} for name in case_judges] or None,
        **(kept or {}),
    )
    return run, results


def summary(judges, talks, **options):
    """Count what `made` returns."""
    return summarize(*made(judges, talks, **options), VERSIONS)


@pytest.mark.parametrize(
    ("judges", "talk", "scored", "standing", "judge"),
    [
        (["gate"], {"gate": "pass"}, True, "passed", None),
        (["gate"], {"gate": 4}, True, "passed", None),
        (["gate"], {"gate": 3}, True, "failed", "gate"),
        (["gate"], {"gate": "fail"}, True, "failed", "gate"),
        (["gate"], {"gate": "unsure"}, True, "failed", "gate"),
        (["gate"], "failed", True, "error", None),
        (["gate"], "failed", False, "error", None),
        (["gate"], "cancelled", True, "cancelled", None),
        (["gate"], {"gate": "error"}, True, "error", "gate"),
        # One judge that can block is enough, whatever the others say.
        (["strict", "gate"], {"strict": "pass", "gate": "fail"}, True, "failed", "gate"),
        (["strict", "gate"], {"strict": "error", "gate": "fail"}, True, "failed", "gate"),
        (["strict", "gate"], {"gate": "fail"}, False, "failed", "gate"),
        (["strict", "gate"], {"gate": "error"}, False, "error", "gate"),
        # A missing score is awaited while the run is being scored, and an error afterwards.
        (["strict", "gate"], {"strict": "pass"}, False, "open", None),
        (["strict", "gate"], {"strict": "pass"}, True, "error", "gate"),
        # A judge that can't block never decides, and one that doesn't apply isn't asked.
        (["gate", "advice"], {"gate": "pass", "advice": "fail"}, True, "passed", None),
        (["gate", "advice"], {"gate": "pass"}, False, "passed", None),
        (["gate", "speech"], {"gate": "pass", "speech": 1}, True, "passed", None),
        (["gate", "speech"], {"gate": "pass", "speech": "error"}, True, "passed", None),
        (["speech"], {"speech": 5}, True, "no_verdict", None),
        (["gate", "advice"], {"gate": "error", "advice": "fail"}, True, "error", "gate"),
        (["gate", "advice"], {"gate": "fail", "advice": "fail"}, True, "failed", "gate"),
        (["advice"], {"advice": "fail"}, True, "no_verdict", None),
        (["advice"], "failed", True, "error", None),
        ([], {}, True, "no_verdict", None),
        (["handover"], {"handover": "not_applicable"}, True, "no_verdict", None),
        (["voice", "handover"], {}, False, "no_verdict", None),
    ],
)
def test_how_a_conversation_counts(judges, talk, scored, standing, judge):
    found = summary(judges, [talk], scored=scored)
    (shown,) = found.conversations
    assert (shown.standing, shown.judge, shown.caller) == (standing, judge, CALLERS[0])
    assert shown.reason == (f"{judge} says so" if standing == "failed" else None)
    assert (shown.judged_by and shown.judged_by.id) == (IDS[judge] if judge else None)
    # What only an advisory judge failed is named, and doesn't change how it counts.
    advised = standing != "failed" and "advice" in talk and talk["advice"] == "fail"
    advice = ("advice", "advice says so") if advised else (None, None)
    assert (shown.advised_by, shown.advice) == advice
    # Without a judge that can block, a conversation can't pass or fail.
    counted = talk != "cancelled" and not {"gate", "strict"}.isdisjoint(judges)
    share = int(standing == "passed"), int(counted)
    assert found.callers == {CALLERS[0]: share, CALLERS[1]: (0, 0)}
    assert (found.called, found.cases) == (share, (0, 0))


PASS, FAIL, ERROR = {"gate": "pass"}, {"gate": "fail"}, {"gate": "error"}


@pytest.mark.parametrize(
    ("judges", "talks", "options", "verdict", "rate"),
    [
        # Passed, errors, counted and percentage of the first judge.
        (["gate"], [PASS] * 9 + [FAIL], {}, "passed", (9, 0, 10, 90)),
        (["gate"], [PASS] * 9 + [ERROR], {}, "passed", (9, 1, 10, 90)),
        (["gate"], [PASS] * 9 + ["failed"], {}, "passed", (9, 1, 10, 90)),
        (["gate"], [PASS] * 9 + [{}], {}, "passed", (9, 1, 10, 90)),
        # 89.9 % is shown as 89 % and is below 90 %.
        (["gate"], [PASS] * 169 + [FAIL] * 19, {}, "failed", (169, 0, 188, 89)),
        (["gate"], ["failed"], {}, "failed", (0, 1, 1, 0)),
        (["strict"], [{"strict": "pass"}] * 199 + [{"strict": 3}], {}, "failed", (199, 0, 200, 99)),
        (["advice"], [{"advice": "fail"}], {}, "no_verdict", (0, 0, 1, 0)),
        (["advice", "gate"], [PASS | {"advice": "fail"}], {}, "passed", (0, 0, 1, 0)),
        # What doesn't apply is in no rate, also when the conversation broke.
        (["handover", "gate"], [PASS, "failed"], {}, "failed", (0, 0, 0, None)),
        (["voice"], [{}], {}, "no_verdict", (0, 0, 0, None)),
        ([], [{}], {}, "no_verdict", None),
        (["gate"], [PASS, {}], {"scored": False}, "scoring", (1, 0, 1, 100)),
        (["gate"], [PASS, "running"], {"state": "active"}, None, (1, 0, 1, 100)),
        # An early end has no verdict, but keeps what was there. A broken one stays an error.
        (["gate"], [PASS, "cancelled"], {"state": "cancelled"}, "cancelled", (1, 0, 1, 100)),
        (["gate"], ["failed", "cancelled"], {"state": "stopped"}, "stopped", (0, 1, 1, 0)),
        # With cases in the same run, their judges can block it as well.
        (
            ["gate"],
            [PASS],
            {"cases": [{"cases": "fail"}], "case_judges": ["cases"]},
            "failed",
            (1, 0, 1, 100),
        ),
        (
            ["gate"],
            [PASS],
            {"cases": [{"gate": "fail"}, "failed"], "case_judges": ["gate"]},
            "failed",
            (1, 1, 3, 33),
        ),
    ],
)
def test_the_rate_of_a_judge_and_the_verdict_of_a_run(judges, talks, options, verdict, rate):
    found = summary(judges, talks, **options)
    assert found.verdict == verdict
    rows = [(row.passed, row.errors, row.counted, row.percentage) for row in found.judges]
    assert rows[:1] == ([rate] if rate else [])
    assert all((row.id, row.version) in VERSIONS for row in found.judges)


@pytest.mark.parametrize(
    ("judges", "talks", "cases", "called", "of_cases"),
    [
        (["gate"], [PASS, FAIL], [PASS, PASS, FAIL], (1, 2), (2, 3)),
        (["gate"], [PASS, "cancelled"], ["failed", "cancelled", ERROR], (1, 1), (0, 2)),
        (["gate"], [], [PASS], (0, 0), (1, 1)),
        # Only the cases have a judge that can block.
        (["advice"], [{"advice": "fail"}, "failed"], [PASS, FAIL], (0, 0), (1, 2)),
    ],
)
def test_how_many_cases_and_callers_passed(judges, talks, cases, called, of_cases):
    found = summary(judges, talks, cases=cases, case_judges=["gate"])
    assert (found.called, found.cases) == (called, of_cases)
    # The callers don't count for the dataset, but for all conversations.
    assert found.datasets == {(DATASET["id"], 1): of_cases}
    assert found.share == (called[0] + of_cases[0], called[1] + of_cases[1])


@pytest.mark.parametrize("channel", [None, "voice"])
@pytest.mark.parametrize("name", [name for name in JUDGES if name != "speech"])
def test_a_judge_counts_for_a_conversation_exactly_when_it_is_asked(name, channel):
    judge, spoken = VERSIONS[IDS[name], 1], channel == "voice"
    asked = Talk("", "", None, [], {}, [], caller=True, spoken=spoken).request(judge)
    [row] = summary([name], [{name: "pass"}], channel=channel).judges
    fits = {None: {"gate", "strict", "advice", "cases", "text", "grounded", "tools"}}.get(
        channel, {"gate", "strict", "advice", "cases", "voice"}
    )
    assert (not isinstance(asked, Finding)) == (name in fits)
    assert row.counted == (name in fits)
    if spoken and name in {"grounded", "tools"}:
        assert (asked.outcome, asked.cause) == ("not_applicable", "no_trace")


def test_a_call_that_misses_a_threshold_fails_the_run_and_a_judge_without_its_trace_doesnt():
    judges = ["gate", "tools"]
    found = summary(judges, [FAIL], cases=[PASS], case_judges=["gate"], channel="voice")
    assert (found.verdict, found.called, found.cases) == ("failed", (0, 1), (1, 1))
    assert summary(judges, [PASS], channel="voice").verdict == "passed"


@pytest.mark.parametrize(
    ("name", "slow", "verdict", "percentage"),
    [
        ("timed", 2, "passed", 90),
        ("timed gate", 1, "passed", 95),
        ("timed gate", 2, "failed", 90),
    ],
)
def test_turn_taking_blocks_a_run_only_with_its_gate(name, slow, verdict, percentage):
    """Of 20 calls some are too slow. One more has no times, which would lower the rate."""
    outcomes = ["pass"] * (20 - slow) + ["fail"] * slow + ["not_applicable"]
    talks = [PASS | {name: outcome} for outcome in outcomes]
    found = summary([name, "gate"], talks, channel="voice")
    row = found.judges[0]
    assert (found.verdict, row.counted, row.percentage) == (verdict, 20, percentage)


def test_a_call_without_times_doesnt_count_for_the_pass_rate_of_its_run():
    talks = [{"timed gate": outcome} for outcome in ("pass", "fail", "not_applicable")]
    for some in (talks, talks[:2]):
        found = summary(["timed gate"], some, channel="voice")
        assert (found.verdict, found.share) == ("failed", (1, 2))


@pytest.mark.parametrize(
    ("judges", "unjudged"),
    [
        (["tools"], True),
        (["tools", "grounded", "text"], True),
        (["tools", "advice"], True),
        (["tools", "gate"], False),
        (["advice"], True),
        (["text"], True),
        ([], True),
    ],
)
def test_a_call_has_no_verdict_without_a_blocking_judge_that_can_score_it(judges, unjudged):
    summaries = [stored(VERSIONS[IDS[name], 1]) for name in judges]
    assert unjudged_call(summaries) is unjudged


def test_a_judge_that_cannot_be_read_gives_no_verdict(monkeypatch):
    monkeypatch.delitem(VERSIONS, (IDS["gate"], 1))
    with pytest.raises(EvaluationDamaged):
        summary(["gate"], [PASS])


def limited(most_ms, *, blocks, count=10):
    """The suggested limits, and answers of which 90 % with a handover came within this time."""
    enough = {"half_ms": 1000, "most_ms": most_ms} if count >= 10 else {}
    slow = AnswerGroup(count=count, slowest=0, slowest_ms=9000, **enough)
    answers = RunAnswers(handover=slow, direct=AnswerGroup(count=0), untimed=0, estimated=0)
    figures = RunFigures(pass_rate=None, response_ms=None, voice_turns=0, answers=answers)
    limits = SUGGESTED.model_copy(update={"blocks": blocks})
    return {"quality": True, "limits": limits, "figures": figures}


@pytest.mark.parametrize(
    ("judges", "talk", "kept", "verdict", "late"),
    [
        (["gate"], PASS, limited(6001, blocks=True), "failed", 1),
        (["gate"], FAIL, limited(6001, blocks=True), "failed", 1),
        (["advice"], {"advice": "pass"}, limited(6001, blocks=True), "failed", 1),
        ([], {}, limited(6001, blocks=True), "failed", 1),
        # As advice a limit changes nothing.
        (["gate"], PASS, limited(6001, blocks=False), "passed", 0),
        (["advice"], {"advice": "pass"}, limited(6001, blocks=False), "no_verdict", 0),
        # Kept limits help no judge and replace none.
        (["gate"], PASS, limited(6000, blocks=True), "passed", 0),
        (["gate"], FAIL, limited(6000, blocks=True), "failed", 0),
        (["advice"], {"advice": "pass"}, limited(6000, blocks=True), "no_verdict", 0),
        # What can't be judged counts as not missed: too few answers, no times, an older run.
        (["gate"], PASS, limited(9000, blocks=True, count=9), "passed", 0),
        (["gate"], PASS, limited(9000, blocks=True) | {"figures": None}, "passed", 0),
        (["gate"], PASS, limited(9000, blocks=True) | {"limits": None}, "passed", 0),
    ],
)
def test_a_missed_limit_fails_a_run_only_if_it_blocks(judges, talk, kept, verdict, late):
    found = summary(judges, [talk], channel="voice", kept=kept)
    assert (found.verdict, len(found.late)) == (verdict, late)


def test_an_early_end_has_no_verdict_from_a_limit():
    late = limited(9000, blocks=True) | {"figures": None}
    ended = {"state": "cancelled", "channel": "voice", "kept": late}
    assert summary(["gate"], [PASS, "cancelled"], **ended).verdict == "cancelled"
    waiting = {"scored": False, "channel": "voice", "kept": late}
    assert summary(["gate"], [{}], **waiting).verdict == "scoring"


def test_a_summary_that_was_read_before_it_was_scored_is_judged_again():
    """Without a judge the scores are complete before the figures are stored."""

    async def scenario():
        kept = limited(9000, blocks=True)
        runs = SimpleNamespace(store=SimpleNamespace(results=AsyncMock(return_value=[])))
        early, stored_later = (
            made([], [{}], channel="voice", kept=kept | figures)[0]
            for figures in ({"figures": None}, {})
        )
        known = await latest_of(runs, early, None)
        assert (known.summary.scored, known.summary.verdict) == (True, "no_verdict")
        latest = await latest_of(runs, stored_later, known)
        assert (latest.summary.verdict, latest.figures) == ("failed", kept["figures"])
        assert await latest_of(runs, stored_later, latest) is latest

    asyncio.run(scenario())
