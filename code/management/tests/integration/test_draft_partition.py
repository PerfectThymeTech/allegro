"""What the real container does differently from the memory of the test host.

The container is a stand-in that answers exactly the queries of the partition. The shared draft
tests run on it too; here are only its queries, its expiry and its other readers.
"""

import asyncio
import contextlib
import copy
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from azure.core.exceptions import ServiceResponseError

from management_app.adapters import draft_partition
from management_app.adapters.audit_repository import LocalAuditRepository
from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    MARKER,
    PENDING_CAPACITY,
    CosmosConfigurationRepository,
    DraftConflict,
    GuardedConfigurationRepository,
    RevisionDamaged,
    SyntheticPartition,
    graph_document,
)
from management_app.adapters.draft_partition import (
    DRAFTS_QUERY,
    ENDED_QUERY,
    OVERLAPS_QUERY,
    OWNER_WAITING_QUERY,
    RECEIPTS_QUERY,
    WAITING_QUERY,
)
from management_app.adapters.draft_repository import DraftRepository
from management_app.security import DraftScope
from management_app.services.apply_default_prompts import apply_default_prompts
from management_app.services.audit import AuditService
from tests.conftest import CosmosStandIn, live_partition
from tests.contract.test_draft_review import (
    LIST,
    PATH,
    discard,
    drafts,
    edited,
    host,
    principal_headers,
    read,
    save,
)
from tests.contract.test_drafts import draft_access, draft_api, publish
from tests.integration.test_draft_recovery import (
    acknowledged,
    fill,
    reasons,
    recovery_host,
    recovery_store,
)
from tests.integration.test_drafts import edit
from tests.unit.test_security import security, signing_key

__all__ = [
    "draft_access",
    "draft_api",
    "host",
    "recovery_host",
    "recovery_store",
    "security",
    "signing_key",
]

PROMPT = "Known text that only the draft has"
pytestmark = pytest.mark.usefixtures("security")
CONTAINER = pytest.mark.parametrize("draft_api", ["container"], indirect=True)


def copies_of(store, prefix, count, **changes):
    """Put `count` changed copies of the stored item with this prefix beside it."""
    [item] = [item for key, item in store.items.items() if key.startswith(prefix)]
    for number in range(count):
        digest = f"{number:064x}"
        fields = {name: value(number, item) for name, value in changes.items()}
        identifier = prefix + digest[: len(item["id"]) - len(prefix)]
        store.items[identifier] = copy.deepcopy(item) | fields | {"id": identifier}


def during_query(monkeypatch, store, query, event):
    """Let `event` happen when the store has answered this query."""
    original = store.query_items

    async def interrupted(**kwargs):
        rows = [row async for row in original(**kwargs)]
        if kwargs["query"] == query:
            event()
        for row in rows:
            yield row

    monkeypatch.setattr(store, "query_items", interrupted)


@CONTAINER
def test_each_query_stays_in_the_partition_has_a_limit_and_reads_only_what_it_needs(host, caplog):
    client, access, ada, ben = host
    store = access.authority.container
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    save(client, ben, graph=edited(client, ben, prompt=PROMPT + " too"))
    draft = next(row for row in drafts(client, ada) if row["mine"])
    assert read(client, ada, draft["id"])["state"] == "open"
    review = client.get(PATH + "/review", headers=ada).json()
    assert review["overlaps"] and not review["overlapUnavailable"]
    assert discard(client, ada).status_code == 200
    assert read(client, ada, draft["id"]) == {"state": "discarded"}
    asyncio.run(store.pending_snapshot())
    asked = {query: values["limit"] for query, values in store.queries}
    # The stand-in checks the partition key and the page size of each of them.
    assert asked == {
        DRAFTS_QUERY: 101,
        ENDED_QUERY: 1,
        OVERLAPS_QUERY: 101,
        RECEIPTS_QUERY: 1001,
        WAITING_QUERY: PENDING_CAPACITY + 1,
        OWNER_WAITING_QUERY: asked[OWNER_WAITING_QUERY],
    }
    fields = OVERLAPS_QUERY.split(" FROM ")[0]
    assert fields == "SELECT TOP @limit c.kind, c.namespace, c.owner, c.stamps, c.expires"
    assert PROMPT not in caplog.text


