"""Approval by a second person, through the disposable host's own routes and storage."""

import asyncio
import copy
from dataclasses import replace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from management_app.services.release_approval import ApprovalPolicy
from tests.contract.test_drafts import command, draft_host, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.unit.test_security import ORIGIN
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

PATH = "/draft/v1"
ROLE = "Configuration.Approver"
REASON = "The private reason"
# The first person owns the draft; both others can approve.
ADA, BEN, CLEO = 0, 1, 2


class Desk:
    """One host with an owner who can approve too and two other approvers."""

    def __init__(self, client, access, sink):
        self.client, self.access, self.sink = client, access, sink
        self.store = access.authority.container
        self.auth = [headers(access, index) for index in (ADA, BEN, CLEO)]

    def view(self, path="", who=ADA):
        response = self.client.get(PATH + path, headers=self.auth[who])
        assert response.status_code == 200
        return response.json()

    def send(self, who=ADA, *, path="", **fields):
        body = command(self.view(path, who), **fields)
        return self.client.put(PATH, headers=self.auth[who], json=body)

    def save(self, seconds=45, who=ADA):
        response = self.send(who, conversationSettings={"idleTimeoutSeconds": seconds})
        assert response.status_code == 200

    def request(self):
        return self.send(path="/review", action="request-review")

    @property
    def draft(self):
        return next(
            item
            for item in self.store.items.values()
            if item.get("kind") == "draft-v1" and item["draftId"] == self.draft_id
        )

    @property
    def draft_id(self):
        return next(row["id"] for row in self.view("/drafts")["drafts"] if row["mine"])

    def seen(self, who=BEN):
        return self.view(f"/drafts/{self.draft_id}", who)["approval"]

    def decide(self, seen, decision="approve", who=BEN, **fields):
        body = {"decision": decision, "operation": seen["operation"], "request": seen["request"]}
        return self.client.put(
            f"{PATH}/drafts/{self.draft_id}/decision", headers=self.auth[who], json=body | fields
        )

    def approved(self):
        self.save()
        assert self.request().status_code == 200
        assert self.decide(self.seen()).status_code == 200

    def audited(self):
        return [row["action"] for row in self.sink.documents.values()]


@pytest.fixture
def desk(draft_access, configuration_graph, validator):
    environment = draft_access.authority
    ada, ben = environment.owners
    cleo = replace(ben, actor_id="00000000-0000-4000-8000-0000000000c1")
    environment.owners = tuple(
        replace(owner, display_name=name, roles=(*owner.roles, ROLE))
        for owner, name in ((ada, "Ada"), (ben, "Ben"), (cleo, "Cleo"))
    )
    environment.grants.add((cleo.tenant_id, cleo.actor_id))
    app, sink, harness = draft_host(
        draft_access,
        configuration_graph,
        validator,
        expect_pending=False,
        approval=ApprovalPolicy(required=True, role=ROLE),
    )
    with TestClient(app, base_url=ORIGIN) as client:
        yield Desk(client, draft_access, sink)
    harness.verify()


def test_request_and_approval_change_nothing_but_the_approval(desk):
    desk.save()
    desk.access.authority.advance(60)
    before = copy.deepcopy(desk.draft)
    assert desk.request().json()["approval"]["state"] == "requested"
    seen = desk.seen()
    answer = desk.decide(seen)
    assert answer.status_code == 200 and answer.json()["approval"]["decidedBy"] == "Ben"
    after = copy.deepcopy(desk.draft)
    assert after.pop("approval")["state"] == "approved"
    # The remaining lifetime is counted from this write, so the draft ends when it always would.
    assert before.pop("ttl") - after.pop("ttl") == 60
    assert before.pop("_etag") != after.pop("_etag")
    assert after == before
    assert desk.view("/review")["approval"]["state"] == "approved"

    # The same operation again is the same decision.
    assert desk.decide(seen).json() == answer.json()
    review = desk.view("/review")
    assert publish(desk.client, desk.auth[ADA], review).status_code == 200
    assert desk.audited() == ["draft.save", "draft.request", "draft.approve"] + [
        "configuration.publish"
    ]
    records = list(desk.sink.documents.values())
    assert {row["draft_id"] for row in records[1:]} == {after["draftId"]}
    assert "draft_id" not in records[0]
    actors = [owner.actor_id for owner in desk.access.authority.owners]
    assert [row["actor_ref"] for row in records] == [actors[i] for i in (ADA, ADA, BEN, ADA)]


def test_nobody_decides_on_their_own_draft_or_without_the_role(desk):
    desk.save()
    desk.request()
    seen = desk.seen()
    assert "request" not in desk.seen(ADA)
    assert desk.decide(seen, who=ADA).status_code == 403

    owners = desk.access.authority.owners
    editor = replace(owners[CLEO], roles=owners[CLEO].roles[:1])
    desk.access.authority.owners = (*owners[:2], editor)
    desk.auth[CLEO] = headers(desk.access, CLEO)
    assert "request" not in desk.seen(CLEO)
    assert desk.decide(seen, who=CLEO).status_code == 403
    assert desk.draft["approval"]["state"] == "requested"


def test_a_role_lost_directly_before_the_write_refuses_the_decision(desk, monkeypatch):
    desk.save()
    desk.request()
    seen = desk.seen()
    require = type(desk.access).require_approver
    calls = []

    def lost(self, scope, role):
        calls.append(scope)
        if len(calls) > 1:
            raise HTTPException(403, "draft_permission_denied")
        require(self, scope, role)

    monkeypatch.setattr(type(desk.access), "require_approver", lost)
    assert desk.decide(seen).status_code == 403
    assert len(calls) == 2 and desk.draft["approval"]["state"] == "requested"


