"""Evaluation runs in made-up storage."""

import asyncio
import copy
import json
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import pairwise
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from management_app.adapters.backend_connection import TurnPermits
from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore, Item, Version
from management_app.adapters.judge_client import JudgeFailed
from management_app.adapters.text_relay import send_turn
from management_app.metrics import ManagementMetrics
from management_app.models.evaluation import EvaluationRefused, parse, summary
from management_app.models.evaluation_runs import (
    CALLS_AT_ONCE,
    OPEN_RUNS,
    Answer,
    CallerTurn,
    Counts,
    DatasetRef,
    Run,
    RunItem,
)
from management_app.models.judging import Result
from management_app.services.caller_conversation import ask_caller
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns, EvaluationTask
from management_app.services.evaluation_talk import VOICE_CALLERS
from management_app.services.judging import ModelPlaces
from tests.contract.test_permit_vector import CONTRACT
from tests.evaluation_double import (
    CALLER,
    DATASET,
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    AuditDouble,
    ControlDouble,
    RecordsDouble,
)
from tests.unit.test_backend_connection import sse
from tests.unit.test_metrics import points
from tests.voice_double import Voices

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


def test_only_the_counter_is_exempt_from_the_expiry_of_its_container():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())

        def exempt():
            return {key[1] for key, kept in records.documents.items() if kept.get("ttl") == -1}

        for _ in range(2):
            await store.start(made_up_run)
            assert exempt() == {"counter"}
        # A counter that an earlier version stored counts on and gets the mark.
        del records.documents["runs", "counter"]["ttl"]
        assert (await store.start(made_up_run)).number == 3
        await store.add_answer(Answer(run=1, item=0, turn=0, at=NOW, texts=["made-up"]))
        assert await store.add_result(
            Result(
                run=1,
                item=0,
                judge={"id": JUDGE_ID, "version": 1},
                case={"dataset_id": DATASET_ID, "dataset_version": 1, "position": 0},
                revision_id="made-up-revision",
                revision_number=4,
                outcome="pass",
                turn=1,
                reason="made-up",
                model="made-up-model",
                at=NOW,
            )
        )
        assert exempt() == {"counter"}
        assert len(records.documents) == 6
        assert sum("ttl" in kept for kept in records.documents.values()) == 1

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


def test_a_start_whose_reply_is_lost_counts_as_started():
    async def scenario():
        records = RecordsDouble()
        store = EvaluationRunStore(records, AuditDouble())
        write = records.execute_item_batch

        async def lost(**call):
            await write(**call)
            raise TimeoutError

        records.execute_item_batch = lost
        run = await store.start(made_up_run)
        assert run.number == 1 and (await store.run(1))[0] == run
        assert await store.open_runs() == [1]

        async def lost_to_another(**call):
            await write(**call)
            records.documents["runs", "run-2"]["startedBy"] = "made-up-other-id"
            raise TimeoutError

        records.execute_item_batch = lost_to_another
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.start(made_up_run)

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
            self.datasets,
            self.store,
            self.read_active,
            environment="local",
            clock=self.clock,
            discard=self.discard,
        )

    async def discard(self, identifier):
        pytest.fail(f"only a run on a draft has a copy, not {identifier}")

    def clock(self):
        return NOW

    async def read_active(self):
        if isinstance(self.live, Exception):
            raise self.live
        return None if self.live is None else (self.live, '"made-up-etag"')

    async def add(self, item_id=DATASET_ID, *, channels=("text",), number=1, archived=False):
        """Store a case for each channel; "audio" stands for a case with a clip."""
        case = DATASET["cases"][0]
        clip = {"id": f"clip-{1:032x}", "durationMs": 3000, "digest": "0" * 64}
        cases = [
            case
            | ({"channel": "voice", "clip": clip} if channel == "audio" else {"channel": channel})
            for channel in channels
        ]
        content = parse("dataset", DATASET | {"cases": cases})
        await self.store_item(item_id, "dataset", content, len(channels), number, archived)

    async def store_item(self, item_id, kind, content, cases, number, archived):
        who = {"changed_at": NOW, "changed_by": "made-up-author-id", "changed_by_name": "Author"}
        item = Item(
            id=item_id,
            kind=kind,
            latest_version=number,
            archived=archived,
            cases=cases,
            summary=summary(content),
            **who,
        )
        version = Version(
            id=f"{item_id}-v{number}",
            kind=kind,
            item_id=item_id,
            version=number,
            created_at=NOW,
            created_by="made-up-author-id",
            created_by_name="Author",
            cases=cases,
            content=content,
        )
        found = await self.datasets.item(item_id)
        assert await self.datasets.commit(item, version, found and found[1])

    async def add_judge(self, digit, content=JUDGE, *, number=1, archived=False):
        item_id, content = f"judge-{digit:032x}", parse("judge", content)
        await self.store_item(item_id, "judge", content, 0, number, archived)
        return item_id


async def refused(operation, code, problems=()):
    with pytest.raises(EvaluationRefused, match=f"^{code}$") as error:
        await operation
    assert error.value.problems == problems


def test_the_calls_at_the_same_time_have_the_identities_that_the_runtime_expects():
    assert VOICE_CALLERS == tuple(CONTRACT["CALLER_IDENTITIES"])
    assert len(VOICE_CALLERS) >= CALLS_AT_ONCE


