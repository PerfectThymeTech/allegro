"""Owned HTTPS browser-test host; fixture sessions cannot be loaded by the shipped app."""

import asyncio
import copy
import json
import os
import secrets
import ssl
import struct
import time
import wave
from contextlib import asynccontextmanager, contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from pathlib import Path
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

import httpx
import httpx2
import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import HTTPException
from reflex.config import get_config
from starlette.background import BackgroundTasks
from starlette.responses import JSONResponse, RedirectResponse

import management_app.security as management_security
import management_app.state.settings as settings_state
from management_app.adapters.audit_repository import LocalAuditRepository
from management_app.adapters.backend_connection import TurnPermits
from management_app.adapters.clip_store import ClipStore
from management_app.adapters.configuration_repository import (
    LocalConfigurationRepository,
    verified_revision,
)
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.adapters.judge_client import JudgeFailed
from management_app.adapters.mcp import McpTransport
from management_app.adapters.notification_store import NotificationStore
from management_app.adapters.test_session_client import TestSessionClient, direct_socket
from management_app.adapters.text_relay import ActiveRevision
from management_app.api.agent_history import create_router as agent_history_router
from management_app.api.agent_tools import create_router as agent_tools_router
from management_app.api.caller_audio import create_router as caller_audio_router
from management_app.api.capabilities import create_router as capability_router
from management_app.api.clips import create_router as clip_router
from management_app.api.configuration import create_router
from management_app.api.mcp_servers import create_router as mcp_servers_router
from management_app.api.notifications import create_router as notifications_router
from management_app.api.releases import create_router as releases_router
from management_app.api.runtime_configuration import create_router as runtime_router
from management_app.api.runtime_test_revision import create_router as named_revision_router
from management_app.api.status import create_router as status_router
from management_app.api.test_sessions import create_router as test_router
from management_app.api.voice_samples import clips
from management_app.api.voice_samples import create_router as voice_samples_router
from management_app.composition import remembered_status
from management_app.health import create_health_api
from management_app.management_app import create_app, editor_asgi
from management_app.models.answer_limits import SUGGESTED
from management_app.models.capabilities import ApprovedCapabilities
from management_app.models.evaluation import EvaluationRefused, TurnTakingJudge, parse
from management_app.models.evaluation_runs import (
    AnswerGroup,
    AnswerTime,
    Counts,
    JudgeRef,
    Message,
    Run,
    RunAnswers,
    RunCaller,
    RunDraft,
    RunFigures,
)
from management_app.models.judging import Finding, Result
from management_app.observability import Telemetry
from management_app.page_registry import RELEASE, V2, Badge
from management_app.reflex_security import ReflexEventGuard
from management_app.security import (
    EntraPolicy,
    IdentityService,
    LoginFlow,
    Principal,
    ServerSession,
    SessionStore,
    TestPermitSigner,
    TokenVerifier,
    create_auth_router,
)
from management_app.services.answer_times import judged_by
from management_app.services.audit import AuditService
from management_app.services.caller_runs import CallerConversation, Latest, Overview, Score
from management_app.services.caller_tries import Conversation
from management_app.services.capability_gateway import CapabilityGateway
from management_app.services.capability_policy import CapabilityPolicy
from management_app.services.configuration_publication import runtime_projection
from management_app.services.configuration_validation import ConfigurationValidator
from management_app.services.conversation_insights import Finding as Insight
from management_app.services.conversation_insights import Insights, InsightsUnavailable
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.evaluation_clips import Clips
from management_app.services.evaluation_runs import Estimate, PlannedCaller, details
from management_app.services.judging import Choice, ModelPlaces
from management_app.services.notifications import Notifications
from management_app.services.overview_kpis import OverviewKpis
from management_app.services.overview_traffic import OverviewTraffic
from management_app.services.prompt_review import PromptReviews
from management_app.services.quality_comparison import Comparison, EarlierTimes, LiveRun
from management_app.services.quality_runs import Parts, QualityOverview, Trend
from management_app.services.run_summary import summarize
from management_app.services.run_target import Target
from management_app.services.session_caller import SessionCaller
from management_app.services.single_runs import SingleOverview
from management_app.services.test_revisions import NamedRevisions, RevisionChoices
from management_app.services.turn_judging import OwnSessions, TurnJudging
from management_app.services.voice_conversation import Sound
from management_app.settings import Display, Settings
from management_app.state.conversation_export import ConversationExport
from management_app.state.conversations import ConversationsServices
from management_app.state.editor_draft import EditorServices
from management_app.state.live_now import LiveNowServices
from management_app.state.overview import OverviewServices
from management_app.state.test_console import ConsoleServices
from management_app.state.test_session import LabServices
from tests.conftest import capability_graph_document
from tests.conversation_records import (
    RecordReadError,
    Records,
    RecordsOff,
    fixture_conversations,
    record,
)
from tests.evaluation_double import (
    CALLER,
    DATASET,
    DATASET_ID,
    HANDOVER_JUDGE,
    JUDGE,
    TOOL_USE_JUDGE,
    TURN_TAKING_JUDGE,
    AuditDouble,
    BlobsDouble,
    ControlDouble,
)
from tests.gallery import gallery
from tests.integration.test_evaluation_speech import Speaking
from tests.notifications_double import Log, NotificationsDouble
from tests.unit.test_mcp_servers import FakeServer
from tests.unit.test_mcp_servers import resolver as mcp_resolver
from tests.unit.test_mcp_servers import tool as mcp_tool

get_config().app_module_import = "tests.editor_app"
fixture_path = Path(os.environ["CALLER_EDITOR_TEST_FIXTURE"])
fixture = json.loads(fixture_path.read_text())
backend_path = Path(__file__).resolve().parents[3] / "code/backend"
settings = Settings()
if fixture["mode"] != "local" or settings.mode != "local":
    raise ValueError("test_identity_live_mode_prohibited")


def unavailable_badge(principal: Principal) -> None:
    raise RuntimeError("fixture_badge_unavailable")


# No clips until a test asks for them, as in the app before the clips are added.
SAMPLES = fixture_path.with_name("voice-samples")
SAMPLES.mkdir(exist_ok=True)
settings_state.clips = lambda: clips(SAMPLES)

registry = RELEASE
display = None
if fixture.get("shell_v2") is not None:
    display = Display(**fixture["shell_v2"])
    providers = {
        "overview": lambda principal: Badge("2", "warn", "2 warnings"),
        "studio": lambda principal: None,
        "channels": unavailable_badge,
    }
    registry = replace(
        V2,
        pages=tuple(
            page
            if page.id in {"callers", "datasets", "judges"}
            else replace(page, badge_provider=providers.get(page.id))
            for page in V2.pages
        ),
    )

origin = fixture["origin"]
fixture_namespace = uuid5(NAMESPACE_URL, fixture_path.resolve().as_uri())
policy = EntraPolicy(
    tenant_id=str(uuid5(fixture_namespace, "tenant")),
    client_id=str(uuid5(fixture_namespace, "client")),
    api_audience=str(uuid5(fixture_namespace, "api")),
    origin=origin,
    manager_role="Configuration.Manager",
    manager_scope="Configuration.ReadWrite",
)


identity_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FixtureKeys:
    """The fixture's own signing key; the test host never reaches an identity provider."""

    async def signing_keys(self):
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(identity_key.public_key()))
        public.update({"kid": "fixture-identity-key", "use": "sig", "alg": "RS256"})
        return {"keys": [public]}


class FixtureOidc:
    """Sign-in double: the browser test answers the authorize URL with a form post.

    The `code` names the fixture user and roles as `<name>:<roles>` (roles joined by `+`,
    `none` for neither); `fail` makes the exchange fail like a cancelled sign-in.
    """

    async def begin(self, state):
        nonce = secrets.token_urlsafe(16)
        return LoginFlow(
            url=f"https://login.microsoftonline.com/{policy.tenant_id}/oauth2/v2.0/authorize"
            f"?state={state}&client_id={policy.client_id}",
            state=state,
            private=nonce,
        )

    async def finish(self, flow, response):
        name, _, roles = response.get("code", "").partition(":")
        if name not in fixture["identities"] or roles == "fail":
            raise ValueError("fixture_sign_in_failed")
        now = int(time.time())
        token = jwt.encode(
            {
                "iss": policy.issuer,
                "tid": policy.tenant_id,
                "aud": policy.client_id,
                "oid": str(uuid5(fixture_namespace, "manager/" + name)),
                "sub": "fixture-" + name,
                "iat": now - 5,
                "nbf": now - 5,
                "exp": now + 3600,
                "ver": "2.0",
                "nonce": flow.private,
                "roles": fixture_roles(roles),
                "name": "Fixture " + name,
                "preferred_username": name + "@fixture.example",
            },
            identity_key,
            algorithm="RS256",
            headers={"kid": "fixture-identity-key"},
        )
        return token, flow.private


test_role = "Conversation.Tester"
approver_role = "Release.Approver"


def fixture_roles(value: str) -> list[str]:
    names = {"editor": policy.manager_role, "tester": test_role, "approver": approver_role}
    requested = [] if value in {"", "none"} else value.split("+")
    if any(name not in names for name in requested):
        raise HTTPException(400, "unknown_fixture_role")
    return [names[name] for name in requested]


