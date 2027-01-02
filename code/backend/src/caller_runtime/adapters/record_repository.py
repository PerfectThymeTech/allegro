"""Conditional writes and point reads for runtime-owned conversation metadata."""

import asyncio
import json
import math
import random
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from azure.core import MatchConditions
from azure.core.exceptions import HttpResponseError, ServiceRequestError, ServiceResponseError
from pydantic import Field, TypeAdapter

from caller_runtime.domain.configuration import ETAG
from caller_runtime.domain.conversation import Identifier, Metadata
from caller_runtime.domain.ports import RecordContainerPort
from caller_runtime.domain.records import MAX_DOCUMENT_BYTES, Record, RecordSummary, RecordTime

COSMOS_METADATA = frozenset({"_etag", "_rid", "_self", "_attachments", "_ts"})
MUTATION_ID = re.compile(r"[a-f0-9]{32}")
RECORD_ID = TypeAdapter(Identifier)
WRITE_BUDGET = 2.0
SUMMARY_COLUMNS = ", ".join(
    f"c.{field.alias or name}" for name, field in RecordSummary.model_fields.items()
)
SUMMARY_TIMES = ("startedAt", "lastCheckpointAt", "lastReplyAt", "dueAt", "activeSince", "endedAt")
STORED_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z")


class RecordUnavailable(Exception):
    """The store failed, returned invalid data or could not confirm the write."""


class AmbiguousCommit(RecordUnavailable):
    """The attempted mutation may already be part of a competing version."""


class RecordConflict(Exception):
    """A competing snapshot won. Reconcile rather than replacing its ETag."""


class StaleRecordRead(RecordConflict):
    """The conditional write failed but the winning version is not visible yet."""


class RecordExpired(Exception):
    """Positive evidence of expiry, unlike a session-consistent miss."""


Model = Literal["text", "voice"]
CallOutcome = Literal["success", "failure"]


@dataclass(frozen=True, order=True, slots=True)
class LastCall:
    """Compare whole pairs, with success breaking ties at the same UTC instant."""

    at: datetime
    outcome: CallOutcome


class _ModelDocument(Metadata):
    id: Literal["model:text", "model:voice"]
    kind: Literal["model"] = "model"
    ttl: Literal[-1] = -1
    at: RecordTime = Field(alias="lastCallAt")
    outcome: CallOutcome = Field(alias="lastCallOutcome")


@dataclass(frozen=True, slots=True)
class StoredRecord:
    record: Record = field(repr=False)
    etag: str
    mutation_id: str
    expires_at: datetime


def _ttl(value: Any) -> int:
    if type(value) is not int or not 1 <= value <= 2_147_483_647:
        raise ValueError("invalid_record_ttl")
    return value


def _expiry(timestamp: Any, ttl: Any) -> datetime:
    if type(timestamp) is not int:
        raise RecordUnavailable
    return datetime.fromtimestamp(timestamp + _ttl(ttl), UTC)


def _encoded(body: Mapping[str, Any]) -> bytes:
    data = json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if len(data) > MAX_DOCUMENT_BYTES:
        raise RecordUnavailable
    return data


def _validated[T: Metadata](model: type[T], body: Mapping[str, Any]) -> T:
    record = model.model_validate_json(_encoded(body), by_name=False)
    if body != record.model_dump(mode="json", by_alias=True):
        raise RecordUnavailable
    return record


def _summary(body: dict[str, Any]) -> RecordSummary:
    """Validate a private projection copy without serializing every timestamp twice."""
    _encoded(body)
    # Only lists and times differ from their strict Python representations.
    # Check the wire spelling before parsing so offsets and rounded fractions fail.
    if not isinstance(body["channels"], list):
        raise RecordUnavailable
    body["channels"] = tuple(body["channels"])
    if "latency" in body:
        # Copied, because the projection's nested values belong to the caller.
        body["latency"] = {
            key: value | {"counts": tuple(value["counts"])} if isinstance(value, dict) else value
            for key, value in body["latency"].items()
        }
    for key in SUMMARY_TIMES:
        value = body.get(key)
        if value is not None:
            if not STORED_TIME.fullmatch(value):
                raise RecordUnavailable
            body[key] = datetime.fromisoformat(value)
    record = RecordSummary.model_validate(body, by_name=False)
    if body != record.model_dump(by_alias=True):
        raise RecordUnavailable
    return record


