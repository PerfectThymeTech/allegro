"""Live management composition from settings: reviewed fingerprint, stores, identity, readiness."""

import asyncio
import copy
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from functools import partial
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from management_app.health import lifecycle
from management_app.live import build_live_management, reviewed_fingerprint
from management_app.page_registry import LEGACY, RELEASE, V2
from management_app.settings import Settings, StartupError
from tests.conftest import configuration_graph_document
from tests.contract.test_entrypoint import PROFILES
from tests.integration.test_configuration_persistence import ContainerDouble
from tests.unit.test_backend_connection import reply, run_text_session, sse
from tests.unit.test_live_settings import (
    APPROVER,
    DISPLAY,
    DRAFTS,
    EVALUATION,
    GATE,
    INT_SHELL,
    NOTIFICATIONS,
    REQUIRED,
    complete,
)
from tests.unit.test_test_console import build_active_relay_case, run_relay

IDENTITY_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PERMIT_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PERMIT_PEM = PERMIT_KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
RUNTIME_CLIENT = "00000000-0000-4000-8000-000000000020"
CLIENT = "00000000-0000-4000-8000-000000000005"
TENANT = "00000000-0000-4000-8000-000000000002"


def values() -> dict[str, str]:
    base = {**complete(), "CALLER_SIGNING_KEY_PEM": PERMIT_PEM}
    return base


def settings_for(
    monkeypatch: pytest.MonkeyPatch, changes: dict[str, str] | None = None
) -> Settings:
    entries = {**values(), **(changes or {})}
    optional = INT_SHELL | EVALUATION | NOTIFICATIONS | DRAFTS | APPROVER | REQUIRED | GATE
    for name in values() | optional:
        monkeypatch.delenv(name, raising=False)
    for name, value in entries.items():
        monkeypatch.setenv(name, value)
    if "CALLER_REVIEWED_FINGERPRINT" not in (changes or {}):
        monkeypatch.setenv(
            "CALLER_REVIEWED_FINGERPRINT", reviewed_fingerprint(Settings().live(reviewable=True))
        )
    return Settings()


class Credential:
    def __init__(self, **keywords: Any) -> None:
        self.fail = False

    async def get_token(self, *scopes: str, **keywords: Any) -> Any:
        if self.fail:
            raise RuntimeError("synthetic-private-detail")
        return SimpleNamespace(token="synthetic-token", expires_on=time.time() + 900)

    async def close(self) -> None:
        return None


class Audit:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    async def create_item(self, *, body: dict[str, Any], retry_write: int) -> dict[str, Any]:
        self.records.append(copy.deepcopy(body))
        return body

    async def read_item(self, *arguments: Any, **keywords: Any) -> Any:
        raise RuntimeError("not used")


class Cosmos:
    created: list[Cosmos] = []
    shared: dict[str, Any] = {}

    def __init__(self, endpoint: str, **keywords: Any) -> None:
        if not Cosmos.shared:
            Cosmos.shared = {"configuration": ContainerDouble(), "configuration-audit": Audit()}
        self.containers = Cosmos.shared
        self.closed = 0
        Cosmos.created.append(self)

    def get_database_client(self, database: str) -> Cosmos:
        assert database == "caller"
        return self

    def get_container_client(self, name: str) -> Any:
        return self.containers[name]

    async def close(self) -> None:
        self.closed += 1


