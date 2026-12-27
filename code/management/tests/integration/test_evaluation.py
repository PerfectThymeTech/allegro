"""Callers, datasets and judges in made-up storage."""

import asyncio
import copy
import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

import management_app.adapters.evaluation_store as store_module
from management_app.adapters.clip_store import ClipStore
from management_app.adapters.evaluation_store import EvaluationStore, Item, Version
from management_app.metrics import ManagementMetrics
from management_app.models.evaluation import (
    VERSION_BYTES,
    EvaluationRefused,
    case_count,
    dump,
    parse,
    summary,
)
from management_app.security import Principal
from management_app.services import evaluation as service_module
from management_app.services.configuration_validation import encoded
from management_app.services.evaluation import Actor, EvaluationService, actor_for
from management_app.services.evaluation_clips import Clips
from tests.evaluation_double import (
    CALLER,
    DATASET,
    HANDOVER_JUDGE,
    JUDGE,
    JUDGE_ID,
    PRIVATE,
    AuditDouble,
    BlobsDouble,
    ControlDouble,
)
from tests.unit.test_metrics import points
from tests.wav import wav

NOW = datetime(2026, 12, 24, 23, 59, tzinfo=UTC)
ITEM_IDS = {kind: f"{kind}-{7:032x}" for kind in ("caller", "dataset", "judge")}
MISSING = object()


def documents(kind, content, number=1, *, archived=False):
    parsed = parse(kind, content)
    item = Item(
        id=ITEM_IDS[kind],
        kind=kind,
        latest_version=number,
        archived=archived,
        changed_at=NOW,
        changed_by="made-up-editor-id",
        changed_by_name="Made-up Editor",
        cases=case_count(parsed),
        summary=summary(parsed),
    )
    version = Version(
        id=f"{item.id}-v{number}",
        kind=kind,
        item_id=item.id,
        version=number,
        created_at=NOW,
        created_by=item.changed_by,
        created_by_name=item.changed_by_name,
        cases=item.cases,
        content=parsed,
    )
    return item, version


@pytest.mark.parametrize(
    ("kind", "content"), [("caller", CALLER), ("dataset", DATASET), ("judge", JUDGE)]
)
def test_every_stored_version_reads_back_unchanged(kind, content):
    async def scenario():
        store = EvaluationStore(ControlDouble(), AuditDouble())
        first, version = documents(kind, content)
        assert await store.commit(first, version, None)
        saved, etag = await store.item(first.id)
        assert saved == first
        second, changed = documents(kind, content | {"name": "Changed"}, 2)
        assert await store.commit(second, changed, etag)
        _, etag = await store.item(first.id)
        archived, _ = documents(kind, content | {"name": "Changed"}, 2, archived=True)
        assert await store.commit(archived, None, etag)
        assert (await store.item(first.id))[0] == archived
        assert await store.version(first.id, 1) == version
        assert await store.version(first.id, 2) == changed
        assert dump(version.content)["name"] == content["name"]
        assert await store.version(first.id, 3) is None

    asyncio.run(scenario())


def test_a_commit_from_an_older_state_changes_nothing():
    async def scenario():
        control = ControlDouble()
        store = EvaluationStore(control, AuditDouble())
        first, version = documents("judge", JUDGE)
        assert await store.commit(first, version, None)
        _, stale = await store.item(first.id)
        second, changed = documents("judge", JUDGE | {"name": "Changed"}, 2)
        assert await store.commit(second, changed, stale)
        before = copy.deepcopy(control.documents)
        third, late = documents("judge", JUDGE | {"name": "Late"}, 3)
        assert not await store.commit(third, late, stale)
        assert not await store.commit(first, version, None)
        assert control.documents == before

    asyncio.run(scenario())


def test_a_storage_failure_is_counted_once_without_details():
    async def scenario():
        control, reader = ControlDouble(), InMemoryMetricReader()
        store = EvaluationStore(control, AuditDouble())
        store.metrics = ManagementMetrics(mode="local", reader=reader)
        item, version = documents("judge", JUDGE)
        assert await store.commit(item, version, None)
        assert not await store.commit(item, version, None)
        assert await store.version(item.id, 2) is None
        control.failing = True
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.item(item.id)
        (point,) = points(reader)["caller.dependency.failures"]
        assert point.value == 1
        assert point.attributes["dependency"] == "evaluation_store"
        assert item.id not in repr(point)

    asyncio.run(scenario())


