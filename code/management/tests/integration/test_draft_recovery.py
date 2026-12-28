"""FR-009 host recovery on the disposable partition: synthetic records only, no Azure resources."""

import ast
import asyncio
import copy
import json
import logging
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from azure.cosmos.exceptions import CosmosBatchOperationError
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.testclient import TestClient

from management_app.adapters.audit_repository import DisposableAuditSink
from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    PENDING_CAPACITY,
    DraftCapacityExceeded,
    GuardedConfigurationRepository,
    PendingEntry,
    SyntheticBinding,
    SyntheticPartition,
)
from management_app.adapters.draft_repository import (
    DraftConflict,
    DraftReceiptConflict,
    DraftRepository,
    owner_key,
)
from management_app.composition import compose_synthetic_drafts
from management_app.observability import DRAFT_PASS_REASONS, DRAFT_REQUEST_REASONS, draft_alert
from management_app.security import DraftAccess, DraftScope
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.draft_recovery import RecoveryParameters
from management_app.services.drafts import DraftService
from tests.conftest import ManualClock, compose_drafts, live_partition
from tests.contract.test_drafts import (
    ORIGIN,
    TEARDOWN_CLOCK_SECONDS,
    TeardownHarness,
    draft_host,
    expects_pending,
    hosted,
    request_for,
)
from tests.contract.test_drafts import draft_access as draft_access
from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

AUDIT_SECONDS = 3600
P, B, T = 300, 60, 2


def served(app):
    """Every served path, including those of included routers."""
    paths = set()
    for route in app.routes:
        contexts = getattr(route, "effective_route_contexts", None)
        items = contexts() if callable(contexts) else [route]
        paths |= {getattr(item, "path", None) for item in items}
    return paths


@pytest.fixture(params=["local", "double", "container"])
def recovery_store(request, validator, configuration_graph, draft_environments):
    env = draft_environments[0]
    if request.param == "container":
        env.container = live_partition(env)
    container = (
        SyntheticPartition(clock=env.clock, binding=env.binding)
        if request.param == "local"
        else env.container
    )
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


def test_a_reviewed_publish_without_a_quality_decision_writes_nothing(recovery_store, monkeypatch):
    repo, env, scopes = recovery_store
    monkeypatch.setattr(repo.writer, "quality_required", True)

    async def scenario():
        await save(repo, scopes[0], env)
        view = await repo.load(scopes[0])
        view = replace(view, version=repo.review_version(view, int(env.clock())))
        operation = f"{env.now.date()}-{uuid4().hex}"
        before = copy.deepcopy(repo.writer.container.items)

        with pytest.raises(ConfigurationRejected) as rejected:
            await repo.publish(view, operation, recheck=lambda _: None)

        assert [issue["code"] for issue in rejected.value.issues] == ["quality_needs_draft"]
        assert repo.writer.container.items == before

    asyncio.run(scenario())


STORE_MEMORY_ONLY = pytest.mark.parametrize("recovery_store", ["local", "double"], indirect=True)


def record_reads(container, monkeypatch):
    reads = []
    original = container.read_item

    async def read_item(**kwargs):
        reads.append(kwargs["item"])
        return await original(**kwargs)

    monkeypatch.setattr(container, "read_item", read_item)
    return reads


@STORE_MEMORY_ONLY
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
        assert await repo.pending(scopes[1], 8) == ([first], False)

        env.advance(timedelta(seconds=AUDIT_SECONDS - 10))
        assert await container.pending_count() == 2
        assert [entry.operation for entry in await container.pending_snapshot()] == later
        assert owner_key(scopes[1]) not in container.pending_receipts
        assert await repo.pending(scopes[1], 8) == ([], False)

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


@STORE_MEMORY_ONLY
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
            ("organizationId", "other"),
            ("organizationId", ...),
            ("revisionNumber", 0),
            ("revisionNumber", "1"),
            ("revisionNumber", ...),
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


@STORE_MEMORY_ONLY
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


@STORE_MEMORY_ONLY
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


