"""Reviewed composition of the management application from explicitly supplied resources.

`compose_management` turns a reviewed `ManagementResources` bundle (stores, identity, workload
credential, capability transports) and an authority grant into the running app: configuration,
capability and runtime APIs, the console, the Reflex event guard and the permit signer. Nothing is
discovered from the environment; a missing or unreviewed resource raises before any router is
mounted, so a bare start serves only health.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import httpx2
import reflex as rx
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.routing import Mount
from starlette.types import ASGIApp, Receive, Scope, Send

from management_app.adapters.audit_repository import (
    AuditContainer,
    CosmosAuditRepository,
    DisposableAuditSink,
    DraftAuditRepository,
)
from management_app.adapters.backend_connection import TurnPermits
from management_app.adapters.caller_voice_client import CallerVoiceClient
from management_app.adapters.clip_store import ClipStore
from management_app.adapters.configuration_repository import (
    ContainerPort,
    CosmosConfigurationRepository,
    GuardedConfigurationRepository,
    SyntheticBinding,
    SyntheticPartition,
)
from management_app.adapters.draft_partition import DraftPartition
from management_app.adapters.draft_reader import DraftReader
from management_app.adapters.draft_repository import DraftRepository
from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.adapters.judge_client import JudgeClient, JudgePermits
from management_app.adapters.mcp import McpTransport
from management_app.adapters.notification_store import NotificationStore
from management_app.adapters.public_tools import (
    PublicReadTransport,
    Resolver,
    ReviewedTransport,
    SecretPort,
    resolve_public,
)
from management_app.adapters.record_client import RecordClient
from management_app.adapters.runtime_status_client import RuntimeStatusClient
from management_app.adapters.speech_client import SpeechClient
from management_app.adapters.test_copies import DraftCopies
from management_app.adapters.test_session_client import TestSessionClient, WorkloadCredential
from management_app.adapters.text_relay import ActiveRevision, send_turn
from management_app.adapters.tool_keys import ToolKeyVault
from management_app.api.agent_history import create_router as agent_history_router
from management_app.api.agent_tools import create_router as agent_tools_router
from management_app.api.caller_audio import create_router as caller_audio_router
from management_app.api.capabilities import create_router as capability_router
from management_app.api.clips import create_router as clip_router
from management_app.api.configuration import create_router as configuration_router
from management_app.api.draft_review import create_router as draft_review_router
from management_app.api.drafts import create_router as draft_router
from management_app.api.mcp_servers import create_router as mcp_servers_router
from management_app.api.notifications import create_router as notifications_router
from management_app.api.recordings import RecordingAccess
from management_app.api.recordings import create_router as recording_router
from management_app.api.releases import create_router as releases_router
from management_app.api.runtime_configuration import create_router as runtime_router
from management_app.api.runtime_test_revision import create_router as named_revision_router
from management_app.api.status import CACHE_SECONDS
from management_app.api.status import create_router as status_router
from management_app.api.voice_samples import create_router as voice_samples_router
from management_app.clock import SteadyClock
from management_app.health import create_health_api
from management_app.metrics import ManagementMetrics
from management_app.models.capabilities import ApprovedCapabilities
from management_app.observability import Telemetry, keep_keys_out_of_logs
from management_app.page_registry import RELEASE, Registry
from management_app.reflex_security import DraftEventGuard, LiveDraftGuard, ReflexEventGuard
from management_app.security import (
    DraftAccess,
    EntraPolicy,
    IdentityService,
    OidcFlow,
    RuntimeIdentity,
    SessionStore,
    SignInAuthority,
    SigningKeys,
    TestPermitSigner,
    TokenVerifier,
    create_auth_router,
)
from management_app.services.audit import AuditService
from management_app.services.bootstrap import bootstrap
from management_app.services.caller_conversation import ask_caller
from management_app.services.caller_runs import CallerRuns
from management_app.services.caller_tries import CallerTries
from management_app.services.capability_gateway import CapabilityGateway
from management_app.services.capability_policy import CapabilityPolicy
from management_app.services.configuration_validation import ConfigurationValidator
from management_app.services.conversation_insights import ConversationInsights
from management_app.services.draft_review import DraftReview
from management_app.services.drafts import DraftService
from management_app.services.evaluation import EvaluationService
from management_app.services.evaluation_clips import Clips
from management_app.services.evaluation_runs import EvaluationRuns, EvaluationTask
from management_app.services.evaluation_speech import EvaluationSpeech
from management_app.services.evaluation_talk import recording_possible
from management_app.services.judging import Judging, JudgingTask
from management_app.services.notifications import Notifications, Sender
from management_app.services.overview_kpis import OverviewKpis
from management_app.services.overview_traffic import OverviewTraffic
from management_app.services.ports import ReadinessPort
from management_app.services.prompt_review import PromptReviews
from management_app.services.quality_gate import QualityGate
from management_app.services.quality_result import tell_starter
from management_app.services.quality_runs import QualityRuns
from management_app.services.recording_expiry import Expiry
from management_app.services.recordings import Recordings
from management_app.services.release_approval import NO_APPROVAL, ApprovalPolicy
from management_app.services.session_caller import SessionCaller
from management_app.services.single_runs import SingleRuns
from management_app.services.test_revisions import NamedRevisions, RevisionChoices
from management_app.services.tool_keys import ToolKeys
from management_app.services.turn_judging import OwnSessions, TurnJudging
from management_app.settings import Display, Settings
from management_app.state.conversation_export import ConversationExport
from management_app.state.conversations import ConversationsServices
from management_app.state.editor_draft import EditorServices
from management_app.state.live_now import LiveNowServices
from management_app.state.overview import OverviewServices
from management_app.state.test_console import ConsoleServices
from management_app.state.test_session import LabServices

if TYPE_CHECKING:
    from management_app.services.draft_recovery import (
        DraftRecovery,
        RecoveryClock,
        RecoveryParameters,
    )


@dataclass(frozen=True, slots=True)
class SyntheticDrafts:
    """The disposable host's event guard and its recovery task, built but never started."""

    guard: DraftEventGuard
    recovery: DraftRecovery
    copies: DraftCopies


