"""Bounded v1 recording locators and content-free management action evidence."""

import re
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from management_app.models.test_session import AwareTime, Digest, TestMetadata

RUN = re.compile(r"[0-9a-f]{32}")
RECORDING = re.compile(r"(?:t|r_[0-9a-f]{32})_[0-9a-f]{32}")
RunId = Annotated[str, Field(pattern=f"^{RUN.pattern}$")]
RecordingId = Annotated[str, Field(pattern=f"^{RECORDING.pattern}$")]
type Action = Literal["play", "peaks", "delete", "delete_run"]
type Outcome = Literal["pending", "success", "failure"]
type Reason = Literal[
    "pending",
    "play",
    "peaks",
    "delete",
    "delete_run",
    "expired",
    "not_found",
    "invalid_request",
    "invalid_range",
    "overload",
    "storage_unavailable",
    "audit_unavailable",
    "interrupted",
    "conflict",
    "timeout",
    "corrupt",
]


class PendingDelete(TestMetadata):
    id: RecordingId
    etag: str = Field(min_length=1, max_length=256, pattern=r"^[!-~]+$")


class Checkpoint(TestMetadata):
    phase: Literal["verify", "delete", "done"]
    cursor: str | None = Field(default=None, min_length=1, max_length=4096)
    pending: PendingDelete | None = None


class Audit(TestMetadata):
    id: str = Field(pattern=r"^recording-(?:[0-9a-f]{32}|[0-9a-f]{64})$")
    timestamp: AwareTime
    day_bucket: str = Field(alias="dayBucket", pattern=r"^(\d{4}-\d{2}-\d{2}|run-[0-9a-f]{64})$")
    actor: Digest | Literal["anonymous", "system"]
    action: Action
    recording_id: RecordingId | None = Field(default=None, alias="recordingId")
    run_id: RunId | None = Field(default=None, alias="runId")
    deleted_count: int | None = Field(default=None, alias="deletedCount", ge=0, le=2**31 - 1)
    checkpoint: Checkpoint | None = None
    last_progress_ms: int | None = Field(default=None, alias="lastProgressMs", ge=0)
    outcome: Outcome = "pending"
    reason: Reason = "pending"
    correlation_id: RunId = Field(alias="correlationId")
    ttl: int = Field(ge=1, le=31 * 86400)

    @model_validator(mode="after")
    def scope(self) -> Self:
        run = self.action == "delete_run"
        progress = self.checkpoint
        if self.day_bucket.startswith("run-") != (progress is not None):
            raise ValueError("invalid_checkpoint")
        if self.last_progress_ms is not None and (not progress or self.outcome != "pending"):
            raise ValueError("invalid_checkpoint")
        if progress and (
            (progress.phase == "done") != (self.outcome == "success")
            or progress.cursor is not None
            and progress.phase != "verify"
            or progress.pending is not None
            and (
                progress.phase != "delete"
                or progress.pending.etag == "*"
                or not progress.pending.id.startswith(f"r_{self.run_id}_")
            )
        ):
            raise ValueError("invalid_checkpoint")
        if (
            (self.recording_id if run else self.run_id) is not None
            or run != (self.deleted_count is not None)
            or (self.day_bucket.startswith("run-") and (not run or not self.run_id))
            or (self.outcome == "success" and not (self.run_id or self.recording_id))
        ):
            raise ValueError("invalid_audit_scope")
        return self
