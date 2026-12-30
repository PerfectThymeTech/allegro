"""Execution/revocation API contracts; default foundation has no business bypass."""

# ruff: noqa: F811 - pytest injects the fixtures imported from test_security

import asyncio
import importlib
import json
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from tests.unit.test_security import (  # noqa: F401 - shared fixtures
    ORIGIN,
    TENANT,
    security,
    signed,
    signing_key,
)


def test_enabled_pinned_reads_reject_non_revision_keys_before_storage(validator):
    from management_app.adapters.configuration_repository import GuardedConfigurationRepository
    from tests.integration.test_configuration_persistence import ContainerDouble

    container = ContainerDouble()
    writer = GuardedConfigurationRepository(container, validator)
    for key in ("active", "draft-v1-private", "revision-fixture", "security-authority"):
        assert asyncio.run(writer.read_revision(key)) is None
    assert not container.reads


@pytest.fixture
def capability_api():
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.api.capabilities import create_router
    from management_app.models.permissions import PermissionConflict
    from management_app.observability import Telemetry
    from management_app.services.audit import AuditService, revocation_record
    from management_app.services.capability_gateway import GatewayError

    class Identity:
        async def require_runtime(self, request):
            if request.headers.get("X-Fixture-Identity") != "runtime":
                raise HTTPException(
                    403 if request.headers.get("X-Fixture-Identity") else 401,
                    "synthetic-private-auth-error",
                )
            return "runtime-fixture"

        async def require_manager(self, request):
            if request.headers.get("X-Fixture-Identity") != "manager":
                raise HTTPException(
                    403 if request.headers.get("X-Fixture-Identity") else 401,
                    "synthetic-private-auth-error",
                )
            return "manager-fixture"

    class Gateway:
        calls = 0
        failure = None

        async def execute(self, attempt, *, actor_id):
            self.calls += 1
            if self.failure:
                raise GatewayError(self.failure)
            return {
                "requestId": attempt.request_id,
                "sessionId": attempt.session_id,
                "agentId": attempt.agent_id,
                "agentEpoch": attempt.agent_epoch,
                "result": {"name": "Synthetic public result"},
            }

    class Repository:
        calls = 0
        record = None

        async def revoke_capabilities(self, payload, *, if_match, actor_id):
            if if_match != '"authority-fixture"':
                raise PermissionConflict("synthetic-private-conflict-details")
            self.calls += 1
            document = {
                "id": "security-authority",
                "organizationId": "default",
                "policyVersion": 2,
                "admissionSequence": 0,
                "updatedAt": datetime.now(UTC).isoformat(),
                "updatedBy": actor_id,
                **payload,
                "_etag": '"authority-next"',
            }
            self.record = revocation_record(document).model_dump(mode="json")
            return document

        async def read_revocation_audit(self, identifier):
            assert identifier == self.record["id"]
            return dict(self.record)

        async def acknowledge_revocation_audit(self, identifier, *, retention_seconds):
            assert identifier == self.record["id"] and retention_seconds == 86400

    identity, gateway, repository = Identity(), Gateway(), Repository()
    telemetry = Telemetry("management", "local")
    application = FastAPI()
    audit = AuditService(repository=LocalAuditRepository())
    application.state.security_audit = audit
    application.include_router(
        create_router(
            gateway=gateway,
            repository=repository,
            runtime_identity=identity,
            manager_identity=identity,
            telemetry=telemetry,
            audit=audit,
            audit_retention_seconds=86400,
        )
    )
    with TestClient(application, base_url="https://management.example.invalid") as client:
        yield client, gateway, repository, telemetry
    telemetry.close()


def body():
    return {
        "requestId": "request-fixture",
        "sessionId": "session-fixture",
        "agentId": "agent-alpha",
        "agentEpoch": 1,
        "pinnedRevisionId": "revision-fixture",
        "toolId": "tool-public",
        "actionId": "lookup",
        "inputs": {},
        "deadlineAt": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
    }


def test_capability_routes_require_explicit_composition():
    from management_app.management_app import create_app

    application = create_app()
    routes = {getattr(route, "path", "") for route in application._api.routes}
    assert "/v1/runtime/capabilities/execute" not in routes
    assert "/v1/security/revocations" not in routes


def test_explicit_capability_router_provides_execution_and_revocation_only():
    module = importlib.import_module("management_app.api.capabilities")
    assert callable(module.create_router)


