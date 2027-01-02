"""The Conversations page's reads: who may read, what the browser gets and what the logs hold."""

import asyncio
import copy
import dataclasses
import inspect
import json
import logging
from datetime import timedelta
from unittest.mock import Mock

import pytest
import reflex as rx
from fastapi import HTTPException

from management_app.adapters.record_client import RecordReadError
from management_app.page_registry import LEGACY, V2
from management_app.services.conversation_insights import Finding
from management_app.state import conversations
from management_app.state.conversation_insights import ConversationInsightsState
from management_app.state.conversations import ConversationsServices, ConversationsState
from tests.conversation_records import NOW, SUMMARY, Records, handover, record, waits
from tests.unit.test_overview_state import (  # noqa: F401  (fixture and helpers)
    EDITOR,
    TESTER,
    composed,
    connect,
    reflex_environment,
)

REVISION = {
    "agents": [
        {"agentId": "a-hello", "name": "Reception", "role": "welcome", "prompt": "SECRET"},
        {"agentId": "a-route", "name": "Routing", "role": "routing"},
        {"agentId": "a-billing", "name": "Billing Desk", "role": "ordinary"},
        {"agentId": "a-orders", "name": "Order Status", "role": "ordinary"},
        {"agentId": "a-bye", "name": "Goodbye", "role": "goodbye"},
    ],
}
PUBLISHED = REVISION | {
    "id": "r13",
    "revisionNumber": 13,
    "communities": [
        {"communityId": "c-money", "name": "Money"},
        {"communityId": "c-shop", "name": "Shop"},
    ],
    "tools": [{"toolId": "t-invoice", "name": "lookup_billing"}],
}


class Telemetry:
    def __init__(self):
        self.events = []

    def conversations_read(self, **fields):
        self.events.append(fields)

    def conversation_detail(self, **fields):
        self.events.append(fields)


class Tab:
    """One browser tab of an editor, over synthetic records and revisions."""

    def __init__(self, app):
        self.app, self.records, self.telemetry = app, Records(), Telemetry()
        self.revisions, self.read = {"r13": REVISION}, []
        self.reading = asyncio.Event()
        self.published = PUBLISHED
        self.numbers = [("r13", 13), ("r12", 12)]
        self.status = {"supportedVoices": [{"id": "nuri", "name": "Nuri"}]}
        self.status_reads = 0
        self.serve(self.records)
        self.tabs = []
        self.open("ada")

    def open(self, person):
        self.person = person
        self.sign_in(EDITOR)
        self.state = rx.State(_reflex_internal_init=True).get_substate(
            ConversationsState.get_full_name().split(".")
        )
        self.tabs.append(self)
        return self

    def beside(self, person):
        """Another tab, of this or another person, over the same services."""
        return copy.copy(self).open(person)

    def serve(self, records):
        self.services = ConversationsServices(
            authorize=self.app.conversations_services.authorize,
            person=self.app.conversations_services.person,
            records=records,
            read_revision=self.read_revision,
            read_active=self.read_active,
            list_revisions=self.list_revisions,
            telemetry=self.telemetry,
            fetch_status=self.fetch_status,
        )

    def sign_in(self, *roles):
        self.session = connect(self.app, *roles, person=self.person)

    async def lose_role(self, kind):
        self.app.overview_services.guard.disconnect(self.session[0])
        self.sign_in()

    async def read_revision(self, revision_id):
        self.read.append(revision_id)
        self.reading.set()
        await asyncio.sleep(0)
        return self.revisions.get(revision_id)

    async def fetch_status(self):
        self.status_reads += 1
        if self.status is None:
            raise PermissionError("runtime_status_unavailable")
        return self.status

    async def read_active(self):
        if self.published is None:
            raise RuntimeError("configuration_store_unavailable")
        return self.published, "etag"

    async def list_revisions(self, *, before, limit, exclude=""):
        rows = [{"id": key, "revisionNumber": n} for key, n in self.numbers if n < before]
        return rows[:limit]

    async def run(self, *events):
        for event in events:
            event, *values = event if isinstance(event, tuple) else (event,)
            result = event.fn(self.state, *values)
            if asyncio.iscoroutine(result):
                result = await result
            elif inspect.isasyncgen(result):
                result = [sent async for sent in result]
            if result is not None and LOAD in (result if isinstance(result, list) else [result]):
                await self.run(LOAD)

    def choice(self, kind, label):
        (key,) = [o.key for o in self.state.options[kind] if o.label == label]
        return ConversationsState.choose, kind, key

    def find(self, text, label):
        """Type a text and pick one of the offered agents and tools."""
        self.go((SEARCH, text))
        (key,) = [match.key for match in self.state.matches if match.label == label]
        self.go((ConversationsState.pick, key))

    def last_filters(self):
        """The filters of the latest list and number reads, which must be the same."""
        shared = [
            {k: v for k, v in self.records.of(kind)[-1].items() if k not in {"pageSize", "bucket"}}
            for kind in ("list", "number")
        ]
        assert shared[0] == shared[1]
        return {k: v for k, v in shared[0].items() if k not in {"from", "to"}}

    def go(self, *events):
        asyncio.run(self.run(*events))


@pytest.fixture
def tab(monkeypatch):
    async def enter(self):
        return self

    async def leave(self, *error):
        return None

    result = Tab(composed(monkeypatch, V2))
    monkeypatch.setattr(ConversationsState, "__aenter__", enter, raising=False)
    monkeypatch.setattr(ConversationsState, "__aexit__", leave, raising=False)

    def connection(self):
        # The export's state is a child of the page's state.
        pages = self, self.parent_state
        (session,) = [each.session for each in result.tabs if each.state in pages]
        return result.services, *session

    monkeypatch.setattr(ConversationsState, "_connection", connection)
    monkeypatch.setattr(conversations, "_now", lambda: NOW)
    return result


LOAD, MORE = ConversationsState.load, ConversationsState.load_more
OPTIONS, SEARCH = ConversationsState.load_options, ConversationsState.search_for
CLEAR = ConversationsState.clear_filters