def test_refused_batches_write_nothing_beside_a_simulated_concurrent_writer(
    validator, configuration_graph, draft_environments
):
    env = draft_environments[0]
    container = env.container
    writer = GuardedConfigurationRepository(container, validator)
    asyncio.run(writer.initialize(configuration_graph, actor_id=env.owners[0].actor_id))
    assert "security-authority" in container.items

    def admission_batch(n):
        current = copy.deepcopy(container.items["security-authority"])
        etag = current.pop("_etag")
        replace = ("replace", ("security-authority", current), {"if_match_etag": etag})
        return [*receipt_batch(env, n), replace]

    async def run(operations):
        await container.execute_item_batch(
            batch_operations=operations, partition_key="default", retry_write=0
        )

    async def scenario():
        fill_pending(container, env, PENDING_CAPACITY)
        stored, batches = copy.deepcopy(container.items), list(container.batches)

        # A real capacity refusal: no item, ETag, receipt or batch changes.
        with pytest.raises(DraftCapacityExceeded):
            await run(admission_batch(1))
        assert container.items == stored and container.batches == batches
        assert not container.concurrent_writes
        assert await container.pending_count() == PENDING_CAPACITY

        # A concurrent writer wins first. The refused command meets its stale precondition
        # before capacity, keeps its 412, and the only change is the other writer's.
        operations = admission_batch(2)
        container.authority_conflict = True
        with pytest.raises(CosmosBatchOperationError) as conflict:
            await run(operations)
        assert conflict.value.status_code == 412
        assert container.concurrent_writes == ["security-authority"]
        winner = container.items["security-authority"]
        assert winner["_etag"] == '"concurrent-admission"'
        assert winner["admissionSequence"] == stored["security-authority"]["admissionSequence"] + 1
        assert {k: v for k, v in container.items.items() if k != "security-authority"} == {
            k: v for k, v in stored.items() if k != "security-authority"
        }
        assert container.batches == batches
        assert await container.pending_count() == PENDING_CAPACITY

    asyncio.run(scenario())


@dataclass(eq=False)
class RecoverySink(AuditContainerDouble, DisposableAuditSink):
    """A disposable sink on the scenario's clock. A stalled create awaits an unresolved future.

    `offline` refuses creates outright and, unlike `monkeypatch`, lasts through teardown.
    """

    manual: ManualClock | None = None
    binding: SyntheticBinding | None = None
    down: bool = False
    offline: bool = False
    stalled: set = field(default_factory=set)
    interleave: bool = False
    creates: list = field(default_factory=list)

    async def create_item(self, *, body, retry_write):
        self.creates.append((self.manual.now(), body.get("operation_id")))
        if self.offline:
            raise RuntimeError("synthetic audit sink offline")
        if self.interleave:
            await asyncio.sleep(0)
        if self.down or body.get("operation_id") in self.stalled:
            await asyncio.get_running_loop().create_future()
        created = await super().create_item(body=body, retry_write=retry_write)
        self.documents[body["id"]]["_ts"] = int(self.manual.now())
        return created


@pytest.fixture
def recovery_host(request, recovery_store, draft_access):
    """The full schedule: the scenario enters `harness.hosted()`; teardown runs on its exit."""
    repo, env, scopes = recovery_store
    container = repo.writer.container
    sink = RecoverySink(manual=env.manual, binding=env.binding)

    def dispose():
        container.items.clear()
        container.pending_receipts.clear()
        sink.documents.clear()

    drafts = compose_drafts(FastAPI(), draft_access, repo, sink, env.manual)
    harness = TeardownHarness(
        drafts.recovery, env.manual, dispose, expect_pending=expects_pending(request)
    )
    yield hosted((drafts.recovery, repo, env, scopes, sink), harness)
    harness.finalize()


def record_attempts(repo, env, monkeypatch):
    attempts = []
    original = repo.host_command

    async def host_command(environment_ref, tenant_id, entry):
        attempts.append((env.clock(), entry.operation))
        return await original(environment_ref, tenant_id, entry)

    monkeypatch.setattr(repo, "host_command", host_command)
    return attempts


def draft_events(caplog):
    return [
        event
        for record in caplog.records
        if record.name == "management.events"
        and (event := json.loads(record.getMessage())).get("event") == "draft.audit"
    ]


def reasons(caplog):
    return [event["reason_code"] for event in draft_events(caplog)]


async def stop(recovery):
    assert await recovery.cancel()


def acknowledged(repo, operation):
    return repo.writer.container.items[COMMAND_PREFIX + operation].get("acknowledged") is True


def test_revoked_owner_receipt_is_delivered_by_the_host_without_reads(
    recovery_host, draft_access, monkeypatch, caplog
):
    recovery, repo, env, scopes, sink = recovery_host
    harness = recovery_host.harness
    owner = env.owners[0]
    request = request_for(draft_access.identity.sessions.issue(owner))
    assert draft_access.require(request).actor_id == owner.actor_id

    async def scenario():
        sink.down = True
        operation = await save(repo, scopes[0], env)
        env.revoke(owner)
        (entry,) = await repo.writer.container.pending_snapshot()
        reads = record_reads(repo.writer.container, monkeypatch)
        calls = []

        def forbidden(*args, **kwargs):
            calls.append(args)
            raise AssertionError("host recovery used access")

        with monkeypatch.context() as patch:
            for name in ("require", "require_session", "recheck"):
                patch.setattr(DraftAccess, name, forbidden)
            async with harness.hosted():
                await env.manual.run_until(int(entry.deadline) - 400)
                assert not sink.documents and not acknowledged(repo, operation)
                sink.down = False
                await env.manual.run_for(P + B)
                assert acknowledged(repo, operation)
                (record,) = sink.documents.values()
                assert record["actor_ref"] == owner.actor_id
                assert record["operation_id"] == operation
                assert reads and all(read == COMMAND_PREFIX + operation for read in reads)
        assert not calls

    asyncio.run(scenario())
    with pytest.raises(HTTPException) as denied:
        draft_access.require(request)
    assert denied.value.status_code in (401, 403)
    assert "pending" in reasons(caplog) and "conflict" not in reasons(caplog)