@CONTAINER
def test_the_101st_open_draft_makes_the_list_unavailable_but_no_save(host):
    client, access, ada, ben = host
    save(client, ben, graph=edited(client, ben, prompt=PROMPT))
    copies_of(
        access.authority.container,
        "draft-v1-",
        99,
        owner=lambda number, _: f"{number:064x}",
        draftId=lambda number, _: f"{number:032x}",
    )
    assert len(drafts(client, ada)) == 100
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    assert client.get(LIST, headers=ada).status_code == 503
    review = client.get(PATH + "/review", headers=ada).json()
    assert review["overlaps"] and not review["overlapUnavailable"]
    save(client, ada, conversationSettings={"idleTimeoutSeconds": 45})


@CONTAINER
def test_expired_items_do_not_use_the_open_draft_or_overlap_limit(host):
    client, access, ada, ben = host
    env = access.authority
    save(client, ben, graph=edited(client, ben, prompt=PROMPT))
    copies_of(
        env.container,
        "draft-v1-",
        101,
        owner=lambda number, _: f"{number:064x}",
        draftId=lambda number, _: f"{number:032x}",
        expires=lambda *_: env.now.isoformat(),
    )
    save(client, ada, graph=edited(client, ada, prompt=PROMPT + " too"))
    assert len(drafts(client, ada)) == 2
    review = client.get(PATH + "/review", headers=ada).json()
    assert review["overlaps"] and not review["overlapUnavailable"]


@CONTAINER
def test_a_history_beyond_its_limit_still_shows_how_the_draft_ended(host, monkeypatch):
    client, _, ada, _ = host
    monkeypatch.setattr(draft_partition, "RECEIPTS", 3)
    for timeout in (45, 46, 47, 48):
        save(client, ada, conversationSettings={"idleTimeoutSeconds": timeout})
    [draft] = drafts(client, ada)
    assert discard(client, ada).status_code == 200
    assert read(client, ada, draft["id"]) == {"state": "discarded"}


@CONTAINER
@pytest.mark.parametrize(("query", "until"), [(DRAFTS_QUERY, 3600), (ENDED_QUERY, 86400)])
def test_what_ends_during_a_query_is_not_used(host, monkeypatch, query, until):
    client, access, ada, _ = host
    env = access.authority
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    [draft] = drafts(client, ada)
    if query == ENDED_QUERY:
        assert discard(client, ada).status_code == 200
    env.advance(until - 1)
    auth = principal_headers(access, expires_at=int(env.clock()) + 3600)
    during_query(monkeypatch, env.container, query, lambda: env.advance(1))
    assert read(client, auth, draft["id"]) == {"state": "gone"}


@CONTAINER
def test_a_session_that_is_revoked_during_a_query_gets_no_draft(host, monkeypatch):
    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    sessions = access.identity.sessions
    during_query(
        monkeypatch,
        access.authority.container,
        DRAFTS_QUERY,
        lambda: sessions.revoke(ada["Cookie"].split("=", 1)[1]),
    )
    response = client.get(LIST, headers=ada)
    assert response.status_code == 401 and "drafts" not in response.json()


@CONTAINER
@pytest.mark.parametrize("fault", ["slow", "failed"])
def test_a_failed_overlap_query_leaves_out_only_the_hint(host, monkeypatch, caplog, fault):
    from azure.cosmos.exceptions import CosmosHttpResponseError

    client, access, ada, ben = host
    store = access.authority.container
    original = store.query_items

    async def faulty(**kwargs):
        if kwargs["query"] == OVERLAPS_QUERY:
            if fault == "failed":
                raise CosmosHttpResponseError(status_code=503, message=PROMPT)
            await asyncio.Event().wait()
        async for row in original(**kwargs):
            yield row

    monkeypatch.setattr(store, "query_items", faulty)
    monkeypatch.setattr(draft_partition, "OVERLAP_SECONDS", 0.01)
    save(client, ben, graph=edited(client, ben, prompt=PROMPT))
    save(client, ada, graph=edited(client, ada, prompt=PROMPT + " too"))
    assert OVERLAPS_QUERY not in [query for query, _ in store.queries]
    review = client.get(PATH + "/review", headers=ada).json()
    assert review["overlapUnavailable"] and not review["overlaps"] and not review["blockers"]
    assert publish(client, ada, review).status_code == 200
    assert PROMPT not in caplog.text


