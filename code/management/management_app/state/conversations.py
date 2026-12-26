"""Conversations state: running and past conversations, read on the server without content."""

import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.adapters.record_client import RecordClient
from management_app.observability import Telemetry
from management_app.reflex_security import ReflexEventGuard
from management_app.state.overview import READ_SECONDS, authorize_reader

Document = dict[str, Any]
Names = Mapping[str, tuple[str, str]]

PAGE_ROWS = 50
MAX_ROWS = 1000
NAMED_REVISIONS = 64
PERIODS = {
    "Last hour": timedelta(hours=1),
    "Last 24 hours": timedelta(hours=24),
    "Last 7 days": timedelta(days=7),
    "Last 30 days": timedelta(days=30),
}
DEFAULT_PERIOD = "Last 24 hours"
LONGEST_PERIOD = "Last 30 days"
OUTCOMES = {
    "error": "Error",
    "tool_timeout": "Tool timeout",
    "ended_at_routing": "Ended at routing",
    "caller_left": "Caller left",
    "resolved": "Resolved",
    "unresolved": "Unresolved",
}
TABLE, MORE = "conversations-table", "conversations-more"
CHANNELS = {"text": "Text", "voice": "Voice"}
UNKNOWN_AGENT = "Unknown agent"
# The runtime's parameters, and the names that the logs use for them.
FILTER_NAMES = {
    "channel": "channel",
    "outcome": "outcome",
    "communityId": "community",
    "revisionId": "revision",
    "agentId": "agent",
    "toolId": "tool",
    "recordId": "id",
}


def _now() -> datetime:
    return datetime.now(UTC)


def _instant(value: datetime) -> str:
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Query:
    """One fixed period and its filters, shared by the rows, the number and later pages."""

    period: Mapping[str, str]
    filters: Mapping[str, str] = field(repr=False)
    names: tuple[str, ...]

    @classmethod
    def of(cls, period: str, filters: Mapping[str, str]) -> Query:
        end = _now()
        names = [FILTER_NAMES[key] for key in filters]
        if period != DEFAULT_PERIOD and "recordId" not in filters:
            names.append("time")
        return cls(
            {"from": _instant(end - PERIODS[period]), "to": _instant(end)},
            dict(filters),
            tuple(names),
        )


@dataclass(frozen=True, slots=True)
class Row:
    """All that the browser learns about one conversation."""

    key: str
    start: str
    channel: str
    duration: str
    previous: str
    last: str
    agents: str
    # The last two names leave out others or may lack some.
    hides: bool
    incomplete: bool
    outcome: str


@dataclass(frozen=True, slots=True)
class Page:
    rows: list[Row]
    cursor: str | None = field(repr=False)
    incomplete: bool


@dataclass(frozen=True, slots=True)
class Number:
    total: int
    incomplete: bool


