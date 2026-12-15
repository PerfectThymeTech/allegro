"""Bounded management reads over committed records, independent of the writer and sweeper."""

import base64
import hashlib
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, get_args

from caller_runtime.adapters.record_repository import (
    RECORD_ID,
    RecordExpired,
    RecordRepository,
    RecordUnavailable,
)
from caller_runtime.domain.records import Channel, Origin, Outcome, Record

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

    @classmethod
    def parse(cls, params: Mapping[str, str]) -> Query:
        values = dict(params)
        try:
            start, end = _time(values.pop("from")), _time(values.pop("to"))
            if not timedelta() < end - start <= timedelta(days=31):
                raise InvalidQuery
            size = values.pop("pageSize", "100")
            if not re.fullmatch(r"[1-9][0-9]?|100", size):
                raise InvalidQuery
            token = values.pop("continuationToken", None)
            for key, value in values.items():
                if key in VISIT_FILTERS or key == "recordId":
                    identifier(value)
                elif key not in ENUMS or value not in ENUMS[key]:
                    raise InvalidQuery
            query = cls(_utc(start), _utc(end), values, int(size))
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


def public_record(record: Record) -> dict[str, Any]:
    fields = PUBLIC | TEXT if record.channels == ("text",) else PUBLIC
    return record.model_dump(mode="json", by_alias=True, include=fields)


@dataclass(frozen=True, slots=True)
class ReadResult:
    data: dict[str, Any]
    expires_at: datetime | None

    def check_expiry(self, now: datetime) -> None:
        if self.expires_at is not None and now >= self.expires_at:
            raise RecordUnavailable


async def detail(
    repository: RecordRepository, key: str, utc_now: Callable[[], datetime]
) -> ReadResult | None:
    at = utc_now()
    try:
        stored = await repository.load(key)
    except RecordExpired:
        return None
    if stored is None or utc_now() >= stored.expires_at:
        return None
    return ReadResult(public_record(stored.record.effective(at)), stored.expires_at)


async def page(
    repository: RecordRepository, query: Query, utc_now: Callable[[], datetime]
) -> ReadResult:
    at = utc_now()
    items: list[dict[str, Any]] = []
    expires = None
    token = None
    incomplete = False
    # An omitted match can precede the cursor or follow the final result. Scan only
    # truncated candidates for that warning, independently of the bounded page.
    for warning in (True, False):
        if warning and VISIT_FILTERS.isdisjoint(query.filters):
            continue
        async for stored in repository.candidates(
            start=query.start,
            end=query.end,
            at=at,
            filters=query.filters,
            before=None if warning else query.before,
            truncated_only=warning,
        ):
            record = stored.record.effective(at)
            if "outcome" in query.filters and record.outcome != query.filters["outcome"]:
                continue
            if warning:
                if query.retained(record):
                    continue
                incomplete = True
                expires = stored.expires_at
                break
            if not query.retained(record):
                continue
            expires = min(expires, stored.expires_at) if expires else stored.expires_at
            if len(items) == query.size:
                token = query.cursor(items[-1]["startedAt"], items[-1]["id"])
                break
            items.append(public_record(record))
    result = ReadResult(
        {"items": items, "continuationToken": token, "potentiallyIncomplete": incomplete}, expires
    )
    result.check_expiry(utc_now())
    return result
