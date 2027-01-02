"""Conversations state: running and past conversations, read on the server.

Only an editor gets content: the short summary of a conversation."""

import asyncio
import re
import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Iterator, Mapping
from contextlib import ExitStack, asynccontextmanager, contextmanager, suppress
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.adapters.record_client import RecordClient, RecordReadError, RecordsOff
from management_app.observability import Telemetry
from management_app.services.audible_latency import conversation
from management_app.state.conversation_insights import ConversationInsightsState
from management_app.state.conversation_panel import ConversationPanel
from management_app.state.conversation_timeline import (
    CHANNELS,
    OUTCOMES,
    Names,
    Timeline,
    channel_label,
    length,
    timeline,
)
from management_app.state.overview import READ_SECONDS
from management_app.state.overview_traffic import leave

Document = dict[str, Any]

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
TABLE, MORE, SEARCH = "conversations-table", "conversations-more", "conversations-search"
NUMBER = "conversations-number"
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
PARAMETERS = {name: parameter for parameter, name in FILTER_NAMES.items()}
MENUS = ("channel", "outcome", "community", "revision")
SEARCHED = {"agent": "Agent", "tool": "Tool"}
RECENT_REVISIONS = 100
RECORD_ID = re.compile(r"(?:test-)?[0-9a-f]{32}")
# How the ID of the frozen copy starts that a conversation with a draft names.
TESTED_COPY = "test-copy-"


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
class Option:
    """One offered choice: its position instead of the id behind it."""

    key: str
    label: str
    kind: str = ""


ALL = Option("all", "All")


@dataclass(frozen=True, slots=True)
class Offer:
    """The ids and names that the user can filter by; None could not be read."""

    published: Mapping[str, list[tuple[str, str]]] = field(repr=False)
    revisions: list[tuple[str, str]] | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class Row:
    """All that the browser learns about one conversation."""

    key: str
    start: str
    channel: str
    duration: str
    # The p95 of the waits for an answer, and whether it is above the target.
    audible: str
    slow: bool
    previous: str
    last: str
    agents: str
    # Empty for a reader who may not see summaries.
    reason: str
    # The last two names leave out others or may lack some.
    hides: bool
    incomplete: bool
    outcome: str


@dataclass(frozen=True, slots=True)
class Page:
    rows: list[Row]
    # Whether the reader may see summaries.
    summaries: bool
    ids: list[str] = field(repr=False)
    cursor: str | None = field(repr=False)
    incomplete: bool


@dataclass(frozen=True, slots=True)
class Number:
    total: int
    incomplete: bool


@dataclass(frozen=True, slots=True)
class Detail:
    """One read of a conversation; it exists only if the reader has a role."""

    record_id: str = field(repr=False)
    state: Literal["shown", "gone", "failed"]
    timeline: Timeline | None = None


def _visited(record: Document) -> list[str]:
    """Every agent once, at its latest position; the current one is last."""
    reached = [
        record["entryAgentId"],
        *(row["toAgentId"] for row in record["handovers"] if row["result"] == "applied"),
        # An incomplete record can lack the last handovers.
        record["currentAgentId"],
    ]
    return list(dict.fromkeys(reversed(reached)))[::-1]


def _row(record: Document, names: Names, key: str, *, reasons: bool) -> Row:
    agents = [names.agents.get(agent, (names.unknown, "")) for agent in _visited(record)]
    shown = [agent for agent in agents if agent[1] not in {"welcome", "goodbye"}] or agents
    running = record["status"] == "active"
    audible, slow = conversation(record.get("latency"))
    return Row(
        key=key,
        start=record["startedAt"],
        channel=channel_label(record),
        duration="—" if running else length(record["lengthSeconds"]),
        audible=audible,
        slow=slow,
        previous=shown[-2][0] if len(shown) > 1 else "",
        last=shown[-1][0],
        agents=" › ".join(name for name, _ in agents),
        reason=record.get("summary", {"reason": "No summary"})["reason"] if reasons else "",
        hides=len(agents) > len(shown[-2:]) or record["truncated"],
        incomplete=record["truncated"],
        outcome="Running" if running else OUTCOMES.get(record["outcome"], "Other"),
    )