@pytest.fixture(autouse=True)
def reflex_environment(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("__REFLEX_SKIP_COMPILE", "true")
    monkeypatch.setattr(
        "reflex.utils.js_runtimes.install_frontend_packages",
        lambda *arguments, **keywords: pytest.fail("no_frontend_install_in_backend_composition"),
    )
    Cosmos.created = []
    Cosmos.shared = {}


def identity_client() -> httpx.AsyncClient:
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(IDENTITY_KEY.public_key()))
    public.update({"kid": "identity-key", "use": "sig", "alg": "RS256"})

    def respond(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == f"https://login.microsoftonline.com/{TENANT}/discovery/v2.0/keys"
        return httpx.Response(200, json={"keys": [public]})

    return httpx.AsyncClient(transport=httpx.MockTransport(respond), trust_env=False)


def runtime_token(**changes: Any) -> str:
    now = int(time.time())
    claims = {
        "iss": f"https://login.microsoftonline.com/{TENANT}/v2.0",
        "tid": TENANT,
        "aud": CLIENT,
        "oid": str(uuid4()),
        "sub": "synthetic-subject",
        "iat": now - 5,
        "nbf": now - 5,
        "exp": now + 300,
        "ver": "2.0",
        "roles": ["Caller.Runtime"],
        "idtyp": "app",
        "azp": RUNTIME_CLIENT,
    }
    claims.update(changes)
    return jwt.encode(claims, IDENTITY_KEY, algorithm="RS256", headers={"kid": "identity-key"})


def compose(
    settings: Settings, credential: type = Credential, *, registry=RELEASE, runtime=None
) -> Any:
    return build_live_management(
        settings,
        registry=registry,
        credential_factory=credential,
        cosmos_factory=Cosmos,
        http=identity_client(),
        test_transport=runtime,
    )


async def ordinary_publication_cycle(settings, registry, store, sink):
    from management_app.adapters.audit_repository import CosmosAuditRepository
    from management_app.adapters.configuration_repository import (
        CosmosConfigurationRepository,
        graph_document,
    )
    from management_app.reflex_security import ReflexEventGuard
    from management_app.security import Principal
    from management_app.services.apply_default_prompts import apply_default_prompts
    from management_app.services.audit import AuditService

    before = copy.deepcopy(store.items)
    managed = await compose(settings, registry=registry)
    async with lifecycle(managed.api, settings):
        if before:
            assert store.items == before
        state = managed.api.state
        repository = state.management_repository
        assert type(repository) is CosmosConfigurationRepository
        assert type(state.editor_services.guard) is ReflexEventGuard
        assert not any("draft" in path for path in managed.api.openapi()["paths"])
        # Regression 12: shipped composition holds no recovery task, schedule or capacity.
        held = vars(state).get("_state", {}).values()
        assert not any(
            type(value).__name__ in {"DraftRecovery", "SyntheticDrafts"} for value in held
        )
        assert not hasattr(repository, "pending_count")
        assert not any(
            "draft_recovery" in getattr(task.get_coro(), "__qualname__", "")
            or "DraftRecovery" in repr(task.get_coro())
            for task in asyncio.all_tasks()
        )
        identity = state.management_identity
        origin = identity.policy.origin
        path = "/v2/configuration"
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=managed.asgi), base_url=origin
        ) as client:
            assert (await client.get(path)).status_code == 401
            ticket = identity.sessions.issue(
                Principal(str(uuid4()), TENANT, int(time.time()) + 300, (settings.manager_role,))
            )
            client.cookies.set(identity.cookie_name, ticket.cookie)
            client.headers.update({"Origin": origin, "X-CSRF-Token": ticket.csrf})
            assert (await client.get("/draft/v1")).status_code == 404
            assert (await client.get("/draft/v1/drafts")).status_code == 404
            assert (await client.get("/draft/v1/drafts/" + "0" * 32)).status_code == 404
            assert (await client.put("/draft/v1", json={})).status_code == 403
            current = await client.get(path)
            assert current.status_code == 200
            number = current.json()["revisionNumber"]
            assert number == (before["active"]["revisionNumber"] if before else 1)
            graph = graph_document(current.json())
            graph["agents"][0]["prompt"] = "Synthetic prompt"
            condition = {"If-Match": current.headers["etag"]}
            assert (await client.put(path, headers=condition, json={})).status_code == 422
            edited = await client.put(path, headers=condition, json=graph)
            assert edited.status_code == 200 and edited.headers["X-Audit-Status"] == "recorded"
            assert (await client.put(path, headers=condition, json=graph)).status_code == 409
            graph = graph_document(edited.json())
            graph["conversationSettings"] = {"idleTimeoutSeconds": 30 + number}
            saved = await client.put(path, headers={"If-Match": edited.headers["etag"]}, json=graph)
            assert saved.status_code == 200 and saved.json()["revisionNumber"] == number + 2
            assert saved.json()["agents"] == edited.json()["agents"]
            noted = graph | {"releaseNote": "Synthetic note"}
            condition = {"If-Match": saved.headers["etag"]}
            assert (await client.put(path, headers=condition, json=noted)).status_code == 422
            for revision in store.items.values():
                assert "releaseNote" not in revision.get("publication", {})

        audit = AuditService(
            repository=CosmosAuditRepository(
                container=sink, retention_seconds=int(settings.audit_retention_seconds)
            )
        )
        assert await apply_default_prompts(repository, audit) == number + 3
        assert await apply_default_prompts(repository, audit) is None
        assert all(row["ttl"] == int(settings.audit_retention_seconds) for row in sink.records)
    assert Cosmos.created[-1].closed == 1


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("registry", [RELEASE, V2], ids=["release", "v2"])
def test_disabled_publication_trace_across_restarts(monkeypatch, profile, registry):
    from management_app.fingerprint import fingerprint_of

    trace = []

    class Store(ContainerDouble):
        async def read_item(self, **kwargs):
            key = kwargs["item"]
            trace.append("revision" if key.startswith("revision-") else key)
            return await super().read_item(**kwargs)

        async def execute_item_batch(self, **kwargs):
            trace.append("batch")
            return await super().execute_item_batch(**kwargs)

    class Sink(Audit):
        async def create_item(self, **kwargs):
            trace.append(kwargs["body"]["action"])
            return await super().create_item(**kwargs)

    store, sink = Store(), Sink()
    Cosmos.shared = {"configuration": store, "configuration-audit": sink}
    inputs = values() | (INT_SHELL if registry.v2 else {}) | profile
    inputs["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(inputs, registry=registry)
    read = ["active", "revision"]
    publish = read + read + ["security-authority", "batch", "configuration.publish"]
    try:
        for flag in (None, "malformed", "true", None):
            trace.clear()
            start = read if store.items else ["active", "batch"]
            for name in ("CALLER_PERSONAL_DRAFTS", "CALLER_DRAFTS_ENABLED"):
                if flag is None:
                    monkeypatch.delenv(name, raising=False)
                else:
                    monkeypatch.setenv(name, flag)
            settings = settings_for(monkeypatch, inputs)
            asyncio.run(ordinary_publication_cycle(settings, registry, store, sink))
            assert trace == [
                *start,
                "authorization.check",
                *read,
                *publish,  # graph
                *read,
                *read,  # stale condition
                *publish,  # settings
                *publish,
                *read,  # maintenance and no-op
            ]
            for index, batch in enumerate(store.batches):
                revision, active, authority = batch
                assert revision[0] == "create" and revision[1][0]["revisionNumber"] == index + 1
                assert active[1][-1]["revisionId"] == revision[1][0]["id"]
                for op, key in ((active, "active"), (authority, "security-authority")):
                    assert op[1][-1]["id"] == key
                    assert op[0] == ("replace" if index else "create")
                    if index:
                        assert op[1][0] == key and set(op[2]) == {"if_match_etag"}
            assert len(store.items) == len(store.batches) + 2
    finally:
        store.items.clear()
        store.batches.clear()
        sink.records.clear()
        Cosmos.shared.clear()
        Cosmos.created.clear()


def test_selected_int_factory_keeps_the_reviewed_shell_across_roles(monkeypatch, tmp_path):
    from management_app import live, security, start
    from management_app.fingerprint import fingerprint_of
    from management_app.management_app import create_app_from_environment
    from tests.unit.test_start import compiled

    review = fingerprint_of(values() | INT_SHELL, registry=V2)
    settings = settings_for(monkeypatch, INT_SHELL | {"CALLER_REVIEWED_FINGERPRINT": review})
    web = tmp_path / ".web"
    compiled(web, V2)
    monkeypatch.setattr(start, "WEB", web)
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", str(web))
    monkeypatch.setenv(start.PREPARED, start._active_identity(V2))
    monkeypatch.setattr(
        live,
        "AzureClients",
        partial(live.AzureClients, credential_factory=Credential, cosmos_factory=Cosmos),
    )
    app = create_app_from_environment().__wrapped__.__wrapped__
    monkeypatch.setenv("CALLER_MANAGEMENT_SHELL", "legacy")
    monkeypatch.setenv("CALLER_EDITOR_TEST_FIXTURE", str(tmp_path / "unused.json"))
    display = {
        "environmentCode": "INT",
        "environmentName": DISPLAY["CALLER_ENVIRONMENT_NAME"],
        "environmentDescription": DISPLAY["CALLER_ENVIRONMENT_DESCRIPTION"],
        "tenantDisplayName": DISPLAY["CALLER_TENANT_DISPLAY_NAME"],
    }
    pages = [
        "overview",
        "studio",
        "channels",
        "test",
        "quality",
        "callers",
        "datasets",
        "judges",
        "conversations",
        "releases",
    ]
    editor, tester = "Caller.Editor", "Caller.Tester"
    with TestClient(app, base_url=settings.management_origin) as client:
        state = app._inner.api.state
        identity = state.management_identity
        anonymous = client.get("/auth/session?page=studio")
        assert anonymous.status_code == 401
        assert not any(label in anonymous.text for label in display.values())
        assert client.get("/_test/login/frame-one").status_code == 404
        expected_views = [("studio", "login")]
        for roles, tester_only, allowed in (
            ((editor, tester), False, pages),
            (
                (editor,),
                False,
                [
                    "overview",
                    "studio",
                    "channels",
                    "quality",
                    "callers",
                    "datasets",
                    "judges",
                    "conversations",
                    "releases",
                ],
            ),
            (
                (tester,),
                False,
                ["overview", "quality", "callers", "datasets", "judges", "conversations"],
            ),
            (
                (tester,),
                True,
                ["overview", "test", "quality", "callers", "datasets", "judges", "conversations"],
            ),
            ((), False, []),
        ):
            monkeypatch.setattr(security, "TESTER_ONLY_TESTS", tester_only)
            ticket = identity.sessions.issue(
                security.Principal(str(uuid4()), TENANT, int(time.time()) + 300, roles)
            )
            client.cookies.set(identity.cookie_name, ticket.cookie)
            for page in pages:
                response = client.get(
                    "/auth/session", params={"page": page, "management_shell": "legacy"}
                )
                assert response.status_code == 200
                assert response.headers["cache-control"] == "no-store"
                profile = response.json()
                assert profile["pages"] == allowed
                assert display.items() <= profile.items()
                outcome = (
                    "shown" if page in allowed else "role_required" if allowed else "no_access"
                )
                expected_views.append((page, outcome))
            config = client.get("/v2/configuration")
            if editor in roles:
                assert config.status_code == 200
            else:
                assert config.status_code == 403 and "etag" not in config.headers
                assert "communities" not in config.text
        events = state.telemetry.events
        views = [(e["page"], e["outcome"]) for e in events if e["event"] == "ui.page_view"]
        assert views == expected_views
        assert not any(label in str(events) for label in display.values())


def test_reviewed_shell_profiles_are_isolated(monkeypatch):
    from contextlib import AsyncExitStack

    from management_app.fingerprint import fingerprint_of
    from management_app.security import Principal

    async def scenario():
        async with AsyncExitStack() as stack:
            clients = []
            for registry, tenant in ((V2, "Fixture one"), (RELEASE, None), (V2, "Fixture two")):
                if registry.v2:
                    labels = INT_SHELL | {"CALLER_TENANT_DISPLAY_NAME": tenant}
                    stale = fingerprint_of(values() | labels, registry=RELEASE)
                    settings = settings_for(
                        monkeypatch, labels | {"CALLER_REVIEWED_FINGERPRINT": stale}
                    )
                    with pytest.raises(StartupError, match="fingerprint_mismatch"):
                        await compose(settings, registry=registry)
                    fingerprint = reviewed_fingerprint(settings.live(registry=registry))
                    settings = settings_for(
                        monkeypatch, labels | {"CALLER_REVIEWED_FINGERPRINT": fingerprint}
                    )
                else:
                    labels = DISPLAY | {"CALLER_TENANT_DISPLAY_NAME": "Ignored"}
                    settings = settings_for(monkeypatch, labels)
                managed = await compose(settings, registry=registry)
                await stack.enter_async_context(lifecycle(managed.api, settings))
                identity = managed.api.state.management_identity
                ticket = identity.sessions.issue(
                    Principal(str(uuid4()), TENANT, int(time.time()) + 300, ("Caller.Editor",))
                )
                client = await stack.enter_async_context(
                    httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=managed.api),
                        base_url=identity.policy.origin,
                        cookies={identity.cookie_name: ticket.cookie},
                    )
                )
                clients.append((client, tenant))
            for client, tenant in clients:
                response = await client.get("/auth/session")
                assert response.status_code == 200
                body = response.json()
                assert body.get("tenantDisplayName") == tenant
                assert body["pages"][0] == ("overview" if tenant else "dashboard")

    asyncio.run(scenario())