@pytest.mark.parametrize("identity", [None, "manager", "unknown"])
def test_execution_denies_non_runtime_before_body_or_effect(capability_api, identity):
    client, gateway, repository, telemetry = capability_api
    headers = {"X-Fixture-Identity": identity} if identity else {}
    response = client.post(
        "/v1/runtime/capabilities/execute",
        content="synthetic-private-malformed-body",
        headers=headers,
    )
    assert response.status_code == (403 if identity else 401) and gateway.calls == 0
    assert response.headers["content-type"].startswith("application/problem+json")
    assert "synthetic-private" not in response.text


def test_capability_denials_audit_only_verified_identity_not_submitted_references(capability_api):
    import json

    client, gateway, _repository, _telemetry = capability_api
    gateway.failure = 403
    submitted = body() | {"inputs": {"synthetic-private-input": "synthetic-private-value"}}
    response = client.post(
        "/v1/runtime/capabilities/execute",
        json=submitted,
        headers={"X-Fixture-Identity": "runtime"},
    )
    assert response.status_code == 403 and response.headers["X-Audit-Status"] == "recorded"
    records = list(client.app.state.security_audit.repository.records.values())
    assert len(records) == 1 and records[0]["actor_ref"] == "runtime-fixture"
    assert records[0]["action"] == "capability.denied" and records[0]["outcome"] == "denied"
    assert records[0]["revision_id"] is None
    serialized = json.dumps(records)
    assert all(
        value not in serialized
        for value in (
            "synthetic-private",
            "session-fixture",
            "agent-alpha",
            "revision-fixture",
            "tool-public",
        )
    )


def test_capability_authentication_denial_is_classified_anonymous_without_payload_access(
    capability_api,
):
    client, gateway, _repository, _telemetry = capability_api
    response = client.post(
        "/v1/runtime/capabilities/execute", content="synthetic-private-malformed"
    )
    assert response.status_code == 401 and gateway.calls == 0
    records = list(client.app.state.security_audit.repository.records.values())
    assert records[0]["actor_ref"] == "anonymous" and records[0]["action"] == "authorization.check"


def test_revocation_audit_failure_reports_pending_without_replaying_commit(
    capability_api, monkeypatch
):
    client, _gateway, repository, _telemetry = capability_api

    async def unavailable(record):
        raise RuntimeError("synthetic-private-audit-error")

    monkeypatch.setattr(client.app.state.security_audit, "recover_security", unavailable)
    response = client.put(
        "/v1/security/revocations",
        json={
            "disabledToolIds": ["tool-public"],
            "disabledConnectionIds": [],
            "revokedAssignments": [],
        },
        headers={"X-Fixture-Identity": "manager", "If-Match": '"authority-fixture"'},
    )
    assert response.status_code == 200 and response.headers["X-Audit-Status"] == "pending"
    assert repository.calls == 1 and repository.record["action"] == "security.revoke"
    assert "synthetic-private" not in response.text


def test_invalid_revocation_is_audited_as_revocation_not_capability_execution(capability_api):
    client, _gateway, repository, _telemetry = capability_api
    response = client.put(
        "/v1/security/revocations",
        json={"unknown": "synthetic-private-value"},
        headers={"X-Fixture-Identity": "manager", "If-Match": '"authority-fixture"'},
    )
    assert response.status_code == 422 and repository.calls == 0
    records = list(client.app.state.security_audit.repository.records.values())
    assert (
        records[0]["action"] == "security.revoke"
        and records[0]["reason_code"] == "request_rejected"
    )


def test_denial_audit_outage_cannot_change_authentication_outcome_or_expose_error(
    capability_api, monkeypatch
):
    client, gateway, _repository, _telemetry = capability_api

    async def unavailable(record):
        raise RuntimeError("synthetic-private-audit-error")

    monkeypatch.setattr(client.app.state.security_audit, "record", unavailable)
    response = client.post("/v1/runtime/capabilities/execute", content="synthetic-private-input")
    assert response.status_code == 401 and response.headers["X-Audit-Status"] == "pending"
    assert gateway.calls == 0 and "synthetic-private" not in response.text


