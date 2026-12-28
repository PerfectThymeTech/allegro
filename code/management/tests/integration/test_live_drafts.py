"""Drafts as the live console builds them: who may do what, and what ends with what."""

import asyncio
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from management_app.composition import compose_live_drafts, live_draft_store
from management_app.security import COOKIE, Principal
from management_app.services.draft_recovery import SystemClock
from management_app.services.notifications import send_published
from tests.conftest import CosmosStandIn
from tests.contract.test_draft_review import IDLE, drafts, save
from tests.contract.test_drafts import command, publish
from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble
from tests.unit.test_security import ORIGIN, TENANT, security, signing_key

__all__ = ["security", "signing_key"]

EDITOR, TESTER = "Configuration.Manager", "Caller.Tester"
AUDIT_SECONDS = 40 * 86400
PATH = "/draft/v1"
CHANGED = {"idleTimeoutSeconds": 45}


class Sink(AuditContainerDouble):
    async def create_item(self, *, body, retry_write):
        await super().create_item(body=body, retry_write=retry_write)
        self.documents[body["id"]]["_ts"] = int(time.time())
        return dict(self.documents[body["id"]])


@pytest.fixture
def desk(security, signing_key, validator, configuration_graph):
    identity, _ = security
    store, sink, events = CosmosStandIn(time.time), Sink(), []
    access, repository = live_draft_store(
        identity,
        store,
        validator,
        environment_ref="live-fixture",
        signing_key=signing_key,
        audit_seconds=AUDIT_SECONDS,
    )
    asyncio.run(repository.writer.initialize(configuration_graph, actor_id="fixture"))
    app = FastAPI()
    sender = SimpleNamespace(send=events.append)
    live = compose_live_drafts(app, access, repository, sink, SystemClock(), notifications=sender)

    def sign_in(name, *roles, actor=None):
        """The headers of a new sign-in."""
        person = Principal(
            actor or str(uuid4()), TENANT, int(time.time()) + 300, roles, display_name=name
        )
        ticket = identity.sessions.issue(person)
        return {
            "Cookie": f"{COOKIE}={ticket.cookie}",
            "Origin": ORIGIN,
            "X-CSRF-Token": ticket.csrf,
        }

    with TestClient(app, base_url=ORIGIN) as client:
        yield SimpleNamespace(
            client=client,
            identity=identity,
            store=store,
            sink=sink,
            events=events,
            live=live,
            sign_in=sign_in,
        )


def cookie(auth):
    return auth["Cookie"].partition("=")[2]


def stored_draft(desk):
    return next(item for item in desk.store.items.values() if item.get("kind") == "draft-v1")


def attempt(desk, auth, action, shown):
    """The status of one action on the draft that `shown` describes."""
    client = desk.client
    if action == "read":
        return client.get(f"{PATH}/drafts/{shown['draftId']}", headers=auth).status_code
    if action == "check":
        query = {key: shown[key] for key in ("draftId", "version")}
        return client.get(PATH + "/review", headers=auth, params=query).status_code
    if action == "test":
        digest = desk.identity.sessions.digest(cookie(auth))
        try:
            return 200 if asyncio.run(desk.live.copies.own(digest)) else 404
        except HTTPException as refused:
            return refused.status_code
    if action == "publish":
        return publish(client, auth, shown, draftId=shown["draftId"]).status_code
    fields = {
        "save": {"conversationSettings": {"idleTimeoutSeconds": 50}},
        "discard": {"action": "discard", "target": "all", "confirm": "all"},
    }
    return client.put(PATH, headers=auth, json=command(shown, **fields[action])).status_code