@dataclass(frozen=True, slots=True)
class LiveDrafts:
    """The real console's event guard, recovery task and frozen copies for drafts."""

    guard: LiveDraftGuard
    recovery: DraftRecovery
    copies: DraftCopies


DRAFT_NAMESPACE = "/draft/v1"
# A draft ends this long after its last change.
DRAFT_SECONDS = 30 * 86400


def _claims_draft_namespace(route: object) -> bool:
    """A route at or beneath the draft namespace, the shared editor route, or a mount covering it.

    Included routers are walked through their flattened routes; an unreadable route fails closed.
    """
    contexts = getattr(route, "effective_route_contexts", None)
    if callable(contexts):
        low = getattr(route, "effective_low_priority_routes", None)
        nested = [*contexts(), *(low() if callable(low) else ())]
        return any(
            _claims_path(getattr(item, "path", None), isinstance(item.original_route, Mount))
            if hasattr(item, "original_route")
            else _claims_draft_namespace(item)
            for item in nested
        )
    return _claims_path(getattr(route, "path", None), isinstance(route, Mount))


def _claims_path(path: object, mount: bool) -> bool:
    if not isinstance(path, str):
        return True
    if path in {"/v2/configuration", DRAFT_NAMESPACE} or path.startswith(DRAFT_NAMESPACE + "/"):
        return True
    if mount:
        prefix = path.rstrip("/")
        return not prefix or DRAFT_NAMESPACE.startswith(prefix + "/")
    return False


def compose_synthetic_drafts(
    api: FastAPI,
    access: DraftAccess,
    repository: DraftRepository,
    sink: AuditContainer,
    clock: RecoveryClock,
    *,
    parameters: RecoveryParameters | None = None,
    notifications: Sender | None = None,
    approval: ApprovalPolicy = NO_APPROVAL,
    quality: QualityGate | None = None,
    environment: str = "",
) -> SyntheticDrafts:
    """Only the owned test fixture supplies a disposable partition, sink and synthetic authority.

    The recovery task takes its environment and tenant from `access`, never from a caller, and
    is returned unstarted: the fixture that owns the loop starts and stops it.
    """
    partition = getattr(getattr(repository, "writer", None), "container", None)
    binding = partition.binding if isinstance(partition, SyntheticPartition) else None
    if (
        not isinstance(repository, DraftRepository)
        or not isinstance(access, DraftAccess)
        or not isinstance(partition, SyntheticPartition)
        # One fixture-owned binding, compared by identity, ties authority, partition and sink
        # to a single disposable host; a matching `environment_ref` string alone is not enough.
        or not isinstance(binding, SyntheticBinding)
        or binding.environment_ref != access.environment_ref
        or getattr(access.authority, "binding", None) is not binding
        or not isinstance(sink, DisposableAuditSink)
        or sink.binding is not binding
        or not callable(getattr(sink, "create_item", None))
        or not callable(getattr(sink, "read_item", None))
        or any(_claims_draft_namespace(route) for route in api.routes)
    ):
        raise ValueError("isolated_draft_host_required")
    if repository.writer.approval_required != approval.required:
        raise ValueError("approval_policy_mismatch")
    if repository.writer.quality_required != (quality is not None and quality.required):
        raise ValueError("quality_policy_mismatch")
    # Imported here so that live composition never loads the recovery task.
    from management_app.services.draft_recovery import DraftRecovery, RecoveryParameters

    audit = DraftAuditRepository(
        container=sink, retention_seconds=repository.audit_seconds, clock=repository.clock
    )
    recovery = DraftRecovery(
        repository=repository,
        audit=audit,
        clock=clock,
        environment_ref=access.environment_ref,
        tenant_id=access.identity.policy.tenant_id,
        parameters=RecoveryParameters() if parameters is None else parameters,
    )
    log = AuditService(
        repository=CosmosAuditRepository(container=sink, retention_seconds=repository.audit_seconds)
    )
    service = DraftService(
        access, repository, audit, notifications, approval, quality, environment, log
    )
    api.include_router(draft_router(service))
    api.include_router(draft_review_router(DraftReview(access, DraftReader(repository), approval)))
    return SyntheticDrafts(
        DraftEventGuard(access=access), recovery, DraftCopies(access, repository)
    )


def live_draft_store(
    identity: IdentityService,
    container: ContainerPort,
    validator: ConfigurationValidator,
    *,
    environment_ref: str,
    signing_key: RSAPrivateKey,
    audit_seconds: int,
    clock: Callable[[], float] = time.time,
    quality_required: bool = False,
) -> tuple[DraftAccess, DraftRepository]:
    """Drafts beside the live version, for the editors that the sign-in names."""
    partition = DraftPartition(
        container,
        environment_ref=environment_ref,
        signing_key=signing_key.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption()),
        clock=clock,
    )
    writer = GuardedConfigurationRepository(partition, validator, quality_required=quality_required)
    return (
        DraftAccess(identity, SignInAuthority(environment_ref)),
        DraftRepository(writer, clock, DRAFT_SECONDS, audit_seconds),
    )