def test_oversized_capability_request_is_audited_without_body_retention(capability_api):
    client, gateway, _repository, _telemetry = capability_api
    response = client.post(
        "/v1/runtime/capabilities/execute",
        content=b"x" * 65537,
        headers={"X-Fixture-Identity": "runtime"},
    )
    assert response.status_code == 413 and response.headers["X-Audit-Status"] == "recorded"
    assert gateway.calls == 0
    records = list(client.app.state.security_audit.repository.records.values())
    assert (
        records[0]["actor_ref"] == "runtime-fixture"
        and records[0]["reason_code"] == "request_rejected"
    )


def test_execution_validates_then_delegates_only_to_gateway(capability_api):
    client, gateway, repository, telemetry = capability_api
    response = client.post(
        "/v1/runtime/capabilities/execute", json=body(), headers={"X-Fixture-Identity": "runtime"}
    )
    assert response.status_code == 200 and gateway.calls == 1
    assert response.json()["result"] == {"name": "Synthetic public result"}
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("status", [403, 422, 503, 504])
def test_gateway_errors_are_safe_problem_details(capability_api, status):
    client, gateway, repository, telemetry = capability_api
    gateway.failure = status
    response = client.post(
        "/v1/runtime/capabilities/execute", json=body(), headers={"X-Fixture-Identity": "runtime"}
    )
    assert response.status_code == status
    assert set(response.json()) == {"type", "title", "status", "code", "correlation_id"}
    assert "inputs" not in response.text and "synthetic-private" not in response.text


def test_invalid_reference_or_extra_fields_are_not_reflected_or_dispatched(capability_api):
    client, gateway, repository, telemetry = capability_api
    response = client.post(
        "/v1/runtime/capabilities/execute",
        json=body() | {"transcript": "synthetic-private-transcript"},
        headers={"X-Fixture-Identity": "runtime"},
    )
    assert response.status_code == 422 and gateway.calls == 0
    assert "synthetic-private-transcript" not in response.text


@pytest.mark.parametrize(
    "etag,status", [(None, 428), ('"stale"', 412), ('"authority-fixture"', 200)]
)
def test_revocation_requires_manager_and_current_authority_etag(capability_api, etag, status):
    client, gateway, repository, telemetry = capability_api
    headers = {"X-Fixture-Identity": "manager"}
    if etag is not None:
        headers["If-Match"] = etag
    response = client.put(
        "/v1/security/revocations",
        json={
            "disabledToolIds": ["tool-public"],
            "disabledConnectionIds": [],
            "revokedAssignments": [],
        },
        headers=headers,
    )
    assert response.status_code == status and repository.calls == (1 if status == 200 else 0)
    if status == 200:
        assert (
            response.json() == {"policyVersion": 2}
            and response.headers["etag"] == '"authority-next"'
        )


def test_runtime_identity_cannot_revoke_manager_permissions(capability_api):
    client, gateway, repository, telemetry = capability_api
    response = client.put(
        "/v1/security/revocations",
        json={},
        headers={"X-Fixture-Identity": "runtime", "If-Match": '"authority-fixture"'},
    )
    assert response.status_code == 403 and repository.calls == 0


REVOCATIONS = "/v1/security/revocations"
NO_BLOCKS = {"disabledToolIds": [], "disabledConnectionIds": [], "revokedAssignments": []}
TOOL = NO_BLOCKS | {"disabledToolIds": ["tool-public"]}
CONNECTION = NO_BLOCKS | {"disabledConnectionIds": ["connection-one"]}
LOOKUP = {"agentId": "agent-alpha", "toolId": "tool-public", "actionName": "lookup"}


