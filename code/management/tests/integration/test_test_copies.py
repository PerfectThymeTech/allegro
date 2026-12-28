"""A draft is tested only as a frozen copy: one editor, one session, gone afterwards."""

import asyncio
import copy
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from management_app import security as roles
from tests.conftest import live_partition
from tests.contract.test_drafts import command, draft_access, draft_host, publish
from tests.unit.test_permission_ordering import attempt
from tests.unit.test_security import ORIGIN, security, signing_key

__all__ = ["draft_access", "security", "signing_key"]
DRAFT = {"kind": "draft"}


@pytest.fixture(params=["memory", "container"])
def lab(request, draft_access, capability_graph, validator, signing_key):
    from management_app.adapters.configuration_repository import GuardedConfigurationRepository
    from management_app.adapters.draft_repository import DraftRepository
    from management_app.adapters.test_copies import DraftCopies
    from management_app.api.test_sessions import create_router
    from management_app.observability import Telemetry
    from management_app.security import COOKIE, TestPermitSigner
    from management_app.services.test_revisions import NamedRevisions, RevisionChoices

    access, env = draft_access, draft_access.authority
    # Other suites give options of the host instead of a store, and then use the one in memory.
    options = request.param if isinstance(request.param, dict) else {}
    if request.param == "container":
        env.container = live_partition(env)
    app, sink, harness = draft_host(
        access, capability_graph, validator, expect_pending=False, **options
    )
    store = GuardedConfigurationRepository(env.container, validator)
    copies = DraftCopies(access, DraftRepository(store, env.clock, 3600, 86400))
    telemetry = Telemetry("management", "local")

    class Audit:
        records, available = [], True

        async def record(self, record):
            if not self.available:
                raise RuntimeError("synthetic audit sink offline")
            self.records.append(record)
            return True

    class Relay:
        """Stands in for the runtime: `during` runs while the test session is open."""

        during = None

        async def run(self, socket, *, permit, validate_current, **_):
            if self.during is not None:
                await self.during(permit, validate_current)
            await socket.close(code=1000)

    audit, relay = Audit(), Relay()
    audit.records = []

    choices = RevisionChoices(store, audit, copies)
    app.include_router(
        create_router(
            identity=access.identity,
            signer=TestPermitSigner(
                issuer=ORIGIN + "/test-permits",
                audience="runtime-fixture",
                key_id="management-test-key",
                signing_key=signing_key,
                verification_keys={"management-test-key": signing_key.public_key()},
                utc_now=lambda: env.now,
                max_clock_skew_seconds=0,
            ),
            test_role="Configuration.Test",
            telemetry=telemetry,
            utc_now=lambda: env.now,
            monotonic=env.manual.now,
            max_clock_skew_seconds=0,
            relay=relay,
            choices=choices,
        )
    )

    with TestClient(app, base_url=ORIGIN) as client:

        class Lab:
            def signed_in(self, index=0, granted=("Configuration.Manager", "Configuration.Test")):
                ticket = access.identity.sessions.issue(replace(env.owners[index], roles=granted))
                return {
                    "Cookie": f"{COOKIE}={ticket.cookie}",
                    "Origin": ORIGIN,
                    "X-CSRF-Token": ticket.csrf,
                }

            def save(self, auth, change):
                view = client.get("/draft/v1", headers=auth).json()
                graph = {k: v for k, v in view["graph"].items() if k != "conversationSettings"}
                change(graph)
                saved = client.put("/draft/v1", headers=auth, json=command(view, graph=graph))
                assert saved.status_code == 200, saved.text

            def ticket(self, auth, revision=DRAFT, request="one"):
                body = {"mode": "text", "requestId": request, "revision": revision}
                return client.post("/v1/console/tickets", headers=auth, json=body)

            def session(self, auth, permit, request="one"):
                """Run a whole test session and return the code that closed it."""
                socket_headers = {k: v for k, v in auth.items() if k != "X-CSRF-Token"}
                with (
                    pytest.raises(WebSocketDisconnect) as closed,
                    client.websocket_connect(
                        ORIGIN.replace("https", "wss") + "/v1/console/sessions",
                        subprotocols=["caller.console.v1"],
                        headers=socket_headers,
                    ) as socket,
                ):
                    socket.send_json(
                        {"type": "authenticate", "permit": permit, "requestId": request}
                    )
                    socket.receive_json()
                return closed.value.code

            def digest(self, auth):
                return access.identity.sessions.digest(auth["Cookie"].split("=", 1)[1])

            def stored(self):
                return [key for key in env.container.items if key.startswith("test-copy-")]

        result = Lab()
        result.__dict__.update(
            access=access, audit=audit, client=client, choices=choices, env=env, relay=relay
        )
        result.__dict__.update(sink=sink)
        result.__dict__.update(store=store, copies=copies, content=NamedRevisions(store, copies))
        yield result
    harness.verify()
    telemetry.close()


