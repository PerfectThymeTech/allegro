"""Rejected sensitive configuration cannot partially persist into revisions or audit metadata."""

import asyncio
import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.contract.test_drafts import command, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


@pytest.mark.parametrize("publication", [False, True])
def test_draft_ack_requires_exact_duplicate_and_keeps_deadline(
    draft_api, monkeypatch, caplog, publication
):
    client, access, sink = draft_api
    env = access.authority
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    if publication:
        assert client.put(path, headers=auth, json=save).status_code == 200
        view = client.get(path + "/review", headers=auth).json()
    original = env.container.execute_item_batch

    async def fail_ack(**kwargs):
        if len(kwargs["batch_operations"]) == 1:
            raise RuntimeError(PRIVATE_VALUE)
        return await original(**kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(env.container, "execute_item_batch", fail_ack)
        response = (
            publish(client, auth, view)
            if publication
            else client.put(path, headers=auth, json=save)
        )
        assert response.status_code == 200 and response.headers["X-Audit-Status"] == "pending"
    identifier = "draft-command-v1-" + view["operation"]
    pending = env.container.items[identifier]
    record = list(sink.documents.values())[-1]
    assert record["_ts"] == int(env.clock())
    actor = record["actor_ref"]
    record["actor_ref"] = PRIVATE_VALUE
    env.advance(timedelta(minutes=2))
    assert client.get(path, headers=auth).headers["X-Audit-Status"] == "pending"
    assert env.container.items[identifier] == pending
    assert "conflict" in caplog.text and PRIVATE_VALUE not in caplog.text
    assert pending["receipt"]["correlation_id"] in caplog.text
    record["actor_ref"] = actor
    assert "X-Audit-Status" not in client.get(path, headers=auth).headers
    acknowledged = env.container.items[identifier]
    assert acknowledged["acknowledged"] and acknowledged["ttl"] == 86400 - 120 - 1
    assert acknowledged["receipt"] == pending["receipt"]
    assert record["ttl"] == 86400 - 1 and len(sink.documents) == 1 + publication


@pytest.mark.teardown_pending
@pytest.mark.parametrize(
    ("draft_api", "fault"),
    [("memory", fault) for fault in ("expired", "foreign", "malformed")]
    + [("container", fault) for fault in ("foreign", "malformed")],
    indirect=["draft_api"],
)
def test_pending_receipts_fail_closed_without_logging_content(
    draft_api, monkeypatch, caplog, validator, fault
):
    client, access, sink = draft_api
    env = access.authority
    auth = headers(access)
    path = "/draft/v1"
    view = client.get(path, headers=auth).json()

    async def offline(**kwargs):
        raise RuntimeError(PRIVATE_VALUE)

    with monkeypatch.context() as patch:
        patch.setattr(sink, "create_item", offline)
        save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
        assert client.put(path, headers=auth, json=save).status_code == 200
    item = env.container.items["draft-command-v1-" + view["operation"]]
    if fault == "expired":
        item["receipt"]["audit_deadline"] = (env.now + timedelta(seconds=1)).isoformat()
        env.advance(timedelta(seconds=2))
    elif fault == "foreign":
        item["receipt"]["actor_ref"] = env.owners[1].actor_id
    else:
        item["receipt"]["summary"] = PRIVATE_VALUE
    caplog.clear()
    result = client.get(path, headers=auth)
    assert result.status_code == 200 and result.headers["X-Audit-Status"] == "pending"
    assert not sink.documents and not item.get("acknowledged")
    assert "draft.audit" in caplog.text and PRIVATE_VALUE not in caplog.text + result.text

    from management_app.adapters.configuration_repository import GuardedConfigurationRepository
    from management_app.adapters.draft_repository import DraftReceiptConflict, DraftRepository

    host = DraftRepository(
        GuardedConfigurationRepository(env.container, validator), env.clock, 3600, 86400
    )
    (entry,) = asyncio.run(env.container.pending_snapshot())
    with pytest.raises(DraftReceiptConflict) as rejected:
        asyncio.run(host.host_command(env.environment_ref, env.owners[0].tenant_id, entry))
    assert PRIVATE_VALUE not in repr(rejected.value) and not item.get("acknowledged")


@pytest.fixture
def draft_receipt(draft_environments):
    from management_app.services.audit import DraftReceipt

    environment, _ = draft_environments
    environment.advance(timedelta(hours=23, minutes=40))
    return DraftReceipt(
        operation_id=f"{environment.now.date()}-{uuid4().hex}",
        actor_ref=environment.owners[0].actor_id,
        expected_version=uuid4().hex,
        action="draft.save",
        timestamp=environment.now,
        outcome="success",
        correlation_id=str(uuid4()),
        revision_id="revision-" + uuid4().hex,
        audit_deadline=environment.now + timedelta(hours=1),
    )


@pytest.mark.parametrize(
    "action", ["draft.save", "draft.discard", "draft.update", "draft.load", "draft.publish"]
)
def test_draft_audit_replays_only_identical_metadata_until_original_deadline(
    draft_receipt, draft_environments, action
):
    from management_app.adapters.audit_repository import AuditIdentityConflict, DraftAuditRepository
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    environment, _ = draft_environments

    class ReceiptContainer(AuditContainerDouble):
        async def create_item(self, *, body, retry_write):
            created = await super().create_item(body=body, retry_write=retry_write)
            self.documents[body["id"]]["_ts"] = int(environment.clock())
            return created

    container = ReceiptContainer()
    receipt = draft_receipt.model_copy(update={"action": action})

    def reopen():
        return DraftAuditRepository(
            container=container, retention_seconds=3600, clock=environment.clock
        )

    async def scenario():
        environment.advance(timedelta(minutes=10))
        assert await reopen().append(receipt) is True
        original = dict(container.documents[receipt.audit_id])
        assert original == receipt.model_dump(mode="json") | {
            "id": "audit-draft-" + receipt.operation_id,
            "organizationId": "default",
            "dayBucket": receipt.timestamp.date().isoformat(),
            "ttl": 2999,
            "_ts": int(environment.clock()),
        }
        environment.advance(timedelta(minutes=20))
        assert environment.now.date() != receipt.timestamp.date()
        assert await reopen().append(receipt) is False
        for change in (
            {"actor_ref": environment.owners[1].actor_id},
            {"expected_version": uuid4().hex},
            {"action": "draft.save" if action != "draft.save" else "draft.update"},
            {"outcome": "denied"},
            {"correlation_id": str(uuid4())},
            {"revision_id": "revision-" + uuid4().hex},
            {"timestamp": receipt.timestamp + timedelta(seconds=1)},
            {"audit_deadline": receipt.audit_deadline - timedelta(seconds=1)},
        ):
            with pytest.raises(AuditIdentityConflict):
                await reopen().append(receipt.model_copy(update=change))
        assert container.documents == {receipt.audit_id: original}
        for drift in (2, -1):
            container.documents[receipt.audit_id]["ttl"] = original["ttl"] + drift
            with pytest.raises(AuditIdentityConflict):
                await reopen().append(receipt)
        container.documents[receipt.audit_id] = dict(original)
        environment.advance(timedelta(minutes=30))
        container.documents.clear()
        with pytest.raises(ValueError, match="draft_audit"):
            await reopen().append(receipt)
        assert not container.documents

    asyncio.run(scenario())


def test_draft_audit_create_crossing_a_store_second_keeps_its_deadline(
    draft_receipt, draft_environments
):
    from management_app.adapters.audit_repository import DraftAuditRepository
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    environment, _ = draft_environments

    class SlowContainer(AuditContainerDouble):
        async def create_item(self, *, body, retry_write):
            environment.advance(timedelta(seconds=1))
            created = await super().create_item(body=body, retry_write=retry_write)
            self.documents[body["id"]]["_ts"] = int(environment.clock())
            return created

    container = SlowContainer()
    cutoff = int(draft_receipt.audit_deadline.timestamp())

    def reopen():
        return DraftAuditRepository(
            container=container, retention_seconds=3600, clock=environment.clock
        )

    async def scenario():
        environment.advance(timedelta(minutes=10, milliseconds=500))
        started = int(environment.clock())
        assert await reopen().append(draft_receipt) is True
        stored = dict(container.documents[draft_receipt.audit_id])
        assert stored["_ts"] == started + 1
        assert stored["_ts"] + stored["ttl"] == cutoff
        environment.advance(timedelta(seconds=5))
        assert await reopen().append(draft_receipt) is False
        assert container.documents == {draft_receipt.audit_id: stored}

    asyncio.run(scenario())


def test_draft_receipt_rejects_content_and_changed_partition(draft_receipt):
    from pydantic import ValidationError

    from management_app.services.audit import DraftReceipt

    for field in (
        "prompt",
        "summary",
        "action",
        "outcome",
        "operation_id",
        "actor_ref",
        "expected_version",
        "correlation_id",
        "revision_id",
    ):
        with pytest.raises(ValidationError) as error:
            DraftReceipt.model_validate(draft_receipt.model_dump() | {field: PRIVATE_VALUE})
        assert PRIVATE_VALUE not in str(error.value)
    for timestamp in (
        draft_receipt.timestamp.replace(tzinfo=None),
        draft_receipt.timestamp - timedelta(days=1),
    ):
        with pytest.raises(ValidationError):
            DraftReceipt.model_validate(draft_receipt.model_dump() | {"timestamp": timestamp})


def test_draft_receipt_cannot_extend_reviewed_retention(draft_receipt, draft_environments):
    from management_app.adapters.audit_repository import DraftAuditRepository
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    environment, _ = draft_environments
    container = AuditContainerDouble()
    repository = DraftAuditRepository(
        container=container, retention_seconds=3600, clock=environment.clock
    )
    extended = draft_receipt.audit_deadline + timedelta(seconds=1)
    with pytest.raises(ValueError, match="draft_audit"):
        asyncio.run(
            repository.append(draft_receipt.model_copy(update={"audit_deadline": extended}))
        )
    with pytest.raises(ValueError) as error:
        asyncio.run(repository.append(draft_receipt.model_copy(update={"action": PRIVATE_VALUE})))
    assert PRIVATE_VALUE not in str(error.value)
    assert not container.documents


def test_draft_audit_never_confirms_an_unverifiable_duplicate(draft_receipt, draft_environments):
    from management_app.adapters.audit_repository import DraftAuditRepository
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    class MissingDuplicate(AuditContainerDouble):
        async def read_item(self, **kwargs):
            return None

    repository = DraftAuditRepository(
        container=MissingDuplicate(), retention_seconds=3600, clock=draft_environments[0].clock
    )
    assert asyncio.run(repository.append(draft_receipt))
    with pytest.raises(RuntimeError, match="audit_store_unavailable"):
        asyncio.run(repository.append(draft_receipt))


def test_recording_action_events_exclude_raw_targets_content_and_errors(caplog):
    from management_app.observability import Telemetry

    telemetry = Telemetry("management", "live")
    run = "b" * 32
    recording = f"r_{run}_{'a' * 32}"
    try:
        with telemetry.span("http.request"):
            for name, reason in (("played", "play"), ("played", "peaks"), ("deleted", "delete")):
                telemetry.event(
                    f"recording.{name}",
                    "success",
                    reason=reason,
                    correlation_id="fixture-2",
                    fields={"recording_id": recording},
                )
            telemetry.event(
                "recording.run_deleted",
                "success",
                reason="pending",
                correlation_id="fixture-2",
                fields={"run_id": run, "deleted_count": 256},
            )
            telemetry.event(
                "recording.played",
                "failure",
                reason="not_found",
                correlation_id="fixture-2",
            )
        events = telemetry.events
        assert len(events) == 5
        assert {event["correlation_id"] for event in events} == {"fixture-2"}
        assert {event["trace_id"] for event in events} == {
            format(telemetry.spans[0].context.trace_id, "032x")
        }
        assert events[0]["recording_ref"] == hashlib.sha256(recording.encode()).hexdigest()
        assert events[3]["run_ref"] == hashlib.sha256(run.encode()).hexdigest()
        assert events[3]["deleted_count"] == "256"
        for fields in (
            {"run_id": "https://synthetic-private.invalid"},
            {"recording_id": recording},
            {"deleted_count": -1},
            {"deleted_count": True},
            {"deleted_count": 2**63},
            {"owner_pending": "private"},
            {"owner_pending": 2},
            {"progress": -1},
            {"audio": b"synthetic-private-pcm"},
            {"error": RuntimeError(PRIVATE_VALUE)},
        ):
            with pytest.raises(ValueError):
                telemetry.event(
                    "recording.run_deleted",
                    "success",
                    reason="pending",
                    fields={"run_id": run} | fields,
                )
        with pytest.raises(ValueError):
            telemetry.event("recording.played", "failure", reason=PRIVATE_VALUE)
        with pytest.raises(ValueError):
            telemetry.event("recording.started", "success", reason="accepted")
        for fields in ({"stalled": True}, {"stalled": 2}, {"stalled": 1, "run_id": run}):
            with pytest.raises(ValueError):
                telemetry.event("recording.run_check", "success", reason="complete", fields=fields)
        with pytest.raises(ValueError):
            telemetry.event("request", "success", fields={"recording_id": recording})
        assert telemetry.events == events
        exported = caplog.text + json.dumps(events) + telemetry.spans[0].to_json()
        assert all(
            value not in exported for value in (run, recording, PRIVATE_VALUE, "synthetic-private")
        )
    finally:
        telemetry.close()


def test_recording_http_telemetry_has_fixed_routes_and_no_per_object_labels(caplog):
    import httpx
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader

    from management_app.health import create_health_api, lifecycle
    from management_app.metrics import ManagementMetrics
    from management_app.settings import Settings
    from tests.unit.test_metrics import points

    async def scenario():
        reader = InMemoryMetricReader()
        metrics = ManagementMetrics(mode="local", reader=reader)
        settings = Settings()
        api = create_health_api(settings, metrics=metrics)
        routes = {
            "/v1/recordings/{id}/audio": "recording_audio",
            "/v1/recordings/{id}/peaks": "recording_peaks",
            "/v1/recordings/{id}": "recording_delete",
            "/v1/recordings/runs/{id}": "recording_run_delete",
        }
        async with lifecycle(api, settings):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=api), base_url="http://test"
            ) as client:
                for template, route in routes.items():
                    for n in range(3):
                        path = template.format(id=f"synthetic-private-{n}")
                        assert metrics.route_for(path) == route
                        await client.request("DELETE" if "delete" in route else "GET", path)
                        with pytest.raises(ValueError):
                            metrics.request(route=path, method="GET", status=404, seconds=0)
            metrics.recording_latency("first_byte", 0.1)
            metrics.recording_latency("store", 0.5)
            metrics.recording_latency("audit", 0.2)
            metrics.recording_sweep_lag(3600)
            metrics.dependency_failure("audit_store", "unavailable")
            metrics.dependency_failure("recording_store", "deadline")
            metrics.saturation("recording_streams", 1)
            with pytest.raises(ValueError):
                metrics.recording_latency("synthetic-private-id", 0)
            with pytest.raises(ValueError):
                metrics.recording_sweep_lag(-1)
            values = points(reader)
            assert {p.attributes["route"]: p.value for p in values["caller.requests"]} == {
                route: 3 for route in routes.values()
            }
            assert len(values["caller.recording.duration"]) == 3
            assert values["caller.recording.sweep.lag"][0].value == 3600
            spans = api.state.telemetry.spans
            assert {span.attributes["http.route"] for span in spans} == set(routes.values())
            assert "synthetic-private" not in repr(values) + caplog.text

    asyncio.run(scenario())