sessions = SessionStore(policy=policy)
catalog = capability_graph_document()
catalog["tools"] += [
    {**catalog["tools"][0], "toolId": "tool-remote", "name": "Remote"}
    | {"mcpConnectionId": "connection-two"},
    {**catalog["tools"][0], "toolId": "tool-records", "name": "Records", "mcpConnectionId": None},
]
catalog["mcpConnections"].append(
    {**catalog["mcpConnections"][0], "connectionId": "connection-two", "name": "Second connection"}
)
reviewed = ApprovedCapabilities.from_reviewed(
    catalog, direct_actions={"tool-records": [f"record-{number}" for number in range(128)]}
)
identity = IdentityService(
    policy=policy, verifier=TokenVerifier(policy=policy, keys=FixtureKeys()), sessions=sessions
)
validator = ConfigurationValidator(
    policy=json.loads(
        (Path(__file__).resolve().parents[2] / "contracts/secret-detection-policy.json").read_text()
    ),
    approved_secret_aliases=frozenset({"fixture-connection"}),
    approved_destination_refs=frozenset({"fixture-public-endpoint"}),
    reviewed=reviewed,
    console_servers=True,
)
api = create_health_api(settings)
notification_storage = NotificationsDouble()
notifications: Notifications | None = None
if fixture.get("synthetic_drafts") is True:
    from management_app.adapters.audit_repository import DisposableAuditSink
    from management_app.adapters.configuration_repository import (
        GuardedConfigurationRepository,
        SyntheticBinding,
        SyntheticPartition,
    )
    from management_app.adapters.draft_repository import DraftRepository
    from management_app.composition import compose_synthetic_drafts
    from management_app.security import DraftAccess
    from management_app.services.draft_recovery import SystemClock
    from management_app.services.quality_gate import QualityGate
    from management_app.services.quality_result import QualityResult
    from management_app.services.release_approval import ApprovalPolicy
    from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

    class MadeUpGate(QualityGate):
        """Requires that the made-up run of the Quality page passed."""

        def __init__(self):
            super().__init__(lambda: None, required=True)

        async def result(self, _draft):
            seen = await api.state.quality_runs("").overview(SOMEONE)
            return QualityResult(seen.latest, seen.outdated)

    binding = SyntheticBinding(fixture_namespace.hex)

    class FixtureAuthority:
        environment_ref = binding.environment_ref
        editors = {
            str(uuid5(fixture_namespace, "manager/" + name)) for name in fixture["identities"]
        }

        def __init__(self):
            self.binding = binding

        def authorized(self, principal, role=None):
            # A role never changes after the sign-in here, so the session's roles are right.
            return principal.actor_id in self.editors

        def bind_revocation(self, listener):
            # The browser fixture never revokes; revocation proof stays in-process.
            pass

    class FixtureAudit(AuditContainerDouble, DisposableAuditSink):
        async def create_item(self, *, body, retry_write):
            result = await super().create_item(body=body, retry_write=retry_write)
            self.documents[body["id"]]["_ts"] = int(time.time())
            return result

    partition = SyntheticPartition(binding=binding)
    sink = FixtureAudit()
    sink.binding = binding
    approval = ApprovalPolicy(required=fixture.get("approval") is True, role=approver_role)
    if approval.required:
        notifications = Notifications(NotificationStore(notification_storage), Log())
    quality = MadeUpGate() if fixture.get("quality") is True else None
    repository = GuardedConfigurationRepository(
        partition,
        validator,
        approval_required=approval.required,
        quality_required=quality is not None,
    )
    # The browser host never starts recovery; the system clock only satisfies the builder.
    synthetic = compose_synthetic_drafts(
        api,
        DraftAccess(identity, FixtureAuthority()),
        DraftRepository(repository, time.time, 3600, 86400),
        sink,
        SystemClock(),
        notifications=notifications,
        approval=approval,
        quality=quality,
        environment="INT",
    )
    guard, copies = synthetic.guard, synthetic.copies
else:
    if registry.v2:
        notifications = Notifications(NotificationStore(notification_storage), Log())
    if fixture.get("live_drafts") is True:
        from management_app.adapters.configuration_repository import CosmosConfigurationRepository
        from management_app.composition import compose_live_drafts, live_draft_store
        from management_app.services.draft_recovery import SystemClock
        from tests.conftest import CosmosStandIn
        from tests.unit.test_configuration_bootstrap_audit import AuditContainerDouble

        # As in the live composition: only the drafts write through the partition.
        store = CosmosStandIn(time.time)
        repository = CosmosConfigurationRepository(container=store, validator=validator)
        # Its recovery never starts here; `test_live_composition.py` covers that.
        live_drafts = compose_live_drafts(
            api,
            *live_draft_store(
                identity,
                store,
                validator,
                environment_ref="live-fixture",
                signing_key=identity_key,
                audit_seconds=86400,
            ),
            AuditContainerDouble(),
            SystemClock(),
            notifications=notifications,
        )
        guard, copies = live_drafts.guard, live_drafts.copies
    else:
        repository = LocalConfigurationRepository(validator=validator)
        guard, copies = ReflexEventGuard(identity=identity), None
    api.include_router(
        create_router(
            repository=repository,
            identity=identity,
            validator=validator,
            audit=AuditService(repository=LocalAuditRepository()),
            notifications=notifications,
        )
    )
test_telemetry = Telemetry("management", "local", registry=registry)
api.state.telemetry = test_telemetry
api.include_router(
    create_auth_router(
        identity=identity,
        oidc=FixtureOidc(),
        test_role=test_role,
        approver_role=approver_role,
        telemetry=test_telemetry,
        registry=registry,
        display=display,
        notifications=notifications is not None,
    )
)
if notifications is not None:
    api.include_router(
        notifications_router(
            notifications=notifications,
            identity=identity,
            test_role=test_role,
            approver_role=approver_role,
            audit=AuditService(repository=LocalAuditRepository()),
        )
    )
if registry.v2:
    api.include_router(
        releases_router(
            repository=repository,
            identity=identity,
            audit=AuditService(repository=LocalAuditRepository()),
        )
    )
    api.include_router(
        agent_history_router(
            repository=repository,
            identity=identity,
            audit=AuditService(repository=LocalAuditRepository()),
        )
    )
    api.include_router(
        agent_tools_router(
            repository=repository,
            identity=identity,
            audit=AuditService(repository=LocalAuditRepository()),
        )
    )
    # Only the security interface is used here: no runtime calls this host.
    api.include_router(
        capability_router(
            gateway=SimpleNamespace(),
            repository=repository,
            runtime_identity=SimpleNamespace(),
            manager_identity=identity,
            telemetry=test_telemetry,
            audit=AuditService(repository=LocalAuditRepository()),
            audit_retention_seconds=86400,
        )
    )
    api.include_router(
        voice_samples_router(
            identity=identity,
            audit=AuditService(repository=LocalAuditRepository()),
            folder=SAMPLES,
        )
    )


# Each address of this local server shows one problem; "/mcp" works and "/slow" answers on release.
mcp_release = asyncio.Event()
MCP_TOOLS = [
    mcp_tool(
        "search_docs",
        description="Searches the <b>public</b> documentation.",
        annotations={"readOnlyHint": True},
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for"},
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
    ),
    mcp_tool("read_page", description="Reads a page."),
    mcp_tool("delete_page", annotations={"destructiveHint": True, "readOnlyHint": False}),
    mcp_tool("long_page", description="x" * 5000),
]


mcp_tried = []


def mcp_server():
    """A server that answers a call with its inputs, and fails for the word FAIL."""

    def call(payload):
        inputs = payload["params"].get("arguments") or {}
        mcp_tried.append(inputs.get("query"))
        if inputs.get("query") == "FAIL":
            return httpx2.Response(500)
        result = {"content": [], "structuredContent": {"found": "<b>1</b>", "inputs": inputs}}
        return httpx2.Response(200, json={"jsonrpc": "2.0", "id": payload["id"], "result": result})

    return FakeServer(tools=copy.deepcopy(MCP_TOOLS), **{"tools/call": call})


class McpPages:
    def __init__(self):
        self.server = mcp_server()

    async def __call__(self, request):
        path = request.url.path
        if path == "/slow" or b"WAIT" in request.content:
            await mcp_release.wait()
        if path == "/sign-in":
            return httpx2.Response(401)
        if path == "/page":
            return httpx2.Response(200, text="<html></html>")
        if path == "/down":
            raise httpx2.ConnectError("unreachable")
        if path == "/many":
            return await FakeServer(tools=[mcp_tool(f"tool_{n}") for n in range(129)])(request)
        if path == "/none":
            return await FakeServer(tools=[])(request)
        return await self.server(request)


mcp_pages = McpPages()
mcp_gateway = CapabilityGateway(
    repository=repository,
    policy=CapabilityPolicy(
        reviewed=ApprovedCapabilities(), destinations={}, detector=validator.detector
    ),
    transport=None,
    telemetry=None,
    servers=McpTransport(resolver=mcp_resolver(), network=httpx2.MockTransport(mcp_pages)),
)
api.include_router(
    mcp_servers_router(
        gateway=mcp_gateway,
        identity=identity,
        audit=AuditService(repository=LocalAuditRepository()),
    )
)


@api.get("/_test/mcp-servers/{mode}")
async def fixture_mcp_servers(mode: str):
    """Switch the setting, change the tools, let the slow address answer, or list what was tried."""
    if mode == "tried":
        return {"tried": mcp_tried}
    if mode == "release":
        mcp_release.set()
    elif mode == "changed":
        mcp_pages.server.tools[0]["description"] = "Searches everything."
        del mcp_pages.server.tools[1]
    elif mode in {"on", "off"}:
        mcp_tried.clear()
        mcp_release.clear()
        mcp_pages.server = mcp_server()
        api.state.editor_services = replace(api.state.editor_services, mcp_servers=mode == "on")
    else:
        raise HTTPException(400, "unknown_fixture_mcp_servers")
    return {"mode": mode}