async def fill(repo, scopes, env, count):
    return [await save(repo, scopes[n % 2], env, n) for n in range(count)]


@pytest.mark.teardown_pending
def test_stalled_attempts_end_the_pass_on_time_and_keep_the_schedule(
    recovery_host, monkeypatch, caplog
):
    recovery, repo, env, scopes, sink = recovery_host

    async def scenario():
        operations = await fill(repo, scopes, env, PENDING_CAPACITY)
        sink.down = True
        attempts = record_attempts(repo, env, monkeypatch)
        start = env.clock()
        task = asyncio.get_running_loop().create_task(recovery.run_pass())
        await env.manual.run_until(start + 2 * PENDING_CAPACITY)
        assert task.done()
        report = task.result()
        assert report.outcomes == ("pending",) * PENDING_CAPACITY and not report.overrun
        assert len(attempts) == len(sink.creates) == PENDING_CAPACITY
        assert sorted(operation for _, operation in attempts) == sorted(operations)
        assert [when - start for when, _ in attempts] == list(range(0, 48, 2))

        attempts.clear()
        origin = env.clock()
        async with recovery_host.harness.hosted():
            await env.manual.run_until(origin + P - 1)
            assert [when - origin for when, _ in attempts] == list(range(0, 48, 2))
            await env.manual.run_until(origin + P)
            assert attempts[PENDING_CAPACITY][0] == origin + P

    asyncio.run(scenario())
    assert "overrun" not in reasons(caplog)


@pytest.mark.teardown_pending
def test_pass_overrun_is_cut_at_the_budget_and_skipped_ticks_alert(
    recovery_host, monkeypatch, caplog
):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        await fill(repo, scopes, env, PENDING_CAPACITY)
        sink.down = True
        attempts = record_attempts(repo, env, monkeypatch)
        original = container.pending_snapshot

        async def slow_snapshot(limit, **kwargs):
            await env.manual.sleep(13)
            return await original(limit, **kwargs)

        monkeypatch.setattr(container, "pending_snapshot", slow_snapshot)
        origin = env.clock()
        recovery.start()
        await env.manual.run_until(origin + B - 1)
        assert "overrun" not in reasons(caplog)
        await env.manual.run_until(origin + B)
        assert reasons(caplog).count("overrun") == 1
        assert len(attempts) == PENDING_CAPACITY
        assert attempts[-1][0] == origin + 13 + 2 * (PENDING_CAPACITY - 1)
        await env.manual.run_until(origin + P + 13)
        assert attempts[-1][0] == origin + P + 13
        await stop(recovery)

        # A jump past several ticks during a pass: one catch-up, then back on `T0 + kP`.
        monkeypatch.setattr(container, "pending_snapshot", original)
        caplog.clear()
        attempts.clear()
        origin = env.clock()
        recovery._task = None
        async with recovery_host.harness.hosted():
            await env.manual.settle()
            env.advance(timedelta(seconds=700))
            await env.manual.settle()
            assert reasons(caplog).count("overrun") == 2
            count = len(attempts)
            await env.manual.run_until(origin + 3 * P - 1)
            assert len(attempts) == count
            await env.manual.run_until(origin + 3 * P)
            assert len(attempts) == count + 1

    asyncio.run(scenario())


@pytest.mark.teardown_pending
@pytest.mark.parametrize(
    ("recovery_store", "poison"),
    [(store, "owner") for store in ("local", "double", "container")]
    + [(store, "index") for store in ("local", "double")],
    indirect=["recovery_store"],
)
def test_poisoned_head_conflicts_and_the_rest_are_delivered(recovery_host, caplog, poison):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        head = await save(repo, scopes[0], env)
        env.advance(timedelta(seconds=1))
        rest = await fill(repo, scopes, env, PENDING_CAPACITY - 1)
        key = COMMAND_PREFIX + head
        if poison == "owner":
            container.items[key]["owner"] = owner_key(scopes[1])
        else:
            deadline = container.pending_receipts[owner_key(scopes[0])].pop(key)
            container.pending_receipts[owner_key(scopes[1])][key] = deadline
        report = await recovery.run_pass()
        assert report.outcomes == ("conflict",) + ("delivered",) * (PENDING_CAPACITY - 1)
        assert not acknowledged(repo, head)
        assert all(acknowledged(repo, operation) for operation in rest)
        assert sorted(doc["operation_id"] for doc in sink.documents.values()) == sorted(rest)
        assert await container.pending_count() == 1

    asyncio.run(scenario())
    assert reasons(caplog) == ["conflict"]


