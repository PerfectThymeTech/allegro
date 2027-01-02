"""Immutable, validated snapshots of the published configuration and the cache that pins them.

Input: the revision document management serves; output: `RevisionSnapshot`s whose runtime
projection is hash-checked and bounded (16 KiB prompts, 4 KiB community descriptions, 1 KiB agent
descriptions, at most two transfer context fields). A snapshot is a policy projection, never the
current permission authority: management checks revocations on every capability call. A session
keeps the snapshot it started with.
"""

import hashlib
import json
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Final, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, JsonValue, field_validator

from caller_runtime.domain.ai_introduction import (
    valid_words,
    with_agent_rule,
    without_agent_rule,
    without_answer_request,
)
from caller_runtime.domain.visibility import CommunityVisibility
from caller_runtime.domain.voices import DEFAULT_LANGUAGE
from caller_runtime.services import modality_defaults

GRAPH_FIELDS = frozenset(
    {
        "schemaVersion",
        "agents",
        "communities",
        "relationships",
        "communityConnections",
        "tools",
        "mcpConnections",
    }
)
# Schema 2.1.0 additions; absent means the environment defaults.
OPTIONAL_GRAPH_FIELDS = frozenset({"conversationSettings"})
MAX_OUTPUT_TOKENS = 4096
IDLE_SECONDS = (30, 120)
ETAG = re.compile(r'^"[A-Za-z0-9_-]{1,128}"$')
Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")]
Name = Annotated[str, Field(min_length=1, max_length=128)]


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, hide_input_in_errors=True)


class _Assignment(_Strict):
    agentId: Identifier
    toolId: Identifier
    permittedActionNames: list[Name] = Field(min_length=1)
    allowedInputConstraints: dict[str, JsonValue]


def _bounded(limit: int) -> Callable[[str | None], str | None]:
    def check(value: str | None) -> str | None:
        if value is not None and (len(value.encode("utf-8")) > limit or "\x00" in value):
            raise ValueError("configuration_text_too_large")
        return value

    return check


# Schema 2.2.0 texts (FR-033): management resolves absent fields before it serves the projection.
Instructions = Annotated[str | None, AfterValidator(_bounded(12 * 1024))]
Layer = Annotated[str | None, AfterValidator(_bounded(8 * 1024))]
Addition = Annotated[str | None, AfterValidator(_bounded(4 * 1024))]
# Schema 2.3.0 (feature 007, FR-029): how an agent is described as a handover destination.
Description = Annotated[str | None, AfterValidator(_bounded(1024))]


def _one_line(value: str) -> str:
    if not valid_words(value):
        raise ValueError("invalid_introduction")
    return value


# Schema 2.4.0 (feature 604): an editor's own words for "your digital assistant".
Introduction = Annotated[str, AfterValidator(_one_line)]


def _chosen(value: str | None) -> str | None:
    if value is None:
        raise ValueError("invalid_agent_model")
    return value


# Schema 2.5.0 (feature 605): the agent uses the fast text model. Only an absent field, never a
# null one, stands for the strong model.
FastModel = Annotated[Literal["fast"] | None, AfterValidator(_chosen)]
COMPOSED_LIMIT = 36 * 1024
MODES: tuple[Literal["speech", "text"], ...] = ("speech", "text")


class _Agent(_Strict):
    agentId: Identifier
    name: Name
    prompt: str
    enabled: bool
    role: Literal["ordinary", "welcome", "routing", "goodbye"]
    communityId: Identifier | None
    capabilityAssignments: list[_Assignment]
    voiceAddition: Addition = None
    textAddition: Addition = None
    description: Description = None
    model: FastModel = None

    @field_validator("prompt")
    @classmethod
    def bounded_prompt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 16 * 1024:
            raise ValueError("agent_prompt_too_large")
        return value