def compose_live_drafts(
    api: FastAPI,
    access: DraftAccess,
    repository: DraftRepository,
    sink: AuditContainer,
    clock: RecoveryClock,
    *,
    notifications: Sender | None = None,
    approval: ApprovalPolicy = NO_APPROVAL,
    quality: QualityGate | None = None,
    environment: str = "",
) -> LiveDrafts:
    """The draft service over the real container, with its recovery task returned unstarted."""
    if not isinstance(repository.writer.container, DraftPartition):
        raise ValueError("draft_partition_required")
    if repository.writer.quality_required != (quality is not None and quality.required):
        raise ValueError("quality_policy_mismatch")
    # Imported here so that a composition without drafts never loads the recovery task.
    from management_app.services.draft_recovery import DraftRecovery, RecoveryParameters

    audit = DraftAuditRepository(
        container=sink, retention_seconds=repository.audit_seconds, clock=repository.clock
    )
    recovery = DraftRecovery(
        repository=repository,
        audit=audit,
        clock=clock,
        environment_ref=access.environment_ref,
        tenant_id=access.identity.policy.tenant_id,
        parameters=RecoveryParameters(),
    )
    log = AuditService(
        repository=CosmosAuditRepository(container=sink, retention_seconds=repository.audit_seconds)
    )
    service = DraftService(
        access, repository, audit, notifications, approval, quality, environment, log
    )
    api.include_router(draft_router(service))
    api.include_router(draft_review_router(DraftReview(access, DraftReader(repository), approval)))
    return LiveDrafts(LiveDraftGuard(access=access), recovery, DraftCopies(access, repository))


class ManagementTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    runtime_endpoint: str = Field(min_length=1, max_length=512)
    runtime_audience: str
    issuer: str = Field(min_length=1, max_length=512)
    permit_audience: str = Field(min_length=1, max_length=512)
    test_role: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_.]{0,127}$")
    permission_review_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    signing_review_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    runtime_review_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    capacity: int = Field(ge=5, le=5)
    retention_seconds: int = Field(ge=300, le=300)
    max_clock_skew_seconds: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def explicit_runtime(self) -> ManagementTestRequest:
        endpoint = urlsplit(self.runtime_endpoint)
        UUID(self.runtime_audience)
        if (
            endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.password is not None
            or endpoint.port not in {None, 443}
            or endpoint.path not in {"", "/"}
            or endpoint.query
            or endpoint.fragment
            or "\\" in self.runtime_endpoint
            or any(ord(character) < 33 for character in self.runtime_endpoint)
        ):
            raise ValueError("invalid_test_runtime_origin")
        return self


@dataclass(frozen=True, slots=True)
class ManagementTestResources:
    key_id: str
    signing_key: RSAPrivateKey = field(repr=False)
    verification_keys: Mapping[str, RSAPublicKey] = field(repr=False)
    credential: WorkloadCredential = field(repr=False)
    transport: httpx.AsyncBaseTransport | None = field(default=None, repr=False)


class ManagementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    environment_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    configuration_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    audit_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    identity_review_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    capability_review_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    audit_retention_seconds: int = Field(strict=True, ge=3600, le=2147483647)
    policy: EntraPolicy
    runtime_audience: str
    runtime_role: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_.]{0,127}$")
    runtime_clients: tuple[str, ...] = Field(min_length=1, max_length=32)
    tests: ManagementTestRequest | None = None
    approval_required: bool = False
    quality_required: bool = False
    drafts_enabled: bool = False
    mcp_servers_enabled: bool = False
    approver_role: str | None = None

    @model_validator(mode="after")
    def distinct_boundaries(self) -> ManagementRequest:
        UUID(self.runtime_audience)
        for client in self.runtime_clients:
            UUID(client)
        if (
            self.configuration_ref == self.audit_ref
            or self.runtime_role == self.policy.manager_role
        ):
            raise ValueError("distinct_management_resources_required")
        if self.tests is not None and (
            self.tests.test_role == self.policy.manager_role
            or self.tests.runtime_audience
            in {self.policy.client_id, self.policy.api_audience, self.runtime_audience}
        ):
            raise ValueError("distinct_test_authorities_required")
        return self


@dataclass(frozen=True, slots=True)
class CompositionGrant:
    fingerprint: str
    expires_at: datetime


class ManagementAuthority(Protocol):
    async def authorize(
        self, request: ManagementRequest, *, fingerprint: str, deadline: float
    ) -> CompositionGrant:
        """Verify actual approved resource/review scope; a reference is not approval."""
        ...