@api.get("/_test/voice-samples/{mode}")
def fixture_voice_samples(mode: str):
    """Synthetic clips: two that outlast every wait, a short and a damaged one. Nuri has none."""
    if mode not in {"on", "off"}:
        raise HTTPException(400, "unknown_fixture_samples")
    for path in SAMPLES.glob("*.wav"):
        path.unlink()
    if mode == "on":
        for voice, seconds in {"marin": 60, "quartz": 60, "brise": 0.3}.items():
            with wave.open(str(SAMPLES / f"{voice}.wav"), "wb") as clip:
                clip.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                clip.writeframes(bytes(int(seconds * 8000) * 2))
        (SAMPLES / "vesper.wav").write_bytes(b"not a clip")
    return {"mode": mode}


faults: dict[str, dict[str, float]] = {}
overview_reads: list[str] = []
# The paths of the delayed or changed answers that have been sent.
sent_faults: list[str] = []
# Real time never moves `later`, so the speed of the machine cannot expire the live values.
live_now = {"running": 0, "since": 0.0, "later": 0.0, "fail": False, "off": False, "reads": 0}


MOVE_RUN = "https://github.com/PerfectThymeTech/allegro/actions/runs/123"
FAULTY_PREFIXES = ("/v2/revisions", "/v2/agents/", "/v2/voices/", "/v2/runtime/test-revisions/")


@api.middleware("http")
async def fixture_faults(request, call_next):
    # Delayed or failing responses for the page loading and error states.
    if request.url.path == "/v1/status":
        overview_reads.append(request.url.path)
    fault = faults.get(request.url.path)
    if fault and request.method == "GET":
        await asyncio.sleep(fault.get("delay", 0))
        if fault.get("fail"):
            return JSONResponse({"code": "fixture_failure"}, status_code=503)
        if fault.get("unrouted"):
            # No publication can remove a pre-defined agent, so only the response loses it.
            response = await call_next(request)
            graph = json.loads(b"".join([part async for part in response.body_iterator]))
            graph["agents"] = [row for row in graph["agents"] if row["role"] != "routing"]
            return JSONResponse(graph, headers={"ETag": response.headers["ETag"]})
        if fault.get("moved"):
            # Only the workflow publishes with a run, so only the response gets two origins.
            response = await call_next(request)
            page = json.loads(b"".join([part async for part in response.body_iterator]))
            page["revisions"][0] |= {"origin": "From TST, R28", "run": MOVE_RUN}
            page["revisions"][1] |= {"origin": "From TST, R27"}
            return JSONResponse(page)
        response = await call_next(request)
        tasks = BackgroundTasks([response.background] if response.background else None)
        tasks.add_task(sent_faults.append, request.url.path)
        response.background = tasks
        return response
    return await call_next(request)


@api.get("/_test/sent-faults")
async def fixture_sent_faults(path: str):
    return {"count": sent_faults.count(path)}


@api.get("/_test/permission-etag")
async def fixture_permission_etag():
    return (await repository.read_authority())["_etag"]


@api.get("/_test/fault")
async def fixture_fault(
    path: str,
    delay: float = 0,
    fail: bool = False,
    nothing: bool = False,
    unrouted: bool = False,
    incomplete: bool = False,
    no_waits: bool = False,
    off: bool = False,
    moved: bool = False,
):
    known = {
        "/v2/configuration",
        "/v1/status",
        "live-revision",
        "overview-kpis",
        "overview-names",
        "conversations",
        "conversations-number",
        "conversations-detail",
        "conversations-insights",
        "revision-list",
    }
    # Past the ten seconds after which the pages give up.
    if not (path in known or path.startswith(FAULTY_PREFIXES)) or not 0 <= delay <= 12:
        raise HTTPException(400, "unknown_fixture_fault")
    if delay == 0 and not any((fail, nothing, unrouted, incomplete, no_waits, off, moved)):
        faults.pop(path, None)
    else:
        faults[path] = {
            "delay": delay,
            "fail": float(fail),
            "nothing": float(nothing),
            "unrouted": float(unrouted),
            "incomplete": float(incomplete),
            "no_waits": float(no_waits),
            "off": float(off),
            "moved": float(moved),
        }
    return {"faults": faults}


@api.get("/_test/overview-reads")
async def fixture_overview_reads():
    return {"count": len(overview_reads)}


own_sessions = OwnSessions()
JUDGE_IDS = [f"judge-{number:032x}" for number in (1, 2, 3)]
SOMEONE = Actor("made-up-key", "Made-up Editor", editor=True, tester=False)


class JudgingDouble:
    """Two finished conversations, or none, and a verdict that quotes what it was asked."""

    def __init__(self, found: bool) -> None:
        self.found, self.asked = found, False
        self.hold: asyncio.Event | None = None
        self.started = self.cancelled = 0
        self.places = ModelPlaces()

    async def conversations(self, _actor):
        found = [Choice(3, 0, "Made-up lost card"), Choice(2, 0, "Made-up new address")]
        return found if self.found else []

    async def attempt(self, _actor, run, _item, judge):
        reason = f"Run {run} was judged with: {judge['rubric']}"
        return Finding(outcome="unsure", turn=2, reason=reason), 2.4

    def require_editor(self, actor):
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    def count_try(self, _actor):
        pass

    @asynccontextmanager
    async def one_try(self):
        yield

    async def try_on(self, judge, turn, _session_id):
        """The name of the judge says how it ends. The one that is busy answers when asked again."""
        if self.hold is not None:
            self.started += 1
            try:
                await self.hold.wait()
            except asyncio.CancelledError:
                self.cancelled += 1
                raise
        reason = f"{judge.name} read {len(turn.texts) - 1} turns."
        if "busy" in judge.name and not self.asked:
            self.asked = True
            return Finding(outcome="error", cause="unavailable")
        return Finding(outcome="fail" if "strict" in judge.name else "pass", turn=1, reason=reason)


class WriterDouble:
    """Writes a caller that says how much it read, waits for a test, or can't be reached."""

    def __init__(self) -> None:
        self.failing, self.free = False, asyncio.Event()
        self.task: asyncio.Task | None = None

    async def written_caller(self, request, **_ids):
        if self.failing:
            raise JudgeFailed("unavailable")
        self.task = asyncio.current_task()
        await self.free.wait()
        said = [message for message in request["transcript"] if message["speaker"] == "caller"]
        words = {"instructions": f"Say {len(said)} things about your lost card."}
        return {key: CALLER[key] for key in CALLER if key not in {"channel", "judges"}} | words


writer = WriterDouble()


@api.get("/_test/written/{mode}")
async def fixture_written(mode: str, complete: bool = False):
    """The runtime fails, holds the written caller back, or sends it."""
    if mode not in {"fail", "hold", "send"}:
        raise HTTPException(400, "unknown_fixture_written")
    writer.failing = mode == "fail"
    if mode == "send":
        writer.free.set()
        if complete:
            # Wait for Reflex to handle the reply, not just for the double to return it.
            assert writer.task is not None, "No caller is being written"
            await asyncio.shield(writer.task)
    else:
        writer.free.clear()
        writer.task = None
    return {"mode": mode}


REVIEW = {
    "summary": "Clear, but a limit is missing.",
    "suggestions": [
        {
            "important": True,
            "title": "Say what to do without an answer",
            "reason": "The agent may make up a fee.",
            "field": "prompt",
            "passage": "Help with fees.",
            "newText": "Help with fees. If you don't know a fee, say so.",
        },
        {
            "important": False,
            "title": "Speak in short sentences",
            "reason": "A caller can't follow a list.",
            "field": "prompt",
            "passage": "Read out the list.",
            "newText": "Name up to three points.",
        },
        {
            "important": False,
            "title": "Say when to hand over",
            "reason": "Other agents can't tell this one apart.",
            "field": "description",
            "passage": "",
            "newText": "Questions about fees.",
        },
    ],
}
FINE = {"summary": "This prompt is fine.", "suggestions": []}


class ReviewDouble:
    """Reviews a prompt, waits for a test, or can't be reached."""

    def __init__(self) -> None:
        self.mode, self.free = "send", asyncio.Event()

    async def prompt_review(self, _request):
        if self.mode == "hold":
            await self.free.wait()
        if self.mode == "fail":
            raise JudgeFailed("unavailable")
        return FINE if self.mode == "fine" else REVIEW


@api.get("/_test/review/{mode}")
async def fixture_review(mode: str):
    """The runtime holds the review back until `release`, sends it, finds nothing or fails."""
    if mode == "release":
        api.state.prompt_reviews._client.free.set()
        return {"mode": mode}
    reviewer = ReviewDouble()
    reviewer.mode = mode
    api.state.prompt_reviews = PromptReviews(JudgingDouble(True), reviewer, validator.detector)
    return {"mode": mode}