@pytest.mark.teardown_pending
@pytest.mark.parametrize("recovery_store", ["container"], indirect=True)
def test_a_damaged_receipt_does_not_hold_up_those_behind_the_first_pass(recovery_host):
    recovery, repo, env, scopes, sink = recovery_host
    items = repo.writer.container.items

    async def scenario():
        waiting = sorted(await fill(repo, scopes, env, PENDING_CAPACITY + 1))
        damaged = waiting[0]
        items[COMMAND_PREFIX + damaged]["receipt"]["audit_deadline"] = "not a time"
        assert await repo.writer.container.pending_count() == PENDING_CAPACITY + 1
        outcomes = [(await recovery.run_pass()).outcomes for _ in range(2)]
        assert "conflict" in outcomes[0] + outcomes[1]
        assert all(acknowledged(repo, operation) for operation in waiting[1:])
        assert not acknowledged(repo, damaged)

    asyncio.run(scenario())


async def elapse_query(env, seconds):
    loop = asyncio.get_running_loop()
    done = loop.create_future()
    loop.call_later(seconds, done.set_result, None)
    env.advance(seconds)
    await asyncio.shield(done)


@pytest.mark.parametrize("recovery_store", ["container"], indirect=True)
def test_recovery_reaches_the_earliest_deadline_beyond_the_first_id_page(
    recovery_host, monkeypatch
):
    recovery, repo, env, scopes, _ = recovery_host
    partition = repo.writer.container
    original = partition.query_items

    async def delayed(**kwargs):
        if kwargs["query"] in {WAITING_QUERY, draft_partition.URGENT_QUERY}:
            await elapse_query(env, 3)
        async for row in original(**kwargs):
            yield row

    async def scenario():
        view = await repo.load(scopes[0])
        first = f"{env.now.date()}-{'f' * 32}"
        receipt = await repo.commit(view, edit(view), first, "draft.save")
        env.advance(repo.audit_seconds - 12)
        later = await fill(repo, scopes, env, PENDING_CAPACITY)
        assert all(operation < first for operation in later)

        with monkeypatch.context() as patch:
            patch.setattr(asyncio.get_running_loop(), "time", env.clock)
            patch.setattr(partition, "query_items", delayed)
            result = await recovery.run_pass()
        assert result.outcomes == ("delivered",) * PENDING_CAPACITY
        assert env.now < receipt.audit_deadline
        assert acknowledged(repo, first)
        assert sum(acknowledged(repo, operation) for operation in later) == PENDING_CAPACITY - 1

        env.advance(recovery.parameters.interval)
        assert env.now > receipt.audit_deadline
        assert (await recovery.run_pass()).outcomes == ("delivered",)
        assert all(acknowledged(repo, operation) for operation in later)

    asyncio.run(scenario())


