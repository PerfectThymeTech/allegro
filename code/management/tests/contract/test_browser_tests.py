"""Browser-test tickets and raw WebSockets must use verified cookie/Origin permission."""

import asyncio
import base64
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


def test_owned_manager_relay_enforces_stable_actor_and_five_occupied_slots(editor_host_factory):
    import asyncio
    import ssl
    from uuid import uuid4

    import httpx
    from websockets.asyncio.client import connect
    from websockets.exceptions import ConnectionClosed

    from tests.conftest import configuration_graph_document

    actors = tuple("manager-" + str(number) for number in range(1, 7))
    with editor_host_factory(
        graph=configuration_graph_document(), identities=actors, mode="local"
    ) as host:
        trust = ssl.create_default_context(cafile=host["certificate"])

        async def scenario():
            sockets = []

            async def message_of(socket, kind):
                """Read until a message of this kind, skipping audio credits and agent changes."""
                while True:
                    value = json.loads(await asyncio.wait_for(socket.recv(), 5))
                    if value["type"] == kind:
                        return value
                    assert value["type"] in {"audio.credit", "agent.changed"}

            async def begin(actor, *, mode="speech", new_cookie=False):
                cookie = host["sessions"][actor][0]
                async with httpx.AsyncClient(
                    base_url=host["management"],
                    verify=trust,
                    trust_env=False,
                    timeout=1,
                    cookies={cookie["name"]: cookie["value"]},
                ) as client:
                    if new_cookie:
                        client.cookies.clear()
                        response = await client.get("/_test/login/" + actor)
                        assert response.status_code == 303
                    csrf = (await client.get("/auth/session")).json()["csrf"]
                    response = await client.post(
                        "/v1/console/tickets",
                        json={"mode": mode, "requestId": uuid4().hex},
                        headers={"Origin": host["ui"], "X-CSRF-Token": csrf},
                    )
                    assert response.status_code == 200
                    ticket = response.json()
                    cookie_header = "; ".join(
                        name + "=" + value for name, value in client.cookies.items()
                    )
                socket = await connect(
                    host["ui"].replace("https:", "wss:") + ticket["socketPath"],
                    ssl=trust,
                    origin=host["ui"],
                    subprotocols=["caller.console.v1"],
                    additional_headers={"Cookie": cookie_header},
                    proxy=None,
                    compression=None,
                    max_size=8192,
                    max_queue=1,
                    write_limit=12000,
                )
                sockets.append(socket)
                await socket.send(
                    json.dumps(
                        {
                            "type": "authenticate",
                            "permit": ticket["permit"],
                            "requestId": ticket["requestId"],
                        }
                    )
                )
                return socket

            try:
                first = await begin(actors[0])
                ready = json.loads(await asyncio.wait_for(first.recv(), 5))
                assert ready["type"] == "ready" and ready["agentId"] == "agent-welcome"
                denied = await begin(actors[0], mode="speech", new_cookie=True)
                with pytest.raises(ConnectionClosed) as failure:
                    await asyncio.wait_for(denied.recv(), 5)
                assert failure.value.rcvd.code == 1013
                assert failure.value.rcvd.reason == "manager_busy"
                await first.send(
                    json.dumps(
                        {
                            "type": "ping",
                            "sequence": 1,
                            "sessionId": ready["sessionId"],
                            "nonce": "original-still-owned",
                        }
                    )
                )
                assert (await message_of(first, "pong"))["nonce"] == "original-still-owned"
                active = [(first, ready, 2)]
                for actor in actors[1:5]:
                    socket = await begin(actor)
                    response = json.loads(await asyncio.wait_for(socket.recv(), 5))
                    assert response["type"] == "ready"
                    active.append((socket, response, 1))
                excess = await begin(actors[5])
                with pytest.raises(ConnectionClosed) as failure:
                    await asyncio.wait_for(excess.recv(), 5)
                assert failure.value.rcvd.code == 1013
                async with httpx.AsyncClient(verify=trust, trust_env=False, timeout=1) as client:
                    counts = (await client.get(host["runtime"] + "/_test/runtime-status")).json()
                    assert counts["occupied"] == 5 and counts["liveConnections"] == 5
                    for socket, response, sequence in active:
                        await socket.send(
                            json.dumps(
                                {
                                    "type": "stop",
                                    "sequence": sequence,
                                    "sessionId": response["sessionId"],
                                }
                            )
                        )
                        ended = await message_of(socket, "ended")
                        assert ended["cleanupStatus"] == "complete"
                    counts = (await client.get(host["runtime"] + "/_test/runtime-status")).json()
                    assert counts["occupied"] == 0 and counts["liveConnections"] == 5
                    # A text console session is one backend request per turn and keeps no slot.
                    text = await begin(actors[1], mode="text")
                    opened = await message_of(text, "ready")
                    assert opened["mode"] == "text" and opened["agentId"] == "agent-welcome"
                    # The open request brings the greeting as the first reply.
                    greeting = []
                    while True:
                        value = json.loads(await asyncio.wait_for(text.recv(), 10))
                        if value["type"] == "text.completed":
                            break
                        assert value["type"] == "text.delta", value
                        greeting.append(value["text"])
                    assert "".join(greeting).strip()
                    for sequence, content in ((1, "First question"), (2, "Second question")):
                        await text.send(
                            json.dumps(
                                {
                                    "type": "text.submit",
                                    "sequence": sequence,
                                    "sessionId": opened["sessionId"],
                                    "text": content,
                                }
                            )
                        )
                        # The reply streams in small deltas, as the live model sends it.
                        reply = []
                        while True:
                            value = json.loads(await asyncio.wait_for(text.recv(), 5))
                            if value["type"] == "text.completed":
                                break
                            if value["type"] == "text.delta":
                                reply.append(value["text"])
                            else:
                                assert value["type"] == "agent.changed", value
                        assert "".join(reply) == "Synthetic shared reply"
                    await text.send(
                        json.dumps(
                            {"type": "stop", "sequence": 3, "sessionId": opened["sessionId"]}
                        )
                    )
                    assert (await message_of(text, "ended"))["cleanupStatus"] == "complete"
                    counts = (await client.get(host["runtime"] + "/_test/runtime-status")).json()
                    # Both turns continued one stored conversation and left no slot behind.
                    assert counts["conversations"] == 1 and counts["occupied"] == 0
                    assert counts["liveConnections"] == 5
                    fault = await client.post(
                        host["runtime"] + "/_test/unknown-prepare/on",
                        headers={"Authorization": "Bearer synthetic-browser-workload"},
                    )
                    assert fault.status_code == 200
                    failed = await begin(actors[0])
                    with pytest.raises(ConnectionClosed) as failure:
                        await asyncio.wait_for(failed.recv(), 5)
                    # No model works, so the call ends before it is ready (feature 740).
                    assert failure.value.rcvd.code == 1000
                    assert failure.value.rcvd.reason == "service_unavailable"
                    # The failed request was closed at once, so it holds no slot.
                    unanswered = (
                        await client.get(host["runtime"] + "/_test/runtime-status")
                    ).json()
                    assert unanswered["occupied"] == 0
                    assert unanswered["modelRequests"] == counts["modelRequests"] + 1
                    fault = await client.post(
                        host["runtime"] + "/_test/unknown-prepare/off",
                        headers={"Authorization": "Bearer synthetic-browser-workload"},
                    )
                    assert fault.status_code == 200
                    again = await begin(actors[0])
                    assert json.loads(await asyncio.wait_for(again.recv(), 5))["type"] == "ready"
            finally:
                await asyncio.gather(*(socket.close() for socket in sockets))

        try:
            asyncio.run(scenario())
        except BaseException:
            # The runtime's own failure events name a refused start, which the socket close cannot.
            failures = [row for row in host["events"]() if row["outcome"] == "failure"]
            print({"runtime_failures": failures[-12:]})
            raise