def evaluation_tasks() -> list[asyncio.Task[Any]]:
    return [task for task in asyncio.all_tasks() if task.get_name().startswith("evaluation-")]


def test_only_a_storage_address_opens_the_audio_clips(monkeypatch):
    from management_app.security import Principal
    from tests.evaluation_double import AuditDouble, BlobsDouble, ControlDouble, RecordsDouble
    from tests.wav import wav

    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": RecordsDouble(),
        "evaluation-audit": AuditDouble(),
    }

    async def upload(changes):
        settings = settings_for(monkeypatch, changes)
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            identity = managed.api.state.management_identity
            editor = (identity.policy.manager_role,)
            ticket = identity.sessions.issue(
                Principal(str(uuid4()), TENANT, int(time.time()) + 300, editor)
            )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=managed.asgi),
                base_url=identity.policy.origin,
                cookies={identity.cookie_name: ticket.cookie},
                headers={"Origin": identity.policy.origin, "X-CSRF-Token": ticket.csrf},
            ) as client:
                answer = await client.post("/v1/evaluation/clips", content=wav())
            names = {task.get_name() for task in evaluation_tasks()}
        assert evaluation_tasks() == []
        return answer.status_code, "evaluation-clips" in names

    async def scenario():
        address = "https://madeup1.blob.core.windows.net"
        with patch("management_app.live.ContainerClient") as client:
            client.return_value = blobs = BlobsDouble()
            assert await upload({}) == (503, False)
            assert await upload(EVALUATION) == (503, False)
            client.assert_not_called()
            assert await upload({"CALLER_EVALUATION_STORAGE": address}) == (201, True)
            assert client.call_args.args == (address, "evaluation")
        assert len(blobs.blobs) == 1

    try:
        asyncio.run(scenario())
    finally:
        Cosmos.shared = None