def test_an_existing_audit_record_must_match_the_change():
    async def scenario():
        audit = AuditDouble()
        store = EvaluationStore(ControlDouble(), audit)
        item, _ = documents("judge", JUDGE)
        await store.record(item)
        (record,) = audit.documents.values()
        record["_etag"] = '"made-up"'
        await store.record(item)
        record["actorId"] = "different-editor"
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await store.record(item)
        assert record["actorId"] == "different-editor"

    asyncio.run(scenario())


@pytest.mark.parametrize("fault", ["failing", "hanging"])
def test_storage_that_fails_or_does_not_answer_is_unavailable(monkeypatch, fault):
    monkeypatch.setattr(store_module, "TIMEOUT_SECONDS", 0.02)
    item, version = documents("judge", JUDGE)

    async def scenario():
        store = EvaluationStore(ControlDouble(**{fault: True}), AuditDouble(**{fault: True}))
        for operation in (
            lambda: store.item(item.id),
            lambda: store.version(item.id, 1),
            lambda: store.items("judge"),
            lambda: store.counts(),
            lambda: store.versions(item.id),
            lambda: store.commit(item, version, None),
            lambda: store.record(item),
        ):
            with pytest.raises(EvaluationRefused, match="^unavailable$") as caught:
                await operation()
            assert caught.value.__cause__ is None and PRIVATE not in repr(caught.value)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("document", "changes"),
    [
        ("item", {"recordType": "evaluation-item-v2"}),
        ("item", {"recordType": MISSING}),
        ("item", {"latestVersion": 0}),
        ("item", {"_etag": ""}),
        ("item", {"kind": "dataset"}),
        ("version", {"id": f"{ITEM_IDS['judge']}-v2"}),
        ("version", {"kind": "dataset", "content": DATASET}),
        ("version", {"content": DATASET}),
        ("version", {"content": JUDGE | {"gateThreshold": 1}}),
        ("version", {"unexpected": PRIVATE}),
        ("version", {"recordType": MISSING}),
    ],
)
def test_an_invalid_stored_document_is_unavailable(document, changes):
    async def scenario():
        control = ControlDouble()
        store = EvaluationStore(control, AuditDouble())
        item, version = documents("judge", JUDGE)
        await store.commit(item, version, None)
        identifier = item.id if document == "item" else version.id
        changed = control.documents[identifier] | changes
        control.documents[identifier] = {
            key: value for key, value in changed.items() if value is not MISSING
        }
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await (store.item(item.id) if document == "item" else store.version(item.id, 1))

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("kind", "content", "long_field"),
    [("caller", CALLER, "instructions"), ("dataset", DATASET, "cases"), ("judge", JUDGE, "rubric")],
)
@pytest.mark.parametrize("fault", ["id", "unknown", "nested", "long", "missing"])
def test_a_damaged_item_is_never_shown(kind, content, long_field, fault):
    other = "judge" if kind == "dataset" else "dataset"

    async def scenario():
        control = ControlDouble()
        store = EvaluationStore(control, AuditDouble())
        item, version = documents(kind, content)
        await store.commit(item, version, None)
        assert await store.items(kind) == [item]
        stored = control.documents[item.id]
        if fault == "id":
            stored["id"] = ITEM_IDS[other]
        elif fault == "unknown":
            stored["summary"]["changedBy"] = PRIVATE
        elif fault == "nested":
            stored["summary"]["name"] = {"changedBy": PRIVATE}
        elif fault == "long":
            stored["summary"][long_field] = content[long_field]
        else:
            del stored["summary"]["name"]
        for read in (lambda: store.items(kind), lambda: store.item(item.id)):
            with pytest.raises(EvaluationRefused, match="^unavailable$") as caught:
                await read()
            assert PRIVATE not in repr(caught.value) and caught.value.__cause__ is None

    asyncio.run(scenario())


