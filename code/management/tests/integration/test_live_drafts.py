"""Drafts as the live console builds them: who may do what, and what ends with what."""

import asyncio
import json
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from management_app.adapters.draft_repository import COMMAND_PREFIX
from management_app.composition import compose_live_drafts, live_draft_store
from management_app.fingerprint import fingerprint_of
from management_app.health import lifecycle
from management_app.models.evaluation_runs import DatasetRef
from management_app.page_registry import V2
from management_app.reflex_security import ReflexEventGuard
from management_app.security import COOKIE, Principal
from management_app.services.draft_recovery import SystemClock
from management_app.services.evaluation import Actor
from management_app.services.notifications import send_published
from management_app.services.quality_gate import QualityGate
from management_app.services.single_runs import DatasetCase
from management_app.settings import StartupError
from tests.conftest import CosmosStandIn
from tests.contract.test_draft_review import IDLE, drafts, save
from tests.contract.test_drafts import command, publish
from tests.evaluation_double import (
    DATASET,
    DATASET_ID,
    JUDGE,
    JUDGE_ID,
    AuditDouble,
    ControlDouble,
    RecordsDouble,
)
from tests.integration.test_live_composition import (
    Cosmos,
    compose,
    reflex_environment,
    runtime_token,
    settings_for,
    values,
)
from tests.unit.test_backend_connection import sse
from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble
from tests.unit.test_live_settings import DRAFTS, EVALUATION, GATE, INT_SHELL
from tests.unit.test_security import ORIGIN, TENANT, security, signing_key

__all__ = ["reflex_environment", "security", "signing_key"]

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
    live = compose_live_drafts(
        app, access, repository, sink, SystemClock(), notifications=sender, environment="INT"
    )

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


@pytest.mark.parametrize("invalid", ["scheme", "origin", "cookie", "authorization"])
def test_live_draft_pages_require_a_secure_unambiguous_handshake(desk, invalid):
    guard = desk.live.guard
    auth = desk.sign_in("Tester", TESTER)
    origin = (b"origin", ORIGIN.encode())
    cookie_header = (b"cookie", auth["Cookie"].encode())
    sent = [origin, cookie_header]
    extra = {"origin": origin, "cookie": cookie_header, "authorization": (b"authorization", b"")}
    if invalid in extra:
        sent.append(extra[invalid])
    scheme = "ws" if invalid == "scheme" else "wss"
    scope = {"type": "websocket", "scheme": scheme, "headers": sent}
    with pytest.raises(HTTPException) as refused:
        guard.connect("sid", {"QUERY_STRING": "token=page", "asgi.scope": scope})
    assert refused.value.status_code == 401
    with pytest.raises(HTTPException):
        guard.authorize("sid", "page")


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


@pytest.fixture
def console(monkeypatch):
    """Starts the whole live console, always on the same containers."""
    Cosmos.shared = {
        "configuration": CosmosStandIn(time.time),
        "configuration-audit": Sink(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": RecordsDouble(),
        "evaluation-audit": AuditDouble(),
    }
    actor = str(uuid4())

    @asynccontextmanager
    async def start(changes=DRAFTS, runtime=None):
        settings = settings_for(monkeypatch, INT_SHELL | EVALUATION | changes)
        managed = await compose(settings, registry=V2, runtime=runtime)
        async with lifecycle(managed.api, settings):
            state, origin = managed.api.state, settings.management_origin
            policy, expires = state.management_identity.policy, int(time.time()) + 300
            roles = (policy.manager_role, settings.test_role)
            person = Principal(actor, policy.tenant_id, expires, roles, display_name="Ada")
            ticket = state.management_identity.sessions.issue(person)
            auth = {
                "Cookie": f"{COOKIE}={ticket.cookie}",
                "Origin": origin,
                "X-CSRF-Token": ticket.csrf,
            }
            async with (
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=managed.api), base_url=origin, headers=auth
                ) as client,
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=managed.asgi), base_url=origin
                ) as outside,
            ):
                yield SimpleNamespace(
                    api=managed.api,
                    state=state,
                    auth=auth,
                    client=client,
                    outside=outside,
                    digest=state.management_identity.sessions.digest(ticket.cookie),
                    actor=Actor(actor, "Ada", editor=True, tester=False),
                )

    return start