@pytest.mark.parametrize(
    ("choice", "stored"),
    [
        ({"purpose": "quality", "calls": True}, 1),
        ({"purpose": "quality", "calls": True, "at_once": 2}, 2),
        ({"purpose": "quality", "at_once": 2}, None),
        ({"calls": True, "at_once": 2}, None),
    ],
)
def test_only_a_quality_run_with_calls_stores_how_many_it_holds_at_the_same_time(choice, stored):
    async def scenario():
        setup = Queue()
        await setup.add_caller(digit=1)
        await setup.add_caller(digit=2, channel="voice")
        start = partial(setup.service.start, EDITOR, conversations=1, **choice)
        for number in (0, CALLS_AT_ONCE + 1):
            wrong = start(at_once=number)
            await refused(wrong, "invalid", (("calls_at_once", "range"),))
        await start()
        assert setup.run().get("callsAtOnce") == stored

    asyncio.run(scenario())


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


def test_a_run_remembers_the_judges_of_datasets_in_their_current_version():
    async def scenario():
        setup = Setup()
        await setup.add()
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        judge = await setup.add_judge(1, number=3)
        other = await setup.add_judge(2, JUDGE | {"appliesTo": "datasets"})
        await setup.add_judge(3, JUDGE | {"appliesTo": "callers"})
        await setup.add_judge(4, archived=True)
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        await setup.add_judge(1, number=4)
        run, _ = await setup.store.run(2)
        assert {(found.id, found.version) for found in run.judges} == {(judge, 3), (other, 1)}
        # A run without judges has the form of a run from before judges existed.
        assert not {"judges", "judgedAt", "quality", "draft"} & {*setup.records.run(1)}
        assert (await setup.store.run(1))[0].judges is None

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


def test_a_run_leaves_audio_cases_out_and_the_estimate_counts_them():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("audio", "text", "audio", "both"))
        await setup.add(OTHER_ID, channels=("audio",))
        chosen = [(DATASET_ID, 1), (OTHER_ID, 1)]
        estimate = await setup.service.estimate(TESTER, chosen)
        assert (estimate.conversations, estimate.seconds, estimate.audio_cases) == (2, 20, 3)
        run = await setup.service.start(EDITOR, chosen)
        # Each item keeps the place of its case in the version, so results belong to the right one.
        assert [(item.position, item.dataset_id, item.case) for item in run.items] == [
            (0, DATASET_ID, 1),
            (1, DATASET_ID, 3),
        ]
        assert run.datasets == [DatasetRef(id=DATASET_ID, version=1)]

    asyncio.run(scenario())


def test_a_run_needs_a_text_case_and_only_text_cases_count_for_the_limit():
    async def scenario():
        setup = Setup()
        await setup.add(channels=("audio",) * 2)
        await setup.add(channels=("audio", "voice"), number=2)
        await setup.add(OTHER_ID, channels=("text",) * 200)
        for operation in (setup.service.start, setup.service.estimate):
            await refused(
                operation(EDITOR, [(DATASET_ID, 1)]),
                "invalid",
                ((f"{DATASET_ID}-v1", "audio_only"),),
            )
            await refused(
                operation(EDITOR, [(DATASET_ID, 2)]),
                "invalid",
                ((f"{DATASET_ID}-v2", "voice_only"),),
            )
        assert setup.records.documents == {}
        run = await setup.service.start(EDITOR, [(DATASET_ID, 1), (OTHER_ID, 1)])
        assert run.counts.waiting == 200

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


class Clock(asyncio.SelectorEventLoop):
    """A loop whose time jumps to the next timer, so an hour passes at once."""

    def __init__(self):
        super().__init__()
        self.seconds = 0.0
        select = self._selector.select

        def passed(timeout):
            assert timeout is not None, "nothing is left to happen"
            self.seconds += max(timeout, 0)
            return select(0)

        self._selector.select = passed

    def time(self):
        return self.seconds


def play(scenario):
    asyncio.run(scenario(), loop_factory=Clock)


class Runtime:
    """The public text endpoint: `answer` may return another response than the made-up one."""

    def __init__(self):
        self.requests, self.busy, self.conversations = [], set(), 0
        self.answer, self.origins = lambda sent: None, {"quality_run"}
        self.seen = lambda: None

    async def handle(self, request):
        body = json.loads(request.content)
        permit = json.loads(body["permit"])
        assert (permit["mode"], permit["tenantId"]) == ("text", "made-up-tenant")
        assert permit["origin"] in self.origins, "every turn says that it belongs to a run"
        sent = SimpleNamespace(
            caller=permit["actorId"],
            conversation=body.get("conversationId"),
            text=body.get("text"),
            revision=permit.get("revision"),
            language=permit.get("language"),
            at=asyncio.get_running_loop().time(),
        )
        assert sent.caller not in self.busy, "the runtime allows one conversation per person"
        self.requests.append(sent)
        self.busy.add(sent.caller)
        try:
            self.seen()
            await asyncio.sleep(2)
            other = self.answer(sent)
            if isinstance(other, Exception):
                raise other
            return other or self.said(sent)
        finally:
            self.busy.discard(sent.caller)

    def said(self, sent):
        if sent.text is None:
            self.conversations += 1
            sent.conversation = f"conversation-{self.conversations}"
        return sse(
            ("conversation", {"conversationId": sent.conversation}),
            ("text.delta", {"messageId": "made-up-1", "text": f"{PRIVATE} answer to "}),
            ("text.completed", {"messageId": "made-up-1", "text": str(sent.text)}),
        )

    @property
    def texts(self):
        return [sent.text for sent in self.requests]


def problem(status, code, reason=None):
    return httpx.Response(status, json={"code": code} | ({"reason": reason} if reason else {}))


