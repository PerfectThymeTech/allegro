"""Explicit protected-role bootstrap and content-free, recoverable publication audit."""

import asyncio
import copy
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from azure.cosmos.exceptions import CosmosResourceExistsError


@pytest.mark.parametrize("kind", ["local", "cosmos-double"])
def test_bootstrap_is_idempotent_with_stable_protected_ids_and_no_business_admission(
    validator,
    configuration_graph,
    kind,
) -> None:
    from management_app.adapters.configuration_repository import (
        CosmosConfigurationRepository,
        LocalConfigurationRepository,
        graph_document,
    )
    from management_app.api.configuration import ETAG
    from management_app.services.bootstrap import bootstrap, protected_graph
    from management_app.services.default_prompts import (
        GOODBYE_PROMPT,
        ROUTING_PROMPT,
        WELCOME_PROMPT,
    )
    from tests.integration.test_configuration_persistence import ContainerDouble

    assert protected_graph() == protected_graph()
    assert protected_graph()["schemaVersion"] == "2.1.0"
    container = ContainerDouble() if kind == "cosmos-double" else None
    store = (
        LocalConfigurationRepository(validator=validator)
        if container is None
        else CosmosConfigurationRepository(container=container, validator=validator)
    )

    async def scenario():
        first, second = await asyncio.gather(bootstrap(store), bootstrap(store))
        assert first == second and first.configuration_ready is False
        snapshot, etag = await store.read_active()
        assert len(snapshot["agents"]) == 3 and not snapshot["communities"]
        assert {agent["role"] for agent in snapshot["agents"]} == {"welcome", "routing", "goodbye"}
        assert {agent["role"]: agent["prompt"] for agent in snapshot["agents"]} == {
            "welcome": WELCOME_PROMPT,
            "routing": ROUTING_PROMPT,
            "goodbye": GOODBYE_PROMPT,
        }
        assert all(
            agent["enabled"] and agent["communityId"] is None for agent in snapshot["agents"]
        )
        assert snapshot["revisionNumber"] == 1
        assert snapshot["relationships"] == snapshot["communityConnections"] == []
        assert snapshot["layout"] == {"communities": [], "agentsByCommunity": {}}
        assert first.etag == etag and ETAG.fullmatch(etag)
        graph = graph_document(snapshot)
        graph["agents"].extend(
            copy.deepcopy(agent)
            for agent in configuration_graph["agents"]
            if agent["role"] == "ordinary"
        )
        graph["communities"] = copy.deepcopy(configuration_graph["communities"])
        before = copy.deepcopy(container.items) if container is not None else None
        for condition in ("*", '"stale"'):
            assert await store.publish(graph, if_match=condition, actor_id="manager-one") is None
            assert await store.read_active() == (snapshot, etag)
            if container is not None:
                assert container.items == before
        published = await store.publish(graph, if_match=first.etag, actor_id="manager-one")
        assert published is not None and published[0]["revisionNumber"] == 2
        assert await store.read_revision(snapshot["id"]) == snapshot
        assert (await bootstrap(store)).configuration_ready is True
        assert await store.read_active() == published

    asyncio.run(scenario())


def test_bootstrap_does_not_replace_a_managers_existing_graph(
    validator, configuration_graph
) -> None:
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.services.bootstrap import bootstrap

    store = LocalConfigurationRepository(validator=validator)

    async def scenario():
        original = await store.initialize(configuration_graph, actor_id="manager-one")
        result = await bootstrap(store)
        assert result.configuration_ready is True
        assert await store.read_active() == original

    asyncio.run(scenario())


@dataclass
class AuditContainerDouble:
    documents: dict = field(default_factory=dict)

    async def create_item(self, *, body, retry_write):
        assert retry_write == 0 and body["organizationId"] == "default"
        if body["id"] in self.documents:
            raise CosmosResourceExistsError(status_code=409)
        self.documents[body["id"]] = copy.deepcopy(body)
        return copy.deepcopy(body)

    async def read_item(self, *, item, partition_key, initial_headers):
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        assert self.documents[item]["dayBucket"] == partition_key
        return copy.deepcopy(self.documents[item])


