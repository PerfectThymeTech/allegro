"""Publication is visible only through the winning control batch."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from evaluation.policy import Actor
from evaluation.store import CosmosDocuments, Mutation, Store
from evaluation.validation import Refusal
from tests.doubles import Cosmos

EDITOR = Actor("editor", frozenset({"Configuration.Manager"}))
DATA = {
    "name": "Synthetic",
    "source": "chats",
    "use": "exploratory",
    "classification": "synthetic",
    "cases": [],
}


def change():
    return Mutation(EDITOR, uuid4().hex, "digest", uuid4().hex)


@pytest.fixture
def records():
    return Cosmos()


@pytest.fixture
def store(settings, cosmos, records, audit, clock):
    return Store(settings, cosmos, records, audit, clock.now)


def test_concurrent_publication_preserves_both_pins(store, records):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        asset = first["id"]
        results = await asyncio.gather(
            *(
                store.publish(change(), "datasets", {**DATA, "name": name}, asset, first["etag"])
                for name in ("A", "B")
            ),
            return_exceptions=True,
        )
        assert sorted(x.code if isinstance(x, Refusal) else x["version"] for x in results) == [
            "v2",
            "version_conflict",
        ]
        assert (await store.snapshot(EDITOR, "datasets", asset, "v1"))["content"] == DATA
        latest = await store.snapshot(EDITOR, "datasets", asset)
        assert latest["version"] == "v2"
        assert latest["content"]["name"] in {"A", "B"}
        assert len(records.records) == 2

    asyncio.run(run())


@pytest.mark.parametrize("lost_response", [TimeoutError, FileExistsError])
def test_unknown_commit_and_audit_replay(store, cosmos, records, audit, monkeypatch, lost_response):
    commit = cosmos.commit

    async def lose_response(partition, writes):
        if any(key.startswith("op:") for key in writes):
            cosmos.fail_next("after_commit", lost_response())
        await commit(partition, writes)

    monkeypatch.setattr(cosmos, "commit", lose_response)

    async def run():
        op = change()
        audit.fail_next("append", TimeoutError())
        with pytest.raises(TimeoutError):
            await store.publish(op, "datasets", DATA)
        assert not audit.events
        result = await store.publish(op, "datasets", DATA)
        assert result == await store.publish(op, "datasets", DATA)
        assert len(audit.events) == len(records.records) == 1
        with pytest.raises(Refusal, match="version_conflict"):
            await store.publish(replace(op, digest="different"), "datasets", DATA)

    asyncio.run(run())


def test_staging_failure_and_quota(store, records, audit, monkeypatch):
    from evaluation.store import LIMITS

    monkeypatch.setitem(LIMITS, "datasets", 1)

    async def run():
        records.fail_next("commit", TimeoutError())
        with pytest.raises(TimeoutError):
            await store.publish(change(), "datasets", DATA)
        assert not audit.events
        first = await store.publish(change(), "datasets", DATA)
        with pytest.raises(Refusal, match="limit_exceeded"):
            await store.publish(change(), "datasets", DATA)
        assert len(records.records) == 1
        await store.remove(change(), "datasets", first["id"])
        assert not records.records
        await store.publish(change(), "datasets", DATA)

    asyncio.run(run())


def test_stale_draft_survives_conflict(store):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        draft = await store.create_draft(change(), "datasets", DATA, first["id"], first["etag"])
        await store.publish(change(), "datasets", DATA, first["id"], first["etag"])
        with pytest.raises(Refusal, match="version_conflict"):
            await store.publish(change(), "datasets", DATA, first["id"], first["etag"], draft)
        assert (await store.draft(EDITOR, draft["draftId"]))["changes"] == DATA

    asyncio.run(run())


def test_stale_policy_read_cannot_disclose_content(store, cosmos, monkeypatch):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        key = "head:datasets:" + first["id"]
        old = await cosmos.read("tenant", key)
        await cosmos.commit("tenant", {key: (old["_etag"], {**old, "policy": "real"})})
        read = cosmos.read

        async def stale(partition, item):
            if item == key:
                return old
            return await read(partition, item)

        monkeypatch.setattr(cosmos, "read", stale)
        with pytest.raises(Refusal, match="version_conflict"):
            await store.snapshot(EDITOR, "datasets", first["id"])

    asyncio.run(run())


def test_cleanup_resumes_after_failure_without_repointing_pins(store, records):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        asset = first["id"]
        await store.publish(change(), "datasets", DATA, asset, first["etag"])
        records.fail_next("delete", TimeoutError())
        op = change()
        assert not await store.remove(op, "datasets", asset, "v2")
        assert await store.remove(op, "datasets", asset, "v2")
        assert len(records.records) == 1
        assert (await store.snapshot(EDITOR, "datasets", asset))["version"] == "v1"
        pin = await store.snapshot(EDITOR, "datasets", asset, "v2")
        assert set(pin) == {"id", "version", "deletedAt", "counts"}
        assert pin["counts"] == {"cases": 0}

    asyncio.run(run())


def test_recovery_reclaims_only_abandoned_publications(
    store, settings, cosmos, records, audit, clock, monkeypatch
):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        commit = cosmos.commit

        async def interrupt(partition, writes):
            if any(key.startswith("op:") for key in writes):
                raise TimeoutError
            await commit(partition, writes)

        monkeypatch.setattr(cosmos, "commit", interrupt)
        with pytest.raises(TimeoutError):
            await store.publish(change(), "datasets", DATA, first["id"], first["etag"])
        assert len(records.records) == 2
        clock.advance(timedelta(minutes=6))
        restarted = Store(settings, cosmos, records, audit, clock.now)
        await restarted.recover()
        assert len(records.records) == 1
        assert (await restarted.snapshot(EDITOR, "datasets", first["id"]))["version"] == "v1"

    asyncio.run(run())


def test_deletion_sweeps_private_drafts_and_never_reuses_numbers(store, records):
    async def run():
        first = await store.publish(change(), "datasets", DATA)
        asset = first["id"]
        await store.publish(change(), "datasets", DATA, asset, first["etag"])
        assert await store.remove(change(), "datasets", asset, "v2")
        latest = await store.snapshot(EDITOR, "datasets", asset)
        third = await store.publish(change(), "datasets", DATA, asset, latest["etag"])
        assert third["version"] == "v3"
        draft = await store.create_draft(change(), "datasets", DATA, asset, third["etag"])
        with pytest.raises(Refusal, match="version_conflict"):
            await store.create_draft(change(), "datasets", DATA, asset, third["etag"])
        records.fail_next("delete", TimeoutError())
        assert not await store.remove(change(), "datasets", asset)
        await store.recover()
        assert not records.records
        with pytest.raises(Refusal, match="not_found"):
            await store.draft(EDITOR, draft["draftId"])
        for version in ("v1", "v2", "v3"):
            assert "deletedAt" in await store.snapshot(EDITOR, "datasets", asset, version)

    asyncio.run(run())


def test_cosmos_batch_keeps_logical_etag_separate_from_precondition():
    container = AsyncMock()
    adapter = CosmosDocuments(container, "organizationId")
    asyncio.run(
        adapter.commit(
            "org",
            {
                "head": ("physical", {"_etag": "old", "etag": "logical"}),
                "pin": (None, {"publication": "new"}),
            },
        )
    )
    container.execute_item_batch.assert_awaited_once_with(
        [
            (
                "replace",
                ("head", {"id": "head", "organizationId": "org", "etag": "logical"}),
                {"if_match_etag": "physical"},
            ),
            ("create", ({"id": "pin", "organizationId": "org", "publication": "new"},), {}),
        ],
        partition_key="org",
    )