EDITOR = Actor(key="made-up-editor-id", name="Made-up Editor", editor=True, tester=False)
TESTER = Actor(key="made-up-tester-id", name="Made-up Tester", editor=False, tester=True)
NOBODY = Actor(key="made-up-user-id", name="Made-up User", editor=False, tester=False)
KINDS = [("caller", CALLER), ("dataset", DATASET), ("judge", JUDGE)]


class Fixture:
    def __init__(self, detector):
        self.control, self.audit, self.now = ControlDouble(), AuditDouble(), NOW
        self.service = EvaluationService(
            EvaluationStore(self.control, self.audit), detector, clock=self.clock
        )

    def clock(self):
        self.now += timedelta(minutes=1)
        return self.now

    async def judge(self):
        return await self.service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 0)

    async def refused(self, code, operation, problems=()):
        """The call is refused with this code and changes no item."""
        before = copy.deepcopy(self.control.documents)
        with pytest.raises(EvaluationRefused, match=f"^{code}$") as caught:
            await operation
        assert caught.value.problems == problems
        assert self.control.documents == before


@pytest.fixture
def evaluation(validator):
    return Fixture(validator.detector)


@pytest.mark.parametrize(("kind", "content"), KINDS)
def test_an_editor_saves_changes_and_archives_an_item(evaluation, kind, content):
    item_id, service = ITEM_IDS[kind], evaluation.service

    async def scenario():
        await evaluation.judge()
        evaluation.audit.documents.clear()
        first = await service.save(EDITOR, kind, item_id, content, 0)
        assert (first.item.version, first.item.archived, first.audit_pending) == (1, False, False)
        original = copy.deepcopy(evaluation.control.documents[f"{item_id}-v1"])
        second = await service.save(EDITOR, kind, item_id, content | {"name": "Changed"}, 1)
        assert second.item.version == 2 and second.item.summary["name"] == "Changed"
        await evaluation.refused("conflict", service.save(EDITOR, kind, item_id, content, 1))
        await evaluation.refused("conflict", service.archive(EDITOR, kind, item_id, 1))
        archived = await service.archive(EDITOR, kind, item_id, 2)
        assert archived.item.archived and archived.item.version == 2
        await evaluation.refused("archived", service.save(EDITOR, kind, item_id, content, 2))
        assert await service.archive(EDITOR, kind, item_id, 2) == archived
        assert evaluation.control.documents[f"{item_id}-v1"] == original
        assert f"{item_id}-v3" not in evaluation.control.documents

        records = list(evaluation.audit.documents.values())
        assert [(record["action"], record["version"]) for record in records] == [
            ("create", 1),
            ("save", 2),
            ("archive", 2),
        ]
        assert records[0] == {
            "id": f"{item_id}-v1",
            "recordType": "evaluation-audit-v1",
            "dayBucket": "2026-12-25",
            "action": "create",
            "kind": kind,
            "itemId": item_id,
            "version": 1,
            "actorId": EDITOR.key,
            "timestamp": first.item.changed_at.isoformat(),
        }
        assert EDITOR.name not in json.dumps(records)

    asyncio.run(scenario())


def test_only_one_of_two_saves_from_the_same_version_succeeds(evaluation):
    async def scenario():
        await evaluation.judge()
        results = await asyncio.gather(
            *(
                evaluation.service.save(EDITOR, "judge", JUDGE_ID, JUDGE | {"name": name}, 1)
                for name in ("First", "Second")
            ),
            return_exceptions=True,
        )
        assert results[0].item.version == 2
        assert isinstance(results[1], EvaluationRefused) and results[1].code == "conflict"
        await evaluation.refused("conflict", evaluation.judge())

    asyncio.run(scenario())


def test_a_change_needs_an_existing_item_and_an_id_of_its_kind(evaluation):
    service = evaluation.service

    async def scenario():
        await evaluation.refused("not_found", service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 1))
        await evaluation.refused("not_found", service.archive(EDITOR, "judge", JUDGE_ID, 1))
        await evaluation.refused("not_found", service.save(EDITOR, "dataset", JUDGE_ID, DATASET, 0))
        for unusable in (PRIVATE, "judge-made-up", JUDGE_ID + "\n"):
            await evaluation.refused("not_found", service.save(EDITOR, "judge", unusable, JUDGE, 0))

    asyncio.run(scenario())


