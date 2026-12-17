"""Reserve before effects; reconcile ambiguous call-audit writes without replaying effects."""

import asyncio
import hashlib
import json
from collections.abc import AsyncIterable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import uuid4

from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError

from management_app.adapters.audit_repository import AuditContainer
from management_app.adapters.configuration_repository import COSMOS_METADATA, Document
from management_app.models.recording import (
    RECORDING,
    RUN,
    Action,
    Audit,
    Checkpoint,
    Outcome,
    Reason,
)

AUDIT_TTL = 86400
RUN_TTL = 31 * AUDIT_TTL
STALL_AFTER = timedelta(minutes=5)
STALLED_QUERY = (
    "SELECT TOP 1 VALUE 1 FROM c WHERE c.action = 'delete_run' AND c.outcome = 'pending' "
    "AND IS_DEFINED(c.checkpoint) AND (c.lastProgressMs <= @cutoff OR "
    "(NOT IS_DEFINED(c.lastProgressMs) AND DateTimeToTimestamp(c.timestamp) <= @cutoff))"
)


class CallAuditContainer(AuditContainer, Protocol):
    def query_items(
        self, *, query: str, parameters: list[dict[str, object]], max_item_count: int
    ) -> AsyncIterable[object]: ...

    async def replace_item(
        self,
        *,
        item: str,
        body: Document,
        etag: str,
        match_condition: MatchConditions,
        retry_write: int,
    ) -> Document: ...


