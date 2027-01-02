"""Reviewed composition of the conversation runtime; construction never discovers resources.

`RuntimeOptions` is the review record: every endpoint must be a bare HTTPS origin on an approved
host, the text and Live deployments must differ, and region, retention, identity and private-store
reviews must be explicitly true. `ConversationRuntime` then builds the admission authority, the
text history, the model and Live adapters and the two routers from injected credentials and
containers. A failed review or a missing port raises at construction, so an app without a runtime
serves only health.
"""

import asyncio
import hashlib
import math
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from datetime import datetime
from typing import Final, Literal, Self, cast
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import httpx2
from fastapi import APIRouter
from pydantic import Field, model_validator

from caller_runtime.adapters.admission_repository import (
    AuthorityUnavailable,
    TestAdmissionRepository,
)
from caller_runtime.adapters.capability_client import ConversationCapabilityClient
from caller_runtime.adapters.configuration_client import ConfigurationClient
from caller_runtime.adapters.foundry_judge import FoundryJudge
from caller_runtime.adapters.foundry_speech import FoundrySpeech
from caller_runtime.adapters.foundry_text import FoundryTextAdapter
from caller_runtime.adapters.gpt_live import GptLiveAdapter, LiveSocket, LiveVoice, sdk_socket
from caller_runtime.adapters.identity import JudgePermitVerifier, TestPermitVerifier
from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.adapters.recording_store import RecordingStore
from caller_runtime.adapters.status_probe import StatusProbe
from caller_runtime.adapters.text_history_repository import HistoryScripts, TextHistoryRepository
from caller_runtime.api.caller_voice import create_router as create_caller_voice_router
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.api.judge import create_router as create_judge_router
from caller_runtime.api.listen import create_router as create_listen_router
from caller_runtime.api.records import create_router as create_records_router
from caller_runtime.api.speech import create_router as create_speech_router
from caller_runtime.api.status import StatusBindings
from caller_runtime.api.status import create_router as create_status_router
from caller_runtime.api.text import create_router as create_text_router
from caller_runtime.api.voice import create_router as create_voice_router
from caller_runtime.clock import SteadyClock
from caller_runtime.domain.ai_introduction import voice_rule
from caller_runtime.domain.caller_voice import Caller, other_voice, voice_instructions
from caller_runtime.domain.configuration import RevisionCache, RevisionSnapshot
from caller_runtime.domain.conversation import (
    MAX_WORK_SECONDS,
    SPEECH_WORK_SECONDS,
    WORK_SECONDS,
    Identifier,
    Metadata,
    StartPermit,
    TestSlot,
    utc,
)
from caller_runtime.domain.ports import ContainerPort, CredentialPort, RecordContainerPort
from caller_runtime.domain.voice_commands import LIVE_MODEL, LiveModel, for_model
from caller_runtime.domain.voices import DEFAULT_LANGUAGE, call_voice
from caller_runtime.observability import Telemetry, slot_failure
from caller_runtime.recovery import Released
from caller_runtime.services import modality_defaults
from caller_runtime.services.admission import AdmissionError, RecordSource, TestAdmissionService
from caller_runtime.services.channel_switch import ChannelSwitch
from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier
from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments
from caller_runtime.services.conversation_summary import ConversationSummaries
from caller_runtime.services.delegation_update import static_delegation_block
from caller_runtime.services.judging import JudgeService
from caller_runtime.services.load import watch_load
from caller_runtime.services.model_health import ModelHealth
from caller_runtime.services.record_writer import RecordWriter
from caller_runtime.services.recording import DISABLED, RecordingPolicy, RecordingPool
from caller_runtime.services.speech import SpeechService
from caller_runtime.services.speech_judging import ListenService
from caller_runtime.services.text_conversation import TextConversationService
from caller_runtime.settings import (
    REASONING_EFFORT,
    TRANSCRIPTION_WAIT_SECONDS,
    VOICE_DELEGATION_UPDATES,
    ReasoningEffort,
)

AUTHORITY_CONTAINER: Final = "call-sessions"
HISTORY_PROBE_SECONDS: Final = 10
HISTORY_STALE_SECONDS: Final = 30
# Every replica sweeps the authority this often: slots fenced 20 s ago and slots of owners not
# seen for 20 s are released, so a failed test frees its slot within 30 s (feature 008, R7).
RELEASE_SWEEP_SECONDS: Final = 5
# An owner writes its heartbeat this often while it holds a slot.
HEARTBEAT_SECONDS: Final = 10
LIVE_DELEGATION_SUFFIX: Final = (
    "\nDelegate reasoning, business actions and agent changes "
    "to the application-owned client. "
    "Do not authorize capabilities or infer complete tasks "
    "from transcript fragments."
)