def test_the_limit_counts_only_items_that_are_not_archived(evaluation, monkeypatch):
    monkeypatch.setitem(service_module.ITEM_LIMITS, "judge", 2)
    ids = [f"judge-{number:032x}" for number in range(1, 5)]

    async def scenario():
        service = evaluation.service
        for item_id in ids[:2]:
            await service.save(EDITOR, "judge", item_id, JUDGE, 0)
        await evaluation.refused("limit_reached", service.save(EDITOR, "judge", ids[2], JUDGE, 0))
        await service.save(EDITOR, "judge", ids[0], JUDGE, 1)
        await service.save(EDITOR, "dataset", ITEM_IDS["dataset"], DATASET, 0)
        await service.archive(EDITOR, "judge", ids[0], 2)
        await service.save(EDITOR, "judge", ids[2], JUDGE, 0)
        await evaluation.refused("limit_reached", service.save(EDITOR, "judge", ids[3], JUDGE, 0))

    asyncio.run(scenario())


def test_content_that_is_too_large_secret_or_invalid_is_refused_without_its_value(evaluation):
    case = DATASET["cases"][0]
    address = "https://made-up-user:" + PRIVATE + "@example.invalid/resource"
    large = [case | {"turns": ["é" * 2048] * 2} for _ in range(123)]
    refusals = [
        (DATASET | {"cases": large}, ("cases", "too_long")),
        (DATASET | {"cases": [case | {"turns": [address]}]}, ("cases.0.turns.0", "secret")),
        (DATASET | {"name": PRIVATE * 9}, ("name", "too_long")),
        (DATASET | {"madeUp": False}, ("madeUp", "not_allowed")),
    ]

    async def scenario():
        save, item_id = evaluation.service.save, ITEM_IDS["dataset"]
        for content, problem in refusals:
            operation = save(EDITOR, "dataset", item_id, content, 0)
            await evaluation.refused("invalid", operation, (problem,))
        assert not evaluation.control.calls and not evaluation.audit.calls
        await save(EDITOR, "dataset", item_id, DATASET | {"cases": large[:115]}, 0)

    asyncio.run(scenario())


def test_a_judge_that_asks_a_model_is_never_stored_as_a_gate(evaluation):
    gate, problems = {"gate": True}, (("gate", "unchecked"),)

    async def scenario():
        save = evaluation.service.save
        for version in (0, 1):
            operation = save(EDITOR, "judge", JUDGE_ID, JUDGE | gate, version)
            await evaluation.refused("invalid", operation, problems)
            assert not evaluation.control.calls and not evaluation.audit.calls
            if version == 0:
                await evaluation.judge()
                evaluation.control.calls.clear()
                evaluation.audit.calls.clear()
        stored = await save(EDITOR, "judge", ITEM_IDS["judge"], HANDOVER_JUDGE | gate, 0)
        assert stored.item.summary["gate"] is True

    asyncio.run(scenario())


@pytest.mark.parametrize("expected_version", [0, 1])
def test_version_limit_includes_the_stored_document_envelope(evaluation, expected_version):
    case = DATASET["cases"][0]
    turns = ["a"] * 20
    cases = [case | {"turns": ["a" * 4096] * 2} for _ in range(115)]
    content = DATASET | {"cases": [*cases, case | {"turns": turns}]}
    remaining = VERSION_BYTES - 1 - len(encoded(content))
    for index in range(len(turns)):
        extra = min(4095, remaining)
        turns[index] += "a" * extra
        remaining -= extra
    assert len(encoded(content)) == VERSION_BYTES - 1

    async def scenario():
        item_id, save = ITEM_IDS["dataset"], evaluation.service.save
        if expected_version:
            await save(EDITOR, "dataset", item_id, DATASET, 0)
            evaluation.audit.documents.clear()
            evaluation.audit.calls.clear()
        await evaluation.refused(
            "invalid",
            save(EDITOR, "dataset", item_id, content, expected_version),
            (("cases", "too_long"),),
        )
        assert not evaluation.audit.calls
        # The check without saving comes to the same answer, and tells a tester nothing.
        check = evaluation.service.check
        with pytest.raises(EvaluationRefused) as refused:
            check(EDITOR, "dataset", item_id, content, expected_version)
        assert refused.value.problems == (("cases", "too_long"),)
        turns[0] = "a"
        check(EDITOR, "dataset", item_id, content, expected_version)
        await save(EDITOR, "dataset", item_id, content, expected_version)
        with pytest.raises(EvaluationRefused, match="^forbidden$"):
            check(TESTER, "dataset", item_id, content, expected_version)

    asyncio.run(scenario())


