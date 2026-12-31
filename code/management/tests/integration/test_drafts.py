"""Disposable local and transactional double: no Azure resources or real owner data."""

import asyncio
import copy
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from azure.cosmos.exceptions import CosmosBatchOperationError
from fastapi import FastAPI
from fastapi.testclient import TestClient

from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    MARKER,
    GuardedConfigurationRepository,
    SyntheticPartition,
)
from management_app.adapters.draft_repository import DraftConflict, DraftRepository
from management_app.security import DraftScope
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.release_approval import ApprovalPolicy
from tests.conftest import compose_drafts, live_partition
from tests.contract.test_drafts import command, draft_host, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.integration.test_configuration_persistence import stored_by_earlier_release
from tests.unit.test_security import ORIGIN
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


def reopen(access, validator, sink, lifetime=3600):
    env = access.authority
    writer = GuardedConfigurationRepository(env.container, validator)
    app = FastAPI()
    compose_drafts(
        app, access, DraftRepository(writer, env.clock, lifetime, 86400), sink, env.manual
    )
    return TestClient(app, base_url=ORIGIN)


@pytest.mark.parametrize("finish", ["discard", "publish"])
def test_restart_recovers_only_owner_receipts_without_touching_newer_work(
    draft_api, validator, monkeypatch, finish, caplog
):
    client, access, sink = draft_api
    env = access.authority
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    private = "synthetic unpublished prompt"
    graph = copy.deepcopy(view["graph"])
    graph["agents"][3]["prompt"] = private

    async def unavailable(**kwargs):
        raise RuntimeError(private)

    with monkeypatch.context() as patch:
        patch.setattr(sink, "create_item", unavailable)
        for edit_graph in (graph, view["graph"], graph):
            result = client.put(path, headers=auth, json=command(view, graph=edit_graph))
            assert result.headers["X-Audit-Status"] == "pending"
            view = result.json()
            assert len(view["changes"]) == (edit_graph is graph)
        if finish == "publish":
            review = client.get(path + "/review", headers=auth).json()
            result = publish(client, auth, review)
            assert result.json()["publishedRevision"] == 2
            assert publish(client, auth, review).status_code == 409
        else:
            discard = command(view, action="discard", target="all", confirm="all")
            result = client.put(path, headers=auth, json=discard)
        assert result.headers["X-Audit-Status"] == "pending"
        empty = client.get(path, headers=auth).json()
        assert not empty["changes"]
        newer = command(empty, conversationSettings={"voiceInstructions": "private voice"})
        saved = client.put(path, headers=auth, json=newer).json()
    assert not sink.documents and "draft.audit" in caplog.text

    def work():
        return {k: v for k, v in env.container.items.items() if not k.startswith("draft-command-")}

    before = copy.deepcopy(work())
    env.advance(timedelta(minutes=5))
    with reopen(access, validator, sink) as restarted:
        assert restarted.get(path, headers=headers(access, 1)).status_code == 200
        assert not sink.documents
        assert restarted.get(path, headers=headers(access)).json()["changes"] == saved["changes"]
        assert len(sink.documents) == 5
        actions = [row["action"] for row in sink.documents.values()]
        assert actions.count("draft.save") == 4
        assert ("configuration.publish" if finish == "publish" else "draft.discard") in actions
        assert {row["actor_ref"] for row in sink.documents.values()} == {env.owners[0].actor_id}
        assert {row["ttl"] for row in sink.documents.values()} == {86400 - 300 - 1}
        assert work() == before
        batches = len(env.container.batches)
        monkeypatch.setattr(sink, "create_item", unavailable)
        assert "X-Audit-Status" not in restarted.get(path, headers=auth).headers
        assert len(env.container.batches) == batches
        denied = restarted.put(path, headers=auth | {"X-CSRF-Token": "wrong"}, json=newer)
        assert denied.status_code == 403
    for sentinel in (private, "private voice", "voiceInstructions"):
        assert sentinel not in repr(sink.documents) + caplog.text + denied.text


def test_lost_commit_response_reconciles_by_operation_without_repeating_write(
    draft_api, monkeypatch
):
    client, access, sink = draft_api
    store = access.authority.container
    original = store.execute_item_batch
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    attempts = []

    async def lose_response(**kwargs):
        result = await original(**kwargs)
        if len(result) > 1:
            attempts.append(len(result))
            raise TimeoutError("lost after commit")
        return result

    monkeypatch.setattr(store, "execute_item_batch", lose_response)
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=save).status_code == 200
    review = client.get(path + "/review", headers=auth).json()
    result = publish(client, auth, review)
    assert result.json()["publishedRevision"] == 2
    assert result.headers["X-Audit-Status"] == "recorded"
    assert publish(client, auth, review).status_code == 409
    assert attempts == [4, 7] and len(sink.documents) == 2