def _numbered(labels: Iterable[str]) -> list[Option]:
    return [Option(str(index), label) for index, label in enumerate(labels)]


class Turn:
    """The one longer read of a person: a load of the page, or its next rows."""

    def __init__(self) -> None:
        self._over = False
        self._running: asyncio.Timeout | None = None

    def end(self) -> None:
        if self._running is not None and not self._over:
            self._running.reschedule(asyncio.get_running_loop().time())
        self._over = True

    @asynccontextmanager
    async def reading(self) -> AsyncIterator[None]:
        """Fail once the turn is over: before the read, during it, or with a late answer."""
        if not self._over:
            try:
                async with asyncio.timeout(None) as self._running:
                    yield
            finally:
                self._running = None
        if self._over:
            raise TimeoutError


@dataclass(frozen=True, slots=True)
class ConversationsServices:
    """Checks the role on every read and returns names, never ids. Only editors get summaries."""

    authorize: Callable[[str, str], bool] = field(repr=False)
    person: Callable[[str, str], str] = field(repr=False)
    records: RecordClient | None = field(repr=False)
    read_revision: Callable[[str], Awaitable[Document | None]] = field(repr=False)
    read_active: Callable[[], Awaitable[tuple[Document, str] | None]] = field(repr=False)
    list_revisions: Callable[..., Awaitable[list[Document]]] = field(repr=False)
    telemetry: Telemetry = field(repr=False)
    fetch_status: Callable[[], Awaitable[Document]] | None = field(default=None, repr=False)
    _names: OrderedDict[str, Names] = field(default_factory=OrderedDict, init=False, repr=False)
    _reads: dict[str, asyncio.Task[Names]] = field(default_factory=dict, init=False, repr=False)
    _turns: dict[str, Turn] = field(default_factory=dict, init=False, repr=False)

    def end_turn(self, person: str) -> None:
        if person in self._turns:
            self._turns[person].end()

    @contextmanager
    def turn(self, sid: str, token: str) -> Iterator[Turn]:
        """A person's newest longer read ends their older one, in every tab of this server."""
        person = self.person(sid, token)
        self.end_turn(person)
        turn = self._turns[person] = Turn()
        try:
            yield turn
        finally:
            if self._turns.get(person) is turn:
                del self._turns[person]

    async def _read_names(self, revision: str) -> Names:
        try:
            async with asyncio.timeout(READ_SECONDS):
                if revision == TESTED_COPY:
                    # The live version changes, so nothing is kept.
                    live = await self.read_active()
                    if live is None:
                        return Names()
                    return replace(Names.of(live[0]), unknown="Agent of a draft")
                document = await self.read_revision(revision)
            if document is None:
                return Names()
            names = Names.of(document)
        except Exception:
            return Names()
        self._names[revision] = names
        if len(self._names) > NAMED_REVISIONS:
            self._names.popitem(last=False)
        return names

    async def _names_of(self, revisions: Iterable[str]) -> dict[str, Names]:
        """Names and roles per revision. A revision never changes, so each is read once."""

        async def read(revision: str) -> Names:
            if revision.startswith(TESTED_COPY):
                # One read of the live version serves all copies.
                revision = TESTED_COPY
            if revision in self._names:
                self._names.move_to_end(revision)
                return self._names[revision]
            if revision not in self._reads:
                task = self._reads[revision] = asyncio.create_task(self._read_names(revision))
                task.add_done_callback(lambda _: self._reads.pop(revision, None))
            # A reader that leaves doesn't end the read for the others.
            return await asyncio.shield(self._reads[revision])

        wanted = list(dict.fromkeys(revisions))
        return dict(zip(wanted, await asyncio.gather(*map(read, wanted)), strict=True))

    async def _measured[T](
        self,
        query: Query,
        turn: Turn,
        read: Callable[[RecordClient], Awaitable[T]],
        rows: Callable[[T], int | None],
    ) -> T:
        started = time.monotonic()
        result = None
        try:
            if self.records is None:
                raise RuntimeError("records_unavailable")
            async with turn.reading():
                answer = await read(self.records)
            # A late answer of an ended read never gets here, so it counts as a failure.
            result = answer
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
        turn: Turn,
        *,
        cursor: str | None = None,
        first: int = 0,
        size: int = PAGE_ROWS,
    ) -> Page:
        editor = self.authorize(sid, token)

        async def read(records: RecordClient) -> Page:
            params = {**query.period, **query.filters, "pageSize": str(size)}
            if cursor is not None:
                params["continuationToken"] = cursor
            answer = await records.list_records(params, summaries=editor)
            items = answer["items"]
            names = await self._names_of(item["revision"]["id"] for item in items)
            # The role can be lost while the rows are read.
            reasons = self.authorize(sid, token) and editor
            rows = [
                _row(item, names[item["revision"]["id"]], str(first + index), reasons=reasons)
                for index, item in enumerate(items)
            ]
            return Page(
                rows,
                reasons,
                [item["id"] for item in items],
                answer["continuationToken"],
                answer["potentiallyIncomplete"],
            )

        return await self._measured(query, turn, read, lambda page: len(page.rows))

    async def number(self, sid: str, token: str, query: Query, turn: Turn) -> Number:
        self.authorize(sid, token)

        async def read(records: RecordClient) -> Number:
            answer = await records.aggregates({**query.period, **query.filters, "bucket": "hour"})
            return Number(answer["totals"]["total"], answer["potentiallyIncomplete"])

        return await self._measured(query, turn, read, lambda number: None)

    async def _voices_of(self, record: Document) -> dict[str, str]:
        """The names of the voices, or nothing if they can't be read: then the id is shown."""
        if "voice" not in record or self.fetch_status is None:
            return {}
        try:
            async with asyncio.timeout(READ_SECONDS):
                status = await self.fetch_status()
            return {voice["id"]: voice["name"] for voice in status["supportedVoices"]}
        except Exception:
            return {}

    async def detail(self, sid: str, token: str, key: str) -> Detail:
        editor = self.authorize(sid, token)
        started = time.monotonic()
        result = Detail(key, "failed")
        try:
            if self.records is None:
                raise RuntimeError("records_unavailable")
            record = await self.records.detail(key, summaries=editor)
            revision = record["revision"]["id"]
            names, voices = await asyncio.gather(
                self._names_of([revision]), self._voices_of(record)
            )
            result = Detail(key, "shown", timeline(record, names[revision], voices))
        except Exception as error:
            # The state says that the read failed, unless the record is gone.
            if isinstance(error, RecordReadError) and str(error) == "record_not_found":
                result = Detail(key, "gone")
        finally:
            self.telemetry.conversation_detail(
                outcome="failure" if result.state == "failed" else "success",
                seconds=time.monotonic() - started,
            )
        # The role can be lost while the record is read. The id needs it in every state.
        editor = self.authorize(sid, token) and editor
        if (shown := result.timeline) is not None:
            summary = shown.summary if editor else []
            result = replace(result, timeline=replace(shown, summary=summary, summarized=editor))
        return result

    async def offer(self, sid: str, token: str) -> Offer:
        """The published revision's names, and the newest revisions by number."""
        self.authorize(sid, token)
        async with asyncio.timeout(READ_SECONDS):
            active = await self.read_active()
        if active is None:
            return Offer({}, [])
        document = active[0]
        published = {
            name: [(item[key], item["name"]) for item in document.get(group, [])]
            for name, group, key in (
                ("community", "communities", "communityId"),
                ("agent", "agents", "agentId"),
                ("tool", "tools", "toolId"),
            )
        }
        try:
            async with asyncio.timeout(READ_SECONDS):
                listed = await self.list_revisions(
                    before=document["revisionNumber"] + 1, limit=RECENT_REVISIONS
                )
        except Exception:
            return Offer(published, None)
        return Offer(published, [(row["id"], f"R{row['revisionNumber']}") for row in listed])