@pytest.mark.parametrize("kind", ["local", "cosmos-double"])
def test_publication_audit_recovers_idempotently_without_prompts_or_tools(
    validator, capability_graph, kind
) -> None:
    from management_app.adapters.audit_repository import CosmosAuditRepository, LocalAuditRepository
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.services.audit import AuditService

    store = LocalConfigurationRepository(validator=validator)
    container = AuditContainerDouble()
    audit = (
        LocalAuditRepository()
        if kind == "local"
        else CosmosAuditRepository(container=container, retention_seconds=86400)
    )
    service = AuditService(repository=audit)

    async def scenario():
        snapshot, etag = await store.initialize(capability_graph, actor_id="manager-one")
        before = copy.deepcopy(snapshot)
        first = await service.recover_publication(snapshot)
        repeated = await service.recover_publication(snapshot)
        assert first is True and repeated is False
        assert snapshot == before
        records = (
            list(audit.records.values()) if kind == "local" else list(container.documents.values())
        )
        assert len(records) == 1
        record = records[0]
        expected = {
            "id",
            "organizationId",
            "timestamp",
            "action",
            "outcome",
            "actor_ref",
            "revision_id",
            "correlation_id",
            "reason_code",
        }
        if kind == "cosmos-double":
            expected.update({"dayBucket", "ttl"})
            assert record["dayBucket"] == snapshot["createdAt"][:10]
            assert record["ttl"] == 86400
        assert set(record) == expected
        assert record["revision_id"] == snapshot["id"] and record["actor_ref"] == "manager-one"
        serialized = json.dumps(records)
        assert "Synthetic approved prompt" not in serialized and "lookup" not in serialized
        assert "secret://" not in serialized

    asyncio.run(scenario())


def test_security_audit_rejects_content_bearing_fields() -> None:
    from pydantic import ValidationError

    from management_app.services.audit import AuditRecord

    with pytest.raises(ValidationError):
        AuditRecord.model_validate(
            {"prompt": "Synthetic rejected content", "action": "unrestricted-action"}
        )


AUDIT_RECORD = {
    "id": "audit-fixture",
    "organizationId": "default",
    "timestamp": "2026-12-28T16:12:34.093000Z",
    "action": "authorization.check",
    "outcome": "denied",
    "actor_ref": "anonymous",
    "revision_id": None,
    "correlation_id": "correlation-fixture",
    "reason_code": "permission_denied",
}
EXPORT_RECORD = AUDIT_RECORD | {
    "action": "conversations.export",
    "outcome": "success",
    "reason_code": "conversations_exported",
    "filter_names": ["outcome", "time"],
    "conversation_count": 1000,
}


@pytest.mark.parametrize("record", [AUDIT_RECORD, EXPORT_RECORD], ids=["older", "export"])
def test_an_audit_record_is_stored_with_exactly_its_fields(record):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.services.audit import AuditRecord, AuditService

    content = json.dumps(record, separators=(",", ":"))
    assert AuditRecord.model_validate_json(content).model_dump_json(by_alias=True) == content
    repository = LocalAuditRepository()
    service = AuditService(repository=repository)
    assert asyncio.run(service.record(AuditRecord.model_validate_json(content))) is True
    assert repository.records == {record["id"]: record}


@pytest.mark.parametrize(
    "record",
    [
        {key: value for key, value in EXPORT_RECORD.items() if key != "filter_names"},
        {key: value for key, value in EXPORT_RECORD.items() if key != "conversation_count"},
        EXPORT_RECORD | {"filter_names": ["tool_timeout"]},
        EXPORT_RECORD | {"conversation_count": 0},
        EXPORT_RECORD | {"conversation_count": 1001},
        AUDIT_RECORD | {"filter_names": []},
        AUDIT_RECORD | {"conversation_count": 1},
    ],
    ids=["no-filters", "no-count", "value", "none", "too-many", "other-filters", "other-count"],
)
def test_an_export_record_needs_both_fields_and_no_other_action_has_them(record):
    from pydantic import ValidationError

    from management_app.services.audit import AuditRecord

    # The unchanged records are valid, so only the changed field can be refused.
    AuditRecord.model_validate_json(json.dumps(EXPORT_RECORD))
    with pytest.raises(ValidationError):
        AuditRecord.model_validate_json(json.dumps(record))


