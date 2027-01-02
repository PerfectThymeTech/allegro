"""Conversation metadata, independent of transcript and admission storage.

The only content is the optional summary of a finished conversation.
"""

from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import Field, PlainSerializer, PrivateAttr, model_validator

from caller_runtime.domain.conversation import AwareTime, Identifier, Metadata, TurnOrder
from caller_runtime.domain.latency import Latency
from caller_runtime.domain.shared_history import HandoverPath, HandoverReason
from caller_runtime.domain.summary import Summary

Channel = Literal["text", "voice"]
Origin = Literal["console_test", "simulated_caller", "quality_run", "production"]
Count = Annotated[int, Field(ge=0, le=2**63 - 1)]
# Cosmos sorts timestamps lexically, including those exactly on a second boundary.
RecordTime = Annotated[
    AwareTime,
    PlainSerializer(
        lambda t: t.isoformat(timespec="microseconds").replace("+00:00", "Z"),
        return_type=str,
        when_used="json",
    ),
]
MAX_ROWS = 256
MAX_DOCUMENT_BYTES = 32 * 1024
# Reserve space for nine revision pairs, all mutable ids, counters, lifecycle and storage fields.
DETAIL_BYTES = MAX_DOCUMENT_BYTES - 5 * 1024
# New rows leave room for the latency of turns. Rows stored before it existed can use more.
ROW_BYTES = DETAIL_BYTES - 1024


def validate_linkage(origin: Origin, run_id: str | None, item_id: str | None) -> None:
    if origin not in ("simulated_caller", "quality_run") and (
        run_id is not None or item_id is not None
    ):
        raise ValueError("record_linkage_not_allowed")


class Handover(Metadata):
    from_agent_id: Identifier = Field(alias="fromAgentId")
    to_agent_id: Identifier = Field(alias="toAgentId")
    community_id: Identifier | None = Field(alias="communityId")
    path: HandoverPath
    result: HandoverReason
    offset_ms: Count = Field(alias="offsetMs")


ToolOutcome = Literal["ok", "error", "timeout", "denied"]


class ToolCall(Metadata):
    tool_id: Identifier = Field(alias="toolId")
    action_name: str = Field(alias="actionName", min_length=1, max_length=128)
    offset_ms: Count = Field(alias="offsetMs")
    duration_ms: Count = Field(alias="durationMs")
    outcome: ToolOutcome


Failure = Literal[
    "lost_client",
    "unauthorized",
    "forbidden",
    "settings_not_supported",
    "limit_exceeded",
    "capacity_unavailable",
    "invalid_request",
    "upstream_unavailable",
    "internal_error",
]
EndReason = (
    Failure
    | Literal[
        "stopped",
        "inactivity",
        "time_limit",
        "ended_by_server",
        "service_unavailable",
        "goodbye",
        "idle",
        "runtime_restart",
    ]
)
Outcome = Literal[
    "error", "tool_timeout", "ended_at_routing", "caller_left", "resolved", "unresolved"
]


class FailedTurn(Metadata):
    offset_ms: Count = Field(alias="offsetMs")
    code: Failure


class Facts(Metadata):
    failed: bool = False
    tool_timeout: bool = False
    routed_goodbye: bool = False
    community_answer: bool = False
    last_answer: bool = False
    working: bool = False

    def outcome(self, reason: EndReason) -> Outcome:
        if self.failed or reason not in (
            "stopped",
            "inactivity",
            "time_limit",
            "ended_by_server",
            "goodbye",
            "idle",
        ):
            return "error"
        if self.tool_timeout:
            return "tool_timeout"
        if self.routed_goodbye and not self.community_answer:
            return "ended_at_routing"
        if reason in ("stopped", "inactivity", "idle") and (
            self.working or not self.community_answer
        ):
            return "caller_left"
        if self.last_answer:
            return "resolved"
        return "unresolved"