@pytest.fixture
def browser_identity(security):
    from management_app.security import Principal

    identity, keys = security
    principal = Principal(
        "browser-test-manager",
        identity.policy.tenant_id,
        int(time.time()) + 900,
        (identity.policy.manager_role, "Configuration.Test"),
    )
    ticket = identity.sessions.issue(principal)
    application = FastAPI()

    @application.post("/ticket-authorization")
    async def authorize(request: Request):
        session = identity.require_test_manager(
            request, mutation=True, test_role="Configuration.Test"
        )
        return {"actor": session.principal.actor_id}

    with TestClient(application, base_url=identity.policy.origin) as client:
        yield client, identity, keys, ticket


def browser_headers(identity, ticket):
    return {
        "Origin": identity.policy.origin,
        "Cookie": identity.cookie_name + "=" + ticket.cookie,
        "X-CSRF-Token": ticket.csrf,
    }


def test_cookie_test_permission_needs_no_access_token_or_key_discovery(browser_identity):
    client, identity, keys, ticket = browser_identity
    response = client.post("/ticket-authorization", headers=browser_headers(identity, ticket))
    assert response.status_code == 200 and response.json() == {"actor": "browser-test-manager"}
    assert keys.calls == 0


def test_tester_only_tests_ships_off():
    from management_app import security

    assert security.TESTER_ONLY_TESTS is False


@pytest.mark.parametrize("switch", [False, True])
@pytest.mark.parametrize(
    "roles,allowed",
    [
        (("Configuration.Manager", "Configuration.Test"), {False: True, True: True}),
        (("Configuration.Test",), {False: False, True: True}),
        (("Configuration.Manager",), {False: False, True: False}),
        ((), {False: False, True: False}),
    ],
)
def test_console_roles_follow_the_tester_only_switch(
    ticket_api, monkeypatch, switch, roles, allowed
):
    from starlette.websockets import WebSocketDisconnect

    from management_app import security
    from management_app.page_registry import LEGACY, V2
    from management_app.security import Principal

    client, identity, _, _, clock, *_ = ticket_api
    monkeypatch.setattr(security, "TESTER_ONLY_TESTS", switch)
    for registry in (LEGACY, V2):
        pages = registry.allowed_pages(
            editor="Configuration.Manager" in roles,
            tester="Configuration.Test" in roles,
            tester_only_tests=switch,
        )
        assert ("test" in pages) is allowed[switch]
    ticket = identity.sessions.issue(
        Principal("role-mix", identity.policy.tenant_id, int(clock[0].timestamp()) + 900, roles)
    )
    headers = browser_headers(identity, ticket)
    expected = 200 if allowed[switch] else 403
    assert client.post("/ticket-authorization", headers=headers).status_code == expected

    # The shipped, unbound probe returns only local unavailability to testers, not admission.
    probe = client.get("/v1/console/recording-availability", headers=headers)
    assert probe.status_code == (200 if "Configuration.Test" in roles else 403)
    assert probe.headers["cache-control"] == "no-store"
    assert probe.json() == {"available": False}

    body = {"mode": "text", "requestId": "role-mix"}
    response = client.post("/v1/console/tickets", json=body, headers=headers)
    assert response.status_code == expected
    assert response.headers["cache-control"] == "no-store"
    if not allowed[switch]:
        problem = response.json()
        assert problem["code"] == "test_permission_denied"
        assert set(problem) == {"type", "title", "status", "code", "correlation_id"}

    headers.pop("X-CSRF-Token")
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(
            "wss://management.example.invalid/v1/console/sessions",
            subprotocols=["caller.console.v1"],
            headers=headers,
        ) as socket:
            assert allowed[switch], "unauthorized socket upgraded"
            socket.send_json(
                {
                    "type": "authenticate",
                    "permit": response.json()["permit"],
                    "requestId": body["requestId"],
                }
            )
            socket.receive_json()
    # Only a verified handoff reaches the fixture's unavailable relay.
    assert (closed.value.code, closed.value.reason) == (
        (1013, "test_unavailable") if allowed[switch] else (1008, "test_permission_denied")
    )


def test_tester_only_socket_rechecks_switch_after_ticket_issue(ticket_api, monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    from management_app import security
    from management_app.security import Principal

    client, identity, _, _, clock, *_ = ticket_api
    monkeypatch.setattr(security, "TESTER_ONLY_TESTS", True)
    principal = Principal(
        "tester-only",
        identity.policy.tenant_id,
        int(clock[0].timestamp()) + 900,
        ("Configuration.Test",),
    )
    headers = browser_headers(identity, identity.sessions.issue(principal))
    response = client.post(
        "/v1/console/tickets", json={"mode": "text", "requestId": "before-change"}, headers=headers
    )
    assert response.status_code == 200
    monkeypatch.setattr(security, "TESTER_ONLY_TESTS", False)
    headers.pop("X-CSRF-Token")
    with pytest.raises(WebSocketDisconnect) as denied:
        with client.websocket_connect(
            "wss://management.example.invalid/v1/console/sessions",
            subprotocols=["caller.console.v1"],
            headers=headers,
        ):
            pytest.fail("socket upgraded after tester-only access was withdrawn")
    assert denied.value.code == 1008


@pytest.mark.parametrize("switch", [False, True])
@pytest.mark.parametrize(
    "roles",
    [
        ("Configuration.Manager", "Configuration.Test"),
        ("Configuration.Manager",),
        ("Configuration.Test",),
        ("T",),
        (),
    ],
)
def test_configuration_access_still_requires_editor(browser_identity, monkeypatch, switch, roles):
    from fastapi import HTTPException

    from management_app import security
    from management_app.security import Principal

    _client, identity, _keys, _ticket = browser_identity
    monkeypatch.setattr(security, "TESTER_ONLY_TESTS", switch)
    ticket = identity.sessions.issue(
        Principal("role-mix", identity.policy.tenant_id, int(time.time()) + 900, roles)
    )
    for method in ("GET", "PUT"):
        request = Request(
            {
                "type": "http",
                "method": method,
                "scheme": "https",
                "path": "/v2/configuration",
                "query_string": b"",
                "headers": [
                    (key.lower().encode(), value.encode())
                    for key, value in browser_headers(identity, ticket).items()
                ],
                "server": ("management", 443),
            }
        )
        if identity.policy.manager_role in roles:
            assert asyncio.run(identity.require_manager(request)) == "role-mix"
        else:
            with pytest.raises(HTTPException) as refused:
                asyncio.run(identity.require_manager(request))
            assert refused.value.status_code == 403


@pytest.mark.parametrize(
    "fault",
    [
        "missing-origin",
        "null-origin",
        "foreign-origin",
        "missing-cookie",
        "csrf",
        "bearer",
        "logout",
        "role",
        "plaintext",
    ],
)
def test_browser_test_authorization_rejects_unverified_origin_cookie_role_or_transport(
    browser_identity, fault
):
    from management_app.security import Principal

    client, identity, keys, ticket = browser_identity
    headers = browser_headers(identity, ticket)
    if fault == "missing-origin":
        headers.pop("Origin")
    elif fault == "null-origin":
        headers["Origin"] = "null"
    elif fault == "foreign-origin":
        headers["Origin"] = "https://foreign.fixture.example"
    elif fault == "missing-cookie":
        headers.pop("Cookie")
    elif fault == "csrf":
        headers.pop("X-CSRF-Token")
    elif fault == "bearer":
        headers["Authorization"] = "Bearer synthetic-not-a-cookie"
    elif fault == "logout":
        identity.sessions.revoke(ticket.cookie)
    elif fault == "role":
        principal = Principal(
            "browser-test-manager",
            identity.policy.tenant_id,
            int(time.time()) + 900,
            (identity.policy.manager_role,),
        )
        ticket = identity.sessions.issue(principal)
        headers = browser_headers(identity, ticket)
    response = client.post(
        "http://management.example.invalid/ticket-authorization"
        if fault == "plaintext"
        else "/ticket-authorization",
        headers=headers,
    )
    assert response.status_code in {401, 403}
    assert keys.calls == 0


def permit_document():
    started = datetime(2026, 10, 30, 12, tzinfo=UTC)
    issued = started + timedelta(seconds=2)
    return {
        "iss": "https://management.example.invalid/test-permits",
        "aud": "runtime-fixture",
        "iat": int(issued.timestamp()),
        "exp": int(issued.timestamp()) + 30,
        "issuedAt": issued.isoformat().replace("+00:00", "Z"),
        "admissionStartedAt": started.isoformat().replace("+00:00", "Z"),
        "admissionDeadlineUtc": (started + timedelta(seconds=10))
        .isoformat()
        .replace("+00:00", "Z"),
        "tenantId": "tenant-fixture",
        "actorId": "manager-fixture",
        "mode": "speech",
        "managementSessionDigest": "1" * 64,
        "requestId": "request-fixture",
        "nonce": "2" * 64,
        "authExpiresAt": (started + timedelta(seconds=900)).isoformat().replace("+00:00", "Z"),
    }


def test_management_permit_preserves_runtime_claim_shape_and_original_deadline():
    from management_app.models.test_session import StartPermit, TicketRequest

    document = permit_document()
    permit = StartPermit.model_validate_json(json.dumps(document))
    assert permit.model_dump(mode="json", by_alias=True) == document
    assert permit.admission_deadline_utc - permit.admission_started_at == timedelta(seconds=10)
    assert len(permit.nonce_digest) == len(permit.actor_key) == 64
    assert (
        TicketRequest.model_validate_json('{"mode":"text","requestId":"request-fixture"}').mode
        == "text"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"admissionDeadlineUtc": "2026-10-30T12:00:12Z"},
        {"managementSessionDigest": ""},
        {"nonce": "foreign"},
        {"mode": "voice"},
        {"provider_url": "https://foreign.fixture.example"},
        {"iat": True},
    ],
)
def test_management_permit_rejects_reset_or_untrusted_claims(changes):
    from management_app.models.test_session import StartPermit

    with pytest.raises(ValueError):
        StartPermit.model_validate_json(json.dumps(permit_document() | changes))


