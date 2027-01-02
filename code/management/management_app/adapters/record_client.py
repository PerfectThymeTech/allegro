"""Server-only, workload-authenticated reads of the runtime's v1 conversation records."""

import asyncio
import json
import math
import re
import time
from datetime import datetime
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, TypeAdapter, model_validator
from pydantic.alias_generators import to_camel

from management_app.adapters.test_session_client import WorkloadCredential
from management_app.api.configuration import unique_object
from management_app.settings import ORIGIN

PATH = "/v1/conversation-records"
READ_SECONDS = 5
MAX_BYTES = 4 * 1024 * 1024
# `records_off`: the runtime has no record store, so reading again never helps.
ERRORS = {
    400: {"invalid_request"},
    401: {"unauthorized"},
    403: {"forbidden"},
    404: {"record_not_found"},
    503: {"records_unavailable", "records_off"},
}
ID = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
RANGE_PARAMS = {
    "from",
    "to",
    "origin",
    "channel",
    "outcome",
    "communityId",
    "revisionId",
    "agentId",
    "toolId",
    "recordId",
}
LIST_PARAMS = RANGE_PARAMS | {"pageSize", "continuationToken"}
AGGREGATE_PARAMS = RANGE_PARAMS | {"bucket"}
Identifier = Annotated[str, Field(pattern=ID)]
Count = Annotated[int, Field(ge=0)]
Line = Annotated[str, Field(pattern=r"^[^0-9\r\n]+$", max_length=160)]
Milliseconds = Annotated[int, Field(ge=0, le=60_000)]
Failure = Literal[
    "lost_client",
    "unauthorized",
    "forbidden",
    "settings_not_supported",
    "limit_exceeded",
    "capacity_unavailable",
    "invalid_request",
    "upstream_unavailable",
    "internal_error",
]
Outcome = Literal[
    "error", "tool_timeout", "advisor", "ended_at_routing", "caller_left", "resolved", "unresolved"
]


def _timestamp(value: str) -> str:
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z", value
    ):
        raise ValueError
    datetime.fromisoformat(value)
    return value


Time = Annotated[str, AfterValidator(_timestamp)]


class _Body(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
        alias_generator=to_camel,
        allow_inf_nan=False,
    )


class _Revision(_Body):
    id: Identifier
    number: int = Field(ge=1)


class _Handover(_Body):
    from_agent_id: Identifier
    to_agent_id: Identifier
    community_id: Identifier | None
    path: Literal["peer", "direct", "routing", "lifecycle"]
    result: Literal[
        "applied", "refused_graph", "refused_stale", "refused_budget", "refused_step_limit"
    ]
    offset_ms: Count


class _Call(_Body):
    tool_id: Identifier
    action_name: str = Field(min_length=1, max_length=128)
    offset_ms: Count
    duration_ms: Count
    outcome: Literal["ok", "error", "timeout", "denied"]


class _FailedTurn(_Body):
    offset_ms: Count
    code: Failure


class _Position(_Body):
    id: Identifier
    started_at: Time
    channels: list[Literal["text", "voice"]] = Field(min_length=1, max_length=1)
    current_agent_id: Identifier
    current_community_id: Identifier | None


class _Live(_Position):
    elapsed_seconds: float = Field(ge=0)


_LIVE_ROWS = TypeAdapter(list[_Live])


def _not_null[T](value: T | None) -> T:
    """Older runtimes leave the field out. None of them sends null."""
    if value is None:
        raise ValueError
    return value


class _TurnLatency(_Body):
    turns: int = Field(ge=1)
    estimated: Count
    p50_ms: Milliseconds
    p95_ms: Milliseconds

    @model_validator(mode="after")
    def estimated_turns(self) -> Self:
        if self.estimated > self.turns:
            raise ValueError
        return self


class _TotalTurnLatency(_TurnLatency):
    p99_ms: Milliseconds


class _Latency(_Body):
    audible: _TurnLatency | None
    reply: _TurnLatency | None


class _TotalLatency(_Body):
    audible: _TotalTurnLatency | None
    reply: _TotalTurnLatency | None


class _Summary(_Body):
    reason: str = Field(pattern=r"^[^0-9\s]+( [^0-9\s]+){0,4}$", max_length=60)
    result: Line
    next_step: Annotated[Line | None, AfterValidator(_not_null)] = None
    open_question: Annotated[Line | None, AfterValidator(_not_null)] = None
    mood: Literal["good", "neutral", "bad", "not_clear"]


