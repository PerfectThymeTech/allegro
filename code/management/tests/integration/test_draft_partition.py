"""What the real container does differently from the memory of the test host.

The container is a stand-in that answers exactly the queries of the partition. The shared draft
tests run on it too; here are only its queries, its expiry and its other readers.
"""

import asyncio
import copy
import json

import pytest

from management_app.adapters import draft_partition
from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    MARKER,
    PENDING_CAPACITY,
    CosmosConfigurationRepository,
    RevisionDamaged,
)
from management_app.adapters.draft_partition import (
    DRAFTS_QUERY,
    OVERLAPS_QUERY,
    OWNER_WAITING_QUERY,
    RECEIPTS_QUERY,
    WAITING_QUERY,
)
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
    recovery_host,
    recovery_store,
)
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
    review = client.get(PATH + "/review", headers=ada).json()
    assert review["overlaps"] and not review["overlapUnavailable"]
    assert discard(client, ada).status_code == 200
    assert read(client, ada, draft["id"]) == {"state": "discarded"}
    asyncio.run(store.pending_snapshot())
    asked = {query: values["limit"] for query, values in store.queries}
    # The stand-in checks the partition key and the page size of each of them.
    assert asked == {
        DRAFTS_QUERY: 101,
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
def test_a_history_beyond_its_limit_still_shows_how_the_draft_ended(host, monkeypatch):
    client, access, ada, _ = host
    monkeypatch.setattr(draft_partition, "RECEIPTS", 3)
    for timeout in (45, 46, 47, 48):
        save(client, ada, conversationSettings={"idleTimeoutSeconds": timeout})
    [draft] = drafts(client, ada)
    access.authority.advance(1)
    assert discard(client, ada).status_code == 200
    assert read(client, ada, draft["id"]) == {"state": "discarded"}


@CONTAINER
@pytest.mark.parametrize(("query", "until"), [(DRAFTS_QUERY, 3600), (RECEIPTS_QUERY, 86400)])
def test_what_ends_during_a_query_is_not_used(host, monkeypatch, query, until):
    client, access, ada, _ = host
    env = access.authority
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    [draft] = drafts(client, ada)
    if query == RECEIPTS_QUERY:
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