def test_evaluation_storage_is_opened_only_when_enabled_and_survives_being_switched_off(
    monkeypatch,
):
    from management_app.metrics import ManagementMetrics
    from management_app.models.evaluation import EvaluationRefused
    from management_app.services.evaluation import Actor
    from tests.evaluation_double import JUDGE, JUDGE_ID, AuditDouble, ControlDouble, RecordsDouble

    control, records, audit = ControlDouble(), RecordsDouble(), AuditDouble()
    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "evaluation-control": control,
        "evaluation-records": records,
        "evaluation-audit": audit,
    }
    opened = []

    def container(self, name):
        opened.append(name)
        return self.containers[name]

    monkeypatch.setattr(Cosmos, "get_container_client", container)
    failures = []
    monkeypatch.setattr(
        ManagementMetrics, "dependency_failure", lambda _self, *failure: failures.append(failure)
    )
    editor = Actor("made-up-editor-id", "Made-up Editor", editor=True, tester=False)

    async def run(changes, use):
        opened.clear()
        settings = settings_for(monkeypatch, changes)
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            state = managed.api.state
            assert hasattr(state, "judging") == bool(changes)
            assert hasattr(state, "caller_tries") == bool(changes)
            assert hasattr(state, "caller_runs") == bool(changes)
            # The Quality page exists only in v2.
            assert not hasattr(state, "quality_runs")
            assert not hasattr(state, "single_runs")
            return await use(getattr(state, "evaluation", None))

    async def save(service):
        assert {"evaluation-control", "evaluation-records", "evaluation-audit"} <= set(opened)
        assert not (await service.save(editor, "judge", JUDGE_ID, JUDGE, 0)).audit_pending
        control.failing = True
        with pytest.raises(EvaluationRefused, match="^unavailable$"):
            await read(service)
        control.failing = False
        assert failures == [("evaluation_store", "unavailable")]
        return await read(service)

    async def absent(service):
        assert service is None and evaluation_tasks() == []
        assert not [name for name in opened if name.startswith("evaluation")]

    async def read(service):
        return await service.read(editor, "judge", JUDGE_ID)

    async def scenario():
        await run({}, absent)
        saved = await run(EVALUATION, save)
        stored = copy.deepcopy((control.documents, audit.documents))
        for container in (control, records, audit):
            container.calls.clear()
        await run({}, absent)
        assert (control.documents, audit.documents) == stored
        assert not control.calls and not records.calls and not audit.calls
        assert await run(EVALUATION, read) == saved

    asyncio.run(scenario())


def test_evaluation_runs_and_judging_start_and_stop_with_the_app(monkeypatch):
    from management_app.services import judging
    from management_app.services.evaluation import Actor
    from tests.evaluation_double import (
        DATASET,
        JUDGE,
        JUDGE_ID,
        AuditDouble,
        ControlDouble,
        RecordsDouble,
    )
    from tests.unit.test_backend_connection import sse

    records = RecordsDouble()
    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": records,
        "evaluation-audit": AuditDouble(),
    }
    settings = settings_for(monkeypatch, EVALUATION)
    editor = Actor("made-up-editor-id", "Made-up Editor", editor=True, tester=False)
    dataset, sent = f"dataset-{1:032x}", []

    monkeypatch.setattr(judging, "IDLE_SECONDS", 0.01)

    def runtime(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"].split() == ["Bearer", "synthetic-token"]
        if request.url.path == "/v1/evaluation/judge":
            permit = jwt.decode(
                request.headers["X-Judge-Permit"],
                PERMIT_KEY.public_key(),
                algorithms=["RS256"],
                audience=settings.permit_audience + "/judge",
                issuer=settings.permit_issuer,
            )
            assert (permit["tenantId"], permit["conversationId"]) == (TENANT, "conversation-1")
            verdict = {"outcome": "pass", "score": None, "turn": 1, "reason": "Made up."}
            return httpx.Response(200, json=verdict | {"model": "made-up"})
        assert str(request.url) == f"{settings.runtime_endpoint}/v1/conversations/text"
        body = json.loads(request.content)
        permit = jwt.decode(
            body["permit"],
            PERMIT_KEY.public_key(),
            algorithms=["RS256"],
            audience=settings.permit_audience,
            issuer=settings.permit_issuer,
        )
        assert (permit["tenantId"], permit["origin"]) == (TENANT, "quality_run")
        assert permit["actorId"].startswith("evaluation-")
        sent.append(body.get("text"))
        return sse(
            ("conversation", {"conversationId": "conversation-1"}),
            ("text.completed", {"messageId": "made-up-1", "text": "made-up answer"}),
        )

    async def scenario():
        managed = await compose(settings, runtime=httpx.MockTransport(runtime))
        assert evaluation_tasks() == []
        state = managed.api.state
        async with lifecycle(managed.api, settings):
            tasks = evaluation_tasks()
            assert {task.get_name() for task in tasks} == {
                "evaluation-runs",
                "evaluation-judging",
                "evaluation-tries",
            }
            await state.evaluation.save(editor, "dataset", dataset, DATASET, 0)
            await state.evaluation.save(editor, "judge", JUDGE_ID, JUDGE, 0)
            await state.evaluation_runs.start(editor, [(dataset, 1)])
            async with asyncio.timeout(10):
                while not records.run(1).get("judgedAt"):  # noqa: ASYNC110 - any stored state
                    await asyncio.sleep(0.01)
            assert records.run(1)["state"] == "finished"
            assert sent == [None, *DATASET["cases"][0]["turns"]]
            assert len(await state.judging.results(editor, 1, 0)) == 1
        records.calls.clear()
        await asyncio.sleep(0.05)
        assert all(task.cancelled() for task in tasks) and evaluation_tasks() == []
        assert Cosmos.created[-1].closed == 1 and records.calls == []

    asyncio.run(scenario())


def test_reviewed_recordings_use_the_live_identity_and_separate_call_audit(monkeypatch):
    from management_app.security import Principal
    from tests.contract.test_recordings import private
    from tests.integration.test_recording_audit import Container
    from tests.unit.test_recording_store import ID, METADATA, VECTOR

    settings = settings_for(
        monkeypatch,
        {"CALLER_RECORDING_ACCOUNT": "synthetic123", "CALLER_RECORDING_ENVIRONMENT": "int"},
    )
    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "call-audit": Container(),
    }

    async def scenario():
        with patch("management_app.adapters.recording_store.ContainerClient") as client:
            client.return_value.close = AsyncMock()
            managed = await compose(settings)
            startup = managed.api.state.management_startup
            assert startup.sweep is None
            first_pass = asyncio.Event()

            async def sweep():
                first_pass.set()

            startup.expiry.sweep = sweep
            async with lifecycle(managed.api, settings):
                async with asyncio.timeout(2):
                    await first_pass.wait()
                assert not startup.sweep.done()
                access = managed.api.state.recording_access
                resources = managed.api.state.management_startup.resources
                assert access.identity is managed.api.state.management_identity
                assert access.service.audit.container is Cosmos.shared["call-audit"]
                assert access.service.environment == access.service.store.environment == "int"
                # Without the storage of runs there is nothing that could go on.
                assert access.service.goes_on is None
                client.assert_called_once_with(
                    "https://synthetic123.blob.core.windows.net",
                    "recordings",
                    credential=resources.readiness.credential,
                    retry_total=0,
                )
                client.return_value.get_blob_client.assert_not_called()
                actor = str(uuid4())
                ticket = access.identity.sessions.issue(
                    Principal(actor, TENANT, int(time.time()) + 60, (access.test_role,))
                )
                data = VECTOR["COMPLETE"]
                blob = AsyncMock()
                client.return_value.get_blob_client.return_value = blob
                blob.get_blob_properties.return_value = SimpleNamespace(
                    metadata=METADATA
                    | {
                        "ownerKey": hashlib.sha256(f"{TENANT}\0{actor}".encode()).hexdigest(),
                        "startedAt": access.service.clock().strftime("%Y-%m-%dT%H:%M:%SZ"),
                    },
                    size=len(data),
                    etag='"v1"',
                )
                blob.download_blob.side_effect = lambda offset, length, **_: SimpleNamespace(
                    readall=AsyncMock(return_value=data[offset : offset + length])
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=managed.asgi),
                    base_url=access.identity.policy.origin,
                ) as http:
                    url = f"/v1/recordings/{ID}/audio?startMs=10"
                    response = await http.get(
                        url,
                        headers={
                            "Cookie": f"{access.identity.cookie_name}={ticket.cookie}",
                            "Range": "bytes=44-45",
                        },
                    )
                    private(response)
                    assert response.status_code == 206 and response.content == b"\xff\x7f"
                    peaks = await http.get(
                        f"/v1/recordings/{ID}/peaks?track=caller&fromMs=20&toMs=100",
                        headers={"Cookie": f"{access.identity.cookie_name}={ticket.cookie}"},
                    )
                    private(peaks)
                    assert peaks.status_code == 200 and peaks.json()["peaks"] == [0, 32768]
                    denied = await http.get(url)
                    private(denied)
                    assert denied.status_code == 404 and "content-range" not in denied.headers
                    deleted = await http.delete(
                        f"/v1/recordings/{ID}",
                        headers={
                            "Cookie": f"{access.identity.cookie_name}={ticket.cookie}",
                            "Origin": access.identity.policy.origin,
                            "X-CSRF-Token": ticket.csrf,
                        },
                    )
                    assert deleted.status_code == 204
                    blob.delete_blob.assert_awaited_once()
                assert [d["reason"] for d in Cosmos.shared["call-audit"].documents.values()] == [
                    "play",
                    "peaks",
                    "not_found",
                    "delete",
                ]
            assert startup.sweep.cancelled()
            client.return_value.close.assert_awaited_once()

    asyncio.run(scenario())