def test_a_caller_needs_judges_that_exist_and_are_not_archived(evaluation):
    other = f"judge-{2:032x}"
    caller = CALLER | {"judges": [JUDGE_ID, other]}
    missing = (("judges.1", "not_found"),)

    async def scenario():
        service, item_id = evaluation.service, ITEM_IDS["caller"]
        await evaluation.judge()
        create = service.save(EDITOR, "caller", item_id, caller, 0)
        await evaluation.refused("invalid", create, missing)
        await service.save(EDITOR, "judge", other, HANDOVER_JUDGE, 0)
        await service.save(EDITOR, "caller", item_id, caller, 0)
        await service.archive(EDITOR, "judge", other, 1)
        change = service.save(EDITOR, "caller", item_id, caller, 1)
        await evaluation.refused("invalid", change, missing)
        await service.save(EDITOR, "caller", item_id, CALLER, 1)

    asyncio.run(scenario())


def spoken(clip, **changes):
    case = DATASET["cases"][0] | {"channel": "voice", "clip": clip} | changes
    return DATASET | {"cases": [case]}


def test_a_case_needs_a_stored_clip(validator):
    evaluation, blobs = Fixture(validator.detector), BlobsDouble()
    store = EvaluationStore(evaluation.control, evaluation.audit)
    clips = Clips(ClipStore(blobs), store, Mock(), clock=lambda: blobs.now)
    service = EvaluationService(store, validator.detector, clips=clips, clock=evaluation.clock)
    item_id = ITEM_IDS["dataset"]

    async def scenario():
        async def parts():
            yield wav()

        async def refused(content, code="invalid", field="clip", reason="not_found"):
            problems = ((f"cases.0.{field}", reason),) if code == "invalid" else ()
            save = service.save(EDITOR, "dataset", item_id, content, 0)
            await evaluation.refused(code, save, problems)

        clip = (await clips.add(parts())).model_dump(by_alias=True)
        await refused(spoken(clip | {"id": "clip-" + "0" * 32}))
        await refused(spoken(clip | {"durationMs": 99}))
        await refused(spoken(clip | {"digest": "0" * 64}))
        await refused(spoken(clip, channel="text"), reason="not_allowed")
        await refused(spoken(clip, turns=[]), field="turns", reason="too_short")
        blobs.now += timedelta(hours=20)
        await refused(spoken(clip))
        blobs.now -= timedelta(seconds=1)
        await service.save(EDITOR, "dataset", item_id, spoken(clip), 0)

        # Text can still be changed while the storage is away; a new clip can't be added.
        blobs.failing = True
        changed = spoken(clip, name="Changed")
        assert (await service.save(EDITOR, "dataset", item_id, changed, 1)).item.version == 2
        read = await service.read(TESTER, "dataset", item_id)
        assert read.content == changed
        await refused(spoken(clip | {"id": "clip-" + "0" * 32}), code="conflict")
        other = service.save(EDITOR, "dataset", f"dataset-{8:032x}", spoken(clip), 0)
        await evaluation.refused("unavailable", other)

    asyncio.run(scenario())


def test_a_dataset_without_clips_keeps_its_stored_form(evaluation):
    async def scenario():
        await evaluation.service.save(EDITOR, "dataset", ITEM_IDS["dataset"], DATASET, 0)
        stored = evaluation.control.documents[f"{ITEM_IDS['dataset']}-v1"]["content"]
        assert stored == DATASET and "clip" not in json.dumps(stored)
        await evaluation.refused(
            "unavailable",
            evaluation.service.save(
                EDITOR,
                "dataset",
                f"dataset-{8:032x}",
                spoken({"id": "clip-" + "0" * 32, "durationMs": 1, "digest": "0" * 64}),
                0,
            ),
        )

    asyncio.run(scenario())


