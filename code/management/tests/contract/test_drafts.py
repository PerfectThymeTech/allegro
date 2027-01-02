"""Synthetic draft access requires a bound browser session and current editor grant."""

import asyncio
import contextlib
import copy
import json
from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from reflex_base.config import get_config

from management_app.reflex_security import DraftEventGuard
from management_app.security import COOKIE, DraftAccess
from tests.conftest import live_partition
from tests.unit.test_security import ORIGIN
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


@pytest.fixture
def draft_access(security, draft_environments):
    identity, _ = security
    environment, _ = draft_environments
    identity.sessions.clock = environment.clock
    return DraftAccess(identity=identity, authority=environment)


# The harness constant and its only reader of real time (FR-009 teardown).
TEARDOWN_WATCHDOG_SECONDS = 10
TEARDOWN_CLOCK_SECONDS = 2 + 60 + 2


class OfflineSwitch:
    """A fixture-owned audit sink's outage switch; unlike `monkeypatch`, it lasts to teardown."""

    offline = False

    def check_offline(self):
        if self.offline:
            raise RuntimeError("synthetic audit sink offline")


def _idle(loop):
    now = loop.time()
    return not loop._ready and not any(
        not handle.cancelled() and handle.when() <= now for handle in loop._scheduled
    )


class TeardownHarness:
    """Runs a fixture's FR-009 teardown, disposes of its data and checks the expected outcome.

    While teardown runs, the manual clock jumps to its earliest due time whenever the loop has
    nothing else to do. A teardown that keeps the loop busy without waiting on the clock is cut
    off by the real-time watchdog, which reports `teardown_unknown`.
    """

    def __init__(self, recovery, manual, dispose, *, expect_pending):
        self.recovery = recovery
        self.manual = manual
        self.dispose = dispose
        self.expect_pending = expect_pending
        self.entered = False
        self.outcome = None
        self.count = None
        self.elapsed = None
        self.loop = None

    @contextlib.asynccontextmanager
    async def hosted(self):
        """Start the schedule on the scenario's loop; teardown runs on exit."""
        self.entered = True
        self.recovery.start()
        try:
            yield self.recovery
        finally:
            await self.teardown()

    async def teardown(self):
        from management_app.observability import draft_alert

        loop = self.loop = asyncio.get_running_loop()
        started = self.manual.now()
        task = loop.create_task(self.recovery.teardown())
        try:
            async with asyncio.timeout(TEARDOWN_WATCHDOG_SECONDS):
                while not task.done():
                    await asyncio.sleep(0)
                    if _idle(loop) and (due := self.manual.next_due()) is not None:
                        self.manual.advance(max(due - self.manual.now(), 0))
            self.outcome, self.count = task.result()
        except TimeoutError:
            draft_alert("teardown_unknown")
            self.outcome = "teardown_unknown"
            unfinished = {t for t in (task, self.recovery._task) if t is not None and not t.done()}
            for pending in unfinished:
                pending.cancel()
            if unfinished:
                await asyncio.wait(unfinished, timeout=TEARDOWN_WATCHDOG_SECONDS)
        except Exception:
            draft_alert("teardown_unknown")
            self.outcome = "teardown_unknown"
        finally:
            self.elapsed = self.manual.now() - started
            self.dispose()

    def finalize(self):
        """The fixture's finalizer: tear down on a fresh loop if no scenario did, then verify."""
        task = self.recovery._task
        unfinished = task is not None and self.outcome is None
        if self.outcome is None:
            self.recovery._task = None
            asyncio.run(self.teardown())
        if unfinished:
            pytest.fail("draft recovery started without completing teardown")
        self.verify()

    def verify(self):
        expected = "teardown_pending" if self.expect_pending else "teardown_clean"
        if self.outcome != expected:
            pytest.fail(f"draft teardown ended {self.outcome}, expected {expected}")
        if self.elapsed > TEARDOWN_CLOCK_SECONDS:
            pytest.fail(f"draft teardown took {self.elapsed} s of clock time")


def expects_pending(request):
    return request.node.get_closest_marker("teardown_pending") is not None


class HostedFixture(tuple):
    """A fixture's usual tuple, which also carries its teardown harness."""

    harness: TeardownHarness


def hosted(values, harness):
    result = HostedFixture(values)
    result.harness = harness
    return result


def draft_host(
    access, configuration_graph, validator, *, expect_pending, notifications=None, **options
):
    """The `draft_api` app: its lifespan shutdown runs only teardown, on the portal loop."""
    from management_app.adapters.audit_repository import DisposableAuditSink
    from management_app.adapters.configuration_repository import GuardedConfigurationRepository
    from management_app.adapters.draft_repository import DraftRepository
    from tests.conftest import compose_drafts
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    env = access.authority
    approval, quality = options.get("approval"), options.get("quality")
    writer = GuardedConfigurationRepository(
        env.container,
        validator,
        approval_required=approval is not None and approval.required,
        quality_required=quality is not None and quality.required,
    )
    asyncio.run(writer.initialize(configuration_graph, actor_id="fixture"))
    repo = DraftRepository(writer, env.clock, 3600, 86400)

    class DraftSink(AuditContainerDouble, DisposableAuditSink, OfflineSwitch):
        async def create_item(self, *, body, retry_write):
            self.check_offline()
            created = await super().create_item(body=body, retry_write=retry_write)
            self.documents[body["id"]]["_ts"] = int(env.clock())
            return created

    sink = DraftSink()
    sink.binding = env.binding

    def dispose():
        env.container.items.clear()
        env.container.pending_receipts.clear()
        getattr(env.container, "batches", []).clear()
        sink.documents.clear()

    @contextlib.asynccontextmanager
    async def lifespan(_):
        yield
        await harness.teardown()

    app = FastAPI(lifespan=lifespan)
    drafts = compose_drafts(
        app, access, repo, sink, env.manual, notifications=notifications, **options
    )
    assert drafts.guard.access is access
    harness = TeardownHarness(drafts.recovery, env.manual, dispose, expect_pending=expect_pending)
    return app, sink, harness