def test_a_call_asks_for_no_recording_where_storage_for_recordings_is_active(monkeypatch):
    from tests.evaluation_double import AuditDouble, ControlDouble, RecordsDouble
    from tests.integration.test_recording_audit import Container

    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "call-audit": Container(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": RecordsDouble(),
        "evaluation-audit": AuditDouble(),
    }
    storage = {"CALLER_RECORDING_ACCOUNT": "synthetic123", "CALLER_RECORDING_ENVIRONMENT": "int"}

    async def scenario():
        with patch("management_app.adapters.recording_store.ContainerClient"):
            managed = await compose(settings_for(monkeypatch, EVALUATION | storage))
        state = managed.api.state
        assert state.recording_access is not None
        for described in (None, "0" * 64):
            permit = state.caller_tries._talks.permit(
                "evaluation-1", "simulated_caller", mode="speech", described=described
            )
            assert "recording" not in permit.model_dump()

    asyncio.run(scenario())


def test_malformed_recording_deletes_are_private_audited_denials(monkeypatch):
    from management_app.security import Principal
    from tests.contract.test_recordings import LAB, RUN, missing, private
    from tests.integration.test_recording_audit import Container

    settings = settings_for(
        monkeypatch,
        {"CALLER_RECORDING_ACCOUNT": "synthetic123", "CALLER_RECORDING_ENVIRONMENT": "int"},
    )
    audit = Container()
    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "call-audit": audit,
    }

    async def scenario():
        with patch("management_app.adapters.recording_store.ContainerClient") as client:
            client.return_value.close = AsyncMock()
            managed = await compose(settings)
            managed.api.state.management_startup.expiry.sweep = AsyncMock()
            async with lifecycle(managed.api, settings):
                access = managed.api.state.recording_access
                actor = str(uuid4())
                ticket = access.identity.sessions.issue(
                    Principal(actor, TENANT, int(time.time()) + 60, (access.test_role,))
                )
                origin = access.identity.policy.origin
                headers = {
                    "Cookie": f"{access.identity.cookie_name}={ticket.cookie}",
                    "Origin": origin,
                    "X-CSRF-Token": ticket.csrf,
                }
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=managed.asgi), base_url=origin
                ) as http:
                    base = "/v1/recordings/"
                    absent = missing(await http.delete(base + "invalid", headers=headers))
                    for prefix in (LAB, "runs/" + RUN):
                        for suffix in ("/private-locator", "%2Fprivate-locator", "/"):
                            response = await http.delete(base + prefix + suffix, headers=headers)
                            private(response)
                            assert missing(response) == absent
                    assert (await http.delete("/v1/recordings-other/bad")).status_code == 403
                    assert (await http.post(base + LAB + "/private-locator")).status_code == 403
                    audit.offline = True
                    unavailable = await http.delete(base + LAB + "/bad", headers=headers)
                    private(unavailable)
                    assert unavailable.status_code == 503
                client.return_value.get_blob_client.assert_not_called()
                client.return_value.list_blobs.assert_not_called()
                items = list(audit.documents.values())
                assert [item["action"] for item in items] == ["delete"] * 4 + ["delete_run"] * 3
                owner = hashlib.sha256(f"{TENANT}\0{actor}".encode()).hexdigest()
                for item in items:
                    assert item["actor"] == owner
                    assert item["outcome"] == "failure" and item["reason"] == "not_found"
                    assert not {"recordingId", "runId", "checkpoint"} & item.keys()
                evidence = json.dumps((items, managed.api.state.telemetry.events))
                assert "private-locator" not in evidence

    asyncio.run(scenario())