FULL = problem(503, "capacity_unavailable", "capacity_unavailable")
TURNS = DATASET["cases"][0]["turns"]


CALLER_ID = f"caller-{5:032x}"
WRITTEN = "made-up instructions of this caller"
REVISION = {
    "agents": [
        {"agentId": "agent-welcome", "name": "Welcome", "role": "welcome"},
        {"agentId": "agent-cards", "name": "Cards", "role": "ordinary"},
        {"agentId": "agent-goodbye", "name": "Goodbye", "role": "goodbye"},
    ]
}


def says(message, then="go_on"):
    return CallerTurn(message=message, next=then, model="made-up-model")


class Queue(Setup):
    """The service with its background task, a made-up runtime and a clock that jumps.

    `caller_replies` are the next messages of the simulated callers, which then always go on.
    """

    # Other work of the background task.
    speech = None

    def __init__(self):
        super().__init__()
        self.runtime, self.model, self.voices = Runtime(), ModelPlaces(), Voices()
        self.caller_replies, self.caller_asked = [], []

    def clock(self):
        return NOW + timedelta(seconds=asyncio.get_running_loop().time())

    async def caller_turn(self, request, *, actor_id, conversation_id):
        assert conversation_id and actor_id.startswith("evaluation-")
        self.caller_asked.append(json.loads(json.dumps(request)))
        await asyncio.sleep(1)
        reply = self.caller_replies.pop(0) if self.caller_replies else says(f"{PRIVATE} question")
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def add_caller(self, *, digit=5, number=1, archived=False, minutes=5, turns=3, **fields):
        limits = {"minutes": minutes, "turns": turns}
        content = CALLER | {"channel": "text", "instructions": WRITTEN, "limits": limits} | fields
        item_id = f"caller-{digit:032x}"
        await self.store_item(item_id, "caller", parse("caller", content), 0, number, archived)
        return item_id

    async def read_revision(self, revision):
        assert revision == "made-up-revision"
        return REVISION

    async def started(self, items=1, runs=1):
        await self.add(channels=("text",) * items)
        for _ in range(runs):
            await self.service.start(EDITOR, [(DATASET_ID, 1)])

    @asynccontextmanager
    async def working(self):
        signer = SimpleNamespace(sign=lambda claims: claims.model_dump_json(by_alias=True))
        token = SimpleNamespace(token="synthetic-workload-token", expires_on=1e12)
        send = partial(
            send_turn,
            origin="runtime.example",
            audience="made-up-audience",
            credential=SimpleNamespace(get_token=AsyncMock(return_value=token)),
            permits=TurnPermits(signer, self.clock),
            transport=httpx.MockTransport(self.runtime.handle),
        )
        engine = EvaluationTask(
            self.service,
            send,
            partial(ask_caller, self, partial(self.model.taken, trying=False)),
            self.read_revision,
            self.voices.client(self.clock),
            issuer="made-up-issuer",
            audience="made-up-audience",
            tenant_id="made-up-tenant",
            speech=self.speech,
        )
        task = asyncio.create_task(engine.run())
        try:
            yield engine.talks
            assert not task.done()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def until(self, reached, *, minutes=90):
        """The run or runs once `reached` holds, looked at every second."""
        async with asyncio.timeout(minutes * 60):
            while not reached():  # noqa: ASYNC110 - the condition is any stored state
                await asyncio.sleep(1)

    def run(self, number=1):
        return self.records.run(number)

    def item(self, position=0, number=1):
        found = self.run(number)["items"][position]
        return found["state"], found["reason"]

    async def ended(self, number=1):
        await self.until(lambda: self.run(number)["settled"])
        found = self.run(number)
        return found["state"], found["reason"]


def test_a_large_run_never_has_more_than_three_items_running():
    async def scenario():
        queue, most = Queue(), []
        await queue.started(items=200)

        def seen():
            counts = queue.run()["counts"]
            assert sum(counts.values()) == 200
            most.append((counts["running"], len(queue.runtime.busy)))

        queue.runtime.seen = seen
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert max(most) == (3, 3)
        assert queue.run()["counts"]["finished"] == 200
        assert {sent.caller for sent in queue.runtime.requests} == {
            "evaluation-1",
            "evaluation-2",
            "evaluation-3",
        }
        assert len(queue.runtime.requests) == 200 * 3

    play(scenario)


def test_turns_go_in_order_and_each_answer_is_stored_before_the_next_turn():
    async def scenario():
        queue, stored = Queue(), []
        await queue.started(runs=2)
        queue.runtime.seen = lambda: stored.append(
            sum(bucket == "run-1" for bucket, _ in queue.records.documents)
        )
        async with queue.working():
            assert await queue.ended(2) == ("finished", None)
        assert queue.runtime.texts == [None, *TURNS] * 2
        assert stored[:3] == [0, 1, 2]
        assert [sent.conversation for sent in queue.runtime.requests[1:3]] == ["conversation-1"] * 2
        assert queue.run()["items"][0]["conversationId"] == "conversation-1"
        assert queue.run(1)["endedAt"] <= queue.run(2)["activeAt"]
        answers = await queue.service.answers(TESTER, 1, 0)
        assert [answer.texts for answer in answers] == [
            [f"{PRIVATE} answer to {text}"] for text in (None, *TURNS)
        ]

    play(scenario)


