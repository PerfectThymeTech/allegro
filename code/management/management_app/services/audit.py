"""Audit records and their recovery from committed state.

An `AuditRecord` allows only fixed fields, actions, outcomes and reason codes (no free text, no
configuration or conversation content) and requires a timezone-aware timestamp. The record of a
security revocation or of a lifted block is built from the permission authority that is committed
with it (policy version 2 or later), so a record lost after the commit can be appended again; the
same id with the same content is a no-op. The record of a lift names the lifted blocks by their
identifiers. An export record also names the filters used and the number of conversations.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Annotated, Literal, Protocol, Self

from pydantic import ConfigDict, Field, StringConstraints, field_validator, model_validator

from management_app.models.capabilities import ConfigurationModel, Identifier
from management_app.models.permissions import (
    PermissionAuthority,
    RevocationRequest,
    block_lists,
    block_sets,
)

if TYPE_CHECKING:
    from management_app.adapters.configuration_repository import Document

SECURITY_ACTIONS = frozenset({"security.revoke", "security.lift"})


class AuditRecord(ConfigurationModel):
    id: Identifier
    organization_id: Literal["default"] = Field(default="default", alias="organizationId")
    timestamp: datetime
    action: Literal[
        "configuration.publish",
        "security.revoke",
        "security.lift",
        "authorization.check",
        "capability.denied",
        "test.revision",
        "conversations.export",
        "configuration.export",
        "tool-key.enter",
        "tool-key.replace",
        "tool-key.delete",
    ]
    outcome: Literal["success", "denied", "error"]
    actor_ref: Identifier
    revision_id: Identifier | None
    correlation_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    reason_code: Literal[
        "revision_committed",
        "permission_denied",
        "policy_revoked",
        "block_lifted",
        "dependency_unavailable",
        "request_rejected",
        "test_allowed",
        "test_not_permitted",
        "test_not_found",
        "test_content_rejected",
        "conversations_exported",
        "version_exported",
        "key_change_started",
        "key_change_done",
    ]
    # Only on exports; other records stay without them. Names of filters, never their values.
    filter_names: (
        list[Literal["channel", "outcome", "community", "revision", "agent", "tool", "time"]] | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    conversation_count: Annotated[int, Field(ge=1, le=1000)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    # Only on a lift that was stored: the identifiers of the lifted blocks.
    lifted_blocks: RevocationRequest | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    # Only on changes of a key: the server, and what a replacement changes, never the values.
    server_id: Annotated[str, StringConstraints(pattern=r"^mcp-[0-9a-f]{32}$")] | None = Field(
        default=None, alias="serverId", exclude_if=lambda value: value is None
    )
    changed_fields: list[Literal["header", "secret"]] | None = Field(
        default=None, alias="changedFields", exclude_if=lambda value: value is None
    )

    @field_validator("timestamp")
    @classmethod
    def aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("aware_timestamp_required")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def check_export_fields(self) -> Self:
        export = self.action == "conversations.export"
        if any(
            (value is not None) != export for value in (self.filter_names, self.conversation_count)
        ):
            raise ValueError("audit_export_fields_mismatch")
        return self

    @model_validator(mode="after")
    def check_key_fields(self) -> Self:
        if (self.server_id is not None) != self.action.startswith("tool-key.") or (
            self.changed_fields is not None
        ) != (self.action == "tool-key.replace"):
            raise ValueError("audit_key_fields_mismatch")
        return self

    @model_validator(mode="after")
    def check_security_fields(self) -> Self:
        stored = self.outcome == "success"
        lifted = self.action == "security.lift" and stored
        if (self.lifted_blocks is not None) != lifted or (
            self.reason_code == "block_lifted"
        ) != lifted:
            raise ValueError("audit_lift_fields_mismatch")
        if self.action == "security.revoke" and stored and self.reason_code != "policy_revoked":
            raise ValueError("audit_revocation_reason_mismatch")
        return self


Guid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")]


type DraftAction = Literal[
    "draft.save",
    "draft.discard",
    "draft.update",
    "draft.load",
    "draft.import",
    "draft.publish",
    "draft.request",
    "draft.approve",
    "draft.reject",
    "draft.approval_ended",
]


class DraftReceipt(ConfigurationModel):
    """Immutable metadata committed with the command, never the user's draft or diff."""

    model_config = ConfigDict(revalidate_instances="always")

    kind: Literal["draft-receipt-v1"] = "draft-receipt-v1"
    operation_id: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}-[0-9a-f]{32}$")]
    actor_ref: Guid
    expected_version: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
    action: DraftAction
    timestamp: datetime
    outcome: Literal["success", "denied", "error"]
    correlation_id: Guid
    revision_id: Annotated[str, StringConstraints(pattern=r"^revision-[0-9a-f]{32}$")]
    audit_deadline: datetime
    # Only on requests, decisions, lost approvals and publishes; other records stay without it.
    draft_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @field_validator("timestamp", "audit_deadline")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        return AuditRecord.aware_timestamp(value)

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        # A retry cannot select a different day partition by changing the timestamp.
        if not self.operation_id.startswith(self.timestamp.date().isoformat() + "-"):
            raise ValueError("draft_audit_partition_mismatch")
        if self.audit_deadline <= self.timestamp:
            raise ValueError("draft_audit_invalid_deadline")
        return self

    @property
    def audit_id(self) -> str:
        return "audit-draft-" + self.operation_id

    def remaining_ttl(self, now: float, retention_seconds: int) -> int:
        lifetime = (self.audit_deadline - self.timestamp).total_seconds()
        remaining = int(self.audit_deadline.timestamp()) - int(now)
        if lifetime > retention_seconds or now < self.timestamp.timestamp() or remaining <= 0:
            raise ValueError("draft_audit_outside_retention")
        return remaining


