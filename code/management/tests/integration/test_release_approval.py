"""Approval by a second person, through the disposable host's own routes and storage."""

import asyncio
import copy
from dataclasses import replace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from management_app.adapters.audit_repository import LocalAuditRepository
from management_app.adapters.configuration_repository import (
    CosmosConfigurationRepository,
    GuardedConfigurationRepository,
    graph_document,
)
from management_app.adapters.notification_store import NotificationStore
from management_app.api.configuration import create_router
from management_app.services.apply_default_prompts import apply_default_prompts
from management_app.services.audit import AuditService
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.notifications import Notifications
from management_app.services.quality_gate import QualityGate
from management_app.services.release_approval import ApprovalPolicy
from tests.contract.test_drafts import command, draft_host, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.integration.test_configuration_persistence import ContainerDouble
from tests.notifications_double import Log, NotificationsDouble
from tests.unit.test_security import ORIGIN, signed
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

PATH = "/draft/v1"
ROLE = "Configuration.Approver"
REASON = "The private reason"
# The first person owns the draft; both others can approve.
ADA, BEN, CLEO = 0, 1, 2


class Desk:
    """One host with an owner who can approve too and two other approvers."""

    def __init__(self, client, access, sink, events, notifications):
        self.client, self.access, self.sink = client, access, sink
        self.events, self.notifications = events, notifications
        self.store = access.authority.container
        self.auth = [headers(access, index) for index in (ADA, BEN, CLEO)]
        self.owner = ADA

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
        return self.send(self.owner, path="/review", action="request-review")

    @property
    def draft(self):
        return next(
            item
            for item in self.store.items.values()
            if item.get("kind") == "draft-v1" and item["draftId"] == self.draft_id
        )

    @property
    def draft_id(self):
        return next(row["id"] for row in self.view("/drafts", self.owner)["drafts"] if row["mine"])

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

    def release_of_ben(self):
        """Live moves on: Ben publishes his own draft after Cleo approved it."""
        self.owner = BEN
        assert self.request().status_code == 200
        assert self.decide(self.seen(CLEO), who=CLEO).status_code == 200
        assert publish(self.client, self.auth[BEN], self.view("/review", BEN)).status_code == 200
        self.owner = ADA

    def notified(self):
        """Who gets which event, by first name."""
        self.client.portal.call(self.notifications.settle)
        names = {owner.actor_id: owner.display_name for owner in self.access.authority.owners}
        return [
            (row["type"], row["person"], names[row.get("exceptFor") or row["onlyFor"]])
            for row in self.events.documents.values()
            if row["type"] != "revision-published"
        ]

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
    events = NotificationsDouble()
    notifications = Notifications(NotificationStore(events), Log())
    app, sink, harness = draft_host(
        draft_access,
        configuration_graph,
        validator,
        expect_pending=False,
        approval=ApprovalPolicy(required=True, role=ROLE),
        notifications=notifications,
    )
    with TestClient(app, base_url=ORIGIN) as client:
        yield Desk(client, draft_access, sink, events, notifications)
    harness.verify()


def test_an_approved_draft_names_its_publisher_not_the_approver(desk):
    desk.approved()
    assert publish(desk.client, desk.auth[ADA], desk.view("/review")).status_code == 200
    revision = desk.store.items[desk.store.items["active"]["revisionId"]]
    assert revision["publication"]["publishedByName"] == "Ada"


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


@pytest.mark.parametrize("during", [False, True], ids=["before", "during"])
def test_an_open_session_that_loses_only_the_approver_role_cannot_decide(desk, monkeypatch, during):
    desk.save()
    desk.request()
    seen = desk.seen()

    def lose():
        ada, ben, cleo = desk.access.authority.owners
        desk.access.authority.owners = (ada, replace(ben, roles=ben.roles[:1]), cleo)

    if during:
        read = desk.store.read_item

        async def reading(*, item, **options):
            # The decision has passed its first check when it looks for its own operation.
            if item.endswith(seen["operation"]):
                lose()
            return await read(item=item, **options)

        monkeypatch.setattr(desk.store, "read_item", reading)
    else:
        lose()
    stored, audited = copy.deepcopy(desk.store.items), desk.audited()
    assert desk.decide(seen).status_code == 403
    assert ROLE not in desk.access.authority.owners[BEN].roles
    assert desk.store.items == stored and desk.audited() == audited
    # Still an editor in the same session, but without the decision.
    assert "request" not in desk.seen()


def test_an_approval_outlasts_the_approvers_role(desk):
    desk.approved()
    desk.access.authority.revoke(desk.access.authority.owners[BEN])
    assert publish(desk.client, desk.auth[ADA], desk.view("/review")).status_code == 200


def edit(desk):
    return desk.send(conversationSettings={"idleTimeoutSeconds": 50, "voiceInstructions": "Two"})


def discard_one(desk, name="voiceInstructions"):
    target = f"Channel:conversationSettings:{name}"
    return desk.send(action="discard", target=target, confirm=target)


def discard_last(desk):
    return discard_one(desk, "idleTimeoutSeconds")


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
        desk.release_of_ben()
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


