"""FR-009 host recovery on the disposable partition: synthetic records only, no Azure resources."""

import asyncio
import copy
from collections import OrderedDict
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    PENDING_CAPACITY,
    DraftCapacityExceeded,
    GuardedConfigurationRepository,
    PendingEntry,
    SyntheticPartition,
)
from management_app.adapters.draft_repository import (
    DraftConflict,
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


def fill_pending(container, env, count):
    deadline = env.clock() + AUDIT_SECONDS
    container.pending_receipts["synthetic-owner"] = OrderedDict(
        (COMMAND_PREFIX + f"seed-{n:02d}", deadline) for n in range(count)
    )


def receipt_batch(env, n):
    deadline = (env.now + timedelta(seconds=AUDIT_SECONDS)).isoformat()
    item = {
        "id": COMMAND_PREFIX + f"concurrent-{n:02d}",
        "organizationId": "default",
        "owner": f"synthetic-owner-{n:02d}",
        "receipt": {"audit_deadline": deadline},
    }
    return [("create", (item,))]


def test_capacity_refuses_new_receipts_before_any_write(recovery_store, monkeypatch):
    repo, env, scopes = recovery_store
    container = repo.writer.container

    async def scenario():
        view = await repo.load(scopes[0])
        graph = copy.deepcopy(view.graph)
        graph["agents"][0]["prompt"] = "synthetic committed edit"
        operation = f"{env.now.date()}-{uuid4().hex}"
        receipt = await repo.commit(view, graph, operation, "draft.save")
        fill_pending(container, env, PENDING_CAPACITY - 1)
        assert await container.pending_count() == PENDING_CAPACITY
        stored = copy.deepcopy(container.items)
        batches = list(getattr(container, "batches", []))
        for scope in scopes:
            with pytest.raises(DraftCapacityExceeded):
                await save(repo, scope, env)
        assert container.items == stored and getattr(container, "batches", []) == batches
        assert await container.pending_count() == PENDING_CAPACITY

        # A stale retry of the committed action keeps its 409; it is never refused for capacity.
        with pytest.raises(DraftConflict):
            await repo.commit(view, graph, operation, "draft.save")
        reused = await repo.load(scopes[0])
        with pytest.raises(DraftConflict):
            await repo.commit(reused, graph, operation, "draft.save")

        stored_command = await repo.command(scopes[0], operation)
        assert stored_command.receipt == receipt and not stored_command.acknowledged
        await repo.acknowledge(stored_command)
        assert await container.pending_count() == PENDING_CAPACITY - 1

        # An uncertain commit that landed reconciles to its result even at capacity.
        original = container.execute_item_batch

        async def landed_then_lost(**kwargs):
            await original(**kwargs)
            raise OSError("synthetic transport loss")

        monkeypatch.setattr(container, "execute_item_batch", landed_then_lost)
        view = await repo.load(scopes[1])
        graph = copy.deepcopy(view.graph)
        graph["agents"][0]["prompt"] = "synthetic uncertain edit"
        operation = f"{env.now.date()}-{uuid4().hex}"
        uncertain = await repo.commit(view, graph, operation, "draft.save")
        assert (await repo.command(scopes[1], operation)).receipt == uncertain
        assert await container.pending_count() == PENDING_CAPACITY
        monkeypatch.setattr(container, "execute_item_batch", original)
        with pytest.raises(DraftCapacityExceeded):
            await save(repo, scopes[0], env)

    asyncio.run(scenario())


def test_capacity_is_never_exceeded_under_concurrent_batches(recovery_store):
    repo, env, _ = recovery_store
    container = repo.writer.container

    async def scenario():
        fill_pending(container, env, 20)
        results = await asyncio.gather(
            *(
                container.execute_item_batch(
                    batch_operations=receipt_batch(env, n), partition_key="default", retry_write=0
                )
                for n in range(10)
            ),
            return_exceptions=True,
        )
        refused = [r for r in results if isinstance(r, DraftCapacityExceeded)]
        assert len(refused) == 6 and len(results) - len(refused) == 4
        assert await container.pending_count() == PENDING_CAPACITY
        created = [key for key in container.items if key.startswith(COMMAND_PREFIX + "concurrent")]
        assert len(created) == 4

        # Batches without a new receipt, such as acknowledgement, are never refused.
        key = created[0]
        acknowledged = copy.deepcopy(container.items[key]) | {"acknowledged": True}
        etag = acknowledged.pop("_etag")
        await container.execute_item_batch(
            batch_operations=[("replace", (key, acknowledged), {"if_match_etag": etag})],
            partition_key="default",
            retry_write=0,
        )
        assert await container.pending_count() == PENDING_CAPACITY - 1
        await container.execute_item_batch(
            batch_operations=receipt_batch(env, 10), partition_key="default", retry_write=0
        )
        assert await container.pending_count() == PENDING_CAPACITY

    asyncio.run(scenario())