def test_append_without_acknowledgement_is_acknowledged_next_pass_once(recovery_host, monkeypatch):
    recovery, repo, env, scopes, sink = recovery_host

    async def scenario():
        operation = await save(repo, scopes[0], env)
        original = repo.acknowledge
        stalls = [True]

        async def acknowledge(stored):
            if stalls.pop() if stalls else False:
                await asyncio.get_running_loop().create_future()
            return await original(stored)

        monkeypatch.setattr(repo, "acknowledge", acknowledge)
        origin = env.clock()
        async with recovery_host.harness.hosted():
            await env.manual.run_until(origin + P - 1)
            assert len(sink.documents) == 1 and not acknowledged(repo, operation)
            await env.manual.run_until(origin + P)
            assert len(sink.documents) == 1 and acknowledged(repo, operation)
            assert len(sink.creates) == 2

    asyncio.run(scenario())


def test_new_host_attempts_a_full_backlog_at_start_without_blocking(recovery_host, monkeypatch):
    recovery, repo, env, scopes, sink = recovery_host

    async def scenario():
        await fill(repo, scopes, env, PENDING_CAPACITY)
        attempts = record_attempts(repo, env, monkeypatch)
        origin = env.clock()
        async with recovery_host.harness.hosted() as started:
            task = started._task
            assert not task.done() and not attempts
            await env.manual.settle()
            assert len(attempts) == PENDING_CAPACITY
            assert {when for when, _ in attempts} == {origin}
            assert len(sink.documents) == PENDING_CAPACITY
            assert await repo.writer.container.pending_count() == 0

    asyncio.run(scenario())


def test_outage_for_the_whole_window_never_claims_delivery_after_the_cutoff(
    recovery_host, monkeypatch, caplog
):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        operation = await save(repo, scopes[0], env)
        (entry,) = await container.pending_snapshot()
        ttl = container.items[COMMAND_PREFIX + operation]["ttl"]
        sink.down = True
        assert ttl == AUDIT_SECONDS
        attempts = record_attempts(repo, env, monkeypatch)
        async with recovery_host.harness.hosted():
            await env.manual.run_until(entry.deadline - 1)
            assert container.items[COMMAND_PREFIX + operation]["ttl"] == ttl
            await env.manual.run_until(entry.deadline + P)
            assert attempts and max(when for when, _ in attempts) <= int(entry.deadline) - T
            assert not sink.documents
            assert COMMAND_PREFIX + operation not in container.items
            at_risk = [e for e in draft_events(caplog) if e["reason_code"] == "at_risk"]
            assert len(at_risk) >= 2 and all(event["count"] == 1 for event in at_risk)
            assert all("correlation_id" not in event for event in at_risk)

            async def unavailable(limit, **kwargs):
                raise RuntimeError("synthetic index outage")

            with monkeypatch.context() as patch:
                patch.setattr(container, "pending_snapshot", unavailable)
                await env.manual.run_for(P)
            assert reasons(caplog)[-1] == "unavailable"

    asyncio.run(scenario())


@pytest.mark.teardown_pending
def test_deadline_edge_start_rule_and_metadata_only_publish(recovery_host, monkeypatch, caplog):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        env.advance(timedelta(seconds=0.5))
        await save(repo, scopes[0], env)
        (entry,) = await container.pending_snapshot()
        cutoff = int(entry.deadline)
        assert entry.deadline - cutoff == 0.5
        attempts = record_attempts(repo, env, monkeypatch)
        env.advance(timedelta(seconds=cutoff - 1.5 - env.clock()))
        assert entry.deadline - env.clock() == T
        assert await recovery._attempt(entry) == "skipped" and not attempts
        assert (await recovery.run_pass()).outcomes == ("skipped",)

    asyncio.run(scenario())