def test_paging_reaches_1000_rows_without_repeats_or_gaps_while_new_ones_start(tab):
    tab.records.items = [record(n, minutes=1 + n // 2, lengthSeconds=n) for n in range(1050)]
    tab.go(LOAD)
    assert len(tab.state.rows) == 50 and tab.state.more and tab.state.count == "1,050 conversations"
    for number in range(19):
        tab.records.items.append(record(2000 + number, minutes=-number))
        tab.go(MORE)
    assert len({row.key for row in tab.state.rows}) == len(tab.state.rows) == 1000
    assert not tab.state.more and tab.state.limited
    newest_first = sorted(range(1050), key=lambda n: (n // 2, -n))[:1000]
    assert [row.duration for row in tab.state.rows] == [
        conversations.length(n) for n in newest_first
    ]
    tab.go(MORE)
    assert len(tab.records.of("list")) == 20 and len(tab.records.of("number")) == 1


def test_rows_and_number_describe_the_same_period(tab):
    tab.records.items = [record(1, minutes=10), record(2, minutes=24 * 60 + 1)]
    tab.go(LOAD)
    (listed,), (counted,) = tab.records.of("list"), tab.records.of("number")
    assert listed.pop("pageSize") == "50" and counted.pop("bucket") == "hour"
    assert listed == counted
    assert listed == {"from": "2026-12-25T12:00:00.000000Z", "to": "2026-12-26T12:00:00.000000Z"}
    assert len(tab.state.rows) == 1 and tab.state.count == "1 conversation"


def test_a_failed_list_read_recovers_with_a_new_period(tab, monkeypatch):
    tab.records.items = [record(1)]
    tab.records.failing = {"list"}
    tab.go(LOAD)
    assert tab.state.failed and not tab.state.loading and tab.state.rows == []
    assert tab.records.of("number") == []
    tab.records.failing = set()
    monkeypatch.setattr(conversations, "_now", lambda: NOW + timedelta(minutes=1))
    tab.go(LOAD)
    assert not tab.state.failed and len(tab.state.rows) == 1
    first, second = tab.records.of("list")
    assert first["to"] < second["to"]


def test_a_failed_number_keeps_the_rows(tab):
    tab.records.items = [record(1)]
    tab.records.failing = {"number"}
    tab.go(LOAD)
    assert len(tab.state.rows) == 1 and not tab.state.failed
    assert tab.state.count_failed and tab.state.count == "Number unavailable"
    tab.records.failing = set()
    tab.go(LOAD)
    assert not tab.state.count_failed and tab.state.count == "1 conversation"


@pytest.mark.parametrize(
    ("kind", "event"), [("list", LOAD), ("number", LOAD), ("list", MORE)], ids=str
)
def test_records_off_in_any_read_stay_until_another_answer(tab, kind, event):
    tab.records.items = [record(n) for n in range(60)]
    tab.go(LOAD)
    tab.records.off = {kind}
    tab.go(event)
    assert tab.state.off and not tab.state.loading and not tab.state.more_loading
    assert not (tab.state.failed or tab.state.count_failed or tab.state.more_failed)
    tab.state._reset()
    assert tab.state.off
    tab.records.off, tab.records.failing = set(), {"list"}
    tab.go(LOAD)
    assert not tab.state.off and tab.state.failed


def test_a_failed_next_page_keeps_the_rows_and_tries_the_same_period_again(tab):
    tab.records.items = [record(n) for n in range(60)]
    tab.go(LOAD)
    tab.records.failing = {"list"}
    tab.go(MORE)
    assert len(tab.state.rows) == 50 and tab.state.more and tab.state.more_failed
    tab.records.failing = set()
    tab.go(MORE)
    assert len(tab.state.rows) == 60 and not tab.state.more and not tab.state.more_failed
    failed, repeated = tab.records.of("list")[1:]
    assert failed == repeated


@pytest.mark.parametrize(
    ("reading", "asked", "reads"),
    [
        ("number", "more", ["list", "number", "list"]),
        ("number", "filter", ["list", "number", "list", "number"]),
        ("next page", "filter", ["list", "number", "list", "list", "number"]),
    ],
)
def test_a_tab_never_reads_twice_at_once(tab, reading, asked, reads):
    tab.records.items = [record(n) for n in range(60)] + [record(60, outcome="error")]
    tab.go(OPTIONS)
    event = MORE if asked == "more" else tab.choice("outcome", "Error")
    before = 1 if reading == "number" else 2
    running, most, shown = 0, 0, None

    async def overlap(kind):
        nonlocal running, most, shown
        running += 1
        most = max(most, running)
        if len(tab.records.calls) == before + 1:
            await tab.run(event)
            shown = len(tab.state.rows)
        running -= 1

    tab.records.during = overlap
    tab.go(LOAD)
    if reading == "next page":
        tab.go(MORE)
    assert most == 1 and [kind for kind, _ in tab.records.calls] == reads
    assert shown == (50 if asked == "more" else 0)
    if asked == "more":
        assert len(tab.state.rows) == 61 and tab.state.count == "61 conversations"
    else:
        assert [row.outcome for row in tab.state.rows] == ["Error"]
        assert tab.state.count == "1 conversation"
    assert not tab.state.more_loading and not tab.state.loading


class Places:
    """The runtime's four places for reads. Reads of one kind stay in theirs until they end."""

    def __init__(self, tab, kind="list", *, late=False):
        self.kind, self.late, self.taken = kind, late, 0
        self.finish = asyncio.Event()
        tab.records.during = self

    async def __call__(self, kind):
        if self.taken == 4:
            raise RecordReadError("http_status_503")
        self.taken += 1
        try:
            if kind == self.kind:
                await self.finish.wait()
        except asyncio.CancelledError:
            if not self.late:
                raise
        finally:
            self.taken -= 1

    async def start(self, tab, event=LOAD):
        """Start a read in its own task and return once it and every ended one settled."""
        task = asyncio.create_task(tab.run(event))
        for _ in range(20):
            await asyncio.sleep(0)
        return task


def test_five_tabs_of_one_person_leave_room_for_another_person(tab, caplog):
    caplog.set_level(logging.DEBUG)
    tab.records.items = [record(1)]
    first, second, *others = [tab, *(tab.beside("ada") for _ in range(4))]
    colleague = tab.beside("grace")

    async def everyone():
        places = Places(tab)
        reads = [await places.start(each) for each in (first, second, colleague, *others)]
        assert places.taken == 2
        places.finish.set()
        await asyncio.gather(*reads)

    asyncio.run(everyone())
    for newest in (others[-1], colleague):
        assert newest.state.count == "1 conversation" and not newest.state.failed
    for older in (first, second, *others[:-1]):
        assert older.state.failed and not older.state.loading and older.state.rows == []
    assert len(tab.records.of("list")) == 6 and len(tab.records.of("number")) == 2
    first.go(LOAD)
    assert first.state.count == "1 conversation" and not first.state.failed
    assert tab.services._turns == {}
    assert "ada" not in caplog.text + json.dumps(tab.telemetry.events)


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize(
    ("event", "kind", "message", "rows", "count"),
    [
        (LOAD, "list", "failed", 0, "…"),
        (LOAD, "number", "count_failed", 50, "Number unavailable"),
        (MORE, "list", "more_failed", 50, "60 conversations"),
    ],
)
def test_an_ended_read_shows_its_message_and_no_late_answer(
    tab, event, kind, message, rows, count, late
):
    tab.records.items = [record(n) for n in range(60)]
    if event is MORE:
        tab.go(LOAD)

    async def both():
        older = await Places(tab, kind, late=late).start(tab, event)
        tab.records.during = None
        await tab.beside("ada").run(LOAD)
        async with asyncio.timeout(5):
            await older

    asyncio.run(both())
    assert getattr(tab.state, message) and not tab.state.loading and not tab.state.more_loading
    assert len(tab.state.rows) == rows and tab.state.count == count
    assert [event["outcome"] for event in tab.telemetry.events].count("failure") == 1
    tab.go(event)
    assert not getattr(tab.state, message) and tab.state.count == "60 conversations"


def test_a_waiting_next_page_does_not_end_the_read_of_a_newer_tab(tab):
    tab.records.items = [record(n) for n in range(60)]
    newer = tab.beside("ada")

    async def both():
        places = Places(tab, "number")
        older = await places.start(tab)
        await tab.run(MORE)
        assert tab.state.more_loading
        latest = await places.start(newer)
        places.finish.set()
        await asyncio.gather(older, latest)

    asyncio.run(both())
    assert newer.state.count == "60 conversations" and not newer.state.count_failed
    assert tab.state.count_failed and tab.state.more_failed and not tab.state.more_loading
    assert tab.state.more and len(tab.records.of("list")) == 2
    tab.go(MORE)
    assert len(tab.state.rows) == 60 and not tab.state.more_failed


def test_changed_filters_end_the_read_of_their_own_tab_without_a_message(tab):
    tab.records.items = [record(1), record(2, outcome="error")]

    async def change():
        first = await Places(tab).start(tab)
        tab.records.during = None
        await tab.run(tab.choice("outcome", "Error"))
        async with asyncio.timeout(5):
            await first

    asyncio.run(change())
    assert [kind for kind, _ in tab.records.calls] == ["list", "list", "number"]
    assert not tab.state.failed and [row.outcome for row in tab.state.rows] == ["Error"]


def test_a_read_that_outlives_the_sign_in_ends_at_its_deadline(tab):
    async def deadline(kind):
        await tab.lose_role(kind)
        await tab.run(LOAD)
        raise TimeoutError

    tab.records.during = deadline
    tab.go(LOAD)
    assert tab.state.failed and not tab.state.loading
    assert len(tab.records.calls) == 1 and tab.services._turns == {}


def test_each_revision_is_read_once_and_names_its_own_conversations(tab):
    welcome, _, billing, *_ = REVISION["agents"]
    tab.revisions["r9"] = {"agents": [welcome, billing | {"name": "Invoices"}]}
    older = {"revision": {"id": "r9", "number": 9}, "handovers": []}
    tab.records.items = [record(1), record(2, 6, **older), record(3, 7, **older)]
    tab.go(LOAD, LOAD)
    assert sorted(tab.read) == ["r13", "r9"]
    assert [row.last for row in tab.state.rows] == ["Billing Desk", "Invoices", "Invoices"]


@pytest.mark.parametrize("leaves", [False, True])
def test_two_readers_of_a_new_revision_share_one_read(tab, leaves):
    tab.records.items = [record(1)]
    query = conversations.Query.of("Last hour", {})

    async def both():
        first, second = [
            asyncio.create_task(tab.services.page(*tab.session, query, conversations.Turn()))
            for _ in range(2)
        ]
        await tab.reading.wait()
        if leaves:
            assert first.cancel()
        return await second

    assert asyncio.run(both()).rows[0].last == "Billing Desk" and tab.read == ["r13"]


def test_a_failed_lookup_shows_unknown_agents_and_is_tried_again(tab):
    revision = tab.revisions.pop("r13")
    tab.records.items = [record(1)]
    tab.go(LOAD)
    assert tab.state.rows[0].last == "Unknown agent"
    tab.revisions["r13"] = revision
    tab.go(LOAD)
    assert tab.state.rows[0].last == "Billing Desk" and tab.read == ["r13", "r13"]


@pytest.mark.parametrize(
    ("published", "last", "everyone"),
    [
        (PUBLISHED, "Agent of a draft", "Reception › Billing Desk › Agent of a draft"),
        (None, "Unknown agent", "Unknown agent › Unknown agent › Unknown agent"),
    ],
)
def test_a_tested_draft_has_the_names_of_the_live_version(tab, published, last, everyone):
    draft = {"id": "test-copy-" + "1" * 32, "number": 14}
    handovers = [handover("a-billing"), handover("a-new")]
    tested = {"revision": draft, "currentAgentId": "a-new", "handovers": handovers}
    tab.records.items, tab.published = [record(1, **tested), record(2, **tested)], published
    tab.go(LOAD)
    assert [(row.last, row.agents) for row in tab.state.rows] == [(last, everyone)] * 2
    assert tab.read == []
    # The live version changes, so its names are read again.
    agents = PUBLISHED["agents"] + [{"agentId": "a-new", "name": "Refunds", "role": "specialist"}]
    tab.published = PUBLISHED | {"agents": agents}
    tab.go(LOAD)
    assert tab.state.rows[0].last == "Refunds"


@pytest.mark.parametrize(
    "current,handovers,truncated,previous,last,everyone",
    [
        (
            "a-billing",
            [handover("a-route"), handover("a-billing")],
            False,
            "Routing",
            "Billing Desk",
            "Reception › Routing › Billing Desk",
        ),
        # A refused handover reached nobody.
        (
            "a-billing",
            [handover("a-billing"), handover("a-orders", "refused_graph")],
            False,
            "",
            "Billing Desk",
            "Reception › Billing Desk",
        ),
        # Welcome is known by its role, so a renamed one is recognized too.
        ("a-hello", [], False, "", "Reception", "Reception"),
        (
            "a-bye",
            [handover("a-billing"), handover("a-bye")],
            False,
            "",
            "Billing Desk",
            "Reception › Billing Desk › Goodbye",
        ),
        ("a-gone", [handover("a-gone")], False, "", "Unknown agent", "Reception › Unknown agent"),
        # An incomplete record lacks the last handover, back to an earlier agent.
        (
            "a-billing",
            [handover("a-billing"), handover("a-orders")],
            True,
            "Order Status",
            "Billing Desk",
            "Reception › Order Status › Billing Desk",
        ),
    ],
)
def test_the_agents_that_took_part(tab, current, handovers, truncated, previous, last, everyone):
    tab.records.items = [
        record(1, currentAgentId=current, handovers=handovers, truncated=truncated)
    ]
    tab.go(LOAD)
    (row,) = tab.state.rows
    assert (row.previous, row.last, row.agents) == (previous, last, everyone)
    assert row.incomplete is truncated


def test_a_row_says_start_channel_length_and_outcome_as_text(tab):
    running = record(1, 1, status="active", channels=["text"])
    del running["lengthSeconds"], running["outcome"]
    # A reopened text conversation: it ended a day later, but its recorded length has no breaks.
    ended = (NOW + timedelta(days=1)).isoformat()
    tab.records.items = [
        running,
        record(2, 2, lengthSeconds=65, outcome="tool_timeout", endedAt=ended),
        record(3, 3, lengthSeconds=3725, outcome="advisor"),
    ]
    tab.go(LOAD)
    assert [(r.start[:19], r.channel, r.duration, r.outcome) for r in tab.state.rows] == [
        ("2026-12-26T11:59:00", "Text", "—", "Running"),
        ("2026-12-26T11:58:00", "Voice", "1:05", "Tool timeout"),
        ("2026-12-26T11:57:00", "Voice", "1:02:05", "Other"),
    ]


@pytest.mark.parametrize("answer", ["list", "number"])
def test_a_result_that_may_be_incomplete_is_not_an_exact_number(tab, answer):
    tab.records.items = [record(1), record(2)]
    tab.records.incomplete = {answer}
    tab.go(LOAD)
    assert tab.state.count == "At least 2 conversations" and tab.state.incomplete


def test_the_two_empty_states_and_clear_filters(tab):
    tab.go(LOAD)
    assert tab.state.empty == "none"
    tab.records.items = [record(1, minutes=3 * 24 * 60)]
    tab.go(LOAD)
    assert tab.state.empty == "no_match" and tab.state.rows == []
    tab.go(ConversationsState.clear_filters, LOAD)
    assert len(tab.state.rows) == 1 and tab.state.empty == ""
    assert tab.records.of("list")[-1]["from"] == "2026-11-26T12:00:00.000000Z"
    assert tab.state.period == "Last 30 days"


def test_without_a_record_client_the_page_is_unavailable(tab):
    tab.serve(None)
    tab.go(LOAD)
    assert tab.state.failed and not tab.state.loading


def test_every_read_needs_the_editor_or_tester_role(tab):
    tab.records.items = [record(n) for n in range(60)]
    for role in (EDITOR, TESTER):
        tab.sign_in(role)
        tab.go(LOAD)
        assert len(tab.state.rows) == 50
    reads = len(tab.records.calls)
    query = conversations.Query.of("Last hour", {})
    for roles in ((), ("Caller.Runtime",)):
        tab.sign_in(*roles)
        for read in (tab.services.page, tab.services.number):
            with pytest.raises(HTTPException) as refused:
                asyncio.run(read(*tab.session, query, conversations.Turn()))
            assert refused.value.status_code == 403
        tab.go(LOAD)
        assert tab.state.failed and tab.state.rows == []
    assert len(tab.records.calls) == reads


def test_a_role_lost_during_the_read_shows_no_row_and_stops_the_number(tab):
    tab.records.items = [record(1)]
    tab.records.during = tab.lose_role
    tab.go(LOAD)
    assert tab.records.of("number") == []
    assert tab.state.rows == [] and tab.state.failed


def test_only_a_conversation_above_the_target_is_marked(tab):
    text = record(5, channels=["text"], latency={"audible": None, "reply": waits(9000)["audible"]})
    old = record(6)
    del old["latency"]
    tab.records.items = [
        record(1, latency=waits(1900)),
        record(2, latency=waits(2000)),
        record(3, latency=waits(2001)),
        record(4, status="active", latency=waits(2600)),
        text,
        old,
    ]
    tab.go(LOAD)
    shown = [(row.audible, row.slow) for row in reversed(tab.state.rows)]
    assert shown == [
        ("1.9 s", False),
        ("2.0 s", False),
        ("2.0 s", True),
        ("2.6 s", True),
        ("—", False),
        ("—", False),
    ]


def test_the_legacy_shell_has_no_conversations_reader(monkeypatch):
    assert not hasattr(composed(monkeypatch, LEGACY), "conversations_services")


def test_no_id_or_content_reaches_the_browser_or_the_logs(tab, caplog):
    caplog.set_level(logging.DEBUG)
    tab.records.items = [record(n) for n in range(60)]
    tab.go(LOAD, MORE)
    browser = json.dumps(tab.state.dict(), default=str)
    logs = caplog.text + json.dumps(tab.telemetry.events, default=str)
    for private in ("SECRET", "a-billing", "t-invoice", "r13", f"{59:032x}"):
        assert private not in browser and private not in logs
    first, number, more = tab.telemetry.events
    assert (first["outcome"], first["rows"], first["filters"]) == ("success", 50, ())
    assert number["rows"] is None and more["rows"] == 10
    assert all(event["seconds"] >= 0 for event in tab.telemetry.events)


def test_filters_apply_together_to_the_rows_and_the_number(tab):
    match = {"channels": ["text"], "outcome": "tool_timeout", "firstCommunityId": "c-money"}
    tab.records.items = [
        record(1, **match),
        record(2, **match | {"channels": ["voice"]}),
        record(3, **match | {"outcome": "resolved"}),
        record(4, **match | {"firstCommunityId": "c-shop"}),
        record(5, **match | {"revision": {"id": "r12", "number": 12}}),
        record(6, **match | {"toolCalls": []}),
        record(7, minutes=90, **match),
    ]
    tab.go(OPTIONS, LOAD)
    tab.go(
        tab.choice("channel", "Text"),
        tab.choice("outcome", "Tool timeout"),
        tab.choice("community", "Money"),
        tab.choice("revision", "R13"),
        (ConversationsState.choose_time, "Last hour"),
    )
    tab.find("BILL", "lookup_billing")
    assert tab.last_filters() == {
        "channel": "text",
        "outcome": "tool_timeout",
        "communityId": "c-money",
        "revisionId": "r13",
        "toolId": "t-invoice",
    }
    assert len(tab.state.rows) == 1 and tab.state.count == "1 conversation"
    assert tab.state.chosen["community"].label == "Money" and tab.state.search == "lookup_billing"
    tab.go((ConversationsState.choose, "channel", "all"))
    assert "channel" not in tab.last_filters() and len(tab.state.rows) == 2


def test_the_search_offers_agents_and_tools_and_editing_it_drops_the_applied_one(tab):
    tab.records.items = [record(1), record(2, currentAgentId="a-orders")]
    tab.go(OPTIONS, LOAD, (SEARCH, " bill "))
    assert [(m.kind, m.label) for m in tab.state.matches] == [
        ("Agent", "Billing Desk"),
        ("Tool", "lookup_billing"),
    ]
    reads = len(tab.records.calls)
    tab.go((SEARCH, "nobody"))
    assert tab.state.matches == [] and tab.state.no_match
    assert len(tab.records.calls) == reads and len(tab.state.rows) == 2
    tab.find("order", "Order Status")
    assert tab.last_filters() == {"agentId": "a-orders"} and len(tab.state.rows) == 1
    assert tab.state.matches == [] and not tab.state.no_match
    tab.go((SEARCH, "Order"))
    assert tab.last_filters() == {} and len(tab.state.rows) == 2


@pytest.mark.parametrize("prefix", ["", "test-"])
def test_a_complete_id_ignores_the_other_filters_until_it_is_removed(tab, prefix):
    old = record(1, minutes=10 * 24 * 60)
    old["id"] = wanted = prefix + old["id"]
    tab.records.items = [old, record(2, outcome="error"), record(3)]
    tab.go(tab.choice("outcome", "Error"))
    tab.go((SEARCH, f" {wanted.upper()} "))
    assert tab.last_filters() == {"recordId": wanted}
    assert tab.records.of("list")[-1]["from"] == "2026-11-26T12:00:00.000000Z"
    assert len(tab.state.rows) == 1 and tab.state.by_id
    assert tab.state.chosen["outcome"].label == "Error" and tab.state.period == "Last 24 hours"
    tab.go((SEARCH, wanted[:-1]))
    assert not tab.state.by_id and tab.last_filters() == {"outcome": "error"}
    assert tab.records.of("list")[-1]["from"] == "2026-12-25T12:00:00.000000Z"


def test_an_id_that_is_not_found_leads_to_the_no_match_text(tab):
    tab.records.items = [record(1), record(2, minutes=31 * 24 * 60)]
    for number in (2, 99):
        tab.go((SEARCH, f"{number:032x}"))
        assert tab.state.rows == [] and tab.state.empty == "no_match"


def test_a_filter_change_during_a_read_drops_the_late_answer(tab):
    tab.records.items = [record(1), record(2, outcome="error")]
    tab.go(OPTIONS)
    error = tab.choice("outcome", "Error")

    async def change(kind):
        tab.records.during = None
        await tab.run(error)
        assert tab.state.rows == []

    tab.records.during = change
    tab.go(LOAD)
    assert len(tab.records.of("list")) == 2 and len(tab.records.of("number")) == 1
    assert [row.outcome for row in tab.state.rows] == ["Error"] and tab.state.count.startswith("1 ")


def test_a_choice_that_was_not_offered_is_refused(tab):
    tab.records.items = [record(1)]
    tab.go(OPTIONS, LOAD)
    reads = len(tab.records.calls)
    choose = ConversationsState.choose
    tab.go(
        (choose, "community", "2"),
        (choose, "community", "c-money"),
        (choose, "agentId", "0"),
        (ConversationsState.choose_time, "Last 90 days"),
        (ConversationsState.pick, "-1"),
        (ConversationsState.pick, "99"),
    )
    assert len(tab.records.calls) == reads and tab.state.period == "Last 24 hours"
    assert {option.label for option in tab.state.chosen.values()} == {"All"}


@pytest.mark.parametrize(
    ("target", "applied", "search"),
    [
        ({"community": ("c-shop", "Shop")}, {"communityId": "c-shop"}, ""),
        ({"agent": ("a-hello", "Reception")}, {"agentId": "a-hello"}, "Reception"),
    ],
)
def test_a_finding_replaces_the_filters(tab, target, applied, search):
    tab.records.items = [
        record(
            1,
            firstCommunityId="c-shop",
            revision={"id": "r14", "number": 14},
            currentAgentId="a-hello",
        )
    ]
    tab.go(OPTIONS, tab.choice("channel", "Text"), (SEARCH, "0" * 32))
    insights = asyncio.run(tab.state.get_state(ConversationInsightsState))
    insights._findings = (Finding("", 1, filters=target | {"revision": ("r14", "R14")}),)
    reads = len(tab.records.calls)
    for unknown in (1, -1):
        tab.go((ConversationsState.show_insight, unknown))
    assert len(tab.records.calls) == reads and tab.state.by_id
    tab.go((ConversationsState.show_insight, 0))
    assert tab.last_filters() == applied | {"revisionId": "r14"}
    assert tab.state.period == "Last 7 days" and tab.state.search == search
    assert tab.state.chosen["revision"].label == "R14" and not tab.state.by_id


def test_choices_stay_when_a_newer_revision_lacks_them_or_options_cannot_be_read(tab):
    tab.records.items = [record(1, firstCommunityId="c-shop", revision={"id": "r12", "number": 12})]
    tab.go(OPTIONS)
    tab.go(tab.choice("community", "Shop"), tab.choice("revision", "R12"))
    tab.find("billing d", "Billing Desk")
    tab.published = PUBLISHED | {
        "id": "r14",
        "revisionNumber": 14,
        "agents": REVISION["agents"][:2],
        "communities": [{"communityId": "c-new", "name": "New"}, PUBLISHED["communities"][0]],
    }
    tab.numbers = [("r14", 14), ("r13", 13)]
    before = tab.last_filters()
    for published in (tab.published, None):
        tab.published = published
        tab.go(OPTIONS, LOAD)
        assert tab.last_filters() == before
        assert [o.label for o in tab.state.options["community"]] == ["New", "Money", "Shop"]
        assert tab.state.chosen["community"].label == "Shop"
        assert tab.state.chosen["revision"].label == "R12"


def test_matches_follow_options_that_arrive_after_the_text(tab):
    tab.records.items = [record(1, currentAgentId="a-orders")]
    tab.go((SEARCH, "order"))
    assert tab.state.no_match
    tab.go(OPTIONS)
    assert [match.label for match in tab.state.matches] == ["Order Status"]
    tab.published = PUBLISHED | {"agents": REVISION["agents"][3:]}
    tab.go(OPTIONS, (ConversationsState.pick, "0"))
    assert not tab.state.no_match and tab.last_filters() == {"agentId": "a-orders"}
    tab.go(OPTIONS)
    assert tab.state.matches == []


def test_a_click_on_a_refreshed_list_picks_the_suggestion_that_was_shown(tab):
    tab.records.items = [record(1, currentAgentId="a-orders")]
    tab.go(OPTIONS, (SEARCH, "order"))
    (shown,) = tab.state.matches
    newer = {"agentId": "a-new", "name": "Reorder", "role": "ordinary"}
    tab.published = PUBLISHED | {"agents": [newer, *REVISION["agents"][:3]]}
    tab.go(OPTIONS)
    assert [match.label for match in tab.state.matches] == ["Reorder"]
    tab.go((ConversationsState.pick, shown.key))
    assert tab.last_filters() == {"agentId": "a-orders"} and tab.state.search == "Order Status"
    # Only an older revision has it, so it stays the filter but isn't suggested.
    tab.go(OPTIONS, (SEARCH, "order"))
    assert [match.label for match in tab.state.matches] == ["Reorder"]


def test_options_need_the_role_and_stay_out_when_they_cannot_be_read(tab):
    tab.sign_in()
    tab.go(OPTIONS)
    assert tab.state.options["community"] == tab.state.options["revision"] == []
    tab.sign_in(TESTER)
    tab.published = None
    tab.go(OPTIONS)
    assert tab.state.options["community"] == [] and len(tab.state.options["outcome"]) == 6


def test_clear_filters_removes_every_choice(tab):
    tab.records.items = [record(1, minutes=20 * 24 * 60)]
    tab.go(OPTIONS)
    for kind in ("channel", "outcome", "community", "revision"):
        tab.go((ConversationsState.choose, kind, "0"))
    tab.find("billing d", "Billing Desk")
    tab.go(CLEAR)
    assert tab.last_filters() == {} and len(tab.state.rows) == 1
    assert {option.label for option in tab.state.chosen.values()} == {"All"}
    tab.go((SEARCH, f"{9:032x}"), CLEAR)
    assert tab.last_filters() == {} and tab.state.search == "" and not tab.state.by_id
    assert tab.state.period == "Last 30 days"


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_a_detail_holds_only_what_the_panel_shows(tab, caplog, role):
    caplog.set_level(logging.DEBUG)
    tab.sign_in(role)
    tab.revisions["r13"] = PUBLISHED
    tab.records.items = [record(1)]
    detail = asyncio.run(tab.services.detail(*tab.session, f"{1:032x}"))
    assert dataclasses.asdict(detail) == {
        "record_id": f"{1:032x}",
        "state": "shown",
        "timeline": {
            "start": "2026-12-26T11:55:00Z",
            "duration": "3 min 12 s",
            "channel": "Voice",
            "p50": "—",
            "p95": "—",
            "interrupts": 0,
            "tools": 1,
            "entries": [
                {
                    "time": time,
                    "title": title,
                    "detail": said,
                    "tone": "normal",
                    "instant": at,
                    "link": "",
                }
                for at, time, title, said in [
                    ("2026-12-26T11:55:00Z", "", "Started", "Voice · R13"),
                    ("", "+0:00", "Handover to Routing", "From Reception to Routing"),
                    ("", "+0:00", "Handover to Billing Desk", "From Reception to Billing Desk"),
                    ("", "+0:00", "lookup_billing", "Succeeded · 840 ms"),
                    ("", "+3:12", "Ended", "Resolved"),
                ]
            ],
            "agents": "Reception → Routing → Billing Desk",
            "last_agent": "Billing Desk",
            "called": "lookup_billing",
            "outcome": "Resolved",
            "summary": [],
            "summarized": role == EDITOR,
        },
    }
    (event,) = tab.telemetry.events
    assert event.pop("seconds") >= 0 and event == {"outcome": "success"}
    assert f"{1:032x}" not in caplog.text and f"{1:032x}" not in repr(detail)


def test_only_an_editor_gets_the_summary_of_a_conversation(tab, caplog):
    caplog.set_level(logging.DEBUG)
    tab.records.items = [record(1, summary=SUMMARY), record(2)]

    def read(number):
        detail = asyncio.run(tab.services.detail(*tab.session, f"{number:032x}"))
        return detail.timeline.summarized, [line.value for line in detail.timeline.summary]

    assert read(1) == (True, [*list(SUMMARY.values())[:4], "Bad"])
    assert read(2) == (True, [])

    # The checks before and after the read: a person who turned into a tester, or into an editor.
    for before, after in ((True, False), (False, True), (False, False)):
        check = Mock(side_effect=(before, after))
        tab.services = dataclasses.replace(tab.services, authorize=check)
        assert read(1) == (False, [])
    assert tab.records.asked == [True, True, True, False, False]
    assert SUMMARY["reason"] not in caplog.text


def test_only_an_editor_gets_the_reasons_of_the_list(tab, caplog):
    caplog.set_level(logging.DEBUG)
    tab.records.items = [record(1, summary=SUMMARY), record(2)]

    def read():
        tab.go(LOAD)
        return tab.state.summaries, [row.reason for row in tab.state.rows]

    assert read() == (True, ["No summary", SUMMARY["reason"]])
    browser = json.dumps(tab.state.dict(), default=str)
    assert SUMMARY["result"] not in browser and SUMMARY["nextStep"] not in browser

    # An editor turns into a tester while the list is read, then reads again.
    check = Mock(side_effect=(True, False, False))
    tab.services = dataclasses.replace(tab.services, authorize=check)
    assert read() == (False, ["", ""])
    tab.serve(tab.records)
    tab.sign_in(TESTER)
    assert read() == (False, ["", ""])
    assert tab.records.asked == [True, True, False]
    assert SUMMARY["reason"] not in json.dumps(tab.state.dict(), default=str) + caplog.text


def test_the_reasons_go_when_the_role_is_lost_before_a_later_page(tab):
    tab.records.items = [record(n, summary=SUMMARY) for n in range(60)]
    tab.go(LOAD)
    assert tab.state.summaries and len(tab.state.rows) == 50
    tab.go((ConversationsState.select, tab.state.rows[0].key))
    assert tab.state.timeline.summarized and tab.state.timeline.summary
    shown = tab.state.timeline
    tab.sign_in(TESTER)
    tab.go(MORE)
    assert not tab.state.summaries and len(tab.state.rows) == 60
    browser = json.dumps(tab.state.dict(), default=str)
    assert not [text for text in SUMMARY.values() if text != "bad" and text in browser]
    assert tab.state.timeline == dataclasses.replace(shown, summary=[], summarized=False)


@pytest.mark.parametrize("read", [MORE, LOAD])
@pytest.mark.parametrize("role", [EDITOR, TESTER, None])
def test_a_failed_read_keeps_summaries_only_for_an_editor(tab, read, role):
    tab.records.items = [record(n, summary=SUMMARY) for n in range(60)]
    tab.go(LOAD)
    tab.go((ConversationsState.select, tab.state.rows[0].key))
    before = tab.state.rows, tab.state.timeline
    tab.sign_in(*([role] if role else []))
    tab.records.failing = {"list"}
    tab.go(read)
    assert tab.state.more_failed if read == MORE else tab.state.failed
    rows, timeline = before
    if role != EDITOR:
        rows = [dataclasses.replace(row, reason="") for row in rows]
        timeline = dataclasses.replace(timeline, summary=[], summarized=False)
    assert tab.state.rows == (rows if read == MORE else [])
    assert tab.state.timeline == timeline and tab.state.summaries == (role == EDITOR)


def test_a_detail_names_the_voice_and_opens_without_the_catalog(tab):
    def started(**values):
        tab.records.items = [record(1, **values)]
        detail = asyncio.run(tab.services.detail(*tab.session, f"{1:032x}"))
        assert detail.state == "shown"
        return detail.timeline.entries[0].detail

    assert started() == "Voice · R13" and tab.status_reads == 0
    assert started(voice="nuri") == "Voice · R13 · Nuri" and tab.status_reads == 1
    tab.status = None
    assert started(voice="nuri") == "Voice · R13 · nuri"
    tab.services = dataclasses.replace(tab.services, fetch_status=None)
    assert started(voice="nuri") == "Voice · R13 · nuri"
    assert [event["outcome"] for event in tab.telemetry.events] == ["success"] * 4


@pytest.mark.parametrize(
    "failing,state,outcome", [(set(), "gone", "success"), ({"detail"}, "failed", "failure")]
)
def test_a_record_that_is_gone_is_no_failed_read(tab, failing, state, outcome):
    tab.records.failing = failing
    detail = asyncio.run(tab.services.detail(*tab.session, f"{1:032x}"))
    assert (detail.state, detail.timeline) == (state, None)
    assert tab.telemetry.events[0]["outcome"] == outcome


def test_without_a_role_no_record_is_read(tab):
    tab.sign_in()
    with pytest.raises(HTTPException):
        asyncio.run(tab.services.detail(*tab.session, f"{1:032x}"))
    assert tab.records.calls == [] and tab.telemetry.events == []


def test_no_search_text_or_filter_value_reaches_the_logs(tab, caplog):
    caplog.set_level(logging.DEBUG)
    tab.records.items = [record(1)]
    tab.go(OPTIONS)
    tab.go(tab.choice("community", "Shop"), (ConversationsState.choose_time, "Last hour"))
    tab.find("billing d", "Billing Desk")
    wanted = f"{77:032x}"
    tab.go((SEARCH, wanted))
    logs = caplog.text + json.dumps(tab.telemetry.events, default=str)
    for private in (
        "billing d",
        "Billing Desk",
        "a-billing",
        "Shop",
        "c-shop",
        "Last hour",
        wanted,
    ):
        assert private not in logs
    names = [set(event["filters"]) for event in tab.telemetry.events]
    assert {"community", "time", "agent"} in names and names[-1] == {"id"}
    browser = json.dumps(tab.state.dict(), default=str)
    for private in ("a-billing", "c-shop", "t-invoice", "r12", "SECRET"):
        assert private not in browser


SELECT, READ_AGAIN = ConversationsState.select, ConversationsState.read_again
OTHER = ConversationsState.open_other


def listed(tab, *items):
    """Load these conversations, newest first, and return the keys of their rows."""
    tab.records.items = list(items)
    tab.go(LOAD)
    return [row.key for row in tab.state.rows]


def shown(tab):
    return tab.state.panel, tab.state.selected, tab.state.conversation_id


def test_only_the_last_of_several_quick_selections_is_read_and_shown(tab):
    first, second, third = listed(tab, *(record(n, minutes=n) for n in (1, 2, 3)))

    async def quickly(kind):
        tab.records.during = None
        await tab.run((SELECT, second), (SELECT, third))
        assert shown(tab) == ("loading", third, "")

    tab.records.during = quickly
    tab.go((SELECT, first))
    assert tab.records.of("detail") == [f"{1:032x}", f"{3:032x}"]
    assert shown(tab) == ("shown", third, f"{3:032x}")


def test_a_new_selection_is_never_published_with_the_previous_timeline(tab, monkeypatch):
    first, second = listed(tab, record(1, minutes=1), record(2))
    tab.go((SELECT, first))
    published = []

    async def publish(self, *error):
        published.append((*shown(tab), len(self.timeline.entries)))

    monkeypatch.setattr(ConversationsState, "__aexit__", publish, raising=False)
    tab.go((SELECT, second))
    assert published[0] == ("loading", second, "", 0)
    assert published[-1][:3] == ("shown", second, f"{2:032x}")


def test_an_answer_that_arrives_as_the_next_row_is_marked_is_dropped(tab, monkeypatch):
    first, second = listed(tab, record(1, minutes=1), record(2))
    published = []

    async def journey():
        asked, answer = asyncio.Event(), asyncio.Event()

        async def wait(kind):
            asked.set()
            await answer.wait()

        async def publish(self, *error):
            published.append(shown(tab))
            if len(published) == 1:
                answer.set()
                await earlier

        tab.records.during = wait
        earlier = asyncio.create_task(tab.run((SELECT, first)))
        await asked.wait()
        monkeypatch.setattr(ConversationsState, "__aexit__", publish, raising=False)
        await tab.run((SELECT, second))

    asyncio.run(journey())
    assert ("shown", second, f"{1:032x}") not in published
    assert published[-1] == ("shown", second, f"{2:032x}")


def test_a_filter_keeps_a_listed_selection_and_clears_another(tab):
    _, voice = listed(tab, record(1, minutes=1, channels=["text"]), record(2))
    tab.go((SELECT, voice), tab.choice("channel", "Voice"))
    assert [row.key for row in tab.state.rows] == [tab.state.selected] != [voice]
    assert shown(tab)[0::2] == ("shown", f"{2:032x}") and tab.state.timeline.entries
    tab.go(tab.choice("channel", "Text"))
    assert shown(tab) == ("none", "", "") and tab.state.timeline.entries == []
    assert len(tab.records.of("detail")) == 1


def test_a_filter_that_removes_the_selection_drops_its_late_answer(tab):
    (key,) = listed(tab, record(1))

    async def remove(kind):
        tab.records.during = None
        await tab.run(tab.choice("channel", "Text"))

    tab.records.during = remove
    tab.go((SELECT, key))
    assert shown(tab) == ("none", "", "")


def test_a_failed_read_can_be_retried_and_a_selected_row_read_again(tab):
    (key,) = listed(tab, record(1))
    tab.go((SELECT, key))
    tab.records.failing = {"detail"}
    tab.go((SELECT, key))
    assert shown(tab) == ("failed", key, f"{1:032x}") and tab.state.timeline.entries == []
    tab.records.failing = set()
    tab.go(READ_AGAIN)
    assert shown(tab) == ("shown", key, f"{1:032x}") and tab.state.timeline.entries
    tab.records.items = []
    tab.go((SELECT, key))
    assert shown(tab) == ("gone", key, f"{1:032x}")


def test_a_key_outside_the_table_or_of_a_replaced_row_selects_nothing(tab):
    (replaced,) = listed(tab, record(1))
    listed(tab, record(2))
    tab.go((SELECT, replaced), (SELECT, f"{2:032x}"), READ_AGAIN)
    assert shown(tab) == ("none", "", "") and tab.records.of("detail") == []


def test_a_role_lost_before_or_during_a_read_leaves_no_id_in_the_browser(tab):
    first, second = listed(tab, record(1, minutes=1), record(2))
    tab.go((SELECT, first))
    browser = json.dumps(tab.state.dict(), default=str)
    assert "Handover to" in browser and f"{1:032x}" in browser
    for private in ("SECRET", "a-billing", "t-invoice", "r13", f"{2:032x}"):
        assert private not in browser

    def select_without_a_trace():
        tab.go((SELECT, second))
        browser = json.dumps(tab.state.dict(), default=str)
        assert shown(tab) == ("failed", second, "") and "Handover to" not in browser
        assert f"{1:032x}" not in browser and f"{2:032x}" not in browser

    tab.sign_in()
    select_without_a_trace()
    tab.records.during = tab.lose_role
    for items, failing in ((tab.records.items, set()), ([], set()), ([], {"detail"})):
        tab.sign_in(EDITOR)
        tab.records.items, tab.records.failing = items, failing
        select_without_a_trace()
    assert len(tab.records.of("detail")) == 4


def test_a_late_copy_result_says_nothing_about_another_conversation(tab):
    copied = ConversationsState.show_copy_result
    first, second = listed(tab, record(1, minutes=1), record(2))
    tab.go((SELECT, first), (copied, [f"{1:032x}", "copied"]))
    assert tab.state.copy_result == "copied"
    tab.go((SELECT, second), (copied, [f"{1:032x}", "copied"]))
    assert tab.state.copy_result == ""


def switched(tab):
    """A call and the text that it went on by, as the keys of their rows, the text first."""
    text = record(1, minutes=1, channels=["text"], linkedId=f"{2:032x}")
    return listed(tab, text, record(2, linkedId=f"{1:032x}"))


def titles(tab):
    return [entry.title for entry in tab.state.timeline.entries]


def test_each_part_of_a_switched_conversation_opens_the_other(tab):
    text, call = switched(tab)
    tab.go((SELECT, call))
    assert titles(tab)[-1] == "Went on by text"
    tab.go(OTHER)
    assert shown(tab) == ("shown", text, f"{1:032x}") and titles(tab)[0] == "Began as a call"
    tab.go(OTHER)
    assert shown(tab) == ("shown", call, f"{2:032x}")


def test_the_other_part_opens_without_a_row_in_the_list(tab):
    switched(tab)
    tab.go(tab.choice("channel", "Voice"))
    (call,) = [row.key for row in tab.state.rows]
    tab.go((SELECT, call), OTHER)
    assert shown(tab) == ("shown", "", f"{1:032x}") and titles(tab)[0] == "Began as a call"
    tab.go(READ_AGAIN, OTHER)
    assert shown(tab) == ("shown", call, f"{2:032x}")


def test_the_other_part_stays_open_while_its_row_comes_and_goes(tab):
    call = record(900, minutes=1, linkedId=f"{901:032x}")
    text = record(901, minutes=90, channels=["text"], linkedId=f"{900:032x}")
    first, *_ = listed(tab, call, *(record(n) for n in range(1, 61)), text)
    assert tab.state.more
    tab.go((SELECT, first), OTHER)
    assert shown(tab) == ("shown", "", f"{901:032x}")
    # A list that was still loading doesn't close what the link opened.
    tab.go(LOAD)
    assert shown(tab) == ("shown", "", f"{901:032x}")
    tab.go(MORE)
    assert shown(tab) == ("shown", tab.state.rows[-1].key, f"{901:032x}")
    # A row that the person chose is cleared with its list, as before.
    tab.go((SELECT, tab.state.rows[-1].key), LOAD)
    assert shown(tab) == ("none", "", "")


def test_a_link_to_a_part_that_is_gone_says_so(tab):
    (call,) = listed(tab, record(2, linkedId=f"{1:032x}"))
    tab.go((SELECT, call), OTHER)
    assert shown(tab) == ("gone", "", f"{1:032x}") and titles(tab) == []


def test_without_a_link_or_a_role_no_other_part_is_read(tab):
    (key,) = listed(tab, record(3))
    tab.go(OTHER, (SELECT, key), OTHER)
    assert shown(tab) == ("shown", key, f"{3:032x}")
    assert tab.records.of("detail") == [f"{3:032x}"]
    _, call = switched(tab)
    tab.go((SELECT, call))
    tab.sign_in()
    tab.go(OTHER)
    assert tab.state.panel == "failed" and tab.state.conversation_id == ""
    assert f"{1:032x}" not in json.dumps(tab.state.dict(), default=str)
    assert tab.records.of("detail") == [f"{3:032x}", f"{2:032x}"]
