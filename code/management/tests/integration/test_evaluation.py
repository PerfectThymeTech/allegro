"""Callers, datasets and judges in made-up storage."""

import asyncio
import copy
from datetime import UTC, datetime

import pytest

import management_app.adapters.evaluation_store as store_module
from management_app.adapters.evaluation_store import EvaluationStore, Item, Version
from management_app.models.evaluation import EvaluationRefused, case_count, dump, parse, summary
from tests.evaluation_double import (
    CALLER,
    DATASET,
    JUDGE,
    PRIVATE,
    AuditDouble,
    ControlDouble,
)

NOW = datetime(2026, 12, 24, 23, 59, tzinfo=UTC)
ITEM_IDS = {kind: f"{kind}-{7:032x}" for kind in ("caller", "dataset", "judge")}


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
        ("item", {"latestVersion": 0}),
        ("item", {"_etag": ""}),
        ("version", {"content": JUDGE | {"gateThreshold": 1}}),
        ("version", {"unexpected": PRIVATE}),
    ],
)
def test_an_invalid_stored_document_is_unavailable(document, changes):
    async def scenario():
        control = ControlDouble()
        store = EvaluationStore(control, AuditDouble())
        item, version = documents("judge", JUDGE)
        await store.commit(item, version, None)
        identifier = item.id if document == "item" else version.id
        control.documents[identifier] |= changes
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await (store.item(item.id) if document == "item" else store.version(item.id, 1))

    asyncio.run(scenario())