def recovery_tasks():
    return [task for task in asyncio.all_tasks() if "DraftRecovery" in repr(task.get_coro())]


async def save_agent_name(client, name="Draft desk"):
    view = (await client.get(PATH)).json()
    agents = view["graph"]["agents"]
    agents[-1]["name"] = name
    saved = await client.put(PATH, json=command(view, graph=view["graph"]))
    assert saved.status_code == 200, saved.text


def test_drafts_exist_only_while_the_setting_is_there(console):
    store = Cosmos.shared["configuration"]

    async def scenario():
        async with console() as on:
            live = store.items["active"]
            assert len(recovery_tasks()) == 1
            changed = await on.client.get(PATH)
            changed = command(changed.json(), conversationSettings=CHANGED)
            assert (await on.client.put(PATH, json=changed)).status_code == 200
            assert store.items["active"] == live
            for headers, status in (({}, 401), (on.auth, 403)):
                refused = await on.outside.put(PATH, headers=headers, json=changed)
                assert refused.status_code in {status, 403}
            assert "graph" not in (await on.outside.get(PATH)).text
        assert not recovery_tasks()
        kept = {key: item for key, item in store.items.items() if "draft" in key}
        store.queries.clear()
        async with console({}) as off:
            assert type(off.state.editor_services.guard) is ReflexEventGuard
            assert not [path for path in off.api.openapi()["paths"] if "draft" in path]
            assert not recovery_tasks() and (await off.client.get(PATH)).status_code == 404
            shown = await off.state.quality_runs(off.digest).overview(off.actor)
            assert (shown.target.kind, shown.draft) == ("live", None)
            assert not [query for query in store.queries if "draft" in str(query)]
        assert {key: store.items[key] for key in kept} == kept
        async with console() as again:
            (row,) = (await again.client.get(PATH + "/drafts")).json()["drafts"]
            assert row["mine"]

    asyncio.run(scenario())


async def scored(number):
    async with asyncio.timeout(10):
        while not Cosmos.shared["evaluation-records"].run(number).get("judgedAt"):  # noqa: ASYNC110 - any stored state
            await asyncio.sleep(0.01)


async def quality(app, wish, number):
    """Runs the dataset of `prepare_quality` on the draft or the live version."""
    page = app.state.quality_runs(app.digest, wish)
    shown = await page.overview(app.actor)
    assert shown.target.kind == wish
    await page.start(app.actor, shown.target, shown.parts.estimate.conversations)
    await scored(number)
    return await page.overview(app.actor)


async def prepare_quality(app):
    gate = JUDGE | {"gate": True, "appliesTo": "both"}
    await app.state.evaluation.save(app.actor, "judge", JUDGE_ID, gate, 0)
    await app.state.evaluation.save(app.actor, "dataset", DATASET_ID, DATASET, 0)


async def publish_draft(app):
    """Publishes as the page does, with a fresh check."""
    review = (await app.client.get(PATH + "/review")).json()
    (row,) = (await app.client.get(PATH + "/drafts")).json()["drafts"]
    body = command(review, action="publish", draftId=row["id"])
    return await app.client.put(PATH, headers={"If-Match": review["liveEtag"]}, json=body)