@pytest.mark.parametrize(
    "field", ["tenantId", "actorId", "communityId", "revisionId", "providerUrl"]
)
def test_ticket_request_never_accepts_client_authority_fields(field):
    from management_app.models.test_session import TicketRequest

    with pytest.raises(ValueError):
        TicketRequest.model_validate_json(
            json.dumps({"mode": "text", "requestId": "request-fixture", field: "foreign"})
        )


def test_management_permit_is_parsed_identically_by_runtime_contract(monkeypatch):
    from pathlib import Path

    from management_app.models.test_session import StartPermit

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "backend/src"))
    from caller_runtime.domain.conversation import StartPermit as RuntimePermit

    encoded = json.dumps(permit_document())
    management, runtime = (
        StartPermit.model_validate_json(encoded),
        RuntimePermit.model_validate_json(encoded),
    )
    assert management.model_dump(mode="json", by_alias=True) == runtime.model_dump(
        mode="json", by_alias=True
    )
    assert (
        management.actor_key == runtime.actor_key
        and management.nonce_digest == runtime.nonce_digest
    )


@pytest.mark.parametrize(
    "field", ["permit", "prompt", "audio", "transcript", "messages", "provider_body"]
)
def test_console_snapshot_never_contains_content_or_permit(field):
    from management_app.models.test_session import ConsoleSnapshot

    with pytest.raises(ValueError):
        ConsoleSnapshot.model_validate_json(json.dumps({field: "synthetic-private-content"}))


def test_console_ready_requires_complete_trusted_session_and_revision_metadata():
    from management_app.models.test_session import ConsoleSnapshot

    with pytest.raises(ValueError):
        ConsoleSnapshot.model_validate_json('{"status":"ready","mode":"text"}')


@pytest.fixture
def permit_signer(signing_key):
    from management_app.models.test_session import StartPermit
    from management_app.security import TestPermitSigner

    permit = StartPermit.model_validate_json(json.dumps(permit_document()))
    clock = [permit.issued_at]
    signer = TestPermitSigner(
        issuer=permit.issuer,
        audience=permit.audience,
        key_id="management-test-key",
        signing_key=signing_key,
        verification_keys={"management-test-key": signing_key.public_key()},
        utc_now=lambda: clock[0],
        max_clock_skew_seconds=0,
    )
    return signer, permit, clock, signing_key


def test_fixed_signer_roundtrips_exact_claims_without_exposing_provider_credentials(permit_signer):
    import jwt

    signer, permit, clock, key = permit_signer
    raw = signer.sign(permit)
    assert jwt.get_unverified_header(raw) == {
        "alg": "RS256",
        "typ": "JWT",
        "kid": "management-test-key",
    }
    actual = signer.verify(
        raw,
        management_session_digest=permit.management_session_digest,
        tenant_id=permit.tenant_id,
        actor_id=permit.actor_id,
    )
    assert actual == permit and len(raw.encode()) <= 6144


@pytest.mark.parametrize(
    "fault",
    [
        "algorithm",
        "key-url",
        "unknown-key",
        "issuer",
        "audience",
        "cookie",
        "actor",
        "tenant",
        "deadline",
    ],
)
def test_fixed_signer_rejects_untrusted_key_claim_or_current_cookie_binding(permit_signer, fault):
    import jwt

    signer, permit, clock, key = permit_signer
    document = permit.model_dump(mode="json", by_alias=True)
    headers = {"kid": "management-test-key"}
    algorithm = "RS256"
    if fault == "algorithm":
        algorithm = "HS256"
    elif fault == "key-url":
        headers["jku"] = "https://foreign.fixture.example/keys"
    elif fault == "unknown-key":
        headers["kid"] = "foreign-key"
    elif fault in {"issuer", "audience"}:
        document["iss" if fault == "issuer" else "aud"] = "foreign-binding"
    elif fault == "deadline":
        clock[0] = permit.admission_deadline_utc
    raw = jwt.encode(
        document,
        "synthetic-hmac-key-not-used-by-verifier-32" if algorithm == "HS256" else key,
        algorithm=algorithm,
        headers=headers,
    )
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        signer.verify(
            raw,
            management_session_digest="3" * 64
            if fault == "cookie"
            else permit.management_session_digest,
            tenant_id="foreign-tenant" if fault == "tenant" else permit.tenant_id,
            actor_id="foreign-manager" if fault == "actor" else permit.actor_id,
        )


@pytest.fixture
def ticket_api(request, browser_identity, signing_key, monkeypatch):
    from management_app.api.test_sessions import create_router
    from management_app.observability import Telemetry
    from management_app.security import Principal, TestPermitSigner

    # The allowance for clock differences in seconds; `int` uses 1.
    skew = getattr(request, "param", 0)
    client, identity, keys, original_ticket = browser_identity
    clock, ticks = [datetime(2026, 10, 30, 12, tzinfo=UTC)], [0.0]
    monkeypatch.setattr(identity.sessions, "clock", lambda: clock[0].timestamp())
    ticket = identity.sessions.issue(
        Principal(
            "browser-test-manager",
            identity.policy.tenant_id,
            int(clock[0].timestamp()) + 900,
            (identity.policy.manager_role, "Configuration.Test"),
        )
    )
    signer = TestPermitSigner(
        issuer="https://management.example.invalid/test-permits",
        audience="runtime-fixture",
        key_id="management-test-key",
        signing_key=signing_key,
        verification_keys={"management-test-key": signing_key.public_key()},
        utc_now=lambda: clock[0],
        max_clock_skew_seconds=skew,
    )
    telemetry = Telemetry("management", "local")

    class Relay:
        delegate = None

        async def run(self, socket, **kwargs):
            if self.delegate is None:
                await socket.close(code=1013, reason="test_unavailable")
                return
            await self.delegate.run(socket, **kwargs)

    relay = Relay()
    client.app.state.test_relay = relay
    client.app.include_router(
        create_router(
            identity=identity,
            signer=signer,
            test_role="Configuration.Test",
            telemetry=telemetry,
            utc_now=lambda: clock[0],
            monotonic=lambda: ticks[0],
            max_clock_skew_seconds=skew,
            relay=relay,
            fetch_voices=lambda: client.app.state.fetch_voices(),
            choices=SimpleNamespace(
                check=lambda *args, **kwargs: client.app.state.choices.check(*args, **kwargs),
                record=lambda *args: client.app.state.choices.record(*args),
            ),
        )
    )
    client.app.state.fetch_voices = AsyncMock(
        return_value={
            "supportedVoices": [
                {"id": "marin", "language": "English"},
                {"id": "quartz", "language": "German"},
            ]
        }
    )
    try:
        yield client, identity, ticket, signer, clock, ticks, telemetry
    finally:
        telemetry.close()


