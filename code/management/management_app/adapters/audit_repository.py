"""Idempotent, metadata-only audit stores (in memory for local use, Cosmos for reviewed runs).

`append` returns True for a new record and False for an exact repeat; the same id with different
content raises `AuditIdentityConflict`, so a retry after an ambiguous write is safe. Cosmos items
carry a retention TTL and a day bucket partition, and a duplicate create (409) is confirmed with a
strongly consistent read. Records hold fixed metadata only, never configuration or conversation
content.
"""

import asyncio
import json
from collections.abc import Callable
from typing import Protocol

from azure.cosmos.exceptions import CosmosHttpResponseError

from management_app.adapters.configuration_repository import (
    COSMOS_METADATA,
    Document,
    SyntheticBinding,
)
from management_app.services.audit import (
    AuditRecord,
    DraftReceipt,
    publication_record,
    validate_retention,
)
from management_app.services.configuration_validation import encoded


class AuditContainer(Protocol):
    async def create_item(self, *, body: Document, retry_write: int) -> Document: ...

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document: ...


class AuditIdentityConflict(RuntimeError):
    def __init__(self) -> None:
        super().__init__("audit_identity_conflict")


class DisposableAuditSink:
    """Marks an in-process, disposable audit container that synthetic drafts may write to.

    A method-compatible stand-in without this marker is refused, as is a partition that isn't
    a `SyntheticPartition`; no shipped container carries it. `binding` names the one disposable
    host that owns the sink; the draft builder refuses a sink bound to any other host.
    """

    binding: SyntheticBinding | None = None


class LocalAuditRepository:
    def __init__(self) -> None:
        self._records: dict[str, bytes] = {}

    @property
    def records(self) -> dict[str, Document]:
        return {identifier: json.loads(value) for identifier, value in self._records.items()}

    async def append(self, record: AuditRecord) -> bool:
        record = AuditRecord.model_validate_json(record.model_dump_json(by_alias=True))
        content = encoded(record.model_dump(mode="json", by_alias=True))
        if record.id in self._records:
            if self._records[record.id] != content:
                raise AuditIdentityConflict()
            return False
        self._records[record.id] = content
        return True


async def _create_or_read(
    container: AuditContainer, document: Document, *, seconds: float = 2
) -> Document | None:
    async with asyncio.timeout(seconds):
        try:
            await container.create_item(body=document, retry_write=0)
        except CosmosHttpResponseError as error:
            if error.status_code != 409:
                raise
            stored = await container.read_item(
                item=document["id"],
                partition_key=document["dayBucket"],
                initial_headers={"x-ms-consistency-level": "Strong"},
            )
            if not isinstance(stored, dict):
                raise RuntimeError("audit_store_unavailable") from None
            return stored
    return None


def _audit_fields(stored: Document) -> Document:
    return {key: value for key, value in stored.items() if key not in COSMOS_METADATA}


class DraftAuditRepository:
    """Append committed receipts in the disposable host without renewing their deadline.

    The store stamps `_ts` when the create lands, so the create must land before the second
    after next (`floor(now) + 2`). The TTL then leaves the expiry in
    `[floor(deadline) - 1, floor(deadline)]`, and an exact replay accepts only that window.
    """

    def __init__(
        self, *, container: AuditContainer, retention_seconds: int, clock: Callable[[], float]
    ) -> None:
        validate_retention(retention_seconds)
        self.container = container
        self._retention = retention_seconds
        self._clock = clock

    async def append(self, receipt: DraftReceipt, *, revision: Document | None = None) -> bool:
        receipt = DraftReceipt.model_validate(receipt)
        now = self._clock()
        ttl = receipt.remaining_ttl(now, self._retention) - 1
        if ttl <= 0:
            raise ValueError("draft_audit_outside_retention")
        cutoff = int(receipt.audit_deadline.timestamp())
        if revision is None:
            document = receipt.model_dump(mode="json") | {
                "id": receipt.audit_id,
                "organizationId": "default",
            }
            timestamp = receipt.timestamp
        else:
            record = publication_record(revision)
            if (
                receipt.action != "draft.publish"
                or record.actor_ref != receipt.actor_ref
                or record.revision_id != receipt.revision_id
            ):
                raise AuditIdentityConflict()
            document = record.model_dump(mode="json", by_alias=True)
            if receipt.draft_id is not None:
                document["draft_id"] = receipt.draft_id
            timestamp = record.timestamp
        document.update(dayBucket=timestamp.date().isoformat(), ttl=ttl)
        try:
            stored = await _create_or_read(self.container, document, seconds=int(now) + 2 - now)
        except Exception:
            raise RuntimeError("audit_store_unavailable") from None
        if stored is None:
            return True
        # Create-only records expire relative to the original Cosmos write, not the retry.
        created = stored.get("_ts")
        stored_ttl = stored.get("ttl")
        if (
            type(created) is not int
            or not int(receipt.timestamp.timestamp()) <= created <= int(now)
            or type(stored_ttl) is not int
            or not cutoff - 1 <= created + stored_ttl <= cutoff
            or _audit_fields(stored) != document | {"ttl": stored_ttl}
        ):
            raise AuditIdentityConflict()
        return False


class CosmosAuditRepository:
    def __init__(self, *, container: AuditContainer, retention_seconds: int) -> None:
        validate_retention(retention_seconds)
        self.container = container
        self._retention = retention_seconds

    async def append(self, record: AuditRecord) -> bool:
        try:
            record = AuditRecord.model_validate_json(record.model_dump_json(by_alias=True))
            day_bucket = record.timestamp.date().isoformat()
            document = record.model_dump(mode="json", by_alias=True) | {
                "dayBucket": day_bucket,
                "ttl": self._retention,
            }
            stored = await _create_or_read(self.container, document)
            if stored is not None and _audit_fields(stored) != document:
                raise AuditIdentityConflict()
            return stored is None
        except AuditIdentityConflict:
            raise
        except Exception:
            raise RuntimeError("audit_store_unavailable") from None