def test_a_release_note_is_stored_with_the_revision_and_nowhere_else(draft_api, caplog):
    client, access, sink = draft_api
    auth = headers(access)
    caplog.set_level(logging.DEBUG)
    base = client.get("/draft/v1", headers=auth).json()
    save = command(base, conversationSettings={"idleTimeoutSeconds": 45})
    assert client.put("/draft/v1", headers=auth, json=save).status_code == 200
    review = client.get("/draft/v1/review", headers=auth).json()
    result = publish(client, auth, review, note="Synthetic note")
    assert result.status_code == 200
    items = access.authority.container.items
    holding = [key for key, item in items.items() if "Synthetic note" in json.dumps(item)]
    assert holding == [items["active"]["revisionId"]]
    assert "Synthetic note" not in json.dumps(sink.documents, default=str)
    assert "Synthetic note" not in result.text + caplog.text


def test_rejected_literal_credential_preserves_revision_and_safe_audit(
    configuration_graph, validator
):
    from management_app.adapters.audit_repository import LocalAuditRepository
    from management_app.adapters.configuration_repository import (
        ConfigurationRejected,
        LocalConfigurationRepository,
    )
    from management_app.services.audit import AuditRecord

    async def scenario():
        repository, audit = (
            LocalConfigurationRepository(validator=validator),
            LocalAuditRepository(),
        )
        before = await repository.initialize(configuration_graph, actor_id="manager-fixture")
        rejected = json.loads(json.dumps(configuration_graph))
        rejected["agents"][3]["prompt"] = "Bearer " + "synthetic-sensitive-candidate"
        with pytest.raises(ConfigurationRejected) as failure:
            await repository.publish(rejected, if_match=before[1], actor_id="manager-fixture")
        assert await repository.read_active() == before
        assert "synthetic-sensitive-candidate" not in str(failure.value)
        record = AuditRecord(
            id="audit-privacy-fixture",
            timestamp=datetime.now(UTC),
            action="authorization.check",
            outcome="denied",
            actor_ref="manager-fixture",
            revision_id=before[0]["id"],
            correlation_id="correlation-fixture",
            reason_code="permission_denied",
        )
        assert await audit.append(record)
        assert "synthetic-sensitive-candidate" not in json.dumps(audit.records)

    asyncio.run(scenario())


