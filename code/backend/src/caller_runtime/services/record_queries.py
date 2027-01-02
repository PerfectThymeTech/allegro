"""Bounded management reads over committed records, independent of the writer and sweeper."""

import base64
import hashlib
import json
import re
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, get_args

from caller_runtime.adapters.record_repository import (
    RECORD_ID,
    RecordExpired,
    RecordRepository,
    RecordUnavailable,
)
from caller_runtime.domain.latency import Kind
from caller_runtime.domain.records import Channel, Origin, Outcome, Position, Record, RecordSummary

MAX_BYTES = 4 * 1024 * 1024
KINDS: tuple[Kind, ...] = get_args(Kind)
POSITION_FIELDS = set(Position.model_fields)

BUCKETS = {
    "5m": (timedelta(minutes=5), timedelta(days=1)),
    "hour": (timedelta(hours=1), timedelta(days=31)),
    "day": (timedelta(days=1), timedelta(days=366)),
}
VISIT_FILTERS = {"agentId", "communityId", "revisionId", "toolId"}
ENUMS = {
    "origin": get_args(Origin),
    "channel": get_args(Channel),
    "outcome": (*get_args(Outcome), "advisor"),
}
PUBLIC = {
    "id",
    "started_at",
    "channels",
    "current_agent_id",
    "current_community_id",
    "schema_version",
    "origin",
    "run_id",
    "item_id",
    "revision",
    "revisions_used",
    "entry_agent_id",
    "first_community_id",
    "handovers",
    "tool_calls",
    "interrupt_offsets_ms",
    "switches",
    "switch_count",
    "handover_count",
    "tool_call_count",
    "interrupt_count",
    "truncated",
    "status",
    "last_checkpoint_at",
    "ended_at",
    "end_reason",
    "length_seconds",
    "outcome",
}
TEXT = {"last_reply_at", "failed_turns", "failed_turn_count", "reopen_offsets_ms", "reopen_count"}


class InvalidQuery(ValueError):
    """Malformed management input; never forward the input in an error."""


def identifier(value: str) -> str:
    try:
        return RECORD_ID.validate_python(value, strict=True)
    except ValueError:
        raise InvalidQuery from None


def _time(value: str) -> datetime:
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value
    ):
        raise InvalidQuery
    return datetime.fromisoformat(value)


def _utc(value: datetime) -> str:
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Query:
    start: str
    end: str
    filters: Mapping[str, str]
    size: int
    before: tuple[str, str] | None = None
    bucket: str | None = None

    @classmethod
    def parse(cls, params: Mapping[str, str], *, aggregate: bool = False) -> Query:
        values = dict(params)
        try:
            start, end = _time(values.pop("from")), _time(values.pop("to"))
            bucket = values.pop("bucket") if aggregate else None
            limit = BUCKETS[bucket][1] if bucket is not None else timedelta(days=31)
            if not timedelta() < end - start <= limit:
                raise InvalidQuery
            size = "100" if aggregate else values.pop("pageSize", "100")
            if not re.fullmatch(r"[1-9][0-9]?|100", size):
                raise InvalidQuery
            token = None if aggregate else values.pop("continuationToken", None)
            for key, value in values.items():
                if key in VISIT_FILTERS or key == "recordId":
                    identifier(value)
                elif key not in ENUMS or value not in ENUMS[key]:
                    raise InvalidQuery
            query = cls(_utc(start), _utc(end), values, int(size), bucket=bucket)
            if token is None:
                return query
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,1024}", token):
                raise InvalidQuery
            decoded = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
            if not isinstance(decoded, list) or len(decoded) != 4:
                raise InvalidQuery
            at, key = _utc(_time(decoded[1])), identifier(decoded[2])
            if not query.start <= at < query.end or token != query.cursor(at, key):
                raise InvalidQuery
            return cls(query.start, query.end, values, query.size, (at, key))
        except KeyError, TypeError, ValueError, RecursionError:
            raise InvalidQuery from None

    def cursor(self, at: str, key: str) -> str:
        scope = json.dumps([self.start, self.end, self.filters, self.size], sort_keys=True)
        digest = hashlib.sha256(scope.encode()).hexdigest()
        value = json.dumps([1, at, key, digest], separators=(",", ":"))
        return base64.urlsafe_b64encode(value.encode()).rstrip(b"=").decode()

    async def matches(
        self, repository: RecordRepository, at: datetime
    ) -> AsyncIterator[tuple[RecordSummary | None, datetime]]:
        """Yield one possible omission (None) before matches, with each row's expiry."""
        visits = not VISIT_FILTERS.isdisjoint(self.filters)
        # A missing match may be on either side of a page cursor.
        for warning in (True, False):
            if warning and not visits:
                continue
            async for state, expires in repository.candidates(
                start=self.start,
                end=self.end,
                at=at,
                filters=self.filters,
                before=None if warning else self.before,
                truncated_only=warning,
                summary=self.bucket is not None and not visits,
            ):
                record = state.effective(at)
                if "outcome" in self.filters and record.outcome != self.filters["outcome"]:
                    continue
                if visits:
                    assert isinstance(record, Record)
                    if not self.retained(record):
                        if warning:
                            yield None, expires
                            break
                        continue
                if not warning:
                    yield record, expires

    def retained(self, record: Record) -> bool:
        """Refused destinations are not visits; dropped rows are never inferred from counts."""
        f = self.filters
        return (
            ("revisionId" not in f or any(r.id == f["revisionId"] for r in record.revisions_used))
            and ("toolId" not in f or any(t.tool_id == f["toolId"] for t in record.tool_calls))
            and (
                "agentId" not in f
                or f["agentId"] in (record.entry_agent_id, record.current_agent_id)
                or any(
                    h.result == "applied" and h.to_agent_id == f["agentId"]
                    for h in record.handovers
                )
            )
            and (
                "communityId" not in f
                or f["communityId"] in (record.first_community_id, record.current_community_id)
                or any(
                    h.result == "applied" and h.community_id == f["communityId"]
                    for h in record.handovers
                )
            )
        )