def rename(name):
    def change(graph):
        graph["agents"][3]["name"] = name

    return change


def outcomes(lab):
    return [(item.outcome, item.reason_code) for item in lab.audit.records]


def test_a_session_runs_on_the_callers_own_frozen_draft_and_leaves_no_copy(lab):
    editor, other = lab.signed_in(0), lab.signed_in(1)
    lab.save(other, rename("Somebody else"))
    # An editor without a draft gets nothing, even while a colleague has one.
    refused = lab.ticket(editor)
    assert (refused.status_code, refused.json()["code"]) == (422, "test_revision_not_found")
    assert not lab.stored()
    lab.save(editor, rename("My draft"))
    issued = lab.ticket(editor)
    assert issued.status_code == 200, issued.text
    [identifier] = lab.stored()
    assert outcomes(lab) == [("denied", "test_not_found"), ("success", "test_allowed")]
    assert lab.audit.records[-1].revision_id == identifier
    assert "My draft" not in repr(lab.audit.records)
    seen = {}

    async def during(permit, validate_current):
        validate_current()
        seen["named"] = permit.revision
        seen["before"] = await lab.content.content(permit.revision.id)
        # The page asks with an id from the browser, so a colleague gets nothing for this one.
        seen["mine"] = [
            await lab.copies.mine(lab.digest(auth), permit.revision.id) for auth in (editor, other)
        ]

    lab.relay.during = during
    lab.save(editor, rename("Changed later"))
    assert lab.session(editor, issued.json()["permit"]) == 1000
    named, content = seen["named"], seen["before"]
    assert [stored is not None for stored in seen["mine"]] == [True, False]
    assert (named.id, named.fingerprint) == (identifier, content["policyHash"])
    assert content["agents"][3]["name"] == "My draft"
    # Gone with its session, the ticket can't start another one, and live is unchanged.
    assert not lab.stored()
    assert asyncio.run(lab.content.content(identifier)) is None
    lab.relay.during = None
    assert lab.session(editor, issued.json()["permit"]) == 1008
    live, _ = asyncio.run(lab.store.read_active())
    assert (live["revisionNumber"], live["agents"][3]["name"]) == (1, "agent-alpha")


def test_a_draft_behind_live_with_new_platform_rules_is_tested_and_one_with_problems_is_not(lab):
    editor, other = lab.signed_in(0), lab.signed_in(1)
    lab.save(editor, rename("Behind"))
    view = lab.client.get("/draft/v1", headers=editor).json()
    settings = {"voicePlatformRules": "Reviewed rules"}
    changed = command(view, conversationSettings=settings)
    assert lab.client.put("/draft/v1", headers=editor, json=changed).status_code == 200
    lab.save(other, rename("Published meanwhile"))
    review = lab.client.get("/draft/v1/review", headers=other).json()
    assert publish(lab.client, other, review).status_code == 200
    assert lab.client.get("/draft/v1", headers=editor).json()["updateRequired"]
    assert lab.ticket(editor).status_code == 200

    # A draft may be saved without this description, but not published.
    def incomplete(graph):
        graph["communities"][0]["routingDescription"] = ""

    before = lab.stored()
    lab.save(editor, incomplete)
    refused = lab.ticket(editor, request="two")
    assert (refused.status_code, refused.json()["code"]) == (422, "test_revision_rejected")
    assert outcomes(lab)[-1] == ("denied", "test_content_rejected")
    assert lab.stored() == before


def test_only_an_editor_on_a_host_with_drafts_may_test_one(lab, monkeypatch):
    lab.save(lab.signed_in(), rename("My draft"))
    monkeypatch.setattr(roles, "TESTER_ONLY_TESTS", True)
    tester = lab.ticket(lab.signed_in(granted=("Configuration.Test",)))
    assert (tester.status_code, tester.json()["code"]) == (403, "test_permission_denied")
    lab.choices._copies = None
    assert lab.ticket(lab.signed_in()).status_code == 503
    assert outcomes(lab) == [
        ("denied", "test_not_permitted"),
        ("error", "dependency_unavailable"),
    ]
    assert not lab.stored()


def test_a_copy_is_no_revision_and_no_draft(lab):
    editor = lab.signed_in()
    lab.save(editor, rename("My draft"))
    assert lab.ticket(editor).status_code == 200
    [identifier] = lab.stored()
    named = {"kind": "published", "revisionId": identifier}
    assert lab.ticket(editor, named, "two").status_code == 422
    view = lab.client.get("/draft/v1", headers=editor).json()
    load = command(view, action="load", revision=identifier, replace=True)
    assert lab.client.put("/draft/v1", headers=editor, json=load).status_code >= 400

    async def readers():
        assert await lab.store.read_revision(identifier) is None
        assert identifier not in {
            row["id"] for row in await lab.store.list_revisions(before=99, limit=20)
        }

    asyncio.run(readers())
    assert lab.stored() == [identifier]