@pytest.fixture
def earlier(ticket_api, validator, configuration_graph):
    """An earlier and a live revision in a store double, and the audit records of the tests."""
    from management_app.services.configuration_publication import publication
    from management_app.services.test_revisions import RevisionChoices

    first, *_ = publication(
        validator,
        configuration_graph,
        actor="private-author",
        previous=None,
        authority=None,
        note="private-note",
    )
    live, *_ = publication(
        validator, configuration_graph, actor="other", previous=first, authority=None
    )
    stored = {document["id"]: document for document in (first, live)}
    store = SimpleNamespace(
        read_revision=AsyncMock(side_effect=stored.get),
        read_active=AsyncMock(return_value=(live, "etag")),
        validator=validator,
    )
    audit = SimpleNamespace(record=AsyncMock(return_value=True))
    client = ticket_api[0]
    client.app.state.choices = RevisionChoices(store, audit)
    return SimpleNamespace(first=first, live=live, store=store, audit=audit)


def choose(ticket_api, revision, request_id="chosen", *, headers=None):
    client, identity, ticket, *_ = ticket_api
    return client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": request_id, "revision": revision},
        headers=headers or browser_headers(identity, ticket),
    )


def records(earlier):
    return [
        (record.outcome, record.reason_code, record.revision_id, record.actor_ref)
        for record in (call.args[0] for call in earlier.audit.record.await_args_list)
    ]


def test_an_earlier_revision_is_recorded_and_then_signed_with_its_fingerprint(
    ticket_api, earlier, monkeypatch, capsys
):
    from management_app.services.configuration_publication import runtime_projection

    client, identity, ticket, signer, *_ = ticket_api
    order, sign = [], signer.sign
    monkeypatch.setattr(signer, "sign", lambda claims: order.append("sign") or sign(claims))
    earlier.audit.record.side_effect = lambda record: order.append("audit") or True
    choice = {"kind": "published", "revisionId": earlier.first["id"]}
    response = choose(ticket_api, choice)
    assert response.status_code == 200 and order == ["audit", "sign"]
    claims = signer.verify(
        response.json()["permit"],
        management_session_digest=identity.sessions.digest(ticket.cookie),
        tenant_id=identity.policy.tenant_id,
        actor_id="browser-test-manager",
    ).model_dump(mode="json", by_alias=True)
    fingerprint = runtime_projection(earlier.first)["policyHash"]
    assert claims["revision"] == {"id": earlier.first["id"], "fingerprint": fingerprint}
    allowed = ("success", "test_allowed", earlier.first["id"], "browser-test-manager")
    assert records(earlier) == [allowed]
    # The same request again: the same ticket, and nothing new to record.
    assert choose(ticket_api, choice).json() == response.json()
    assert records(earlier) == [allowed]
    conflict = choose(ticket_api, choice | {"revisionId": earlier.live["id"]})
    assert (conflict.status_code, conflict.json()["code"]) == (409, "test_request_conflict")
    denied = ("denied", "request_rejected", earlier.live["id"], "browser-test-manager")
    assert records(earlier) == [allowed, denied]
    written = "".join(
        call.args[0].model_dump_json() for call in earlier.audit.record.await_args_list
    )
    assert "private-" not in written + "".join(capsys.readouterr())


def test_languages_and_voices_of_an_earlier_revision_count_as_published(
    ticket_api, earlier, configuration_graph
):
    from management_app.services.configuration_publication import publication

    validator = earlier.store.validator

    def offer(*voices):
        catalog = [{"id": voice, "language": language} for voice, language in voices]
        limits = {"maxOutputTokens": 4096}
        validator.remember_status({"supportedVoices": catalog, "limits": limits})

    def published(**settings):
        graph = configuration_graph | {"conversationSettings": settings}
        document, *_ = publication(
            validator, graph, actor="private-author", previous=None, authority=None
        )
        return document

    offer(("marin", "English"), ("nuri", "German"))
    german = {"expectedLanguage": "German", "languageVoices": {"German": "nuri"}}
    by_language, general = published(**german), published(voice="nuri")
    stored = {document["id"]: document for document in (by_language, general)}
    earlier.store.read_revision.side_effect = stored.get
    # The voice and its language left the catalog, and the live revision doesn't have them.
    offer(("marin", "English"))
    assert "conversationSettings" not in earlier.live
    for document in (by_language, general):
        choice = {"kind": "published", "revisionId": document["id"]}
        assert choose(ticket_api, choice, document["id"]).status_code == 200


def test_a_test_without_a_choice_reads_and_records_nothing(ticket_api, earlier):
    client, identity, ticket, signer, *_ = ticket_api
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "live"},
        headers=browser_headers(identity, ticket),
    )
    payload = response.json()["permit"].split(".")[1]
    assert "revision" not in json.loads(base64.urlsafe_b64decode(payload + "=" * 3))
    earlier.store.read_revision.assert_not_awaited()
    earlier.audit.record.assert_not_awaited()


@pytest.mark.parametrize(
    "case,status,code,outcome,reason",
    [
        ("unknown", 422, "test_revision_not_found", "denied", "test_not_found"),
        ("copy", 422, "test_revision_not_found", "denied", "test_not_found"),
        ("problems", 422, "test_revision_rejected", "denied", "test_content_rejected"),
        ("store", 503, "test_unavailable", "error", "dependency_unavailable"),
        ("draft", 503, "test_unavailable", "error", "dependency_unavailable"),
        ("draft-tester", 403, "test_permission_denied", "denied", "test_not_permitted"),
        ("application", 403, "test_permission_denied", "denied", "test_not_permitted"),
    ],
)
def test_a_refused_choice_gets_a_record_and_no_permit(
    ticket_api, earlier, signing_key, monkeypatch, case, status, code, outcome, reason
):
    from management_app.security import Principal
    from tests.unit.test_security import ACTOR, signed

    client, identity, ticket, signer, clock, *_ = ticket_api
    monkeypatch.setattr(signer, "sign", lambda claims: pytest.fail("a refused test is signed"))
    named, actor, headers = earlier.first["id"], "browser-test-manager", None
    if case == "unknown":
        named = "revision-" + "0" * 32
    elif case == "copy":
        named = "test-copy-" + "0" * 32
    elif case == "problems":
        issue = earlier.store.validator.detector.issue("agents", "private-problem", "graph")
        validator = SimpleNamespace(validate=lambda *args, **kwargs: [issue])
        monkeypatch.setattr(earlier.store, "validator", validator)
    elif case == "store":
        earlier.store.read_revision.side_effect = ConnectionError("private-store-detail")
    elif case == "draft-tester":
        actor = "only-tester"
        monkeypatch.setattr("management_app.security.TESTER_ONLY_TESTS", True)
        expires = int(clock[0].timestamp()) + 900
        roles = ("Configuration.Test",)
        principal = Principal(actor, identity.policy.tenant_id, expires, roles)
        headers = browser_headers(identity, identity.sessions.issue(principal))
    elif case == "application":
        actor = ACTOR
        expires = max(int(clock[0].timestamp()), int(time.time())) + 900
        claims = {"roles": ["Configuration.Test"], "idtyp": "app", "scp": "", "exp": expires}
        headers = {"Authorization": "Bearer " + signed(signing_key, **claims)}
    draft = case.startswith("draft")
    choice = {"kind": "draft"} if draft else {"kind": "published", "revisionId": named}
    response = choose(ticket_api, choice, headers=headers)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert "private" not in response.text
    assert records(earlier) == [(outcome, reason, None if draft else named, actor)]