def _deadline(deadline: float | None) -> float:
    now = asyncio.get_running_loop().time()
    if deadline is None:
        return now + WRITE_BUDGET
    if not math.isfinite(deadline) or deadline <= now:
        raise RecordUnavailable
    return min(deadline, now + WRITE_BUDGET)


def _retry_delay(error: Exception) -> float:
    headers = getattr(error, "headers", None) or {}
    if "x-ms-retry-after-ms" in headers:
        delay = float(headers["x-ms-retry-after-ms"]) / 1000
    else:
        delay = float(headers.get("Retry-After", 0))
    if not math.isfinite(delay) or delay < 0:
        raise RecordUnavailable
    return delay + random.uniform(0.01, 0.05)


class RecordRepository:
    def __init__(
        self,
        *,
        container: RecordContainerPort,
        utc_now: Callable[[], datetime],
        production_ttl_seconds: int = 7_776_000,
        test_ttl_seconds: int = 2_592_000,
        before_attempt: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._container = container
        self._utc_now = utc_now
        self._production_ttl = _ttl(production_ttl_seconds)
        self._test_ttl = _ttl(test_ttl_seconds)
        self._before_attempt = before_attempt

    async def _model(self, model: Model) -> tuple[LastCall, str] | None:
        key = f"model:{model}"
        try:
            raw = await self._container.read_item(item=key, partition_key=key)
            document = _validated(
                _ModelDocument, {k: v for k, v in raw.items() if k not in COSMOS_METADATA}
            )
            etag = raw["_etag"]
            if document.id != key or not isinstance(etag, str) or not ETAG.fullmatch(etag):
                raise RecordUnavailable
            return LastCall(document.at, document.outcome), etag
        except HttpResponseError as error:
            if error.status_code == 404:
                return None
            raise RecordUnavailable from None
        except Exception:
            raise RecordUnavailable from None

    async def load_call(self, model: Model) -> LastCall | None:
        stored = await self._model(model)
        return stored[0] if stored else None

    async def save_call(
        self, model: Model, call: LastCall, before_attempt: Callable[[], Awaitable[None]]
    ) -> bool:
        """One conditional attempt. Even a conflict consumes this replica's minute."""
        stored = await self._model(model)
        if stored and stored[0] >= call:
            return False
        document = _ModelDocument(
            id="model:text" if model == "text" else "model:voice",
            lastCallAt=call.at,
            lastCallOutcome=call.outcome,
        )
        body = document.model_dump(mode="json", by_alias=True)
        await before_attempt()
        try:
            if stored is None:
                await self._container.create_item(body=body)
            else:
                await self._container.replace_item(
                    item=document.id,
                    body=body,
                    etag=stored[1],
                    match_condition=MatchConditions.IfNotModified,
                )
        except HttpResponseError as error:
            if error.status_code in (409, 412):
                raise RecordConflict from None
            raise RecordUnavailable from None
        return True

    def _stored(self, item: str, document: Mapping[str, Any]) -> StoredRecord:
        etag = document["_etag"]
        if not isinstance(etag, str) or not ETAG.fullmatch(etag):
            raise RecordUnavailable
        body = {k: v for k, v in document.items() if k not in COSMOS_METADATA}
        _encoded(body)
        if body.pop("kind") != "record" or body["id"] != item:
            raise RecordUnavailable
        expires_at = _expiry(document["_ts"], body.pop("ttl"))
        mutation = body.pop("mutationId")
        if not isinstance(mutation, str) or not MUTATION_ID.fullmatch(mutation):
            raise RecordUnavailable
        record = _validated(Record, body)
        if self._utc_now() >= expires_at:
            raise RecordExpired
        return StoredRecord(record, etag, mutation, expires_at)

    async def _read(self, item: str) -> StoredRecord | None:
        try:
            raw = await self._container.read_item(item=item, partition_key=item)
        except HttpResponseError as error:
            if error.status_code == 404:
                return None
            raise RecordUnavailable from None
        return self._stored(item, raw)

    async def load(self, item: str, *, deadline: float | None = None) -> StoredRecord | None:
        """A miss is not proof of absence. Only a visible expired item raises RecordExpired."""
        RECORD_ID.validate_python(item, strict=True)
        try:
            async with asyncio.timeout_at(_deadline(deadline)):
                return await self._read(item)
        except RecordExpired:
            raise
        except Exception:
            raise RecordUnavailable from None

    def candidates(
        self,
        *,
        start: str,
        end: str,
        at: datetime,
        filters: Mapping[str, str],
        before: tuple[str, str] | None = None,
        truncated_only: bool = False,
        summary: bool = False,
    ) -> AsyncIterator[tuple[RecordSummary, datetime]]:
        """Project lifecycle and counters only when the read needs no event evidence."""
        where = [
            "c.kind = 'record'",
            "c.startedAt >= @start",
            "c.startedAt < @end",
            "c._ts + c.ttl > @epoch",
        ]
        values: dict[str, object] = {"start": start, "end": end, "epoch": at.timestamp()}
        for key, predicate in (
            ("origin", "c.origin = @origin"),
            ("channel", "ARRAY_CONTAINS(c.channels, @channel)"),
            ("recordId", "c.id = @recordId"),
        ):
            if key in filters:
                where.append(predicate)
                values[key] = filters[key]
        if before:
            where.append("(c.startedAt < @before OR (c.startedAt = @before AND c.id < @id))")
            values["before"], values["id"] = before
        if truncated_only:
            where.append("c.truncated = true")
        else:
            for key, predicate in (
                ("revisionId", 'ARRAY_CONTAINS(c.revisionsUsed, {"id": @revisionId}, true)'),
                ("toolId", 'ARRAY_CONTAINS(c.toolCalls, {"toolId": @toolId}, true)'),
                (
                    "agentId",
                    "(c.entryAgentId = @agentId OR c.currentAgentId = @agentId OR "
                    'ARRAY_CONTAINS(c.handovers, {"result": "applied", '
                    '"toAgentId": @agentId}, true))',
                ),
                (
                    "communityId",
                    "(c.firstCommunityId = @communityId OR c.currentCommunityId = @communityId OR "
                    'ARRAY_CONTAINS(c.handovers, {"result": "applied", '
                    '"communityId": @communityId}, true))',
                ),
            ):
                if key in filters:
                    where.append(predicate)
                    values[key] = filters[key]
        if "outcome" in filters:
            # A due record may have ended effectively even when the sweep hasn't committed.
            where.append("(c.outcome = @outcome OR (c.status = 'active' AND c.dueAt <= @at))")
            values["outcome"] = filters["outcome"]
            values["at"] = (
                at.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
            )
        return self._rows(where, values, summary=summary)

    def live_candidates(self, at: datetime) -> AsyncIterator[tuple[RecordSummary, datetime]]:
        return self._rows(
            ["c.kind = 'record'", "c.status = 'active'", "c.dueAt > @at", "c._ts + c.ttl > @epoch"],
            {
                "at": at.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z"),
                "epoch": at.timestamp(),
            },
            summary=True,
        )

    async def _rows(
        self, where: list[str], values: dict[str, object], *, summary: bool
    ) -> AsyncIterator[tuple[RecordSummary, datetime]]:
        columns = SUMMARY_COLUMNS + ", c._ts, c.ttl" if summary else "VALUE c"
        query = f"SELECT {columns} FROM c WHERE " + " AND ".join(where)
        try:
            rows = self._container.query_items(
                query + " ORDER BY c.startedAt DESC, c.id DESC",
                parameters=[{"name": "@" + k, "value": v} for k, v in values.items()],
                max_item_count=100,
            )
            count = 0
            async for row in rows:
                count += 1
                if count % 10 == 0:
                    await asyncio.sleep(0)
                if summary:
                    body = dict(row)
                    expires = _expiry(body.pop("_ts"), body.pop("ttl"))
                    if self._utc_now() < expires:
                        yield _summary(body), expires
                    continue
                try:
                    stored = self._stored(row["id"], row)
                    yield stored.record, stored.expires_at
                except RecordExpired:
                    continue
        except Exception:
            raise RecordUnavailable from None

    async def due(self) -> list[str]:
        """Project only candidate ids; a conditional point update rechecks each deadline."""
        now = (
            self._utc_now()
            .astimezone(UTC)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )
        try:
            async with asyncio.timeout(WRITE_BUDGET):
                rows = self._container.query_items(
                    "SELECT TOP 100 c.id FROM c WHERE c.kind = 'record' AND c.status = 'active' "
                    "AND c.dueAt <= @now AND c._ts + c.ttl > @epoch ORDER BY c.dueAt",
                    parameters=[
                        {"name": "@now", "value": now},
                        {"name": "@epoch", "value": self._utc_now().timestamp()},
                    ],
                )
                return [RECORD_ID.validate_python(row["id"], strict=True) async for row in rows]
        except Exception:
            raise RecordUnavailable from None

    async def save(
        self,
        record: Record,
        *,
        mutation_id: str,
        previous: StoredRecord | None = None,
        deadline: float | None = None,
        before_attempt: Callable[[], Awaitable[None]] | None = None,
    ) -> StoredRecord:
        """Create on admission only. An update must carry the exact snapshot it extends."""
        try:
            limit = _deadline(deadline)
            ttl = self._production_ttl if record.origin == "production" else self._test_ttl
            async with asyncio.timeout_at(limit):
                if not MUTATION_ID.fullmatch(mutation_id):
                    raise RecordUnavailable
                if previous is not None:
                    now = self._utc_now()
                    if now >= previous.expires_at:
                        raise RecordExpired
                    if record.summary is not None:
                        # A summary expires with its conversation. Writing it adds no time.
                        ttl = int(previous.expires_at.timestamp()) - int(now.timestamp())
                    prior = previous.record
                    if (
                        prior.id != record.id
                        or prior.started_at != record.started_at
                        or prior.revision != record.revision
                        or prior.origin != record.origin
                        or prior.entry_agent_id != record.entry_agent_id
                        or prior.channels != record.channels
                        or prior.run_id != record.run_id
                        or prior.item_id != record.item_id
                    ):
                        raise RecordConflict
                    if previous.mutation_id == mutation_id:
                        if prior != record:
                            raise RecordConflict
                        return previous
                    if prior.end_reason == "goodbye" and (
                        record.summary in (None, prior.summary)
                        or record != prior.model_copy(update={"summary": record.summary})
                    ):
                        raise RecordConflict
                body = record.model_dump(mode="json", by_alias=True, warnings="error")
                if Record.model_validate_json(_encoded(body), by_name=False) != record:
                    raise RecordUnavailable
                body.update(kind="record", ttl=ttl, mutationId=mutation_id)
                _encoded(body)
                return await self._write(
                    record, body, previous, limit, before_attempt or self._before_attempt
                )
        except RecordConflict, RecordExpired, RecordUnavailable:
            raise
        except Exception:
            raise RecordUnavailable from None

    async def _write(
        self,
        record: Record,
        body: dict[str, Any],
        previous: StoredRecord | None,
        limit: float,
        before_attempt: Callable[[], Awaitable[None]] | None,
    ) -> StoredRecord:
        loop = asyncio.get_running_loop()
        ambiguous = False
        for attempt in range(2):
            if before_attempt is not None:
                await before_attempt()
            if loop.time() >= limit:
                raise RecordUnavailable
            if previous is not None and self._utc_now() >= previous.expires_at:
                raise RecordExpired
            try:
                if previous is None:
                    document = await self._container.create_item(body=body)
                else:
                    document = await self._container.replace_item(
                        item=record.id,
                        body=body,
                        etag=previous.etag,
                        match_condition=MatchConditions.IfNotModified,
                    )
            except (
                HttpResponseError,
                ServiceRequestError,
                ServiceResponseError,
                TimeoutError,
            ) as exc:
                status = getattr(exc, "status_code", None)
                if status not in (None, 408, 409, 412, 429, 500, 502, 503, 504):
                    raise RecordUnavailable from None
                if status != 429:
                    ambiguous |= status not in (409, 412)
                    # A lost response can follow a successful commit. Never advance the
                    # condition to a competing version just because the retry read saw it.
                    current = await self._read(record.id)
                    if current is not None and current.mutation_id == body["mutationId"]:
                        if current.record != record:
                            raise AmbiguousCommit from None
                        return current
                    if ambiguous and (
                        status in (409, 412)
                        or (current and (previous is None or current.etag != previous.etag))
                    ):
                        raise AmbiguousCommit from None
                    if (
                        status == 412
                        and previous
                        and (not current or current.etag == previous.etag)
                    ):
                        raise StaleRecordRead from None
                    if status in (409, 412) or (
                        current and (previous is None or current.etag != previous.etag)
                    ):
                        raise RecordConflict from None
                delay = _retry_delay(exc)
                if attempt or loop.time() + delay >= limit:
                    raise RecordUnavailable from None
                await asyncio.sleep(delay)
            else:
                stored = self._stored(record.id, document)
                if stored.record != record or stored.mutation_id != body["mutationId"]:
                    raise RecordUnavailable
                return stored
        raise RecordUnavailable