def test_attempt_with_exactly_the_timeout_left_is_delivered(recovery_host):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        operation = await save(repo, scopes[0], env)
        (entry,) = await container.pending_snapshot()
        env.advance(timedelta(seconds=int(entry.deadline) - T - env.clock()))
        assert await recovery._attempt(entry) == "delivered"
        assert acknowledged(repo, operation) and len(sink.documents) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "revision", ["committed", pytest.param("malformed", marks=pytest.mark.teardown_pending)]
)
def test_host_recovered_publish_reads_only_revision_metadata(
    recovery_host, monkeypatch, caplog, revision
):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        sink.down = True
        await save(repo, scopes[0], env)
        view = await repo.load(scopes[0])
        view = replace(view, version=repo.review_version(view, int(env.clock())))
        operation = f"{env.now.date()}-{uuid4().hex}"
        published, _ = await repo.publish(view, operation, recheck=lambda _: None)
        sink.down = False
        if revision == "malformed":
            container.items[published["id"]]["createdBy"] = 7

        async def graph_read(*args, **kwargs):
            raise AssertionError("configuration graph read")

        monkeypatch.setattr(repo.writer, "read_revision", graph_read)
        monkeypatch.setattr(repo.writer.validator, "validate", graph_read)
        report = await recovery.run_pass()
        assert sorted(report.outcomes) == (
            ["delivered", "delivered"] if revision == "committed" else ["conflict", "delivered"]
        )
        assert acknowledged(repo, operation) is (revision == "committed")
        records = [
            doc for doc in sink.documents.values() if doc["action"] == "configuration.publish"
        ]
        if revision == "committed":
            (record,) = records
            assert record["revision_id"] == published["id"]
            assert record["actor_ref"] == env.owners[0].actor_id
        else:
            assert not records

    asyncio.run(scenario())


@pytest.mark.teardown_pending
def test_receipt_behind_stallers_is_delivered_within_the_guaranteed_gap(recovery_host, monkeypatch):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container

    async def scenario():
        stallers = await fill(repo, scopes, env, PENDING_CAPACITY - 1)
        env.advance(timedelta(seconds=1))
        committed = env.clock()
        last = await save(repo, scopes[0], env, 99)
        deadline = int(committed + AUDIT_SECONDS)
        # The pass at `a` attempts the receipt last, then the sink recovers for it alone.
        recovered = deadline - T - 360
        sink.stalled = {*stallers, last}
        env.advance(timedelta(seconds=(recovered - committed) % P))
        attempts = record_attempts(repo, env, monkeypatch)
        async with recovery_host.harness.hosted():
            await env.manual.run_until(recovered + 2 * PENDING_CAPACITY)
            assert [when for when, op in attempts if op == last][-1] == recovered + 46
            sink.stalled.discard(last)
            await env.manual.run_until(recovered + 360)
            assert acknowledged(repo, last)
            assert [when for when, op in attempts if op == last][-1] == recovered + P + 46
            assert not any(acknowledged(repo, operation) for operation in stallers)
            assert all(acknowledged(repo, op) is False for op in stallers)
            assert container.items[COMMAND_PREFIX + last]["ttl"] < AUDIT_SECONDS

    asyncio.run(scenario())


def test_two_hosts_and_the_owner_deliver_one_record_and_one_acknowledgement(
    recovery_host, draft_access, monkeypatch
):
    recovery, repo, env, scopes, sink = recovery_host
    container = repo.writer.container
    other = compose_drafts(FastAPI(), draft_access, repo, sink, env.manual).recovery
    owner = env.owners[0]
    scope = draft_access.require(request_for(draft_access.identity.sessions.issue(owner)))
    service = DraftService(draft_access, repo, recovery.audit)

    async def scenario():
        operation = await save(repo, scope, env)
        sink.interleave = True
        acknowledgements = []
        original = container.execute_item_batch

        async def execute(**kwargs):
            result = await original(**kwargs)
            acknowledgements.extend(
                op for op in kwargs["batch_operations"] if op[1][-1].get("acknowledged")
            )
            return result

        monkeypatch.setattr(container, "execute_item_batch", execute)
        first, second, _ = await asyncio.gather(
            recovery.run_pass(), other.run_pass(), service._deliver(scope, operation)
        )
        assert first.outcomes == second.outcomes == ("delivered",)
        assert len(sink.documents) == 1 and len(acknowledgements) == 1
        assert acknowledged(repo, operation)

    asyncio.run(scenario())


def test_every_receipt_is_retried_within_the_gap_until_its_cutoff(recovery_host, monkeypatch):
    recovery, repo, env, scopes, sink = recovery_host

    async def scenario():
        sink.down = True
        attempts = record_attempts(repo, env, monkeypatch)
        origin = env.clock()
        committed = {await save(repo, scopes[0], env): origin}
        async with recovery_host.harness.hosted():
            for offset in (100, 250):
                await env.manual.run_until(origin + offset)
                committed[await save(repo, scopes[1], env, offset)] = env.clock()
            while env.clock() < origin + AUDIT_SECONDS + P:
                await env.manual.run_until(env.clock() + P)
            for operation, at in committed.items():
                times = [when for when, op in attempts if op == operation]
                cutoff = int(at + AUDIT_SECONDS)
                assert len(times) >= 9 and max(times) <= cutoff - T
                gaps = [b - a for a, b in zip([at, *times], times, strict=False)]
                assert max(gaps) <= P + B
            assert not sink.documents

    asyncio.run(scenario())


