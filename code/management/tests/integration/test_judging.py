"""Results of judges in made-up storage."""

import asyncio
import copy
from datetime import UTC, datetime

import pytest

from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.models.evaluation import EvaluationRefused
from management_app.models.judging import Result
from tests.evaluation_double import DATASET_ID, JUDGE_ID, AuditDouble, RecordsDouble

NOW = datetime(2026, 12, 26, 23, 59, tzinfo=UTC)


def made_up_result(**fields):
    return Result(
        **{
            "run": 1,
            "item": 0,
            "judge": {"id": JUDGE_ID, "version": 2},
            "case": {"dataset_id": DATASET_ID, "dataset_version": 1, "position": 0},
            "revision_id": "made-up-revision",
            "revision_number": 4,
            "outcome": "pass",
            "turn": 1,
            "reason": "The card is ordered in turn 1.",
            "model": "made-up-model",
            "at": NOW,
        }
        | fields
    )


def test_a_second_result_for_the_same_conversation_and_judge_changes_nothing():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        assert await store.add_result(made_up_result())
        assert await store.add_result(made_up_result(item=1))
        before = copy.deepcopy(records.documents)
        assert not await store.add_result(made_up_result(outcome="fail"))
        assert records.documents == before
        assert await store.results(1, 0) == [made_up_result()]
        records.documents["run-1", f"run-1-item-0-{JUDGE_ID}"]["score"] = 5
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.results(1, 0)

    asyncio.run(scenario())
