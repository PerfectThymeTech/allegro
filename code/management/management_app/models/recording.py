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


class Audit(TestMetadata):
    id: str = Field(pattern=r"^recording-(?:[0-9a-f]{32}|[0-9a-f]{64})$")
    timestamp: AwareTime
    day_bucket: str = Field(alias="dayBucket", pattern=r"^(\d{4}-\d{2}-\d{2}|run-[0-9a-f]{64})$")
    actor: Digest | Literal["anonymous", "system"]
    action: Action
    recording_id: RecordingId | None = Field(default=None, alias="recordingId")
    run_id: RunId | None = Field(default=None, alias="runId")
    deleted_count: int | None = Field(default=None, alias="deletedCount", ge=0, le=2**31 - 1)
    outcome: Outcome = "pending"
    reason: Reason = "pending"
    correlation_id: RunId = Field(alias="correlationId")
    ttl: int = Field(ge=1, le=31 * 86400)

    @model_validator(mode="after")
    def scope(self) -> Self:
        run = self.action == "delete_run"
        if (
            (self.recording_id if run else self.run_id) is not None
            or run != (self.deleted_count is not None)
            or (self.day_bucket.startswith("run-") and (not run or not self.run_id))
            or (self.outcome == "success" and not (self.run_id or self.recording_id))
        ):
            raise ValueError("invalid_audit_scope")
        return self