def test_no_permit_is_signed_when_the_record_cannot_be_written(ticket_api, earlier, monkeypatch):
    signer = ticket_api[3]
    monkeypatch.setattr(signer, "sign", lambda claims: pytest.fail("signed without a record"))
    earlier.audit.record.side_effect = ConnectionError("private-audit-detail")
    response = choose(ticket_api, {"kind": "published", "revisionId": earlier.first["id"]})
    assert (response.status_code, response.json()["code"]) == (503, "test_unavailable")


def test_a_parallel_repeat_gets_the_same_ticket_and_one_record(ticket_api, earlier):
    from concurrent.futures import ThreadPoolExecutor

    async def slow(identifier):
        await asyncio.sleep(0.2)
        return earlier.first

    earlier.store.read_revision.side_effect = slow
    choice = {"kind": "published", "revisionId": earlier.first["id"]}
    with ticket_api[0], ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda _: choose(ticket_api, choice).json(), range(2)))
    assert answers[0] == answers[1] and "permit" in answers[0]
    assert len(records(earlier)) == 1


@pytest.mark.parametrize(
    "revision",
    [
        None,
        {},
        {"kind": "live"},
        {"kind": "published"},
        {"kind": "published", "revisionId": "../active"},
        {"kind": "draft", "revisionId": "revision-7"},
        {"kind": "draft", "owner": "someone-else"},
    ],
)
def test_a_malformed_choice_is_refused_without_a_record(ticket_api, earlier, revision):
    response = choose(ticket_api, revision)
    assert (response.status_code, response.json()["code"]) == (422, "invalid_test_request")
    earlier.audit.record.assert_not_awaited()


def test_the_voice_relay_refuses_a_runtime_that_runs_another_revision():
    from management_app.models.test_session import StartPermit
    from tests.unit.test_test_console import build_active_relay_case

    relay, *_, envelope = build_active_relay_case()
    for named, accepted in ((envelope["revisionId"], True), ("revision-other", False)):
        revision = {"revision": {"id": named, "fingerprint": "c" * 64}}
        permit = StartPermit.model_validate_json(json.dumps(permit_document() | revision))
        permit = permit.model_copy(update={"mode": "speech"})
        if accepted:
            assert relay._ready(json.dumps(envelope), permit).status == "ready"
        else:
            with pytest.raises(PermissionError):
                relay._ready(json.dumps(envelope), permit)


@pytest.mark.parametrize("record", [False, True])
def test_speech_ticket_binds_each_choice_to_request_and_cookie(ticket_api, record):
    client, identity, ticket, signer, *_ = ticket_api
    headers = browser_headers(identity, ticket)
    path = "/v1/console/tickets"
    body = {"mode": "speech", "requestId": "voice-one", "record": record}
    assert client.post(path, json=body, headers=headers | {"X-CSRF-Token": ""}).status_code == 403
    response = client.post(path, json=body, headers=headers)
    assert response.status_code == 200
    raw = response.json()["permit"]
    claims = signer.verify(
        raw,
        management_session_digest=identity.sessions.digest(ticket.cookie),
        tenant_id=identity.policy.tenant_id,
        actor_id="browser-test-manager",
    ).model_dump(mode="json", by_alias=True)
    if record:
        assert claims["recording"] == {"v": 1, "requested": True, "source": "test_lab"}
    else:
        assert "recording" not in claims
    assert client.post(path, json=body, headers=headers).json() == response.json()
    assert client.post(path, json=body | {"record": not record}, headers=headers).status_code == 409
    del body["record"]
    assert client.post(path, json=body, headers=headers).status_code == (409 if record else 200)


def test_speech_ticket_signs_a_catalog_choice_for_its_own_request(ticket_api):
    client, identity, ticket, signer, *_ = ticket_api
    headers = browser_headers(identity, ticket)
    path, catalog = "/v1/console/tickets", client.app.state.fetch_voices

    def claims(response):
        assert response.status_code == 200
        return signer.verify(
            response.json()["permit"],
            management_session_digest=identity.sessions.digest(ticket.cookie),
            tenant_id=identity.policy.tenant_id,
            actor_id="browser-test-manager",
        ).model_dump(mode="json", by_alias=True)

    plain = {"mode": "speech", "requestId": "own-voice"}
    assert "voice" not in claims(client.post(path, json=plain, headers=headers))
    # Without a pick, a start doesn't depend on the runtime's status.
    catalog.assert_not_awaited()
    for name, value, other in (("voice", "quartz", "marin"), ("language", "German", "English")):
        picked = {"mode": "speech", "requestId": f"picked-{name}"}
        response = client.post(path, json=picked | {name: value}, headers=headers)
        signed = claims(response)
        assert {key: signed[key] for key in ("voice", "language") if key in signed} == {name: value}
        again = client.post(path, json=picked | {name: value}, headers=headers)
        assert again.json() == response.json()
        for changed in ({name: other}, {}):
            conflict = client.post(path, json=picked | changed, headers=headers)
            assert conflict.status_code == 409
            assert conflict.json()["code"] == "test_request_conflict"


@pytest.mark.parametrize(
    "extra",
    [
        {"voice": "alloy"},
        {"voice": None},
        {"voice": 1},
        {"mode": "text", "voice": "marin"},
        {"language": "French"},
        {"language": "german"},
        {"language": None},
        {"language": 1},
        {"mode": "text", "language": "German"},
        {"voice": "marin", "language": "French"},
    ],
)
def test_ticket_refuses_a_choice_outside_the_catalog_or_a_voice_test(ticket_api, extra):
    client, identity, ticket, *_ = ticket_api
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "bad-voice"} | extra,
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_test_request"


@pytest.mark.parametrize("choice", [{"voice": "marin"}, {"language": "German"}])
def test_ticket_with_a_choice_needs_a_readable_catalog(ticket_api, choice):
    client, identity, ticket, *_ = ticket_api
    client.app.state.fetch_voices.side_effect = ConnectionError("private-runtime-detail")
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "no-catalog"} | choice,
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 503 and "private" not in response.text
    assert response.json()["code"] == "test_unavailable"


@pytest.mark.parametrize(
    "catalog_seconds,request_seconds,status,code",
    [(0.05, 10, 503, "test_unavailable"), (5, 0.2, 504, "test_deadline_exceeded")],
)
def test_a_slow_catalog_and_the_limit_of_the_request_are_told_apart(
    ticket_api, monkeypatch, catalog_seconds, request_seconds, status, code
):
    client, identity, ticket, *_ = ticket_api

    async def slow():
        await asyncio.sleep(3)
        pytest.fail("a limit must end the read")

    limit = asyncio.timeout_at
    monkeypatch.setattr("management_app.api.test_sessions.STATUS_SECONDS", catalog_seconds)
    monkeypatch.setattr(asyncio, "timeout_at", lambda when: limit(when - 10 + request_seconds))
    client.app.state.fetch_voices.side_effect = slow
    path, headers = "/v1/console/tickets", browser_headers(identity, ticket)
    body = {"mode": "speech", "requestId": "slow-catalog", "voice": "marin"}
    response = client.post(path, json=body, headers=headers)
    assert (response.status_code, response.json()["code"]) == (status, code)