@STORE_MEMORY_ONLY
def test_builder_refuses_unsafe_parameters_sinks_repositories_and_clocks(
    recovery_store, draft_access
):
    repo, env, _ = recovery_store
    sink = RecoverySink(manual=env.manual, binding=env.binding)
    for values in (
        {"budget": 61},
        {"interval": 60},
        {"capacity": 23, "budget": 58},
        {"attempt": 0},
        {"retention": 1800},
        {"interval": 2000, "overhead": 12},
        {"attempt": True},
    ):
        with pytest.raises(ValueError, match="recovery_parameters_invalid"):
            RecoveryParameters(**values)
    for arguments in (
        (repo, AuditContainerDouble(), env.manual, {}),
        (repo, sink, ManualClock(env.clock()), {}),
        (repo, sink, object(), {}),
        (object(), sink, env.manual, {}),
        (repo, sink, env.manual, {"parameters": object()}),
    ):
        app = FastAPI()
        repository, audit_sink, clock, options = arguments
        with pytest.raises(ValueError, match="isolated_draft_host_required"):
            compose_synthetic_drafts(app, draft_access, repository, audit_sink, clock, **options)
        assert not any(getattr(route, "path", "") == "/draft/v1" for route in app.routes)
    drafts = compose_synthetic_drafts(FastAPI(), draft_access, repo, sink, env.manual)
    assert drafts.recovery.environment_ref == env.environment_ref
    assert drafts.recovery.tenant_id == env.owners[0].tenant_id
    assert drafts.recovery._task is None


def test_builder_binds_authority_and_partition_to_one_environment(
    security, draft_environments, validator, configuration_graph
):
    identity, _ = security
    one, two = draft_environments
    identity.sessions.clock = one.clock

    def repository_over(container):
        writer = GuardedConfigurationRepository(container, validator)
        asyncio.run(writer.initialize(configuration_graph, actor_id="fixture"))
        return DraftRepository(writer, one.clock, 3600, AUDIT_SECONDS)

    unbound = SyntheticPartition(clock=one.clock)
    # Same reference string, different storage: only the shared binding object composes.
    lookalike = SyntheticPartition(clock=one.clock, binding=SyntheticBinding(one.environment_ref))
    assert lookalike.environment_ref == one.environment_ref
    for authority, container in (
        (two, one.container),
        (one, two.container),
        (one, unbound),
        (one, lookalike),
    ):
        app = FastAPI()
        with pytest.raises(ValueError, match="isolated_draft_host_required"):
            compose_synthetic_drafts(
                app,
                DraftAccess(identity=identity, authority=authority),
                repository_over(container),
                RecoverySink(manual=one.manual, binding=one.binding),
                one.manual,
            )
        assert not any(path.startswith("/draft") for path in served(app))
    # A disposable sink owned by another host, by a lookalike, or by no host is refused too.
    for binding in (two.binding, SyntheticBinding(one.environment_ref), None):
        app = FastAPI()
        foreign = RecoverySink(manual=one.manual, binding=binding)
        with pytest.raises(ValueError, match="isolated_draft_host_required"):
            compose_synthetic_drafts(
                app,
                DraftAccess(identity=identity, authority=one),
                repository_over(one.container),
                foreign,
                one.manual,
            )
        assert not any(path.startswith("/draft") for path in served(app))

    # An authority that names the environment but holds no binding never composes either.
    class Unbound:
        environment_ref = one.environment_ref
        authorized = one.authorized
        bind_revocation = one.bind_revocation

    app = FastAPI()
    with pytest.raises(ValueError, match="isolated_draft_host_required"):
        compose_synthetic_drafts(
            app,
            DraftAccess(identity=identity, authority=Unbound()),
            repository_over(one.container),
            RecoverySink(manual=one.manual, binding=one.binding),
            one.manual,
        )
    assert not any(path.startswith("/draft") for path in served(app))
    app = FastAPI()
    drafts = compose_synthetic_drafts(
        app,
        DraftAccess(identity=identity, authority=one),
        repository_over(one.container),
        RecoverySink(manual=one.manual, binding=one.binding),
        one.manual,
    )
    assert drafts.recovery.partition is one.container
    assert {"/draft/v1", "/draft/v1/review"} <= served(app)


@pytest.mark.parametrize(
    "existing",
    [
        "/draft/v1",
        "/draft/v1/review",
        "/draft/v1/anything/else",
        "/v2/configuration",
        "mount",
        "router",
    ],
)
def test_builder_refuses_any_route_in_the_draft_namespace(recovery_store, draft_access, existing):
    repo, env, _ = recovery_store
    app = FastAPI()
    if existing == "mount":
        app.mount("/draft", FastAPI())
    elif existing == "router":
        nested = APIRouter(prefix="/draft")
        nested.add_api_route("/v1/review", lambda: {"unguarded": True})
        app.include_router(nested)
    else:
        app.add_api_route(existing, lambda: {"unguarded": True})
    before = list(app.routes)
    with pytest.raises(ValueError, match="isolated_draft_host_required"):
        compose_synthetic_drafts(
            app,
            draft_access,
            repo,
            RecoverySink(manual=env.manual, binding=env.binding),
            env.manual,
        )
    assert app.routes == before