@api.get("/_test/judges/{mode}")
async def fixture_judges(mode: str):
    """Made-up judges in memory: none set up, an empty library, three judges, or a change.

    With `gates` the three count for the release gate and can judge a turn and a caller.
    """
    if mode == "progress":
        judging = api.state.judging
        return {"started": judging.started, "cancelled": judging.cancelled}
    if mode == "release":
        api.state.judging.hold.set()
    elif mode in {"empty", "some", "gates", "held"}:
        control = ControlDouble()
        api.state.evaluation_control = control
        api.state.judging = JudgingDouble(mode == "some")
        api.state.evaluation = EvaluationService(
            EvaluationStore(control, AuditDouble()), validator.detector
        )
        api.state.turn_judging = TurnJudging(api.state.judging, api.state.evaluation, own_sessions)
        api.state.session_callers = SessionCaller(api.state.judging, writer, own_sessions)
        if mode == "held":
            api.state.judging.hold = asyncio.Event()
        if mode != "empty":
            contents = (JUDGE | {"gate": False}, HANDOVER_JUDGE, TOOL_USE_JUDGE)
            if mode in {"gates", "held"}:
                names = ("The calm one", "The strict one", "The busy one")
                gates = TOOL_USE_JUDGE | {"gate": True, "appliesTo": "both", "channels": "both"}
                contents = tuple(gates | {"name": name} for name in names)
            for item_id, content in zip(JUDGE_IDS, contents, strict=True):
                await api.state.evaluation.save(SOMEONE, "judge", item_id, content, 0)
    elif mode == "missing":
        del api.state.evaluation
        api.state.turn_judging = api.state.session_callers = None
    elif mode in {"fail", "work"}:
        api.state.evaluation_control.failing = mode == "fail"
    elif mode == "change":
        item_id = JUDGE_IDS[0]
        latest = await api.state.evaluation.read(SOMEONE, "judge", item_id)
        await api.state.evaluation.save(
            SOMEONE, "judge", item_id, latest.content | {"channels": "text"}, latest.info.version
        )
    else:
        raise HTTPException(400, "unknown_fixture_judges")
    return {"mode": mode}


CALLER_ID = f"caller-{1:032x}"


# An answer with everything that a page must format, or show as text and never load.
FORMATTED = """Your **December invoice number** is in:

- the letter
- the [portal](https://example.com/portal), not the [old one](http://example.com/old)

<b>Not bold</b> ![Sample](https://example.com/sample.png)"""


class MadeUpTries:
    """One conversation per caller, which goes on only when a test asks for the next message."""

    def __init__(self) -> None:
        self.talks: dict[str, Conversation] = {}
        self.busy = False
        # Whether another instance of the app holds the call.
        self.elsewhere = False
        self.can_record = False

    @contextmanager
    def listen(self, _actor, _number):
        """Half a minute of a quiet sound, all at once; the call ends the sound as well."""
        if self.elsewhere:
            raise EvaluationRefused("not_found")
        sound = Sound(1500)
        for _ in range(1500):
            sound.put_nowait(struct.pack("<h", 300) * 480)
        yield sound

    async def recordable(self, _actor):
        return self.can_record

    async def start(self, actor, caller_id, version, *, record=False):
        if not actor.editor:
            raise EvaluationRefused("forbidden")
        if self.busy:
            raise EvaluationRefused("busy")
        number = len(self.talks) + 1
        now = datetime.now(UTC)
        self.talks[caller_id] = Conversation(
            number, version, 7, now, actor.name, None, "running", [], caller_id == CALLER_ID
        )
        if record:
            self.talks[caller_id] = replace(
                self.talks[caller_id],
                recorded=True,
                recording=f"r_{'a' * 32}_{number:032x}",
            )
        self.say("agent", "Welcome to the made-up hotel line.")
        return number

    def say(self, speaker, text):
        for caller_id, talk in self.talks.items():
            position = len(talk.messages)
            message = Message(
                run=talk.number,
                position=position,
                turn=(position + 1) // 2,
                speaker=speaker,
                agent_name="Made-up reception" if speaker == "agent" else None,
                text=text,
                at=datetime.now(UTC),
            )
            self.talks[caller_id] = replace(talk, messages=[*talk.messages, message])

    async def end(self, actor, number):
        if not actor.editor:
            raise EvaluationRefused("forbidden")
        for caller_id, talk in self.talks.items():
            if talk.number == number:
                run = "a" * 32 if talk.recorded else None
                now = datetime.now(UTC)
                ended = replace(talk, result="cancelled", ended_at=now, deletable=run)
                self.talks[caller_id] = ended

    async def last(self, _actor, caller_id):
        return self.talks.get(caller_id)


api.include_router(
    caller_audio_router(
        identity=identity,
        test_role=test_role,
        tries=SimpleNamespace(listen=lambda *call: api.state.caller_tries.listen(*call)),
        telemetry=test_telemetry,
    )
)


@api.get("/_test/tries/{step}")
async def fixture_tries(step: str):
    """Let the running conversation go on, or let all places be taken or free."""
    tries = api.state.caller_tries
    if step in {"agent", "caller"}:
        texts = {"agent": "Which day would you like? " * 12, "caller": "I need another room."}
        tries.say(step, texts[step])
    elif step == "formatted":
        tries.say("agent", FORMATTED)
    elif step in {"busy", "free"}:
        tries.busy = step == "busy"
    elif step in {"recordable", "unrecordable"}:
        tries.can_record = step == "recordable"
    elif step == "past":
        for caller_id, talk in tries.talks.items():
            ended = talk.ended_at and talk.ended_at - timedelta(minutes=2)
            tries.talks[caller_id] = replace(talk, ended_at=ended)
    elif step in {"here", "elsewhere"}:
        tries.elsewhere = step == "elsewhere"
    else:
        raise HTTPException(400, "unknown_fixture_tries")
    return {"step": step}


class MadeUpRuns:
    """Runs of the text caller, which go on only when a test asks for the next conversation."""

    def __init__(self) -> None:
        judges = [{"id": item_id, "version": 1} for item_id in JUDGE_IDS[:2]]
        self.caller = RunCaller(
            id=f"caller-{2:032x}", version=1, name="Booked hotel", judges=judges
        )
        contents = (JUDGE | {"gate": True}, HANDOVER_JUDGE)
        self.judges = {
            (item_id, 1): parse("judge", content)
            for item_id, content in zip(JUDGE_IDS, contents, strict=False)
        }
        self.runs: list[Run] = []

    async def overview(self, _actor, _known=None):
        ended = [run for run in self.runs if run.ended_at]
        going_on = [details(run) for run in self.runs if not run.ended_at]
        latest = None
        if ended:
            summary = summarize(ended[-1], self.results(ended[-1]), self.judges)
            latest = Latest(details(ended[-1]), [self.caller], summary)
        open_run = going_on[0] if going_on else None
        return Overview([PlannedCaller(self.caller, 60)], 1, open_run, False, latest)

    async def start(self, actor, conversations, total):
        self.begin(actor, conversations, total)

    def begin(self, actor, conversations, total):
        if not actor.editor or total != conversations:
            raise EvaluationRefused("forbidden")
        number, caller = len(self.runs) + 1, {"id": self.caller.id, "version": 1}
        items = [{"position": n, "simulated_caller": caller} for n in range(conversations)]
        run = Run(
            id=f"run-{number}",
            number=number,
            state="active",
            revision_id="made-up-revision",
            revision_number=7,
            datasets=[],
            started_at=datetime.now(UTC),
            started_by="made-up-editor-id",
            started_by_name=actor.name,
            counts=Counts(waiting=conversations, running=0, finished=0, failed=0, cancelled=0),
            items=items,
            callers=[self.caller],
        )
        self.runs.append(run)

    def go_on(self, ending, number=1, **ended):
        """Let this many waiting conversations end."""
        how = {"finished": {"ending": "goal_reached"}, "failed": {"reason": "conversation_broke"}}
        fields = {"state": ending} | how.get(ending, {})
        waiting = [item.position for item in self.runs[-1].items if item.state == "waiting"]
        items = [
            item.model_copy(update=fields) if item.position in waiting[:number] else item
            for item in self.runs[-1].items
        ]
        self.runs[-1] = self.runs[-1].changed(items=items, **ended)

    async def cancel(self, actor, _number):
        if not actor.editor:
            raise EvaluationRefused("forbidden")
        now = datetime.now(UTC)
        self.go_on("cancelled", 200, state="cancelled", ended_at=now, judged_at=now)

    def results(self, run):
        """The first conversation fails; the judge of handovers applies to none."""
        found = []
        for item in run.items:
            if item.state != "finished":
                continue
            said = "Nobody named the new date." if item.position == 0 else "The date is right."
            outcomes = (
                {"outcome": "fail" if item.position == 0 else "pass", "turn": 1, "reason": said},
                {"outcome": "not_applicable", "cause": "no_expected_agent"},
            )
            for ref, outcome in zip(self.caller.judges, outcomes, strict=True):
                found.append(
                    Result(
                        run=run.number,
                        item=item.position,
                        judge=ref,
                        simulated_caller=item.simulated_caller,
                        revision_id=run.revision_id,
                        revision_number=run.revision_number,
                        at=run.started_at,
                        **outcome,
                    )
                )
        return found

    async def conversation(self, _actor, number, position):
        run = self.runs[number - 1]
        texts = (FORMATTED, "I need another day.")
        messages = [
            Message(
                run=number,
                item=position,
                position=place,
                turn=place,
                speaker="caller" if place else "agent",
                agent_name=None if place else "Made-up reception",
                text=text,
                at=run.started_at,
            )
            for place, text in enumerate(texts)
        ]
        scores = []
        for result in self.results(run):
            if result.item == position:
                judge = self.judges[result.judge.id, 1]
                slowest = 5400 if isinstance(judge, TurnTakingJudge) else None
                scores.append(Score(judge.name, judge.gate, result, slowest))
        return CallerConversation(self.caller.name, "goal_reached", None, messages, scores)


@api.get("/_test/runs/{step}")
async def fixture_runs(step: str):
    """Let one conversation of the run end, or all of them with their results."""
    now = datetime.now(UTC)
    if step == "next":
        api.state.caller_runs.go_on("finished")
    elif step == "end":
        api.state.caller_runs.go_on("finished", 200, state="finished", ended_at=now, judged_at=now)
    else:
        raise HTTPException(400, "unknown_fixture_runs")
    return {"step": step}