@pytest.mark.parametrize(
    "full",
    [
        FULL,
        problem(502, "upstream_unavailable"),
        httpx.Response(503, text="made-up gateway page"),
        httpx.ConnectError("made-up"),
        httpx.ConnectTimeout("made-up"),
    ],
)
def test_an_item_waits_while_the_runtime_is_full_at_the_greeting(full):
    async def scenario():
        queue = Queue()
        await queue.started()
        queue.runtime.answer = lambda sent: full if len(queue.runtime.requests) <= 6 else None
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 1)
            await asyncio.sleep(3)
            assert queue.item() == ("waiting", None) and queue.run()["lastItemStartedAt"] is None
            assert await queue.ended() == ("finished", None)
        assert queue.item() == ("finished", None)
        times = [sent.at for sent in queue.runtime.requests[:7]]
        pauses = [later - earlier - 2 for earlier, later in pairwise(times)]
        assert pauses == pytest.approx([5, 10, 20, 40, 60, 60], abs=0.1)

    play(scenario)


@pytest.mark.parametrize(
    "full",
    [FULL, problem(503, "capacity_unavailable", "manager_busy"), httpx.ConnectError("made-up")],
)
def test_an_item_waits_while_the_runtime_is_full_at_a_later_turn(full):
    async def scenario():
        queue = Queue()
        await queue.started()
        queue.runtime.answer = lambda sent: full if len(queue.runtime.requests) in {2, 3} else None
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 2)
            await asyncio.sleep(3)
            assert queue.item() == ("running", None)
            assert await queue.ended() == ("finished", None)
        assert queue.runtime.texts == [None, TURNS[0], TURNS[0], *TURNS]
        assert queue.runtime.conversations == 1

    play(scenario)


def test_a_run_stops_when_no_item_could_start_for_an_hour():
    async def scenario():
        queue = Queue()
        await queue.started(items=4, runs=2)
        queue.runtime.answer = lambda sent: FULL if queue.run(2)["state"] == "waiting" else None
        async with queue.working():
            await queue.until(lambda: asyncio.get_running_loop().time() > 59 * 60)
            assert queue.run()["state"] == "active"
            assert await queue.ended() == ("stopped", "no_item_started")
            assert asyncio.get_running_loop().time() < 63 * 60
            assert queue.run()["counts"]["cancelled"] == 4
            assert await queue.ended(2) == ("finished", None)

    play(scenario)


@pytest.mark.parametrize(
    ("at", "broken", "reason"),
    [
        (1, problem(403, "permission_denied"), "refused"),
        (1, httpx.ReadTimeout("made-up"), "conversation_broke"),
        (2, problem(502, "upstream_unavailable"), "conversation_broke"),
        (2, httpx.Response(504), "conversation_broke"),
        (2, httpx.ReadError("made-up"), "conversation_broke"),
        (
            2,
            sse(
                ("text.delta", {"messageId": "made-up-1", "text": "made-up"}),
                ("error", {"code": "capacity_unavailable", "reason": "capacity_unavailable"}),
            ),
            "conversation_broke",
        ),
        (
            2,
            sse(("conversation", {"conversationId": "made-up-other"})),
            "conversation_broke",
        ),
        (1, sse(("text.delta", {"messageId": "a", "text": "b"})), "conversation_broke"),
        # A stream that just ends without `text.completed` was cut off.
        (
            1,
            sse(
                ("conversation", {"conversationId": "conversation-1"}),
                ("text.delta", {"messageId": "made-up-1", "text": "made-up"}),
            ),
            "conversation_broke",
        ),
        (2, sse(("conversation", {"conversationId": "conversation-1"})), "conversation_broke"),
    ],
)
def test_an_item_that_broke_fails_and_is_not_repeated(at, broken, reason):
    async def scenario():
        queue = Queue()
        await queue.started()
        queue.runtime.answer = lambda sent: broken if len(queue.runtime.requests) == at else None
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert queue.item() == ("failed", reason)
        assert len(queue.runtime.requests) == at

    play(scenario)


def test_an_item_that_takes_more_than_ten_minutes_fails():
    async def scenario():
        queue = Queue()
        await queue.started()
        queue.runtime.answer = lambda sent: FULL if sent.text else None
        async with queue.working():
            assert await queue.ended() == ("finished", None)
            assert 600 <= asyncio.get_running_loop().time() < 610
        assert queue.item() == ("failed", "time_limit")

    play(scenario)


@pytest.mark.parametrize("without_app", [5, 2 * 60 * 60])
def test_after_a_restart_started_items_fail_and_the_others_continue(without_app):
    async def scenario():
        queue = Queue()
        await queue.started(items=5)
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 6)
        assert queue.run()["counts"]["running"] == 3
        sent = len(queue.runtime.requests)
        # The time without the app doesn't count as time in which no item could start.
        await asyncio.sleep(without_app)
        restarted = asyncio.get_running_loop().time()
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert asyncio.get_running_loop().time() - restarted < 60
        assert [queue.item(position) for position in range(5)] == [
            *[("failed", "interrupted")] * 3,
            *[("finished", None)] * 2,
        ]
        assert len(queue.runtime.requests) == sent + 2 * 3

    play(scenario)


def test_an_item_that_another_instance_left_behind_fails_after_twelve_minutes():
    async def scenario():
        queue = Queue()
        await queue.started(items=2)
        async with queue.working():
            await queue.until(lambda: queue.run()["counts"]["running"] == 2)

            def taken(run):
                left = run.items[1].model_copy(update={"started_at": queue.clock()})
                return run.changed(items=[run.items[0], left])

            await queue.store.change(1, taken)
            await queue.until(lambda: queue.item()[0] == "finished")
            assert queue.item(1) == ("running", None)
            assert await queue.ended() == ("finished", None)
            assert 12 * 60 <= asyncio.get_running_loop().time() < 13 * 60
        assert queue.item(1) == ("failed", "interrupted")

    play(scenario)