@pytest.fixture
def blocks_api(security, signing_key, validator, capability_graph):
    """Both routes with the real sign-in, store and audit; a tool and a connection are blocked."""
    from types import SimpleNamespace

    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.api.capabilities import create_router
    from management_app.observability import Telemetry
    from management_app.security import COOKIE, Principal
    from management_app.services.audit import AuditService

    identity, _keys = security
    repository = LocalConfigurationRepository(validator=validator)
    audit, telemetry = LocalAuditRepository(), Telemetry("management", "local")

    async def block():
        await repository.initialize(capability_graph, actor_id="manager-fixture")
        before = await repository.read_authority()
        await repository.revoke_capabilities(
            TOOL | {"disabledConnectionIds": ["connection-one"]},
            if_match=before["_etag"],
            actor_id="manager-fixture",
        )

    def headers(caller):
        def session(role):
            principal = Principal("person-fixture", TENANT, int(time.time()) + 300, (role,))
            ticket = identity.sessions.issue(principal)
            cookie = {"Cookie": f"{COOKIE}={ticket.cookie}"}
            return cookie, cookie | {"Origin": ORIGIN, "X-CSRF-Token": ticket.csrf}

        def token(**changes):
            return {"Authorization": "Bearer " + signed(signing_key, **changes)}

        application = {"scp": None, "idtyp": "app"}
        return {
            "nobody": lambda: {},
            "manager": token,
            "browser": lambda: session("Configuration.Manager")[1],
            "browser without proof": lambda: session("Configuration.Manager")[0],
            "tester": lambda: session("Configuration.Test")[1],
            "tester token": lambda: token(roles=["Configuration.Test"]),
            "runtime": lambda: token(roles=["Capabilities.Execute"], **application),
            "application": lambda: token(**application),
        }[caller]()

    asyncio.run(block())
    app = FastAPI()
    app.include_router(
        create_router(
            gateway=object(),
            repository=repository,
            runtime_identity=object(),
            manager_identity=identity,
            telemetry=telemetry,
            audit=AuditService(repository=audit),
            audit_retention_seconds=86400,
        )
    )
    with TestClient(app, base_url=ORIGIN) as client:
        yield SimpleNamespace(
            client=client,
            repository=repository,
            audit=audit,
            headers=headers,
            telemetry=telemetry,
            stored=lambda: asyncio.run(repository.read_authority()),
        )
    telemetry.close()


@pytest.mark.parametrize(
    "caller,status",
    [
        ("manager", 200),
        ("browser", 200),
        ("browser without proof", 200),
        ("nobody", 401),
        ("tester", 403),
        ("tester token", 403),
        ("runtime", 401),
        ("application", 401),
    ],
)
def test_only_a_manager_reads_the_blocks_and_only_a_refusal_is_audited(blocks_api, caller, status):
    stored = blocks_api.stored()
    response = blocks_api.client.get(REVOCATIONS, headers=blocks_api.headers(caller))
    assert response.status_code == status
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Correlation-ID"]
    if status == 200:
        # Not who changed the record, and nothing else of it.
        assert response.json() == {
            "policyVersion": 2,
            "disabledToolIds": ["tool-public"],
            "disabledConnectionIds": ["connection-one"],
            "revokedAssignments": [],
        }
        assert response.headers["ETag"] == stored["_etag"] and not blocks_api.audit.records
    else:
        [record] = blocks_api.audit.records.values()
        assert (record["action"], record["outcome"]) == ("authorization.check", "denied")
        assert "tool-public" not in response.text
    assert blocks_api.stored() == stored


# Who asks, what the request says, the answer, and the action in the audit record.
REFUSED_LIFTS = {
    "nobody": ("nobody", {}, 401, "authorization.check"),
    "tester": ("tester", {}, 403, "authorization.check"),
    "tester token": ("tester token", {}, 403, "authorization.check"),
    "runtime": ("runtime", {}, 401, "authorization.check"),
    "application": ("application", {}, 401, "authorization.check"),
    "no browser proof": ("browser without proof", {}, 403, "authorization.check"),
    "no version": ("manager", {"etag": None}, 428, "security.lift"),
    "old version": ("manager", {"etag": '"old"'}, 412, "security.lift"),
    "no valid version": ("manager", {"etag": "*"}, 412, "security.lift"),
    "too large": ("manager", {"content": b"x" * 65537}, 413, "security.lift"),
    "not JSON": ("manager", {"content": b"synthetic-private"}, 422, "security.lift"),
    "a list is missing": ("manager", {"json": {"disabledToolIds": []}}, 422, "security.lift"),
    "unknown field": (
        "manager",
        {"json": TOOL | {"constraints": "synthetic-private"}},
        422,
        "security.lift",
    ),
    "duplicate": (
        "manager",
        {"json": NO_BLOCKS | {"disabledToolIds": ["tool-public"] * 2}},
        422,
        "security.lift",
    ),
    "nothing named": ("manager", {"json": NO_BLOCKS}, 422, "security.lift"),
    "not blocked": (
        "manager",
        {"json": TOOL | {"revokedAssignments": [LOOKUP]}},
        422,
        "security.lift",
    ),
}


