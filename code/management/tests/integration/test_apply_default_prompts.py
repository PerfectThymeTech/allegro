"""The one-time `apply_default_prompts` command (FR-013, research R7)."""

import asyncio
import copy
from dataclasses import replace

import pytest

from tests.contract.test_drafts import draft_access as draft_access
from tests.integration.test_drafts import draft_store as draft_store
from tests.integration.test_drafts import edit, operation
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


@pytest.mark.parametrize("action", ["save", "update", "publish"])
@pytest.mark.parametrize("maintenance_first", [True, False])
def test_maintenance_and_draft_commands_share_one_marker(
    draft_store, configuration_graph, maintenance_first, action
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import (
        GuardedConfigurationRepository,
        graph_document,
    )
    from management_app.adapters.draft_repository import DraftConflict
    from management_app.services.apply_default_prompts import apply_default_prompts
    from management_app.services.audit import AuditService
    from management_app.services.draft_changes import reconcile

    repo, scope, env = draft_store
    records = LocalAuditRepository()
    audit = AuditService(repository=records)

    async def scenario():
        initial = await repo.writer.initialize(configuration_graph, actor_id="manager")
        observed, proceed = asyncio.Event(), asyncio.Event()

        class Maintenance(GuardedConfigurationRepository):
            async def publish(self, *args, **kwargs):
                observed.set()
                await proceed.wait()
                return await super().publish(*args, **kwargs)

        writer = Maintenance(repo.writer.container, repo.writer.validator)
        view = await repo.load(scope)
        if action != "save":
            await repo.commit(view, edit(view), operation(env), "draft.save")
            if action == "update":
                changed = copy.deepcopy(configuration_graph)
                changed["agents"][3]["name"] = "New name"
                await repo.writer.read_active()
                initial = await repo.writer.publish(changed, if_match=initial[1], actor_id="other")
            view = await repo.load(scope)
            view = replace(view, version=repo.review_version(view, int(env.clock())))

        async def commit():
            if action == "publish":
                return await repo.publish(view, operation(env), recheck=lambda _: None)
            if action == "update":
                graph, _ = reconcile(view.base, view.graph, view.live[0], {})
                updated = replace(view, base=view.live[0], base_etag=view.live[1])
                return await repo.commit(updated, graph, operation(env), "draft.update")
            return await repo.commit(view, edit(view), operation(env), "draft.save")

        number = initial[0]["revisionNumber"]
        task = asyncio.create_task(apply_default_prompts(writer, audit))
        await asyncio.wait_for(observed.wait(), 2)
        if maintenance_first:
            proceed.set()
            assert await task == number + 1
            before = copy.deepcopy(writer.container.items)
            with pytest.raises(DraftConflict):
                await commit()
            assert writer.container.items == before
            reloaded = await repo.load(scope)
            assert reloaded.stamps == view.stamps and reloaded.live[1] != view.live[1]
        else:
            await commit()
            proceed.set()
            with pytest.raises(RuntimeError, match="configuration_conflict"):
                await task
            assert not records.records
            if action == "publish":
                number += 1
                assert not (await repo.load(scope)).stamps
            else:
                assert await writer.read_active() == initial
            assert await apply_default_prompts(writer, audit) == number + 1
            saved = await repo.load(scope)
            if action != "publish":
                assert saved.graph == edit(replace(view, graph=graph_document(initial[0])))
                assert saved.base == initial[0]
        assert len(records.records) == 1
        assert await apply_default_prompts(writer, audit) is None

    asyncio.run(scenario())


@pytest.mark.parametrize("kind", ["local", "cosmos-double"])
def test_apply_default_prompts_publishes_once_and_changes_only_protected_prompts(
    validator, configuration_graph, kind
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import (
        CosmosConfigurationRepository,
        LocalConfigurationRepository,
        graph_document,
        verified_revision,
    )
    from management_app.services.apply_default_prompts import (
        ACTOR,
        DEFAULTS,
        apply_default_prompts,
    )
    from management_app.services.audit import AuditService
    from tests.integration.test_configuration_persistence import ContainerDouble

    store = (
        LocalConfigurationRepository(validator=validator)
        if kind == "local"
        else CosmosConfigurationRepository(container=ContainerDouble(), validator=validator)
    )
    records = LocalAuditRepository()
    audit = AuditService(repository=records)
    graph = copy.deepcopy(configuration_graph)
    for agent in graph["agents"]:
        if agent["role"] in DEFAULTS:
            agent["prompt"] = "Synthetic edited " + agent["role"] + " prompt"

    async def scenario():
        initial, _etag = await store.initialize(graph, actor_id="manager-one")
        number = await apply_default_prompts(store, audit)
        assert number == initial["revisionNumber"] + 1
        published, etag = await store.read_active()
        assert published["revisionNumber"] == number and published["createdBy"] == ACTOR
        before, after = graph_document(initial), graph_document(published)
        for agent in after["agents"]:
            if agent["role"] in DEFAULTS:
                assert agent["prompt"] == DEFAULTS[agent["role"]]
                agent["prompt"] = next(
                    item["prompt"]
                    for item in before["agents"]
                    if item["agentId"] == agent["agentId"]
                )
        # Every other field, and the stored shape, is unchanged.
        assert after == before
        assert set(published) == set(initial)
        # The published revision verifies, and its verified form verifies again.
        assert verified_revision(verified_revision(published)) == verified_revision(published)
        assert [record["actor_ref"] for record in records.records.values()] == [ACTOR]
        assert await apply_default_prompts(store, audit) is None
        assert await store.read_active() == (published, etag)
        assert len(records.records) == 1

    asyncio.run(scenario())


def test_apply_default_prompts_refuses_an_uninitialized_store(validator):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.services.apply_default_prompts import apply_default_prompts
    from management_app.services.audit import AuditService

    store = LocalConfigurationRepository(validator=validator)
    audit = AuditService(repository=LocalAuditRepository())
    with pytest.raises(RuntimeError, match="configuration_not_initialized"):
        asyncio.run(apply_default_prompts(store, audit))


def test_the_command_refuses_a_required_condition_before_it_opens_the_store(monkeypatch, capsys):
    from unittest.mock import Mock

    from management_app.services.apply_default_prompts import main
    from tests.unit.test_live_settings import (
        APPROVER,
        EVALUATION,
        GATE,
        INT_SHELL,
        REQUIRED,
        complete,
        load,
    )

    clients = Mock()
    monkeypatch.setattr("management_app.adapters.azure_clients.AzureClients", clients)
    for change, code in (
        (EVALUATION | GATE, "quality_gate_needs_drafts"),
        (APPROVER | REQUIRED, "approval_needs_drafts"),
    ):
        load(monkeypatch, complete() | INT_SHELL | change)
        with pytest.raises(SystemExit, match="1"):
            main()
        assert capsys.readouterr().err == f"{code}\n"
    clients.assert_not_called()