def test_a_caller_for_both_channels_is_refused(evaluation):
    async def scenario():
        await evaluation.judge()
        create = evaluation.service.save(
            EDITOR, "caller", ITEM_IDS["caller"], CALLER | {"channel": "both"}, 0
        )
        await evaluation.refused("invalid", create, (("channel", "not_allowed"),))

    asyncio.run(scenario())


@pytest.mark.parametrize("change", [{"appliesTo": "datasets"}, {"channels": "text"}])
def test_a_caller_needs_judges_that_fit_and_a_stored_one_stays_readable(evaluation, change):
    """The caller speaks. Its second judge stops fitting after the caller was stored."""
    other = f"judge-{2:032x}"
    caller = CALLER | {"judges": [JUDGE_ID, other]}

    async def scenario():
        service, item_id = evaluation.service, ITEM_IDS["caller"]
        await evaluation.judge()
        await service.save(EDITOR, "judge", other, HANDOVER_JUDGE, 0)
        await service.save(EDITOR, "caller", item_id, caller, 0)
        await service.save(EDITOR, "judge", other, HANDOVER_JUDGE | change, 1)
        save = service.save(EDITOR, "caller", item_id, caller, 1)
        await evaluation.refused("invalid", save, (("judges.1", "not_allowed"),))
        assert (await service.read(TESTER, "caller", item_id)).content == caller

    asyncio.run(scenario())


def test_a_missing_audit_record_is_written_before_the_next_change(evaluation):
    async def scenario():
        service, audit = evaluation.service, evaluation.audit
        audit.failing = True
        assert (await evaluation.judge()).audit_pending
        change = service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 1)
        await evaluation.refused("audit_pending", change)
        await evaluation.refused("audit_pending", service.archive(EDITOR, "judge", JUDGE_ID, 1))
        audit.failing = False
        assert not (await service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 1)).audit_pending
        assert [record["action"] for record in audit.documents.values()] == ["create", "save"]

        # The first try writes the record of the save, which exists; only the last one fails.
        calls = len(audit.calls)
        original = audit.create_item

        async def fail_archive(*, body, retry_write):
            audit.failing = body["action"] == "archive"
            return await original(body=body, retry_write=retry_write)

        audit.create_item = fail_archive
        assert (await service.archive(EDITOR, "judge", JUDGE_ID, 2)).audit_pending
        assert (await service.archive(EDITOR, "judge", JUDGE_ID, 2)).audit_pending
        audit.create_item, audit.failing = original, False
        before = list(audit.calls)
        await evaluation.refused("conflict", service.archive(EDITOR, "judge", JUDGE_ID, 1))
        assert audit.calls == before
        assert not (await service.archive(EDITOR, "judge", JUDGE_ID, 2)).audit_pending
        assert [record["action"] for record in audit.documents.values()][2:] == ["archive"]
        assert audit.calls[calls:] == [
            f"create {JUDGE_ID}-v2",
            f"read {JUDGE_ID}-v2",
            *[f"create {JUDGE_ID}-archived"] * 3,
        ]

    asyncio.run(scenario())


@pytest.mark.parametrize("actor", [TESTER, NOBODY])
def test_only_an_editor_changes_items(evaluation, actor):
    async def scenario():
        await evaluation.judge()
        evaluation.control.calls.clear()
        evaluation.audit.calls.clear()
        save = evaluation.service.save(actor, "judge", JUDGE_ID, JUDGE, 1)
        await evaluation.refused("forbidden", save)
        await evaluation.refused(
            "forbidden", evaluation.service.archive(actor, "judge", JUDGE_ID, 1)
        )
        assert not evaluation.control.calls and not evaluation.audit.calls

    asyncio.run(scenario())


