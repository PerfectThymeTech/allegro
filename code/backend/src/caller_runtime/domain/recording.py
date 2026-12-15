"""Immutable v1 identity and storage location for one admitted test voice leg."""

from typing import Literal, Self

from pydantic import Field, model_validator

from caller_runtime.domain.conversation import AwareTime, Digest, Identifier, Metadata


class RecordingStart(Metadata):
    id: str = Field(pattern=r"^(?:t|r_[0-9a-f]{32})_[0-9a-f]{32}$")
    environment: Literal["int"] = "int"
    owner_key: Digest = Field(serialization_alias="ownerKey")
    source: Literal["test_lab", "simulated_caller", "quality_run"]
    run_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$", serialization_alias="runId")
    session_id: Identifier = Field(serialization_alias="conversationId")
    leg: int = Field(default=1, ge=1, le=1)
    revision_id: Identifier = Field(serialization_alias="revisionId")
    revision_number: int = Field(ge=1, le=2**63 - 1, serialization_alias="revisionNumber")

    @model_validator(mode="after")
    def scope(self) -> Self:
        if self.source == "test_lab":
            if self.run_id is not None or not self.id.startswith("t_"):
                raise ValueError("invalid_test_locator")
        elif self.run_id is None or not self.id.startswith(f"r_{self.run_id}_"):
            raise ValueError("invalid_run_locator")
        return self

    @property
    def path(self) -> str:
        prefix = f"v1/run/{self.run_id}" if self.run_id else "v1/test"
        return f"{prefix}/{self.id[-32:]}"


class Recording(RecordingStart):
    started_at: AwareTime = Field(serialization_alias="startedAt")

    def metadata(self) -> dict[str, str]:
        fields = self.model_dump(mode="json", by_alias=True, exclude_none=True)
        values = {"version": "1", **{key: str(value) for key, value in fields.items()}}
        if sum(len(key) + len(value.encode("ascii")) for key, value in values.items()) > 4096:
            raise ValueError("recording_metadata_limit")
        return values