def test_a_changed_or_expired_copy_is_not_read(lab):
    editor = lab.signed_in()
    lab.save(editor, rename("My draft"))
    lab.ticket(editor)
    [identifier] = lab.stored()
    stored = lab.env.container.items[identifier]
    intact = copy.deepcopy(stored)
    stored["revision"]["agents"][3]["prompt"] = "Changed in storage"
    with pytest.raises(ValueError):
        asyncio.run(lab.content.content(identifier))
    lab.env.container.items[identifier] = intact
    assert asyncio.run(lab.content.content(identifier))
    # No session came. Reads stop at the deadline, also before the storage has cleaned up.
    lab.env.advance(timedelta(minutes=14).total_seconds())
    editor = lab.signed_in()
    assert asyncio.run(lab.copies.mine(lab.digest(editor), identifier))
    lab.env.advance(timedelta(minutes=1).total_seconds())
    assert asyncio.run(lab.content.content(identifier)) is None
    assert asyncio.run(lab.copies.mine(lab.digest(editor), identifier)) is None
    if lab.store.container.scans:
        assert lab.stored() == [identifier]


def test_a_missing_audit_record_leaves_no_copy(lab):
    editor = lab.signed_in()
    lab.save(editor, rename("My draft"))
    lab.audit.available = False
    assert lab.ticket(editor).status_code == 503
    assert not lab.stored()


def test_a_draft_session_ends_with_the_editor_role_and_deletes_the_copy(lab, monkeypatch):
    monkeypatch.setattr(roles, "TESTER_ONLY_TESTS", True)
    editor = lab.signed_in()
    lab.save(editor, rename("My draft"))
    permit = lab.ticket(editor).json()["permit"]

    async def during(_, validate_current):
        validate_current()
        lab.env.revoke(lab.env.owners[0])
        validate_current()
        pytest.fail("the session went on without the editor role")

    lab.relay.during = during
    assert lab.session(editor, permit) == 1008
    assert not lab.stored()


def test_a_broken_session_deletes_the_copy(lab):
    editor = lab.signed_in()
    lab.save(editor, rename("My draft"))
    permit = lab.ticket(editor).json()["permit"]

    async def during(*_):
        raise RuntimeError("synthetic failure")

    lab.relay.during = during
    assert lab.session(editor, permit) == 1011
    assert not lab.stored()


def test_a_draft_reaches_only_tools_that_live_allows_and_nobody_blocked(
    lab, capability_graph, validator
):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.observability import Telemetry
    from management_app.services.capability_gateway import CapabilityGateway, GatewayError
    from management_app.services.capability_policy import CapabilityPolicy

    editor = lab.signed_in()

    def grant(graph):
        given = graph["agents"][3]["capabilityAssignments"][0] | {"agentId": "agent-beta"}
        graph["agents"][4]["capabilityAssignments"] = [given]

    lab.save(editor, grant)
    assert lab.ticket(editor).status_code == 200
    [identifier] = lab.stored()
    calls = []

    async def execute(selected, **_):
        calls.append(selected.tool_id)
        return {"name": "Synthetic public result"}

    telemetry = Telemetry("management", "local")
    gateway = CapabilityGateway(
        repository=lab.store,
        policy=CapabilityPolicy(
            reviewed=ApprovedCapabilities.from_reviewed(capability_graph),
            destinations={"fixture-public-endpoint": "https://public.example.invalid/rpc"},
            detector=validator.detector,
        ),
        transport=SimpleNamespace(execute=execute),
        telemetry=telemetry,
        read_pinned=lab.content.pinned,
    )

    async def call(request, agent):
        deadline = datetime.now(UTC) + timedelta(seconds=10)
        fields = {"requestId": request, "agentId": agent, "deadlineAt": deadline}
        await gateway.execute(
            attempt(pinnedRevisionId=identifier, **fields), actor_id="runtime-fixture"
        )

    async def scenario():
        await call("allowed", "agent-alpha")
        with pytest.raises(GatewayError):
            await call("draft-only", "agent-beta")
        authority = await lab.store.read_authority()
        blocked = {"disabledToolIds": ["tool-public"]}
        empty = {"disabledConnectionIds": [], "revokedAssignments": []}
        await lab.store.revoke_capabilities(
            blocked | empty, if_match=authority["_etag"], actor_id="manager-fixture"
        )
        with pytest.raises(GatewayError):
            await call("blocked", "agent-alpha")

    asyncio.run(scenario())
    telemetry.close()
    assert calls == ["tool-public"]
    assert json.dumps(lab.env.container.items["active"]).count(identifier) == 0