@pytest.mark.parametrize(
    "fault",
    [
        None,
        *(
            pytest.param(fault, marks=pytest.mark.teardown_pending)
            for fault in ("audit", "receipt", "missing", "mismatch")
        ),
    ],
)
def test_lost_publish_response_after_another_writer_advances_live(
    draft_api, validator, monkeypatch, fault
):
    client, access, sink = draft_api
    store = access.authority.container
    writer = GuardedConfigurationRepository(store, validator)
    auth = headers(access)
    path = "/draft/v1"
    base = client.get(path, headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=save).status_code == 200
    review = client.get(path + "/review", headers=auth).json()
    original = store.execute_item_batch
    attempts = []

    async def advance_then_lose_response(**kwargs):
        result = await original(**kwargs)
        if len(result) != 7:
            return result
        revision, tag = await writer.read_active()
        attempts.append(revision["id"])
        newer = base["graph"] | {"conversationSettings": {"idleTimeoutSeconds": 60}}
        await writer.publish(newer, if_match=tag, actor_id="other")
        if fault == "receipt":
            receipt = store.items[COMMAND_PREFIX + review["operation"]]["receipt"]
            receipt["revision_id"] = base["base"]
        elif fault == "missing":
            del store.items[revision["id"]]
        elif fault == "mismatch":
            store.items[revision["id"]]["createdBy"] = "other"
        raise TimeoutError("lost after commit")

    sink.offline = fault == "audit"
    monkeypatch.setattr(store, "execute_item_batch", advance_then_lose_response)
    result = publish(client, auth, review, note="Synthetic note")
    (committed,) = attempts
    if fault != "missing":
        assert store.items[committed]["publication"]["releaseNote"] == "Synthetic note"
    active, _ = asyncio.run(writer.read_active())
    assert active["revisionNumber"] == 3
    assert active["conversationSettings"]["idleTimeoutSeconds"] == 60
    assert not any(key.startswith("draft-v1-") for key in store.items)
    if fault in ("receipt", "missing", "mismatch"):
        assert result.status_code in (409, 503)
        assert "publishedRevision" not in result.json() and len(sink.documents) == 1
        return
    assert result.status_code == 200
    assert result.json() == {"publishedRevision": 2}
    assert "ETag" not in result.headers
    assert result.headers["X-Audit-Status"] == ("pending" if fault else "recorded")
    assert publish(client, auth, review).status_code == 409
    assert len(sink.documents) == (1 if fault else 2)
    if not fault:
        assert sink.documents["audit-" + committed]["revision_id"] == committed


@pytest.mark.parametrize("revoked", [False, True])
def test_lost_publish_reply_reauthorizes_without_the_expired_review_window(
    draft_api, monkeypatch, revoked
):
    client, access, sink = draft_api
    env = access.authority
    store = env.container
    auth = headers(access)
    path = "/draft/v1"
    base = client.get(path, headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=save).status_code == 200
    review = client.get(path + "/review", headers=auth).json()
    env.advance(timedelta(seconds=600))
    auth = headers(access)
    original = store.execute_item_batch
    committed = []

    async def expire_then_lose_response(**kwargs):
        result = await original(**kwargs)
        if len(result) != 7:
            return result
        env.advance(timedelta(seconds=301))
        if revoked:
            env.revoke(env.owners[0])
        committed.append(copy.deepcopy(store.items))
        raise TimeoutError("lost after commit")

    monkeypatch.setattr(store, "execute_item_batch", expire_then_lose_response)
    documents = copy.deepcopy(sink.documents)
    result = publish(client, auth, review)
    (snapshot,) = committed
    if revoked:
        assert result.status_code in (401, 403) and "publishedRevision" not in result.text
        assert store.items == snapshot and sink.documents == documents
        return
    assert result.status_code == 200 and result.json() == {"publishedRevision": 2}
    assert result.headers["X-Audit-Status"] == "recorded"
    assert not any(key.startswith("draft-v1-") for key in store.items)


def test_slow_acknowledgement_does_not_turn_a_commit_into_a_failed_save(draft_api, monkeypatch):
    from management_app.services import drafts

    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})

    async def stall(*args):
        await asyncio.Event().wait()

    with monkeypatch.context() as patch:
        patch.setattr(drafts, "DELIVERY_SECONDS", 0.1)
        patch.setattr(DraftRepository, "acknowledge", stall)
        response = client.put(path, headers=auth, json=save)
        assert response.status_code == 200 and response.headers["X-Audit-Status"] == "pending"
    recovered = client.get(path, headers=auth)
    assert recovered.json()["changes"] == response.json()["changes"]
    assert "X-Audit-Status" not in recovered.headers and len(sink.documents) == 1