@STORE_MEMORY_ONLY
def test_builder_keeps_unrelated_routes(recovery_store, draft_access):
    repo, env, _ = recovery_store
    app = FastAPI()
    for path in ("/draft/v10", "/drafts", "/health"):
        app.add_api_route(path, lambda: {})
    app.mount("/static", FastAPI())
    compose_synthetic_drafts(
        app, draft_access, repo, RecoverySink(manual=env.manual, binding=env.binding), env.manual
    )
    assert {"/draft/v10", "/drafts", "/health", "/static", "/draft/v1"} <= served(app)


def test_pass_alerts_carry_only_a_bounded_count(caplog):
    caplog.set_level(logging.INFO, "management.events")
    draft_alert("at_risk", count=3)
    draft_alert("teardown_pending", count=0)
    draft_alert("teardown_clean")
    draft_alert("overrun")
    events = draft_events(caplog)
    assert [event.get("count") for event in events] == [3, 0, None, None]
    assert all("correlation_id" not in event for event in events)
    assert events[2]["severity"] == "INFO" and events[2]["outcome"] == "success"
    assert {event["severity"] for event in events[:2] + events[3:]} == {"ERROR"}
    for reason, options in (
        ("at_risk", {}),
        ("at_risk", {"count": 25}),
        ("at_risk", {"count": -1}),
        ("at_risk", {"count": True}),
        ("overrun", {"count": 1}),
        ("pending", {"count": 1}),
        ("overrun", {"correlation": "synthetic"}),
        ("teardown_unknown", {"correlation": "synthetic"}),
        ("draft_private", {}),
    ):
        args = (options.pop("correlation"),) if "correlation" in options else ()
        with pytest.raises(ValueError):
            draft_alert(reason, *args, **options)


def test_lost_acknowledgement_race_without_an_acknowledgement_stays_pending(
    recovery_host, monkeypatch, caplog
):
    recovery, repo, env, scopes, sink = recovery_host

    async def precondition(stored):
        raise CosmosBatchOperationError(
            error_index=0, headers={}, status_code=412, message="conflict"
        )

    async def scenario():
        operation = await save(repo, scopes[0], env)
        with monkeypatch.context() as patch:
            patch.setattr(repo, "acknowledge", precondition)
            assert (await recovery.run_pass()).outcomes == ("pending",)
        assert not acknowledged(repo, operation)
        assert (await recovery.run_pass()).outcomes == ("delivered",)
        assert acknowledged(repo, operation) and len(sink.documents) == 1

    asyncio.run(scenario())
    assert reasons(caplog) == ["pending"]


def teardown_host(recovery_store, draft_access, *, expect_pending):
    repo, env, scopes = recovery_store
    container = repo.writer.container
    sink = RecoverySink(manual=env.manual, binding=env.binding)

    def dispose():
        container.items.clear()
        container.pending_receipts.clear()
        sink.documents.clear()

    recovery = compose_drafts(FastAPI(), draft_access, repo, sink, env.manual).recovery
    harness = TeardownHarness(recovery, env.manual, dispose, expect_pending=expect_pending)
    return harness, sink


def disposed(repo, sink):
    container = repo.writer.container
    return not container.items and not container.pending_receipts and not sink.documents


@pytest.mark.parametrize(
    ("fault", "marked", "outcome"),
    [
        ("none", False, "teardown_clean"),
        ("none", True, "teardown_clean"),
        ("offline", False, "teardown_pending"),
        ("offline", True, "teardown_pending"),
        ("stalled", True, "teardown_pending"),
        ("index", False, "teardown_unknown"),
        ("index", True, "teardown_unknown"),
        ("snapshot", False, "teardown_unknown"),
        ("snapshot", True, "teardown_unknown"),
        ("snapshot_stalled", True, "teardown_unknown"),
    ],
)
def test_teardown_outcome_fails_unless_expected_and_always_disposes(
    recovery_store, draft_access, monkeypatch, caplog, fault, marked, outcome
):
    caplog.set_level(logging.INFO, logger="management.events")
    repo, env, scopes = recovery_store
    container = repo.writer.container
    harness, sink = teardown_host(recovery_store, draft_access, expect_pending=marked)

    async def unavailable(*args, **kwargs):
        raise RuntimeError("synthetic index outage")

    async def stalled(*args, **kwargs):
        await env.manual.sleep(10 * TEARDOWN_CLOCK_SECONDS)
        return []

    counts = []
    readable_count = container.pending_count

    async def counted():
        counts.append(await readable_count())
        return counts[-1]

    async def scenario():
        await save(repo, scopes[0], env)
        sink.offline = fault == "offline"
        sink.down = fault == "stalled"
        with monkeypatch.context() as patch:
            if fault == "index":
                patch.setattr(container, "pending_snapshot", unavailable)
                patch.setattr(container, "pending_count", unavailable)
            if fault.startswith("snapshot"):
                # Only the final pass's snapshot fails; the count stays readable throughout.
                patch.setattr(
                    container, "pending_snapshot", unavailable if fault == "snapshot" else stalled
                )
                patch.setattr(container, "pending_count", counted)
                assert await container.pending_count() == 1
            async with harness.hosted():
                pass

    asyncio.run(scenario())
    assert harness.outcome == outcome
    assert reasons(caplog)[-1] == outcome
    if fault.startswith("snapshot"):
        assert counts == [1]
        assert reasons(caplog)[-2:] == [
            "unavailable" if fault == "snapshot" else "overrun",
            "teardown_unknown",
        ]
    assert disposed(repo, sink)
    assert 0 <= harness.elapsed <= TEARDOWN_CLOCK_SECONDS
    if outcome == ("teardown_pending" if marked else "teardown_clean"):
        harness.verify()
    else:
        with pytest.raises(pytest.fail.Exception):
            harness.verify()