def live_instructions(
    snapshot: RevisionSnapshot,
    *,
    delegation_updates: bool = False,
    live_model: LiveModel = LIVE_MODEL,
    language: str = DEFAULT_LANGUAGE,
) -> str:
    """GPT-Live instructions: the voice conversation instructions, the delegation suffix and the
    fixed line about being an AI (feature 604), plus the static delegation block when delegation
    updates are off (feature 007, R5).

    The speaking model never gets an agent prompt, layer or addition. A slice 1 projection has no
    `voiceInstructions`, so the shipped text stands in (FR-014, FR-037). The total stays within
    the 16 KiB the start event allows. A text that a release shipped gets the words for the voice
    model and starts in the language of the call (feature 606); a text of an author is sent
    as it is.
    """
    settings = snapshot.conversation_settings()
    voice = str(settings.get("voiceInstructions", modality_defaults.VOICE_INSTRUCTIONS))
    digest = hashlib.sha256(voice.encode("utf-8")).hexdigest()
    if digest in modality_defaults.SHIPPED_VOICE_HASHES:
        voice = modality_defaults.starting_in(for_model(voice, live_model), language)
    instructions = f"{voice}{LIVE_DELEGATION_SUFFIX}\n{voice_rule(settings.get('aiIntroduction'))}"
    if delegation_updates:
        return instructions
    room = 16 * 1024 - len(instructions.encode("utf-8")) - 2
    return (
        instructions + "\n\n" + static_delegation_block(snapshot, limit=room, live_model=live_model)
    )


def start_failure(error: BaseException) -> str:
    """The closed failure category of a start that failed after its slot was reserved."""
    if isinstance(error, asyncio.CancelledError):
        return "browser"
    code = (
        error.code
        if isinstance(error, AdmissionError)
        else error.args[0]
        if isinstance(error, PermissionError) and error.args
        else None
    )
    if isinstance(code, str) and code.startswith("live_"):
        return "live_start"
    return slot_failure(code)