MEMORY_ONLY = pytest.mark.parametrize("draft_api", ["memory"], indirect=True)


@pytest.fixture(params=["memory", "container"])
def draft_api(request, draft_access, configuration_graph, validator):
    if request.param == "container":
        draft_access.authority.container = live_partition(draft_access.authority)
    app, sink, harness = draft_host(
        draft_access, configuration_graph, validator, expect_pending=expects_pending(request)
    )
    with TestClient(app, base_url=ORIGIN) as client:
        yield hosted((client, draft_access, sink), harness)
    # Checked here, not in the lifespan, so a failure never depends on how TestClient reports it.
    harness.verify()


def headers(access, index=0):
    ticket = access.identity.sessions.issue(access.authority.owners[index])
    return {"Cookie": f"{COOKIE}={ticket.cookie}", "Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}


def command(view, **fields):
    return {
        "operation": view["operation"],
        "version": view["version"],
        "liveEtag": view["liveEtag"],
        "action": "save",
        **fields,
    }


def draft_id(client, auth) -> str:
    """The ID of the user's open draft, or one that no draft has."""
    rows = client.get("/draft/v1/drafts", headers=auth).json().get("drafts", [])
    return next((row["id"] for row in rows if row["mine"]), "0" * 32)


def publish(client, auth, review, **extra):
    """Publish as the page does; without an ID, the user's open draft is the shown one."""
    extra.setdefault("draftId", draft_id(client, auth))
    return client.put(
        "/draft/v1",
        headers={"If-Match": review["liveEtag"]} | auth,
        json=command(review, action="publish", **extra),
    )


def test_publish_requires_exact_review_and_explicit_sensitive_confirmation(draft_api):
    from management_app.api.configuration import CONFIRMATION_HEADER

    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    empty = client.get(path, headers=auth).json()
    settings = {"voiceInstructions": "Reviewed voice", "voicePlatformRules": "Reviewed rules"}
    saved = client.put(path, headers=auth, json=command(empty, conversationSettings=settings))
    review = client.get(path + "/review", headers=auth).json()
    assert set(review["confirmations"]) == set(settings)
    assert publish(client, auth, saved.json()).status_code == 409
    assert publish(client, auth, review, graph=empty["graph"]).status_code == 422
    assert publish(client, auth, review).status_code == 422
    confirmed = auth | {CONFIRMATION_HEADER: "confirmed"}
    request = command(review, action="publish", draftId=draft_id(client, auth))
    assert client.put(path, headers=confirmed, json=request).status_code == 428
    for value, status in (("*", 422), ('"old"', 409), ('"one", "two"', 422)):
        assert publish(client, confirmed | {"If-Match": value}, review).status_code == status
    assert len(sink.documents) == 1
    store = access.authority.container
    store.authority_conflict = True
    result = publish(client, confirmed, review)
    assert result.status_code == 200 and result.json()["publishedRevision"] == 2
    assert result.headers["X-Audit-Status"] == "recorded"
    assert store.items["security-authority"]["admissionSequence"] == 1
    assert publish(client, confirmed, review).status_code == 409
    assert not client.get(path, headers=auth).json()["changes"]
    assert len(sink.documents) == 2
    assert (
        sink.documents["audit-" + store.items["active"]["revisionId"]]["action"]
        == "configuration.publish"
    )


def test_only_the_shown_draft_is_checked_and_published(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    path, check = "/draft/v1", "/draft/v1/review"

    def view():
        return client.get(path, headers=auth).json()

    def save(seconds):
        """Save, and return the ID and version that the page then shows."""
        body = command(view(), conversationSettings={"idleTimeoutSeconds": seconds})
        assert client.put(path, headers=auth, json=body).status_code == 200
        (row,) = client.get("/draft/v1/drafts", headers=auth).json()["drafts"]
        return {"draftId": row["id"], "version": view()["version"]}

    def checked(shown):
        return client.get(check, headers=auth, params=shown)

    first = save(45)
    discard = command(view(), action="discard", target="all", confirm="all")
    assert client.put(path, headers=auth, json=discard).status_code == 200
    older = save(55)
    refused = checked(first)
    assert refused.status_code == 409 and "changes" not in refused.json()
    second = save(65)
    assert second["draftId"] == older["draftId"] != first["draftId"]
    assert checked(older).status_code == 409
    # The Overview shows no draft, so it names none.
    assert checked({}).status_code == 200
    for field in second:
        assert checked({field: second[field]}).status_code == 422
    assert checked(second | {"draftId": [second["draftId"]] * 2}).status_code == 422
    assert checked(second | {"owner": "other"}).status_code == 403
    assert client.get(path, headers=auth, params=second).status_code == 403

    review = checked(second).json()
    before = copy.deepcopy(access.authority.container.items)
    audited = len(sink.documents)
    condition = {"If-Match": review["liveEtag"]} | auth
    body = command(review, action="publish")
    for extra, status in (({"draftId": first["draftId"]}, 409), ({}, 422)):
        result = client.put(path, headers=condition, json=body | extra)
        assert result.status_code == status
    assert access.authority.container.items == before and len(sink.documents) == audited
    result = client.put(path, headers=condition, json=body | {"draftId": second["draftId"]})
    assert result.status_code == 200 and result.json()["publishedRevision"] == 2
    # Now the user has no draft at all.
    assert checked(second).status_code == 409


@pytest.mark.parametrize("refused", [False, True])
def test_a_refused_update_names_the_refused_item(draft_api, validator, monkeypatch, refused):
    from management_app.adapters.configuration_repository import GuardedConfigurationRepository

    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    writer = GuardedConfigurationRepository(access.authority.container, validator)

    def release(graph):
        async def publish_live():
            _, etag = await writer.read_active()
            await writer.publish(graph, if_match=etag, actor_id="colleague")

        asyncio.run(publish_live())

    graph = client.get(path, headers=auth).json()["graph"]
    billing = graph["agents"][3] | {"agentId": "agent-billing", "name": "Billing desk"}
    graph["agents"].append(billing | {"enabled": False})
    release(graph)
    view = client.get(path, headers=auth).json()
    # An agent that is off needs no instructions.
    view["graph"]["agents"][5]["prompt"] = ""
    saved = client.put(path, headers=auth, json=command(view, graph=view["graph"]))
    assert saved.status_code == 200
    # Now live has a new first agent, and the agent without instructions is on.
    graph["agents"][5]["enabled"] = True
    graph["agents"].insert(0, billing | {"agentId": "agent-new", "name": "New first agent"})
    release(graph)
    review = client.get(path + "/review", headers=auth).json()
    assert review["updateRequired"] and review["graph"]["agents"][5]["name"] == "Billing desk"
    if refused:
        validate = validator.validate
        issues = [
            validator.detector.issue(path, "credential_literal_prohibited", "bearer_token")
            for path in ("agents[6].prompt", "agents[6].name")
        ]

        def refuse(graph, **keywords):
            """Refuse the updated draft: only it has the new agent and the empty instructions."""
            updated = len(graph["agents"]) == 7 and not graph["agents"][6]["prompt"]
            return issues if updated else validate(graph, **keywords)

        monkeypatch.setattr(validator, "validate", refuse)
    before = copy.deepcopy(access.authority.container.items)
    result = client.put(path, headers=auth, json=command(review, action="update", choices={}))
    assert result.status_code == 422
    errors = result.json()["errors"]
    paths = ["agents[6].prompt"] + ["agents[6].name"] * refused
    assert [error["path"] for error in errors] == paths
    names = [None, None] if refused else ["Billing desk"]
    assert [error.get("name") for error in errors] == names
    assert ("Billing desk" in result.text) is not refused and "agent-billing" not in result.text
    assert access.authority.container.items == before and len(sink.documents) == 1


def saved_review(client, auth):
    base = client.get("/draft/v1", headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put("/draft/v1", headers=auth, json=save).status_code == 200
    return client.get("/draft/v1/review", headers=auth).json()


@pytest.mark.parametrize(
    ("note", "stored"),
    [
        (None, None),
        (" \r\n\t\n ", None),
        (
            "  Clearer answers\r\n\r\nThe desk asks first.\r\n",
            "Clearer answers\n\nThe desk asks first.",
        ),
        # 1,000 characters outside the BMP: neither bytes nor UTF-16 units count.
        (" " + "\U0001f4de" * 1000 + "\n", "\U0001f4de" * 1000),
    ],
    ids=["without", "blank", "lines", "longest"],
)
def test_a_release_note_is_stored_only_when_there_is_one(draft_api, note, stored):
    client, access, _sink = draft_api
    auth = headers(access)
    review = saved_review(client, auth)
    extra = {} if note is None else {"note": note}
    assert publish(client, auth, review, **extra).status_code == 200
    items = access.authority.container.items
    record = items[items["active"]["revisionId"]]["publication"]
    assert record.get("releaseNote") == stored
    assert ("releaseNote" in record) == (stored is not None)


@pytest.mark.parametrize(
    ("note", "rules"),
    [
        ("n" * 1001, {"text_limit"}),
        ("Uses Bearer " + "synthetic-sensitive-candidate", {"bearer_token"}),
        ("n" * 1000 + " Bearer " + "synthetic-sensitive-candidate", {"text_limit", "bearer_token"}),
        ("before\x00after", {"schema"}),
        (["not text"], set()),
        (None, set()),
    ],
    ids=["too-long", "secret", "both", "nul", "list", "null"],
)
def test_a_refused_release_note_publishes_nothing_and_is_never_repeated(
    draft_api, note, rules, caplog
):
    client, access, sink = draft_api
    auth = headers(access)
    review = saved_review(client, auth)
    store = access.authority.container
    before = copy.deepcopy(store.items)
    result = publish(client, auth, review, note=note)
    assert result.status_code == 422
    errors = result.json().get("errors", [])
    assert {(error["path"], error["rule_id"]) for error in errors} == {
        ("releaseNote", rule) for rule in rules
    }
    assert store.items == before and len(sink.documents) == 1
    for text in ("synthetic-sensitive", "nnnn", "before", "not text"):
        assert text not in result.text + caplog.text
    # The refusal used nothing up: the same check still publishes.
    assert publish(client, auth, review, note="Corrected").status_code == 200


def test_a_release_note_that_no_store_can_encode_is_refused(draft_api):
    client, access, _sink = draft_api
    auth = headers(access)
    review = saved_review(client, auth)
    before = copy.deepcopy(access.authority.container.items)
    # The JSON escape is valid input, although the text it stands for can't be encoded.
    shown = draft_id(client, auth)
    body = json.dumps(command(review, action="publish", draftId=shown, note="before\ud800after"))
    sent = {"If-Match": review["liveEtag"], "Content-Type": "application/json"} | auth
    result = client.put("/draft/v1", headers=sent, content=body)
    assert result.status_code == 422 and "after" not in result.text
    assert access.authority.container.items == before


@pytest.mark.parametrize("action", ["save", "discard"])
def test_only_publishing_accepts_a_release_note(draft_api, action):
    client, access, _sink = draft_api
    auth = headers(access)
    saved_review(client, auth)
    base = client.get("/draft/v1", headers=auth).json()
    before = copy.deepcopy(access.authority.container.items)
    extra = {
        "save": {"conversationSettings": {"idleTimeoutSeconds": 50}},
        "discard": {"target": "all", "confirm": "all"},
    }[action]
    body = command(base, action=action, note="Synthetic note", **extra)
    assert client.put("/draft/v1", headers=auth, json=body).status_code == 422
    assert access.authority.container.items == before


def test_publish_rechecks_entitlement_at_commit_and_retains_draft(draft_api, monkeypatch):
    client, access, _ = draft_api
    auth = headers(access)
    path = "/draft/v1"
    empty = client.get(path, headers=auth).json()
    save = command(empty, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=save).status_code == 200
    review = client.get(path + "/review", headers=auth).json()
    decisions = iter([True, True, False])
    monkeypatch.setattr(access.authority, "authorized", lambda _: next(decisions, False))
    assert publish(client, auth, review).status_code in (401, 403)
    batches = access.authority.container.batches
    assert [len(batch) for batch in batches] == [4, 4, 1]
    assert batches[-1][0][1][0] == "draft-command-v1-" + save["operation"]
    assert batches[-1][0][1][1]["acknowledged"] is True


def test_a_role_lost_after_the_check_refuses_check_and_publish(draft_api, monkeypatch):
    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    empty = client.get(path, headers=auth).json()
    save = command(empty, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put(path, headers=auth, json=save).status_code == 200
    review = client.get(path + "/review", headers=auth).json()
    audited = len(sink.documents)
    with monkeypatch.context() as lost:
        lost.setattr(access.authority, "authorized", lambda _: False)
        assert publish(client, auth, review).status_code in (401, 403)
        assert client.get(path + "/review", headers=auth).status_code in (401, 403)
    assert len(sink.documents) == audited


def test_later_save_invalidates_review_without_losing_newer_work(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    path = "/draft/v1"
    base = client.get(path, headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    saved = client.put(path, headers=auth, json=save).json()
    review = client.get(path + "/review", headers=auth).json()
    newer = command(saved, conversationSettings={"idleTimeoutSeconds": 55})
    assert client.put(path, headers=auth, json=newer).status_code == 200
    assert publish(client, auth, review).status_code == 409
    current = client.get(path, headers=auth).json()
    assert current["revisionNumber"] == 1 and current["changes"][0]["after"] == 55
    assert len(sink.documents) == 2


@MEMORY_ONLY
def test_review_only_intersects_saved_targets_and_warning_failure_is_advisory(
    draft_api, monkeypatch
):
    from management_app.adapters import draft_repository

    client, access, _ = draft_api
    path = "/draft/v1"
    auth, peer = headers(access), headers(access, 1)
    for session, settings in (
        (auth, {"idleTimeoutSeconds": 45}),
        (peer, {"idleTimeoutSeconds": 50, "voiceInstructions": "Private peer text"}),
    ):
        save = command(client.get(path, headers=session).json(), conversationSettings=settings)
        assert client.put(path, headers=session, json=save).status_code == 200
    review = path + "/review"
    assert client.get(review + "?target=anything", headers=auth).status_code == 403
    result = client.get(review, headers=auth)
    assert result.json()["overlaps"] == ["Channel:conversationSettings:idleTimeoutSeconds"]
    assert "Private peer text" not in result.text
    assert access.authority.owners[1].actor_id not in result.text
    assert result.headers["cache-control"] == "private, no-store"

    shown = draft_id(client, auth)
    monkeypatch.setattr(draft_repository, "OVERLAP_SCAN_LIMIT", 1)
    body = client.get(review, headers=auth).json()
    assert body["overlapUnavailable"] and not body["blockers"] and not body["overlaps"]
    assert publish(client, auth, body, draftId=shown).status_code == 200


@pytest.mark.parametrize("path", ["/draft/v1", "/draft/v1/review"])
def test_reads_never_return_a_draft_that_expires_while_its_base_is_read(
    draft_api, monkeypatch, path
):
    from management_app.adapters.configuration_repository import GuardedConfigurationRepository

    client, access, _ = draft_api
    environment = access.authority
    auth = headers(access)
    save = command(
        client.get("/draft/v1", headers=auth).json(),
        conversationSettings={"idleTimeoutSeconds": 45, "voiceInstructions": "Private draft text"},
    )
    assert client.put("/draft/v1", headers=auth, json=save).status_code == 200
    environment.advance(3599)
    # A session that outlives the draft: only the draft's own deadline can refuse the read.
    owner = replace(environment.owners[0], expires_at=int(environment.clock()) + 3600)
    ticket = access.identity.sessions.issue(owner)
    auth = {"Cookie": f"{COOKIE}={ticket.cookie}", "Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}
    assert "Private draft text" in client.get(path, headers=auth).text
    read = GuardedConfigurationRepository.read_revision

    async def slow(self, identifier):
        document = await read(self, identifier)
        environment.advance(1)
        return document

    monkeypatch.setattr(GuardedConfigurationRepository, "read_revision", slow)
    result = client.get(path, headers=auth)
    assert result.status_code == 409
    assert "Private draft text" not in result.text


def test_closed_draft_commands_recheck_authority_and_never_publish(draft_api, configuration_graph):
    client, access, sink = draft_api
    auth = headers(access)
    view = client.get("/draft/v1", headers=auth).json()
    assert view["changes"] == [] and view["nextRevision"] == 2
    assert (
        client.put("/v2/configuration", headers=auth, json=configuration_graph).status_code == 404
    )
    assert client.get("/draft/v1?owner=other", headers=auth).status_code == 403
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    for extra in (
        {"owner": "other"},
        {"environment": "other"},
        {"graph": configuration_graph},
        {"action": "publish"},
        {"confirmed": True},
        {"operation": "wrong"},
        {"conversationSettings": {"unknown": "private"}},
        {
            "conversationSettings": {
                "voiceInstructions": "Bearer " + "synthetic-sensitive-candidate"
            }
        },
    ):
        result = client.put("/draft/v1", headers=auth, json=save | extra)
        assert result.status_code == 422
        assert "private" not in result.text and "sensitive-candidate" not in result.text
    for extra in ({"liveEtag": "*"}, {"version": "0" * 32}):
        assert client.put("/draft/v1", headers=auth, json=save | extra).status_code == 409
    for extra in (
        {"Origin": "https://other.invalid"},
        {"X-CSRF-Token": "wrong"},
        {"Authorization": "Bearer " + "runtime"},
    ):
        assert client.put("/draft/v1", headers=auth | extra, json=save).status_code == 403
    assert not sink.documents and len(access.authority.container.batches) == 1
    access.authority.revoke(access.authority.owners[0])
    assert client.put("/draft/v1", headers=auth, json=save).status_code in (401, 403)
    assert client.get("/draft/v1", headers=auth).status_code == 401


def test_duplicate_keys_and_cross_owner_versions_cannot_create_a_draft(draft_api):
    client, access, sink = draft_api
    first, peer = headers(access), headers(access, 1)
    view = client.get("/draft/v1", headers=first).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put("/draft/v1", headers=peer, json=save).status_code == 409
    duplicate = b'{"action":"save","action":"discard"}'
    assert client.put("/draft/v1", headers=first, content=duplicate).status_code == 422
    assert not sink.documents and len(access.authority.container.batches) == 1


def request_for(ticket, method="GET", *, origin=ORIGIN, query=b"", extra=()):
    headers = [(b"origin", origin.encode()), (b"cookie", f"{COOKIE}={ticket.cookie}".encode())]
    if method == "PUT":
        headers.append((b"x-csrf-token", ticket.csrf.encode()))
    return Request(
        {
            "type": "http",
            "scheme": "https",
            "method": method,
            "path": "/draft/v1",
            "query_string": query,
            "headers": [*headers, *extra],
        }
    )


def test_draft_scope_is_bound_to_owner_environment_and_session(draft_access, draft_environments):
    environment, other = draft_environments
    owner, peer = environment.owners
    sessions = draft_access.identity.sessions
    ticket = sessions.issue(owner)
    request = request_for(ticket)
    scope = draft_access.require(request)
    assert (scope.environment_ref, scope.tenant_id, scope.actor_id) == (
        environment.environment_ref,
        owner.tenant_id,
        owner.actor_id,
    )
    assert draft_access.require(request_for(ticket, "PUT"), expected=scope) == scope
    for change in (
        {"actor_id": peer.actor_id},
        {"tenant_id": "another-tenant"},
        {"environment_ref": other.environment_ref},
    ):
        with pytest.raises(HTTPException):
            draft_access.require(request, expected=replace(scope, **change))
    for principal in (peer, owner):
        with pytest.raises(HTTPException):
            draft_access.require(request_for(sessions.issue(principal)), expected=scope)
    environment.advance(timedelta(minutes=15))
    with pytest.raises(HTTPException):
        draft_access.recheck(scope)


def test_draft_requests_reject_untrusted_identity_and_forged_writes(
    draft_access, draft_environments
):
    environment, _ = draft_environments
    owner, peer = environment.owners
    sessions = draft_access.identity.sessions
    ticket = sessions.issue(owner)
    tester = sessions.issue(replace(owner, roles=("Conversation.Tester",)))
    for request in (
        request_for(tester),
        request_for(ticket, extra=[(b"authorization", b"Bearer " + b"runtime")]),
        request_for(ticket, "PUT", origin="https://other.invalid"),
        request_for(ticket, extra=[(b"origin", b"https://other.invalid")]),
        request_for(ticket, query=f"owner={peer.actor_id}".encode()),
        request_for(ticket, "PUT", extra=[(b"x-csrf-token", b"duplicate")]),
        request_for(replace(ticket, csrf=sessions.issue(peer).csrf), "PUT"),
        request_for(ticket, "DELETE"),
    ):
        with pytest.raises(HTTPException):
            draft_access.require(request)
    assert not environment.container.batches


def test_draft_authority_must_be_present_and_verifiable(draft_access, monkeypatch):
    environment = draft_access.authority
    ticket = draft_access.identity.sessions.issue(environment.owners[0])
    with pytest.raises(ValueError):
        DraftAccess(identity=draft_access.identity, authority=None)

    class Unbound:
        environment_ref = environment.environment_ref
        authorized = environment.authorized

    with pytest.raises(ValueError):
        DraftAccess(identity=draft_access.identity, authority=Unbound())

    def unavailable(principal):
        raise RuntimeError("private fixture failure")

    for check in (unavailable, lambda principal: None, lambda principal: "yes"):
        monkeypatch.setattr(environment, "authorized", check)
        with pytest.raises(HTTPException) as denied:
            draft_access.require(request_for(ticket))
        assert denied.value.status_code == 503
        assert "private" not in denied.value.detail
    monkeypatch.setattr(environment, "authorized", lambda principal: True)
    monkeypatch.setattr(environment, "environment_ref", "different")
    with pytest.raises(HTTPException):
        draft_access.require(request_for(ticket))


def test_regrant_before_any_request_still_requires_a_fresh_session(draft_access):
    environment = draft_access.authority
    owner = environment.owners[0]
    identity = draft_access.identity
    old = identity.sessions.issue(owner)
    request = request_for(old)
    guard = DraftEventGuard(access=draft_access)
    guard.connect("sid", {"QUERY_STRING": "token=tab", "asgi.scope": request.scope})
    scope = draft_access.require(request)
    environment.revoke(owner)
    environment.grants.add((owner.tenant_id, owner.actor_id))
    for attempt in (
        lambda: draft_access.require(request),
        lambda: draft_access.recheck(scope),
        lambda: guard.draft_scope("sid", "tab"),
    ):
        with pytest.raises(HTTPException) as denied:
            attempt()
        assert denied.value.status_code in (401, 403)
    assert "sid" not in guard._connections
    fresh = request_for(identity.sessions.issue(owner))
    assert draft_access.require(fresh).actor_id == owner.actor_id


def test_draft_socket_rechecks_entitlement_and_revokes_open_sessions(
    draft_access, draft_environments
):
    environment, _ = draft_environments
    owner, peer = environment.owners
    identity = draft_access.identity
    ticket = identity.sessions.issue(owner)
    other_tab = request_for(identity.sessions.issue(owner))
    peer_request = request_for(identity.sessions.issue(peer))
    request = request_for(ticket)
    guard = DraftEventGuard(access=draft_access)
    tester = identity.sessions.issue(replace(owner, roles=("Conversation.Tester",)))
    with pytest.raises(HTTPException):
        guard.connect(
            "tester", {"QUERY_STRING": "token=test", "asgi.scope": request_for(tester).scope}
        )
    assert not guard._owners and not guard._connections
    guard.connect("sid", {"QUERY_STRING": "token=tab", "asgi.scope": request.scope})
    scope = draft_access.require(request)
    assert guard.draft_scope("sid", "tab") == scope
    for sid, token in (("foreign", "tab"), ("sid", "foreign")):
        with pytest.raises(HTTPException):
            guard.draft_scope(sid, token)
    environment.revoke(owner)
    with pytest.raises(HTTPException):
        guard.request_headers("sid", "tab", mutation=True)
    assert "sid" not in guard._connections
    environment.grants.add((owner.tenant_id, owner.actor_id))
    with pytest.raises(HTTPException):
        guard.authorize("sid", "tab")
    with pytest.raises(HTTPException):
        draft_access.recheck(scope)
    with pytest.raises(HTTPException):
        draft_access.require(other_tab)
    assert draft_access.require(peer_request).actor_id == peer.actor_id
    assert not environment.container.batches


def test_a_denied_person_leaves_no_page_while_an_old_one_is_forgotten(
    draft_access, draft_environments
):
    environment, _ = draft_environments
    guard = DraftEventGuard(access=draft_access)
    guard.states = tuple
    owner = replace(environment.owners[0], expires_at=int(environment.clock()) + 86400)

    def connect(page, **changes):
        request = request_for(draft_access.identity.sessions.issue(replace(owner, **changes)))
        guard.connect(page, {"QUERY_STRING": f"token={page}", "asgi.scope": request.scope})

    def pages():
        return set(guard._owners)

    connect("old")
    guard.disconnect("old")
    old = pages()
    environment.manual.advance(get_config().redis_token_expiration + 1)
    with pytest.raises(HTTPException):
        connect("new", roles=("Conversation.Tester",))
    assert not pages()
    connect("old")
    guard.disconnect("old")
    with pytest.raises(HTTPException):
        connect("old", roles=("Conversation.Tester",))
    assert pages() == old
    environment.manual.advance(get_config().redis_token_expiration + 1)
    with pytest.raises(HTTPException):
        connect("old", roles=("Conversation.Tester",))
    assert not pages()


def test_draft_revocation_stays_in_its_environment_and_sign_out_stays_global(
    draft_access, draft_environments
):
    one, two = draft_environments
    owner = one.owners[0]
    identity = draft_access.identity
    other = DraftAccess(identity=identity, authority=two)
    old = request_for(identity.sessions.issue(owner))
    guards = DraftEventGuard(access=draft_access), DraftEventGuard(access=other)
    for guard in guards:
        guard.connect("sid", {"QUERY_STRING": "token=tab", "asgi.scope": old.scope})
    scopes = draft_access.require(old), other.require(old)

    # Revoking in one environment ends its sessions and sockets there and nowhere else.
    one.revoke(owner)
    with pytest.raises(HTTPException) as denied:
        draft_access.require(old)
    assert denied.value.status_code == 401
    with pytest.raises(HTTPException):
        guards[0].draft_scope("sid", "tab")
    assert "sid" not in guards[0]._connections
    assert other.require(old) == scopes[1] and guards[1].draft_scope("sid", "tab") == scopes[1]
    other.recheck(scopes[1])

    # A regrant with no request in between still refuses the old session there.
    one.grants.add((owner.tenant_id, owner.actor_id))
    for attempt in (lambda: draft_access.require(old), lambda: draft_access.recheck(scopes[0])):
        with pytest.raises(HTTPException) as denied:
            attempt()
        assert denied.value.status_code == 401
    fresh = request_for(identity.sessions.issue(owner))
    assert draft_access.require(fresh).actor_id == other.require(fresh).actor_id == owner.actor_id

    # A denial in the second environment, found on a request, is also local to it.
    two.grants.discard((owner.tenant_id, owner.actor_id))
    with pytest.raises(HTTPException) as denied:
        other.require(fresh)
    assert denied.value.status_code == 403
    two.grants.add((owner.tenant_id, owner.actor_id))
    assert draft_access.require(fresh).actor_id == owner.actor_id
    with pytest.raises(HTTPException):
        other.require(fresh)

    # Explicit sign-out stays global: the session ends in every environment.
    identity.sessions.revoke(old.cookies[COOKIE])
    with pytest.raises(HTTPException):
        other.require(old)
    with pytest.raises(HTTPException):
        guards[1].draft_scope("sid", "tab")
    identity.sessions.revoke_actor(owner)
    with pytest.raises(HTTPException):
        draft_access.require(fresh)
    assert not identity.sessions._scoped_revocations


@pytest.mark.parametrize("cause", ["current", "revoked", "expired"])
@pytest.mark.parametrize(
    "page", ["studio", "settings", "refresh", "review", "studio-save", "settings-save"]
)
def test_draft_response_is_not_retained_when_authorization_ends_during_an_await(
    draft_api, monkeypatch, page, cause
):
    from types import SimpleNamespace

    import httpx

    from management_app.security import SESSION_SECONDS
    from management_app.state import configuration_editor, drafts, settings
    from management_app.state.configuration_editor import ConfigurationEditorState
    from management_app.state.draft_review import DraftReviewState
    from management_app.state.drafts import DraftState
    from management_app.state.release_card import ReleaseCardState
    from management_app.state.settings import SettingsState
    from tests.contract.test_status_api import RUNTIME_BODY

    client, access, _ = draft_api
    env = access.authority
    saving = page.endswith("-save")
    ticket = access.identity.sessions.issue(env.owners[0])
    auth = {"Cookie": f"{COOKIE}={ticket.cookie}", "Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}
    view = client.get("/draft/v1", headers=auth).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    saved = client.put("/draft/v1", headers=auth, json=save)
    assert saved.status_code == 200
    body = client.get("/draft/v1/review" if page == "review" else "/draft/v1", headers=auth)
    assert body.status_code == 200 and body.json()["changes"]
    guard = DraftEventGuard(access=access)
    guard.connect("sid", {"QUERY_STRING": "token=tab", "asgi.scope": request_for(ticket).scope})

    def end_authorization():
        if cause == "revoked":
            env.revoke(env.owners[0])
        elif cause == "expired":
            env.advance(timedelta(seconds=SESSION_SECONDS + 1))

    async def request(sid, token, method, path="", **keywords):
        if path == "/v1/status":
            return httpx.Response(200, json={"status": RUNTIME_BODY if saving else None})
        if method == "PUT":
            result = client.put(path, headers=auth, json=keywords["graph"])
            assert result.status_code == 200
            end_authorization()
            return result
        if page in ("refresh", "review"):
            end_authorization()
        return httpx.Response(
            200,
            json=body.json(),
            headers={"ETag": view["liveEtag"]},
            request=httpx.Request(method, ORIGIN + path),
        )

    services = SimpleNamespace(
        request=request,
        guard=SimpleNamespace(authorize=lambda sid, token: guard.authorize("sid", "tab")),
        v2=False,
        reviewed=None,
        mcp_servers=False,
    )
    draft_state = DraftState(_reflex_internal_init=True)
    editor = SimpleNamespace(dirty=False, busy=False)

    async def editor_get_state(self, owner):
        if not saving:
            end_authorization()
        return draft_state

    async def draft_get_state(self, owner):
        return editor

    async def draft_services(self):
        return services

    for module in (configuration_editor, settings):
        monkeypatch.setattr(module, "personal_drafts", lambda services: True)
    for state_class in (ConfigurationEditorState, SettingsState):
        monkeypatch.setattr(state_class, "_services", lambda self: services)
        monkeypatch.setattr(state_class, "get_state", editor_get_state)
    monkeypatch.setattr(DraftState, "_services", draft_services)
    monkeypatch.setattr(DraftState, "get_state", draft_get_state)
    monkeypatch.setattr(drafts, "personal_drafts", lambda services: True)

    async def drain(events):
        async for _update in events:
            pass

    if saving:
        studio = page == "studio-save"
        state = (ConfigurationEditorState if studio else SettingsState)(_reflex_internal_init=True)
        asyncio.run(drain(state.load()))
        assert not state.error
        if studio:
            agent = state._draft.graph["agents"][0]["agentId"]
            state.edit_agent(agent, "prompt", "Synthetic unsaved prompt")
        else:
            state.set_idle("50")

        def adopted():
            held = (
                (state._draft.etag, state._settings) if studio else (state._revision, state._etag)
            )
            return copy.deepcopy((held, draft_state._views, draft_state.markers))

        before = adopted()
        asyncio.run(drain(state.save() if studio else state.publish()))
        shown = state.status if studio else state.message
        assert not state.busy
        if cause == "current":
            assert shown == "Draft saved" and adopted() != before
            return
        # The save committed while authorized, but its response is neither adopted nor shown.
        assert adopted() == before and "Draft saved" not in shown
        if studio:
            assert state._draft.graph["agents"][0]["prompt"] == "Synthetic unsaved prompt"
        else:
            assert state.idle == "50" and state.dirty
        assert "sid" not in guard._connections
        return
    if page == "studio":
        state = ConfigurationEditorState(_reflex_internal_init=True)
        asyncio.run(drain(state.load()))
        retained = state._draft is not None and state.authorized and state.loaded_revision
    elif page == "settings":
        state = SettingsState(_reflex_internal_init=True)
        asyncio.run(drain(state.load()))
        retained = bool(state._revision) and not state.error
    elif page == "refresh":
        asyncio.run(draft_state.refresh())
        retained = bool(draft_state.markers)
    else:
        review = DraftReviewState(_reflex_internal_init=True)
        review.selected, review.own, review.live = "a" * 32, True, "R1"
        review._view = {"version": view["version"]}
        states = {DraftState: draft_state, DraftReviewState: review}

        async def review_get_state(self, owner):
            return states.get(owner, editor)

        for owner in (DraftReviewState, ReleaseCardState):
            monkeypatch.setattr(owner, "get_state", review_get_state)
        card = ReleaseCardState(_reflex_internal_init=True)
        asyncio.run(drain(card.check()))
        retained = bool(card.result and card._versions) and not card.error
    if cause == "current":
        assert retained and draft_state.markers and draft_state.revision
        return
    assert not retained
    assert not draft_state.markers and not draft_state.revision and not draft_state._views
    assert "sid" not in guard._connections


def fill_pending(container, clock, count, owner="synthetic-owner"):
    from collections import OrderedDict

    from management_app.adapters.configuration_repository import COMMAND_PREFIX

    deadline = clock() + 3600
    container.pending_receipts[owner] = OrderedDict(
        (COMMAND_PREFIX + f"seed-{n:02d}", deadline) for n in range(count)
    )


@MEMORY_ONLY
@pytest.mark.teardown_pending
def test_capacity_refuses_every_mutation_once_without_reconciling(
    draft_api, validator, monkeypatch, caplog
):
    import copy
    import json
    import logging

    from management_app.adapters.configuration_repository import GuardedConfigurationRepository
    from management_app.adapters.draft_repository import DraftRepository
    from management_app.services.configuration_validation import GRAPH_FIELDS

    client, access, sink = draft_api
    env = access.authority
    auth, peer = headers(access), headers(access, 1)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    graph = copy.deepcopy(view["graph"])
    graph["agents"][3]["prompt"] = "synthetic saved draft"
    saved = client.put(path, headers=auth, json=command(view, graph=graph)).json()
    assert saved["changes"]
    fill_pending(env.container, env.clock, 24)

    async def reconcile(*args, **kwargs):
        raise AssertionError("reconciled a refused mutation")

    monkeypatch.setattr(DraftRepository, "command", reconcile)
    peer_view = client.get(path, headers=peer).json()
    review = client.get(path + "/review", headers=auth).json()
    shown = draft_id(client, auth)
    stored = copy.deepcopy(env.container.items)
    batches = len(env.container.batches)
    graph["agents"][3]["prompt"] = "synthetic refused edit"
    peer_graph = copy.deepcopy(peer_view["graph"])
    peer_graph["agents"][3]["prompt"] = "synthetic peer edit"
    attempts = [
        (auth, command(saved, graph=graph), {}),
        (peer, command(peer_view, graph=peer_graph), {}),
        (auth, command(saved, action="discard", target="all", confirm="all"), {}),
        (auth, command(review, action="publish", draftId=shown), {"If-Match": review["liveEtag"]}),
    ]
    with caplog.at_level(logging.ERROR, logger="management.events"):
        for who, body, extra in attempts:
            caplog.clear()
            result = client.put(path, headers=who | extra, json=body)
            assert result.status_code == 503
            assert result.json()["code"] == "configuration_unavailable"
            body = result.json()
            correlation = result.headers.get("X-Correlation-ID") or body.get("correlationId", "")
            disclosed = result.text.replace(correlation, "") if correlation else result.text
            assert "24" not in disclosed and "synthetic-owner" not in result.text
            alerts = [json.loads(record.getMessage()) for record in caplog.records]
            assert [alert["reason_code"] for alert in alerts] == ["overload"]
            assert set(alerts[0]) >= {"event", "reason_code", "correlation_id"}
            assert not any(
                owner.actor_id in record.getMessage()
                for owner in env.owners
                for record in caplog.records
            )
        assert env.container.items == stored and len(env.container.batches) == batches

        writer = GuardedConfigurationRepository(env.container, validator)

        async def rename():
            live, tag = await writer.read_active()
            live = {key: copy.deepcopy(value) for key, value in live.items() if key in GRAPH_FIELDS}
            live["agents"][3]["name"] = "Published elsewhere"
            assert await writer.publish(live, if_match=tag, actor_id="other")

        asyncio.run(rename())
        stale = client.get(path + "/review", headers=auth).json()
        assert stale["updateRequired"]
        stored = copy.deepcopy(env.container.items)
        caplog.clear()
        update = command(stale, action="update", choices={})
        result = client.put(path, headers=auth, json=update)
        assert result.status_code == 503
        assert [json.loads(r.getMessage())["reason_code"] for r in caplog.records] == ["overload"]
        assert env.container.items == stored


@pytest.mark.parametrize("name,fault", [("Kim Lee", None), ("", None), ("Kim Lee", "hanging")])
def test_publishing_a_draft_sends_one_notification(
    draft_access, configuration_graph, validator, name, fault
):
    from dataclasses import replace

    from management_app.adapters.notification_store import NotificationStore
    from management_app.services.notifications import Notifications
    from tests.notifications_double import Log, NotificationsDouble

    env = draft_access.authority
    env.owners = (replace(env.owners[0], display_name=name), *env.owners[1:])
    container = NotificationsDouble()
    service = Notifications(NotificationStore(container), Log())
    app, _sink, harness = draft_host(
        draft_access, configuration_graph, validator, expect_pending=False, notifications=service
    )
    with TestClient(app, base_url=ORIGIN) as client:
        auth = headers(draft_access)
        review = saved_review(client, auth)
        assert publish(client, auth, review, note="n" * 1001).status_code == 422
        client.portal.call(service.settle)
        assert container.calls == []
        container.hanging = fault == "hanging"
        published = publish(client, auth, review, note="Made-up note")
        assert published.status_code == 200 and published.json()["publishedRevision"] == 2
        assert publish(client, auth, review).status_code == 409
        client.portal.call(service.settle)
    harness.verify()
    events = list(container.documents.values())
    assert [(item["revision"], item["person"]) for item in events] == [(2, name)][: not fault]
    assert len(container.calls) == 1 and "Made-up note" not in str(events)
