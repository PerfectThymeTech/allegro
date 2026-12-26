"""Evaluation runs in made-up storage."""

import asyncio
import copy
import json
from datetime import UTC, datetime, timedelta

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore, Item, Version
from management_app.metrics import ManagementMetrics
from management_app.models.evaluation import EvaluationRefused, parse, summary
from management_app.models.evaluation_runs import (
    OPEN_RUNS,
    Answer,
    Counts,
    DatasetRef,
    Run,
    RunItem,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns
from tests.evaluation_double import DATASET, PRIVATE, AuditDouble, ControlDouble, RecordsDouble
from tests.unit.test_metrics import points

NOW = datetime(2026, 12, 26, 23, 59, tzinfo=UTC)
DATASET_ID = f"dataset-{7:032x}"
OTHER_ID = f"dataset-{8:032x}"
EDITOR = Actor(key="made-up-editor-id", name="Made-up Editor", editor=True, tester=False)
TESTER = Actor(key="made-up-tester-id", name="Made-up Tester", editor=False, tester=True)
NOBODY = Actor(key="made-up-other-id", name="Made-up Other", editor=False, tester=False)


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


class Setup:
    """The service over made-up storage with a live revision that a test can change."""

    def __init__(self):
        self.control, self.records, self.audit = ControlDouble(), RecordsDouble(), AuditDouble()
        self.live = {"id": "made-up-revision", "revisionNumber": 4}
        self.datasets = EvaluationStore(self.control, AuditDouble())
        self.store = EvaluationRunStore(self.records, self.audit)
        self.service = EvaluationRuns(
            self.datasets, self.store, self.read_active, clock=lambda: NOW
        )

    async def read_active(self):
        if isinstance(self.live, Exception):
            raise self.live
        return None if self.live is None else (self.live, '"made-up-etag"')

    async def add(self, item_id=DATASET_ID, *, channels=("text",), number=1, archived=False):
        case = DATASET["cases"][0]
        content = parse(
            "dataset", DATASET | {"cases": [case | {"channel": channel} for channel in channels]}
        )
        who = {"changed_at": NOW, "changed_by": "made-up-author-id", "changed_by_name": "Author"}
        item = Item(
            id=item_id,
            kind="dataset",
            latest_version=number,
            archived=archived,
            cases=len(channels),
            summary=summary(content),
            **who,
        )
        version = Version(
            id=f"{item_id}-v{number}",
            kind="dataset",
            item_id=item_id,
            version=number,
            created_at=NOW,
            created_by="made-up-author-id",
            created_by_name="Author",
            cases=len(channels),
            content=content,
        )
        found = await self.datasets.item(item_id)
        assert await self.datasets.commit(item, version, found and found[1])


async def refused(operation, code, problems=()):
    with pytest.raises(EvaluationRefused, match=f"^{code}$") as error:
        await operation
    assert error.value.problems == problems


def test_a_run_has_one_item_per_case_of_the_exact_versions():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text", "both"))
        await setup.add(channels=("text",), number=2)
        await setup.add(OTHER_ID)
        run = await setup.service.start(EDITOR, [(DATASET_ID, 1), (OTHER_ID, 1)])
        assert (run.number, run.state, run.started_at) == (1, "waiting", NOW)
        assert (run.revision_id, run.revision_number) == ("made-up-revision", 4)
        assert run.datasets == [
            DatasetRef(id=DATASET_ID, version=1),
            DatasetRef(id=OTHER_ID, version=1),
        ]
        assert [
            (item.position, item.dataset_id, item.dataset_version, item.case) for item in run.items
        ] == [(0, DATASET_ID, 1, 0), (1, DATASET_ID, 1, 1), (2, OTHER_ID, 1, 0)]
        assert run.counts.waiting == 3
        assert [name for _, name in setup.audit.documents] == ["run-1-started"]
        assert DATASET["cases"][0]["turns"][0] not in json.dumps(setup.records.run(1))
        assert (await setup.service.start(EDITOR, [(OTHER_ID, 1)])).number == 2

    asyncio.run(scenario())


def test_a_refused_run_names_the_dataset_version_and_stores_nothing():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text", "voice"))
        await setup.add(channels=(), number=2)
        await setup.add(OTHER_ID, archived=True)
        for operation in (setup.service.start, setup.service.estimate):
            await refused(operation(EDITOR, []), "invalid", (("datasets", "empty"),))
            await refused(
                operation(
                    EDITOR,
                    [
                        (DATASET_ID, 1),
                        (DATASET_ID, 1),
                        (DATASET_ID, 2),
                        (DATASET_ID, 3),
                        (OTHER_ID, 1),
                        (f"dataset-{9:032x}", 1),
                        ("made-up private text", 1),
                    ],
                ),
                "invalid",
                (
                    (f"{DATASET_ID}-v1", "voice_only"),
                    (f"{DATASET_ID}-v1", "duplicate"),
                    (f"{DATASET_ID}-v2", "empty"),
                    (f"{DATASET_ID}-v3", "not_found"),
                    (f"{OTHER_ID}-v1", "archived"),
                    (f"dataset-{9:032x}-v1", "not_found"),
                    ("datasets.6", "not_found"),
                ),
            )
        assert setup.records.documents == {} and setup.audit.documents == {}

    asyncio.run(scenario())


def test_the_seventh_open_run_and_item_201_are_refused():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text",) * 200)
        await setup.add(OTHER_ID)
        for operation in (setup.service.start, setup.service.estimate):
            await refused(operation(EDITOR, [(DATASET_ID, 1), (OTHER_ID, 1)]), "limit_reached")
        assert setup.records.documents == {}
        assert (await setup.service.start(EDITOR, [(DATASET_ID, 1)])).counts.waiting == 200
        for _ in range(OPEN_RUNS - 1):
            await setup.service.start(EDITOR, [(OTHER_ID, 1)])
        before = copy.deepcopy(setup.records.documents)
        await refused(setup.service.start(EDITOR, [(OTHER_ID, 1)]), "limit_reached")
        assert setup.records.documents == before
        await setup.service.cancel(EDITOR, 3)
        assert (await setup.service.start(EDITOR, [(OTHER_ID, 1)])).number == OPEN_RUNS + 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "live", [None, RuntimeError(PRIVATE), {"id": "made-up-revision"}, {"id": 1}]
)
def test_a_run_needs_a_live_revision(live):
    async def scenario():
        setup = Setup()
        await setup.add()
        setup.live = live
        await refused(setup.service.start(EDITOR, [(DATASET_ID, 1)]), "unavailable")
        assert setup.records.documents == {}

    asyncio.run(scenario())