class _Record(_Position):
    schema_version: Literal["1.0.0"]
    status: Literal["active", "ended"]
    origin: Literal["production", "console_test", "simulated_caller", "quality_run"]
    run_id: Identifier | None = None
    item_id: Identifier | None = None
    revision: _Revision
    revisions_used: list[_Revision] = Field(min_length=1, max_length=8)
    entry_agent_id: Identifier
    first_community_id: Identifier | None
    last_checkpoint_at: Time
    last_reply_at: Time | None = None
    handovers: list[_Handover] = Field(max_length=256)
    tool_calls: list[_Call] = Field(max_length=256)
    interrupt_offsets_ms: list[Count] = Field(max_length=256)
    switches: list[Any] = Field(max_length=0)
    failed_turns: list[_FailedTurn] | None = Field(default=None, max_length=256)
    reopen_offsets_ms: list[Count] | None = Field(default=None, max_length=256)
    handover_count: Count
    tool_call_count: Count
    interrupt_count: Count
    switch_count: int = Field(ge=0, le=0)
    failed_turn_count: Count | None = None
    reopen_count: Count | None = None
    truncated: bool
    ended_at: Time | None = None
    length_seconds: float | None = Field(default=None, ge=0)
    end_reason: (
        Failure
        | Literal[
            "stopped",
            "inactivity",
            "time_limit",
            "ended_by_server",
            "service_unavailable",
            "goodbye",
            "idle",
            "runtime_restart",
        ]
        | None
    ) = None
    outcome: Outcome | None = None
    latency: Annotated[_Latency | None, AfterValidator(_not_null)] = None
    voice: Annotated[
        str | None, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$"), AfterValidator(_not_null)
    ] = None
    summary: Annotated[_Summary | None, AfterValidator(_not_null)] = None
    linked_id: Annotated[Identifier | None, AfterValidator(_not_null)] = None

    @model_validator(mode="after")
    def conditional_fields(self) -> Self:
        text = self.channels == ["text"]
        ended = self.status == "ended"
        end_fields = {"ended_at", "length_seconds", "end_reason", "outcome"}
        text_fields = {"failed_turns", "failed_turn_count", "reopen_offsets_ms", "reopen_count"}
        for fields, required in ((end_fields, ended), (text_fields, text)):
            if required:
                if any(getattr(self, key) is None for key in fields):
                    raise ValueError
            elif fields & self.model_fields_set:
                raise ValueError
        if self.summary and not ended:
            raise ValueError
        if ("last_reply_at" in self.model_fields_set) != text or (text and self.voice):
            raise ValueError
        if (
            ended
            and self.end_reason not in ("runtime_restart", "service_unavailable")
            and text != (self.end_reason in ("idle", "goodbye"))
        ):
            raise ValueError
        for key in {"run_id", "item_id"} & self.model_fields_set:
            if self.origin in ("production", "console_test") or getattr(self, key) is None:
                raise ValueError
        if len({(r.id, r.number) for r in self.revisions_used}) != len(self.revisions_used):
            raise ValueError
        rows = len(self.handovers) + len(self.tool_calls) + len(self.interrupt_offsets_ms)
        if rows + len(self.failed_turns or []) + len(self.reopen_offsets_ms or []) > 256:
            raise ValueError
        return self


class _Page(_Body):
    items: list[_Record] = Field(max_length=100)
    continuation_token: str | None = Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=1024)
    potentially_incomplete: bool


class _Counts(_Body):
    total: Count
    by_channel: dict[Literal["text", "voice"], Count]
    switches: Count
    by_outcome: dict[Outcome, Count]
    by_first_community: dict[Identifier, Count]
    interrupts: Count
    latency: Annotated[_TotalLatency | None, AfterValidator(_not_null)] = None


class _Bucket(_Body):
    start: Time
    counts: _Counts


class _Aggregates(_Body):
    bucket: Literal["5m", "hour", "day"]
    buckets: list[_Bucket] = Field(max_length=745)
    totals: _Counts
    potentially_incomplete: bool


class RecordReadError(Exception):
    """Only fixed runtime error codes cross this boundary."""


class RecordsOff(RecordReadError):
    """The runtime has no record store, so trying again can't help."""