def test_a_cancel_ends_items_after_their_current_turn():
    async def scenario():
        queue = Queue()
        await queue.started(items=5, runs=2)
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 6)
            assert len(queue.runtime.busy) == 3
            run = await queue.service.cancel(EDITOR, 1)
            assert (run.counts.running, run.counts.cancelled) == (3, 2)
            assert await queue.ended() == ("cancelled", None)
            assert queue.run()["counts"]["cancelled"] == 5
            assert all(sent.text in {None, TURNS[0]} for sent in queue.runtime.requests[:6])
            # The turn that was going on is answered and kept.
            assert len(await queue.service.answers(EDITOR, 1, 0)) == 2
            assert queue.run(2)["activeAt"] >= queue.run(1)["endedAt"]
            await queue.ended(2)
        assert [name for _, name in queue.audit.documents if name.startswith("run-1-")] == [
            "run-1-started",
            "run-1-cancelled",
        ]

    play(scenario)


@pytest.mark.parametrize("greeting", [True, False])
def test_a_cancel_ends_a_pause_at_once(greeting):
    async def scenario():
        queue = Queue()
        await queue.started()
        queue.runtime.answer = lambda sent: FULL if greeting or sent.text else None
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 6)
            await asyncio.sleep(5)
            sent, moment = len(queue.runtime.requests), asyncio.get_running_loop().time()
            await queue.service.cancel(EDITOR, 1)
            assert await queue.ended() == ("cancelled", None)
            assert asyncio.get_running_loop().time() <= moment + 2
        assert queue.item() == ("cancelled", None)
        assert len(queue.runtime.requests) == sent

    play(scenario)


@pytest.mark.parametrize(("requests", "broken"), [(2, False), (3, False), (3, True)])
def test_another_live_revision_stops_the_run_and_the_ones_that_wait(requests, broken):
    async def scenario():
        queue = Queue()
        await queue.started(runs=2)

        def answer(_):
            if len(queue.runtime.requests) == requests:
                queue.live = {"id": "made-up-next-revision", "revisionNumber": 5}
                return RuntimeError(PRIVATE) if broken else None
            return None

        queue.runtime.answer = answer
        async with queue.working():
            assert await queue.ended() == ("stopped", "revision_changed")
            assert await queue.ended(2) == ("stopped", "revision_changed")
        assert queue.item() == ("cancelled", None)
        assert len(queue.runtime.requests) == requests
        assert [name for _, name in queue.audit.documents][-2:] == [
            "run-1-finished",
            "run-2-finished",
        ]

    play(scenario)


def test_a_revision_that_goes_live_after_the_last_check_still_stops_the_run():
    async def scenario():
        queue = Queue()
        await queue.started()
        read = queue.service.live_revision

        async def live_revision():
            found = await read()
            if len(await queue.store.answers(1, 0)) == 1 + len(TURNS):
                queue.live = {"id": "made-up-next-revision", "revisionNumber": 5}
            return found

        queue.service.live_revision = live_revision
        async with queue.working():
            assert await queue.ended() == ("stopped", "revision_changed")
        assert queue.item() == ("cancelled", None)

    play(scenario)


def test_nothing_is_sent_while_the_live_revision_is_unknown():
    async def scenario():
        queue = Queue()
        await queue.started()
        known, queue.live = queue.live, RuntimeError(PRIVATE)
        async with queue.working():
            await asyncio.sleep(10 * 60)
            assert queue.runtime.requests == [] and queue.item() == ("waiting", None)
            queue.live = known
            assert await queue.ended() == ("finished", None)

    play(scenario)


def test_an_answer_that_cannot_be_stored_fails_its_item():
    async def scenario():
        queue, reader = Queue(), InMemoryMetricReader()
        queue.store.metrics = ManagementMetrics(mode="local", reader=reader)
        await queue.started()
        write = queue.records.execute_item_batch

        async def broken(**call):
            if call["partition_key"] == "run-1":
                raise RuntimeError(PRIVATE)
            return await write(**call)

        queue.records.execute_item_batch = broken
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert queue.item() == ("failed", "not_stored")
        assert queue.runtime.texts == [None]
        (point,) = points(reader)["caller.dependency.failures"]
        assert (point.attributes["dependency"], point.value) == ("evaluation_store", 1)

    play(scenario)


def test_nothing_is_sent_until_a_change_of_the_run_is_stored():
    async def scenario():
        queue = Queue()
        await queue.started()
        write, fails = queue.records.execute_item_batch, []

        async def broken(**call):
            document = call["batch_operations"][0][1][-1]
            running = document.get("counts", {}).get("running")
            if running and len(fails) < 3:
                fails.append(len(queue.runtime.requests))
                # The first of them is stored, although its result is lost.
                if len(fails) == 1:
                    await write(**call)
                raise RuntimeError(PRIVATE)
            return await write(**call)

        queue.records.execute_item_batch = broken
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert fails == [0, 1, 1]
        assert queue.runtime.texts == [None, *TURNS]

    play(scenario)