@pytest.mark.parametrize(("kind", "content"), KINDS)
def test_testers_and_editors_read_the_same_versions_without_the_authors_id(
    evaluation, kind, content
):
    item_id, service = ITEM_IDS[kind], evaluation.service

    async def scenario():
        await evaluation.judge()
        await service.save(EDITOR, kind, item_id, content, 0)
        await service.save(EDITOR, kind, item_id, content | {"name": "Changed"}, 1)
        await service.archive(EDITOR, kind, item_id, 2)
        seen = [
            (
                await service.items(actor, "judge"),
                await service.versions(actor, kind, item_id),
                await service.read(actor, kind, item_id, 1),
                await service.read(actor, kind, item_id),
            )
            for actor in (EDITOR, TESTER)
        ]
        assert seen[0] == seen[1]
        _, versions, first, latest = seen[0]
        assert [entry.version for entry in versions] == [2, 1]
        assert first.content == content and first.info == versions[1]
        assert latest.content["name"] == "Changed" and latest.info == versions[0]
        assert {entry.author for entry in versions} == {EDITOR.name}
        assert versions[0].cases == len(content.get("cases", ()))
        assert latest.item.archived and latest.item.version == 2
        assert (await service.save(EDITOR, "judge", JUDGE_ID, JUDGE, 1)).item.version == 2
        found = [part for part in seen[0][:2] for part in part] + [first, latest]
        assert EDITOR.key not in json.dumps([asdict(part) for part in found], default=str)

    asyncio.run(scenario())


def test_lists_and_counts_leave_out_archived_items_and_load_no_version(evaluation):
    ids = [f"judge-{number:032x}" for number in range(1, 4)]

    async def scenario():
        service, control = evaluation.service, evaluation.control
        for item_id in ids:
            await service.save(EDITOR, "judge", item_id, JUDGE, 0)
        await service.save(EDITOR, "dataset", ITEM_IDS["dataset"], DATASET, 0)
        await service.save(EDITOR, "judge", ids[0], JUDGE | {"name": "Changed"}, 1)
        await service.archive(EDITOR, "judge", ids[1], 1)
        control.calls.clear()
        items = await service.items(TESTER, "judge")
        assert [(item.id, item.version) for item in items] == [(ids[0], 2), (ids[2], 1)]
        assert "rubric" not in items[0].summary
        assert await service.items(TESTER, "caller") == []
        assert await service.counts(TESTER) == {"caller": 0, "dataset": 1, "judge": 2}
        assert control.calls == ["query"] * 3

    asyncio.run(scenario())


def test_an_unknown_item_or_version_is_not_found(evaluation):
    async def scenario():
        service, control = evaluation.service, evaluation.control
        await evaluation.judge()
        for operation in (
            service.read(TESTER, "judge", JUDGE_ID, 0),
            service.read(TESTER, "judge", JUDGE_ID, 2),
            service.read(TESTER, "judge", ITEM_IDS["judge"]),
            service.versions(TESTER, "judge", ITEM_IDS["judge"]),
        ):
            await evaluation.refused("not_found", operation)
        control.calls.clear()
        for unusable in (JUDGE_ID, PRIVATE):
            await evaluation.refused("not_found", service.read(TESTER, "dataset", unusable))
            await evaluation.refused("not_found", service.versions(TESTER, "dataset", unusable))
        assert not control.calls

    asyncio.run(scenario())


def test_a_user_without_a_role_is_refused_before_any_read(evaluation):
    async def scenario():
        service, control = evaluation.service, evaluation.control
        await evaluation.judge()
        control.calls.clear()
        for operation in (
            service.items(NOBODY, "judge"),
            service.counts(NOBODY),
            service.versions(NOBODY, "judge", JUDGE_ID),
            service.read(NOBODY, "judge", JUDGE_ID),
        ):
            await evaluation.refused("forbidden", operation)
        assert not control.calls

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("roles", "test_role", "editor", "tester"),
    [
        (("Manager",), "Tester", True, False),
        (("Tester",), "Tester", False, True),
        (("Manager", "Tester"), "Tester", True, True),
        (("Tester",), None, False, False),
        ((), "Tester", False, False),
    ],
)
def test_a_principals_roles_decide_what_the_actor_may_do(roles, test_role, editor, tester):
    principal = Principal(EDITOR.key, "made-up-tenant", 0, roles, EDITOR.name)
    assert actor_for(principal, "Manager", test_role) == Actor(
        EDITOR.key, EDITOR.name, editor, tester
    )