@pytest.mark.parametrize("recovery_store", ["container"], indirect=True)
@pytest.mark.parametrize("fault", ["failed", "timed_out"])
def test_urgent_lookup_failure_reports_degraded_recovery_without_losing_id_rows(
    recovery_host, monkeypatch, caplog, fault
):
    recovery, repo, env, scopes, _ = recovery_host
    partition = repo.writer.container
    original = partition.query_items

    async def faulty(**kwargs):
        if kwargs["query"] == draft_partition.URGENT_QUERY:
            if fault == "failed":
                raise ServiceResponseError(PROMPT)
            await elapse_query(env, 6)
        async for row in original(**kwargs):
            yield row

    async def scenario():
        waiting = sorted(await fill(repo, scopes, env, PENDING_CAPACITY + 1))
        with monkeypatch.context() as patch:
            patch.setattr(asyncio.get_running_loop(), "time", env.clock)
            patch.setattr(partition, "query_items", faulty)
            result = await recovery.run_pass()
        assert result.outcomes == ("delivered",) * PENDING_CAPACITY
        assert not result.unavailable and not result.overrun
        assert all(acknowledged(repo, operation) for operation in waiting[:-1])
        assert not acknowledged(repo, waiting[-1])
        assert reasons(caplog) == ["priority_unavailable"]
        assert PROMPT not in caplog.text

        assert (await recovery.run_pass()).outcomes == ("delivered",)
        assert acknowledged(repo, waiting[-1])

    asyncio.run(scenario())


@CONTAINER
def test_readers_of_revisions_never_return_an_item_of_a_draft(host, validator, configuration_graph):
    client, access, ada, ben = host
    store = access.authority.container
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    save(client, ben, graph=edited(client, ben, prompt=PROMPT))
    assert discard(client, ben).status_code == 200
    copied = {"id": "test-copy-" + "a" * 32, "kind": "test-copy-v1", "organizationId": "default"}
    store.items[copied["id"]] = copied | {"revision": store.items["active"], "ttl": 900}
    kinds = ("draft-v1-", "draft-owner-v1-", COMMAND_PREFIX, "test-copy-", MARKER)
    drafted = [key for key in store.items if key.startswith(kinds)]
    assert all(any(key.startswith(kind) for key in drafted) for kind in kinds)
    # The plain repository, as history, restore, the start and the runtime's owner use it.
    plain = CosmosConfigurationRepository(container=store._container, validator=validator)

    async def scenario():
        live, etag = await plain.read_active()
        assert live["revisionNumber"] == 1 and PROMPT not in json.dumps(live)
        rows = await plain.list_revisions(before=2**31, limit=100)
        assert [row["id"] for row in rows] == [live["id"]]
        for key in drafted:
            with pytest.raises(RevisionDamaged):
                await plain.read_revision(key)

    asyncio.run(scenario())


LIFETIME = 30 * 86400
UNKNOWN = "revision-" + "0" * 32


class Stopped(BaseException):
    """The process ends here."""


@pytest.fixture
def desks(validator, configuration_graph, draft_environments):
    """`desk()` opens the same container with nothing kept, as a restart or a second window."""
    env = draft_environments[0]
    store = CosmosStandIn(env.clock)

    def desk():
        writer = GuardedConfigurationRepository(live_partition(env, store), validator)
        return DraftRepository(writer, env.clock, LIFETIME, 40 * 86400)

    asyncio.run(desk().writer.initialize(configuration_graph, actor_id="manager"))
    owner = env.owners[0]
    scope = DraftScope(env.environment_ref, owner.tenant_id, owner.actor_id, "session", "Ada")
    return desk, scope, env, store


def reviewed(repo, view):
    return replace(view, version=repo.review_version(view, int(repo.clock())))


async def act(repo, view, action="draft.save"):
    """One write of the owner on this view; returns its operation."""
    name = f"{datetime.fromtimestamp(repo.clock(), UTC).date()}-{uuid4().hex}"
    if action == "publish":
        await repo.publish(reviewed(repo, view), name, recheck=lambda scope: None)
    else:
        graph = graph_document(view.base) if action == "draft.discard" else edit(view)
        await repo.commit(view, graph, name, action)
    return name


async def publish_directly(store, validator):
    """The direct request, whose writer doesn't know the marker."""
    plain = CosmosConfigurationRepository(container=store, validator=validator)
    live, etag = await plain.read_active()
    graph = graph_document(live)
    graph["agents"][0]["prompt"] = PROMPT
    return await plain.publish(graph, if_match=etag, actor_id="direct")