def test_tests_and_runs_use_the_frozen_copy_and_show_what_got_worse(console, monkeypatch):
    monkeypatch.setattr("management_app.services.judging.IDLE_SECONDS", 0.01)
    store, asked = Cosmos.shared["configuration"], []
    host = SimpleNamespace(app=None)

    async def names(revision):
        """What the runtime reads for a permit that names a version."""
        answer = await host.app.client.get(
            f"/v2/runtime/test-revisions/{revision}",
            headers={"Authorization": " ".join(("Bearer", runtime_token()))},
        )
        assert answer.status_code == 200, answer.text
        return [agent["name"] for agent in answer.json()["agents"]]

    async def runtime(request):
        """A runtime whose judge finds every answer of the draft wrong."""
        if request.url.path == "/v1/evaluation/judge":
            permit = jwt.decode(
                request.headers["X-Judge-Permit"], options={"verify_signature": False}
            )
            failed = permit["conversationId"] == "conversation-draft"
            verdict = {"outcome": "fail" if failed else "pass", "score": None, "turn": 1}
            return httpx.Response(200, json=verdict | {"reason": "Made up.", "model": "made-up"})
        permit = jwt.decode(
            json.loads(request.content)["permit"], options={"verify_signature": False}
        )
        revision = (permit.get("revision") or {}).get("id")
        asked.append(revision)
        kind = "draft" if revision and "Draft desk" in await names(revision) else "live"
        return sse(
            ("conversation", {"conversationId": f"conversation-{kind}"}),
            ("text.completed", {"messageId": "made-up-1", "text": "made-up answer"}),
        )

    async def scenario():
        async with console(runtime=httpx.MockTransport(runtime)) as app:
            host.app = app
            await prepare_quality(app)
            await save_agent_name(app.client)
            await quality(app, "live", 1)
            asked.clear()
            assert (await quality(app, "draft", 2)).comparison.labels == {0: "new"}
            case = DatasetCase(DatasetRef(id=DATASET_ID, version=1), 0)
            single = app.state.single_runs(app.digest, case)
            await single.start(app.actor, (await single.overview(app.actor)).draft)
            await scored(3)
            assert len(set(asked)) == 2 and all(name.startswith("test-copy-") for name in asked)
            review = (await app.client.get(PATH + "/review")).json()
            told = {"state": "failed", "required": False, "passed": 0, "total": 1}
            assert review["quality"] == told
            body = {"mode": "text", "requestId": "chosen", "revision": {"kind": "draft"}}
            ticket = await app.client.post("/v1/console/tickets", json=body)
            assert ticket.status_code == 200, ticket.text
            (copy,) = [item for key, item in store.items.items() if key.startswith("test-copy-")]
            assert "Draft desk" in await names(copy["id"])
            await save_agent_name(app.client, "Changed later")
            assert "Draft desk" in await names(copy["id"])
            review = (await app.client.get(PATH + "/review")).json()
            assert review["quality"]["state"] == "outdated"
            assert (await publish_draft(app)).status_code == 200

    asyncio.run(scenario())


def test_the_real_console_publishes_only_a_draft_that_passed(console, monkeypatch):
    monkeypatch.setattr("management_app.services.judging.IDLE_SECONDS", 0.01)
    store = Cosmos.shared["configuration"]

    async def runtime(request):
        """A runtime whose judge finds every answer right."""
        if request.url.path == "/v1/evaluation/judge":
            verdict = {"outcome": "pass", "score": None, "turn": 1}
            return httpx.Response(200, json=verdict | {"reason": "Made up.", "model": "made-up"})
        return sse(
            ("conversation", {"conversationId": "conversation-made-up"}),
            ("text.completed", {"messageId": "made-up-1", "text": "made-up answer"}),
        )

    def refused(answer):
        assert answer.status_code == 422, answer.text
        return [issue["code"] for issue in answer.json()["errors"]]

    async def scenario():
        async with console(DRAFTS | GATE, httpx.MockTransport(runtime)) as app:
            await prepare_quality(app)
            live = store.items["active"]
            current = await app.client.get("/v2/configuration")
            graph = (await app.client.get(PATH)).json()["graph"]
            graph["agents"][-1]["name"] = "Published directly"
            confirmed = {"X-Caller-Confirm-Platform-Rules": "confirmed"}
            headers = {"If-Match": current.headers["ETag"]} | confirmed
            direct = await app.client.put("/v2/configuration", headers=headers, json=graph)
            assert refused(direct) == ["quality_needs_draft"]
            await save_agent_name(app.client)
            assert refused(await publish_draft(app)) == ["quality_not_run"]
            assert store.items["active"] == live
            await quality(app, "draft", 1)
            await save_agent_name(app.client, "Changed after its run")
            assert refused(await publish_draft(app)) == ["quality_outdated"]
            assert store.items["active"] == live
            await quality(app, "draft", 2)
            assert (await publish_draft(app)).status_code == 200
            assert store.items["active"] != live

    asyncio.run(scenario())