class MadeUpCallerRuns(MadeUpRuns):
    """Runs of the Simulated callers page, which counts the text callers that are stored."""

    async def overview(self, actor, _known=None):
        seen = await super().overview(actor)
        stored = await api.state.evaluation.items(SOMEONE, "caller")
        number = sum(item.summary["channel"] == "text" for item in stored)
        return replace(seen, callers=seen.callers * number)


class MadeUpQuality(MadeUpRuns):
    """Runs on an editor's draft; a tester sees the same result as one of the live version."""

    changed = failing = passing = False
    # Whether the calls kept the times of their answers.
    timed = False
    # The limits with which the run started.
    limits = None
    # The times of the run that the shown one is compared with.
    earlier = None
    live_run = None

    def __init__(self) -> None:
        super().__init__()
        # How long ago the calls ended.
        self.ago = timedelta()
        self.judges[JUDGE_IDS[2], 1] = parse("judge", TURN_TAKING_JUDGE)

    def begin(self, actor, conversations, total):
        """The conversations after the first one are calls."""
        super().begin(actor, conversations, total)
        run = self.runs[-1]
        calls = [item.model_copy(update={"channel": "voice"}) for item in run.items[1:]]
        self.runs[-1] = run.changed(items=[run.items[0], *calls])

    @staticmethod
    def parts(callers):
        voices = [
            PlannedCaller(
                RunCaller(id=f"caller-{digit:032x}", version=1, name=name, judges=[]),
                360,
                unjudged=name == "Worried Anna",
            )
            for digit, name in ((3, "Worried Anna"), (4, "Calm Ben"))
        ]
        return Parts([], callers, 0, [], 1, Estimate(3, 780, 0), voices=voices)

    def wishing(self, wish):
        """The same runs for the choice of one request."""
        self.wish = wish
        return self

    def results(self, run):
        """The calls keep to the rules of the turn-taking judge, which blocks nothing."""
        found = self.judged(run)
        timed = JudgeRef(id=JUDGE_IDS[2], version=1)
        kept = {"judge": timed, "outcome": "pass", "reason": "The agent kept to every rule."}
        calls = [result for result in found if result.item and result.judge.id == JUDGE_IDS[0]]
        return found + [result.model_copy(update=kept) for result in calls]

    def judged(self, run):
        found = super().results(run)
        if self.passing:
            good = {"outcome": "pass", "reason": "The date is right."}
            return [
                result.model_copy(update=good) if result.outcome == "fail" else result
                for result in found
            ]
        failed = {"outcome": "fail", "reason": "Nobody confirmed the booking."}
        return [
            result.model_copy(update=failed)
            if result.item == 1 and result.outcome == "pass"
            else result
            for result in found
        ]

    async def overview(self, actor, _known=None):
        if self.failing:
            raise EvaluationRefused("unavailable")
        seen = await super().overview(actor)
        draft = Target("draft", "", 14) if actor.editor else None
        live = Target("live", "made-up", 13)
        latest = seen.latest and replace(seen.latest, figures=self.figures())
        if latest and self.limits:
            found = judged_by(self.limits, latest.figures.answers)
            summary = replace(latest.summary, applied=self.limits, limits=found)
            latest = replace(latest, summary=summary)
        if draft and self.wish == "live":
            return QualityOverview(
                target=live,
                draft=draft,
                live=live,
                parts=self.parts(seen.callers),
                going_on=None,
                busy=None,
                latest=self.live_run,
                outdated=False,
                limited=[],
            )
        comparison = Comparison("missing") if draft else None
        if draft and self.live_run:
            comparison = Comparison("ready", LiveRun(self.live_run, []), {0: "new", 1: "new"})
        return QualityOverview(
            target=draft or live,
            draft=draft,
            live=live,
            parts=self.parts(seen.callers),
            going_on=seen.going_on,
            busy="quality" if seen.going_on else None,
            latest=latest,
            outdated=self.changed,
            limited=[],
            comparison=comparison,
            earlier=self.earlier,
            trend=Trend([67, 33], [1240, 1840]),
            deletable=next((run.recordings for run in self.runs if run.ended_at), None)
            if actor.editor
            else None,
        )

    async def recordable(self, _actor):
        return True

    async def start(self, actor, target, total, *, record=False, at_once=1):
        if target.kind == "draft":
            self.begin(actor, 3, total)
            self.runs[-1] = self.runs[-1].changed(purpose="quality", calls_at_once=at_once)
            if record:
                self.record()
            return
        # A run on the live version ends at once, and everything passes in it.
        other, now = MadeUpQuality(), datetime.now(UTC)
        other.passing = True
        other.begin(actor, 3, total)
        other.go_on("finished", 3, state="finished", ended_at=now, judged_at=now)
        found = (await MadeUpRuns.overview(other, actor)).latest
        self.live_run = replace(found, figures=self.measured(100, 1240))

    def record(self):
        """Every call of the run that goes on gets a recording."""
        run, items = self.runs[-1], []
        for item in run.items:
            recording = f"r_{'a' * 32}_{item.position:032x}" if item.position else None
            items.append(item.model_copy(update={"recording": recording}) if recording else item)
        self.runs[-1] = run.changed(items=items, recordings="a" * 32, purpose="quality")

    def figures(self):
        """The first call has the slowest answer without a handover, the second one with it."""
        figures = self.measured(33, 1840)
        if not self.timed:
            return figures
        handover = AnswerGroup(count=12, half_ms=4149, most_ms=8400, slowest=2, slowest_ms=8900)
        direct = AnswerGroup(count=3, slowest=1, slowest_ms=2500)
        answers = RunAnswers(handover=handover, direct=direct, untimed=1, estimated=2)
        return figures.model_copy(update={"answers": answers})

    @staticmethod
    def measured(rate, time):
        return RunFigures(pass_rate=rate, response_ms=time, voice_turns=20)

    async def conversation(self, actor, number, position):
        found = await super().conversation(actor, number, position)
        said = [line.model_copy(update={"at": line.at - self.ago}) for line in found.messages]
        found = replace(found, messages=said)
        if position != 0:
            run = self.runs[number - 1]
            recording = run.items[position].recording
            about = {"spoken": True, "recording": recording}
            ended = run.ended_at and run.ended_at - self.ago
            about |= {"started_at": run.started_at - self.ago, "ended_at": ended}
            if self.timed:
                times = {"turn": 1, "answer_ms": 8900, "first_sound_ms": 900}
                about["answers"] = [AnswerTime(**times, handover=True, estimated=False)]
            return replace(found, caller_id=self.caller.id, **about)
        return replace(
            found,
            dataset="Made-up bookings",
            expected="The caller hears the new date.",
            dataset_id=f"dataset-{1:032x}",
        )


async def _set_limits(**changed: int) -> None:
    service = api.state.evaluation
    stored = await service.limits(SOMEONE)
    content = SUGGESTED.model_copy(update=changed).model_dump(by_alias=True, exclude={"version"})
    await service.save_limits(SOMEONE, content, stored.version)


@api.get("/_test/quality/{step}")
async def fixture_quality(step: str):
    """Set the page up, let its run go on or end, change the draft, or let reading fail or work."""
    if step == "new":
        double = MadeUpQuality()
        api.state.quality_runs = lambda _digest, wish="draft": double.wishing(wish)
        await _set_limits()
        return {"step": step}
    runs, now = api.state.quality_runs(""), datetime.now(UTC)
    if step == "next":
        runs.go_on("finished")
    elif step == "end":
        runs.go_on("finished", 200, state="finished", ended_at=now, judged_at=now)
    elif step == "past":
        runs.ago = timedelta(minutes=2)
    elif step == "change":
        runs.changed = True
    elif step in {"fail", "work"}:
        runs.failing = step == "fail"
    elif step == "pass":
        runs.passing = True
    elif step == "times":
        runs.timed = True
    elif step == "earlier":
        handover = AnswerGroup(count=11, half_ms=4100, most_ms=6400, slowest=1, slowest_ms=7000)
        times = RunAnswers(handover=handover, direct=AnswerGroup(count=0), untimed=0, estimated=0)
        runs.earlier = EarlierTimes(2, times)
    elif step == "limited":
        runs.limits = SUGGESTED
    elif step == "limits":
        # Somebody else saves other limits.
        await _set_limits(direct_most_ms=5000)
    elif step == "advise":
        advising = {"gate": False}
        runs.judges = {ref: judge.model_copy(update=advising) for ref, judge in runs.judges.items()}
    else:
        raise HTTPException(400, "unknown_fixture_quality")
    return {"step": step}


class MadeUpSingle(MadeUpRuns):
    """Runs of the case that a test opens, always on the draft of the editor."""

    async def overview(self, actor, _known=None):
        if not actor.editor:
            raise EvaluationRefused("forbidden")
        seen = await super().overview(actor)
        latest = None if seen.going_on else seen.latest
        draft, live = Target("draft", "", 14), Target("live", "made-up", 13)
        return SingleOverview(draft, live, seen.going_on, latest, False, [])

    async def start(self, actor, target):
        self.begin(actor, 1, 1)
        self.runs[-1] = self.runs[-1].changed(
            revision_id=f"test-copy-{1:032x}",
            revision_number=target.number,
            purpose="quality",
            draft=RunDraft(fingerprint="0" * 64, expires_at=datetime.now(UTC), agents=[]),
        )

    async def conversation(self, actor, number, position):
        found = await super().conversation(actor, number, position)
        return replace(found, caller=DATASET["cases"][0]["name"], dataset=DATASET["name"])