def test_a_restart_keeps_the_draft_the_open_page_and_the_waiting_receipt(desks):
    desk, scope, _, _ = desks

    async def scenario():
        name = await act(desk(), await desk().load(scope))
        page, after = await desk().load(scope), desk()
        assert await after.pending(scope, 24) == ([name], False)
        await after.acknowledge(await after.command(scope, name))
        assert await after.pending(scope, 24) == ([], False)
        await act(after, page)
        assert (await desk().load(scope)).graph == edit(page)

    asyncio.run(scenario())


@pytest.mark.parametrize("action", ["draft.save", "draft.discard", "publish"])
@pytest.mark.parametrize("fault", ["before", "after", "lost"])
def test_an_interrupted_step_leaves_all_of_it_or_nothing(desks, monkeypatch, action, fault):
    desk, scope, _, store = desks
    write = store.execute_item_batch

    async def interrupted(**batch):
        if fault != "before":
            await write(**batch)
        raise ServiceResponseError("synthetic") if fault == "lost" else Stopped

    async def scenario():
        await act(desk(), await desk().load(scope))
        view, before = await desk().load(scope), copy.deepcopy(store.items)
        with monkeypatch.context() as patch:
            patch.setattr(store, "execute_item_batch", interrupted)
            with contextlib.nullcontext() if fault == "lost" else pytest.raises(Stopped):
                name = await act(desk(), view, action)
        if fault == "before":
            assert store.items == before
            return
        now = await desk().load(scope)
        assert len((await desk().pending(scope, 24))[0]) == 2
        assert (now.created is None) is (action != "draft.save")
        assert (now.graph == view.graph) is (action == "publish")
        assert now.live[0]["revisionNumber"] == (2 if action == "publish" else 1)
        if action == "publish":
            assert now.live[0]["publication"]["publishedByName"] == "Ada"
        if fault == "lost":
            assert "Ada" not in repr(store.items[COMMAND_PREFIX + name])

    asyncio.run(scenario())


@pytest.mark.parametrize("late", [False, True], ids=["store-deletes", "store-is-late"])
def test_a_draft_ends_after_thirty_days_and_no_old_page_brings_it_back(desks, late):
    desk, scope, env, store = desks

    async def scenario():
        empty = await desk().load(scope)
        await act(desk(), empty)
        env.advance(timedelta(seconds=LIFETIME - 1))
        page = await desk().load(scope)
        assert page.stamps
        [key] = [key for key in store.items if key.startswith("draft-v1-")]
        store.written[key] += 100 if late else -1
        env.advance(timedelta(seconds=1))
        if late:
            with pytest.raises(DraftConflict):
                await desk().load(scope)
        assert not (await desk().load(scope)).stamps
        for old in (empty, page):
            for action in ("draft.save", "publish"):
                with pytest.raises(DraftConflict):
                    await act(desk(), old, action)
        assert not (await desk().load(scope)).stamps

    asyncio.run(scenario())


@pytest.mark.parametrize("action", ["draft.save", "draft.discard", "draft.update", "draft.load"])
def test_a_change_on_day_29_renews_the_draft_for_every_use(desks, action):
    desk, scope, env, _ = desks

    async def scenario():
        await act(desk(), await desk().load(scope))
        env.advance(timedelta(days=29))
        repo, view = desk(), await desk().load(scope)
        if action == "draft.update":
            view = reviewed(repo, view)
        # One change stays, so a discard here is the one of a part.
        await repo.commit(view, edit(view), f"{env.now.date()}-{uuid4().hex}", action)
        env.advance(timedelta(days=2))
        view = await desk().load(scope)
        assert view.stamps
        # What testing and checking ask before they use the draft.
        desk().check_deadline(view)
        await act(desk(), view, "publish")
        assert (await desk().load(scope)).live[0]["revisionNumber"] == 2

    asyncio.run(scenario())