@dataclass(frozen=True, slots=True)
class ManagementResources:
    fingerprint: str
    configuration_container: ContainerPort
    audit_container: AuditContainer
    signing_keys: SigningKeys
    oidc: OidcFlow
    reviewed: ApprovedCapabilities
    secret_policy: dict[str, Any]
    secret_aliases: frozenset[str]
    destinations: Mapping[str, str]
    secrets: SecretPort
    readiness: ReadinessPort
    close: Callable[[], Awaitable[None]]
    resolver: Resolver = resolve_public
    # Reviewed tool calls go through the MCP SDK, which needs an httpx2 transport.
    network: httpx2.AsyncBaseTransport | None = None
    tests: ManagementTestResources | None = field(default=None, repr=False)
    test_alert_sink: Callable[[dict[str, str]], None] | None = field(default=None, repr=False)
    recordings: Recordings | None = field(default=None, repr=False)
    evaluation: EvaluationStore | None = field(default=None, repr=False)
    evaluation_runs: EvaluationRunStore | None = field(default=None, repr=False)
    clips: ClipStore | None = field(default=None, repr=False)
    notifications: NotificationStore | None = field(default=None, repr=False)
    tool_keys: ToolKeyVault | None = field(default=None, repr=False)
    display: Display | None = field(default=None, repr=False)


class ManagementResourcesFactory(Protocol):
    async def __call__(
        self, request: ManagementRequest, *, fingerprint: str, deadline: float
    ) -> ManagementResources: ...


class ApprovedSecrets:
    def __init__(self, source: SecretPort, aliases: frozenset[str]) -> None:
        self._source, self._aliases = source, aliases

    async def resolve(self, reference: str) -> str:
        if reference not in {"secret://" + alias for alias in self._aliases}:
            raise PermissionError("unapproved_management_credential_reference")
        return await self._source.resolve(reference)


@dataclass(frozen=True, slots=True)
class ManagedApplication:
    reflex_app: rx.App = field(repr=False)
    api: FastAPI = field(repr=False)
    asgi: ASGIApp = field(repr=False)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.asgi(scope, receive, send)


def remembered_status(
    fetch: Callable[[], Awaitable[dict[str, Any]]], validator: ConfigurationValidator
) -> Callable[[], Awaitable[dict[str, Any]]]:
    """Reads the runtime status and tells the validator its voices, whoever reads it."""

    async def read() -> dict[str, Any]:
        status = await fetch()
        validator.remember_status(status)
        return status

    return read


async def has_speech_model(read_status: Callable[[], Awaitable[dict[str, Any]]]) -> bool:
    return "audio" in await read_status()


async def require_grant(
    request: ManagementRequest, authority: ManagementAuthority, fingerprint: str, deadline: float
) -> None:
    try:
        async with asyncio.timeout_at(deadline):
            grant = await authority.authorize(request, fingerprint=fingerprint, deadline=deadline)
    except asyncio.CancelledError:
        raise
    except TimeoutError:
        raise TimeoutError("management_composition_deadline_exceeded") from None
    except PermissionError:
        raise PermissionError("management_composition_not_authorized") from None
    except Exception:
        raise RuntimeError("management_authority_unavailable") from None
    now = datetime.now(UTC)
    if (
        not isinstance(grant, CompositionGrant)
        or grant.fingerprint != fingerprint
        or not isinstance(grant.expires_at, datetime)
        or grant.expires_at.tzinfo is None
        or grant.expires_at.utcoffset() != timedelta(0)
        or not now < grant.expires_at <= now + timedelta(minutes=5)
    ):
        raise PermissionError("management_composition_not_authorized")