def _checked(
    status: int, raw: bytearray, key: str | None, bucket: str | None
) -> dict[str, Any] | list[dict[str, Any]]:
    try:
        body = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        if status != 200:
            if status == 404 and key in {"aggregates", "live"}:
                raise RecordReadError("records_unavailable")
            for code in ERRORS.get(status, ()):
                if body == {"error": {"code": code}}:
                    raise (RecordsOff if code == "records_off" else RecordReadError)(code)
            raise RecordReadError("records_unavailable")
        if key == "live":
            _LIVE_ROWS.validate_python(body, strict=True)
            return list(body)
        if key == "aggregates":
            if _Aggregates.model_validate(body).bucket != bucket:
                raise ValueError
        elif key is None:
            _Page.model_validate(body)
        elif _Record.model_validate(body).id != key:
            raise ValueError
        return dict(body)
    except ValueError, RecursionError, OverflowError:
        raise ValueError("invalid_record_response") from None


class RecordClient:
    def __init__(
        self,
        *,
        endpoint: str,
        approved_hosts: frozenset[str],
        audience: str,
        credential: WorkloadCredential,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        parts = urlsplit(endpoint)
        if (
            not ORIGIN.fullmatch(endpoint)
            or not parts.hostname
            or parts.hostname not in approved_hosts
            or parts.port not in (None, 443)
            or credential is None
        ):
            raise ValueError("invalid_record_binding")
        self._url = "https://" + parts.netloc + PATH
        self._scope = f"api://{UUID(audience)}/.default"
        self._credential, self._transport = credential, transport

    async def list_records(
        self, params: dict[str, str], *, summaries: bool = False
    ) -> dict[str, Any]:
        if not {"from", "to"} <= params.keys() <= LIST_PARAMS:
            raise ValueError("invalid_record_query")
        return await self._read(None, dict(params), summaries)

    async def aggregates(self, params: dict[str, str]) -> dict[str, Any]:
        if not {"from", "to", "bucket"} <= params.keys() <= AGGREGATE_PARAMS:
            raise ValueError("invalid_record_query")
        return await self._read("aggregates", dict(params))

    async def detail(self, key: str, *, summaries: bool = False) -> dict[str, Any]:
        if not re.fullmatch(ID, key) or key in {"live", "aggregates"}:
            raise ValueError("invalid_record_id")
        return await self._read(key, {}, summaries)

    async def live(self) -> list[dict[str, Any]]:
        result = await self._request("live", {})
        assert isinstance(result, list)
        return result

    async def _read(
        self, key: str | None, params: dict[str, str], summaries: bool = False
    ) -> dict[str, Any]:
        result = await self._request(key, params, summaries)
        assert isinstance(result, dict)
        return result

    async def _request(
        self, key: str | None, params: dict[str, str], summaries: bool = False
    ) -> dict[str, Any] | list[dict[str, Any]]:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + READ_SECONDS
        try:
            async with asyncio.timeout_at(deadline):
                token = await self._credential.get_token(self._scope)
                if (
                    not token.token
                    or not math.isfinite(token.expires_on)
                    or token.expires_on <= time.time()
                ):
                    raise RecordReadError("records_unavailable")
                async with httpx.AsyncClient(
                    transport=self._transport,
                    follow_redirects=False,
                    trust_env=False,
                    timeout=httpx.Timeout(READ_SECONDS),
                ) as client:
                    async with client.stream(
                        "GET",
                        self._url if key is None else self._url + "/" + key,
                        params=params,
                        headers={
                            "Authorization": "Bearer " + token.token,
                            "Accept": "application/json",
                            "Accept-Encoding": "identity",
                            "Prefer": "turn-latency, call-voice, linked-record"
                            + (", conversation-summary" if summaries else ""),
                        },
                    ) as response:
                        if (
                            response.headers.get("content-encoding", "identity") != "identity"
                            or response.headers.get("content-type", "").split(";")[0]
                            != "application/json"
                        ):
                            raise RecordReadError("records_unavailable")
                        raw = bytearray()
                        async for chunk in response.aiter_bytes():
                            if len(raw) + len(chunk) > MAX_BYTES:
                                raise RecordReadError("records_unavailable")
                            raw.extend(chunk)
        except Exception:
            raise RecordReadError("records_unavailable") from None
        result = _checked(response.status_code, raw, key, params.get("bucket"))
        if loop.time() >= deadline:
            raise RecordReadError("records_unavailable")
        return result