@pytest.mark.parametrize("rivals", ["saves", "publishes", "publish-and-direct"])
def test_of_two_writers_on_one_container_exactly_one_wins(desks, validator, rivals):
    desk, scope, _, store = desks

    async def scenario():
        await act(desk(), await desk().load(scope))
        view = await desk().load(scope)
        action = "draft.save" if rivals == "saves" else "publish"
        direct = rivals == "publish-and-direct"
        results = await asyncio.gather(
            act(desk(), view, action),
            publish_directly(store, validator) if direct else act(desk(), view, action),
            return_exceptions=True,
        )
        # The direct request answers a conflict with None.
        assert sum(r is None or isinstance(r, DraftConflict) for r in results) == 1
        assert not any(isinstance(r, RuntimeError) for r in results)
        live = (await desk().load(scope)).live[0]
        assert live["revisionNumber"] == (1 if rivals == "saves" else 2)

    asyncio.run(scenario())


def test_a_save_that_crosses_a_direct_publish_is_kept_and_then_gets_the_message(desks, validator):
    desk, scope, _, store = desks

    async def scenario():
        held = await desk().load(scope)
        await publish_directly(store, validator)
        await act(desk(), held)
        live = await CosmosConfigurationRepository(
            container=store, validator=validator
        ).read_active()
        assert live[0]["agents"][0]["prompt"] == PROMPT
        after = await desk().load(scope)
        assert after.graph == edit(held)
        for action in ("draft.save", "publish"):
            with pytest.raises(DraftConflict):
                await act(desk(), held if action == "draft.save" else after, action)
        assert (await desk().load(scope)).graph == after.graph

    asyncio.run(scenario())


def test_the_default_prompts_command_publishes_once_and_keeps_a_draft(desks, validator):
    desk, scope, _, store = desks
    plain = CosmosConfigurationRepository(container=store, validator=validator)
    audit = AuditService(repository=LocalAuditRepository())

    async def scenario():
        await act(desk(), await desk().load(scope))
        kept = await desk().load(scope)
        number = kept.live[0]["revisionNumber"] + 1
        assert await apply_default_prompts(plain, audit) == number
        assert await apply_default_prompts(plain, audit) is None
        after = await desk().load(scope)
        assert (after.graph, after.live[0]["revisionNumber"]) == (kept.graph, number)

    asyncio.run(scenario())


@pytest.mark.parametrize("missing", [False, True], ids=["behind", "missing"])
def test_the_marker_is_set_to_the_live_version_for_the_next_draft(desks, validator, missing):
    desk, scope, env, store = desks
    peer = replace(scope, actor_id=env.owners[1].actor_id)

    async def scenario():
        await act(desk(), await desk().load(scope))
        page = await desk().load(scope)
        await publish_directly(store, validator)
        if missing:
            del store.items[MARKER]
        await act(desk(), await desk().load(peer))
        assert store.items[MARKER]["revisionId"] == store.items["active"]["revisionId"]
        with pytest.raises(DraftConflict):
            await act(desk(), page)
        await act(desk(), await desk().load(peer), "publish")

    asyncio.run(scenario())


def test_a_marker_that_changes_after_each_repair_ends_in_the_conflict(desks, monkeypatch):
    desk, scope, _, store = desks
    write, repairs = store.execute_item_batch, []

    async def outrun(**batch):
        repairs.append(await write(**batch))
        store.items[MARKER]["revisionId"] = UNKNOWN
        return repairs[-1]

    store.items[MARKER]["revisionId"] = UNKNOWN
    monkeypatch.setattr(store, "execute_item_batch", outrun)
    with pytest.raises(DraftConflict):
        asyncio.run(desk().load(scope))
    assert len(repairs) == 3


def test_the_test_host_still_refuses_a_marker_that_is_behind(
    validator, configuration_graph, draft_environments
):
    env = draft_environments[0]
    container = SyntheticPartition(clock=env.clock, binding=env.binding)
    writer = GuardedConfigurationRepository(container, validator)
    asyncio.run(writer.initialize(configuration_graph, actor_id="manager"))
    container.items[MARKER]["revisionId"] = UNKNOWN
    with pytest.raises(RuntimeError, match="publication_marker_invalid"):
        asyncio.run(writer.observe())