def test_the_reviewed_settings_compose_the_live_app_and_the_runtime_identity_is_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = settings_for(monkeypatch)

    async def scenario() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            assert not hasattr(managed.api.state, "recording_access")
            transport = httpx.ASGITransport(app=managed.api)
            origin = "https://management.example.azurecontainerapps.io"
            async with httpx.AsyncClient(transport=transport, base_url=origin) as client:
                ready = await client.get("/readyz")
                assert ready.status_code == 200
                assert ready.json()["capabilities"]["management_configuration"] is True
                path = "/v2/runtime/configuration"
                good = await client.get(
                    path, headers={"Authorization": "Bearer " + runtime_token()}
                )
                assert good.status_code == 200 and "etag" in good.headers
                assert (await client.get(path)).status_code == 401
                for changes in (
                    {"roles": ["Caller.Editor"]},
                    {"roles": []},
                ):
                    refused = await client.get(
                        path, headers={"Authorization": "Bearer " + runtime_token(**changes)}
                    )
                    assert refused.status_code == 403
                for changes in ({"azp": str(uuid4())}, {"aud": str(uuid4())}, {"idtyp": "user"}):
                    refused = await client.get(
                        path, headers={"Authorization": "Bearer " + runtime_token(**changes)}
                    )
                    assert refused.status_code == 401
                assert (await client.get("/v2/configuration")).status_code == 401
        assert Cosmos.created[0].closed == 1

    asyncio.run(scenario())
    configuration = Cosmos.created[0].containers["configuration"]
    assert any(name != "security-authority" for name in configuration.items)
    assert "security-authority" in configuration.items