def test_console_socket_refuses_a_permit_with_a_changed_voice(ticket_api):
    client, identity, ticket, *_ = ticket_api
    headers = browser_headers(identity, ticket)
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "changed", "voice": "marin"},
        headers=headers,
    )
    headers.pop("X-CSRF-Token")
    header, payload, signature = response.json()["permit"].split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    altered = json.dumps(claims | {"voice": "quartz"}, separators=(",", ":")).encode()
    payload = base64.urlsafe_b64encode(altered).rstrip(b"=").decode()
    relayed = client.app.state.test_relay.delegate = SimpleNamespace(run=AsyncMock())
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        headers=headers,
        subprotocols=["caller.console.v1"],
    ) as socket:
        socket.send_json(
            {
                "type": "authenticate",
                "requestId": "changed",
                "permit": ".".join((header, payload, signature)),
            }
        )
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 1008
    relayed.run.assert_not_awaited()


def test_recording_ticket_for_tester_application_is_bound_to_its_token(ticket_api, signing_key):
    from tests.unit.test_security import ACTOR, signed

    client, identity, ticket, signer, clock, *_ = ticket_api
    token = signed(
        signing_key,
        roles=["Configuration.Test"],
        idtyp="app",
        scp="",
        exp=max(int(clock[0].timestamp()), int(time.time())) + 900,
    )
    headers = {"Authorization": "Bearer " + token}
    path = "/v1/console/tickets"
    body = {"mode": "speech", "requestId": "app-one", "record": True}
    mixed = headers | browser_headers(identity, ticket)
    assert client.post(path, json=body, headers=mixed).status_code in {401, 403}
    response = client.post(path, json=body, headers=headers)
    assert response.status_code == 200
    permit = signer.verify(
        response.json()["permit"],
        management_session_digest=hashlib.sha256(b"bearer\0" + token.encode()).hexdigest(),
        tenant_id=identity.policy.tenant_id,
        actor_id=ACTOR,
    )
    assert permit.recording.source == "test_lab"


@pytest.mark.parametrize(
    "extra",
    [
        {"record": "true"},
        {"record": 1},
        {"record": None},
        {"mode": "text", "record": True},
        {"mode": "text", "record": False},
        {"source": "quality_run"},
        {"runId": "1" * 32},
        {"ownerKey": "2" * 64},
        {"recording": {"requested": True}},
    ],
)
def test_recording_ticket_rejects_coercion_text_and_forged_authority(ticket_api, extra):
    client, identity, ticket, *_ = ticket_api
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "bad-choice", "record": True} | extra,
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 422


def test_relay_only_accepts_exact_recording_decisions_for_opted_in_speech():
    from management_app.models.test_session import StartPermit
    from tests.unit.test_test_console import build_active_relay_case

    relay, _, _, legacy, *_, envelope = build_active_relay_case()
    requested = StartPermit.model_validate_json(
        json.dumps(
            permit_document()
            | {
                "recording": {"v": 1, "requested": True, "source": "test_lab"},
            }
        )
    )
    try:
        assert relay._ready(json.dumps(envelope), legacy).status == "ready"
        with pytest.raises(PermissionError):
            relay._ready(json.dumps(envelope), requested)
        for decision in ({"active": False}, {"active": True, "id": "t_" + "a" * 32}):
            raw = json.dumps(envelope | {"recording": decision})
            assert relay._ready(raw, requested).status == "ready"
            with pytest.raises(PermissionError):
                relay._ready(raw, legacy)
        for invalid in (
            None,
            {"active": 0},
            {"active": True},
            {"active": False, "id": "bad"},
            {"active": True, "id": "https://invalid.example"},
            {"active": True, "id": "r_" + "a" * 32 + "_" + "b" * 32},
            {"active": False, "url": "private"},
        ):
            with pytest.raises(PermissionError):
                relay._ready(json.dumps(envelope | {"recording": invalid}), requested)
        run = StartPermit.model_validate_json(
            json.dumps(
                permit_document()
                | {
                    "recording": {
                        "v": 1,
                        "requested": True,
                        "source": "quality_run",
                        "runId": "a" * 32,
                        "ownerId": "owner",
                    }
                }
            )
        )
        decision = {"active": True, "id": "r_" + "a" * 32 + "_" + "c" * 32}
        assert relay._ready(json.dumps(envelope | {"recording": decision}), run).status == "ready"
        decision["id"] = "r_" + "b" * 32 + "_" + "c" * 32
        with pytest.raises(PermissionError):
            relay._ready(json.dumps(envelope | {"recording": decision}), run)
    finally:
        asyncio.run(relay.close())


def test_ticket_post_has_fixed_path_short_signed_scope_and_no_provider_credentials(ticket_api):
    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "request-one"},
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    result = response.json()
    assert set(result) == {
        "permit",
        "mode",
        "requestId",
        "socketPath",
        "expiresAt",
        "admissionDeadlineUtc",
    }
    assert result["socketPath"] == "/v1/console/sessions" and result["mode"] == "text"
    claims = signer.verify(
        result["permit"],
        management_session_digest=identity.sessions.digest(ticket.cookie),
        tenant_id=identity.policy.tenant_id,
        actor_id="browser-test-manager",
    )
    assert claims.admission_started_at == clock[0] and claims.admission_deadline_utc == clock[
        0
    ] + timedelta(seconds=10)
    assert claims.expires_epoch - claims.issued_epoch == 30
    assert claims.management_session_digest == identity.sessions.digest(ticket.cookie)
    assert result["permit"] not in json.dumps(telemetry.events)


def test_ticket_authorization_time_uses_original_receipt_deadline_not_new_budget(
    ticket_api, monkeypatch
):
    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    started = clock[0]
    authorize = identity.require_test_manager
    charged = []

    def delayed(request, **kwargs):
        if not charged:
            clock[0] += timedelta(seconds=7)
            ticks[0] += 7
            charged.append(True)
        return authorize(request, **kwargs)

    monkeypatch.setattr(identity, "require_test_manager", delayed)
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "delayed-request"},
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 200
    permit = signer.verify(
        response.json()["permit"],
        management_session_digest=identity.sessions.digest(ticket.cookie),
        tenant_id=identity.policy.tenant_id,
        actor_id="browser-test-manager",
    )
    assert (
        permit.admission_started_at == started
        and permit.admission_deadline_utc == started + timedelta(seconds=10)
    )
    assert permit.issued_at == started + timedelta(seconds=7)


def test_duplicate_ticket_delivery_never_resets_nonce_or_original_startup_time(ticket_api):
    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    body = {"mode": "text", "requestId": "same-request"}
    first = client.post("/v1/console/tickets", json=body, headers=browser_headers(identity, ticket))
    clock[0] += timedelta(seconds=2)
    ticks[0] += 2
    repeated = client.post(
        "/v1/console/tickets", json=body, headers=browser_headers(identity, ticket)
    )
    assert first.status_code == repeated.status_code == 200 and repeated.json() == first.json()
    clock[0] += timedelta(seconds=8)
    ticks[0] += 8
    expired = client.post(
        "/v1/console/tickets", json=body, headers=browser_headers(identity, ticket)
    )
    assert expired.status_code == 504
    assert expired.json()["code"] == "test_deadline_exceeded"


def test_ticket_late_authorization_never_signs_or_extends_startup(ticket_api, monkeypatch):
    from unittest.mock import Mock

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    authorize = identity.require_test_manager

    def delayed(request, **kwargs):
        clock[0] += timedelta(seconds=10)
        ticks[0] += 10
        return authorize(request, **kwargs)

    sign = Mock(wraps=signer.sign)
    monkeypatch.setattr(identity, "require_test_manager", delayed)
    monkeypatch.setattr(signer, "sign", sign)
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "late-request"},
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 504 and response.json()["code"] == "test_deadline_exceeded"
    sign.assert_not_called()


