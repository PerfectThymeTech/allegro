"""FR-009 host recovery on the disposable partition: synthetic records only, no Azure resources."""

import asyncio
import copy
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    GuardedConfigurationRepository,
    PendingEntry,
    SyntheticPartition,
)
from management_app.adapters.draft_repository import (
    DraftReceiptConflict,
    DraftRepository,
    owner_key,
)
from management_app.security import DraftScope

AUDIT_SECONDS = 3600


@pytest.fixture(params=["local", "double"])
def recovery_store(request, validator, configuration_graph, draft_environments):
    env = draft_environments[0]
    container = env.container if request.param == "double" else SyntheticPartition(clock=env.clock)
    writer = GuardedConfigurationRepository(container, validator)
    asyncio.run(writer.initialize(configuration_graph, actor_id=env.owners[0].actor_id))
    scopes = [
        DraftScope(env.environment_ref, owner.tenant_id, owner.actor_id, "session")
        for owner in env.owners
    ]
    try:
        yield DraftRepository(writer, env.clock, 3600, AUDIT_SECONDS), env, scopes
    finally:
        container.items.clear()
        container.pending_receipts.clear()


async def save(repo, scope, env, n=0):
    view = await repo.load(scope)
    graph = copy.deepcopy(view.graph)
    graph["agents"][0]["prompt"] = f"synthetic edit {n} {uuid4().hex}"
    operation = f"{env.now.date()}-{uuid4().hex}"
    await repo.commit(view, graph, operation, "draft.save")
    return operation


def record_reads(container, monkeypatch):
    reads = []
    original = container.read_item

    async def read_item(**kwargs):
        reads.append(kwargs["item"])
        return await original(**kwargs)

    monkeypatch.setattr(container, "read_item", read_item)
    return reads


def test_index_counts_orders_and_prunes_only_unexpired_metadata(recovery_store):
    repo, env, scopes = recovery_store
    container = repo.writer.container

    async def scenario():
        first = await save(repo, scopes[1], env)
        start = env.clock()
        env.advance(timedelta(seconds=10))
        later = sorted([await save(repo, scopes[0], env, n) for n in range(2)])
        assert await container.pending_count() == 3
        snapshot = await container.pending_snapshot()
        assert snapshot[0] == PendingEntry(owner_key(scopes[1]), first, start + AUDIT_SECONDS)
        assert [entry.operation for entry in snapshot] == [first, *later]
        assert [entry.operation for entry in await container.pending_snapshot(2)] == [
            first,
            later[0],
        ]
        assert repo.pending(scopes[1], 8) == ([first], False)

        env.advance(timedelta(seconds=AUDIT_SECONDS - 10))
        assert await container.pending_count() == 2
        assert [entry.operation for entry in await container.pending_snapshot()] == later
        assert owner_key(scopes[1]) not in container.pending_receipts
        assert repo.pending(scopes[1], 8) == ([], False)

        stored = await repo.command(scopes[0], later[0])
        await repo.acknowledge(stored)
        assert await container.pending_count() == 1
        env.advance(timedelta(seconds=10))
        assert await container.pending_count() == 0
        assert await container.pending_snapshot() == []

        deadline = env.clock() + AUDIT_SECONDS
        container.pending_receipts["synthetic-owner"] = {
            COMMAND_PREFIX + f"op-{n:02d}": deadline - n for n in range(30)
        }
        snapshot = await container.pending_snapshot()
        assert len(snapshot) == 24
        assert [entry.operation for entry in snapshot] == [f"op-{n:02d}" for n in range(29, 5, -1)]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "fault",
    [None, "foreign", "owner", "environment", "index", "deadline", "malformed", "expired"],
)
def test_host_receipt_read_binds_owner_actor_index_and_deadline(recovery_store, monkeypatch, fault):
    repo, env, scopes = recovery_store
    container = repo.writer.container

    async def scenario():
        operation = await save(repo, scopes[0], env)
        (entry,) = await container.pending_snapshot()
        item = container.items[COMMAND_PREFIX + operation]
        environment = env.environment_ref
        if fault == "foreign":
            item["receipt"]["actor_ref"] = env.owners[1].actor_id
        elif fault == "owner":
            item["owner"] = owner_key(scopes[1])
        elif fault == "environment":
            environment = "draft-fixture-two"
        elif fault == "index":
            entry = replace(entry, owner=owner_key(scopes[1]))
        elif fault == "deadline":
            entry = replace(entry, deadline=entry.deadline + 1)
        elif fault == "malformed":
            item["receipt"]["summary"] = "synthetic private value"
        elif fault == "expired":
            item["receipt"]["audit_deadline"] = (env.now + timedelta(seconds=1)).isoformat()
            env.advance(timedelta(seconds=2))
        reads = record_reads(container, monkeypatch)
        if fault is None:
            stored = await repo.host_command(environment, scopes[0].tenant_id, entry)
            assert stored.receipt.operation_id == operation and not stored.acknowledged
            assert stored.receipt.actor_ref == env.owners[0].actor_id
        else:
            with pytest.raises(DraftReceiptConflict):
                await repo.host_command(environment, scopes[0].tenant_id, entry)
        assert reads == [COMMAND_PREFIX + operation]
        del container.items[COMMAND_PREFIX + operation]
        with pytest.raises(RuntimeError, match="draft_receipt_unavailable"):
            await repo.host_command(environment, scopes[0].tenant_id, entry)

    asyncio.run(scenario())


def test_revision_metadata_read_returns_only_committed_fields(recovery_store, monkeypatch):
    repo, env, _ = recovery_store
    container = repo.writer.container

    async def scenario():
        live, _ = await repo.writer.read_active()
        identifier = live["id"]

        async def fetch(**kwargs):
            raise AssertionError("configuration graph fetched")

        def validate(*args, **kwargs):
            raise AssertionError("configuration graph validated")

        monkeypatch.setattr(container, "read_item", fetch)
        monkeypatch.setattr(repo.writer.validator, "validate", validate)
        metadata = await container.revision_metadata(identifier)
        assert metadata == {key: live[key] for key in ("id", "createdAt", "createdBy")}
        metadata["createdBy"] = "changed"
        assert container.items[identifier]["createdBy"] == env.owners[0].actor_id
        for other in (
            "active",
            "draft-publication-v1",
            "revision-" + "0" * 32,
            identifier.upper(),
            identifier + "0",
            COMMAND_PREFIX + identifier,
        ):
            assert await container.revision_metadata(other) is None
        original = copy.deepcopy(container.items[identifier])
        for name, value in (
            ("createdAt", "not-a-time"),
            ("createdAt", None),
            ("createdBy", 7),
            ("createdBy", ""),
            ("id", "revision-" + "1" * 32),
            ("createdBy", ...),
        ):
            if value is ...:
                del container.items[identifier][name]
            else:
                container.items[identifier][name] = value
            assert await container.revision_metadata(identifier) is None
            container.items[identifier] = copy.deepcopy(original)

    asyncio.run(scenario())