def test_the_deployed_app_neither_publishes_nor_calls_a_tool_also_after_a_lift(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The reviewed catalog of a deployed app is empty, whatever is blocked or lifted."""
    from management_app.adapters.configuration_repository import graph_document
    from management_app.adapters.public_tools import ReviewedTransport
    from management_app.security import Principal
    from tests.conftest import capability_graph_document

    settings, reached = settings_for(monkeypatch), []

    async def reach(*_arguments: Any, **keywords: Any) -> None:
        reached.append(keywords)

    monkeypatch.setattr(ReviewedTransport, "execute", reach)

    async def scenario() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            identity = managed.api.state.management_identity
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=managed.asgi), base_url=identity.policy.origin
            ) as client:
                ticket = identity.sessions.issue(
                    Principal(
                        str(uuid4()), TENANT, int(time.time()) + 300, (settings.manager_role,)
                    )
                )
                manager = {
                    "Cookie": f"{identity.cookie_name}={ticket.cookie}",
                    "Origin": identity.policy.origin,
                    "X-CSRF-Token": ticket.csrf,
                }
                current = await client.get("/v2/configuration", headers=manager)
                graph = graph_document(current.json())
                tools = capability_graph_document()
                graph |= {name: tools[name] for name in ("tools", "mcpConnections")}
                condition = manager | {"If-Match": current.headers["etag"]}
                refused = await client.put("/v2/configuration", headers=condition, json=graph)
                assert refused.status_code == 422 and "capability_review" in refused.text

                async def refuse_a_call(number: int) -> None:
                    attempt = {
                        "requestId": f"deployed-attempt-{number}",
                        "sessionId": "deployed-session",
                        "agentId": graph["agents"][0]["agentId"],
                        "agentEpoch": 1,
                        "pinnedRevisionId": current.json()["id"],
                        "toolId": "tool-public",
                        "actionId": "lookup",
                        "inputs": {},
                        "deadlineAt": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                    }
                    called = await client.post(
                        "/v1/runtime/capabilities/execute",
                        headers={"Authorization": "Bearer " + runtime_token()},
                        json=attempt,
                    )
                    assert called.status_code == 403

                block = {
                    "disabledToolIds": ["tool-public"],
                    "disabledConnectionIds": [],
                    "revokedAssignments": [],
                }
                await refuse_a_call(1)
                path = "/v1/security/revocations"
                for method, target in (("PUT", path), ("POST", path + "/lift")):
                    read = await client.get(path, headers=manager)
                    changed = await client.request(
                        method,
                        target,
                        headers=manager | {"If-Match": read.headers["etag"]},
                        json=block,
                    )
                    assert changed.status_code == 200
                    await refuse_a_call(changed.json()["policyVersion"])
                read = await client.get(path, headers=manager)
                assert read.json()["policyVersion"] == 3 and not read.json()["disabledToolIds"]
        assert not reached

    asyncio.run(scenario())


@pytest.mark.parametrize("registry", [LEGACY, V2])
def test_only_the_v2_shell_composes_the_services_of_the_overview_cards(monkeypatch, registry):
    settings = settings_for(monkeypatch, INT_SHELL if registry.v2 else {})

    async def scenario() -> None:
        managed = await compose(settings, registry=registry)
        async with lifecycle(managed.api, settings):
            for name in ("overview_kpis", "overview_traffic"):
                assert hasattr(managed.api.state, name) is registry.v2

    asyncio.run(scenario())


def test_the_quality_page_offers_the_live_version_until_the_app_has_drafts(monkeypatch):
    from management_app.models.evaluation_runs import DatasetRef
    from management_app.services.evaluation import Actor
    from management_app.services.single_runs import DatasetCase
    from tests.evaluation_double import AuditDouble, ControlDouble, RecordsDouble

    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": RecordsDouble(),
        "evaluation-audit": AuditDouble(),
    }
    settings = settings_for(monkeypatch, INT_SHELL | EVALUATION)
    editor = Actor("made-up-editor-id", "Made-up Editor", editor=True, tester=False)

    async def scenario() -> None:
        managed = await compose(settings, registry=V2)
        async with lifecycle(managed.api, settings):
            shown = await managed.api.state.quality_runs("made-up-session").overview(editor)
            assert (shown.target.kind, shown.target.number) == ("live", 1)
            case = DatasetCase(DatasetRef(id=f"dataset-{1:032x}", version=1), 0)
            single = await managed.api.state.single_runs("made-up-session", case).overview(editor)
            assert (single.draft, single.live) == (None, shown.target)

        without = settings_for(monkeypatch, INT_SHELL)
        managed = await compose(without, registry=V2)
        async with lifecycle(managed.api, without):
            assert not hasattr(managed.api.state, "single_runs")

    asyncio.run(scenario())


def test_the_first_start_creates_the_protected_agents_and_a_restart_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = settings_for(monkeypatch)

    async def start() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            pass

    asyncio.run(start())
    first = copy.deepcopy(Cosmos.created[0].containers["configuration"].items)
    assert first
    asyncio.run(start())
    assert len(Cosmos.created) == 2
    assert Cosmos.created[1].containers["configuration"].items == first


def earlier_release_store(changes: dict[str, Any]) -> ContainerDouble:
    from tests.integration.test_configuration_persistence import stored_by_earlier_release

    store = Cosmos.created[0].containers["configuration"]
    stored_by_earlier_release(store, store.items["active"]["revisionId"], **changes)
    return store


def test_a_start_over_a_revision_from_the_previous_release_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = settings_for(monkeypatch)

    async def start() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            pass

    asyncio.run(start())
    graph = configuration_graph_document()
    for community in graph["communities"]:
        del community["routable"]
    store = earlier_release_store(graph | {"schemaVersion": "2.0.0"})
    before = copy.deepcopy(store.items)
    # int: the 005 image stopped with store_unavailable on exactly this data shape.
    asyncio.run(start())
    assert store.items == before

    async def runtime_configuration() -> httpx.Response:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            transport = httpx.ASGITransport(app=managed.api)
            origin = "https://management.example.azurecontainerapps.io"
            async with httpx.AsyncClient(transport=transport, base_url=origin) as client:
                return await client.get(
                    "/v2/runtime/configuration",
                    headers={"Authorization": "Bearer " + runtime_token()},
                )

    # int, after the start fix: this answered 503, so every test start was refused.
    response = asyncio.run(runtime_configuration())
    assert response.status_code == 200
    assert all("routable" not in community for community in response.json()["communities"])
    assert store.items == before


def test_a_startup_failure_logs_its_fixed_codes_but_no_content(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    settings = settings_for(monkeypatch)

    async def start() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            pass

    asyncio.run(start())
    store = Cosmos.created[0].containers["configuration"]
    store.items[store.items["active"]["revisionId"]]["agents"][0]["prompt"] = "Synthetic secret"
    with caplog.at_level("ERROR", logger="management.startup"):
        with pytest.raises(StartupError) as raised:
            asyncio.run(start())
    assert raised.value.code == "store_unavailable"
    [record] = [entry for entry in caplog.records if entry.name == "management.startup"]
    event = json.loads(record.getMessage())
    assert event["event"] == "management.startup.failure"
    assert event["error_codes"] == [
        "management_composition_unavailable",
        "configuration_store_unavailable",
        "invalid_snapshot",
    ]
    assert "Synthetic secret" not in record.getMessage()


def test_readiness_reports_not_ready_when_the_identity_cannot_reach_the_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = settings_for(monkeypatch)

    async def scenario() -> None:
        managed = await compose(settings)
        async with lifecycle(managed.api, settings):
            managed.api.state.management_startup.resources.readiness.credential.fail = True
            transport = httpx.ASGITransport(app=managed.api)
            async with httpx.AsyncClient(transport=transport, base_url="https://x.invalid") as c:
                response = await c.get("/readyz")
        assert response.status_code == 503
        assert response.json()["reason_codes"] == ["dependency_unavailable"]
        assert "synthetic-private-detail" not in response.text

    asyncio.run(scenario())


def test_a_fingerprint_that_differs_stops_the_start_before_any_client_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = settings_for(monkeypatch, {"CALLER_REVIEWED_FINGERPRINT": "b" * 64})
    with pytest.raises(StartupError) as raised:
        asyncio.run(compose(settings))
    assert raised.value.code == "fingerprint_mismatch" and Cosmos.created == []


def test_an_empty_review_reference_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = settings_for(monkeypatch, {"CALLER_REVIEW_REFERENCE": " "})
    with pytest.raises(StartupError) as raised:
        asyncio.run(compose(settings))
    assert raised.value.code == "review_missing" and Cosmos.created == []


def test_a_private_key_that_is_not_rsa_stops_the_start_with_key_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from cryptography.hazmat.primitives.asymmetric import ec

    pem = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    settings = settings_for(monkeypatch, {"CALLER_SIGNING_KEY_PEM": pem})
    with pytest.raises(StartupError) as raised:
        asyncio.run(compose(settings))
    assert raised.value.code == "key_invalid"
    assert all(client.closed == 1 for client in Cosmos.created)


@pytest.mark.parametrize("v2", [False, True])
def test_only_console_v2_offers_a_voice_and_names_the_conversation(monkeypatch, v2):
    from management_app.adapters.runtime_status_client import RuntimeStatusClient
    from management_app.adapters.test_session_client import TestSessionClient
    from management_app.security import Principal

    settings = settings_for(monkeypatch, INT_SHELL if v2 else {})
    voices = [{"id": "marin", "language": "English"}]
    read = AsyncMock(return_value={"supportedVoices": voices, "limits": {"maxOutputTokens": 1024}})
    monkeypatch.setattr(RuntimeStatusClient, "fetch", read)

    async def scenario():
        with patch(
            "management_app.composition.TestSessionClient", side_effect=TestSessionClient
        ) as relay:
            managed = await compose(settings, registry=V2 if v2 else RELEASE)
        async with lifecycle(managed.api, settings):
            assert relay.call_args.kwargs["v2"] is v2
            identity = managed.api.state.management_identity
            roles = "Caller.Editor", "Caller.Tester"
            ticket = identity.sessions.issue(
                Principal(str(uuid4()), TENANT, int(time.time()) + 300, roles)
            )
            origin = identity.policy.origin
            headers = {
                "Cookie": f"{identity.cookie_name}={ticket.cookie}",
                "Origin": origin,
                "X-CSRF-Token": ticket.csrf,
            }
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=managed.asgi), base_url=origin
            ) as http:

                async def start(**voice):
                    body = {"mode": "speech", "requestId": uuid4().hex} | voice
                    return await http.post("/v1/console/tickets", json=body, headers=headers)

                assert (await start()).status_code == 200
                read.assert_not_awaited()
                response = await start(voice="marin")
                assert response.status_code == (200 if v2 else 503)
                assert v2 or response.json()["code"] == "test_unavailable"
                assert read.await_count == int(v2)
                limits = managed.api.state.management_repository.validator.conversation_limits()
                assert (limits is not None) is v2

    asyncio.run(scenario())


def run_ended(data, v2):
    """Two messages; the runtime ends the conversation at the first."""

    async def handler(_request):
        return sse(("conversation", {"conversationId": "conversation-1"}), ("ended", data))

    browser, requests, _tokens = run_text_session(handler, ["First", "Second"], v2=v2)
    assert len(requests) == 1
    return browser


@pytest.mark.parametrize("v2", [False, True])
def test_a_text_test_ends_with_the_reason_of_the_runtime(v2):
    browser = run_ended({"code": "service_unavailable"}, v2)

    last = browser.displayed[-1]
    assert (last["type"], last["code"]) == ("ended", "service_unavailable")
    assert last["cleanupStatus"] == "complete"
    assert [message["type"] for message in browser.displayed].count("ended") == 1
    assert browser.closed[0] == 1000


@pytest.mark.parametrize(
    "data",
    [
        {"code": "stopped"},
        {"code": "service_unavailable", "detail": "private"},
        {"code": ["service_unavailable"]},
        {},
        "service_unavailable",
    ],
)
def test_a_text_test_refuses_any_other_end(data):
    browser = run_ended(data, True)

    assert "ended" not in [message["type"] for message in browser.displayed]
    assert browser.closed[0] == 1008


def test_only_the_v2_shell_asks_for_turn_timing(monkeypatch):
    from management_app import composition

    options: dict[str, Any] = {}

    class Recorded(composition.TestSessionClient):
        def __init__(self, **keywords: Any) -> None:
            options.update(keywords)
            super().__init__(**keywords)

    monkeypatch.setattr(composition, "TestSessionClient", Recorded)

    async def handler(_request):
        return reply()

    legacy = {"CALLER_MANAGEMENT_SHELL": "legacy"}
    for shell, settings in (
        ({}, None),
        (legacy, None),
        (INT_SHELL, {"turnTiming": True, "toolStatus": True}),
        (legacy, None),  # switched back
    ):
        options.clear()
        registry = V2 if shell is INT_SHELL else RELEASE
        asyncio.run(compose(settings_for(monkeypatch, shell), registry=registry))
        browser, requests, _tokens = run_text_session(
            handler, ["Synthetic question"], v2=options["v2"]
        )
        assert len(browser.opened) == len(requests) == 1
        for request in browser.opened + requests:
            body = json.loads(request.content)
            assert body.get("settings") == settings and ("settings" in body) is bool(settings)
        client, socket, _runtime, permit, _credentials, sent, *_rest = build_active_relay_case(
            v2=options["v2"]
        )
        run_relay(client, socket, permit)
        start = json.loads(sent[0])
        # A text test asks when a tool runs, a voice test when a request starts and ends.
        voice = settings and {"turnTiming": True, "requestStatus": True}
        assert start.get("settings") == voice and ("settings" in start) is bool(voice)


@pytest.mark.parametrize("v2", [False, True])
@pytest.mark.parametrize("evaluation", [False, True])
def test_ready_sessions_have_owners_only_when_turn_judging_is_enabled(monkeypatch, v2, evaluation):
    from management_app import composition
    from tests.evaluation_double import AuditDouble, ControlDouble, RecordsDouble

    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "evaluation-control": ControlDouble(),
        "evaluation-records": RecordsDouble(),
        "evaluation-audit": AuditDouble(),
    }
    changes = (INT_SHELL if v2 else {}) | (EVALUATION if evaluation else {})
    settings = settings_for(monkeypatch, changes)
    with patch.object(
        composition, "TestSessionClient", side_effect=composition.TestSessionClient
    ) as relay:
        managed = asyncio.run(compose(settings, registry=V2 if v2 else RELEASE))
    enabled = v2 and evaluation
    assert hasattr(managed.api.state, "turn_judging") == enabled
    assert hasattr(managed.api.state, "session_callers") == enabled
    # A review needs no test session, only the evaluation setting.
    assert hasattr(managed.api.state, "prompt_reviews") == evaluation
    note = relay.call_args.kwargs["note"]

    async def handler(_request):
        return reply()

    text, _, _ = run_text_session(handler, ["Synthetic question"], note=note, v2=v2)
    client, browser, _, permit, _, _, voice, *_ = build_active_relay_case(note=note, v2=v2)
    run_relay(client, browser, permit)
    text_ready = next(event for event in text.displayed if event["type"] == "ready")
    voice_ready = next(event for event in voice if event["type"] == "ready")
    if enabled:
        service = managed.api.state.turn_judging
        for ready in (text_ready, voice_ready):
            assert service._sessions.mode(ready["sessionId"], permit.actor_id) == ready["mode"]
    else:
        assert note is None


@pytest.mark.parametrize(
    "registry,changes", [(V2, {}), (LEGACY, NOTIFICATIONS), (V2, NOTIFICATIONS)]
)
def test_notifications_exist_only_in_v2_with_the_storage_enabled(monkeypatch, registry, changes):
    from tests.notifications_double import NotificationsDouble

    container = NotificationsDouble()
    Cosmos.shared = {
        "configuration": ContainerDouble(),
        "configuration-audit": Audit(),
        "notifications": container,
    }
    opened = []

    def client(self, name):
        opened.append(name)
        return self.containers[name]

    monkeypatch.setattr(Cosmos, "get_container_client", client)
    enabled = registry.v2 and bool(changes)
    base = INT_SHELL if registry.v2 else {}

    async def scenario():
        settings = settings_for(monkeypatch, base | changes)
        managed = await compose(settings, registry=registry)
        async with lifecycle(managed.api, settings):
            pass
        return managed.api.openapi()["paths"]

    paths = asyncio.run(scenario())
    assert ("/v2/notifications" in paths) == ("notifications" in opened) == enabled
    assert ("/v2/notifications/read" in paths) == enabled and container.calls == []


def test_a_deployed_console_knows_the_approver_role_but_serves_no_approval(monkeypatch):
    Cosmos.shared = {"configuration": ContainerDouble(), "configuration-audit": Audit()}
    settings = settings_for(monkeypatch, INT_SHELL | APPROVER)
    paths = asyncio.run(compose(settings, registry=V2)).api.openapi()["paths"]
    assert paths and not [path for path in paths if path.startswith("/draft")]
    for change in (REQUIRED, APPROVER | REQUIRED):
        code = (
            "approval_needs_drafts" if "CALLER_APPROVER_ROLE" in change else "approval_needs_role"
        )
        for name, value in change.items():
            monkeypatch.setenv(name, value)
        if "CALLER_APPROVER_ROLE" not in change:
            monkeypatch.delenv("CALLER_APPROVER_ROLE")
        with pytest.raises(StartupError, match=f"^{code}$"):
            asyncio.run(compose(Settings(), registry=V2))