def test_ticket_rechecks_logout_before_signing_after_request_processing(ticket_api, monkeypatch):
    from unittest.mock import Mock

    from management_app.models.test_session import TicketRequest

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    parse = TicketRequest.model_validate_json

    def parse_and_revoke(content, **kwargs):
        result = parse(content, **kwargs)
        identity.sessions.revoke(ticket.cookie)
        return result

    sign = Mock(wraps=signer.sign)
    monkeypatch.setattr(TicketRequest, "model_validate_json", parse_and_revoke)
    monkeypatch.setattr(signer, "sign", sign)
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "revoked-request"},
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 401
    sign.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    ["missing-origin", "null-origin", "foreign-origin", "missing-cookie", "bearer", "plaintext"],
)
def test_raw_test_socket_denies_bad_origin_cookie_or_transport_before_upgrade(ticket_api, fault):
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    headers.pop("X-CSRF-Token")
    if fault == "missing-origin":
        headers.pop("Origin")
    elif fault == "null-origin":
        headers["Origin"] = "null"
    elif fault == "foreign-origin":
        headers["Origin"] = "https://foreign.fixture.example"
    elif fault == "missing-cookie":
        headers.pop("Cookie")
    elif fault == "bearer":
        headers["Authorization"] = "Bearer synthetic-client-token"
    with pytest.raises(WebSocketDisconnect) as failure:
        with client.websocket_connect(
            "ws://management.example.invalid/v1/console/sessions"
            if fault == "plaintext"
            else "wss://management.example.invalid/v1/console/sessions",
            subprotocols=["caller.console.v1"],
            headers=headers,
        ):
            pytest.fail("unverified_raw_socket_upgraded")
    assert failure.value.code == 1008


def test_raw_test_socket_verifies_first_permit_against_issued_cookie_before_any_relay(ticket_api):
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    issued = client.post(
        "/v1/console/tickets", json={"mode": "text", "requestId": "socket-request"}, headers=headers
    ).json()
    headers.pop("X-CSRF-Token")
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        assert socket.accepted_subprotocol == "caller.console.v1"
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": "foreign-request"}
        )
        with pytest.raises(WebSocketDisconnect) as failure:
            socket.receive_json()
        assert failure.value.code == 1008


def test_raw_test_socket_rejects_late_first_message_despite_unexpired_signed_permit(ticket_api):
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    issued = client.post(
        "/v1/console/tickets", json={"mode": "text", "requestId": "late-socket"}, headers=headers
    ).json()
    headers.pop("X-CSRF-Token")
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        clock[0] += timedelta(seconds=10)
        ticks[0] += 10
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": "late-socket"}
        )
        with pytest.raises(WebSocketDisconnect) as failure:
            socket.receive_json()
        assert failure.value.code == 1008


def test_signed_ticket_handoff_is_one_use_current_cookie_and_original_remaining_budget(ticket_api):
    import asyncio

    from fastapi import HTTPException
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    issued = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "handoff-request"},
        headers=headers,
    ).json()
    calls = []

    class Relay:
        async def run(self, socket, **kwargs):
            calls.append(kwargs)
            current = kwargs["validate_current"]()
            assert current.principal.actor_id == "browser-test-manager"
            assert 0 < kwargs["deadline"] - asyncio.get_running_loop().time() <= 8
            identity.sessions.revoke(ticket.cookie)
            with pytest.raises(HTTPException):
                kwargs["validate_current"]()
            await socket.close(code=1000, reason="controlled-finished")

    client.app.state.test_relay.delegate = Relay()
    clock[0] += timedelta(seconds=2)
    ticks[0] += 2
    headers.pop("X-CSRF-Token")
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": "handoff-request"}
        )
        with pytest.raises(WebSocketDisconnect) as ended:
            socket.receive_json()
        assert ended.value.code == 1000
    assert len(calls) == 1 and calls[0]["signed_permit"] == issued["permit"]
    assert calls[0]["permit"].admission_deadline_utc == clock[0] + timedelta(seconds=8)


def test_consumed_ticket_cannot_be_redelivered_or_relayed_again_with_still_valid_cookie(ticket_api):
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    body = {"mode": "text", "requestId": "consumed-request"}
    issued = client.post("/v1/console/tickets", json=body, headers=headers).json()
    calls = []

    class Relay:
        async def run(self, socket, **kwargs):
            kwargs["validate_current"]()
            calls.append(True)
            await socket.close(code=1000, reason="controlled-finished")

    client.app.state.test_relay.delegate = Relay()
    ws_headers = {key: value for key, value in headers.items() if key != "X-CSRF-Token"}
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=ws_headers,
    ) as socket:
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": body["requestId"]}
        )
        with pytest.raises(WebSocketDisconnect) as ended:
            socket.receive_json()
        assert ended.value.code == 1000
    assert client.post("/v1/console/tickets", json=body, headers=headers).status_code == 409
    with pytest.raises(WebSocketDisconnect) as rejected:
        with client.websocket_connect(
            "wss://management.example.invalid/v1/console/sessions",
            subprotocols=["caller.console.v1"],
            headers=ws_headers,
        ):
            pytest.fail("consumed_ticket_socket_upgraded")
    assert rejected.value.code == 1008 and calls == [True]


def test_ticket_gateway_uses_real_bounded_voice_relay_without_credential_echo(ticket_api):
    from starlette.websockets import WebSocketDisconnect

    from tests.unit.test_test_console import build_active_relay_case

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    (
        relay,
        fake_browser,
        runtime,
        permit,
        credentials,
        sent,
        displayed,
        relay_clock,
        relay_ticks,
        envelope,
    ) = build_active_relay_case()
    client.app.state.test_relay.delegate = relay
    headers = browser_headers(identity, ticket)
    issued = client.post(
        "/v1/console/tickets",
        json={"mode": "speech", "requestId": "real-relay-request"},
        headers=headers,
    ).json()
    headers.pop("X-CSRF-Token")
    received = []
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": "real-relay-request"}
        )
        ready = socket.receive_json()
        assert ready["type"] == "ready" and ready["mode"] == "speech"
        credit = socket.receive_json()
        received.append(credit)
        assert credit["type"] == "audio.credit" and credit["availableSamples"] == 480
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert socket.receive_json()["type"] == "ended"
        with pytest.raises(WebSocketDisconnect) as ended:
            socket.receive_json()
        assert ended.value.code == 1000
    assert json.loads(sent[0])["permit"] == issued["permit"]
    assert json.loads(sent[1])["type"] == "stop"
    assert "synthetic-workload-token" not in json.dumps(received)
    assert issued["permit"] not in json.dumps(received) + json.dumps(telemetry.events)
    assert client.portal is not None
    client.portal.call(relay.close)


def test_raw_gateway_pre_auth_is_two_per_verified_manager_and_releases_on_disconnect(ticket_api):
    from contextlib import ExitStack

    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "pending-request"},
        headers=headers,
    )
    assert response.status_code == 200
    headers.pop("X-CSRF-Token")
    with ExitStack() as stack:
        sockets = [
            stack.enter_context(
                client.websocket_connect(
                    "wss://management.example.invalid/v1/console/sessions",
                    subprotocols=["caller.console.v1"],
                    headers=headers,
                )
            )
            for _ in range(2)
        ]
        with pytest.raises(WebSocketDisconnect) as rejected:
            with client.websocket_connect(
                "wss://management.example.invalid/v1/console/sessions",
                subprotocols=["caller.console.v1"],
                headers=headers,
            ):
                pytest.fail("third_manager_pre_auth_socket_upgraded")
        assert rejected.value.code == 1013
        for socket in sockets:
            socket.close()
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as recovered:
        assert recovered.accepted_subprotocol == "caller.console.v1"
        recovered.close()


