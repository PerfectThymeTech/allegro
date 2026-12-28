"""What each failed conversation of a draft did in the run of the live version, as one table."""

from datetime import UTC, datetime

import pytest

from management_app.models.evaluation_runs import Counts, JudgeRef, RunDetails
from management_app.models.judging import Result
from management_app.services.quality_comparison import compare
from management_app.services.run_summary import ConversationSummary, RunSummary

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