def test_the_gate_starts_only_after_a_new_review_and_goes_with_its_setting(console):
    store = Cosmos.shared["configuration"]
    reviewed = fingerprint_of(values() | INT_SHELL | EVALUATION | DRAFTS, registry=V2)
    before = DRAFTS | {"CALLER_REVIEWED_FINGERPRINT": reviewed}

    async def publishes_without_a_run(name):
        async with console(before) as app:
            await save_agent_name(app.client, name)
            live = store.items["active"]
            assert (await publish_draft(app)).status_code == 200
            assert store.items["active"] != live

    async def scenario():
        await publishes_without_a_run("Before the gate")
        with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
            async with console(before | GATE):
                pass
        async with console(DRAFTS | GATE) as app:
            await save_agent_name(app.client, "With the gate")
            assert (await publish_draft(app)).status_code == 422
        await publishes_without_a_run("After the gate")

    asyncio.run(scenario())


@pytest.mark.parametrize("required", [True, False])
def test_a_writer_and_a_gate_that_disagree_stop_the_start(
    security, signing_key, validator, required
):
    access, repository = live_draft_store(
        security[0],
        CosmosStandIn(time.time),
        validator,
        environment_ref="live-fixture",
        signing_key=signing_key,
        audit_seconds=AUDIT_SECONDS,
        quality_required=required,
    )
    gate = QualityGate(lambda: None, required=not required)
    with pytest.raises(ValueError, match="^quality_policy_mismatch$"):
        compose_live_drafts(FastAPI(), access, repository, Sink(), SystemClock(), quality=gate)


def test_a_tester_uses_the_pages_without_getting_a_draft(console):
    async def scenario():
        async with console() as app:
            await save_agent_name(app.client)
            sessions = app.state.management_identity.sessions
            tenant, expires = app.state.management_identity.policy.tenant_id, int(time.time()) + 300
            ticket = sessions.issue(Principal(str(uuid4()), tenant, expires, (TESTER,)))
            tester = Actor(str(uuid4()), "Ben", editor=False, tester=True)
            app.client.headers.update(
                {"Cookie": f"{COOKIE}={ticket.cookie}", "X-CSRF-Token": ticket.csrf}
            )
            pages = (await app.client.get("/auth/session?page=overview")).json()["pages"]
            assert {"overview", "quality", "callers"} <= set(pages)
            page = app.state.quality_runs(sessions.digest(ticket.cookie))
            shown = await page.overview(tester)
            assert (shown.target.kind, shown.draft) == ("live", None)
            for path in ("", "/drafts", "/review"):
                assert (await app.client.get(PATH + path)).status_code == 403

    asyncio.run(scenario())


def test_a_waiting_audit_record_is_delivered_when_drafts_are_on_again(console, monkeypatch):
    store, sink = Cosmos.shared["configuration"], Cosmos.shared["configuration-audit"]

    def waiting():
        receipts = [item for key, item in store.items.items() if key.startswith(COMMAND_PREFIX)]
        return [item for item in receipts if not item.get("acknowledged")]

    async def refuse(**keywords):
        raise ConnectionError("made-up outage")

    async def scenario():
        with monkeypatch.context() as outage:
            async with console() as on:
                outage.setattr(sink, "create_item", refuse)
                await save_agent_name(on.client)
                assert len(waiting()) == 1
        async with console({}):
            assert len(waiting()) == 1
        async with console(), asyncio.timeout(10):
            while waiting():  # noqa: ASYNC110 - any stored state
                await asyncio.sleep(0.01)
        assert sink.documents

    asyncio.run(scenario())