def test_recovery_batch_is_bounded_and_drains_on_later_loads(draft_api, monkeypatch, caplog):
    from management_app.services.drafts import RECOVERY_LIMIT

    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()

    async def offline(**kwargs):
        raise RuntimeError

    with monkeypatch.context() as patch:
        patch.setattr(sink, "create_item", offline)
        for n in range(RECOVERY_LIMIT + 1):
            save = command(view, conversationSettings={"idleTimeoutSeconds": 45 + n % 2})
            view = client.put(path, headers=auth, json=save).json()
    caplog.clear()
    original = sink.create_item
    failures = set()

    async def block_first_batch(**kwargs):
        operation = kwargs["body"]["operation_id"]
        if len(failures) < RECOVERY_LIMIT or operation in failures:
            failures.add(operation)
            raise RuntimeError
        return await original(**kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(sink, "create_item", block_first_batch)
        assert client.get(path, headers=auth).headers["X-Audit-Status"] == "pending"
        assert len(failures) == RECOVERY_LIMIT and not sink.documents
        assert "backlog" in caplog.text
        assert client.get(path, headers=auth).headers["X-Audit-Status"] == "pending"
        assert len(sink.documents) == 1
    assert "X-Audit-Status" not in client.get(path, headers=auth).headers
    assert len(sink.documents) == RECOVERY_LIMIT + 1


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
    assert result.status_code in (401, 403) and not sink.documents
    assert len(env.container.batches) == 1


def test_authorized_read_delivers_pending_receipts_before_expired_draft_cleanup(
    draft_api, validator, monkeypatch
):
    _, access, sink = draft_api
    env = access.authority
    path = "/draft/v1"

    async def unavailable(**kwargs):
        raise RuntimeError

    with reopen(access, validator, sink, lifetime=600) as client:
        auth = headers(access)
        view = client.get(path, headers=auth).json()
        with monkeypatch.context() as patch:
            patch.setattr(sink, "create_item", unavailable)
            save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
            result = client.put(path, headers=auth, json=save)
        assert result.headers["X-Audit-Status"] == "pending" and not sink.documents
        env.advance(timedelta(seconds=601))
        auth = headers(access)
        assert client.get(path, headers=auth).status_code in (200, 409)
        assert [row["action"] for row in sink.documents.values()] == ["draft.save"]
        assert not any(key.startswith("draft-v1-") for key in env.container.items)
        assert not client.get(path, headers=auth).json()["changes"]


def test_discarding_an_added_agent_removes_only_its_layout_position(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    graph = copy.deepcopy(view["graph"])
    graph["agents"].append({**graph["agents"][3], "agentId": "agent-added", "name": "Added"})
    graph["agents"][4]["prompt"] = "Unrelated owner change"
    graph["layout"]["agentsByCommunity"] = {
        "community-alpha": [
            {"nodeId": "agent-alpha", "x": 10, "y": 20},
            {"nodeId": "agent-added", "x": 240, "y": 0},
        ]
    }
    saved = client.put(path, headers=auth, json=command(view, graph=graph))
    assert saved.status_code == 200
    key = "Agent:agents:agent-added"
    discard = command(saved.json(), action="discard", target=key, confirm=key)
    result = client.put(path, headers=auth, json=discard)
    assert result.status_code == 200
    restored = result.json()
    assert [change["key"] for change in restored["changes"]] == ["Agent:agents:agent-beta"]
    assert "agent-added" not in [agent["agentId"] for agent in restored["graph"]["agents"]]
    assert restored["graph"]["layout"]["agentsByCommunity"] == {
        "community-alpha": [{"nodeId": "agent-alpha", "x": 10, "y": 20}]
    }


def test_views_issued_before_utc_midnight_conflict_and_reload(draft_api):
    client, access, sink = draft_api
    env = access.authority
    env.owners = tuple(
        replace(owner, expires_at=owner.expires_at + 2 * 86400) for owner in env.owners
    )
    path = "/draft/v1"
    env.advance(timedelta(hours=23, minutes=55))
    auth = headers(access)
    view = client.get(path, headers=auth).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    saved = client.put(path, headers=auth, json=save).json()
    review = client.get(path + "/review", headers=auth).json()
    env.advance(timedelta(minutes=6))
    before, documents = copy.deepcopy(env.container.items), copy.deepcopy(sink.documents)
    again = command(saved, conversationSettings={"idleTimeoutSeconds": 50})
    for result in (client.put(path, headers=auth, json=again), publish(client, auth, review)):
        assert result.status_code == 409
    assert env.container.items == before and sink.documents == documents
    reloaded = client.get(path, headers=auth).json()
    assert reloaded["operation"].startswith(f"{env.now.date()}-")
    fresh = command(reloaded, conversationSettings={"idleTimeoutSeconds": 50})
    assert client.put(path, headers=auth, json=fresh).status_code == 200
    receipts = sorted(row["timestamp"][:10] for row in sink.documents.values())
    assert receipts == ["2030-01-01", "2030-01-02"]


@pytest.mark.parametrize("expired", [False, True])
def test_fresh_regrant_after_revocation(draft_api, validator, expired):
    _, access, sink = draft_api
    env = access.authority
    owner = env.owners[0]
    path = "/draft/v1"
    with reopen(access, validator, sink, lifetime=600) as client:
        old = headers(access)
        view = client.get(path, headers=old).json()
        save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
        saved = client.put(path, headers=old, json=save).json()
        live = client.get(path, headers=old).json()["liveEtag"]
        env.revoke(owner)
        assert client.get(path, headers=old).status_code in (401, 403)
        assert any(key.startswith("draft-v1-") for key in env.container.items)
        if expired:
            env.advance(timedelta(seconds=601))
        env.grants.add((owner.tenant_id, owner.actor_id))
        fresh = headers(access)
        first = client.get(path, headers=fresh)
        assert client.get(path, headers=old).status_code in (401, 403)
        if expired:
            assert first.status_code in (200, 409)
            empty = client.get(path, headers=fresh).json()
            assert not empty["changes"] and empty["liveEtag"] == live
            assert "conversationSettings" not in empty["graph"]
            assert not any(key.startswith("draft-v1-") for key in env.container.items)
        else:
            assert first.status_code == 200
            assert first.json()["changes"] == saved["changes"]
            assert first.json()["graph"] == saved["graph"]


def test_user_reads_do_no_cross_owner_work_and_keep_their_shape(draft_api, monkeypatch, caplog):
    """Regression 12: another owner's pending receipt never changes or burdens a user's read."""
    client, access, sink = draft_api
    env = access.authority
    path = "/draft/v1"
    private = "synthetic other owner prompt"
    before = client.get(path, headers=headers(access, 1))
    view = client.get(path, headers=headers(access)).json()
    graph = copy.deepcopy(view["graph"])
    graph["agents"][3]["prompt"] = private
    sink.offline = True
    saved = client.put(path, headers=headers(access), json=command(view, graph=graph))
    assert saved.headers["X-Audit-Status"] == "pending"
    sink.offline = False
    reads = []
    original = env.container.read_item

    async def read_item(**kwargs):
        reads.append(kwargs["item"])
        return await original(**kwargs)

    batches = len(getattr(env.container, "batches", []))
    with monkeypatch.context() as patch:
        patch.setattr(env.container, "read_item", read_item)
        after = client.get(path, headers=headers(access, 1))
    assert after.status_code == before.status_code == 200
    assert not sink.documents and not any(key.startswith("draft-command-") for key in reads)
    assert len(getattr(env.container, "batches", [])) == batches
    assert "X-Audit-Status" not in after.headers
    assert before.json().keys() == after.json().keys()
    assert {k: v for k, v in after.json().items() if k != "operation"} == {
        k: v for k, v in before.json().items() if k != "operation"
    }
    owners = [owner.actor_id for owner in env.owners]
    for sentinel in (private, saved.json()["operation"], *owners):
        assert sentinel not in caplog.text


STORE_MEMORY_ONLY = pytest.mark.parametrize("draft_store", ["local", "double"], indirect=True)


@pytest.fixture(params=["local", "double", "container"])
def draft_store(request, validator, draft_environments, draft_access):
    from management_app.adapters.audit_repository import DisposableAuditSink
    from tests.contract.test_drafts import (
        OfflineSwitch,
        TeardownHarness,
        expects_pending,
        hosted,
    )
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    env = draft_environments[0]
    if request.param == "container":
        env.container = live_partition(env)
    container = (
        SyntheticPartition(clock=env.clock, binding=env.binding)
        if request.param == "local"
        else env.container
    )
    writer = GuardedConfigurationRepository(container, validator)
    owner = env.owners[0]
    scope = DraftScope(env.environment_ref, owner.tenant_id, owner.actor_id, "session")
    repo = DraftRepository(writer, env.clock, 3600, 86400)

    class StoreSink(AuditContainerDouble, DisposableAuditSink, OfflineSwitch):
        async def create_item(self, *, body, retry_write):
            self.check_offline()
            return await super().create_item(body=body, retry_write=retry_write)

    sink = StoreSink()
    sink.binding = env.binding

    def dispose():
        container.items.clear()
        container.pending_receipts.clear()
        sink.documents.clear()

    drafts = compose_drafts(FastAPI(), draft_access, repo, sink, env.manual)
    harness = TeardownHarness(
        drafts.recovery, env.manual, dispose, expect_pending=expects_pending(request)
    )
    yield hosted((repo, scope, env), harness)
    harness.finalize()


def operation(env):
    return f"{env.now.date()}-{uuid4().hex}"


def test_review_requires_complete_fresh_choices_and_preserves_live(draft_api, validator, caplog):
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
    assert {record["action"] for record in sink.documents.values()} == {
        "draft.save",
        "draft.update",
    }
    assert "idleTimeoutSeconds" not in caplog.text + repr(sink.documents)


def test_update_and_reload_keep_owner_edit_time_across_live_rename(draft_api, validator):
    client, access, _ = draft_api
    env = access.authority
    writer = GuardedConfigurationRepository(env.container, validator)
    auth = headers(access)
    path = "/draft/v1"
    live = client.get(path, headers=auth).json()
    mine = copy.deepcopy(live["graph"])
    mine["agents"][3]["prompt"] = "personal"
    saved = client.put(path, headers=auth, json=command(live, graph=mine)).json()
    (first,) = saved["changes"]
    env.advance(timedelta(minutes=1))

    async def rename():
        _, tag = await writer.read_active()
        live["graph"]["agents"][3]["name"] = "Published name"
        assert await writer.publish(live["graph"], if_match=tag, actor_id="other")

    asyncio.run(rename())
    review = client.get(path + "/review", headers=auth).json()
    update = command(review, action="update", choices={})
    updated = client.put(path, headers=auth, json=update).json()
    env.advance(timedelta(minutes=1))
    reloaded = client.get(path, headers=auth).json()
    for view in (updated, reloaded):
        (change,) = view["changes"]
        assert change["key"] == first["key"] and change["edited_at"] == first["edited_at"]
        assert change["before"]["name"] == change["after"]["name"] == "Published name"
        assert change["after"]["prompt"] == "personal"

    graph = reloaded["graph"]
    graph["agents"][3]["prompt"] = "another edit"
    edited = client.put(path, headers=auth, json=command(reloaded, graph=graph)).json()
    assert edited["changes"][0]["edited_at"] == env.now.isoformat()
    reverted = command(edited, graph=live["graph"])
    assert not client.put(path, headers=auth, json=reverted).json()["changes"]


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


def test_update_drops_the_position_of_an_agent_the_draft_deleted(draft_api, validator, graph_v2):
    client, access, _ = draft_api
    auth = headers(access)
    path = "/draft/v1"
    writer = GuardedConfigurationRepository(access.authority.container, validator)

    async def publish_live(graph):
        _, etag = await writer.read_active()
        published, _ = await writer.publish(graph, if_match=etag, actor_id="manager")
        # Only a revision from before positions moved to the browser still carries them.
        stored_by_earlier_release(writer.container, published["id"], layout=graph["layout"])

    asyncio.run(publish_live(graph_v2))
    base = client.get(path, headers=auth).json()
    mine = copy.deepcopy(base["graph"])
    rows = mine["layout"]["agentsByCommunity"]
    entries = {community["entryAgentId"] for community in mine["communities"]}
    victim = next(
        row["nodeId"]
        for positions in rows.values()
        for row in positions
        if row["nodeId"] not in entries
    )
    mine["agents"] = [agent for agent in mine["agents"] if agent["agentId"] != victim]
    mine["relationships"] = [
        edge
        for edge in mine["relationships"]
        if victim not in {edge.get("sourceAgentId"), edge.get("targetAgentId")}
    ]
    for community, positions in rows.items():
        rows[community] = [row for row in positions if row["nodeId"] != victim]
    assert client.put(path, headers=auth, json=command(base, graph=mine)).status_code == 200
    live = copy.deepcopy(base["graph"]) | {"conversationSettings": {"idleTimeoutSeconds": 60}}
    asyncio.run(publish_live(live))
    review = client.get(path + "/review", headers=auth).json()
    assert review["updateRequired"] and not review["conflicts"]
    response = client.put(path, headers=auth, json=command(review, action="update", choices={}))
    assert response.status_code == 200
    updated = response.json()["graph"]
    assert updated["conversationSettings"] == {"idleTimeoutSeconds": 60}
    assert victim not in {agent["agentId"] for agent in updated["agents"]}
    assert updated["layout"]["agentsByCommunity"] == rows
    assert updated["layout"]["communities"] == live["layout"]["communities"]


def test_update_keeps_the_saved_position_of_an_agent_the_draft_added(
    draft_api, validator, graph_v2
):
    client, access, _ = draft_api
    auth = headers(access)
    path = "/draft/v1"
    writer = GuardedConfigurationRepository(access.authority.container, validator)

    async def publish_live(graph):
        _, etag = await writer.read_active()
        published, _ = await writer.publish(graph, if_match=etag, actor_id="manager")
        stored_by_earlier_release(writer.container, published["id"], layout=graph["layout"])

    asyncio.run(publish_live(graph_v2))
    base = client.get(path, headers=auth).json()
    mine = copy.deepcopy(base["graph"])
    peer = next(agent for agent in mine["agents"] if agent["agentId"] == "agent-alpha-peer")
    mine["agents"].append(peer | {"agentId": "agent-added", "name": "Added"})
    position = {"nodeId": "agent-added", "x": 480, "y": 120}
    mine["layout"]["agentsByCommunity"]["community-alpha"].append(position)
    assert client.put(path, headers=auth, json=command(base, graph=mine)).status_code == 200
    live = copy.deepcopy(base["graph"]) | {"conversationSettings": {"idleTimeoutSeconds": 60}}
    live["layout"]["agentsByCommunity"]["community-alpha"][0].update(x=900, y=900)
    asyncio.run(publish_live(live))
    review = client.get(path + "/review", headers=auth).json()
    assert review["updateRequired"] and not review["conflicts"]
    response = client.put(path, headers=auth, json=command(review, action="update", choices={}))
    assert response.status_code == 200
    updated = response.json()["graph"]
    assert updated["conversationSettings"] == {"idleTimeoutSeconds": 60}
    assert updated["layout"]["agentsByCommunity"] == {
        "community-alpha": [*live["layout"]["agentsByCommunity"]["community-alpha"], position]
    }
    assert updated["layout"]["communities"] == live["layout"]["communities"]
    assert [change["kind"] for change in response.json()["changes"]] == ["Agent"]


@pytest.mark.teardown_pending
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
        assert not await repo.overlaps(owner)
        peer = await repo.load(replace(scope, actor_id=env.owners[1].actor_id))
        await repo.commit(peer, edit(peer), operation(env), "draft.save")
        assert await repo.overlaps(owner) == list(owner.stamps)
        env.advance(timedelta(hours=1))
        assert not await repo.overlaps(owner)

    asyncio.run(scenario())


def edit(view):
    graph = copy.deepcopy(view.graph)
    graph["agents"][0]["prompt"] += " edited"
    return graph


@STORE_MEMORY_ONLY
def test_owner_recovery_stays_scoped_while_the_index_records_deadlines(
    draft_store, configuration_graph
):
    repo, scope, env = draft_store
    container = repo.writer.container
    peer = replace(scope, actor_id=env.owners[1].actor_id)

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        mine = []
        for _ in range(3):
            view = await repo.load(scope)
            mine.append(operation(env))
            await repo.commit(view, edit(view), mine[-1], "draft.save")
        view = await repo.load(peer)
        theirs = operation(env)
        await repo.commit(view, edit(view), theirs, "draft.save")
        assert await repo.pending(scope, 2) == (mine[:2], True)
        assert await repo.pending(scope, 8) == ([mine[1], mine[2], mine[0]], False)
        assert await repo.pending(peer, 8) == ([theirs], False)
        assert await container.pending_count() == 4
        env.advance(timedelta(seconds=repo.audit_seconds))
        assert await container.pending_count() == 0
        assert await repo.pending(scope, 8) == await repo.pending(peer, 8) == ([], False)

    asyncio.run(scenario())


@STORE_MEMORY_ONLY
def test_owner_reads_skip_expired_receipts_without_a_prior_write_or_host_count(
    draft_store, configuration_graph
):
    repo, scope, env = draft_store
    container = repo.writer.container

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        view = await repo.load(scope)
        expired = operation(env)
        await repo.commit(view, edit(view), expired, "draft.save")
        env.advance(timedelta(seconds=repo.lifetime + 1))
        with pytest.raises(DraftConflict):
            await repo.load(scope)
        view = await repo.load(scope)
        live = operation(env)
        await repo.commit(view, edit(view), live, "draft.save")
        env.advance(timedelta(seconds=repo.audit_seconds - repo.lifetime - 1))
        items, index = copy.deepcopy(container.items), copy.deepcopy(container.pending_receipts)
        assert await repo.pending(scope, 1) == ([live], False)
        env.advance(timedelta(seconds=repo.lifetime + 1))
        assert await repo.pending(scope, 8) == ([], False)
        assert container.items == items
        assert container.pending_receipts.keys() == index.keys()
        assert {key: set(rows) for key, rows in container.pending_receipts.items()} == {
            key: set(rows) for key, rows in index.items()
        }

    asyncio.run(scenario())


@pytest.mark.parametrize(("status", "expected"), [(404, 409), (409, 409), (412, 409), (500, 503)])
def test_expired_draft_cleanup_maps_only_a_conditional_conflict(
    draft_api, validator, monkeypatch, status, expected
):
    _, access, sink = draft_api
    env = access.authority
    path = "/draft/v1"

    async def refused(**kwargs):
        assert [operation[0] for operation in kwargs["batch_operations"]] == ["delete"]
        raise CosmosBatchOperationError(
            error_index=0, headers={}, status_code=status, message="synthetic-private-detail"
        )

    with reopen(access, validator, sink, lifetime=600) as client:
        auth = headers(access)
        view = client.get(path, headers=auth).json()
        save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
        assert client.put(path, headers=auth, json=save).status_code == 200
        env.advance(timedelta(seconds=600))
        with monkeypatch.context() as patch:
            patch.setattr(env.container, "execute_item_batch", refused)
            result = client.get(path, headers=auth)
        assert result.status_code == expected
        assert "synthetic-private-detail" not in result.text


@pytest.mark.parametrize("action", ["draft.save", "draft.discard", "draft.publish"])
@pytest.mark.parametrize("gone", ["draft-v1-", "draft-owner-v1-"])
def test_mutation_after_storage_removed_a_draft_record_is_a_conflict(
    draft_store, configuration_graph, action, gone
):
    repo, scope, env = draft_store
    container = repo.writer.container

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        view = await repo.load(scope)
        unchanged = view.graph
        await repo.commit(view, edit(view), operation(env), "draft.save")
        view = await repo.load(scope)
        (key,) = [key for key in container.items if key.startswith(gone)]
        del container.items[key]
        before = copy.deepcopy(container.items)
        with pytest.raises(DraftConflict):
            if action == "draft.publish":
                reviewed = replace(view, version=repo.review_version(view, int(env.clock())))
                await repo.publish(reviewed, operation(env), recheck=lambda scope: None)
            else:
                graph = edit(view) if action == "draft.save" else unchanged
                await repo.commit(view, graph, operation(env), action)
        assert container.items == before

    asyncio.run(scenario())


def test_two_tabs_reading_an_expired_draft_both_get_a_conflict(
    draft_store, configuration_graph, monkeypatch
):
    repo, scope, env = draft_store
    container = repo.writer.container
    original = container.read_item

    async def yielding(**kwargs):
        item = await original(**kwargs)
        await asyncio.sleep(0)
        return item

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        view = await repo.load(scope)
        await repo.commit(view, edit(view), operation(env), "draft.save")
        env.advance(timedelta(seconds=repo.lifetime))
        monkeypatch.setattr(container, "read_item", yielding)
        results = await asyncio.gather(repo.load(scope), repo.load(scope), return_exceptions=True)
        assert [type(result) for result in results] == [DraftConflict, DraftConflict]
        assert not (await repo.load(scope)).stamps

    asyncio.run(scenario())


@STORE_MEMORY_ONLY
def test_store_deletes_drafts_stamps_and_receipts_at_their_deadlines_without_an_owner_read(
    draft_store, configuration_graph, monkeypatch
):
    repo, scope, env = draft_store
    container = repo.writer.container
    peer = replace(scope, actor_id=env.owners[1].actor_id)

    def stored(prefix):
        return {key for key in container.items if key.startswith(prefix)}

    async def scenario():
        live = await repo.writer.initialize(configuration_graph, actor_id="manager")
        operations = [operation(env), operation(env)]
        view = await repo.load(scope)
        await repo.commit(view, edit(view), operations[0], "draft.save")
        env.advance(timedelta(seconds=10))
        view = await repo.load(peer)
        await repo.commit(view, edit(view), operations[1], "draft.save")
        # An acknowledgement and a later save keep each record's first deadline; the save renews
        # the draft.
        env.advance(timedelta(minutes=10))
        await repo.acknowledge(await repo.command(scope, operations[0]))
        view = await repo.load(scope)
        await repo.commit(view, edit(view), operation(env), "draft.save")
        first, second = (COMMAND_PREFIX + name for name in operations)

        async def refused(**kwargs):
            raise AssertionError("no read")

        monkeypatch.setattr(container, "read_item", refused)
        start = env.clock() - 610
        assert len(stored("draft-v1-")) == 2
        for elapsed, drafts, receipts in (
            (repo.lifetime - 1, 2, {first, second}),
            (repo.lifetime + 10, 1, {first, second}),
            (repo.lifetime + 610, 0, {first, second}),
            (repo.audit_seconds - 1, 0, {first, second}),
            (repo.audit_seconds, 0, {second}),
            (repo.audit_seconds + 10, 0, set()),
        ):
            env.advance(timedelta(seconds=start + elapsed - env.clock()))
            await container.pending_snapshot()
            assert len(stored("draft-v1-")) == drafts
            assert stored(COMMAND_PREFIX) & {first, second} == receipts
        env.advance(timedelta(seconds=600))
        assert await container.pending_count() == 0
        assert not stored(COMMAND_PREFIX) and not container._deadlines
        assert live[0]["id"] in container.items and "active" in container.items

    asyncio.run(scenario())


def test_store_keeps_a_draft_until_its_exact_deadline_within_a_second(
    draft_store, configuration_graph
):
    repo, scope, env = draft_store
    container = repo.writer.container

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        env.advance(timedelta(milliseconds=750))
        created = env.clock()
        view = await repo.load(scope)
        await repo.commit(view, edit(view), operation(env), "draft.save")
        saved = (await repo.load(scope)).graph
        # Half a second early, in the same clock second as the deadline.
        env.advance(timedelta(seconds=created + repo.lifetime - 0.5 - env.clock()))
        await container.pending_snapshot()
        assert (await repo.load(scope)).graph == saved
        env.advance(timedelta(seconds=created + repo.lifetime - env.clock()))
        await container.pending_snapshot()
        if container.scans:
            assert not any(key.startswith("draft-v1-") for key in container.items)
        else:
            with pytest.raises(DraftConflict):
                await repo.load(scope)
        assert not (await repo.load(scope)).stamps

    asyncio.run(scenario())


def test_acknowledgement_crossing_a_store_second_keeps_its_deadline(
    draft_store, configuration_graph, monkeypatch
):
    repo, scope, env = draft_store
    container = repo.writer.container
    original = container.execute_item_batch
    landed = []

    async def slow(**kwargs):
        env.advance(timedelta(seconds=1))
        landed.append(int(env.clock()))
        return await original(**kwargs)

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        view = await repo.load(scope)
        done = operation(env)
        await repo.commit(view, edit(view), done, "draft.save")
        env.advance(timedelta(minutes=10, milliseconds=500))
        stored = await repo.command(scope, done)
        cutoff = int(stored.receipt.audit_deadline.timestamp())
        started = int(env.clock())
        monkeypatch.setattr(container, "execute_item_batch", slow)
        await repo.acknowledge(stored)
        item = container.items[COMMAND_PREFIX + done]
        assert item["acknowledged"] and landed == [started + 1]
        assert landed[0] + item["ttl"] == cutoff

    asyncio.run(scenario())


def test_owner_versions_survive_delete_and_only_changes_move_the_deadline(
    draft_store, configuration_graph
):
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
        changed = await repo.load(scope)
        assert changed.created == saved.created
        assert changed.expires == env.now + timedelta(hours=1) > later.expires
        assert await repo.writer.read_active() == live
        env.advance(timedelta(minutes=50))
        # Reading it is not a change of the content.
        opened = await repo.load(scope)
        assert opened.expires == changed.expires
        env.advance(timedelta(minutes=10))
        with pytest.raises(DraftConflict):
            await repo.load(scope)
        assert not (await repo.load(scope)).stamps

    asyncio.run(scenario())


def test_saving_the_same_content_keeps_the_original_deadline(draft_store, configuration_graph):
    repo, scope, env = draft_store
    repo.lifetime = 30 * 86400

    async def scenario():
        await repo.writer.initialize(configuration_graph, actor_id="manager")
        empty = await repo.load(scope)
        await repo.commit(empty, edit(empty), operation(env), "draft.save")
        deadline = env.now + timedelta(days=30)
        env.advance(timedelta(days=29))
        saved = await repo.load(scope)
        await repo.commit(saved, saved.graph, operation(env), "draft.save")
        container = repo.writer.container
        [stored] = [row for row in container.items.values() if row.get("kind") == "draft-v1"]
        assert stored["expires"] == deadline.isoformat()
        assert stored["ttl"] <= 86401
        env.advance(timedelta(days=1, microseconds=-500000))
        assert (await repo.load(scope)).expires == deadline
        env.advance(0.5)
        await container.pending_snapshot()
        if not container.scans:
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


OFFERED = {"marin": "English", "quartz": "English", "vesper": "Welsh"}
VOICE_CHOICES = [
    ({"voice": "vesper"}, {"voice": "gone"}, "voice"),
    (
        {"languageVoices": {"Welsh": "vesper"}},
        {"languageVoices": {"Welsh": "gone"}},
        "languageVoices.Welsh",
    ),
    ({"expectedLanguage": "Welsh"}, {"expectedLanguage": "German"}, "expectedLanguage"),
]


def offer(validator, voices):
    limits = voices and ConversationLimits(voices, 1024)
    validator.conversation_limits = lambda: limits


@pytest.mark.parametrize(
    "voices", [None, {"marin": "English"}], ids=["unknown list", "list that lost it"]
)
@pytest.mark.parametrize(
    ("chosen", "new", "field"), VOICE_CHOICES, ids=["voice", "own", "expected"]
)
def test_a_draft_keeps_a_choice_that_is_no_longer_offered_until_it_is_published(
    draft_access, configuration_graph, validator, chosen, new, field, voices
):
    approval = ApprovalPolicy(required=True, role="Configuration.Approver")
    app, _sink, harness = draft_host(
        draft_access, configuration_graph, validator, expect_pending=False, approval=approval
    )
    path, auth = "/draft/v1", headers(draft_access)
    refused = [(f"conversationSettings.{field}", "conversation_voice")]

    def named(issues):
        return [(issue["path"], issue["rule_id"]) for issue in issues]

    with TestClient(app, base_url=ORIGIN) as client:

        def save(settings):
            view = client.get(path, headers=auth).json()
            body = command(view, conversationSettings=settings)
            return client.put(path, headers=auth, json=body)

        def request():
            review = client.get(path + "/review", headers=auth).json()
            asked = client.put(path, headers=auth, json=command(review, action="request-review"))
            return named(review["blockers"]), asked

        offer(validator, OFFERED)
        assert save(chosen).status_code == 200
        offer(validator, voices)
        opened = client.get(path, headers=auth)
        assert opened.status_code == 200
        assert opened.json()["graph"]["conversationSettings"].items() >= chosen.items()

        assert save(chosen | {"idleTimeoutSeconds": 45}).status_code == 200
        other = save(new)
        assert other.status_code == 422 and "conversation_voice" in other.text

        blockers, asked = request()
        assert blockers == refused and asked.status_code == 422
        offer(validator, OFFERED)
        blockers, asked = request()
        assert blockers == [] and asked.status_code == 200
    harness.verify()


@pytest.mark.parametrize(
    "voices", [None, {"marin": "English"}], ids=["unknown list", "list that lost it"]
)
@pytest.mark.parametrize(
    ("chosen", "field"),
    [(chosen, field) for chosen, _new, field in VOICE_CHOICES],
    ids=["voice", "own", "expected"],
)
def test_the_publish_command_refuses_a_choice_that_only_the_draft_has(
    draft_api, validator, chosen, field, voices
):
    client, access, _sink = draft_api
    path, auth = "/draft/v1", headers(access)
    offer(validator, OFFERED)
    view = client.get(path, headers=auth).json()
    body = command(view, conversationSettings=chosen)
    assert client.put(path, headers=auth, json=body).status_code == 200
    before = copy.deepcopy(access.authority.container.items["active"])

    offer(validator, voices)
    review = client.get(path + "/review", headers=auth).json()
    refused = publish(client, auth, review)
    assert refused.status_code == 422
    assert "conversation_voice" in refused.text and field in refused.text
    assert access.authority.container.items["active"] == before

    offer(validator, OFFERED)
    review = client.get(path + "/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200