def test_an_estimate_counts_greetings_and_turns_and_stores_nothing():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text", "both"))
        estimate = await setup.service.estimate(TESTER, [(DATASET_ID, 1)])
        # Two cases with a greeting and two turns each, 10 seconds a turn, three at a time.
        assert (estimate.conversations, estimate.seconds) == (2, 20)
        assert setup.records.calls == [] and setup.audit.calls == []

    asyncio.run(scenario())


def test_editors_change_runs_and_testers_only_read_them():
    async def scenario():
        setup = Setup()
        await setup.add()
        service, chosen = setup.service, [(DATASET_ID, 1)]
        await service.start(EDITOR, chosen)
        await setup.store.add_answer(Answer(run=1, item=0, turn=0, at=NOW, texts=["made-up"]))
        for reader in (EDITOR, TESTER):
            assert (await service.estimate(reader, chosen)).conversations == 1
            (listed,) = await service.runs(reader)
            read = await service.run(reader, 1)
            assert (listed.number, listed.started_by_name) == (1, "Made-up Editor")
            assert read.items[0].state == "waiting"
            for shown in (listed, read):
                assert EDITOR.key not in shown.model_dump_json()
            assert [answer.texts for answer in await service.answers(reader, 1, 0)] == [["made-up"]]
            await refused(service.run(reader, 2), "not_found")
            await refused(service.answers(reader, 2, 0), "not_found")
            await refused(service.answers(reader, 1, 1), "not_found")
        setup.control.calls.clear()
        setup.records.calls.clear()
        for actor in (TESTER, NOBODY):
            await refused(service.start(actor, chosen), "forbidden")
            await refused(service.cancel(actor, 1), "forbidden")
        for operation in (
            service.estimate(NOBODY, chosen),
            service.runs(NOBODY),
            service.run(NOBODY, 1),
            service.answers(NOBODY, 1, 0),
        ):
            await refused(operation, "forbidden")
        assert setup.control.calls == [] and setup.records.calls == []

    asyncio.run(scenario())


def test_cancelling_a_waiting_run_ends_it_at_once():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text", "text"))
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        # The cancel holds even when its audit record can't be stored yet.
        setup.audit.failing = True
        run = await setup.service.cancel(EDITOR, 1)
        assert (run.state, run.cancelled_at, run.ended_at) == ("cancelled", NOW, NOW)
        assert run.counts.cancelled == 2 and EDITOR.key not in run.model_dump_json()
        setup.audit.failing = False
        assert await setup.service.cancel(EDITOR, 1) == run
        assert [name for _, name in setup.audit.documents] == ["run-1-started", "run-1-cancelled"]
        await refused(setup.service.cancel(EDITOR, 2), "not_found")

    asyncio.run(scenario())


def test_cancelling_an_active_run_leaves_its_running_item_to_finish_its_turn():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("text", "text"))
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])

        def activate(run):
            running = run.items[0].model_copy(update={"state": "running", "started_at": NOW})
            return run.changed(state="active", active_at=NOW, items=[running, run.items[1]])

        await setup.store.change(1, activate)
        run = await setup.service.cancel(EDITOR, 1)
        assert (run.state, run.ended_at) == ("cancelled", None)
        assert [item.state for item in run.items] == ["running", "cancelled"]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("state", "fields"), [("finished", {}), ("stopped", {"reason": "no_item_started"})]
)
def test_cancelling_a_run_that_already_stopped_changes_nothing(state, fields):
    async def scenario():
        setup = Setup()
        await setup.add()
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        await setup.store.change(1, lambda run: ended(run, state, **fields))
        before = await setup.service.run(EDITOR, 1)
        assert await setup.service.cancel(EDITOR, 1) == before
        assert await setup.service.run(EDITOR, 1) == before
        assert [name for _, name in setup.audit.documents] == ["run-1-started", "run-1-finished"]

    asyncio.run(scenario())