class RuntimeOptions(Metadata):
    __test__ = False
    review_reference: Identifier
    management_endpoint: str
    management_audience: str
    text_endpoint: str
    text_deployment: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    text_fast_deployment: str | None = Field(
        default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"
    )
    audio_deployment: str | None = Field(
        default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"
    )
    live_endpoint: str
    live_deployment: str = Field(default=LIVE_MODEL, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    live_model: LiveModel = LIVE_MODEL
    live_other_deployment: str | None = Field(
        default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"
    )
    live_other_model: LiveModel | None = None
    approved_hosts: frozenset[str]
    manager_issuer: str
    manager_audience: str
    live_region: Literal["canadacentral", "centralus", "eastus2", "swedencentral"]
    live_model_version: Literal["2026-09-10"] | None
    available_live_sessions: int = Field(ge=5, le=10000)
    text_features: frozenset[str]
    region_reviewed: Literal[True]
    lifecycle_reviewed: Literal[True]
    retention_reviewed: Literal[True]
    identity_reviewed: Literal[True]
    private_store_reviewed: Literal[True]
    volatile_retention_seconds: Literal[300]
    max_input_tokens: int = Field(ge=1024, le=131072)
    max_output_tokens: int = Field(ge=1, le=4096)
    voice: str = Field(min_length=1, max_length=64)
    max_clock_skew_seconds: float = Field(ge=0, le=1, allow_inf_nan=False)
    text_history_container: str = Field(
        default="text-conversations", pattern=r"^[a-z0-9][a-z0-9-]{0,62}$"
    )
    text_history_ttl_seconds: int = Field(default=2_592_000, ge=1, le=2_592_000)
    records_enabled: bool = False
    summaries_enabled: bool = False
    record_production_ttl_seconds: int = Field(default=7_776_000, ge=1, le=7_776_000)
    record_test_ttl_seconds: int = Field(default=2_592_000, ge=1, le=2_592_000)
    speech_work_seconds: int = Field(
        default=SPEECH_WORK_SECONDS, ge=WORK_SECONDS, le=MAX_WORK_SECONDS
    )
    transcription_wait_seconds: float = Field(
        default=TRANSCRIPTION_WAIT_SECONDS, ge=0, le=2, allow_inf_nan=False
    )
    reasoning_effort: ReasoningEffort = REASONING_EFFORT
    voice_delegation_updates: bool = VOICE_DELEGATION_UPDATES

    @model_validator(mode="after")
    def reviewed_bindings(self) -> Self:
        try:
            UUID(self.management_audience)
            if (
                not self.approved_hosts
                or len(self.approved_hosts) > 8
                or self.text_features
                != {"streaming", "function_tools", "storage_disabled", "structured_output"}
                or self.text_deployment == "gpt-live-1"
                or self.live_deployment in {self.text_deployment, self.audio_deployment}
                or (
                    self.text_fast_deployment is not None
                    and self.text_fast_deployment
                    in {
                        self.text_deployment,
                        self.audio_deployment,
                        self.live_deployment,
                        LIVE_MODEL,
                    }
                )
                or (self.live_other_deployment is None) is not (self.live_other_model is None)
                or (
                    self.live_other_deployment is not None
                    and self.live_other_deployment
                    in {
                        self.text_deployment,
                        self.text_fast_deployment,
                        self.audio_deployment,
                        self.live_deployment,
                    }
                )
                or (self.live_model == LIVE_MODEL) is (self.live_model_version is None)
                or not math.isfinite(self.max_clock_skew_seconds)
            ):
                raise ValueError("unapproved_binding")
            for role, endpoint in (
                ("management", self.management_endpoint),
                ("text", self.text_endpoint),
                ("live", self.live_endpoint),
            ):
                parts = urlsplit(endpoint)
                if (
                    parts.scheme != "https"
                    or parts.hostname not in self.approved_hosts
                    or not parts.hostname
                    or parts.path not in {"", "/"}
                    or parts.query
                    or parts.fragment
                    or parts.username is not None
                    or parts.password is not None
                    or parts.port not in {None, 443}
                    or "\\" in endpoint
                    or any(ord(character) < 33 for character in endpoint)
                ):
                    raise ValueError("unapproved_binding")
                if role != "management" and not parts.hostname.endswith(
                    (".openai.azure.com", ".services.ai.azure.com")
                ):
                    raise ValueError("unapproved_binding")
        except Exception:
            raise ValueError("invalid_reviewed_test_runtime") from None
        return self


class ConversationRuntime:
    __test__ = False

    def __init__(
        self,
        *,
        options: RuntimeOptions,
        owner_id: str,
        container_factory: Callable[[str], Awaitable[ContainerPort]],
        credential_factory: Callable[[], Awaitable[CredentialPort]],
        workload_identity: WorkloadIdentity,
        verification_keys: Mapping[str, bytes],
        utc_now: Callable[[], datetime],
        monotonic: Callable[[], float],
        configuration_transport: httpx.AsyncBaseTransport | None = None,
        capability_transport: httpx.AsyncBaseTransport | None = None,
        text_transport: httpx2.AsyncBaseTransport | None = None,
        history_scripts: Callable[[], HistoryScripts] | None = None,
        live_socket_factory: Callable[..., Awaitable[LiveSocket]] = sdk_socket,
        recording: RecordingPolicy = DISABLED,
    ) -> None:
        if (
            not isinstance(options, RuntimeOptions)
            or not owner_id
            or len(owner_id) > 128
            or any(
                port is None
                for port in (
                    container_factory,
                    credential_factory,
                    workload_identity,
                    utc_now,
                    monotonic,
                )
            )
            or not callable(container_factory)
            or not callable(credential_factory)
        ):
            raise ValueError("explicit_reviewed_test_runtime_required")
        self.options, self.owner_id = options, owner_id
        self.recording = recording
        self._container_factory, self._credential_factory = container_factory, credential_factory
        self._telemetry: Telemetry | None = None
        self._health: ModelHealth | None = None
        utc_now = SteadyClock(
            utc_now, monotonic, options.max_clock_skew_seconds, self._clock_refused
        )
        self._workload_identity, self._utc_now, self._monotonic = (
            workload_identity,
            utc_now,
            monotonic,
        )
        self._permits = TestPermitVerifier(
            issuer=options.manager_issuer,
            audience=options.manager_audience,
            keys=verification_keys,
            utc_now=utc_now,
            max_clock_skew_seconds=options.max_clock_skew_seconds,
        )
        (
            self._judge_permits,
            self._caller_permits,
            self._speech_permits,
            self._listen_permits,
        ) = (
            JudgePermitVerifier(
                issuer=options.manager_issuer,
                audience=options.manager_audience + path,
                keys=verification_keys,
                utc_now=utc_now,
                max_clock_skew_seconds=options.max_clock_skew_seconds,
            )
            for path in ("/judge", "/caller", "/speech", "/listen")
        )
        self._running = False
        self._used = False
        self.repository: TestAdmissionRepository | None = None
        self.cache = RevisionCache(monotonic=monotonic)
        self._configuration_transport = configuration_transport
        self._capability_transport, self._text_transport = capability_transport, text_transport
        self._live_socket_factory = live_socket_factory
        self.caller_model: FoundryJudge | None = None
        self._history_scripts = history_scripts if options.records_enabled else None
        self._credential: CredentialPort | None = None
        self._configuration: ConfigurationClient | None = None
        self.admission: TestAdmissionService | None = None
        self.observations: CleanupObservations | None = None
        self._sessions: dict[str, ConversationExecutor] = {}
        self.history: TextHistoryRepository | None = None
        self.records: RecordWriter | None = None
        self.summaries: ConversationSummaries | None = None
        self._history_ok_at: float | None = None
        self._history_probe: asyncio.Task[None] | None = None
        self._release_sweep: asyncio.Task[None] | None = None
        self._heartbeat: asyncio.Task[None] | None = None
        self._load: asyncio.Task[None] | None = None
        self._cleanup_tasks: set[asyncio.Task[None]] = set()
        self._starting: set[asyncio.Task[object]] = set()
        self._stop = asyncio.Event()
        self.status = StatusProbe(
            credential=lambda: self._credential,
            hosts={
                "text": urlsplit(options.text_endpoint).hostname or "",
                "voice": urlsplit(options.live_endpoint).hostname or "",
            },
            telemetry=lambda: self._telemetry,
            utc_now=utc_now,
            monotonic=monotonic,
        )

    def _clock_refused(self) -> None:
        if self._telemetry is not None:
            self._telemetry.diagnostic("test.clock.refused", code="clock_unavailable")

    @property
    def active_sessions(self) -> tuple[str, ...]:
        return tuple(self._sessions)

    async def _record_store(self) -> RecordRepository:
        container = await self._container_factory("conversation-records")
        return RecordRepository(
            container=cast(RecordContainerPort, container),
            utc_now=self._utc_now,
            production_ttl_seconds=self.options.record_production_ttl_seconds,
            test_ttl_seconds=self.options.record_test_ttl_seconds,
        )

    def router(self) -> APIRouter:
        def telemetry() -> Telemetry:
            if self._telemetry is None:
                raise AdmissionError("test_runtime_unavailable")
            return self._telemetry

        router = APIRouter()
        router.include_router(
            create_voice_router(
                service=self,
                recording=self.recording,
                channel_switch=self._channel_switch(),
                workload_identity=self._workload_identity,
                permits=self._permits,
                telemetry=telemetry,
                utc_now=self._utc_now,
                max_clock_skew_seconds=self.options.max_clock_skew_seconds,
            )
        )
        router.include_router(
            create_text_router(
                service=self._text_service(telemetry),
                workload_identity=self._workload_identity,
                permits=self._permits,
            )
        )
        router.include_router(
            create_status_router(
                workload_identity=self._workload_identity,
                probe=lambda: self.status,
                bindings=StatusBindings(
                    text_host=urlsplit(self.options.text_endpoint).hostname or "",
                    text_deployment=self.options.text_deployment,
                    text_fast_deployment=self.options.text_fast_deployment,
                    audio_deployment=self.options.audio_deployment,
                    live_host=urlsplit(self.options.live_endpoint).hostname or "",
                    live_region=self.options.live_region,
                    live_deployment=self.options.live_deployment,
                    test_recording_available=(
                        self.recording.refusal() is None
                        if self.recording.environment is not None
                        else None
                    ),
                    max_output_tokens=self.options.max_output_tokens,
                    voice=self.options.voice,
                ),
            )
        )
        router.include_router(
            create_records_router(
                workload_identity=self._workload_identity,
                repository=self._record_store if self.options.records_enabled else None,
                utc_now=self._utc_now,
                summaries=self.options.summaries_enabled,
            )
        )
        # Judges finished conversations and writes the words of simulated callers.
        self.caller_model = FoundryJudge(
            endpoint=self.options.text_endpoint,
            deployment=self.options.text_deployment,
            credential=lambda: self._credential,
            max_input_tokens=self.options.max_input_tokens,
            reasoning_effort=self.options.reasoning_effort,
            transport=self._text_transport,
        )
        summary_model = FoundryJudge(
            endpoint=self.options.text_endpoint,
            deployment=self.options.text_fast_deployment or self.options.text_deployment,
            credential=lambda: self._credential,
            max_input_tokens=self.options.max_input_tokens,
            reasoning_effort=self.options.reasoning_effort,
            transport=self._text_transport,
        )
        self._judges = JudgeService(
            history=lambda: self.history,
            admission=lambda: self.admission,
            model=self.caller_model,
            summary_model=summary_model,
        )
        router.include_router(
            create_judge_router(
                workload_identity=self._workload_identity,
                permits=self._judge_permits,
                caller_permits=self._caller_permits,
                service=self._judges,
            )
        )
        if self.options.audio_deployment is not None:
            speech_model = FoundrySpeech(
                endpoint=self.options.text_endpoint,
                deployment=self.options.audio_deployment,
                credential=lambda: self._credential,
                transport=self._text_transport,
            )
            router.include_router(
                create_speech_router(
                    workload_identity=self._workload_identity,
                    permits=self._speech_permits,
                    service=SpeechService(admission=lambda: self.admission, model=speech_model),
                )
            )
            router.include_router(
                create_listen_router(
                    workload_identity=self._workload_identity,
                    permits=self._listen_permits,
                    service=ListenService(admission=lambda: self.admission, model=speech_model),
                )
            )
        router.include_router(
            create_caller_voice_router(
                service=self,
                model=self.caller_model,
                workload_identity=self._workload_identity,
                permits=self._permits,
                telemetry=telemetry,
                utc_now=self._utc_now,
                max_clock_skew_seconds=self.options.max_clock_skew_seconds,
            )
        )
        return router

    def _stored_history(self) -> TextHistoryRepository:
        if self.history is None:
            raise AdmissionError("history_unavailable")
        return self.history

    def _channel_switch(self) -> ChannelSwitch:
        return ChannelSwitch(history=self._stored_history, utc_now=self._utc_now)

    def _text_service(self, telemetry: Callable[[], Telemetry]) -> TextConversationService:
        return TextConversationService(
            runtime=self,
            history=self._stored_history,
            history_scripts=self._history_scripts,
            telemetry=telemetry,
            utc_now=self._utc_now,
        )

    def history_ready(self) -> bool:
        """Report the cached store probe; a stale or failed probe means not ready."""
        if self._history_ok_at is None:
            return False
        return self._monotonic() - self._history_ok_at <= HISTORY_STALE_SECONDS

    async def probe_history(self) -> None:
        history = self.history
        if history is None:
            return
        if await history.probe(deadline=asyncio.get_running_loop().time() + 1):
            self._history_ok_at = self._monotonic()

    async def _probe_history(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self.probe_history()
            try:
                async with asyncio.timeout(HISTORY_PROBE_SECONDS):
                    await stop.wait()
            except TimeoutError:
                continue

    def _check_report(self, session_id: str, outcome: str, cause: str, seconds: float) -> None:
        controller, telemetry = self._sessions.get(session_id), self._telemetry
        if controller is not None and telemetry is not None:
            telemetry.event(
                "test.check",
                "success" if outcome == "recovered" else "failure",
                correlation_id=controller.policy.correlation_id,
                mode=controller.policy.slot.mode,
                reason=outcome,
                fields={"cause": cause, "check_seconds": round(seconds, 3)},
            )

    async def sweep_slots(self) -> list[Released]:
        """Release slots fenced 20 s ago and slots whose owner was not seen for 20 s."""
        admission, telemetry = self.admission, self._telemetry
        if admission is None:
            return []
        released = await admission.sweep()
        now = utc(self._utc_now())
        for item in released:
            controller = self._sessions.pop(item.session_id, None)
            if telemetry is None:
                continue
            failure = controller.failure_category if controller is not None else None
            telemetry.event(
                "test.slot",
                "success",
                mode=item.mode,
                reason="released",
                measurement="slot_release_seconds",
                value=max(0.0, (now - item.failed_at).total_seconds()),
                fields={
                    "failure": failure or ("restart" if item.by == "sweep_owner" else "cleanup"),
                    "unconfirmed": bool(item.unconfirmed),
                    "by": item.by,
                },
            )
            if item.unconfirmed:
                telemetry.event(
                    "test.cleanup",
                    "failure",
                    mode=item.mode,
                    reason="unconfirmed",
                    fields={"unconfirmed": "+".join(sorted(item.unconfirmed))},
                )
        return released

    async def _sweep_slots(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                async with asyncio.timeout(RELEASE_SWEEP_SECONDS):
                    await stop.wait()
                return
            except TimeoutError:
                pass
            try:
                await self.sweep_slots()
            except Exception:
                # The next sweep tries again; the recovery command stays the manual path.
                continue

    async def _heartbeats(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                async with asyncio.timeout(HEARTBEAT_SECONDS):
                    await stop.wait()
                return
            except TimeoutError:
                pass
            admission = self.admission
            if admission is None:
                continue
            try:
                await admission.heartbeat()
            except Exception:
                # A missed heartbeat is retried; after 20 s other replicas treat this owner
                # as gone and release its slots.
                continue

    def _schedule_cleanup(
        self, controller: ConversationExecutor, *, failure: str | None = None
    ) -> None:
        controller.fence()
        failed_at = asyncio.get_running_loop().time()

        async def cleanup() -> None:
            try:
                released = await controller.close(failure=failure, failed_at=failed_at)
                if released:
                    self._sessions.pop(controller.policy.slot.session_id, None)
            except Exception:
                pass

        task = asyncio.create_task(cleanup())
        self._cleanup_tasks.add(task)
        task.add_done_callback(self._cleanup_tasks.discard)

    def _schedule_unstarted(
        self, slot: TestSlot, text: FoundryTextAdapter | None, *, failure: str
    ) -> None:
        admission, observations, telemetry = self.admission, self.observations, self._telemetry
        if admission is None or observations is None:
            return
        admission.fence_local(slot.session_id)
        failed_at = asyncio.get_running_loop().time()

        async def disposed() -> bool:
            return text is None or text.disposed

        async def cleanup() -> None:
            try:
                async with asyncio.timeout(10):
                    terminal = await admission.mark_terminal(slot.session_id, slot.owner_epoch)
                    if text is not None:
                        await text.close()
                    observations.register(slot, disposed=disposed)
                    current = await admission.repository.read(
                        deadline=asyncio.get_running_loop().time() + 1
                    )
                    terminal = next(
                        entry
                        for entry in current.authority.slots
                        if entry.session_id == slot.session_id
                    )
                    observed = await observations.observe(
                        terminal, asyncio.get_running_loop().time() + 1
                    )
                    if observed is not None and await admission.release(
                        slot.session_id,
                        slot.owner_epoch,
                        ResourceCleanupVerifier.evidence(terminal, observed),
                    ):
                        observations.forget(slot.session_id)
                        if telemetry is not None:
                            telemetry.event(
                                "test.slot",
                                "success",
                                mode=slot.mode,
                                reason="released",
                                measurement="slot_release_seconds",
                                value=max(0.0, asyncio.get_running_loop().time() - failed_at),
                                fields={"failure": failure, "unconfirmed": False, "by": "close"},
                            )
            except Exception:
                pass

        task = asyncio.create_task(cleanup())
        self._cleanup_tasks.add(task)
        task.add_done_callback(self._cleanup_tasks.discard)

    async def start(
        self,
        permit: StartPermit,
        *,
        emit: Callable[[dict[str, object]], Awaitable[None]],
        text_id: str | None = None,
        caller: Caller | None = None,
    ) -> ConversationExecutor:
        admission, credential, observations, telemetry = (
            self.admission,
            self._credential,
            self.observations,
            self._telemetry,
        )
        if (
            not self._running
            or self._stop.is_set()
            or admission is None
            or credential is None
            or observations is None
            or telemetry is None
        ):
            raise AdmissionError("test_runtime_unavailable")
        remaining = min(
            10.0,
            (permit.admission_deadline_utc - utc(self._utc_now())).total_seconds()
            - self.options.max_clock_skew_seconds,
        )
        if remaining <= 0:
            raise AdmissionError("admission_deadline_exceeded")
        current_task = asyncio.current_task()
        if current_task is not None:
            self._starting.add(current_task)
        controller: ConversationExecutor | None = None
        slot: TestSlot | None = None
        text: FoundryTextAdapter | None = None
        live: GptLiveAdapter | None = None
        try:
            async with asyncio.timeout(remaining):
                if self._configuration is None or not await self._configuration.refresh(
                    require_current=True
                ):
                    raise AdmissionError("configuration_unavailable")
                # The named content belongs to this session only; the shared cache stays as it is.
                named = permit.revision
                slot = await admission.reserve(
                    permit,
                    text_id=text_id if self.records else None,
                    tested=None if named is None else await self._configuration.read(named),
                )
                current = await admission.repository.read(
                    deadline=asyncio.get_running_loop().time() + remaining
                )
                present = {entry.session_id for entry in current.authority.slots}
                for session_id in tuple(self._sessions):
                    if session_id not in present:
                        self._sessions.pop(session_id, None)
                snapshot = admission.snapshot_for(slot)
                # The admitting revision's settings hold for the session's whole life.
                chosen = snapshot.conversation_settings()
                text = FoundryTextAdapter(
                    endpoint=self.options.text_endpoint,
                    deployment=self.options.text_deployment,
                    fast_deployment=self.options.text_fast_deployment,
                    approved_hosts=self.options.approved_hosts,
                    credential=credential,
                    admission=admission,
                    utc_now=self._utc_now,
                    max_input_tokens=self.options.max_input_tokens,
                    max_output_tokens=min(
                        int(chosen.get("maxOutputTokens", self.options.max_output_tokens)),
                        self.options.max_output_tokens,
                    ),
                    transport=self._text_transport,
                    settlement_observer=observations,
                    telemetry=telemetry,
                    health=self._health,
                    call_observer=lambda ok: self.status.record_call("text", ok),
                    reasoning_effort=self.options.reasoning_effort,
                )
                capabilities = ConversationCapabilityClient(
                    endpoint=self.options.management_endpoint,
                    approved_hosts=self.options.approved_hosts,
                    audience=self.options.management_audience,
                    credential=credential,
                    admission=admission,
                    utc_now=self._utc_now,
                    transport=self._capability_transport,
                    settlement_observer=observations,
                )
                language, voice = call_voice(
                    chosen,
                    named=permit.language,
                    picked=permit.voice,
                    otherwise=self.options.voice,
                )
                if slot.mode != "speech":
                    # The expected language is for calls only.
                    language = DEFAULT_LANGUAGE
                policy = ConversationPolicy(
                    slot=slot,
                    snapshot=snapshot,
                    admission=admission,
                    source=RecordSource.of(permit),
                    voice=voice if slot.mode == "speech" else None,
                )
                controller = ConversationExecutor(
                    policy=policy,
                    text_adapter=text,
                    # The voice of a simulated caller does no agent work.
                    capability_client=capabilities if caller is None else None,
                    utc_now=self._utc_now,
                    cleanup_observations=observations,
                    telemetry=telemetry,
                    speech_work_seconds=self.options.speech_work_seconds,
                    reasoning_effort=self.options.reasoning_effort,
                    transcription_wait_seconds=self.options.transcription_wait_seconds,
                    delegation_updates=self.options.voice_delegation_updates,
                    max_input_tokens=self.options.max_input_tokens,
                    live_model=self.options.live_model,
                    language=language,
                )
                self._sessions[slot.session_id] = controller
                if slot.mode == "speech" and caller is None:
                    await controller.prepare()
                if slot.mode == "speech":
                    live = GptLiveAdapter(
                        endpoint=self.options.live_endpoint,
                        approved_hosts=self.options.approved_hosts,
                        credential=credential,
                        admission=admission,
                        utc_now=self._utc_now,
                        voice=voice if caller is None else other_voice(voice),
                        deployment=self.options.live_deployment,
                        model=self.options.live_model,
                        socket_factory=self._live_socket_factory,
                        settlement_observer=observations,
                        telemetry=telemetry,
                        health=self._health,
                        call_observer=lambda ok: self.status.record_call("voice", ok),
                    )
                    controller.live_adapter = live

                    def words(model: LiveModel) -> str:
                        if caller is not None:
                            return voice_instructions(caller, model)
                        return live_instructions(
                            snapshot,
                            delegation_updates=self.options.voice_delegation_updates,
                            live_model=model,
                            language=language,
                        )

                    deployment, model = (
                        self.options.live_other_deployment,
                        self.options.live_other_model,
                    )
                    segment = await live.start(
                        slot,
                        instructions=words(self.options.live_model),
                        other=LiveVoice(deployment, model, words(model))
                        if deployment is not None and model is not None
                        else None,
                    )
                    controller.live_model = segment.model
                    controller.speech_segments = SpeechSegments(current=segment)
                policy.slot = await admission.mark_ready(slot.session_id, slot.owner_epoch)
                if controller.speech_segments is not None and caller is None:
                    # Output checks need a ready slot, so the first update follows `mark_ready`
                    # and comes before the greeting text, so it cannot cut the greeting (R5).
                    await controller.send_delegation_update()
                telemetry.event("test.admission", "success", mode=slot.mode, reason="ready")
                return controller
        except BaseException as error:
            if isinstance(error, AdmissionError) and error.code in {
                "manager_busy",
                "capacity_unavailable",
            }:
                # A refusal is expected under load, but an unexplained one hid a held slot.
                telemetry.event("test.admission", "failure", mode=permit.mode, reason="denied")
                telemetry.diagnostic(
                    "test.admission.failure",
                    mode=permit.mode,
                    error=type(error).__name__,
                    code=error.code,
                )
            if not isinstance(error, asyncio.CancelledError) and (
                not isinstance(error, AdmissionError)
                or error.code in {"configuration_unavailable", "test_runtime_unavailable"}
            ):
                telemetry.event("test.admission", "failure", mode=permit.mode, reason="unavailable")
                telemetry.diagnostic(
                    "test.admission.failure",
                    mode=permit.mode,
                    error=type(error).__name__,
                    code=error.args[0]
                    if isinstance(error, (PermissionError, AdmissionError))
                    else None,
                )
            if controller is not None:
                self._schedule_cleanup(controller, failure=start_failure(error))
            elif slot is not None:
                self._schedule_unstarted(slot, text, failure=start_failure(error))
            if isinstance(error, asyncio.CancelledError):
                raise
            if isinstance(error, AdmissionError):
                raise AdmissionError(error.code) from None
            no_model = any(adapter is not None and adapter.no_answer for adapter in (text, live))
            if no_model:
                telemetry.event(
                    "test.alert", "failure", mode=permit.mode, reason="service_unavailable"
                )
            raise AdmissionError(
                "service_unavailable" if no_model else "test_runtime_unavailable"
            ) from None
        finally:
            if current_task is not None:
                self._starting.discard(current_task)

    @asynccontextmanager
    async def running(self, telemetry: Telemetry) -> AsyncIterator[ConversationRuntime]:
        if self._used or self._running or telemetry is None:
            raise AdmissionError("test_runtime_unavailable")
        self._used = True
        deadline = asyncio.get_running_loop().time() + 10
        stop = asyncio.Event()
        refresh: asyncio.Task[None] | None = None
        recorder = self.recording.recorder
        try:
            async with asyncio.timeout_at(deadline):
                container = await self._container_factory(AUTHORITY_CONTAINER)
                repository = TestAdmissionRepository(container=container)
                try:
                    initial_authority = await repository.read(deadline=deadline)
                except AuthorityUnavailable:
                    # A fresh store has no authority yet; create-if-absent is safe to repeat.
                    initial_authority = await repository.initialize(
                        now=utc(self._utc_now()), deadline=deadline
                    )
                self.repository = repository
                self._credential = await self._credential_factory()
                if self._credential is None:
                    raise ValueError("explicit_runtime_credential_required")
                self._configuration = ConfigurationClient(
                    endpoint=self.options.management_endpoint,
                    audience=self.options.management_audience,
                    credential=self._credential,
                    cache=self.cache,
                    transport=self._configuration_transport,
                    monotonic=self._monotonic,
                )
                if not await self._configuration.refresh():
                    raise AdmissionError("test_runtime_unavailable")
                self.observations = CleanupObservations(
                    owner_id=self.owner_id, utc_now=self._utc_now
                )
                self.admission = TestAdmissionService(
                    repository=repository,
                    configuration=self.cache,
                    owner_id=self.owner_id,
                    utc_now=self._utc_now,
                    monotonic=self._monotonic,
                    max_clock_skew_seconds=self.options.max_clock_skew_seconds,
                    cleanup_verifier=ResourceCleanupVerifier(
                        observe=self.observations.observe, utc_now=self._utc_now
                    ),
                    settlement_observer=self.observations,
                    check_report=self._check_report,
                )
                self._telemetry = telemetry
                self._health = ModelHealth(telemetry, self._monotonic)
                for retained in initial_authority.authority.slots:
                    if retained.terminal_fence:
                        telemetry.event(
                            "test.cleanup", "failure", mode=retained.mode, reason="cleanup_pending"
                        )
                history_container = await self._container_factory(
                    self.options.text_history_container
                )
                self.history = TextHistoryRepository(
                    container=history_container,
                    ttl_seconds=self.options.text_history_ttl_seconds,
                    utc_now=self._utc_now,
                )
                self._history_probe = asyncio.create_task(self._probe_history(stop))
                self._release_sweep = asyncio.create_task(self._sweep_slots(stop))
                self._heartbeat = asyncio.create_task(self._heartbeats(stop))
                if isinstance(recorder, RecordingPool) and self.recording.refusal() is None:
                    # Optional capture must not make the conversation runtime unavailable.
                    with suppress(Exception):
                        recorder.open(
                            RecordingStore(recorder.endpoint, self._credential, telemetry),
                            telemetry,
                        )
                self._running = True
                refresh = asyncio.create_task(self._configuration.run(stop))
                if self.options.records_enabled:
                    self.records = RecordWriter(
                        self._record_store, utc_now=self._utc_now, telemetry=telemetry
                    )
                    self.records.start()
                    self.status.writer = self.records
                    if self.options.summaries_enabled:
                        self.summaries = ConversationSummaries(
                            self._judges,
                            self._record_store,
                            utc_now=self._utc_now,
                            telemetry=telemetry,
                        )
                self._load = asyncio.create_task(watch_load(lambda: len(self._sessions), telemetry))
        except Exception:
            if self._credential is not None:
                close = getattr(self._credential, "close", None)
                if callable(close):
                    try:
                        async with asyncio.timeout(10):
                            await close()
                    except Exception:
                        pass
            raise AdmissionError("test_runtime_unavailable") from None
        try:
            yield self
        finally:
            self._running = False
            self._stop.set()
            stop.set()
            if isinstance(recorder, RecordingPool):
                recorder.drain()
            if refresh is not None:
                refresh.cancel()
                await asyncio.gather(refresh, return_exceptions=True)
            for background in (
                self._history_probe,
                self._release_sweep,
                self._heartbeat,
                self._load,
            ):
                if background is not None:
                    background.cancel()
                    await asyncio.gather(background, return_exceptions=True)
            for controller in self._sessions.values():
                controller.fence()
            pending = tuple(task for task in self._starting if task is not asyncio.current_task())
            for task in pending:
                task.cancel()
            try:
                async with asyncio.timeout(10):
                    if pending:
                        await asyncio.gather(*pending, return_exceptions=True)
                    # A shutdown (SIGTERM) releases through the bounded close (R7.3).
                    await asyncio.gather(
                        *(
                            controller.close(failure="restart")
                            for controller in tuple(self._sessions.values())
                        ),
                        return_exceptions=True,
                    )
                    if self._cleanup_tasks:
                        await asyncio.gather(*tuple(self._cleanup_tasks), return_exceptions=True)
            finally:
                self._sessions.clear()
                if isinstance(recorder, RecordingPool):
                    with suppress(Exception):
                        await recorder.close()
                if self.summaries is not None:
                    await self.summaries.close()
                if self.records is not None:
                    self.status.writer = None
                    await self.records.close()
            if self._credential is not None:
                close = getattr(self._credential, "close", None)
                if callable(close):
                    async with asyncio.timeout(10):
                        await close()
