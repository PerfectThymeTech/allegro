"""Disposable local and transactional double: no Azure resources or real owner data."""

import asyncio
import copy
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from management_app.adapters.configuration_repository import (
    MARKER,
    GuardedConfigurationRepository,
    SyntheticPartition,
)
from management_app.adapters.draft_repository import DraftConflict, DraftRepository
from management_app.security import DraftScope
from tests.contract.test_drafts import command, headers
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


def test_two_editors_restore_discard_and_audit_only_accepted_work(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    empty = client.get(path, headers=auth).json()
    graph = copy.deepcopy(empty["graph"])
    graph.pop("conversationSettings", None)
    graph["agents"][3]["prompt"] = "Owner private prompt"
    first = command(empty, graph=graph)
    result = client.put(path, headers=auth, json=first)
    assert result.status_code == 200 and result.headers["cache-control"] == "private, no-store"
    assert client.put(path, headers=auth, json=first).status_code == 409
    second = command(result.json(), conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=second).status_code == 200
    assert client.get(path, headers=headers(access, 1)).json()["changes"] == []
    auth = headers(access)
    saved = client.get(path, headers=auth).json()
    assert saved["graph"]["agents"][3]["prompt"] == "Owner private prompt"
    assert saved["graph"]["conversationSettings"]["idleTimeoutSeconds"] == 45
    agent, setting = saved["changes"]
    assert agent["before"] != agent["after"] and agent["title"] in agent["label"]
    assert setting["kind"] == "Channel"
    discard = command(saved, action="discard", target=agent["key"], confirm=agent["key"])
    for extra in ({"confirm": "all"}, {"target": "other", "confirm": "other"}):
        assert client.put(path, headers=auth, json=discard | extra).status_code == 422
    one = client.put(path, headers=auth, json=discard).json()
    assert one["changes"] == [setting]
    assert one["graph"]["agents"] == empty["graph"]["agents"]
    clear = command(one, action="discard", target="all", confirm="all")
    cleared = client.put(path, headers=auth, json=clear).json()
    assert cleared["graph"] == empty["graph"] and not cleared["changes"]
    assert cleared["liveEtag"] == empty["liveEtag"]
    assert len(sink.documents) == 4 and "Owner private prompt" not in repr(sink.documents)


@pytest.mark.parametrize("method", ["GET", "PUT"])
def test_revocation_before_commit_or_before_return(draft_api, monkeypatch, method):
    client, access, sink = draft_api
    auth = headers(access)
    view = client.get("/draft/v1", headers=auth).json()
    env = access.authority
    original = env.container.read_item

    async def revoke_on_read(**kwargs):
        env.revoke(env.owners[0])
        return await original(**kwargs)

    monkeypatch.setattr(env.container, "read_item", revoke_on_read)
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    result = client.request(
        method, "/draft/v1", headers=auth, json=save if method == "PUT" else None
    )
    assert result.status_code == 403 and not sink.documents
    assert len(env.container.batches) == 1


@pytest.fixture(params=["local", "double"])
def draft_store(request, validator, draft_environments):
    env = draft_environments[0]
    container = env.container if request.param == "double" else SyntheticPartition()
    writer = GuardedConfigurationRepository(container, validator)
    owner = env.owners[0]
    scope = DraftScope(env.environment_ref, owner.tenant_id, owner.actor_id, "session")
    try:
        yield DraftRepository(writer, env.clock, 3600, 86400), scope, env
    finally:
        container.items.clear()


def operation(env):
    return f"{env.now.date()}-{uuid4().hex}"


def test_review_requires_complete_fresh_choices_and_preserves_live(draft_api, validator):
    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    writer = GuardedConfigurationRepository(access.authority.container, validator)
    base = client.get(path, headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    saved = client.put(path, headers=auth, json=save).json()
    graph = base["graph"] | {"conversationSettings": {"idleTimeoutSeconds": 60}}
    graph["agents"][3]["name"] = "Live"

    async def advance():
        _, etag = await writer.read_active()
        return await writer.publish(graph, if_match=etag, actor_id="manager")

    live = asyncio.run(advance())
    review = client.get(path + "/review", headers=auth).json()
    target = saved["changes"][0]["key"]
    assert review["conflicts"] == {target: {"mine": 45, "live": 60}}
    update = command(review, action="update", choices={target: "mine"})
    before = copy.deepcopy(writer.container.items)
    for bad in ({}, {target: "other"}, {target: "live", "extra": "mine"}):
        assert client.put(path, headers=auth, json=update | {"choices": bad}).status_code == 422
    for bad in ({"liveEtag": base["liveEtag"]}, {"version": saved["version"]}):
        assert client.put(path, headers=auth, json=update | bad).status_code == 409
    assert writer.container.items == before and len(sink.documents) == 1
    updated = client.put(path, headers=auth, json=update).json()
    assert not updated["updateRequired"] and updated["base"] == live[0]["id"]
    assert updated["graph"]["agents"][3]["name"] == "Live"
    assert updated["changes"][0]["after"] == 45
    assert asyncio.run(writer.read_active()) == live
    assert len(sink.documents) == 2


def test_update_cannot_leave_a_dangling_agent(draft_api, validator):
    client, access, _ = draft_api
    auth = headers(access)
    path = "/draft/v1"
    base = client.get(path, headers=auth).json()
    mine = copy.deepcopy(base["graph"])
    mine["agents"].append(mine["agents"][3] | {"agentId": "new-member", "name": "New"})
    assert client.put(path, headers=auth, json=command(base, graph=mine)).status_code == 200
    writer = GuardedConfigurationRepository(access.authority.container, validator)

    async def remove_community():
        _, etag = await writer.read_active()
        live = base["graph"]
        live["agents"].pop(3)
        live["communities"].pop(0)
        assert await writer.publish(live, if_match=etag, actor_id="manager")

    asyncio.run(remove_community())
    review = client.get(path + "/review", headers=auth).json()
    assert review["updateRequired"] and not review["conflicts"]
    before = copy.deepcopy(writer.container.items)
    update = command(review, action="update", choices={})
    assert client.put(path, headers=auth, json=update).status_code == 422
    assert writer.container.items == before


def test_overlap_is_scoped_and_never_includes_expired_keys(draft_store, configuration_graph):
    repo, scope, env = draft_store

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        for other in (
            scope,
            replace(scope, tenant_id="other"),
            replace(scope, environment_ref="x"),
        ):
            view = await repo.load(other)
            await repo.commit(view, edit(view), operation(env), "draft.save")
        owner = await repo.load(scope)
        assert not repo.overlaps(owner)
        peer = await repo.load(replace(scope, actor_id=env.owners[1].actor_id))
        await repo.commit(peer, edit(peer), operation(env), "draft.save")
        assert repo.overlaps(owner) == list(owner.stamps)
        env.advance(timedelta(hours=1))
        assert not repo.overlaps(owner)

    asyncio.run(scenario())


def edit(view):
    graph = copy.deepcopy(view.graph)
    graph["agents"][0]["prompt"] += " edited"
    return graph


def test_owner_versions_survive_delete_and_deadlines_do_not_slide(draft_store, configuration_graph):
    repo, scope, env = draft_store

    async def scenario():
        live = await repo.writer.initialize(configuration_graph, actor_id="manager")
        empty = await repo.load(scope)
        stale = await repo.load(scope)
        op = operation(env)
        receipt = await repo.commit(empty, edit(empty), op, "draft.save")
        assert receipt.actor_ref == scope.actor_id
        assert receipt.expected_version == empty.version
        assert "edited" not in receipt.model_dump_json()
        with pytest.raises(DraftConflict):
            await repo.commit(stale, edit(stale), operation(env), "draft.save")
        saved = await repo.load(replace(scope, session_digest="new-session"))
        assert saved.graph == edit(empty) and len(saved.stamps) == 1
        assert saved.version != empty.version and saved.created == env.now
        for other in (
            replace(scope, environment_ref="other"),
            replace(scope, tenant_id=str(uuid4())),
            replace(scope, actor_id=str(uuid4())),
        ):
            assert not (await repo.load(other)).stamps
        await repo.commit(saved, empty.graph, operation(env), "draft.discard")
        cleared = await repo.load(scope)
        assert not cleared.stamps and cleared.version != empty.version
        with pytest.raises(DraftConflict):
            await repo.commit(stale, edit(stale), operation(env), "draft.save")
        await repo.commit(cleared, edit(cleared), operation(env), "draft.save")
        env.advance(timedelta(minutes=50))
        later = await repo.load(scope)
        await repo.commit(later, edit(later), operation(env), "draft.save")
        assert (await repo.load(scope)).created == saved.created
        assert await repo.writer.read_active() == live
        env.advance(timedelta(minutes=10))
        with pytest.raises(DraftConflict):
            await repo.load(scope)
        assert not (await repo.load(scope)).stamps

    asyncio.run(scenario())


def test_expired_view_invalid_document_and_duplicate_receipt(draft_store, configuration_graph):
    repo, scope, env = draft_store

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        empty = await repo.load(scope)
        op = operation(env)
        env.advance(timedelta(minutes=16))
        with pytest.raises(DraftConflict):
            await repo.commit(empty, edit(empty), op, "draft.save")
        view = await repo.load(scope)
        await repo.commit(view, edit(view), op, "draft.save")
        saved = await repo.load(scope)
        before = copy.deepcopy(repo.writer.container.items)
        with pytest.raises(DraftConflict):
            await repo.commit(saved, edit(saved), op, "draft.save")
        assert repo.writer.container.items == before
        item = next(
            value
            for key, value in repo.writer.container.items.items()
            if key.startswith("draft-v1-")
        )
        for field, value in (
            ("owner", "other"),
            ("kind", "unknown"),
            ("stamps", {}),
            ("base_etag", '"wrong"'),
            ("base_id", "active"),
        ):
            original = item[field]
            item[field] = value
            with pytest.raises(RuntimeError, match="invalid_draft"):
                await repo.load(scope)
            item[field] = original

    asyncio.run(scenario())


def test_atomic_rollback_at_each_write_and_size_limits(draft_store, configuration_graph):
    repo, scope, env = draft_store
    container = repo.writer.container

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        empty = await repo.load(scope)
        before = copy.deepcopy(container.items)
        invalid = edit(empty)
        invalid["agents"][0]["prompt"] = "x" * 524288
        with pytest.raises(ValueError):
            await repo.commit(empty, invalid, operation(env), "draft.save")
        assert container.items == before
        if container is env.container:
            for index in range(4):
                container.fail_operation = index
                with pytest.raises(RuntimeError):
                    await repo.commit(empty, edit(empty), operation(env), "draft.save")
                assert container.items == before
            container.fail_operation = None
        await repo.commit(empty, edit(empty), operation(env), "draft.save")
        saved = await repo.load(scope)
        assert container.items[MARKER]["_etag"] != before[MARKER]["_etag"]
        assert container.items["active"] == before["active"]
        assert container.items["security-authority"] == before["security-authority"]
        if container is env.container:
            before = copy.deepcopy(container.items)
            container.fail_operation = 3
            with pytest.raises(RuntimeError):
                await repo.commit(saved, empty.graph, operation(env), "draft.discard")
            assert container.items == before

    asyncio.run(scenario())