class AuditUnavailable(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Reservation:
    record: Audit
    etag: str


class Advanced(AuditUnavailable):
    def __init__(self, saved: Reservation) -> None:
        super().__init__("checkpoint_advanced")
        self.saved = saved


def _competing_checkpoint(prior: Audit, saved: Audit) -> bool:
    return (
        prior.checkpoint is not None
        and saved.checkpoint is not None
        and saved.actor == prior.actor
        and saved.run_id == prior.run_id
        and saved.correlation_id == prior.correlation_id
        and saved.timestamp == prior.timestamp
        and (saved.deleted_count or 0) >= (prior.deleted_count or 0)
        and not (prior.checkpoint.phase == "delete" and saved.checkpoint.phase == "verify")
    )


def _parse(document: Document) -> Reservation:
    etag = document["_etag"]
    if not isinstance(etag, str) or not etag or etag == "*":
        raise AuditUnavailable
    data = {k: v for k, v in document.items() if k not in COSMOS_METADATA}
    return Reservation(Audit.model_validate_json(json.dumps(data)), etag)


class RecordingAudit:
    def __init__(
        self, container: CallAuditContainer, environment: str, clock: Callable[[], datetime]
    ) -> None:
        self.container, self.environment, self.clock = container, environment, clock

    def _key(self, run_id: str) -> tuple[str, str]:
        if not RUN.fullmatch(run_id):
            raise AuditUnavailable
        digest = hashlib.sha256(
            f"recording-run-v1\0{self.environment}\0{run_id}".encode()
        ).hexdigest()
        return f"recording-{digest}", f"run-{digest}"

    async def _read(self, identifier: str, bucket: str) -> Reservation | None:
        try:
            async with asyncio.timeout(2):
                document = await self.container.read_item(
                    item=identifier,
                    partition_key=bucket,
                    initial_headers={"x-ms-consistency-level": "Session"},
                )
            saved = _parse(document)
            if saved.record.id != identifier or saved.record.day_bucket != bucket:
                raise AuditUnavailable
            return saved
        except CosmosHttpResponseError as error:
            if error.status_code == 404:
                return None
            raise AuditUnavailable from None
        except Exception:
            raise AuditUnavailable from None

    async def run(self, run_id: str) -> Reservation | None:
        saved = await self._read(*self._key(run_id))
        if saved and saved.record.run_id != run_id:
            raise AuditUnavailable
        return saved

    async def stalled(self) -> bool:
        """One bounded existence query across the environment's owner partitions."""
        cutoff = int((self.clock() - STALL_AFTER).timestamp() * 1000)
        try:
            async with asyncio.timeout(2):
                rows = self.container.query_items(
                    query=STALLED_QUERY,
                    parameters=[{"name": "@cutoff", "value": cutoff}],
                    max_item_count=1,
                )
                async for value in rows:
                    if type(value) is not int or value != 1:
                        raise AuditUnavailable
                    return True
                return False
        except Exception:
            raise AuditUnavailable from None

    async def expiry(self, identifier: str, expires: datetime) -> Reservation:
        digest = hashlib.sha256(
            f"recording-expiry-v1\0{self.environment}\0{identifier}".encode()
        ).hexdigest()
        record = Audit(
            id=f"recording-{digest}",
            dayBucket=expires.astimezone(UTC).date().isoformat(),
            timestamp=self.clock(),
            actor="system",
            action="delete",
            recordingId=identifier,
            correlationId=digest[:32],
            ttl=AUDIT_TTL,
        )
        return await self._write(record)

    async def _write(self, record: Audit, previous: Reservation | None = None) -> Reservation:
        body = record.model_dump(mode="json", by_alias=True, exclude_none=True)
        saved: Reservation | None
        try:
            async with asyncio.timeout(2):
                if previous is None:
                    result = await self.container.create_item(body=body, retry_write=0)
                else:
                    result = await self.container.replace_item(
                        item=record.id,
                        body=body,
                        etag=previous.etag,
                        match_condition=MatchConditions.IfNotModified,
                        retry_write=0,
                    )
            saved = _parse(result)
        except Exception as error:
            status = error.status_code if isinstance(error, CosmosHttpResponseError) else None
            saved = await self._read(record.id, record.day_bucket)
            if saved is None or (previous and saved.etag == previous.etag):
                raise AuditUnavailable from None
            if previous is None and status == 409:
                # Only the same owner or expiry worker may join a deterministic create.
                if (
                    record.checkpoint
                    and saved.record.actor == record.actor
                    and saved.record.run_id == record.run_id
                ) or (
                    record.actor == saved.record.actor == "system"
                    and record.action == saved.record.action == "delete"
                    and record.recording_id == saved.record.recording_id
                ):
                    return saved
            if previous and previous.record.checkpoint:
                if status == 412:
                    # A competing writer won. Never execute from a Session read-back.
                    if _competing_checkpoint(previous.record, saved.record):
                        raise Advanced(saved) from None
                    raise AuditUnavailable from None
                prior = previous.record.checkpoint
                if prior.pending and record.checkpoint == prior:
                    # Reasserting a pending intent needs a fresh conditional acknowledgement:
                    # an identical older payload cannot prove this writer still owns the ETag.
                    raise AuditUnavailable from None
            if saved.record == record:
                return saved
            raise AuditUnavailable from None
        if saved.record != record or (previous and saved.etag == previous.etag):
            raise AuditUnavailable
        return saved

    async def reserve(
        self, action: Action, target: str, actor: str, *, owner_run: bool = False
    ) -> Reservation:
        now = self.clock().astimezone(UTC)
        run = action == "delete_run"
        identifier, bucket = f"recording-{uuid4().hex}", now.date().isoformat()
        if owner_run:
            if not run or actor in {"anonymous", "system"}:
                raise AuditUnavailable
            identifier, bucket = self._key(target)
        record = Audit(
            id=identifier,
            timestamp=now,
            dayBucket=bucket,
            actor=actor,
            action=action,
            recordingId=target if not run and RECORDING.fullmatch(target) else None,
            runId=target if run and RUN.fullmatch(target) else None,
            deletedCount=0 if run else None,
            checkpoint=Checkpoint(phase="verify") if owner_run else None,
            lastProgressMs=int(now.timestamp() * 1000) if owner_run else None,
            correlationId=uuid4().hex,
            ttl=RUN_TTL if owner_run else AUDIT_TTL,
        )
        return await self._write(record)

    async def complete(
        self,
        reservation: Reservation,
        outcome: Outcome,
        reason: Reason,
        *,
        deleted_count: int | None = None,
        checkpoint: Checkpoint | None = None,
    ) -> Reservation:
        current = reservation.record
        if current.outcome != "pending":
            raise AuditUnavailable
        ttl = AUDIT_TTL
        if current.day_bucket.startswith("run-") and outcome != "success":
            deadline = current.timestamp + timedelta(seconds=RUN_TTL)
            ttl = min(current.ttl, int((deadline - self.clock()).total_seconds()))
            if ttl <= 0:
                raise AuditUnavailable
            outcome = "pending"
        fields = current.model_dump()
        if current.checkpoint and outcome == "success":
            fields["checkpoint"] = Checkpoint(phase="done")
            fields["last_progress_ms"] = None
        elif checkpoint is not None:
            fields["checkpoint"] = checkpoint
        if deleted_count is not None:
            if current.deleted_count is None or deleted_count < current.deleted_count:
                raise AuditUnavailable
            fields["deleted_count"] = deleted_count
        # Commit progress atomically with the conditional checkpoint, never on a retry alone.
        advanced = (checkpoint is not None and checkpoint != current.checkpoint) or (
            deleted_count is not None and deleted_count != current.deleted_count
        )
        if current.checkpoint and outcome == "pending" and advanced:
            fields["last_progress_ms"] = int(self.clock().timestamp() * 1000)
        updated = Audit.model_validate(fields | {"outcome": outcome, "reason": reason, "ttl": ttl})
        return await self._write(updated, reservation)