def test_the_end_of_a_run_is_audited_later_when_the_audit_storage_fails():
    async def scenario():
        queue = Queue()
        await queue.started(runs=2)
        async with queue.working():
            await queue.until(lambda: len(queue.runtime.requests) == 2)
            queue.audit.failing = True
            # The next run doesn't wait for the audit record of this one.
            await queue.until(lambda: queue.run(2)["endedAt"] is not None)
            assert not queue.run()["settled"]
            queue.audit.failing = False
            await queue.ended()
            await queue.ended(2)
        names = [name for _, name in queue.audit.documents]
        assert sorted(names) == [
            "run-1-finished",
            "run-1-started",
            "run-2-finished",
            "run-2-started",
        ]

    play(scenario)


def test_logs_and_audit_records_hold_no_content(caplog):
    async def scenario():
        queue = Queue()
        await queue.started(items=2)
        queue.runtime.answer = lambda sent: (
            RuntimeError(PRIVATE) if len(queue.runtime.requests) == 3 else None
        )
        async with queue.working():
            await queue.ended()
        audit = json.dumps(list(queue.audit.documents.values()))
        for text in (PRIVATE, *TURNS, DATASET["cases"][0]["name"]):
            assert text not in audit and text not in caplog.text
        assert "Made-up Editor" not in caplog.text and EDITOR.key not in caplog.text
        (line,) = [
            json.loads(record.message)
            for record in caplog.records
            if record.name == "management.evaluation"
        ]
        assert (line["run"], line["state"]) == (1, "finished")
        assert line["counts"] == queue.run()["counts"]
        assert (line["environment"], line["outcome"]) == ("local", "success")
        assert re.fullmatch("[0-9a-f]{32}", line["correlation_id"])
        # The background task works outside of any request, so there is no trace to name.
        assert (line["trace_id"], line["span_id"]) == ("", "")

    caplog.set_level("INFO")
    play(scenario)


def test_a_damaged_run_doesnt_stop_the_others_after_a_restart(caplog):
    async def scenario():
        queue = Queue()
        await queue.started(runs=3)
        queue.run(1)["state"] = PRIVATE
        damaged = copy.deepcopy(queue.run(1))
        async with queue.working():
            assert await queue.ended(2) == await queue.ended(3) == ("finished", None)
        assert queue.run(1) == damaged
        errors = [
            json.loads(record.message) for record in caplog.records if record.levelname == "ERROR"
        ]
        assert {(line["event"], line["error"]) for line in errors} == {
            ("evaluation.task", "EvaluationDamaged")
        }
        assert all("run" not in line for line in errors)
        assert PRIVATE not in caplog.text

    caplog.set_level("INFO", "management.evaluation")
    play(scenario)


def test_an_unexpected_error_fails_the_started_items_and_the_queue_goes_on(caplog):
    async def scenario():
        queue = Queue()
        await queue.started(items=4)
        read, broken = queue.service.datasets.version, [RuntimeError(PRIVATE)]

        async def version(*key):
            if broken:
                raise broken.pop()
            return await read(*key)

        queue.service.datasets.version = version
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        counts = queue.run()["counts"]
        assert counts["failed"] >= 1 and counts["finished"] >= 1
        assert counts["failed"] + counts["finished"] == 4
        assert '"severity": "ERROR"' in caplog.text and PRIVATE not in caplog.text
        assert '"outcome": "failure"' in caplog.text

    caplog.set_level("INFO")
    play(scenario)


def calls():
    """A queue whose runtime also takes conversations of simulated callers."""
    queue = Queue()
    queue.runtime.origins = {"simulated_caller"}
    return queue


def messages(queue, number=1):
    """The stored messages of a run by item, each with its turn and speaker."""
    found = {}
    for (bucket, _), document in queue.records.documents.items():
        if bucket == f"run-{number}" and document["recordType"] == "evaluation-message-v1":
            found.setdefault(document["item"], []).append((document["turn"], document["speaker"]))
    return found


def test_a_run_takes_each_text_caller_in_every_round_with_its_own_judges():
    async def scenario():
        setup = Queue()
        judge = await setup.add_judge(1, number=3)
        for_datasets = await setup.add_judge(2, HANDOVER_JUDGE | {"appliesTo": "datasets"})
        await setup.add()
        own = [judge, for_datasets]
        first = await setup.add_caller(judges=own)
        second = await setup.add_caller(digit=6, number=2, name="Another", judges=own[1:])
        await setup.add_caller(digit=7, channel="voice")
        await setup.add_caller(digit=8, archived=True)
        callers, others = await setup.service.text_callers()
        assert ([caller.entry.id for caller in callers], others) == ([first, second], 1)
        # A turn is two answers, and no caller talks longer than its minutes.
        assert (await setup.service.estimate(TESTER, conversations=2)).seconds == 4 * 60 // 3

        run = await setup.service.start(EDITOR, [(DATASET_ID, 1)], conversations=2, total=5)
        stored = setup.run()
        assert [caller["judges"] for caller in stored["callers"]] == [
            [{"id": judge, "version": 3}],
            [],
        ]
        assert stored["callers"][1]["name"] == "Another"
        assert "case" in stored["items"][0] and "simulatedCaller" not in stored["items"][0]
        assert [item["simulatedCaller"] for item in stored["items"][1:]] == [
            {"id": first, "version": 1},
            {"id": second, "version": 2},
        ] * 2
        assert run.counts.waiting == 5
        await setup.store.settle((await setup.store.run(1))[0])
        (record,) = setup.audit.documents.values()
        assert [caller["id"] for caller in record["simulatedCallers"]] == [first, second]
        assert "Another" not in json.dumps(record)

        # A run of callers alone has no judges of datasets.
        await setup.service.cancel(EDITOR, 1)
        await setup.service.start(EDITOR, conversations=1)
        assert "judges" not in setup.run(2) and setup.run(2)["datasets"] == []

    play(scenario)