def test_raw_gateway_pre_auth_has_ten_global_slots_and_no_runtime_allocation(ticket_api):
    from contextlib import ExitStack

    from starlette.websockets import WebSocketDisconnect

    from management_app.security import Principal

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = []
    for number in range(6):
        scoped = identity.sessions.issue(
            Principal(
                "pre-auth-" + str(number),
                identity.policy.tenant_id,
                int(clock[0].timestamp()) + 900,
                (identity.policy.manager_role, "Configuration.Test"),
            )
        )
        current = browser_headers(identity, scoped)
        response = client.post(
            "/v1/console/tickets",
            json={"mode": "text", "requestId": "pre-" + str(number)},
            headers=current,
        )
        assert response.status_code == 200
        current.pop("X-CSRF-Token")
        headers.append(current)
    with ExitStack() as stack:
        sockets = [
            stack.enter_context(
                client.websocket_connect(
                    "wss://management.example.invalid/v1/console/sessions",
                    subprotocols=["caller.console.v1"],
                    headers=headers[number // 2],
                )
            )
            for number in range(10)
        ]
        with pytest.raises(WebSocketDisconnect) as failure:
            with client.websocket_connect(
                "wss://management.example.invalid/v1/console/sessions",
                subprotocols=["caller.console.v1"],
                headers=headers[5],
            ):
                pytest.fail("eleventh_pre_auth_socket_upgraded")
        assert failure.value.code == 1013 and client.app.state.test_relay.delegate is None
        for socket in sockets:
            socket.close()
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers[5],
    ) as recovered:
        assert recovered.accepted_subprotocol == "caller.console.v1"
        recovered.close()


def test_raw_gateway_logout_before_first_message_cannot_invoke_relay(ticket_api):
    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    issued = client.post(
        "/v1/console/tickets", json={"mode": "text", "requestId": "logout-pending"}, headers=headers
    ).json()
    calls = []

    class Forbidden:
        async def run(self, socket, **kwargs):
            calls.append(True)
            pytest.fail("revoked_cookie_invoked_relay")

    client.app.state.test_relay.delegate = Forbidden()
    headers.pop("X-CSRF-Token")
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        identity.sessions.revoke(ticket.cookie)
        socket.send_json(
            {"type": "authenticate", "permit": issued["permit"], "requestId": "logout-pending"}
        )
        with pytest.raises(WebSocketDisconnect) as rejected:
            socket.receive_json()
        assert rejected.value.code == 1008
    assert not calls


def test_raw_gateway_first_message_uses_only_remaining_signed_startup_budget(ticket_api):
    import time

    from starlette.websockets import WebSocketDisconnect

    client, identity, ticket, signer, clock, ticks, telemetry = ticket_api
    headers = browser_headers(identity, ticket)
    assert (
        client.post(
            "/v1/console/tickets",
            json={"mode": "text", "requestId": "nearly-expired"},
            headers=headers,
        ).status_code
        == 200
    )
    clock[0] += timedelta(seconds=9.95)
    ticks[0] += 9.95
    headers.pop("X-CSRF-Token")
    started = time.monotonic()
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        with pytest.raises(WebSocketDisconnect) as ended:
            socket.receive_json()
        assert ended.value.code == 1008
    assert time.monotonic() - started < 0.5


def issue_ticket(ticket_api, request_id):
    client, identity, ticket, *_ = ticket_api
    response = client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": request_id},
        headers=browser_headers(identity, ticket),
    )
    assert response.status_code == 200
    return {"type": "authenticate", "permit": response.json()["permit"], "requestId": request_id}


def pass_time(ticket_api, seconds):
    *_, clock, ticks, _telemetry = ticket_api
    clock[0] += timedelta(seconds=seconds)
    ticks[0] += seconds


def open_console(ticket_api, session=None):
    client, identity, ticket, *_ = ticket_api
    headers = browser_headers(identity, session or ticket)
    headers.pop("X-CSRF-Token")
    return client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    )


def refused_before_it_opens(ticket_api, session=None):
    with pytest.raises(WebSocketDisconnect) as refused:
        with open_console(ticket_api, session):
            pytest.fail("the connection opened")
    return (refused.value.code, refused.value.reason) == (1008, "test_permission_denied")


def sign_in(ticket_api, authentication, *, after=0):
    """Connect, wait, sign in and return the code and the reason of the close."""
    with open_console(ticket_api) as socket:
        time.sleep(after)
        socket.send_json(authentication)
        with pytest.raises(WebSocketDisconnect) as ended:
            socket.receive_json()
    return ended.value.code, ended.value.reason


@pytest.fixture
def started(ticket_api):
    """The requests whose start reached the relay."""
    requests = []

    class Relay:
        async def run(self, socket, *, permit, **kwargs):
            requests.append(permit.request_id)
            await socket.close(code=1000, reason="controlled-finished")

    ticket_api[0].app.state.test_relay.delegate = Relay()
    return requests


@pytest.mark.parametrize("ticket_api", [1], indirect=True)
@pytest.mark.parametrize("age", [8.9, 9.0, 9.5, 9.99])
def test_old_unused_ticket_never_blocks_the_next_start(ticket_api, started, age):
    issue_ticket(ticket_api, "broken-off")
    pass_time(ticket_api, age)
    following = issue_ticket(ticket_api, "next")
    # At 8.9 seconds, the old ticket has 0.1 seconds left, less than this start needs.
    assert sign_in(ticket_api, following, after=0.3) == (1000, "controlled-finished")
    assert started == ["next"]


@pytest.mark.parametrize("ticket_api", [1], indirect=True)
@pytest.mark.parametrize("age", [9.0, 9.5, 9.99, 10.5])
def test_ticket_whose_time_is_over_is_refused_also_beside_a_fresh_one(ticket_api, started, age):
    old = issue_ticket(ticket_api, "old")
    pass_time(ticket_api, age)
    assert refused_before_it_opens(ticket_api)
    fresh = issue_ticket(ticket_api, "fresh")
    assert sign_in(ticket_api, old) == (1008, "test_permission_denied")
    assert started == []
    assert sign_in(ticket_api, fresh) == (1000, "controlled-finished")
    assert started == ["fresh"]


@pytest.mark.parametrize("ticket_api", [1], indirect=True)
@pytest.mark.parametrize(
    "older,newer,limit",
    [(8.9, 0, 3), (8.5, 8, 1), (9.5, 4.5, 3)],
    ids=["0.1-and-9-left", "0.5-and-1-left", "last-second-and-4.5-left"],
)
def test_time_for_signing_in_is_the_longest_of_the_usable_tickets(
    ticket_api, started, monkeypatch, older, newer, limit
):
    issue_ticket(ticket_api, "older")
    pass_time(ticket_api, older - newer)
    following = issue_ticket(ticket_api, "newer")
    pass_time(ticket_api, newer)
    limits, timeout_at = [], asyncio.timeout_at

    def observed(deadline):
        limits.append(deadline - asyncio.get_running_loop().time())
        return timeout_at(deadline)

    monkeypatch.setattr(asyncio, "timeout_at", observed)
    assert sign_in(ticket_api, following) == (1000, "controlled-finished")
    # Opening the connection takes a moment of the limit.
    assert limits == [pytest.approx(limit, abs=0.4)]


@pytest.mark.parametrize("ticket_api", [1], indirect=True)
def test_ticket_of_another_session_of_the_same_person_does_not_count(ticket_api, started):
    from management_app.security import Principal

    _client, identity, _ticket, _signer, clock, *_ = ticket_api
    roles = (identity.policy.manager_role, "Configuration.Test")
    expires = int(clock[0].timestamp()) + 900
    other = identity.sessions.issue(
        Principal("browser-test-manager", identity.policy.tenant_id, expires, roles)
    )
    fresh = issue_ticket(ticket_api, "first-session")
    assert refused_before_it_opens(ticket_api, other)
    assert sign_in(ticket_api, fresh) == (1000, "controlled-finished")
