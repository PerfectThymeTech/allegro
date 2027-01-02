"""Strict browser-test control metadata; content and signed permits are never console state.

The models carry only identifiers, modes, digests, timestamps and status words between the
browser, the console state and the backend permit: a ticket request, the authenticate message,
the start permit (with the original startup budget and the actor and nonce keys) and the console
snapshot, plus the turn timing the backend sends. All are strict and frozen, reject unknown fields,
and keep serialized metadata under 8 KiB, so conversation text, audio and signed permits cannot end
up in console state.
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Mode = Literal["text", "speech"]
Language = Annotated[str, Field(pattern=r"^[A-Z][a-z]{1,31}$")]
VoiceId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("aware_test_time_required")
    return value.astimezone(UTC)


AwareTime = Annotated[datetime, AfterValidator(utc)]


class TestMetadata(BaseModel):
    __test__ = False
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, populate_by_name=True, hide_input_in_errors=True
    )

    @model_validator(mode="after")
    def bounded_metadata(self) -> Self:
        if len(self.model_dump_json(by_alias=True).encode("utf-8")) > 8192:
            raise ValueError("test_control_limit")
        return self


class RevisionChoice(TestMetadata):
    """What a tester picked: an earlier revision by its id, or "my draft", which names no one."""

    kind: Literal["published", "draft"]
    revision_id: Identifier | None = Field(default=None, alias="revisionId")

    @model_validator(mode="after")
    def published_by_id(self) -> Self:
        named = "revision_id" in self.model_fields_set
        if named != (self.kind == "published") or named and self.revision_id is None:
            raise ValueError("invalid_revision_choice")
        return self


class NamedRevision(TestMetadata):
    """The content of one test in its signed permit, with the hash the runtime compares."""

    id: Identifier
    fingerprint: Digest


class TicketRequest(TestMetadata):
    mode: Mode
    request_id: Identifier = Field(alias="requestId")
    record: bool = False
    voice: VoiceId | None = None
    language: Language | None = None
    revision: RevisionChoice | None = None
    # The call that this text test goes on with.
    conversation_id: Identifier | None = Field(default=None, alias="conversationId")

    @model_validator(mode="after")
    def speech_only(self) -> Self:
        if self.mode != "speech" and "record" in self.model_fields_set:
            raise ValueError("invalid_recording_choice")
        if "voice" in self.model_fields_set and (self.mode != "speech" or self.voice is None):
            raise ValueError("invalid_voice_choice")
        if "language" in self.model_fields_set and (self.mode != "speech" or self.language is None):
            raise ValueError("invalid_language_choice")
        if "revision" in self.model_fields_set and self.revision is None:
            raise ValueError("invalid_revision_choice")
        if "conversation_id" in self.model_fields_set and (
            self.conversation_id is None or self.mode != "text" or self.revision is None
        ):
            raise ValueError("invalid_conversation_choice")
        return self


class Authenticate(TestMetadata):
    type: Literal["authenticate"]
    permit: str = Field(min_length=1, max_length=6144, repr=False)
    request_id: Identifier = Field(alias="requestId")


class RecordingRequest(TestMetadata):
    model_config = ConfigDict(validate_by_name=False, validate_by_alias=True)
    v: int = Field(ge=1, le=1)
    requested: bool
    source: Literal["test_lab", "simulated_caller", "quality_run"]
    run_id: str | None = Field(
        default=None,
        alias="runId",
        pattern=r"^[0-9a-f]{32}$",
        exclude_if=lambda value: value is None,
    )
    # The person who started a simulated call; the permit's `actorId` only names the call itself.
    owner_id: Identifier | None = Field(
        default=None, alias="ownerId", exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def requested_source(self) -> Self:
        if not self.requested or (
            bool({"run_id", "owner_id"} & self.model_fields_set)
            if self.source == "test_lab"
            else self.run_id is None or self.owner_id is None
        ):
            raise ValueError("invalid_recording_request")
        return self


class StartPermit(TestMetadata):
    issuer: str = Field(alias="iss", min_length=1, max_length=512)
    audience: str = Field(alias="aud", min_length=1, max_length=512)
    issued_epoch: int = Field(alias="iat", ge=0)
    expires_epoch: int = Field(alias="exp", ge=0)
    issued_at: AwareTime = Field(alias="issuedAt")
    admission_started_at: AwareTime = Field(alias="admissionStartedAt")
    admission_deadline_utc: AwareTime = Field(alias="admissionDeadlineUtc")
    tenant_id: Identifier = Field(alias="tenantId")
    actor_id: Identifier = Field(alias="actorId")
    mode: Mode
    management_session_digest: Digest = Field(alias="managementSessionDigest")
    request_id: Identifier = Field(alias="requestId")
    nonce: Digest
    auth_expires_at: AwareTime = Field(alias="authExpiresAt")
    recording: RecordingRequest | None = Field(default=None, exclude_if=lambda value: value is None)
    # Only conversations of the evaluation carry it; without it: `console_test`.
    origin: Literal["quality_run", "simulated_caller"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    # Only a voice test carries it; without it: the voice of the published revision.
    voice: VoiceId | None = Field(default=None, exclude_if=lambda value: value is None)
    # Whoever starts a voice call may name its language; without it: `expectedLanguage`.
    language: Language | None = Field(default=None, exclude_if=lambda value: value is None)
    # Only the caller's side of a spoken simulated call carries it: the hash of its description.
    caller_sha256: Digest | None = Field(
        default=None, alias="callerSha256", exclude_if=lambda value: value is None
    )
    # A test with a choice and a run on a draft carry it; without it: the live revision.
    revision: NamedRevision | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def actor_key(self) -> str:
        return hashlib.sha256((self.tenant_id + "\0" + self.actor_id).encode("utf-8")).hexdigest()

    @property
    def nonce_digest(self) -> str:
        return hashlib.sha256(self.nonce.encode("ascii")).hexdigest()

    @model_validator(mode="after")
    def original_startup_budget(self) -> Self:
        if "recording" in self.model_fields_set and (
            self.mode != "speech" or self.recording is None
        ):
            raise ValueError("invalid_recording_request")
        if "origin" in self.model_fields_set and (
            self.origin is None or self.mode != "text" and self.origin != "simulated_caller"
        ):
            raise ValueError("invalid_permit_origin")
        if "caller_sha256" in self.model_fields_set and (
            self.caller_sha256 is None or self.mode != "speech" or self.origin is None
        ):
            raise ValueError("invalid_permit_caller")
        if "voice" in self.model_fields_set and (self.mode != "speech" or self.voice is None):
            raise ValueError("invalid_permit_voice")
        if "language" in self.model_fields_set and (self.mode != "speech" or self.language is None):
            raise ValueError("invalid_permit_language")
        if "revision" in self.model_fields_set and self.revision is None:
            raise ValueError("invalid_permit_revision")
        if (
            self.issued_epoch != int(self.issued_at.timestamp())
            or not 0 < self.expires_epoch - self.issued_epoch <= 30
            or self.expires_epoch > int(self.auth_expires_at.timestamp())
            or self.admission_deadline_utc != self.admission_started_at + timedelta(seconds=10)
            or not self.admission_started_at <= self.issued_at < self.admission_deadline_utc
            or self.auth_expires_at <= self.issued_at
        ):
            raise ValueError("invalid_start_permit_lifetime")
        return self


class TicketResponse(TestMetadata):
    permit: str = Field(min_length=1, max_length=6144, repr=False)
    mode: Mode
    request_id: Identifier = Field(alias="requestId")
    socket_path: Literal["/v1/console/sessions"] = Field(alias="socketPath")
    expires_at: AwareTime = Field(alias="expiresAt")
    admission_deadline_utc: AwareTime = Field(alias="admissionDeadlineUtc")


Milliseconds = Annotated[int, Field(ge=0, le=3_600_000)]
MAX_TIMING_BYTES = 4096


class TimingPart(TestMetadata):
    model_config = ConfigDict(validate_by_name=False, validate_by_alias=True)


class TimingPhase(TimingPart):
    kind: Literal[
        "received",
        "delegated",
        "agent",
        "tool",
        "reply",
        "end_of_turn",
        "agents",
        "speech_starts",
    ]
    id: Identifier | None
    start_ms: Milliseconds = Field(alias="startMs")
    duration_ms: Milliseconds = Field(alias="durationMs")
    ok: bool | None

    @model_validator(mode="after")
    def named_work_only(self) -> Self:
        if (self.id is not None) != (self.kind in {"agent", "tool"}) or (self.ok is not None) != (
            self.kind == "tool"
        ):
            raise ValueError("invalid_timing_phase")
        return self


class TimingHandover(TimingPart):
    source: Identifier = Field(alias="from")
    destination: Identifier = Field(alias="to")
    result: Literal[
        "applied", "refused_graph", "refused_stale", "refused_budget", "refused_step_limit"
    ]


class TimingLimits(TimingPart):
    used_ms: Milliseconds = Field(alias="usedMs")
    allowed_ms: Milliseconds = Field(alias="allowedMs")
    used_steps: int = Field(alias="usedSteps", ge=0)
    allowed_steps: int = Field(alias="allowedSteps", ge=0)


class TurnTiming(TimingPart):
    """Where the time of one turn went: ids, fixed words, flags and durations only."""

    mode: Mode
    message_id: Identifier | None = Field(alias="messageId")
    delegated: bool
    interrupted: bool
    estimated: bool
    truncated: bool
    total_ms: Milliseconds | None = Field(alias="totalMs")
    # Speech only: until the first sound, a remark or the answer. An older runtime leaves it out.
    first_sound_ms: Milliseconds | None = Field(default=None, alias="firstSoundMs")
    phases: list[TimingPhase] = Field(max_length=32)
    handovers: list[TimingHandover]
    limits: TimingLimits

    @model_validator(mode="after")
    def consistent_turn(self) -> Self:
        if (self.message_id is not None) != (self.mode == "text") or (
            self.total_ms is None
        ) != self.interrupted:
            raise ValueError("invalid_turn_timing")
        if "first_sound_ms" in self.model_fields_set and (
            self.mode != "speech"
            or (self.first_sound_ms is None) != (self.total_ms is None)
            or (self.first_sound_ms or 0) > (self.total_ms or 0)
        ):
            raise ValueError("invalid_first_sound")
        return self


def valid_turn_timing(value: Any, mode: Mode) -> bool:
    """Whether the console may pass on this `timing` of a test in that mode."""
    try:
        size = len(json.dumps(value, separators=(",", ":")).encode("utf-8"))
        return size <= MAX_TIMING_BYTES and TurnTiming.model_validate(value).mode == mode
    except ValueError:
        return False


class ConsoleSnapshot(TestMetadata):
    status: Literal[
        "idle",
        "permission",
        "starting",
        "ready",
        "stopping",
        "ended",
        "unavailable",
        "busy",
        "cleanup_pending",
    ] = "idle"
    mode: Mode = "text"
    session_id: Identifier | None = Field(default=None, alias="sessionId")
    revision_id: Identifier | None = Field(default=None, alias="revisionId")
    revision_number: int | None = Field(default=None, alias="revisionNumber", ge=1)
    # An id, not content: what a bug report names.
    conversation_id: Identifier | None = Field(default=None, alias="conversationId")
    # Only a voice picked for this test; the published voice is not told to every tester.
    voice: VoiceId | None = None
    # Only a language picked for this test.
    language: Language | None = None
    agent_id: Identifier | None = Field(default=None, alias="agentId")
    community_id: Identifier | None = Field(default=None, alias="communityId")
    generation: int = Field(default=1, ge=1, le=2**32 - 1)
    expires_at: AwareTime | None = Field(default=None, alias="expiresAt")
    idle_expires_at: AwareTime | None = Field(default=None, alias="idleExpiresAt")
    cleanup_status: Literal["active", "complete", "pending"] | None = Field(
        default=None, alias="cleanupStatus"
    )
    code: (
        Literal[
            "stopped",
            # The service ended a voice test after its goodbye (feature 008, FR-022).
            "inactivity",
            "time_limit",
            "ended_by_server",
            "service_unavailable",
            "manager_busy",
            "unavailable",
            "permission_denied",
            "invalid_input",
            "auth_expired",
            "idle_expired",
            "lifetime_expired",
            "protocol_error",
            "quota",
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def trusted_ready(self) -> Self:
        if self.status == "ready" and any(
            value is None
            for value in (
                self.session_id,
                self.revision_id,
                self.revision_number,
                self.agent_id,
                self.expires_at,
                self.idle_expires_at,
            )
        ):
            raise ValueError("trusted_ready_metadata_required")
        if (
            self.expires_at is not None
            and self.idle_expires_at is not None
            and self.idle_expires_at > self.expires_at
        ):
            raise ValueError("invalid_console_expiry")
        return self