def test_a_run_with_callers_has_at_most_200_conversations():
    async def scenario():
        setup = Queue()
        await refused(
            setup.service.start(EDITOR, conversations=1), "invalid", (("callers", "empty"),)
        )
        for digit in range(20):
            await setup.add_caller(digit=digit)
        await setup.add()
        for wrong in (0, 11):
            problems = (("conversations", "out_of_range"),)
            await refused(setup.service.start(EDITOR, conversations=wrong), "invalid", problems)
        case = [(DATASET_ID, 1)]
        await refused(setup.service.start(EDITOR, case, conversations=10), "limit_reached")
        await refused(setup.service.estimate(EDITOR, case, conversations=10), "limit_reached")
        await refused(setup.service.start(EDITOR, case, conversations=10, total=190), "conflict")
        assert setup.records.documents == {}
        run = await setup.service.start(EDITOR, conversations=10, total=200)
        assert run.counts.waiting == 200

    play(scenario)


def test_only_one_open_run_has_callers():
    async def scenario():
        setup = Queue()
        await setup.add()
        await setup.add_caller()
        both = [setup.service.start(EDITOR, conversations=1) for _ in range(2)]
        results = await asyncio.gather(*both, return_exceptions=True)
        assert [getattr(result, "code", None) for result in results] == [None, "conflict"]
        # A run with only cases waits behind it as before.
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        await refused(setup.service.start(EDITOR, conversations=1), "conflict")
        await setup.service.cancel(EDITOR, 1)
        assert (await setup.service.start(EDITOR, conversations=1)).number == 3

    play(scenario)


def test_a_run_holds_its_calls_and_cases_and_stores_every_message():
    async def scenario():
        queue = calls()
        queue.runtime.origins.add("quality_run")
        await queue.add()
        await queue.add_caller(turns=1)
        queue.caller_replies = [says("One"), says("Thanks", "goal_reached")]
        async with queue.working():
            await queue.service.start(EDITOR, [(DATASET_ID, 1)], conversations=1)
            assert await queue.ended() == ("finished", None)
        case, call = queue.run()["items"]
        assert (case["state"], call["state"]) == ("finished", "finished")
        assert (call["ending"], call["messages"]) == ("goal_reached", 4)
        assert messages(queue) == {1: [(0, "agent"), (1, "caller"), (1, "agent"), (2, "caller")]}
        stored = await queue.store.messages(1, 1)
        assert [message.agent_name for message in stored] == ["Welcome", None, "Welcome", None]
        assert "Thanks" not in queue.runtime.texts

    play(scenario)


def test_a_cancel_keeps_the_finished_calls_and_sends_nothing_more():
    async def scenario():
        queue = calls()
        await queue.add_caller(turns=1)
        queue.caller_replies = [says("", "gave_up")]
        async with queue.working():
            await queue.service.start(EDITOR, conversations=8)
            await queue.until(lambda: queue.run()["counts"]["finished"] == 1)
            await queue.until(lambda: queue.runtime.busy)
            await queue.service.cancel(EDITOR, 1)
            sent = len(queue.runtime.requests)
            assert await queue.ended() == ("cancelled", None)
        assert len(queue.runtime.requests) == sent
        assert queue.run()["counts"]["finished"] == 1
        assert queue.run()["counts"]["cancelled"] == 7
        assert {item["ending"] for item in queue.run()["items"]} == {"gave_up", None}

    play(scenario)


@pytest.mark.parametrize("greeting", [True, False])
def test_a_cancel_ends_a_call_that_waits_for_the_runtime(greeting):
    async def scenario():
        queue = calls()
        await queue.add_caller()
        queue.runtime.answer = lambda sent: FULL if greeting or sent.text else None
        async with queue.working():
            await queue.service.start(EDITOR, conversations=1)
            await queue.until(lambda: queue.runtime.requests and not queue.runtime.busy)
            await queue.until(lambda: greeting or any(queue.runtime.texts))
            await asyncio.sleep(3)
            await queue.service.cancel(EDITOR, 1)
            sent = len(queue.runtime.requests)
            assert await queue.ended() == ("cancelled", None)
        assert queue.item() == ("cancelled", None) and len(queue.runtime.requests) == sent

    play(scenario)


def test_a_cancel_ends_a_call_that_waits_for_a_place_at_the_model():
    async def scenario():
        queue = calls()
        await queue.add_caller()
        async with queue.working():
            async with queue.model.taken(trying=False), queue.model.taken(trying=False):
                await queue.service.start(EDITOR, conversations=1)
                await queue.until(lambda: messages(queue))
                await queue.service.cancel(EDITOR, 1)
            assert await queue.ended() == ("cancelled", None)
        assert queue.item() == ("cancelled", None) and queue.caller_asked == []

    play(scenario)


def test_a_new_live_version_stops_a_run_with_callers():
    async def scenario():
        queue = calls()
        await queue.add_caller()
        async with queue.working():
            await queue.service.start(EDITOR, conversations=4)
            await queue.until(lambda: any(queue.runtime.texts))
            queue.live = {"id": "made-up-newer-revision", "revisionNumber": 5}
            sent = len(queue.runtime.requests)
            assert await queue.ended() == ("stopped", "revision_changed")
        assert queue.run()["counts"]["cancelled"] == 4 and len(queue.runtime.requests) == sent

    play(scenario)