class ManagedStartup:
    def __init__(
        self,
        request: ManagementRequest,
        settings: Settings,
        authority: ManagementAuthority,
        resources: ManagementResources,
    ) -> None:
        self.request, self.authority, self.resources = request, authority, resources
        self.fingerprint = settings.composition_fingerprint(request.model_dump(mode="json"))
        self.closed = False
        self.test_relay: TestSessionClient | None = None
        self.expiry: Expiry | None = None
        self.sweep: asyncio.Task[None] | None = None
        self.evaluation: EvaluationTask | None = None
        self.judging: JudgingTask | None = None
        self.evaluating: asyncio.Task[None] | None = None
        self.scoring: asyncio.Task[None] | None = None
        self.tries: CallerTries | None = None
        self.trying: asyncio.Task[None] | None = None
        self.clips: Clips | None = None
        self.cleaning: asyncio.Task[None] | None = None
        self.notifications: Notifications | None = None
        self.recovery: DraftRecovery | None = None
        self.recovering: asyncio.Task[None] | None = None

    async def require(self, settings: Settings, *, deadline: float | None = None) -> None:
        if (
            self.closed
            or settings.composition_fingerprint(self.request.model_dump(mode="json"))
            != self.fingerprint
        ):
            raise PermissionError("management_composition_binding_invalid")
        limit = deadline if deadline is not None else asyncio.get_running_loop().time() + 10
        await require_grant(self.request, self.authority, self.fingerprint, limit)
        if deadline is None and self.expiry and self.sweep is None:
            self.sweep = asyncio.create_task(self.expiry.run(), name="recording-expiry")
        if deadline is None and self.evaluation and self.evaluating is None:
            self.evaluating = asyncio.create_task(self.evaluation.run(), name="evaluation-runs")
        if deadline is None and self.judging and self.scoring is None:
            self.scoring = asyncio.create_task(self.judging.run(), name="evaluation-judging")
        if deadline is None and self.tries and self.trying is None:
            self.trying = asyncio.create_task(self.tries.run(), name="evaluation-tries")
        if deadline is None and self.clips and self.cleaning is None:
            self.cleaning = asyncio.create_task(self.clips.run(), name="evaluation-clips")
        if deadline is None and self.recovery and self.recovering is None:
            self.recovering = self.recovery.start()

    async def shutdown(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                async with asyncio.timeout(10):
                    started = (
                        self.sweep,
                        self.evaluating,
                        self.scoring,
                        self.trying,
                        self.cleaning,
                        self.recovering,
                    )
                    tasks = [task for task in started if task]
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                    if self.notifications is not None:
                        await self.notifications.settle()
                    if self.test_relay is None:
                        await self.resources.close()
                    else:
                        await asyncio.gather(self.test_relay.close(), self.resources.close())
            except asyncio.CancelledError:
                raise
            except Exception:
                raise RuntimeError("management_resources_close_unavailable") from None


async def compose_management(
    settings: Settings,
    *,
    registry: Registry = RELEASE,
    request: ManagementRequest | None,
    resources: ManagementResourcesFactory,
    authority: ManagementAuthority,
) -> ManagedApplication:
    from management_app.management_app import create_app, editor_asgi

    if not isinstance(request, ManagementRequest):
        raise ValueError("explicit_management_composition_request_required")
    fingerprint = settings.composition_fingerprint(request.model_dump(mode="json"))
    deadline = asyncio.get_running_loop().time() + 10
    async with asyncio.timeout_at(deadline):
        await require_grant(request, authority, fingerprint, deadline)
        try:
            resolved = await resources(request, fingerprint=fingerprint, deadline=deadline)
        except asyncio.CancelledError:
            raise
        except Exception:
            raise RuntimeError("management_resource_construction_unavailable") from None
        if not isinstance(resolved, ManagementResources):
            raise RuntimeError("invalid_management_resources")
        startup = ManagedStartup(request, settings, authority, resolved)
        telemetry: Telemetry | None = None
        metrics: ManagementMetrics | None = None
        try:
            if resolved.fingerprint != fingerprint or any(
                port is None
                for port in (
                    resolved.configuration_container,
                    resolved.audit_container,
                    resolved.signing_keys,
                    resolved.oidc,
                    resolved.secrets,
                    resolved.readiness,
                    resolved.close,
                )
            ):
                raise PermissionError("management_resource_binding_invalid")
            if (request.tests is None) != (resolved.tests is None) or (
                request.tests is not None
                and (
                    not isinstance(resolved.tests, ManagementTestResources)
                    or resolved.tests.credential is None
                )
            ):
                raise PermissionError("explicit_test_resources_required")
            await startup.require(settings, deadline=deadline)
            validator = ConfigurationValidator(
                policy=resolved.secret_policy,
                approved_secret_aliases=resolved.secret_aliases,
                approved_destination_refs=frozenset(resolved.destinations),
                reviewed=resolved.reviewed,
                console_servers=request.mcp_servers_enabled,
            )
            repository = CosmosConfigurationRepository(
                container=resolved.configuration_container,
                validator=validator,
                approval_required=request.approval_required,
                quality_required=request.quality_required,
            )
            audit = AuditService(
                repository=CosmosAuditRepository(
                    container=resolved.audit_container,
                    retention_seconds=request.audit_retention_seconds,
                )
            )
            verifier = TokenVerifier(policy=request.policy, keys=resolved.signing_keys)
            identity = IdentityService(
                policy=request.policy,
                verifier=verifier,
                sessions=SessionStore(policy=request.policy),
            )
            runtime_identity = RuntimeIdentity(
                verifier=verifier,
                audience=request.runtime_audience,
                role=request.runtime_role,
                allowed_client_ids=frozenset(request.runtime_clients),
            )
            secrets = ApprovedSecrets(resolved.secrets, resolved.secret_aliases)
            mcp = McpTransport(
                resolver=resolved.resolver, network=resolved.network, secrets=secrets
            )
            transport = ReviewedTransport(
                direct=PublicReadTransport(
                    resolver=resolved.resolver, network=resolved.network, secrets=secrets
                ),
                mcp=mcp,
            )
            telemetry, metrics = (
                Telemetry(
                    "management",
                    settings.mode,
                    alert_sink=resolved.test_alert_sink,
                    registry=registry,
                ),
                ManagementMetrics(mode=settings.mode),
            )
            if resolved.tool_keys is not None:
                keep_keys_out_of_logs()
            stored_drafts = None
            copies = None
            if request.drafts_enabled:
                if not registry.v2 or resolved.tests is None:
                    raise ValueError("drafts_need_the_v2_console_with_tests")
                stored_drafts = live_draft_store(
                    identity,
                    resolved.configuration_container,
                    validator,
                    environment_ref=request.environment_ref,
                    signing_key=resolved.tests.signing_key,
                    audit_seconds=request.audit_retention_seconds,
                    quality_required=request.quality_required,
                )
                copies = DraftCopies(*stored_drafts)
            revisions = NamedRevisions(repository, copies)
            signer: TestPermitSigner | None = None
            test_clock = SteadyClock(
                lambda: datetime.now(UTC),
                time.monotonic,
                request.tests.max_clock_skew_seconds if request.tests is not None else 0,
                partial(telemetry.diagnostic, "test.clock.refused", code="test_clock_unavailable"),
            )
            record_client = None
            own_sessions = None
            if request.tests is not None and resolved.tests is not None:
                signer = TestPermitSigner(
                    issuer=request.tests.issuer,
                    audience=request.tests.permit_audience,
                    key_id=resolved.tests.key_id,
                    signing_key=resolved.tests.signing_key,
                    verification_keys=resolved.tests.verification_keys,
                    utc_now=test_clock,
                    max_clock_skew_seconds=request.tests.max_clock_skew_seconds,
                )

                async def active_revision(tested: str | None = None) -> ActiveRevision:
                    if tested is None:
                        publication = await repository.read_active()
                        document = publication[0] if publication is not None else None
                    else:
                        document = await revisions.pinned(tested)
                    if document is None:
                        raise PermissionError("test_configuration_unavailable")
                    welcome = next(
                        agent["agentId"]
                        for agent in document["agents"]
                        if agent["role"] == "welcome"
                    )
                    idle = (document.get("conversationSettings") or {}).get(
                        "idleTimeoutSeconds", 120
                    )
                    return ActiveRevision(
                        document["id"], document["revisionNumber"], welcome, int(idle)
                    )

                runtime_hosts = frozenset({str(urlsplit(request.tests.runtime_endpoint).hostname)})
                record_client = RecordClient(
                    endpoint=request.tests.runtime_endpoint,
                    audience=request.tests.runtime_audience,
                    approved_hosts=runtime_hosts,
                    credential=resolved.tests.credential,
                    transport=resolved.tests.transport,
                )
                if (
                    registry.v2
                    and resolved.evaluation is not None
                    and resolved.evaluation_runs is not None
                ):
                    own_sessions = OwnSessions()
                startup.test_relay = TestSessionClient(
                    endpoint=request.tests.runtime_endpoint,
                    audience=request.tests.runtime_audience,
                    approved_hosts=runtime_hosts,
                    credential=resolved.tests.credential,
                    utc_now=test_clock,
                    monotonic=time.monotonic,
                    max_clock_skew_seconds=request.tests.max_clock_skew_seconds,
                    telemetry=telemetry,
                    permits=TurnPermits(signer, test_clock),
                    active_revision=active_revision,
                    http_transport=resolved.tests.transport,
                    v2=registry.v2,
                    note=own_sessions.note if own_sessions is not None else None,
                )
            gateway = CapabilityGateway(
                repository=repository,
                policy=CapabilityPolicy(
                    reviewed=resolved.reviewed,
                    destinations=resolved.destinations,
                    detector=validator.detector,
                    console_servers=request.mcp_servers_enabled,
                ),
                transport=transport,
                telemetry=telemetry,
                metrics=metrics,
                read_pinned=revisions.pinned if copies is not None else None,
                servers=mcp if request.mcp_servers_enabled else None,
            )
            await bootstrap(repository)
            await startup.require(settings, deadline=deadline)
            api = create_health_api(settings, dependencies=resolved.readiness, metrics=metrics)
            api.state.telemetry = telemetry
            api.state.management_startup = startup
            api.state.record_client = record_client
            api.state.management_configuration = True
            test_role = request.tests.test_role if request.tests is not None else None
            if registry.v2 and resolved.notifications is not None:
                startup.notifications = Notifications(resolved.notifications, telemetry)
                api.include_router(
                    notifications_router(
                        notifications=startup.notifications,
                        identity=identity,
                        test_role=test_role,
                        approver_role=request.approver_role,
                        audit=audit,
                    )
                )
            guard = ReflexEventGuard(identity=identity)
            if stored_drafts is not None:
                from management_app.services.draft_recovery import SystemClock

                live_drafts = compose_live_drafts(
                    api,
                    *stored_drafts,
                    resolved.audit_container,
                    SystemClock(),
                    notifications=startup.notifications,
                    quality=QualityGate(
                        lambda: api.state.evaluation_runs, required=request.quality_required
                    )
                    if resolved.evaluation is not None and resolved.evaluation_runs is not None
                    else None,
                    environment=resolved.display.code if resolved.display is not None else "",
                )
                guard, startup.recovery = live_drafts.guard, live_drafts.recovery
            api.include_router(
                configuration_router(
                    repository=repository,
                    identity=identity,
                    validator=validator,
                    audit=audit,
                    reader_role=request.tests.test_role if request.tests is not None else None,
                    notifications=startup.notifications,
                )
            )
            if registry.v2:
                api.include_router(
                    releases_router(repository=repository, identity=identity, audit=audit)
                )
                api.include_router(
                    agent_history_router(repository=repository, identity=identity, audit=audit)
                )
                api.include_router(
                    agent_tools_router(repository=repository, identity=identity, audit=audit)
                )
                api.include_router(voice_samples_router(identity=identity, audit=audit))
                api.include_router(
                    mcp_servers_router(
                        gateway=gateway,
                        identity=identity,
                        audit=audit,
                        keys=ToolKeys(vault=resolved.tool_keys, audit=audit, telemetry=telemetry)
                        if resolved.tool_keys is not None
                        else None,
                    )
                )
            api.include_router(
                runtime_router(
                    repository=repository, identity=runtime_identity, telemetry=telemetry
                )
            )
            if registry.v2:
                api.include_router(
                    named_revision_router(
                        revisions=revisions,
                        identity=runtime_identity,
                        telemetry=telemetry,
                    )
                )
            api.include_router(
                capability_router(
                    gateway=gateway,
                    repository=repository,
                    runtime_identity=runtime_identity,
                    manager_identity=identity,
                    telemetry=telemetry,
                    audit=audit,
                    audit_retention_seconds=request.audit_retention_seconds,
                )
            )
            api.include_router(
                create_auth_router(
                    identity=identity,
                    registry=registry,
                    display=resolved.display,
                    oidc=resolved.oidc,
                    approver_role=request.approver_role,
                    test_role=request.tests.test_role if request.tests is not None else None,
                    telemetry=telemetry,
                    notifications=startup.notifications is not None,
                )
            )
            read_status = (
                remembered_status(
                    RuntimeStatusClient(
                        origin=urlsplit(request.tests.runtime_endpoint).netloc,
                        audience=request.tests.runtime_audience,
                        credential=resolved.tests.credential,
                        transport=resolved.tests.transport,
                    ).fetch,
                    validator,
                )
                if request.tests is not None and resolved.tests is not None
                else None
            )
            api.include_router(
                status_router(
                    identity=identity,
                    fetch=read_status,
                    test_role=request.tests.test_role if request.tests is not None else None,
                    telemetry=telemetry,
                )
            )
            editor = EditorServices(
                api=api,
                guard=guard,
                reviewed=resolved.reviewed,
                v2=registry.v2,
                destinations=frozenset(resolved.destinations),
                mcp_servers=request.mcp_servers_enabled,
            )
            choices = RevisionChoices(repository, audit, copies) if registry.v2 else None
            if registry.v2:
                api.state.overview_services = OverviewServices(
                    guard=editor.guard,
                    test_role=request.tests.test_role if request.tests is not None else None,
                    read_active=repository.read_active,
                )
                api.state.lab_services = LabServices(
                    guard=editor.guard,
                    test_role=request.tests.test_role if request.tests is not None else None,
                    read_active=repository.read_active,
                    read_revision=repository.read_revision,
                    list_revisions=repository.list_revisions,
                    validator=repository.validator,
                    fetch_status=read_status,
                    copies=copies,
                )
                api.state.overview_kpis = OverviewKpis(
                    authorize=api.state.overview_services.authorize,
                    aggregates=record_client.aggregates if record_client is not None else None,
                    telemetry=telemetry,
                )
                api.state.overview_traffic = OverviewTraffic(
                    authorize=api.state.overview_services.authorize,
                    read_active=repository.read_active,
                    telemetry=telemetry,
                )
                api.state.live_now_services = LiveNowServices(
                    authorize=api.state.overview_services.authorize,
                    live=record_client.live if record_client is not None else None,
                    read_active=repository.read_active,
                    telemetry=telemetry,
                )
                api.state.conversations_services = ConversationsServices(
                    authorize=api.state.overview_services.authorize,
                    person=api.state.overview_services.person,
                    records=api.state.record_client,
                    read_revision=repository.read_revision,
                    read_active=repository.read_active,
                    list_revisions=repository.list_revisions,
                    telemetry=telemetry,
                    fetch_status=read_status,
                )
                api.state.conversation_insights = ConversationInsights(
                    authorize=api.state.overview_services.authorize,
                    list_records=record_client.list_records if record_client is not None else None,
                    read_active=repository.read_active,
                    list_revisions=repository.list_revisions,
                    telemetry=telemetry,
                )
                api.state.conversation_export = ConversationExport(
                    records=api.state.record_client,
                    read_revision=repository.read_revision,
                    audit=audit.record,
                    environment=resolved.display.name if resolved.display is not None else "",
                    telemetry=telemetry,
                )
            if request.tests is not None and signer is not None and startup.test_relay is not None:
                from management_app.api.test_sessions import create_router as test_router

                async def active_settings() -> dict[str, Any]:
                    publication = await repository.read_active()
                    stored = (publication[0] if publication else {}).get("conversationSettings")
                    return dict(stored) if isinstance(stored, dict) else {}

                api.state.test_console_services = ConsoleServices(
                    guard=editor.guard,
                    test_role=request.tests.test_role,
                    active_settings=active_settings,
                )
                api.include_router(
                    test_router(
                        identity=identity,
                        signer=signer,
                        test_role=request.tests.test_role,
                        telemetry=telemetry,
                        utc_now=test_clock,
                        monotonic=time.monotonic,
                        max_clock_skew_seconds=request.tests.max_clock_skew_seconds,
                        relay=startup.test_relay,
                        fetch_status=read_status if resolved.recordings is not None else None,
                        fetch_voices=read_status if registry.v2 else None,
                        choices=choices,
                    )
                )
            api.state.management_identity = identity
            api.state.management_repository = repository
            if resolved.evaluation is not None:
                resolved.evaluation.metrics = metrics
                if resolved.clips is not None:
                    resolved.clips.metrics = metrics
                    startup.clips = Clips(resolved.clips, resolved.evaluation, telemetry)
                api.state.evaluation = EvaluationService(
                    resolved.evaluation, validator.detector, clips=startup.clips
                )
            api.include_router(
                clip_router(
                    identity,
                    request.tests.test_role if request.tests is not None else None,
                    startup.clips,
                )
            )
            if (
                resolved.evaluation is not None
                and resolved.evaluation_runs is not None
                and request.tests is not None
                and resolved.tests is not None
                and signer is not None
            ):
                resolved.evaluation_runs.metrics = metrics
                can_record = recording_possible(
                    read_status if resolved.recordings is not None else None,
                    test_clock,
                    fresh_seconds=CACHE_SECONDS,
                    skew_seconds=request.tests.max_clock_skew_seconds,
                )
                api.state.evaluation_runs = EvaluationRuns(
                    resolved.evaluation,
                    resolved.evaluation_runs,
                    repository.read_active,
                    environment=settings.mode,
                    discard=choices.discard if choices else None,
                    tell_starter=partial(tell_starter, startup.notifications)
                    if startup.notifications
                    else None,
                    has_speech_model=partial(has_speech_model, read_status)
                    if read_status
                    else None,
                    can_record=can_record,
                )
                permits = JudgePermits(
                    issuer=request.tests.issuer,
                    audience=request.tests.permit_audience,
                    tenant_id=request.policy.tenant_id,
                    key_id=signer.key_id,
                    signing_key=resolved.tests.signing_key,
                    utc_now=test_clock,
                )
                client = JudgeClient(
                    origin=urlsplit(request.tests.runtime_endpoint).netloc,
                    audience=request.tests.runtime_audience,
                    credential=resolved.tests.credential,
                    permits=permits,
                    transport=resolved.tests.transport,
                )
                if startup.clips is not None and read_status is not None:
                    api.state.evaluation_speech = EvaluationSpeech(
                        api.state.evaluation_runs,
                        api.state.evaluation,
                        startup.clips,
                        SpeechClient(
                            origin=urlsplit(request.tests.runtime_endpoint).netloc,
                            audience=request.tests.runtime_audience,
                            credential=resolved.tests.credential,
                            permits=permits,
                            transport=resolved.tests.transport,
                        ),
                        read_status,
                        validator.detector,
                    )
                api.state.judging = Judging(
                    api.state.evaluation_runs,
                    client,
                    repository.read_revision,
                    api.state.evaluation.checked,
                )
                voice = CallerVoiceClient(
                    origin=urlsplit(request.tests.runtime_endpoint).netloc,
                    audience=request.tests.runtime_audience,
                    credential=resolved.tests.credential,
                    permits=TurnPermits(signer, test_clock),
                    telemetry=telemetry,
                )
                startup.evaluation = EvaluationTask(
                    api.state.evaluation_runs,
                    partial(
                        send_turn,
                        origin=urlsplit(request.tests.runtime_endpoint).netloc,
                        audience=request.tests.runtime_audience,
                        credential=resolved.tests.credential,
                        permits=TurnPermits(signer, test_clock),
                        transport=resolved.tests.transport,
                    ),
                    # As background work, so that tries go first.
                    partial(
                        ask_caller, client, partial(api.state.judging.places.taken, trying=False)
                    ),
                    repository.read_revision,
                    voice,
                    issuer=request.tests.issuer,
                    audience=request.tests.permit_audience,
                    tenant_id=request.policy.tenant_id,
                    speech=getattr(api.state, "evaluation_speech", None),
                )
                api.state.caller_runs = CallerRuns(api.state.evaluation_runs)
                if choices is not None:
                    api.state.quality_runs = partial(
                        QualityRuns, api.state.evaluation_runs, choices
                    )
                    api.state.single_runs = partial(SingleRuns, api.state.evaluation_runs, choices)
                startup.judging = JudgingTask(api.state.judging)
                api.state.prompt_reviews = PromptReviews(
                    api.state.judging, client, validator.detector
                )
                if own_sessions is not None:
                    api.state.turn_judging = TurnJudging(
                        api.state.judging, api.state.evaluation, own_sessions
                    )
                    api.state.session_callers = SessionCaller(
                        api.state.judging, client, own_sessions
                    )
                api.state.caller_tries = startup.tries = CallerTries(
                    api.state.evaluation_runs,
                    startup.evaluation.talks,
                    client,
                    api.state.judging.places,
                    repository.read_revision,
                    voice,
                    can_record,
                )
                api.include_router(
                    caller_audio_router(
                        identity=identity,
                        test_role=request.tests.test_role,
                        tries=startup.tries,
                        telemetry=telemetry,
                    )
                )
            if resolved.recordings is not None:
                resolved.recordings.metrics = metrics
                if resolved.evaluation_runs is not None:
                    resolved.recordings.goes_on = resolved.evaluation_runs.goes_on
                startup.expiry = Expiry(resolved.recordings, telemetry)
            if resolved.recordings is not None and request.tests is not None:
                api.state.recording_access = RecordingAccess(
                    identity, request.tests.test_role, resolved.recordings, telemetry
                )
                api.include_router(recording_router(api.state.recording_access))
            application = create_app(settings, editor=editor, registry=registry)
            asgi = editor_asgi(
                application,
                additional_paths=frozenset(
                    {
                        "/v1/runtime/capabilities/execute",
                        "/v1/security/revocations",
                        "/v1/security/revocations/lift",
                        "/v1/evaluation/clips",
                        "/v2/mcp-servers/tools",
                        "/v2/mcp-servers/try",
                        "/v2/mcp-servers/key",
                        "/v2/mcp-servers/key/delete",
                        "/v2/mcp-servers/keys",
                    }
                )
                | (frozenset({"/v1/console/tickets"}) if request.tests is not None else frozenset())
                | (
                    frozenset({"/v1/recordings"})
                    if resolved.recordings is not None and request.tests is not None
                    else frozenset()
                ),
            )
            return ManagedApplication(application, api, asgi)
        except BaseException as error:
            if telemetry is not None:
                telemetry.close()
            if metrics is not None:
                metrics.close()
            try:
                await startup.shutdown()
            except Exception:
                pass
            if isinstance(error, asyncio.CancelledError):
                raise
            if isinstance(error, PermissionError):
                raise PermissionError("management_composition_not_authorized") from None
            if isinstance(error, TimeoutError):
                raise TimeoutError("management_composition_deadline_exceeded") from None
            raise RuntimeError("management_composition_unavailable") from None
