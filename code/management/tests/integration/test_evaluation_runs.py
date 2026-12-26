"""Evaluation runs in made-up storage."""

import asyncio
import copy
import json
from datetime import UTC, datetime, timedelta

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.metrics import ManagementMetrics
from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import (
    OPEN_RUNS,
    Answer,
    Counts,
    DatasetRef,
    Run,
    RunItem,
)
from tests.evaluation_double import AuditDouble, RecordsDouble
from tests.unit.test_metrics import points

NOW = datetime(2026, 12, 26, 23, 59, tzinfo=UTC)
DATASET_ID = f"dataset-{7:032x}"


def made_up_run(number, *, items=2):
    listed = [
        RunItem(position=index, dataset_id=DATASET_ID, dataset_version=1, case=index)
        for index in range(items)
    ]
    return Run(
        id=f"run-{number}",
        number=number,
        state="waiting",
        revision_id="made-up-revision",
        revision_number=4,
        datasets=[DatasetRef(id=DATASET_ID, version=1)],
        started_at=NOW,
        started_by="made-up-editor-id",
        started_by_name="Made-up Editor",
        counts=Counts.of(listed),
        items=listed,
    )


def ended(run, state="finished", **fields):
    items = [item.model_copy(update={"state": "cancelled", "ended_at": NOW}) for item in run.items]
    return run.changed(state=state, items=items, ended_at=NOW + timedelta(minutes=5), **fields)


def test_two_starts_at_the_same_time_get_different_numbers():
    async def scenario():
        records = RecordsDouble()
        # Two instances of the app overlap during a deployment and share no lock.
        stores = [EvaluationRunStore(records, AuditDouble()) for _ in range(2)]
        started = await asyncio.gather(*(store.start(made_up_run) for store in stores))
        assert sorted(run.number for run in started) == [1, 2]
        assert records.documents["runs", "counter"]["lastNumber"] == 2
        for run in started:
            assert (await stores[0].run(run.number))[0] == run
        assert [info.number for info in await stores[0].runs()] == [2, 1]

    asyncio.run(scenario())


def test_two_starts_at_the_same_time_cannot_pass_the_limit():
    async def scenario():
        records = RecordsDouble()
        stores = [EvaluationRunStore(records, AuditDouble()) for _ in range(2)]
        for _ in range(OPEN_RUNS - 1):
            await stores[0].start(made_up_run)
        results = await asyncio.gather(
            *(store.start(made_up_run) for store in stores), return_exceptions=True
        )
        assert sorted(type(result).__name__ for result in results) == ["EvaluationRefused", "Run"]
        assert await stores[0].open_runs() == list(range(1, OPEN_RUNS + 1))

    asyncio.run(scenario())


def test_a_failed_start_leaves_nothing_and_uses_no_number():
    async def scenario():
        records, reader = RecordsDouble(), InMemoryMetricReader()
        store = EvaluationRunStore(records, AuditDouble())
        store.metrics = ManagementMetrics(mode="local", reader=reader)
        write = records.execute_item_batch

        async def broken(**_):
            records.failing = True
            await write(**_)

        records.execute_item_batch = broken
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.start(made_up_run)
        assert records.documents == {}
        (point,) = points(reader)["caller.dependency.failures"]
        assert point.attributes["dependency"] == "evaluation_store"
        records.failing, records.execute_item_batch = False, write
        assert (await store.start(made_up_run)).number == 1

    asyncio.run(scenario())


def test_a_change_from_an_older_state_is_read_again():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        await store.start(made_up_run)
        seen = []

        def activate(run):
            seen.append(run.state)
            if len(seen) == 1:
                # Another instance changes the run between this read and its write.
                other = run.changed(revision_number=5)
                records.documents["runs", "run-1"] = json.loads(
                    json.dumps(records.run(1) | {"revisionNumber": other.revision_number})
                ) | {"_etag": '"another-instance"'}
            return run.changed(state="active", active_at=NOW)

        changed = await store.change(1, activate)
        assert len(seen) == 2
        assert (changed.state, changed.revision_number) == ("active", 5)
        assert (await store.run(1))[0] == changed
        writes = records.calls.count("batch")
        assert await store.change(1, lambda run: run) == changed
        assert records.calls.count("batch") == writes
        with pytest.raises(EvaluationRefused, match="^not_found$"):
            await store.change(2, activate)

    asyncio.run(scenario())


def test_an_answer_is_stored_once_and_apart_from_its_run():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        await store.start(made_up_run)
        for turn in (1, 0):
            await store.add_answer(
                Answer(run=1, item=1, turn=turn, at=NOW, texts=[f"made-up answer {turn}"])
            )
        before = copy.deepcopy(records.documents)
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.add_answer(Answer(run=1, item=1, turn=0, at=NOW, texts=["another"]))
        assert records.documents == before
        assert [answer.texts for answer in await store.answers(1, 1)] == [
            ["made-up answer 0"],
            ["made-up answer 1"],
        ]
        assert await store.answers(1, 0) == []
        assert "made-up answer" not in json.dumps(records.run(1))

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("state", "fields", "end"),
    [
        ("finished", {}, "finished"),
        ("stopped", {"reason": "revision_changed"}, "finished"),
        ("cancelled", {"cancelled_at": NOW, "cancelled_by": "made-up-other-id"}, "cancelled"),
    ],
)
def test_a_run_has_one_audit_record_for_its_start_and_one_for_its_end(state, fields, end):
    async def scenario():
        records, audit = RecordsDouble(), AuditDouble()
        store = EvaluationRunStore(records, audit)
        run = await store.start(made_up_run)
        audit.failing = True
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.settle(run)
        audit.failing = False
        run = await store.change(1, lambda current: ended(current, state, **fields))
        assert not run.settled
        # Another instance wrote the first record already.
        await store.settle(run)
        settled = await store.settle(run)
        assert settled.settled and (await store.run(1))[0] == settled
        assert [name for _, name in audit.documents] == ["run-1-started", f"run-1-{end}"]
        start, finish = audit.documents.values()
        assert (start["action"], start["actorId"]) == ("start", "made-up-editor-id")
        if end == "cancelled":
            assert (finish["action"], finish["actorId"]) == ("cancel", "made-up-other-id")
        else:
            assert (finish["action"], finish["state"]) == ("finish", state)
            assert finish["reason"] == fields.get("reason")
            assert finish["counts"]["cancelled"] == 2 and "actorId" not in finish
        assert "Made-up Editor" not in json.dumps(list(audit.documents.values()))

    asyncio.run(scenario())


def test_an_audit_record_that_differs_is_never_accepted():
    async def scenario():
        records, audit = RecordsDouble(), AuditDouble()
        store = EvaluationRunStore(records, audit)
        run = await store.start(made_up_run)
        await store.settle(run)
        ((key, stored),) = audit.documents.items()
        audit.documents[key] = stored | {"actorId": "made-up-other-id"}
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.settle(run)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "damage",
    [
        {"counts": {"waiting": 1, "running": 0, "finished": 0, "failed": 0, "cancelled": 0}},
        {"state": "stopped"},
        {"number": 2},
        {"unknown": True},
    ],
)
def test_a_damaged_run_is_unavailable(damage):
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        await store.start(made_up_run)
        records.documents["runs", "run-1"] = records.run(1) | damage
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.run(1)

    asyncio.run(scenario())