@api.get("/_test/single/{step}")
async def fixture_single(step: str):
    """Set the single runs up, or let the one that goes on end with its results or an error."""
    if step == "new":
        double = MadeUpSingle()
        api.state.single_runs = lambda _digest, _case: double
    elif step in {"finished", "failed"}:
        now = datetime.now(UTC)
        api.state.single_runs("", None).go_on(step, state="finished", ended_at=now, judged_at=now)
    else:
        raise HTTPException(400, "unknown_fixture_single")
    return {"step": step}


@api.get("/_test/callers/{mode}")
async def fixture_callers(mode: str):
    """Made-up callers in memory: judges only, two callers, or a change by someone else."""
    if mode in {"empty", "some"}:
        await fixture_judges("empty")
        service = api.state.evaluation
        contents = (JUDGE, HANDOVER_JUDGE | {"gate": True}, TOOL_USE_JUDGE | {"appliesTo": "both"})
        for item_id, content in zip(JUDGE_IDS, contents, strict=True):
            await service.save(SOMEONE, "judge", item_id, content, 0)
        if mode == "some":
            hotel = CALLER | {"name": "Booked hotel", "channel": "text", "judges": JUDGE_IDS[1:]}
            await service.save(SOMEONE, "caller", CALLER_ID, CALLER, 0)
            await service.save(SOMEONE, "caller", f"caller-{2:032x}", hotel, 0)
            api.state.caller_tries = MadeUpTries()
        api.state.caller_runs = MadeUpCallerRuns()
    elif mode == "change":
        latest = await api.state.evaluation.read(SOMEONE, "caller", CALLER_ID)
        content = latest.content | {"summary": "Changed by someone else"}
        version = latest.info.version
        await api.state.evaluation.save(SOMEONE, "caller", CALLER_ID, content, version)
    else:
        raise HTTPException(400, "unknown_fixture_callers")
    return {"mode": mode}


stored_notifications: dict = {}


@api.get("/_test/notifications")
async def fixture_notifications(failing: bool = False, hanging: bool = False, empty: bool = False):
    """Let the storage fail, hang or look empty until the next call; what it holds comes back."""
    stored_notifications.update(notification_storage.documents)
    notification_storage.documents = {} if empty else dict(stored_notifications)
    notification_storage.failing, notification_storage.hanging = failing, hanging
    return {"notifications": len(notification_storage.documents)}


@api.get("/_test/live")
async def fixture_live(running: int = -1, later: float = 0, fail: bool = False, off: bool = False):
    """Set the conversations or let time pass for the shared read; return the reads so far."""
    live_now["later"] += later
    if running >= 0:
        live_now.update(running=running, since=live_now["later"])
    live_now["fail"], live_now["off"] = fail, off
    return {"reads": live_now["reads"]}


@api.get("/_test/tester-only/{enabled}")
async def fixture_tester_only(enabled: bool):
    management_security.TESTER_ONLY_TESTS = enabled
    return {"testerOnlyTests": enabled}


test_key_path = fixture_path.parent / "test-signing.pem"
test_key = (
    serialization.load_pem_private_key(test_key_path.read_bytes(), password=None)
    if test_key_path.exists()
    else rsa.generate_private_key(public_exponent=65537, key_size=2048)
)
test_signer = TestPermitSigner(
    issuer=origin,
    audience="caller-browser-test-fixture",
    key_id="fixture-test-key",
    signing_key=test_key,
    verification_keys={"fixture-test-key": test_key.public_key()},
    utc_now=lambda: datetime.now(UTC),
    max_clock_skew_seconds=0.1,
)


async def active_settings():
    publication = await repository.read_active()
    return dict((publication[0] if publication else {}).get("conversationSettings") or {})


api.state.test_console_services = ConsoleServices(
    guard=guard, test_role=test_role, active_settings=active_settings
)


async def overview_revision():
    # The Overview reads in process, so the HTTP faults above cannot reach it.
    overview_reads.append("live-revision")
    fault = faults.get("live-revision", {})
    await asyncio.sleep(fault.get("delay", 0))
    if fault.get("fail"):
        raise RuntimeError("fixture_failure")
    publication = await repository.read_active()
    if publication is None or not fault.get("nothing"):
        return publication
    disabled = [item | {"enabled": False} for item in publication[0]["communities"]]
    return publication[0] | {"communities": disabled}, publication[1]


clip_blobs = BlobsDouble(now=datetime.now(UTC))
audio_clips = Clips(
    ClipStore(clip_blobs), EvaluationStore(ControlDouble(), AuditDouble()), test_telemetry
)
api.include_router(clip_router(identity, test_role, audio_clips))


async def lab_revision_list(**page):
    if faults.get("revision-list", {}).get("fail"):
        raise RuntimeError("fixture_failure")
    return await repository.list_revisions(**page)


def made_up_evaluation():
    store = EvaluationStore(ControlDouble(), AuditDouble())
    return EvaluationService(store, validator.detector, clips=audio_clips)


async def live_conversations():
    live_now["reads"] += 1
    if live_now["off"]:
        raise RecordsOff("records_off")
    if live_now["fail"]:
        raise RuntimeError("fixture_failure")
    document = (await repository.read_active())[0]
    agents = [document["agents"][0]["agentId"], "agent-removed"]
    communities = [document["communities"][0]["communityId"], None]
    # The newest first and three minutes apart; the fifth runs for more than an hour.
    ages = [60 + 180 * index for index in range(live_now["running"])]
    ages[4:5] = [3700] if len(ages) > 4 else []
    since = datetime.now(UTC) - timedelta(seconds=live_now["later"] - live_now["since"])
    return [
        {
            "id": f"conversation-hidden-{index}",
            "startedAt": (since - timedelta(seconds=age)).isoformat(),
            "channels": ["text" if index % 2 else "voice"],
            "currentAgentId": agents[index % 2],
            "currentCommunityId": communities[index % 2],
            "elapsedSeconds": age,
        }
        for index, age in enumerate(ages)
    ]


conversations = Records()


async def conversation_reads(kind):
    # The Conversations page reads in process too.
    publication = await repository.read_active()
    if publication and not conversations.items:
        now, revision = datetime.now(UTC), publication[0]["id"]
        conversations.items = fixture_conversations(now, revision)
        # Older than a week, so that the last 30 days hold one more than an export.
        template = conversations.items[2]
        conversations.items += [
            record(n, minutes=20_000, now=now)
            | {key: template[key] for key in ("revision", "entryAgentId", "currentAgentId")}
            | {"handovers": [], "handoverCount": 0}
            for n in range(1_000, 1_941)
        ]
    fault = faults.get("conversations" if kind == "list" else f"conversations-{kind}", {})
    await asyncio.sleep(fault.get("delay", 0))
    if kind == "detail" and fault.get("nothing"):
        raise RecordReadError("record_not_found")
    conversations.failing = {kind} if fault.get("fail") else set()
    conversations.incomplete = {kind} if fault.get("incomplete") else set()
    conversations.off = {kind} if fault.get("off") else set()


conversations.during = conversation_reads


async def conversation_insights(sid, token, *, again=False):
    """Two prepared findings; the rules have their own tests."""
    api.state.overview_services.authorize(sid, token)
    fault = faults.get("conversations-insights", {})
    if fault.get("fail"):
        raise InsightsUnavailable
    publication = await repository.read_active()
    if publication is None or fault.get("nothing") or not publication[0]["communities"]:
        return Insights()
    names = [(row["communityId"], row["name"]) for row in publication[0]["communities"]]
    first, last = names[0], names[-1]
    revision = publication[0]["id"], f"R{publication[0]['revisionNumber']}"
    return Insights(
        (
            Insight(
                f"Interruptions on agent-beta up 12% since {revision[1]}",
                12,
                filters={"community": last, "revision": revision},
            ),
            Insight(
                f"9 conversations moved from {first[1]} to {last[1]}", 9, routing="agent-routing"
            ),
        )
    )