# --- live mode: no secret, token, key or input value in an error, a log event or a health body ---

PRIVATE_VALUE = "synthetic private value <that> must never appear"


def live_names():
    from tests.unit.test_live_settings import complete

    return [name for name in complete() if name != "CALLER_MODE"]


@pytest.mark.parametrize("name", live_names())
def test_a_bad_live_setting_stops_the_start_with_a_code_and_never_echoes_the_value(
    monkeypatch, name
):
    from management_app.settings import REASON_CODES, Settings, StartupError
    from tests.unit.test_live_settings import complete

    for key in complete():
        monkeypatch.delenv(key, raising=False)
    for key, value in {**complete(), name: PRIVATE_VALUE}.items():
        monkeypatch.setenv(key, value)
    try:
        Settings().live()
    except StartupError as error:
        assert error.code in REASON_CODES and str(error) == error.code
        assert PRIVATE_VALUE not in repr(error) and error.__cause__ is None
        assert error.__context__ is None
    else:
        # The sign-in secret is free text; it must still never appear in what the app reports.
        assert name == "CALLER_ENTRA_CLIENT_SECRET", "a bad value was accepted"


def test_live_composition_leaks_no_secret_into_health_events_logs_or_errors(monkeypatch, caplog):
    from management_app.health import lifecycle
    from management_app.settings import StartupError
    from tests.integration.test_live_composition import (
        PERMIT_PEM,
        compose,
        settings_for,
    )

    secret = "synthetic-sign-in-credential-that-must-never-appear"  # pragma: allowlist secret
    body = PERMIT_PEM.splitlines()[1]
    settings = settings_for(monkeypatch, {"CALLER_ENTRA_CLIENT_SECRET": secret})

    async def scenario():
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            import httpx

            transport = httpx.ASGITransport(app=managed.api)
            async with httpx.AsyncClient(
                transport=transport, base_url="https://m.example"
            ) as client:
                texts = [
                    (await client.get("/healthz")).text,
                    (await client.get("/readyz")).text,
                    (
                        await client.get("/v2/configuration", headers={"Authorization": "Bearer x"})
                    ).text,
                    (await client.get("/auth/login")).text,
                ]
            events = json.dumps(managed.api.state.telemetry.events)
        return managed, texts, events

    managed, texts, events = asyncio.run(scenario())
    everything = "\n".join([*texts, events, repr(managed), repr(settings), repr(settings.live())])
    everything += caplog.text
    assert secret not in everything and body not in everything and "BEGIN" not in everything

    wrong = settings_for(monkeypatch, {"CALLER_REVIEWED_FINGERPRINT": "b" * 64})
    with pytest.raises(StartupError) as raised:
        asyncio.run(compose(wrong))
    assert secret not in repr(raised.value) and body not in repr(raised.value)