class _Community(_Strict):
    communityId: Identifier
    name: Name
    routingDescription: str
    enabled: bool
    entryAgentId: Identifier
    routable: bool = True

    @field_validator("routingDescription")
    @classmethod
    def bounded_description(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 4 * 1024:
            raise ValueError("community_description_too_large")
        return value


class _Relationship(_Strict):
    relationshipId: Identifier
    sourceAgentId: Identifier
    targetAgentId: Identifier
    allowedContextFields: list[Literal["request_summary", "transfer_reason"]] = Field(max_length=2)


class _CommunityConnection(_Strict):
    connectionId: Identifier
    sourceCommunityId: Identifier
    targetCommunityId: Identifier
    allowedContextFields: list[Literal["request_summary", "transfer_reason"]] = Field(max_length=2)


class _ReviewedCapability(_Strict):
    actionName: Name
    inputSchema: dict[str, JsonValue]
    outputAllowlist: list[Name] = Field(min_length=1)
    effect: Literal["read_only"]
    classification: Literal["public"]
    # Schema 2.7.0: the text that an editor allowed for a tool from the console.
    description: str | None = Field(default=None, max_length=4096)


class _Tool(_Strict):
    toolId: Identifier
    name: Name
    description: str
    schemaVersion: Literal["1.0.0"]
    inputSchema: dict[str, JsonValue]
    outputAllowlist: list[Name] = Field(min_length=1)
    enabled: bool
    approvedDestinationRef: Identifier
    mcpConnectionId: Identifier | None = None
    effect: Literal["read_only"]
    classification: Literal["public"]


class _Connection(_Strict):
    connectionId: Identifier
    name: Name
    approvedEndpointRef: Identifier
    enabled: bool
    reviewedCapabilityCatalog: list[_ReviewedCapability]


VoiceId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
# Schema 2.6.0 (feature 606): the name of a language in the voice catalog, such as "German".
Language = Annotated[str, Field(pattern=r"^[A-Z][a-z]{1,31}$")]
# Schema 2.8.0 (feature 733): one line of text that neither starts nor ends with a space.
BRAND_LINE: Final = r"^[^\s\p{Cc}]([^\p{Cc}\u2028\u2029]*[^\s\p{Cc}])?$"


class _Pronunciation(_Strict):
    word: str = Field(max_length=40, pattern=BRAND_LINE)
    sayAs: str = Field(max_length=60, pattern=BRAND_LINE)
    language: Language | None = None


class _ConversationSettings(_Strict):
    # Only the form of a voice or a language is checked: one that left the catalog must not keep a
    # version from loading, or it would stop every conversation (feature 642).
    voice: VoiceId | None = None
    expectedLanguage: Language | None = None
    languageVoices: dict[Language, VoiceId] | None = Field(
        default=None, min_length=1, max_length=20
    )
    maxOutputTokens: int | None = Field(default=None, ge=1, le=MAX_OUTPUT_TOKENS)
    idleTimeoutSeconds: int | None = Field(default=None, ge=IDLE_SECONDS[0], le=IDLE_SECONDS[1])
    voiceInstructions: Instructions = None
    voicePlatformRules: Layer = None
    voiceGlobalPrompt: Layer = None
    textPlatformRules: Layer = None
    textGlobalPrompt: Layer = None
    quietHandover: bool | None = None
    announceAgentChanges: bool | None = None
    aiIntroduction: Introduction | None = None
    speakingStyle: str | None = Field(default=None, max_length=300, pattern=BRAND_LINE)
    pronunciations: list[_Pronunciation] | None = Field(default=None, min_length=1, max_length=50)


class _Revision(_Strict):
    id: Identifier
    organizationId: Literal["default"]
    schemaVersion: Literal[
        "2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.4.0", "2.5.0", "2.6.0", "2.7.0", "2.8.0"
    ]
    revisionNumber: int = Field(ge=1)
    createdAt: datetime
    createdBy: Identifier
    graphHash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policyHash: str = Field(pattern=r"^[0-9a-f]{64}$")
    agents: list[_Agent] = Field(max_length=200)
    communities: list[_Community] = Field(max_length=50)
    relationships: list[_Relationship] = Field(max_length=1000)
    communityConnections: list[_CommunityConnection] = Field(max_length=1000)
    tools: list[_Tool] = Field(max_length=256)
    mcpConnections: list[_Connection] = Field(max_length=128)
    conversationSettings: _ConversationSettings | None = None


def encoded(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def compose_instructions(
    graph: dict[str, Any],
    agent: dict[str, Any],
    mode: Literal["speech", "text"],
    language: str = DEFAULT_LANGUAGE,
) -> str:
    """A working agent's instructions for one modality, blank-line separated and without empty
    parts: platform rules, global prompt, prompt, addition (FR-026). A projection from slice 1
    management carries no layers, so the runtime's shipped platform rules stand in. With
    `announceAgentChanges` the announce rule follows the platform rules (feature 007), and in voice
    a line that there are no progress reports, when one of the texts asks for them (feature 582).
    Shipped voice rules start in the language of the call (feature 606). The fixed line about being
    an AI ends the platform rules, also empty ones (feature 604)."""
    settings = graph.get("conversationSettings") or {}
    prefix = "voice" if mode == "speech" else "text"
    rules = settings.get(prefix + "PlatformRules")
    if rules is None:
        rules = (
            modality_defaults.VOICE_PLATFORM_RULES
            if mode == "speech"
            else modality_defaults.TEXT_PLATFORM_RULES
        )
    if mode == "speech" and language != DEFAULT_LANGUAGE:
        digest = hashlib.sha256(rules.encode("utf-8")).hexdigest()
        if digest in modality_defaults.SHIPPED_VOICE_RULES_HASHES:
            rules = modality_defaults.starting_in(rules, language)
    if settings.get("announceAgentChanges") is True:
        rules = rules + "\n" + modality_defaults.ANNOUNCE_RULE
    parts = [
        rules,
        settings.get(prefix + "GlobalPrompt") or "",
        str(agent["prompt"]),
        agent.get(prefix + "Addition") or "",
    ]
    if any("report_progress" in part for part in parts):
        parts[0] += "\n" + (
            modality_defaults.NO_PROGRESS_RULE
            if mode == "speech"
            else modality_defaults.NO_PROGRESS_TEXT_RULE
        )
    parts[0] = with_agent_rule(parts[0])
    return "\n\n".join(part for part in parts if part.strip())


# The last sentence of the instructions while a request runs, for an agent that got it from another
# one, and for the steps that are kept for the answer (feature 659).
PASSED_ON = (
    "Another agent already had this request and passed it on: don't hand the same part of it back, "
    "and if no other agent clearly fits, say what you can't do and what you can."
)
ANSWER_NOW = "Answer the caller now: this request can't go to another agent any more."
ANSWER_NOW_PASSED_ON = (
    "Answer the caller now: this request can't go to another agent any more, and you can't use a "
    "tool for it. Say what you can't do and what you can."
)
# Before those, for the agents in a call: the voice speaks before the answer is there. The note
# also says how to read a number that the caller says twice (feature 705).
ALREADY_SAID = (
    'Whatever "[Voice assistant, spoken]" already said in reply to the caller\'s current request '
    "counts as said: don't repeat it. If the caller asks whether they talk to a person, say once "
    "that you are an AI, unless the voice already said so in reply (a greeting doesn't count), and "
    "answer the rest. If nothing is left, ask in a few words how you can help. "
    'A number said in full and then digit by digit is one number: "fifty, five zero" is 50, not '
    "550. If the two don't match, first ask once which is meant; after a correction, only the "
    "corrected number counts."
)
REQUEST_NOTES = (PASSED_ON, ANSWER_NOW, ANSWER_NOW_PASSED_ON, ALREADY_SAID)


def instructions_fit(instructions: str) -> bool:
    """Whether composed instructions are within the limit. The line about progress reports, the
    fixed line, the request about being an AI and the notes on a running request come on top, so a
    published version at the limit still works. The name of the language that a call starts in
    doesn't count either."""
    for note in REQUEST_NOTES:
        instructions = instructions.removesuffix("\n\n" + note)
    published = without_agent_rule(without_answer_request(instructions))
    for added in (modality_defaults.NO_PROGRESS_RULE, modality_defaults.NO_PROGRESS_TEXT_RULE):
        published = published.replace("\n" + added, "", 1)
    published = re.sub(r"Start in [A-Z][a-z]+\.", "Start in .", published, count=1)
    return len(published.encode()) <= COMPOSED_LIMIT


@dataclass(frozen=True, slots=True)
class RevisionSnapshot:
    revision_id: str
    revision_number: int
    graph_hash: str
    policy_hash: str
    schema_version: str
    etag: str
    _content: bytes = field(repr=False)

    @classmethod
    def validate(cls, document: dict[str, Any], *, etag: str) -> RevisionSnapshot:
        try:
            if not isinstance(etag, str) or not ETAG.fullmatch(etag):
                raise ValueError("invalid_configuration_etag")
            content = encoded(document)
            if len(content) > 512 * 1024:
                raise ValueError("oversized_configuration")
            model = _Revision.model_validate_json(content)
            if model.createdAt.tzinfo is None or model.createdAt.utcoffset() is None:
                raise ValueError("invalid_revision_time")
            detached: dict[str, Any] = json.loads(content)
            graph = {key: detached[key] for key in GRAPH_FIELDS} | {
                key: detached[key] for key in OPTIONAL_GRAPH_FIELDS if key in detached
            }
            if hashlib.sha256(encoded(graph)).hexdigest() != model.policyHash:
                raise ValueError("invalid_configuration_hash")
            if len(model.relationships) + len(model.communityConnections) > 1000:
                raise ValueError("configuration_connection_limit")
            agents = {agent.agentId: agent for agent in model.agents}
            communities = {community.communityId: community for community in model.communities}
            if len({edge.relationshipId for edge in model.relationships}) != len(
                model.relationships
            ):
                raise ValueError("duplicate_configuration_relationship")
            for edge in model.relationships:
                source_agent = agents.get(edge.sourceAgentId)
                target_agent = agents.get(edge.targetAgentId)
                if (
                    source_agent is None
                    or target_agent is None
                    or source_agent.role != "ordinary"
                    or target_agent.role != "ordinary"
                    or source_agent.communityId != target_agent.communityId
                ):
                    raise ValueError("invalid_configuration_relationship")
            community_pairs: set[tuple[str, str]] = set()
            community_edge_ids: set[str] = set()
            for community_edge in model.communityConnections:
                pair = (community_edge.sourceCommunityId, community_edge.targetCommunityId)
                if (
                    pair[0] not in communities
                    or pair[1] not in communities
                    or pair[0] == pair[1]
                    or pair in community_pairs
                    or community_edge.connectionId in community_edge_ids
                    or len(community_edge.allowedContextFields)
                    != len(set(community_edge.allowedContextFields))
                ):
                    raise ValueError("invalid_configuration_community_connection")
                community_pairs.add(pair)
                community_edge_ids.add(community_edge.connectionId)
            tools = {tool.toolId: tool for tool in model.tools}
            connections = {
                connection.connectionId: connection for connection in model.mcpConnections
            }
            if len(tools) != len(model.tools) or len(connections) != len(model.mcpConnections):
                raise ValueError("duplicate_configuration_catalog")
            if any(
                tool.mcpConnectionId is not None and tool.mcpConnectionId not in connections
                for tool in model.tools
            ):
                raise ValueError("unknown_configuration_connection")
            for agent in model.agents:
                if agent.role != "ordinary" and agent.capabilityAssignments:
                    raise ValueError("protected_capability_assignment")
                if any(
                    not instructions_fit(compose_instructions(detached, agent.model_dump(), mode))
                    for mode in MODES
                ):
                    raise ValueError("configuration_text_too_large")
                if (
                    sum(len(item.permittedActionNames) for item in agent.capabilityAssignments)
                    > 128
                ):
                    raise ValueError("configuration_effective_tool_limit")
                seen = set()
                for assignment in agent.capabilityAssignments:
                    if (
                        assignment.agentId != agent.agentId
                        or assignment.toolId not in tools
                        or assignment.toolId in seen
                        or len(assignment.permittedActionNames)
                        != len(set(assignment.permittedActionNames))
                    ):
                        raise ValueError("invalid_configuration_assignment")
                    seen.add(assignment.toolId)
            visibility = CommunityVisibility(graph | {"revisionId": model.id})
            for community in model.communities:
                if community.enabled:
                    visibility.view_for(community.entryAgentId)
            return cls(
                revision_id=model.id,
                revision_number=model.revisionNumber,
                graph_hash=model.graphHash,
                policy_hash=model.policyHash,
                schema_version=model.schemaVersion,
                etag=etag,
                _content=content,
            )
        except KeyError, TypeError, ValueError, PermissionError, RecursionError:
            raise ValueError("invalid_configuration_snapshot") from None

    def for_runtime(self) -> dict[str, Any]:
        """Detached trusted orchestration graph; never give this full graph to an agent."""
        document: dict[str, Any] = json.loads(self._content)
        return (
            {key: document[key] for key in GRAPH_FIELDS}
            | {key: document[key] for key in OPTIONAL_GRAPH_FIELDS if key in document}
            | {"revisionId": self.revision_id}
        )

    def conversation_settings(self) -> dict[str, Any]:
        """Published per-conversation values; an absent key means the environment default."""
        settings: dict[str, Any] = json.loads(self._content).get("conversationSettings") or {}
        return {key: value for key, value in settings.items() if value is not None}

    @property
    def available(self) -> bool:
        """Whether a session can start on it: at least one community is enabled."""
        return any(
            community["enabled"] is True for community in json.loads(self._content)["communities"]
        )

    def routable(self, community_id: str) -> bool:
        for community in json.loads(self._content)["communities"]:
            if community["communityId"] == community_id:
                return community.get("routable", True) is True
        return False

    def view_for(self, agent_id: str) -> dict[str, Any]:
        return CommunityVisibility(self.for_runtime()).view_for(agent_id)


class RevisionCache:
    def __init__(self, *, monotonic: Callable[[], float] = time.monotonic) -> None:
        self._current: RevisionSnapshot | None = None
        self._monotonic = monotonic
        self._validated_at: float | None = None

    @property
    def current(self) -> RevisionSnapshot | None:
        return self._current

    def _observation_time(self, validated_at: float | None) -> float:
        now = self._monotonic()
        observed = now if validated_at is None else validated_at
        if (
            not math.isfinite(now)
            or not math.isfinite(observed)
            or observed > now
            or (self._validated_at is not None and observed < self._validated_at)
        ):
            raise ValueError("invalid_configuration_clock")
        return observed

    def install(
        self, document: dict[str, Any], *, etag: str, validated_at: float | None = None
    ) -> RevisionSnapshot:
        observed = self._observation_time(validated_at)
        candidate = RevisionSnapshot.validate(document, etag=etag)
        previous = self._current
        if previous is not None:
            if (
                candidate.revision_number < previous.revision_number
                or (
                    candidate.revision_number == previous.revision_number
                    and (
                        candidate.revision_id != previous.revision_id
                        or candidate._content != previous._content
                    )
                )
                or (
                    candidate.revision_id == previous.revision_id
                    and candidate._content != previous._content
                )
            ):
                raise ValueError("configuration_revision_conflict")
        self._current = candidate
        self._validated_at = observed
        return candidate

    def revalidate(self, snapshot: RevisionSnapshot, *, validated_at: float | None = None) -> None:
        if snapshot is not self._current:
            raise ValueError("configuration_revision_conflict")
        self._validated_at = self._observation_time(validated_at)

    def pin(self) -> RevisionSnapshot:
        now = self._monotonic()
        if (
            self._current is None
            or self._validated_at is None
            or not math.isfinite(now)
            or not 0 <= now - self._validated_at < 30
        ):
            raise PermissionError("configuration_unavailable")
        if not self._current.available:
            raise PermissionError("configuration_unavailable")
        return self._current