class ConversationsState(ConversationPanel, rx.State):
    period: str = DEFAULT_PERIOD
    options: dict[str, list[Option]] = {
        "channel": _numbered(CHANNELS.values()),
        "outcome": _numbered(OUTCOMES.values()),
        "community": [],
        "revision": [],
    }
    chosen: dict[str, Option] = dict.fromkeys(MENUS, ALL)
    search: str = ""
    # Counts the texts that the server put into the search field.
    search_reset: int = 0
    matches: list[Option] = []
    no_match: bool = False
    by_id: bool = False
    rows: list[Row] = []
    # Whether the reader may see summaries.
    summaries: bool = False
    loading: bool = True
    # The runtime has no conversation records. Only an answer changes it, never a new read.
    off: bool = False
    # The list has answered since the page opened, so `off` is known. Until then no other
    # card shows an error that records being off could explain.
    answered: bool = False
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
    # What the positions stand for, and the picked (id, name) per filter.
    _offered: dict[str, list[tuple[str, str]]] = {
        "channel": list(CHANNELS.items()),
        "outcome": list(OUTCOMES.items()),
        "community": [],
        "revision": [],
        "agent": [],
        "tool": [],
    }
    _picked: dict[str, tuple[str, str]] = {}
    # Every suggestion shown in this tab; its position is its key, so a refresh can't move it.
    _suggested: list[tuple[str, tuple[str, str]]] = []
    _record_id: str = ""
    _query: Query | None = None
    _cursor: str | None = None
    _total: int | None = None
    # A tab has one read at a time. What is asked for meanwhile waits: the newest load first,
    # which drops a late answer, then the next page.
    _wanted: int = 0
    _loaded: int = 0
    _reading: bool = False

    def _connection(self) -> tuple[ConversationsServices, str, str]:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "conversations_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, ConversationsServices):
            raise RuntimeError("conversations_unavailable")
        session = self.router.session
        return services, session.session_id, session.client_token

    def _current_query(self) -> Query:
        if self._record_id:
            return Query.of(LONGEST_PERIOD, {"recordId": self._record_id})
        return Query.of(self.period, {PARAMETERS[kind]: i for kind, (i, _) in self._picked.items()})

    def _show_choices(self) -> None:
        """Menus offer their picked choice too, even if a newer revision no longer has it."""
        offered, chosen = dict(self._offered), dict.fromkeys(MENUS, ALL)
        for kind, picked in self._drop(*SEARCHED).items():
            if picked[0] not in [identifier for identifier, _ in offered[kind]]:
                offered[kind] = [*offered[kind], picked]
        options = {kind: _numbered(name for _, name in offered[kind]) for kind in MENUS}
        for kind in chosen.keys() & self._picked.keys():
            position = [identifier for identifier, _ in offered[kind]].index(self._picked[kind][0])
            chosen[kind] = options[kind][position]
        self._offered, self.options, self.chosen = offered, options, chosen

    def _drop(self, *kinds: str) -> dict[str, tuple[str, str]]:
        return {kind: picked for kind, picked in self._picked.items() if kind not in kinds}

    def _show_count(self) -> None:
        if self._total is None:
            self.count = "Number unavailable" if self.count_failed else "…"
            return
        noun = "conversation" if self._total == 1 else "conversations"
        self.count = f"{'At least ' if self.incomplete else ''}{self._total:,} {noun}"

    def _keep_summaries(self, allowed: bool) -> None:
        """Who may not see summaries any more keeps none that an earlier read has brought."""
        if not allowed:
            self.rows = [replace(row, reason="") for row in self.rows]
            self.timeline = replace(self.timeline, summary=[], summarized=False)
        self.summaries = self.summaries and allowed

    def _check_summaries(self) -> None:
        """A failed read brings no answer about the role, so ask for it."""
        allowed = False
        with suppress(Exception):
            services, sid, token = self._connection()
            allowed = services.authorize(sid, token)
        self._keep_summaries(allowed)

    def _add(self, page: Page) -> None:
        self._keep_summaries(page.summaries)
        self.rows = [*self.rows, *page.rows]
        self._list(page.ids)
        self._cursor = page.cursor
        self.limited = page.cursor is not None and len(self.rows) >= MAX_ROWS
        self.more = page.cursor is not None and not self.limited
        self.incomplete = self.incomplete or page.incomplete
        self._show_count()

    def _reset(self) -> None:
        self.rows, self.empty, self._ids = [], "", {}
        self.loading, self.failed, self.count_failed, self.incomplete = True, False, False, False
        self.more = self.more_loading = self.more_failed = self.limited = False
        self._cursor = self._total = None
        self._show_count()

    @rx.event
    def choose(self, kind: str, key: str) -> Any:
        """Set one menu by position; a position that wasn't offered changes nothing."""
        if kind not in MENUS:
            return None
        offered = {str(index): item for index, item in enumerate(self._offered[kind])}
        if key != ALL.key and key not in offered:
            return None
        self._picked = self._drop(kind) | ({kind: offered[key]} if key in offered else {})
        self._show_choices()
        return None if self.by_id else ConversationsState.load

    @rx.event
    def choose_time(self, period: str) -> Any:
        if period not in PERIODS:
            return None
        self.period = period
        return None if self.by_id else ConversationsState.load

    def _show_matches(self) -> None:
        wanted = self.search.strip().lower()
        if self.by_id or self._picked.keys() & SEARCHED.keys():
            wanted = ""
        found = [
            (kind, item)
            for kind in SEARCHED
            for item in self._offered[kind]
            if wanted and wanted in item[1].lower()
        ]
        self._suggested = [*self._suggested, *(i for i in found if i not in self._suggested)]
        self.matches = [
            Option(str(self._suggested.index((kind, item))), item[1], SEARCHED[kind])
            for kind, item in found
        ]
        self.no_match = wanted != "" and not self.matches

    @rx.event
    def search_for(self, text: str) -> Any:
        """Offer matches; a complete id is searched at once, and an edit drops what was applied."""
        before = self._record_id, self._picked
        self.search, wanted = text, text.strip().lower()
        self._record_id = wanted if RECORD_ID.fullmatch(wanted) else ""
        self.by_id = self._record_id != ""
        self._picked = self._drop(*SEARCHED)
        self._show_matches()
        return None if (self._record_id, self._picked) == before else ConversationsState.load

    @rx.event
    def pick(self, key: str) -> Any:
        """Filter by one agent or tool that the search offered."""
        offered = {str(index): item for index, item in enumerate(self._suggested)}
        if key not in offered:
            return None
        kind, picked = offered[key]
        self._picked = self._drop(*SEARCHED) | {kind: picked}
        self._show_search(picked[1])
        return [rx.set_focus(SEARCH), ConversationsState.load]

    def _show_search(self, text: str) -> None:
        self.search, self.matches, self.no_match = text, [], False
        self._record_id, self.by_id = "", False
        self.search_reset += 1

    @rx.event
    def clear_filters(self) -> Any:
        self._picked, self.period = {}, LONGEST_PERIOD
        self._show_choices()
        self._show_search("")
        return ConversationsState.load

    @rx.event
    async def show_insight(self, position: int) -> Any:
        """Replace every filter with those of one finding, by its position in the card."""
        findings = (await self.get_state(ConversationInsightsState))._findings
        if not 0 <= position < len(findings) or not findings[position].filters:
            return None
        self._picked, self.period = dict(findings[position].filters), "Last 7 days"
        self._show_choices()
        self._show_search(self._picked.get("agent", ("", ""))[1])
        return [rx.set_focus(NUMBER), ConversationsState.load]

    @rx.event(background=True)
    async def load_options(self) -> None:
        """Options that can't be read keep what was offered before."""
        try:
            async with self:
                services, sid, token = self._connection()
            offer = await services.offer(sid, token)
        except Exception:
            return
        async with self:
            revisions = {} if offer.revisions is None else {"revision": offer.revisions}
            self._offered = {**self._offered, **offer.published, **revisions}
            self._show_choices()
            self._show_matches()

    @rx.event
    def enter(self) -> None:
        self.answered = False

    @rx.event(background=True)
    async def load(self) -> AsyncIterator[Any]:
        async with self:
            self._wanted += 1
            self._reset()
            if self._reading:
                # The running read ends, and its loop reads again with the new filters.
                with suppress(Exception):
                    services, sid, token = self._connection()
                    services.end_turn(services.person(sid, token))
                return
            self._reading = True
        async for sent in self._read_waiting():
            yield sent

    @rx.event(background=True)
    async def load_more(self) -> AsyncIterator[Any]:
        async with self:
            if not self.more or self.more_loading:
                return
            self.more_loading, self.more_failed = True, False
            if self._reading:
                return
            self._reading = True
        async for sent in self._read_waiting():
            yield sent

    async def _read_waiting(self) -> AsyncIterator[Any]:
        """Read until nothing waits any more, then send the last read's event to the browser."""
        event, turn = None, None
        try:
            with ExitStack() as held:
                while True:
                    async with self:
                        if self._loaded == self._wanted and not self.more_loading:
                            self._reading = False
                            break
                        newer = self._loaded != self._wanted
                    try:
                        if newer:
                            event, turn = None, await self._load_latest(held)
                        else:
                            event, turn = await self._load_next(held, turn), None
                    except RecordsOff:
                        event, turn = None, None
                        yield rx.call_script(leave("caller-content"))
                        async with self:
                            self.off, self.loading, self.more_loading = True, False, False
                            self.answered = True
        except BaseException:
            async with self:
                self._reading = False
            raise
        if event is not None:
            yield event

    async def _load_latest(self, held: ExitStack) -> Turn | None:
        """Read the rows, then the number, unless a newer load replaces this one.

        Returns the turn for a next page that waited meanwhile."""
        async with self:
            wanted = self._loaded = self._wanted
            query = self._query = self._current_query()
            everything = not query.filters and self.period == LONGEST_PERIOD
            first = self._next_key
        page, empty = None, ""
        try:
            async with self:
                services, sid, token = self._connection()
            turn = held.enter_context(services.turn(sid, token))
            page = await services.page(sid, token, query, turn, first=first)
            if not page.rows:
                recent = page
                if not everything:
                    everywhere = Query.of(LONGEST_PERIOD, {})
                    recent = await services.page(sid, token, everywhere, turn, size=1)
                empty = "no_match" if recent.rows else "none"
        except RecordsOff:
            raise
        except Exception:
            page = None
        async with self:
            if wanted != self._wanted:
                return None
            self.loading = self.off = False
            self.answered = True
            if page is None:
                self.failed = True
                self._check_summaries()
                return None
            self.summaries = page.summaries
            self._add(page)
            self._keep_selection()
            self.empty = empty
        try:
            async with self:
                services, sid, token = self._connection()
            number = await services.number(sid, token, query, turn)
        except RecordsOff:
            raise
        except Exception:
            number = None
        async with self:
            if wanted != self._wanted:
                return None
            if number is None:
                self.count_failed = True
            else:
                self._total = number.total
                self.incomplete = self.incomplete or number.incomplete
            self._show_count()
        return turn

    async def _load_next(self, held: ExitStack, turn: Turn | None) -> Any:
        """Read the next rows. A page that waited for a load goes on in its turn, even if over."""
        async with self:
            query, cursor, wanted = self._query, self._cursor, self._wanted
            first = self._next_key
        try:
            async with self:
                services, sid, token = self._connection()
            if query is None:
                raise RuntimeError("conversations_unavailable")
            if turn is None:
                turn = held.enter_context(services.turn(sid, token))
            page = await services.page(sid, token, query, turn, cursor=cursor, first=first)
        except RecordsOff:
            raise
        except Exception:
            page = None
        async with self:
            if wanted != self._wanted:
                return None
            self.more_loading = False
            if page is None:
                self.more_failed = True
                self._check_summaries()
                return None
            self._add(page)
            self._mark_chosen()
            # The button goes away with the last page, so the focus moves to its place.
            return None if self.more else rx.set_focus(MORE)