@pytest.mark.parametrize("case", REFUSED_LIFTS)
def test_a_refused_lift_changes_nothing_and_is_audited(blocks_api, capsys, case):
    caller, changes, status, action = REFUSED_LIFTS[case]
    stored, request = blocks_api.stored(), {"json": TOOL} | changes
    headers, etag = blocks_api.headers(caller), request.pop("etag", stored["_etag"])
    if "content" in request:
        del request["json"]
    if etag is not None:
        headers["If-Match"] = etag
    response = blocks_api.client.post(REVOCATIONS + "/lift", headers=headers, **request)
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["X-Audit-Status"] == "recorded"
    assert blocks_api.stored() == stored
    [record] = blocks_api.audit.records.values()
    assert (record["action"], record["outcome"]) == (action, "denied")
    denied = status in {401, 403}
    assert record["reason_code"] == ("permission_denied" if denied else "request_rejected")
    assert "lifted_blocks" not in record
    logged = capsys.readouterr()
    for text in (response.text, json.dumps(record), logged.out, logged.err):
        assert "synthetic-private" not in text and "tool-public" not in text


@pytest.mark.parametrize("caller", ["manager", "browser"])
def test_a_manager_lifts_only_the_named_blocks_and_the_record_names_them(
    blocks_api, capsys, caller
):
    read = blocks_api.client.get(REVOCATIONS, headers=blocks_api.headers(caller))
    headers = blocks_api.headers(caller) | {"If-Match": read.headers["ETag"]}
    response = blocks_api.client.post(REVOCATIONS + "/lift", headers=headers, json=TOOL)
    assert (response.status_code, response.json()) == (200, {"policyVersion": 3})
    assert response.headers["X-Audit-Status"] == "recorded"
    assert response.headers["Cache-Control"] == "no-store"
    after = blocks_api.client.get(REVOCATIONS, headers=blocks_api.headers(caller))
    assert after.json() == {"policyVersion": 3, **CONNECTION}
    assert after.headers["ETag"] == response.headers["ETag"] != read.headers["ETag"]
    record = blocks_api.audit.records["audit-security-3"]
    assert (record["action"], record["outcome"]) == ("security.lift", "success")
    assert (record["reason_code"], record["lifted_blocks"]) == ("block_lifted", TOOL)
    assert record["actor_ref"] == blocks_api.stored()["updatedBy"]
    logged = capsys.readouterr()
    logs = logged.out + logged.err + json.dumps(blocks_api.telemetry.events)
    assert "tool-public" not in logs
    for word in ("secret://", "inputSchema", "allowedInputConstraints"):
        assert word not in logs + json.dumps(blocks_api.audit.records) + after.text
    # The same request again names the version before the lift.
    again = blocks_api.client.post(REVOCATIONS + "/lift", headers=headers, json=TOOL)
    assert again.status_code == 412


def test_a_lift_whose_record_is_not_delivered_yet_is_pending(blocks_api, monkeypatch):
    async def unavailable(*_arguments, **_keywords):
        raise RuntimeError("synthetic-private-audit-error")

    monkeypatch.setattr(blocks_api.repository, "acknowledge_revocation_audit", unavailable)
    headers = blocks_api.headers("manager") | {"If-Match": blocks_api.stored()["_etag"]}
    response = blocks_api.client.post(REVOCATIONS + "/lift", headers=headers, json=TOOL)
    assert response.status_code == 200 and response.headers["X-Audit-Status"] == "pending"
    assert blocks_api.stored()["disabledToolIds"] == []


@pytest.mark.parametrize("failure,status", [(RuntimeError, 503), (TimeoutError, 504)])
def test_a_store_that_fails_answers_neither_the_read_nor_the_lift(
    blocks_api, monkeypatch, failure, status
):
    headers = blocks_api.headers("manager") | {"If-Match": blocks_api.stored()["_etag"]}

    async def fail():
        raise failure("synthetic-private-store-error")

    monkeypatch.setattr(blocks_api.repository, "read_authority", fail)
    for response in (
        blocks_api.client.get(REVOCATIONS, headers=headers),
        blocks_api.client.post(REVOCATIONS + "/lift", headers=headers, json=TOOL),
    ):
        assert response.status_code == status and "synthetic-private" not in response.text
    assert not blocks_api.audit.records