def test_a_busy_teardown_trips_the_real_time_watchdog(recovery_store, draft_access, monkeypatch):
    import tests.contract.test_drafts as harness_module

    assert harness_module.TEARDOWN_WATCHDOG_SECONDS == 10
    repo, env, scopes = recovery_store
    container = repo.writer.container
    harness, sink = teardown_host(recovery_store, draft_access, expect_pending=True)

    async def busy():
        # Keeps the loop busy without ever waiting on the clock, so auto-advance never fires.
        while True:  # noqa: ASYNC110 - the busy loop is the double
            await asyncio.sleep(0)

    async def scenario():
        await save(repo, scopes[0], env)
        with monkeypatch.context() as patch:
            patch.setattr(harness_module, "TEARDOWN_WATCHDOG_SECONDS", 0.2)
            patch.setattr(container, "pending_count", busy)
            async with harness.hosted():
                pass

    asyncio.run(scenario())
    assert harness.outcome == "teardown_unknown"
    assert disposed(repo, sink)
    assert harness.recovery._task is None or harness.recovery._task.done()
    with pytest.raises(pytest.fail.Exception):
        harness.verify()


def test_finalizer_tears_down_a_scenario_that_never_started(recovery_store, draft_access):
    repo, env, scopes = recovery_store
    harness, sink = teardown_host(recovery_store, draft_access, expect_pending=False)
    asyncio.run(save(repo, scopes[0], env))
    harness.finalize()
    assert not harness.entered and harness.outcome == "teardown_clean"
    assert len(sink.documents) == 0 and disposed(repo, sink)


def test_finalizer_fails_a_schedule_started_without_teardown(recovery_store, draft_access):
    repo, env, scopes = recovery_store
    harness, sink = teardown_host(recovery_store, draft_access, expect_pending=False)

    async def scenario():
        harness.recovery.start()
        await asyncio.sleep(0)

    asyncio.run(scenario())
    with pytest.raises(pytest.fail.Exception, match="without completing teardown"):
        harness.finalize()
    assert harness.outcome == "teardown_clean" and disposed(repo, sink)


def test_draft_api_runs_only_teardown_on_the_portal_loop(
    draft_access, configuration_graph, validator
):
    app, sink, harness = draft_host(
        draft_access, configuration_graph, validator, expect_pending=False
    )
    with TestClient(app, base_url=ORIGIN):
        assert harness.recovery._task is None and harness.outcome is None
    assert harness.recovery._task is None
    assert harness.outcome == "teardown_clean" and harness.loop is not None
    assert harness.loop.is_closed()
    assert not draft_access.authority.container.items and not sink.documents
    harness.verify()


def test_the_browser_host_never_starts_recovery():
    source = (Path(__file__).parents[1] / "editor_app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    called = {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "compose_synthetic_drafts" in source
    assert not {"start", "teardown", "run_pass"} & called
    assert "recovery" not in attributes


def test_every_draft_alert_reason_has_a_runbook_row():
    # CI runs a copy of this project inside the checkout, and the copy has no docs directory.
    name = "docs/runbooks/configuration-updates.md"
    runbook = next(path for root in Path(__file__).parents if (path := root / name).is_file())
    section = runbook.read_text(encoding="utf-8").split("## Personal draft recovery", 1)[1]
    rows = [line.split("|")[1] for line in section.splitlines() if line.startswith("| `")]
    for reason in DRAFT_REQUEST_REASONS | DRAFT_PASS_REASONS:
        assert any(f"`{reason}`" in row for row in rows), reason