class AuditRepository(Protocol):
    async def append(self, record: AuditRecord) -> bool: ...


def validate_retention(seconds: int) -> None:
    if type(seconds) is not int or not 3600 <= seconds <= 2147483647:
        raise ValueError("reviewed_audit_retention_required")


def publication_record(committed_revision: Document) -> AuditRecord:
    try:
        revision_id = committed_revision["id"]
        return AuditRecord(
            id="audit-" + revision_id,
            timestamp=datetime.fromisoformat(committed_revision["createdAt"]),
            action="configuration.publish",
            outcome="success",
            actor_ref=committed_revision["createdBy"],
            revision_id=revision_id,
            correlation_id=revision_id,
            reason_code="revision_committed",
        )
    except KeyError, TypeError, ValueError:
        raise ValueError("invalid_committed_revision_metadata") from None


def revocation_record(authority: Document, lifted: Document | None = None) -> AuditRecord:
    """The record of the blocks set with this authority, or of those lifted with it."""
    value = PermissionAuthority.model_validate_json(json.dumps(authority))
    if value.policy_version < 2:
        raise ValueError("committed_revocation_required")
    return AuditRecord(
        id="audit-security-" + str(value.policy_version),
        timestamp=value.updated_at,
        action="security.revoke" if lifted is None else "security.lift",
        outcome="success",
        actor_ref=value.updated_by,
        revision_id=None,
        correlation_id="security-policy-" + str(value.policy_version),
        reason_code="policy_revoked" if lifted is None else "block_lifted",
        lifted_blocks=None
        if lifted is None
        else RevocationRequest.model_validate(
            block_lists(block_sets(RevocationRequest.model_validate(lifted)))
        ),
    )


class AuditService:
    def __init__(self, *, repository: AuditRepository) -> None:
        self.repository = repository

    async def record(self, record: AuditRecord) -> bool:
        try:
            async with asyncio.timeout(2):
                return await self.repository.append(record)
        except Exception:
            raise RuntimeError("audit_store_unavailable") from None

    async def recover_publication(self, committed_revision: Document) -> bool:
        return await self.record(publication_record(committed_revision))

    async def recover_security(self, committed_record: Document) -> bool:
        try:
            record = AuditRecord.model_validate_json(json.dumps(committed_record))
            if record.action not in SECURITY_ACTIONS or record.outcome != "success":
                raise ValueError("committed_revocation_required")
        except ValueError, TypeError:
            raise ValueError("invalid_committed_security_metadata") from None
        return await self.record(record)