@pytest.mark.parametrize("approve", [False, True], ids=["request", "approval"])
@pytest.mark.parametrize("change", [discard_last, update])
def test_losing_the_last_change_records_the_end_of_a_request_and_an_approval(desk, change, approve):
    desk.save()
    desk.request()
    draft_id = desk.draft_id
    if approve:
        assert desk.decide(desk.seen()).status_code == 200
    if change is update:
        # Live gets the same value, so the update leaves no difference.
        desk.save(who=BEN)
        desk.release_of_ben()
    count = len(desk.sink.documents)
    assert change(desk).status_code == 200
    assert desk.view("/drafts")["drafts"] == []
    assert len(desk.sink.documents) == count + 2
    record = list(desk.sink.documents.values())[-1]
    assert (record["action"], record["draft_id"]) == ("draft.approval_ended", draft_id)

    # Discarding the whole draft stays one record, also if it has only one change.
    desk.save(50)
    desk.request()
    assert desk.send(action="discard", target="all", confirm="all").status_code == 200
    assert desk.view("/drafts")["drafts"] == [] and desk.audited()[-1] == "draft.discard"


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
    desk.release_of_ben()
    assert desk.request().status_code == 422
    assert "approval" not in desk.draft


def refused(response, code="approval_required"):
    return (response.status_code, response.json()["code"]) == (422, code)


@pytest.mark.parametrize(
    "conditions,code",
    [
        ({}, None),
        ({"approval_required": True}, "approval_required"),
        ({"quality_required": True}, "quality_needs_draft"),
    ],
)
def test_every_publish_needs_a_draft_only_where_a_condition_is_required(
    desk, configuration_graph, validator, signing_key, conditions, code
):
    writer = CosmosConfigurationRepository(
        container=ContainerDouble(), validator=validator, **conditions
    )
    # The first configuration of a new environment never needs an approval or a result.
    assert asyncio.run(writer.initialize(configuration_graph, actor_id="fixture"))
    audit = AuditService(repository=LocalAuditRepository())
    app = FastAPI()
    app.include_router(
        create_router(
            repository=writer, identity=desk.access.identity, validator=validator, audit=audit
        )
    )
    token = {"Authorization": "Bearer " + signed(signing_key)}
    with TestClient(app, base_url=ORIGIN) as client:
        # Both consoles publish with the session, automation with an access token.
        for number, auth in enumerate((desk.auth[ADA], token)):
            live, etag = asyncio.run(writer.read_active())
            graph = graph_document(live)
            graph["agents"][3]["name"] = f"New name {number}"
            response = client.put(
                "/v2/configuration",
                headers={"If-Match": etag, "X-Caller-Confirm-Platform-Rules": "confirmed"} | auth,
                json=graph,
            )
            after = asyncio.run(writer.read_active())
            if code:
                assert refused(response, code) and after == (live, etag)
            else:
                assert response.status_code == 200 and after[0]["id"] != live["id"]
    before = asyncio.run(writer.read_active())
    if code:
        with pytest.raises(ConfigurationRejected, match="^configuration_rejected$"):
            asyncio.run(apply_default_prompts(writer, audit))
        assert asyncio.run(writer.read_active()) == before
    else:
        asyncio.run(apply_default_prompts(writer, audit))
        assert asyncio.run(writer.read_active()) != before


@pytest.mark.parametrize("state", ["none", "requested", "rejected", "ended", "other-content"])
def test_a_draft_is_published_only_with_an_approval_of_exactly_its_content(desk, state):
    desk.save()
    if state != "none":
        desk.request()
    if state == "rejected":
        desk.decide(desk.seen(), "reject")
    if state in ("ended", "other-content"):
        desk.decide(desk.seen())
    if state == "ended":
        desk.save(46)
    if state == "other-content":
        # As if a write path had forgotten to end the approval.
        item = desk.store.items[desk.draft["id"]]
        item["approval"]["content"] = "0" * 64
    pointer = copy.deepcopy(desk.store.items["active"])
    assert refused(publish(desk.client, desk.auth[ADA], desk.view("/review")))
    assert desk.store.items["active"] == pointer and desk.draft
    assert "configuration.publish" not in desk.audited()


def test_the_host_refuses_a_policy_that_its_publisher_does_not_enforce(
    draft_access, configuration_graph, validator, monkeypatch
):
    monkeypatch.setattr(
        "management_app.adapters.configuration_repository.GuardedConfigurationRepository",
        lambda container, validator, **_conditions: GuardedConfigurationRepository(
            container, validator
        ),
    )
    for name, policy in (
        ("approval", ApprovalPolicy(required=True, role=ROLE)),
        ("quality", QualityGate(runs=lambda: None, required=True)),
    ):
        with pytest.raises(ValueError, match=f"^{name}_policy_mismatch$"):
            draft_host(
                draft_access, configuration_graph, validator, expect_pending=False, **{name: policy}
            )


def test_each_request_and_result_is_notified_once_and_a_lost_approval_never(desk):
    desk.save()
    desk.request()
    first = desk.seen()
    for _again in range(2):
        assert desk.decide(first, "reject", reason=REASON).status_code == 200
    desk.request()
    assert desk.decide(desk.seen()).status_code == 200
    desk.save(50)
    assert desk.draft["approval"]["state"] == "ended"
    asked = ("review-requested", "Ada", "Ada")
    assert desk.notified() == [
        asked,
        ("draft-rejected", "Ben", "Ada"),
        asked,
        ("draft-approved", "Ben", "Ada"),
    ]
    assert REASON not in str(desk.events.documents)


def test_a_failed_notification_undoes_no_step(desk):
    desk.events.failing = True
    desk.approved()
    assert desk.notified() == [] and desk.draft["approval"]["state"] == "approved"