if registry.v2:
    api.state.overview_services = OverviewServices(
        guard=guard, test_role=test_role, read_active=overview_revision
    )
    api.state.conversations_services = ConversationsServices(
        authorize=api.state.overview_services.authorize,
        person=api.state.overview_services.person,
        records=conversations,
        read_revision=repository.read_revision,
        read_active=repository.read_active,
        list_revisions=repository.list_revisions,
        telemetry=test_telemetry,
        fetch_status=lambda: read_status(),
    )
    api.state.conversation_insights = SimpleNamespace(read=conversation_insights)
    api.state.conversation_export = ConversationExport(
        records=conversations,
        read_revision=repository.read_revision,
        audit=AuditService(repository=LocalAuditRepository()).record,
        environment="Synthetic test",
        telemetry=test_telemetry,
    )
    api.state.lab_services = LabServices(
        guard=guard,
        test_role=test_role,
        read_active=repository.read_active,
        read_revision=repository.read_revision,
        list_revisions=lab_revision_list,
        validator=repository.validator,
        fetch_status=lambda: read_status(),
        copies=copies,
    )
    api.state.evaluation = made_up_evaluation()
    api.state.live_now_services = LiveNowServices(
        authorize=api.state.overview_services.authorize,
        live=live_conversations,
        read_active=repository.read_active,
        telemetry=test_telemetry,
        clock=lambda: live_now["later"],
    )

    from tests.unit.test_overview_kpis import NOON, answer

    # Started, ended and resolved per interval, for the period and for the one before it.
    # Only the first interval of the earlier period has any.
    kpi_rows = {
        "5m": ([(1, 1, 1), (), (2, 2, 1), (), (3, 1, 1)], (6, 4, 2)),
        "hour": (
            [
                (2, 2, 1),
                *[()] * 5,
                (1, 1, 1),
                (),
                (),
                (3, 3, 2),
                (5, 4, 3),
                (9, 8, 6),
                (14, 13, 11),
            ],
            (31, 30, 25),
        ),
        "day": (
            [(8, 8, 7), (6, 6, 5), (), (9, 9, 8), (7, 6, 5), (10, 8, 7), (5, 3, 2)],
            (50, 40, 32),
        ),
    }
    # `running` conversations of the last hour started after the rows above.
    kpi_clock = {"passed": 0.0, "reads": 0, "running": 0}

    # Timed turns, p50, p95 and p99 in ms, for the period and for the one before it.
    kpi_waits = {
        "5m": ((40, 1300, 2200, 2900), (35, 1200, 1900, 2600)),
        "hour": ((230, 1200, 1900, 2600), (210, 1300, 2200, 2900)),
        "day": ((900, 1400, 2300, 3100), (12, 1200, 1900, 2600)),
    }

    async def overview_counts(params):
        kpi_clock["reads"] += 1
        fault = faults.get("overview-kpis", {})
        await asyncio.sleep(fault.get("delay", 0))
        if fault.get("off"):
            raise RecordsOff("records_off")
        if fault.get("fail"):
            raise RuntimeError("fixture_failure")
        current, earlier = kpi_rows[params["bucket"]]
        if fault.get("nothing"):
            current = []
        elif params["bucket"] == "5m":
            current = [*current, (kpi_clock["running"],)]
        # Only the current period of a range reaches up to now.
        ends_now = datetime.fromisoformat(params["to"]) == NOON
        found = with_routes(answer(params, *(current if ends_now else [earlier])))
        totals = found["totals"]
        totals["byChannel"] = {"voice": totals["total"]} if totals["total"] else {}
        if not fault.get("no_waits"):
            names = ("turns", "p50Ms", "p95Ms", "p99Ms")
            waits = dict(zip(names, kpi_waits[params["bucket"]][not ends_now], strict=True))
            totals["latency"] = {"audible": waits | {"estimated": 0} if totals["total"] else None}
        return found

    def with_routes(found):
        """A third of each interval is text. A removed community got what the others leave."""
        for bucket in found["buckets"]:
            text = bucket["counts"]["total"] // 3
            bucket["counts"]["byChannel"] = {
                "voice": bucket["counts"]["total"] - text,
                "text": text,
            }
        totals = found["totals"]
        total, routing = totals["total"], totals["byOutcome"].pop("advisor", 0)
        totals["byOutcome"]["ended_at_routing"] = routing
        alpha, beta = total // 2, total // 4
        totals["byFirstCommunity"] = {
            "community-alpha": alpha,
            "community-beta": beta,
            "community-removed": max(0, total - alpha - beta - routing),
        }
        return found

    async def overview_names():
        if faults.get("overview-names", {}).get("fail"):
            raise RuntimeError("fixture_failure")
        return await repository.read_active()

    api.state.overview_kpis = OverviewKpis(
        authorize=api.state.overview_services.authorize,
        aggregates=overview_counts,
        telemetry=test_telemetry,
        utc_now=lambda: NOON,
        # Only the tests move this clock. Real time would add reads when a runner is slow.
        monotonic=lambda: kpi_clock["passed"],
    )
    api.state.overview_traffic = OverviewTraffic(
        authorize=api.state.overview_services.authorize,
        read_active=overview_names,
        telemetry=test_telemetry,
    )

    @api.get("/_test/overview-kpis")
    async def fixture_overview_kpis(passed: float = 0, running: int | None = None):
        kpi_clock["passed"] += passed
        if running is not None:
            kpi_clock["running"] = running
        return {"reads": kpi_clock["reads"]}


@api.get("/_test/datasets")
async def fixture_datasets(empty: bool = False, covered: bool = False):
    """Start again with two made-up datasets, or none; `DATASET_ID` isn't listed first.

    If `covered`, there are three instead, and the scenario has a case from every source.
    """
    api.state.evaluation, api.state.evaluation_speech = made_up_evaluation(), None
    if empty:
        return {"datasets": 0}
    editor = Actor("fixture-editor", "Fixture editor", editor=True, tester=False)
    other = DATASET | {"name": "Made-up small talk", "source": "chats", "cases": []}
    datasets = [(DATASET_ID, DATASET), (f"dataset-{2:032x}", other)]
    if covered:
        other["cases"] = DATASET["cases"]
        datasets.append((f"dataset-{3:032x}", DATASET | {"source": "simulated_callers"}))
    for item_id, content in datasets:
        await api.state.evaluation.save(editor, "dataset", item_id, content, 0)
    return {"datasets": len(datasets)}


@api.get("/_test/datasets/colleague")
async def fixture_colleague():
    """Save the next version of `DATASET_ID` as someone else, with one more case."""
    colleague = Actor("fixture-colleague", "Fixture colleague", editor=True, tester=False)
    evaluation = api.state.evaluation
    found = await evaluation.read(colleague, "dataset", DATASET_ID)
    case = DATASET["cases"][0] | {"name": "Colleague's case"}
    content = found.content | {"cases": [*found.content["cases"], case]}
    await evaluation.save(colleague, "dataset", DATASET_ID, content, found.item.version)
    return {"version": found.item.version + 1}


class MadeUpSpeaking(Speaking):
    """The real job with a made-up model, moved forward by the test."""

    async def speak(self, request, *, conversation_id):
        return bytes(4800)


@api.get("/_test/datasets/speech/{step}")
async def fixture_speech(step: str, turns: int = 1):
    """Three text cases in one dataset: "new", "off" without the model, "next" case, or "all"."""
    if step in {"new", "off"}:
        speaking = MadeUpSpeaking()
        speaking.status = {"audio": {}} if step == "new" else {}
        editor = Actor("fixture-editor", "Fixture editor", editor=True, tester=False)
        cases = [
            DATASET["cases"][0]
            | {"name": f"Case {number}", "turns": [f"Made up {number}. " * 330] * turns}
            for number in range(1, 4)
        ]
        content = DATASET | {"cases": cases}
        await speaking.evaluation.save(editor, "dataset", DATASET_ID, content, 0)
        api.state.evaluation, api.state.evaluation_speech = speaking.evaluation, speaking.speech
    elif step == "next":
        await api.state.evaluation_speech.work()
    elif step == "all":
        while await api.state.evaluation_speech.work():
            pass
    else:
        raise HTTPException(400, "unknown_fixture_speech")
    return {"step": step}


class FixtureWorkload:
    async def require_runtime(self, request):
        if request.headers.get("authorization") != "Bearer synthetic-browser-workload":
            raise HTTPException(401, "fixture_workload_required")
        return "owned-browser-runtime"


class FixtureCredential:
    async def get_token(self, *scopes):
        from azure.core.credentials import AccessToken

        return AccessToken("synthetic-browser-workload", int(time.time()) + 900)


async def fixture_socket(url, **options):
    if url != "wss://runtime.fixture.example/v1/conversations/voice" or not fixture.get(
        "runtime_port"
    ):
        raise ValueError("owned_runtime_binding_required")
    options["ssl"] = ssl.create_default_context(cafile=str(fixture_path.parent / "certificate.pem"))
    return await direct_socket(
        f"wss://127.0.0.1:{fixture['runtime_port']}/v1/conversations/voice", **options
    )


class FixtureRuntimeTransport(httpx.AsyncBaseTransport):
    """Sends the console's text requests to the owned runtime process over verified TLS."""

    def __init__(self):
        self._inner = None

    async def handle_async_request(self, request):
        if request.url.host != "runtime.fixture.example" or not fixture.get("runtime_port"):
            raise ValueError("owned_runtime_binding_required")
        if self._inner is None:
            # Built on first use: the certificate is created after this module is imported.
            context = ssl.create_default_context(
                cafile=str(fixture_path.parent / "certificate.pem")
            )
            self._inner = httpx.AsyncHTTPTransport(verify=context, trust_env=False)
        request.url = request.url.copy_with(host="127.0.0.1", port=fixture["runtime_port"])
        return await self._inner.handle_async_request(request)


named_revisions = NamedRevisions(repository, copies)


async def fixture_revision(identifier=""):
    if identifier:
        document = await named_revisions.content(identifier)
    else:
        document = (await repository.read_active())[0]
    welcome = next(agent["agentId"] for agent in document["agents"] if agent["role"] == "welcome")
    idle = (document.get("conversationSettings") or {}).get("idleTimeoutSeconds", 120)
    return ActiveRevision(document["id"], document["revisionNumber"], welcome, int(idle))


test_relay = (
    TestSessionClient(
        endpoint="https://runtime.fixture.example",
        audience=str(uuid5(fixture_namespace, "runtime")),
        approved_hosts=frozenset({"runtime.fixture.example"}),
        credential=FixtureCredential(),
        utc_now=lambda: datetime.now(UTC),
        monotonic=time.monotonic,
        max_clock_skew_seconds=0.1,
        socket_factory=fixture_socket,
        telemetry=test_telemetry,
        permits=TurnPermits(test_signer, lambda: datetime.now(UTC)),
        active_revision=fixture_revision,
        http_transport=FixtureRuntimeTransport(),
        v2=registry.v2,
        note=own_sessions.note,
    )
    if fixture.get("runtime_port")
    else None
)
api.include_router(
    runtime_router(repository=repository, identity=FixtureWorkload(), telemetry=test_telemetry)
)
api.include_router(
    named_revision_router(
        revisions=named_revisions,
        identity=FixtureWorkload(),
        telemetry=test_telemetry,
    )
)
api.include_router(
    test_router(
        identity=identity,
        signer=test_signer,
        test_role=test_role,
        telemetry=test_telemetry,
        monotonic=time.monotonic,
        max_clock_skew_seconds=0.1,
        relay=test_relay,
        fetch_voices=(lambda: read_status()) if registry.v2 else None,
        choices=RevisionChoices(repository, AuditService(repository=LocalAuditRepository()), copies)
        if registry.v2
        else None,
    )
)
# The runtime status double: "up", "fast" (with a fast text model), "voice-down" or "down"; a switch
# expires the cache by default.
status_double = {"mode": "up", "offset": 0.0}
STATUS_VOICES = [
    {"id": "marin", "name": "Marin", "language": "English", "accent": None, "presentation": None},
    {
        "id": "quartz",
        "name": "Quartz",
        "language": "English",
        "accent": "Australian",
        "presentation": "Feminine",
    },
    {
        "id": "vesper",
        "name": "Vesper",
        "language": "English",
        "accent": "British",
        "presentation": "Masculine",
    },
    {
        "id": "nuri",
        "name": "Nuri",
        "language": "German",
        "accent": None,
        "presentation": "Feminine",
    },
    {
        "id": "brise",
        "name": "Brise",
        "language": "French",
        "accent": None,
        "presentation": "Feminine",
    },
]