def test_revocation_audit_survives_authority_changes_without_reapplying_mutations(
    validator, capability_graph
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.services.audit import AuditService

    async def exercise():
        repository = LocalConfigurationRepository(validator=validator)
        await repository.initialize(capability_graph, actor_id="manager-one")
        before = await repository.read_authority()
        first = await repository.revoke_capabilities(
            {
                "disabledToolIds": ["tool-public"],
                "disabledConnectionIds": [],
                "revokedAssignments": [],
            },
            if_match=before["_etag"],
            actor_id="manager-one",
        )
        original = await repository.read_revocation_audit("audit-security-2")
        assert original["actor_ref"] == "manager-one" and original["action"] == "security.revoke"
        await repository.revoke_capabilities(
            {
                "disabledToolIds": [],
                "disabledConnectionIds": ["connection-one"],
                "revokedAssignments": [],
            },
            if_match=first["_etag"],
            actor_id="manager-two",
        )
        assert await repository.read_revocation_audit("audit-security-2") == original
        second = await repository.read_revocation_audit("audit-security-3")
        assert second["actor_ref"] == "manager-two"
        audit = LocalAuditRepository()
        service = AuditService(repository=audit)
        state = await repository.read_authority()
        assert await service.recover_security(original) is True
        assert await service.recover_security(original) is False
        assert await service.recover_security(second) is True
        await repository.acknowledge_revocation_audit("audit-security-2", retention_seconds=86400)
        assert await repository.read_revocation_audit("audit-security-2") == original
        assert await repository.read_authority() == state
        assert len(audit.records) == 2
        assert "Synthetic approved prompt" not in json.dumps(audit.records)
        assert "secret://" not in json.dumps(audit.records)

    asyncio.run(exercise())


@pytest.mark.parametrize("failure", ["none", "batch_failed", "lost_commit", "canceled_commit"])
def test_cosmos_revocation_audit_is_atomic_and_recoverable_after_ambiguous_commit(
    validator, capability_graph, monkeypatch, failure
):
    from management_app.adapters.configuration_repository import CosmosConfigurationRepository
    from tests.integration.test_configuration_persistence import ContainerDouble

    async def exercise():
        container = ContainerDouble()
        repository = CosmosConfigurationRepository(container=container, validator=validator)
        await repository.initialize(capability_graph, actor_id="manager-one")
        before = await repository.read_authority()
        mutate = container.execute_item_batch

        async def change(**keywords):
            value = await mutate(**keywords)
            if failure == "lost_commit":
                raise RuntimeError("synthetic-private-lost-commit-reply")
            if failure == "canceled_commit":
                raise asyncio.CancelledError
            return value

        if failure == "batch_failed":
            container.fail_operation = 1
        monkeypatch.setattr(container, "execute_item_batch", change)
        update = {
            "disabledToolIds": ["tool-public"],
            "disabledConnectionIds": [],
            "revokedAssignments": [],
        }
        if failure == "none":
            await repository.revoke_capabilities(
                update, if_match=before["_etag"], actor_id="manager-one"
            )
        else:
            with pytest.raises(
                asyncio.CancelledError if failure == "canceled_commit" else RuntimeError
            ):
                await repository.revoke_capabilities(
                    update, if_match=before["_etag"], actor_id="manager-one"
                )
        current = await repository.read_authority()
        if failure == "batch_failed":
            assert current == before and "audit-security-2" not in container.items
        else:
            assert current["policyVersion"] == 2 and current["disabledToolIds"] == ["tool-public"]
            reconstructed = CosmosConfigurationRepository(container=container, validator=validator)
            record = await reconstructed.read_revocation_audit("audit-security-2")
            assert record["actor_ref"] == "manager-one" and record["action"] == "security.revoke"
            assert container.items["audit-security-2"]["ttl"] == -1
            assert len(container.batches[-1]) == 2
            assert "synthetic-private" not in json.dumps(record)
            if failure == "none":
                await reconstructed.acknowledge_revocation_audit(
                    "audit-security-2", retention_seconds=86400
                )
                assert container.items["audit-security-2"]["ttl"] == 86400
                assert await reconstructed.read_revocation_audit("audit-security-2") == record
                assert await reconstructed.read_authority() == current
                count = len(container.batches)
                await reconstructed.acknowledge_revocation_audit(
                    "audit-security-2", retention_seconds=86400
                )
                assert len(container.batches) == count
                with pytest.raises(RuntimeError):
                    await reconstructed.acknowledge_revocation_audit(
                        "audit-security-2", retention_seconds=172800
                    )
                assert container.items["audit-security-2"]["ttl"] == 86400

    asyncio.run(exercise())


BLOCKED = {
    "disabledToolIds": ["tool-other", "tool-public"],
    "disabledConnectionIds": ["connection-one"],
    "revokedAssignments": [],
}
LIFTED = {
    "disabledToolIds": ["tool-public"],
    "disabledConnectionIds": ["connection-one"],
    "revokedAssignments": [],
}


@pytest.mark.parametrize("failure", ["none", "batch_failed", "lost_commit", "canceled_commit"])
def test_a_lift_and_its_record_are_stored_together_or_not_at_all(
    validator, capability_graph, monkeypatch, failure
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import CosmosConfigurationRepository
    from management_app.services.audit import AuditService
    from tests.integration.test_configuration_persistence import ContainerDouble

    async def exercise():
        container = ContainerDouble()
        repository = CosmosConfigurationRepository(container=container, validator=validator)
        await repository.initialize(capability_graph, actor_id="manager-one")
        first = await repository.read_authority()
        before = await repository.revoke_capabilities(
            BLOCKED, if_match=first["_etag"], actor_id="manager-one"
        )
        mutate = container.execute_item_batch

        async def change(**keywords):
            value = await mutate(**keywords)
            if failure == "lost_commit":
                raise RuntimeError("synthetic-private-lost-commit-reply")
            if failure == "canceled_commit":
                raise asyncio.CancelledError
            return value

        container.fail_operation = 1 if failure == "batch_failed" else None
        monkeypatch.setattr(container, "execute_item_batch", change)
        lift = repository.lift_blocks(LIFTED, if_match=before["_etag"], actor_id="manager-two")
        if failure == "none":
            await lift
        else:
            canceled = failure == "canceled_commit"
            with pytest.raises(asyncio.CancelledError if canceled else RuntimeError):
                await lift
        monkeypatch.undo()
        current = await repository.read_authority()
        if failure == "batch_failed":
            assert current == before and "audit-security-3" not in container.items
            return
        assert current["policyVersion"] == 3 and current["disabledToolIds"] == ["tool-other"]
        assert container.items["audit-security-3"]["ttl"] == -1
        # Later changes don't change the record, which is delivered once.
        container.items["security-authority"].update(disabledToolIds=[], policyVersion=9)
        later = CosmosConfigurationRepository(container=container, validator=validator)
        record = await later.read_revocation_audit("audit-security-3")
        audit = LocalAuditRepository()
        service = AuditService(repository=audit)
        assert await service.recover_security(record) is True
        assert await service.recover_security(record) is False
        [stored] = audit.records.values()
        assert stored["action"] == "security.lift" and stored["reason_code"] == "block_lifted"
        assert stored["actor_ref"] == "manager-two" and stored["lifted_blocks"] == LIFTED
        await later.acknowledge_revocation_audit("audit-security-3", retention_seconds=86400)
        assert container.items["audit-security-3"]["ttl"] == 86400
        assert await later.read_revocation_audit("audit-security-3") == record

    asyncio.run(exercise())


LIFT_RECORD = AUDIT_RECORD | {
    "action": "security.lift",
    "outcome": "success",
    "reason_code": "block_lifted",
    "lifted_blocks": LIFTED,
}


@pytest.mark.parametrize(
    "record",
    [
        {key: value for key, value in LIFT_RECORD.items() if key != "lifted_blocks"},
        LIFT_RECORD | {"lifted_blocks": None},
        LIFT_RECORD | {"lifted_blocks": LIFTED | {"constraints": {}}},
        LIFT_RECORD | {"reason_code": "policy_revoked"},
        LIFT_RECORD | {"outcome": "denied"},
        LIFT_RECORD | {"action": "security.revoke"},
        LIFT_RECORD | {"action": "security.revoke", "reason_code": "policy_revoked"},
        AUDIT_RECORD | {"action": "security.revoke", "outcome": "success"},
        AUDIT_RECORD | {"lifted_blocks": LIFTED},
        AUDIT_RECORD | {"reason_code": "block_lifted"},
    ],
)
def test_a_record_whose_action_reason_and_lifted_blocks_do_not_belong_together_is_refused(record):
    from pydantic import ValidationError

    from management_app.services.audit import AuditRecord

    content = json.dumps(LIFT_RECORD, separators=(",", ":"))
    assert AuditRecord.model_validate_json(content).model_dump_json(by_alias=True) == content
    AuditRecord.model_validate_json(json.dumps(AUDIT_RECORD | {"action": "security.lift"}))
    with pytest.raises(ValidationError):
        AuditRecord.model_validate_json(json.dumps(record))


def test_a_record_with_an_unknown_action_is_neither_read_nor_delivered_and_stays(
    validator, capability_graph
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import CosmosConfigurationRepository
    from management_app.services.audit import AuditService
    from tests.integration.test_configuration_persistence import ContainerDouble

    async def exercise():
        container = ContainerDouble()
        repository = CosmosConfigurationRepository(container=container, validator=validator)
        await repository.initialize(capability_graph, actor_id="manager-one")
        first = await repository.read_authority()
        await repository.revoke_capabilities(
            BLOCKED, if_match=first["_etag"], actor_id="manager-one"
        )
        # What a reader sees when a newer image wrote an action that it doesn't know.
        container.items["audit-security-2"]["record"]["action"] = "security.newer"
        stored = copy.deepcopy(container.items)
        audit = LocalAuditRepository()
        with pytest.raises(RuntimeError):
            await repository.read_revocation_audit("audit-security-2")
        with pytest.raises(RuntimeError):
            await repository.acknowledge_revocation_audit(
                "audit-security-2", retention_seconds=86400
            )
        with pytest.raises((RuntimeError, ValueError)):
            await AuditService(repository=audit).recover_security(
                container.items["audit-security-2"]["record"]
            )
        assert container.items == stored and not audit.records

    asyncio.run(exercise())


@pytest.mark.parametrize("kind", ["local", "cosmos-double"])
def test_audit_duplicate_identity_requires_identical_metadata(kind):
    from datetime import UTC, datetime

    from management_app.adapters.audit_repository import CosmosAuditRepository, LocalAuditRepository
    from management_app.services.audit import AuditRecord

    original = AuditRecord(
        id="audit-identity-fixture",
        timestamp=datetime.now(UTC),
        action="authorization.check",
        outcome="denied",
        actor_ref="anonymous",
        revision_id=None,
        correlation_id="correlation-fixture",
        reason_code="permission_denied",
    )

    async def exercise():
        container = AuditContainerDouble()
        repository = (
            LocalAuditRepository()
            if kind == "local"
            else CosmosAuditRepository(container=container, retention_seconds=86400)
        )
        assert await repository.append(original) is True
        assert await repository.append(original) is False
        with pytest.raises(RuntimeError, match="audit_identity_conflict"):
            await repository.append(original.model_copy(update={"actor_ref": "different-manager"}))
        records = repository.records if kind == "local" else container.documents
        assert records[original.id]["actor_ref"] == "anonymous"

    asyncio.run(exercise())


def test_audit_failure_does_not_revert_committed_revision_and_can_be_recovered(
    validator, configuration_graph
) -> None:
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.services.audit import AuditService

    class FailingAudit:
        async def append(self, record):
            raise RuntimeError("synthetic-private-audit-details")

    async def scenario():
        store = LocalConfigurationRepository(validator=validator)
        committed = await store.initialize(configuration_graph, actor_id="manager-one")
        with pytest.raises(RuntimeError, match="^audit_store_unavailable$"):
            await AuditService(repository=FailingAudit()).recover_publication(committed[0])
        assert await store.read_active() == committed
        assert await AuditService(repository=LocalAuditRepository()).recover_publication(
            committed[0]
        )

    asyncio.run(scenario())


def test_only_changes_of_a_key_name_a_server_and_only_a_replacement_what_changes():
    from pydantic import ValidationError

    from management_app.services.audit import AuditRecord

    def record(action, **fields):
        return AuditRecord(
            id="audit-1",
            timestamp=datetime.now(UTC),
            action=action,
            outcome="success",
            actor_ref="editor-1",
            revision_id=None,
            correlation_id="synthetic",
            reason_code="key_change_done",
            **fields,
        )

    server = {"server_id": "mcp-" + "0" * 32}
    what = {"changed_fields": ["secret"]}
    plain = record("tool-key.enter", **server).model_dump(by_alias=True)
    assert plain["serverId"] == server["server_id"] and "changedFields" not in plain
    assert record("tool-key.replace", **server, **what).changed_fields == ["secret"]
    assert "serverId" not in record("authorization.check").model_dump(by_alias=True)
    for action, fields in (
        ("tool-key.enter", {}),
        ("tool-key.enter", server | what),
        ("tool-key.replace", server),
        ("tool-key.delete", {"server_id": "https://crm.example.invalid"}),
        ("authorization.check", server),
        ("authorization.check", what),
    ):
        with pytest.raises(ValidationError):
            record(action, **fields)