def milliseconds(start: datetime, end: datetime) -> int:
    return max(0, (end - start) // timedelta(milliseconds=1))


def _row_bytes(row: Metadata | int) -> int:
    if isinstance(row, int):
        return len(str(row))
    return len(row.model_dump_json(by_alias=True).encode())


class Revision(Metadata):
    id: Identifier
    number: int = Field(ge=1, le=2**63 - 1)


class RevisionUse(Metadata):
    at: RecordTime
    nonce: str = Field(pattern="^(?:[0-9a-f]{32})?$")
    ordered: bool = Field(default=False, exclude_if=lambda v: not v)

    def recency(self) -> tuple[bool, str, datetime, str]:
        # Legacy uses precede the rollout and keep their original time/UUID order.
        return self.ordered, self.nonce if self.ordered else "", self.at, self.nonce


class Position(Metadata):
    id: Identifier
    started_at: RecordTime = Field(alias="startedAt")
    channels: tuple[Channel]
    current_agent_id: Identifier = Field(alias="currentAgentId")
    current_community_id: Identifier | None = Field(alias="currentCommunityId")


class RecordSummary(Position):
    """Lifecycle and counters needed for aggregates without fetching event rows."""

    schema_version: Literal["1.0.0"] = Field(default="1.0.0", alias="schemaVersion")
    origin: Origin
    first_community_id: Identifier | None = Field(alias="firstCommunityId")
    switch_count: int = Field(default=0, alias="switchCount", ge=0, le=0)
    interrupt_count: Count = Field(default=0, alias="interruptCount")
    latency: Latency | None = Field(default=None, exclude_if=lambda v: v is None)
    status: Literal["active", "ended"] = "active"
    last_checkpoint_at: RecordTime = Field(alias="lastCheckpointAt")
    last_reply_at: RecordTime | None = Field(default=None, alias="lastReplyAt")
    running: bool = True
    idle_seconds: int = Field(alias="idleSeconds", ge=30, le=120)
    due_at: RecordTime = Field(alias="dueAt")
    active_since: RecordTime = Field(alias="activeSince")
    sum_previous_active_ms: Count = Field(default=0, alias="sumPreviousActiveMs")
    facts: Facts = Facts()
    ended_at: RecordTime | None = Field(
        default=None, alias="endedAt", exclude_if=lambda v: v is None
    )
    length_seconds: float | None = Field(
        default=None, alias="lengthSeconds", ge=0, exclude_if=lambda v: v is None
    )
    end_reason: EndReason | None = Field(
        default=None, alias="endReason", exclude_if=lambda v: v is None
    )
    outcome: Outcome | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def validate_lifecycle(self) -> Self:
        if self.channels == ("text",) and self.interrupt_count:
            raise ValueError("voice_event_on_text")
        if not self.started_at <= self.active_since <= self.last_checkpoint_at:
            raise ValueError("invalid_record_interval")
        if self.status == "ended":
            if (
                self.running
                or self.ended_at is None
                or self.ended_at < self.last_checkpoint_at
                or self.end_reason is None
                or self.outcome != self.facts.outcome(self.end_reason)
                or self.length_seconds != self.elapsed_ms(self.ended_at) / 1000
            ):
                raise ValueError("invalid_record_end")
        else:
            if any(
                v is not None
                for v in (self.ended_at, self.length_seconds, self.end_reason, self.outcome)
            ):
                raise ValueError("unexpected_record_end")
            if self.running:
                due = self.last_checkpoint_at + timedelta(seconds=30)
            elif (
                self.channels == ("text",)
                and self.last_reply_at is not None
                and self.last_reply_at >= self.last_checkpoint_at
            ):
                due = self.last_reply_at + timedelta(seconds=self.idle_seconds)
            else:
                raise ValueError("invalid_waiting_record")
            if self.due_at != due:
                raise ValueError("invalid_record_deadline")
        return self

    def elapsed_ms(self, at: datetime) -> int:
        return self.sum_previous_active_ms + milliseconds(self.active_since, self.ended_at or at)

    def finish(self, at: datetime, reason: EndReason, facts: Facts) -> Self:
        if self.status == "ended":
            return self
        at = max(at, self.last_checkpoint_at)
        return self.model_copy(
            update={
                "running": False,
                "status": "ended",
                "ended_at": at,
                "end_reason": reason,
                "length_seconds": self.elapsed_ms(at) / 1000,
                "facts": facts,
                "outcome": facts.outcome(reason),
                "last_reply_at": at if reason == "goodbye" else self.last_reply_at,
            }
        )

    def effective(self, now: datetime) -> Self:
        if self.status == "ended" or now < self.due_at:
            return self
        if self.running:
            return self.finish(self.last_checkpoint_at, "runtime_restart", self.facts)
        assert self.last_reply_at is not None
        return self.finish(self.last_reply_at, "idle", self.facts)


class IdleBoundary(Metadata):
    since: RecordTime
    reply: RecordTime
    floor: RecordTime | None


class RestartBoundary(Metadata):
    since: RecordTime
    checkpoint: RecordTime
    floor: RecordTime | None
    turn_id: TurnOrder = Field(alias="turnId")


class Record(RecordSummary):
    run_id: Identifier | None = Field(default=None, alias="runId", exclude_if=lambda x: x is None)
    item_id: Identifier | None = Field(default=None, alias="itemId", exclude_if=lambda x: x is None)
    revision: Revision
    revisions_used: tuple[Revision, ...] = Field(alias="revisionsUsed", min_length=1, max_length=8)
    revision_uses: tuple[RevisionUse, ...] = Field(default=(), max_length=7, alias="revisionUses")
    entry_agent_id: Identifier = Field(alias="entryAgentId")
    # The voice that answered a call (feature 606).
    voice: str | None = Field(
        default=None, pattern=r"^[a-z][a-z0-9_-]{0,63}$", exclude_if=lambda x: x is None
    )
    # The other entry of a call that went on by text (feature 121).
    linked_id: Identifier | None = Field(
        default=None, alias="linkedId", exclude_if=lambda x: x is None
    )
    first_community_offset_ms: Count | None = Field(default=None, alias="firstCommunityOffsetMs")
    first_community_order: TurnOrder | None = Field(
        default=None, alias="firstCommunityOrder", exclude_if=lambda v: v is None
    )
    handovers: tuple[Handover, ...] = Field(default=(), max_length=MAX_ROWS)
    tool_calls: tuple[ToolCall, ...] = Field(default=(), alias="toolCalls", max_length=MAX_ROWS)
    interrupt_offsets_ms: tuple[Count, ...] = Field(
        default=(), alias="interruptOffsetsMs", max_length=MAX_ROWS
    )
    failed_turns: tuple[FailedTurn, ...] = Field(
        default=(), alias="failedTurns", max_length=MAX_ROWS
    )
    reopen_offsets_ms: tuple[Count, ...] = Field(
        default=(), alias="reopenOffsetsMs", max_length=MAX_ROWS
    )
    switches: tuple[()] = ()
    handover_count: Count = Field(default=0, alias="handoverCount")
    tool_call_count: Count = Field(default=0, alias="toolCallCount")
    failed_turn_count: Count = Field(default=0, alias="failedTurnCount")
    reopen_count: Count = Field(default=0, alias="reopenCount")
    truncated: bool = False
    turn_at: RecordTime = Field(alias="turnAt")
    turn_id: str = Field(default="", alias="turnId", pattern="^(?:[0-9a-f]{32})?$")
    ordered: bool = Field(default=False, exclude_if=lambda v: not v)
    sequence: Count = 0
    recent: tuple[Annotated[str, Field(pattern="^[0-9a-f]{32}$")], ...] = Field(
        default=(), max_length=16
    )
    periodic_at: RecordTime | None = Field(default=None, alias="periodicAt")
    reopen_floor: RecordTime | None = Field(
        default=None, alias="reopenFloor", exclude_if=lambda v: v is None
    )
    prior_idle: IdleBoundary | None = Field(
        default=None, alias="priorIdle", exclude_if=lambda v: v is None
    )
    prior_restart: RestartBoundary | None = Field(
        default=None, alias="priorRestart", exclude_if=lambda v: v is None
    )
    # It belongs to the last end, so going on with the conversation removes it.
    summary: Summary | None = Field(default=None, exclude_if=lambda v: v is None)
    _detail_bytes: int = PrivateAttr(default=0)

    def checkpoint(self, at: datetime) -> Self:
        if not self.running or at < self.last_checkpoint_at:
            return self
        return self.model_copy(
            update={"last_checkpoint_at": at, "due_at": at + timedelta(seconds=30)}
        )

    def wait(self, at: datetime, facts: Facts, *, failure: Failure | None = None) -> Self:
        if not self.running or self.channels != ("text",):
            return self
        at = max(at, self.last_checkpoint_at)
        record = self
        if failure is not None:
            record = self.add_failure(
                FailedTurn(offsetMs=milliseconds(self.started_at, at), code=failure)
            )
        return record.model_copy(
            update={
                "running": False,
                "last_reply_at": at,
                "due_at": at + timedelta(seconds=self.idle_seconds),
                "facts": facts.model_copy(update={"failed": failure is not None}),
            }
        )

    def resume(
        self,
        at: datetime,
        revision: Revision,
        idle_seconds: int,
        *,
        nonce: str = "",
        ordered: bool = False,
    ) -> Self:
        if self.channels != ("text",) or self.end_reason == "goodbye":
            return self
        record = self.effective(at).use_revision(revision, at=at, nonce=nonce, ordered=ordered)
        at = max(at, record.last_checkpoint_at, record.last_reply_at or record.started_at)
        if record.ended_at is not None and at >= record.due_at:
            record = record.add_reopen(milliseconds(record.started_at, at)).model_copy(
                update={
                    "active_since": at,
                    "reopen_floor": record.due_at,
                    "prior_idle": IdleBoundary(
                        since=record.active_since, reply=record.ended_at, floor=record.reopen_floor
                    )
                    if record.end_reason == "idle"
                    else None,
                    "prior_restart": RestartBoundary(
                        since=record.active_since,
                        checkpoint=record.last_checkpoint_at,
                        floor=record.reopen_floor,
                        turnId=record.turn_id,
                    )
                    if record.end_reason == "runtime_restart" and record.turn_id
                    else None,
                    "sum_previous_active_ms": record.elapsed_ms(record.ended_at),
                }
            )
        # A sweep may have committed before a turn admitted inside the previous interval.
        return record.model_copy(
            update={
                "status": "active",
                "running": True,
                "idle_seconds": idle_seconds,
                "ended_at": None,
                "end_reason": None,
                "length_seconds": None,
                "outcome": None,
                "facts": Facts(community_answer=record.facts.community_answer),
                "summary": None,
            }
        ).checkpoint(at)

    def reconcile_reopen(
        self,
        admitted: datetime,
        *,
        completed: datetime | None = None,
        checkpoint: datetime | None = None,
        idle_seconds: int = 0,
        nonce: str = "",
    ) -> Self:
        """Correct only the most recent split using the predecessor's event time."""
        if (
            self.reopen_floor is None
            or admitted >= self.active_since
            or self.end_reason == "goodbye"
        ):
            return self
        offsets = self.reopen_offsets_ms
        retained = bool(offsets) and len(offsets) == self.reopen_count
        if checkpoint is not None and (self.prior_restart is None or admitted >= self.reopen_floor):
            return self
        if admitted < self.reopen_floor:
            prior = self.prior_idle
            evidence = checkpoint or completed
            if evidence is None:
                return self
            if self.prior_restart is not None:
                # Evidence belongs to the running turn, which can have started
                # before its last checkpoint. Only that turn can repair this split.
                boundary = self.prior_restart
                if (
                    nonce != boundary.turn_id
                    or not boundary.checkpoint <= evidence < self.reopen_floor
                    or checkpoint == boundary.checkpoint
                ):
                    return self
                prior = IdleBoundary(
                    since=boundary.since, reply=boundary.checkpoint, floor=boundary.floor
                )
            elif prior is None or not prior.reply <= admitted <= evidence:
                return self
            due = evidence + timedelta(seconds=30 if checkpoint is not None else idle_seconds)
            previous = self.sum_previous_active_ms - milliseconds(prior.since, prior.reply)
            if due <= self.active_since:
                # The gap was real, but the previous active span lasted longer.
                next_restart = (
                    self.prior_restart.model_copy(update={"checkpoint": checkpoint})
                    if self.prior_restart and checkpoint is not None
                    else None
                )
                corrected = self.model_copy(
                    update={
                        "prior_idle": prior.model_copy(update={"reply": evidence})
                        if next_restart is None
                        else None,
                        "prior_restart": next_restart,
                        "reopen_floor": due,
                        "sum_previous_active_ms": previous + milliseconds(prior.since, evidence),
                    }
                )
            else:
                corrected = self.model_copy(
                    update={
                        "active_since": prior.since,
                        "reopen_floor": prior.floor,
                        "sum_previous_active_ms": previous,
                        "reopen_count": self.reopen_count - 1,
                        "prior_idle": None,
                        "prior_restart": None,
                    }
                )
                if retained:
                    corrected = corrected.model_copy(update={"reopen_offsets_ms": offsets[:-1]})
                    corrected._detail_bytes -= _row_bytes(offsets[-1]) + (len(offsets) > 1)
        else:
            corrected = self.model_copy(update={"active_since": admitted})
            if retained:
                offset = milliseconds(self.started_at, admitted)
                corrected = corrected.model_copy(
                    update={"reopen_offsets_ms": (*offsets[:-1], offset)}
                )
                corrected._detail_bytes += _row_bytes(offset) - _row_bytes(offsets[-1])
        if self.ended_at is not None:
            corrected = corrected.model_copy(
                update={"length_seconds": corrected.elapsed_ms(self.ended_at) / 1000}
            )
        return corrected

    @model_validator(mode="after")
    def validate_details(self) -> Self:
        if self.first_community_order is not None and (
            self.channels != ("text",)
            or self.first_community_id is None
            or self.first_community_offset_ms is None
        ):
            raise ValueError("invalid_first_community_order")
        prior = self.prior_idle
        restart = self.prior_restart
        if restart is not None and (
            prior is not None
            or self.reopen_floor != restart.checkpoint + timedelta(seconds=30)
            or not self.started_at <= restart.since <= restart.checkpoint
            or milliseconds(restart.since, restart.checkpoint) > self.sum_previous_active_ms
            or (restart.floor is not None and not self.started_at <= restart.floor <= restart.since)
        ):
            raise ValueError("invalid_restart_boundary")
        if prior is not None and (
            self.reopen_floor is None
            or not self.started_at <= prior.since <= prior.reply < self.reopen_floor
            or milliseconds(prior.since, prior.reply) > self.sum_previous_active_ms
            or (prior.floor is not None and not self.started_at <= prior.floor <= prior.since)
        ):
            raise ValueError("invalid_idle_boundary")
        if self.reopen_floor is not None and (
            not self.reopen_count or not self.started_at <= self.reopen_floor <= self.active_since
        ):
            raise ValueError("invalid_reopen_floor")
        if self.channels == ("voice",) and (self.failed_turn_count or self.reopen_count):
            raise ValueError("text_event_on_voice")
        size = 0
        for rows, count in (
            (self.handovers, self.handover_count),
            (self.tool_calls, self.tool_call_count),
            (self.interrupt_offsets_ms, self.interrupt_count),
            (self.failed_turns, self.failed_turn_count),
            (self.reopen_offsets_ms, self.reopen_count),
        ):
            if len(rows) > count or (len(rows) != count and not self.truncated):
                raise ValueError("invalid_record_count")
            if rows:
                size += sum(_row_bytes(row) for row in rows) + len(rows) - 1
        if self._rows() > MAX_ROWS or size > DETAIL_BYTES:
            raise ValueError("record_details_too_large")
        self._detail_bytes = size
        return self

    def _rows(self) -> int:
        return (
            len(self.handovers)
            + len(self.tool_calls)
            + len(self.interrupt_offsets_ms)
            + len(self.failed_turns)
            + len(self.reopen_offsets_ms)
        )

    def _append(self, field: str, counter: str, row: Metadata | int, **updates: Any) -> Self:
        rows = getattr(self, field)
        count = getattr(self, counter)
        if count == 2**63 - 1:
            raise ValueError("record_count_overflow")
        updates[counter] = count + 1
        retained = self._rows()
        total = (
            self.handover_count
            + self.tool_call_count
            + self.interrupt_count
            + self.failed_turn_count
            + self.reopen_count
        )
        # Revision eviction also sets truncated, but only a lost detail row stops capture.
        if retained == MAX_ROWS or retained < total:
            return self.model_copy(update={**updates, "truncated": True})
        size = self._detail_bytes + _row_bytes(row) + bool(rows)
        if size > ROW_BYTES:
            return self.model_copy(update={**updates, "truncated": True})
        result = self.model_copy(update={**updates, field: (*rows, row)})
        result._detail_bytes = size
        return result

    def add_latency(self, turns: Latency) -> Self:
        if self.latency is None and self._detail_bytes > ROW_BYTES:
            return self
        latency = self.latency.plus(turns) if self.latency else turns
        return self.model_copy(update={"latency": latency})

    def add_handover(self, row: Handover, *, order: TurnOrder | None = None) -> Self:
        if type(row) is not Handover:
            raise ValueError("invalid_handover")
        record = self
        if row.result == "applied":
            if row.path == "routing" and row.community_id is not None:
                record = self.visit_community(row.community_id, row.offset_ms, order=order)
            return record._append(
                "handovers",
                "handover_count",
                row,
                current_agent_id=row.to_agent_id,
                current_community_id=row.community_id,
            )
        return record._append("handovers", "handover_count", row)

    def visit_community(
        self, community: str, offset_ms: int, *, order: TurnOrder | None = None
    ) -> Self:
        if self.first_community_id is not None:
            previous = self.first_community_order
            if previous is not None and order is not None and order != previous:
                if order > previous:
                    return self
            elif (
                self.first_community_offset_ms is None
                or offset_ms >= self.first_community_offset_ms
            ):
                return self
        return self.model_copy(
            update={
                "first_community_id": community,
                "first_community_offset_ms": offset_ms,
                "first_community_order": order,
            }
        )

    def add_tool(self, row: ToolCall) -> Self:
        if type(row) is not ToolCall:
            raise ValueError("invalid_tool_call")
        return self._append("tool_calls", "tool_call_count", row)

    def add_failure(self, row: FailedTurn) -> Self:
        if self.channels != ("text",) or type(row) is not FailedTurn:
            raise ValueError("invalid_failed_turn")
        return self._append("failed_turns", "failed_turn_count", row)

    def add_interrupt(self, offset_ms: int) -> Self:
        if self.channels != ("voice",) or type(offset_ms) is not int or not 0 <= offset_ms < 2**63:
            raise ValueError("invalid_interrupt")
        return self._append("interrupt_offsets_ms", "interrupt_count", offset_ms)

    def add_reopen(self, offset_ms: int) -> Self:
        if self.channels != ("text",) or type(offset_ms) is not int or not 0 <= offset_ms < 2**63:
            raise ValueError("invalid_reopen")
        return self._append("reopen_offsets_ms", "reopen_count", offset_ms)

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        validate_linkage(self.origin, self.run_id, self.item_id)
        if self.revisions_used[0] != self.revision or len(set(self.revisions_used)) != len(
            self.revisions_used
        ):
            raise ValueError("invalid_record_revisions")
        if self.revision_uses and len(self.revision_uses) != len(self.revisions_used) - 1:
            raise ValueError("invalid_revision_uses")
        if self.voice is not None and self.channels == ("text",):
            raise ValueError("invalid_record_voice")
        return self

    @classmethod
    def start(
        cls,
        *,
        id: str,
        channel: Channel,
        at: datetime,
        revision: Revision,
        entry_agent_id: str,
        origin: Origin = "console_test",
        run_id: str | None = None,
        item_id: str | None = None,
        idle_seconds: int = 120,
        voice: str | None = None,
    ) -> Self:
        return cls(
            id=id,
            startedAt=at,
            turnAt=at,
            lastCheckpointAt=at,
            activeSince=at,
            dueAt=at + timedelta(seconds=30),
            idleSeconds=idle_seconds,
            channels=(channel,),
            currentAgentId=entry_agent_id,
            currentCommunityId=None,
            origin=origin,
            runId=run_id,
            itemId=item_id,
            revision=revision,
            revisionsUsed=(revision,),
            entryAgentId=entry_agent_id,
            firstCommunityId=None,
            voice=voice,
        )

    def use_revision(
        self,
        revision: Revision,
        *,
        at: datetime | None = None,
        nonce: str = "",
        ordered: bool = False,
    ) -> Self:
        if type(revision) is not Revision:
            raise ValueError("invalid_record_revision")
        if revision == self.revision:
            return self
        uses = self.revision_uses or (RevisionUse(at=self.turn_at, nonce=self.turn_id),) * (
            len(self.revisions_used) - 1
        )
        by_revision = dict(zip(self.revisions_used[1:], uses, strict=True))
        observed = RevisionUse(at=at or self.turn_at, nonce=nonce, ordered=ordered)
        previous = by_revision.get(revision)
        if previous and observed.recency() < previous.recency():
            return self
        by_revision.pop(revision, None)
        by_revision[revision] = observed
        others = sorted(by_revision.items(), key=lambda item: item[1].recency())
        retained = others[-7:]
        return self.model_copy(
            update={
                "revisions_used": (self.revision, *(r for r, _ in retained)),
                "revision_uses": tuple(use for _, use in retained),
                "truncated": self.truncated or len(others) > 7,
            }
        )