def test_an_approval_outlasts_the_approvers_role(desk):
    desk.approved()
    desk.access.authority.revoke(desk.access.authority.owners[BEN])
    assert publish(desk.client, desk.auth[ADA], desk.view("/review")).status_code == 200


def edit(desk):
    return desk.send(conversationSettings={"idleTimeoutSeconds": 50, "voiceInstructions": "Two"})


def discard_one(desk):
    target = "Channel:conversationSettings:voiceInstructions"
    return desk.send(action="discard", target=target, confirm=target)


def load(desk):
    return desk.send(action="load", revision=desk.first, replace=True)


def update(desk):
    return desk.send(path="/review", action="update", choices={})


@pytest.mark.parametrize("approve", [False, True], ids=["request", "approval"])
@pytest.mark.parametrize("change", [edit, discard_one, load, update])
def test_every_change_ends_a_request_and_an_approval(desk, change, approve):
    desk.first = desk.view()["base"]
    if change is load:
        # Live moves on, so that the first revision differs from it.
        desk.save(90)
        desk.request()
        desk.decide(desk.seen())
        assert publish(desk.client, desk.auth[ADA], desk.view("/review")).status_code == 200
    settings = {"idleTimeoutSeconds": 45, "voiceInstructions": "One"}
    assert desk.send(conversationSettings=settings).status_code == 200
    desk.request()
    seen = desk.seen()
    if approve:
        assert desk.decide(seen).status_code == 200
    if change is update:
        ben = {"maxOutputTokens": 800}
        assert desk.send(BEN, conversationSettings=ben).status_code == 200
        review = desk.view("/review", BEN)
        assert publish(desk.client, desk.auth[BEN], review).status_code == 200
    count = len(desk.sink.documents)
    assert change(desk).status_code == 200
    ended = desk.view("/review")["approval"]
    assert ended["state"] == "ended"
    assert ended["ended"] == {
        "what": "approval" if approve else "request",
        "by": "update" if change is update else "edit",
    }
    # The change and what it ended are one record each, and the old request is closed.
    late = seen["operation"][:11] + "f" * 32
    assert len(desk.sink.documents) == count + 2
    assert desk.audited()[-1] == "draft.approval_ended"
    assert desk.decide(seen, operation=late).status_code == 409


def test_a_save_without_a_change_ends_nothing(desk):
    desk.approved()
    desk.save()
    assert desk.view("/review")["approval"]["state"] == "approved"
    assert "draft.approval_ended" not in desk.audited()


def test_a_decision_on_an_older_request_does_nothing(desk):
    desk.save()
    desk.request()
    seen = desk.seen()
    desk.save(50)
    desk.request()
    assert desk.decide(seen).status_code == 409
    assert desk.draft["approval"]["state"] == "requested"


def test_only_the_first_of_two_approvers_decides(desk, monkeypatch):
    desk.save()
    desk.request()
    ben, cleo = desk.seen(BEN), desk.seen(CLEO)
    original = desk.store.execute_item_batch
    first = []

    async def overtaken(**arguments):
        # Cleo has passed every check when Ben's decision lands.
        if not first:
            first.append(True)
            answer = await asyncio.to_thread(desk.decide, ben, "reject", reason=REASON)
            assert answer.status_code == 200
        return await original(**arguments)

    monkeypatch.setattr(desk.store, "execute_item_batch", overtaken)
    assert desk.decide(cleo, who=CLEO).status_code == 409
    seen = desk.seen(CLEO)
    assert (seen["state"], seen["decidedBy"], seen["reason"]) == ("rejected", "Ben", REASON)
    assert [a for a in desk.audited() if a in {"draft.approve", "draft.reject"}] == ["draft.reject"]


def test_a_decision_with_a_lost_answer_counts_once(desk, monkeypatch):
    desk.save()
    desk.request()
    original = desk.store.execute_item_batch
    lost = []

    async def lose(**arguments):
        result = await original(**arguments)
        if not lost:
            lost.append(True)
            raise TimeoutError("lost after commit")
        return result

    monkeypatch.setattr(desk.store, "execute_item_batch", lose)
    assert desk.decide(desk.seen()).status_code == 200
    assert desk.audited().count("draft.approve") == 1


def test_a_reason_is_kept_with_the_draft_only(desk, caplog):
    desk.save()
    desk.request()
    seen = desk.seen()
    assert desk.decide(seen, "reject", reason=f" {REASON}\r\n").status_code == 200
    assert desk.seen(CLEO)["reason"] == REASON == desk.view("/review")["approval"]["reason"]
    assert REASON not in repr(desk.sink.documents) + caplog.text
    commands = {k: v for k, v in desk.store.items.items() if k.startswith("draft-command")}
    assert REASON not in repr(commands)
    # A rejection stays until the owner asks again.
    desk.save(50)
    assert desk.view("/review")["approval"]["state"] == "rejected"
    assert desk.request().json()["approval"].keys() == {"required", "state", "requestedAt"}


@pytest.mark.parametrize(
    "reason", ["x" * 501, "AccountKey=" + "c3ludGhldGljLXNlY3JldA" * 4, "a\x00b"]
)
def test_a_refused_reason_is_never_repeated(desk, caplog, reason):
    desk.save()
    desk.request()
    answer = desk.decide(desk.seen(), "reject", reason=reason)
    assert answer.status_code == 422
    assert reason[:40] not in answer.text + caplog.text
    assert desk.draft["approval"]["state"] == "requested"


def test_a_request_needs_a_valid_draft_that_is_based_on_live(desk):
    assert desk.request().status_code == 422
    desk.save()
    desk.save(60, BEN)
    assert publish(desk.client, desk.auth[BEN], desk.view("/review", BEN)).status_code == 200
    assert desk.request().status_code == 422
    assert "approval" not in desk.draft