def public_record(
    record: Record,
    *,
    latency: bool = False,
    voice: bool = False,
    linked: bool = False,
    summary: bool = False,
) -> dict[str, Any]:
    fields = PUBLIC | TEXT if record.channels == ("text",) else PUBLIC
    if voice:
        fields = fields | {"voice"}
    if linked:
        fields = fields | {"linked_id"}
    if summary:
        fields = fields | {"summary"}
    data = record.model_dump(mode="json", by_alias=True, include=fields)
    if latency:
        data["latency"] = {
            kind: turns.summary(50, 95) if turns else None
            for kind in KINDS
            for turns in [getattr(record.latency, kind, None)]
        }
    return data


@dataclass(frozen=True, slots=True)
class ReadResult:
    data: dict[str, Any] | list[dict[str, Any]]
    expires_at: datetime | None

    def check_expiry(self, now: datetime) -> None:
        if self.expires_at is not None and now >= self.expires_at:
            raise RecordUnavailable


async def live(repository: RecordRepository, utc_now: Callable[[], datetime]) -> ReadResult:
    at = utc_now()
    items: list[dict[str, Any]] = []
    expires = None
    size = 2
    async for record, expiry in repository.live_candidates(at):
        if record.effective(at).status != "active":
            continue
        position = record.model_dump(mode="json", by_alias=True, include=POSITION_FIELDS)
        position["elapsedSeconds"] = record.elapsed_ms(at) / 1000
        size += len(json.dumps(position, separators=(",", ":"))) + bool(items)
        if size > MAX_BYTES:
            raise RecordUnavailable
        items.append(position)
        expires = min(expires, expiry) if expires else expiry
    result = ReadResult(items, expires)
    result.check_expiry(utc_now())
    return result


async def detail(
    repository: RecordRepository,
    key: str,
    utc_now: Callable[[], datetime],
    *,
    latency: bool = False,
    voice: bool = False,
    linked: bool = False,
    summary: bool = False,
) -> ReadResult | None:
    at = utc_now()
    try:
        stored = await repository.load(key)
    except RecordExpired:
        return None
    if stored is None or utc_now() >= stored.expires_at:
        return None
    record = stored.record.effective(at)
    return ReadResult(
        public_record(record, latency=latency, voice=voice, linked=linked, summary=summary),
        stored.expires_at,
    )


async def page(
    repository: RecordRepository,
    query: Query,
    utc_now: Callable[[], datetime],
    *,
    latency: bool = False,
    voice: bool = False,
    summary: bool = False,
) -> ReadResult:
    at = utc_now()
    items: list[dict[str, Any]] = []
    expires = None
    token = None
    incomplete = False
    async for record, expiry in query.matches(repository, at):
        expires = min(expires, expiry) if expires else expiry
        if record is None:
            incomplete = True
            continue
        if len(items) == query.size:
            token = query.cursor(items[-1]["startedAt"], items[-1]["id"])
            break
        assert isinstance(record, Record)
        items.append(public_record(record, latency=latency, voice=voice, summary=summary))
    result = ReadResult(
        {"items": items, "continuationToken": token, "potentiallyIncomplete": incomplete}, expires
    )
    result.check_expiry(utc_now())
    return result