def length(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def _visited(record: Document) -> list[str]:
    """Every agent once, at its latest position; the current one is last."""
    reached = [
        record["entryAgentId"],
        *(row["toAgentId"] for row in record["handovers"] if row["result"] == "applied"),
        # An incomplete record can lack the last handovers.
        record["currentAgentId"],
    ]
    return list(dict.fromkeys(reversed(reached)))[::-1]


def _row(record: Document, names: Names, key: str) -> Row:
    agents = [names.get(agent, (UNKNOWN_AGENT, "")) for agent in _visited(record)]
    shown = [agent for agent in agents if agent[1] not in {"welcome", "goodbye"}] or agents
    started = datetime.fromisoformat(record["startedAt"]).astimezone(UTC)
    running = record["status"] == "active"
    return Row(
        key=key,
        start=f"{started.day} {started:%b, %H:%M}",
        channel=" and ".join(CHANNELS[channel] for channel in record["channels"]),
        duration="—" if running else length(record["lengthSeconds"]),
        previous=shown[-2][0] if len(shown) > 1 else "",
        last=shown[-1][0],
        agents=" › ".join(name for name, _ in agents),
        hides=len(agents) > len(shown[-2:]) or record["truncated"],
        incomplete=record["truncated"],
        outcome="Running" if running else OUTCOMES.get(record["outcome"], "Other"),
    )


@dataclass(frozen=True, slots=True)
class ConversationsServices:
    """Checks the role on every read and returns names, never ids or content."""

    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    records: RecordClient | None = field(repr=False)
    read_revision: Callable[[str], Awaitable[Document | None]] = field(repr=False)
    telemetry: Telemetry = field(repr=False)
    _names: OrderedDict[str, Names] = field(default_factory=OrderedDict, init=False, repr=False)

    async def _names_of(self, revisions: Iterable[str]) -> dict[str, Names]:
        """Names and roles per revision. A revision never changes, so each is read once."""

        async def read(revision: str) -> Names:
            if revision in self._names:
                self._names.move_to_end(revision)
                return self._names[revision]
            try:
                async with asyncio.timeout(READ_SECONDS):
                    document = await self.read_revision(revision)
                if document is None:
                    return {}
                names = {a["agentId"]: (a["name"], a["role"]) for a in document["agents"]}
            except Exception:
                return {}
            self._names[revision] = names
            if len(self._names) > NAMED_REVISIONS:
                self._names.popitem(last=False)
            return names

        wanted = list(dict.fromkeys(revisions))
        return dict(zip(wanted, await asyncio.gather(*map(read, wanted)), strict=True))

    async def _measured[T](
        self,
        query: Query,
        read: Callable[[RecordClient], Awaitable[T]],
        rows: Callable[[T], int | None],
    ) -> T:
        started = time.monotonic()
        result = None
        try:
            if self.records is None:
                raise RuntimeError("records_unavailable")
            result = await read(self.records)
            return result
        finally:
            self.telemetry.conversations_read(
                outcome="failure" if result is None else "success",
                seconds=time.monotonic() - started,
                rows=None if result is None else rows(result),
                filters=query.names,
            )

    async def page(
        self,
        sid: str,
        token: str,
        query: Query,
        *,
        cursor: str | None = None,
        first: int = 0,
        size: int = PAGE_ROWS,
    ) -> Page:
        authorize_reader(self.guard, self.test_role, sid, token)

        async def read(records: RecordClient) -> Page:
            params = {**query.period, **query.filters, "pageSize": str(size)}
            if cursor is not None:
                params["continuationToken"] = cursor
            answer = await records.list_records(params)
            items = answer["items"]
            names = await self._names_of(item["revision"]["id"] for item in items)
            rows = [
                _row(item, names[item["revision"]["id"]], str(first + index))
                for index, item in enumerate(items)
            ]
            return Page(rows, answer["continuationToken"], answer["potentiallyIncomplete"])

        return await self._measured(query, read, lambda page: len(page.rows))

    async def number(self, sid: str, token: str, query: Query) -> Number:
        authorize_reader(self.guard, self.test_role, sid, token)

        async def read(records: RecordClient) -> Number:
            answer = await records.aggregates({**query.period, **query.filters, "bucket": "hour"})
            return Number(answer["totals"]["total"], answer["potentiallyIncomplete"])

        return await self._measured(query, read, lambda number: None)


class ConversationsState(rx.State):
    period: str = DEFAULT_PERIOD
    rows: list[Row] = []
    loading: bool = True
    failed: bool = False
    # "none" without any conversation, "no_match" when only the filters leave nothing.
    empty: str = ""
    count: str = "…"
    count_failed: bool = False
    incomplete: bool = False
    more: bool = False
    more_loading: bool = False
    more_failed: bool = False
    limited: bool = False
    _query: Query | None = None
    _cursor: str | None = None
    _total: int | None = None
    # A tab has one load at a time. A newer request makes it start again when it returns.
    _wanted: int = 0
    _reading: bool = False

    def _connection(self) -> tuple[ConversationsServices, str, str]:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "conversations_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, ConversationsServices):
            raise RuntimeError("conversations_unavailable")
        session = self.router.session
        return services, session.session_id, session.client_token

    def _current_query(self) -> Query:
        return Query.of(self.period, {})

    def _show_count(self) -> None:
        if self._total is None:
            self.count = "Number unavailable" if self.count_failed else "…"
            return
        noun = "conversation" if self._total == 1 else "conversations"
        self.count = f"{'At least ' if self.incomplete else ''}{self._total:,} {noun}"

    def _add(self, page: Page) -> None:
        self.rows = [*self.rows, *page.rows]
        self._cursor = page.cursor
        self.limited = page.cursor is not None and len(self.rows) >= MAX_ROWS
        self.more = page.cursor is not None and not self.limited
        self.incomplete = self.incomplete or page.incomplete
        self._show_count()

    def _reset(self) -> None:
        self.rows, self.empty = [], ""
        self.loading, self.failed, self.count_failed, self.incomplete = True, False, False, False
        self.more = self.more_loading = self.more_failed = self.limited = False
        self._cursor = self._total = None
        self._show_count()

    @rx.event
    def clear_filters(self) -> Any:
        self.period = LONGEST_PERIOD
        return ConversationsState.load

    @rx.event(background=True)
    async def load(self) -> None:
        async with self:
            self._wanted += 1
            if self._reading:
                return
            self._reading = True
        try:
            while not await self._load_latest():
                pass
        except BaseException:
            async with self:
                self._reading = False
            raise

    async def _load_latest(self) -> bool:
        """Read the rows, then the number; False when a newer request replaced this one."""
        async with self:
            wanted = self._wanted
            self._reset()
            query = self._query = self._current_query()
            everything = not query.filters and self.period == LONGEST_PERIOD
        page, empty = None, ""
        try:
            async with self:
                services, sid, token = self._connection()
            page = await services.page(sid, token, query)
            if not page.rows:
                recent = page
                if not everything:
                    recent = await services.page(sid, token, Query.of(LONGEST_PERIOD, {}), size=1)
                empty = "no_match" if recent.rows else "none"
        except Exception:
            page = None
        async with self:
            if wanted != self._wanted:
                return False
            self.loading = False
            if page is None:
                self.failed, self._reading = True, False
                return True
            self._add(page)
            self.empty = empty
        try:
            async with self:
                services, sid, token = self._connection()
            number = await services.number(sid, token, query)
        except Exception:
            number = None
        async with self:
            if wanted != self._wanted:
                return False
            if number is None:
                self.count_failed = True
            else:
                self._total = number.total
                self.incomplete = self.incomplete or number.incomplete
            self._show_count()
            self._reading = False
        return True

    @rx.event(background=True)
    async def load_more(self) -> Any:
        async with self:
            query, cursor, wanted = self._query, self._cursor, self._wanted
            if query is None or not self.more or self.more_loading:
                return None
            self.more_loading, self.more_failed = True, False
            first = len(self.rows)
        try:
            async with self:
                services, sid, token = self._connection()
            page = await services.page(sid, token, query, cursor=cursor, first=first)
        except Exception:
            page = None
        async with self:
            if wanted != self._wanted:
                return None
            self.more_loading = False
            if page is None:
                self.more_failed = True
                return None
            self._add(page)
            # The button goes away with the last page, so the focus moves to its place.
            return None if self.more else rx.set_focus(MORE)