async def fixture_status():
    if status_double["mode"] == "down":
        raise PermissionError("runtime_status_unavailable")
    voice_down = status_double["mode"] == "voice-down"
    checked = f"2026-11-11T10:0{0 if status_double['mode'] in {'up', 'fast'} else 2}:00Z"
    fast = {"fastText": {"deployment": "gpt-fixture-fast"}}
    return {
        **(fast if status_double["mode"] == "fast" else {}),
        "text": {
            "endpointHost": "caller-fixture-foundry.openai.azure.com",
            "deployment": "gpt-fixture-text",
            "reachable": True,
            "checkedAt": checked,
            "lastCallOutcome": "success",
            "lastCallAt": "2026-11-11T09:58:12Z",
        },
        "voice": {
            "endpointHost": "caller-fixture-foundry.openai.azure.com",
            "region": "swedencentral",
            "model": "gpt-live-1",
            "reachable": not voice_down,
            "checkedAt": checked,
            "lastCallOutcome": "failure" if voice_down else None,
            "lastCallAt": "2026-11-11T10:01:42Z" if voice_down else None,
        },
        "supportedVoices": [
            voice
            for voice in STATUS_VOICES
            if status_double["mode"] != "voices-gone" or voice["id"] not in {"vesper", "nuri"}
        ],
        "defaults": {"voice": "marin", "maxOutputTokens": 1024, "idleTimeoutSeconds": 120},
        "limits": {"maxOutputTokens": 1024, "idleTimeoutSeconds": {"min": 30, "max": 120}},
    }


read_status = remembered_status(fixture_status, validator)


api.include_router(
    status_router(
        identity=identity,
        fetch=read_status,
        test_role=test_role,
        telemetry=test_telemetry,
        monotonic=lambda: time.monotonic() + status_double["offset"],
        utc_now=lambda: datetime(
            2026, 11, 11, 10, 0 if status_double["mode"] == "up" else 2, 5, tzinfo=UTC
        ),
    )
)


@api.get("/_test/status/{mode}")
async def fixture_status_mode(mode: str, expire: bool = True):
    if mode not in {"up", "fast", "voice-down", "voices-gone", "down"}:
        raise HTTPException(400, "unknown_fixture_status")
    status_double["mode"] = mode
    if expire:
        status_double["offset"] = float(status_double["offset"]) + 120
    return {"mode": mode}


@api.get("/_test/login/{name}")
async def fixture_login(
    name: str,
    target: str = "/studio" if registry.v2 else "/communities",
    roles: str = "editor+tester",
    session_seconds: int = 900,
    token_seconds: int = 3600,
):
    if name not in fixture["identities"]:
        raise HTTPException(404, "unknown_fixture_manager")
    if registry.return_path(target) is None and target != "/login":
        raise HTTPException(400, "unknown_fixture_target")
    if not 1 <= session_seconds <= 900 or not 1 <= token_seconds <= 7200:
        raise HTTPException(400, "invalid_fixture_expiry")
    actor = str(uuid5(fixture_namespace, "manager/" + name))
    principal = Principal(
        actor,
        policy.tenant_id,
        int(time.time()) + token_seconds,
        tuple(fixture_roles(roles)),
        "Fixture " + name,
        name + "@fixture.example",
    )
    ticket = sessions.issue(principal)
    if session_seconds < 900:
        # A short fixture session for the expiry warning; the store keeps the same cookie.
        digest = sessions.digest(ticket.cookie)
        stored = sessions._sessions[digest]
        sessions._sessions[digest] = ServerSession(
            stored.principal, time.time() + session_seconds, stored.csrf_digest
        )
    response = RedirectResponse(target, status_code=303)
    identity.sessions.set_cookie(response, ticket)
    response.headers["Cache-Control"] = "no-store"
    return response


app = create_app(
    settings,
    editor=EditorServices(
        api=api,
        guard=guard,
        reviewed=reviewed,
        v2=registry.v2,
        destinations=frozenset({"fixture-public-endpoint"}),
    ),
    registry=registry,
)
app.add_page(gallery, route="/gallery", title="Component gallery | Allegro")


@asynccontextmanager
async def seed_editor():
    await repository.initialize(fixture["graph"], actor_id="test-bootstrap")
    runtime_process = None
    try:
        if fixture.get("runtime_port"):
            current = await repository.read_active()
            (fixture_path.parent / "runtime-initial.json").write_text(
                json.dumps(runtime_projection(verified_revision(current[0])))
            )
            python = Path(os.environ["CALLER_EDITOR_BACKEND_PYTHON"])
            runtime_process = await asyncio.create_subprocess_exec(
                str(python),
                "-B",
                "-c",
                "import sys; from tests.integration.test_conversation "
                "import run_owned_browser_runtime; run_owned_browser_runtime(sys.argv[1])",
                str(fixture_path),
                cwd=backend_path,
                env=dict(
                    os.environ,
                    PYTHONPATH=str(backend_path / "src"),
                    UV_PROJECT_ENVIRONMENT=str(python.parent.parent),
                    PATH=str(python.parent) + os.pathsep + os.environ.get("PATH", ""),
                ),
            )
            trust = ssl.create_default_context(cafile=str(fixture_path.parent / "certificate.pem"))
            async with (
                asyncio.timeout_at(fixture["readiness_deadline"]),
                httpx.AsyncClient(verify=trust, trust_env=False, timeout=1) as client,
            ):
                while True:
                    if runtime_process.returncode is not None:
                        raise RuntimeError("owned_browser_runtime_exited")
                    try:
                        ready = await client.get(
                            f"https://127.0.0.1:{fixture['runtime_port']}/readyz"
                        )
                        if ready.status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    try:
                        async with asyncio.timeout(0.05):
                            await runtime_process.wait()
                    except TimeoutError:
                        pass
        yield
    finally:
        if test_relay is not None:
            await test_relay.close()
        if runtime_process is not None and runtime_process.returncode is None:
            runtime_process.terminate()
            try:
                async with asyncio.timeout(10):
                    await runtime_process.wait()
            except TimeoutError:
                runtime_process.kill()
                await runtime_process.wait()
        test_telemetry.close()
        if fixture.get("synthetic_drafts") is True:
            partition.items.clear()
            sink.documents.clear()


app.register_lifespan_task(seed_editor)
browser_sessions = {}
for name in fixture["identities"]:
    actor = str(uuid5(fixture_namespace, "manager/" + name))
    ticket = sessions.issue(
        Principal(
            actor,
            policy.tenant_id,
            int(time.time()) + 3600,
            (policy.manager_role, test_role),
            "Fixture " + name,
            name + "@fixture.example",
        )
    )
    browser_sessions[name] = [
        {
            "name": identity.cookie_name,
            "value": ticket.cookie,
            "url": origin,
            "secure": True,
            "httpOnly": True,
            "sameSite": "Strict",
        }
    ]
(fixture_path.parent / "sessions.json").write_text(json.dumps(browser_sessions))


def prepare_tls():
    test_key_path.write_bytes(
        test_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    (fixture_path.parent / "test-public.pem").write_bytes(
        test_key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=2))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    (fixture_path.parent / "certificate.pem").write_bytes(
        certificate.public_bytes(serialization.Encoding.PEM)
    )
    (fixture_path.parent / "private-key.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )


def compile_frontend():
    from reflex.reflex import export

    prepare_tls()
    export.callback(
        zip=False,
        frontend_only=True,
        backend_only=False,
        zip_dest_dir=str(fixture_path.parent),
        upload_db_file=False,
        env="prod",
        backend_excluded_dirs=(),
        ssr=True,
    )


def serve():
    # Each test signs the same people in again, and their first sign-in serves the whole file.
    # Set here and not at import, because other tests import this module into their own process.
    management_security.ACCOUNT_SESSIONS = sessions.capacity
    return editor_asgi(
        app,
        additional_paths=frozenset(
            {
                "/v1/console/tickets",
                "/v1/evaluation/clips",
                "/v1/security/revocations",
                "/v1/security/revocations/lift",
                "/v2/mcp-servers/tools",
                "/v2/mcp-servers/try",
            }
        ),
    )


def run_server():
    from granian import Granian
    from granian.constants import Interfaces, Loops

    Granian(
        "tests.editor_app:serve",
        interface=Interfaces.ASGI,
        factory=True,
        address="127.0.0.1",
        port=fixture["port"],
        loop=Loops.asyncio,
        ssl_cert=fixture_path.parent / "certificate.pem",
        ssl_key=fixture_path.parent / "private-key.pem",
    ).serve()