@pytest.mark.parametrize(
    ("action", "colleague"),
    [
        ("read", 200),
        ("save", 409),
        ("discard", 409),
        ("test", 404),
        ("check", 409),
        ("publish", 409),
    ],
)
def test_only_the_owner_works_with_a_draft(desk, action, colleague):
    owner = desk.sign_in("Ada Synthetic", EDITOR)
    save(desk.client, owner, conversationSettings=CHANGED)
    # Only publishing needs the version that the review shows.
    page = PATH + "/review" if action == "publish" else PATH
    shown = desk.client.get(page, headers=owner).json()
    shown["draftId"] = drafts(desk.client, owner)[0]["id"]
    signed_out = desk.sign_in("Signed out", EDITOR)
    desk.identity.sessions.revoke(cookie(signed_out))
    before = stored_draft(desk)
    for auth, status in (
        (desk.sign_in("Ben Synthetic", EDITOR), colleague),
        (desk.sign_in("Tester", TESTER), 403),
        (desk.sign_in("No role"), 403),
        (signed_out, 401),
    ):
        assert attempt(desk, auth, action, shown) == status
        assert stored_draft(desk) == before
    assert desk.events == []
    assert attempt(desk, owner, action, shown) == 200


def test_a_colleague_reads_a_draft_with_its_authors_name(desk):
    save(desk.client, desk.sign_in("Ada Synthetic", EDITOR), conversationSettings=CHANGED)
    colleague = desk.sign_in("Ben Synthetic", EDITOR)
    (row,) = drafts(desk.client, colleague)
    assert (row["author"], row["mine"]) == ("Ada Synthetic", False)
    body = desk.client.get(f"{PATH}/drafts/{row['id']}", headers=colleague).json()
    assert [change["key"] for change in body["changes"]] == [IDLE]


def test_a_draft_waits_for_its_owner_to_be_an_editor_again(desk):
    actor = str(uuid4())
    save(desk.client, desk.sign_in("Ada", EDITOR, actor=actor), conversationSettings=CHANGED)
    before = stored_draft(desk)
    tester = desk.sign_in("Ada", TESTER, actor=actor)
    assert desk.client.get(PATH, headers=tester).status_code == 403
    assert stored_draft(desk) == before
    (row,) = drafts(desk.client, desk.sign_in("Ada", EDITOR, actor=actor))
    assert row["mine"]


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_a_page_asks_for_the_editor_role_only_for_a_draft(desk, role):
    actor, guard = str(uuid4()), desk.live.guard
    auth = desk.sign_in("Ada", role, actor=actor)
    sent = [(b"origin", ORIGIN.encode()), (b"cookie", auth["Cookie"].encode())]
    scope = {"type": "websocket", "scheme": "wss", "headers": sent}
    guard.connect("sid", {"QUERY_STRING": "token=page", "asgi.scope": scope})
    if role == EDITOR:
        assert guard.draft_scope("sid", "page").actor_id == actor
    else:
        with pytest.raises(HTTPException, match="draft_permission_denied"):
            guard.draft_scope("sid", "page")
    assert guard.authorize("sid", "page") == actor
    desk.identity.sessions.revoke(cookie(auth))
    for ask in (guard.authorize, guard.draft_scope):
        with pytest.raises(HTTPException):
            ask("sid", "page")


def test_publishing_tells_the_same_as_a_direct_publish_and_ends_with_its_audit_record(desk):
    owner = desk.sign_in("Ada Synthetic", EDITOR)
    save(desk.client, owner, conversationSettings=CHANGED)
    review = desk.client.get(PATH + "/review", headers=owner).json()
    published = publish(desk.client, owner, review)
    assert published.status_code == 200
    assert published.headers["X-Audit-Status"] == "recorded"
    revision = desk.store.items[desk.store.items["active"]["revisionId"]]
    direct = []
    send_published(SimpleNamespace(send=direct.append), revision, "Ada Synthetic")
    assert desk.events == direct
    receipts = [item for item in desk.store.items.values() if "receipt" in item]
    assert len(receipts) == len(desk.sink.documents) == 2
    records = {item["_ts"] + item["ttl"] for item in desk.sink.documents.values()}
    for receipt in receipts:
        end = desk.store.written[receipt["id"]] + receipt["ttl"]
        assert receipt["acknowledged"] is True
        assert min(abs(end - record) for record in records) <= 1
        assert AUDIT_SECONDS - 60 < receipt["ttl"] <= AUDIT_SECONDS
