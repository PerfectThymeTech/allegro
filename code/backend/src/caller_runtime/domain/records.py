"""Content-free conversation metadata, independent of transcript and admission storage."""

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from caller_runtime.domain.conversation import AwareTime, Identifier, Metadata

Channel = Literal["text", "voice"]
Origin = Literal["console_test", "simulated_caller", "quality_run", "production"]


class Revision(Metadata):
    id: Identifier
    number: int = Field(ge=1, le=2**63 - 1)


class Position(Metadata):
    id: Identifier
    started_at: AwareTime = Field(alias="startedAt")
    channels: tuple[Channel]
    current_agent_id: Identifier = Field(alias="currentAgentId")
    current_community_id: Identifier | None = Field(alias="currentCommunityId")


class Record(Position):
    schema_version: Literal["1.0.0"] = Field(default="1.0.0", alias="schemaVersion")
    origin: Origin
    run_id: Identifier | None = Field(default=None, alias="runId", exclude_if=lambda x: x is None)
    item_id: Identifier | None = Field(default=None, alias="itemId", exclude_if=lambda x: x is None)
    revision: Revision
    revisions_used: tuple[Revision, ...] = Field(alias="revisionsUsed", min_length=1, max_length=8)
    entry_agent_id: Identifier = Field(alias="entryAgentId")
    first_community_id: Identifier | None = Field(alias="firstCommunityId")
    truncated: bool = False

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.origin not in ("simulated_caller", "quality_run") and (
            self.run_id is not None or self.item_id is not None
        ):
            raise ValueError("record_linkage_not_allowed")
        if self.revisions_used[0] != self.revision or len(set(self.revisions_used)) != len(
            self.revisions_used
        ):
            raise ValueError("invalid_record_revisions")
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
    ) -> Self:
        return cls(
            id=id,
            startedAt=at,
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
        )

    def use_revision(self, revision: Revision) -> Self:
        if revision == self.revision:
            return self
        others = tuple(r for r in self.revisions_used[1:] if r != revision) + (revision,)
        return self.model_copy(
            update={
                "revisions_used": (self.revision, *others[-7:]),
                "truncated": self.truncated or len(others) > 7,
            }
        )