def test_after_a_restart_started_calls_fail_and_the_others_continue():
    async def scenario():
        queue = calls()
        await queue.add_caller(turns=1)
        async with queue.working():
            await queue.service.start(EDITOR, conversations=4)
            await queue.until(lambda: any(queue.runtime.texts))
        queue.runtime.busy.clear()
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert [queue.item(position) for position in range(4)] == [
            *[("failed", "interrupted")] * 3,
            ("finished", None),
        ]

    play(scenario)


def test_a_run_keeps_the_versions_that_it_started_with():
    async def scenario():
        queue = calls()
        judge = await queue.add_judge(1)
        caller = await queue.add_caller(turns=1)
        await queue.service.start(EDITOR, conversations=1)
        await queue.add_caller(number=2, instructions="Newer instructions")
        await queue.add_judge(1, number=2)
        async with queue.working():
            assert await queue.ended() == ("finished", None)
        assert {request["instructions"] for request in queue.caller_asked} == {WRITTEN}
        (kept,) = queue.run()["callers"]
        assert (kept["id"], kept["version"]) == (caller, 1)
        assert kept["judges"] == [{"id": judge, "version": 1}]

    play(scenario)


def test_a_message_whose_reply_is_lost_is_stored_once():
    async def scenario():
        queue = calls()
        await queue.add_caller(turns=1)
        store, lost = queue.records.execute_item_batch, []

        async def reply_lost(*, batch_operations, partition_key, retry_write):
            result = await store(
                batch_operations=batch_operations,
                partition_key=partition_key,
                retry_write=retry_write,
            )
            if partition_key == "run-1" and not lost:
                lost.append(partition_key)
                queue.records.failing = True
                asyncio.get_running_loop().call_later(3, recovered)
                raise CosmosHttpResponseError(status_code=503, message=PRIVATE)
            return result

        def recovered():
            queue.records.failing = False

        queue.records.execute_item_batch = reply_lost
        async with queue.working():
            await queue.service.start(EDITOR, conversations=1)
            assert await queue.ended() == ("finished", None)
        assert lost and messages(queue) == {0: [(0, "agent"), (1, "caller"), (1, "agent")]}

        other = (await queue.store.messages(1, 0))[0].model_copy(update={"text": "Another text"})
        await refused(queue.store.add_message(other), "conflict")

    play(scenario)


@pytest.mark.parametrize("stored", [0, 2])
def test_a_call_whose_message_is_refused_until_its_minutes_are_over_is_not_stored(stored):
    async def scenario():
        queue = calls()
        await queue.add_caller(minutes=1)

        def answer(sent):
            if sent.text or not stored:
                queue.records.failing = True
                later = asyncio.get_running_loop().call_later
                later(120, setattr, queue.records, "failing", False)

        queue.runtime.answer = answer
        async with queue.working():
            await queue.service.start(EDITOR, conversations=1)
            assert await queue.ended() == ("finished", None)
        found = queue.run()["items"][0]
        assert queue.item() == ("failed", "not_stored")
        assert (found["ending"], found["messages"]) == (None, stored)
        assert len(messages(queue).get(0, [])) == stored

    play(scenario)


def test_a_call_whose_first_write_never_returns_is_not_stored():
    async def scenario():
        queue = calls()
        await queue.add_caller(minutes=1)
        queue.store.add_message = lambda _message: asyncio.Event().wait()
        async with queue.working():
            await queue.service.start(EDITOR, conversations=1)
            assert await queue.ended() == ("finished", None)
        assert queue.item() == ("failed", "not_stored")

    play(scenario)


@pytest.mark.parametrize(
    ("replies", "limits", "item", "ending"),
    [
        ([], {"minutes": 1, "turns": 50}, ("finished", None), "minute_limit"),
        ([JudgeFailed("unusable_answer")], {}, ("failed", "caller_failed"), None),
    ],
)
def test_the_minutes_end_a_call_and_an_unusable_message_breaks_it(replies, limits, item, ending):
    async def scenario():
        queue = calls()
        queue.caller_replies = replies
        await queue.add_caller(**limits)
        async with queue.working():
            await queue.service.start(EDITOR, conversations=1)
            assert await queue.ended() == ("finished", None)
        found = queue.run()["items"][0]
        assert (queue.item(), found["ending"]) == (item, ending)
        assert found["messages"] == len(messages(queue)[0])

    play(scenario)


def test_a_run_with_callers_has_the_roles_of_every_run():
    async def scenario():
        queue = Queue()
        for actor in (TESTER, NOBODY):
            await refused(queue.service.start(actor, conversations=1), "forbidden")
        await refused(queue.service.estimate(NOBODY, conversations=1), "forbidden")
        assert queue.control.calls == queue.records.calls == []

    play(scenario)


def test_a_run_with_only_cases_keeps_its_stored_form():
    async def scenario():
        setup = Setup()
        await setup.add()
        await setup.service.start(EDITOR, [(DATASET_ID, 1)])
        await setup.store.settle((await setup.store.run(1))[0])
        stored = setup.records.run(1)
        assert not {"callers", "limits", "recordings"} & stored.keys()
        assert set(stored["items"][0]) == {
            "position",
            "datasetId",
            "datasetVersion",
            "case",
            "state",
            "reason",
            "startedAt",
            "endedAt",
            "caller",
            "conversationId",
        }
        (record,) = setup.audit.documents.values()
        assert "simulatedCallers" not in record

    asyncio.run(scenario())
