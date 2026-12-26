"""The Conversations page's reads: who may read, what the browser gets and what the logs hold."""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

import pytest
import reflex as rx
from fastapi import HTTPException

from management_app.adapters.record_client import RecordReadError
from management_app.page_registry import LEGACY, V2
from management_app.state import conversations
from management_app.state.conversations import ConversationsServices, ConversationsState
from tests.unit.test_overview_state import (  # noqa: F401  (fixture and helpers)
    EDITOR,
    TESTER,
    composed,
    connect,
    reflex_environment,
)

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
REVISION = {
    "agents": [
        {"agentId": "a-hello", "name": "Reception", "role": "welcome", "prompt": "SECRET"},
        {"agentId": "a-route", "name": "Routing", "role": "routing"},
        {"agentId": "a-billing", "name": "Billing Desk", "role": "ordinary"},
        {"agentId": "a-orders", "name": "Order Status", "role": "ordinary"},
        {"agentId": "a-bye", "name": "Goodbye", "role": "goodbye"},
    ],
}


def handover(target, result="applied"):
    return {"fromAgentId": "a-hello", "toAgentId": target, "result": result}


def record(number, minutes=5, **values):
    return {
        "id": f"{number:032x}",
        "startedAt": (NOW - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z"),
        "channels": ["voice"],
        "status": "ended",
        "revision": {"id": "r13", "number": 13},
        "entryAgentId": "a-hello",
        "currentAgentId": "a-billing",
        "handovers": [handover("a-route"), handover("a-billing")],
        "truncated": False,
        "lengthSeconds": 192.4,
        "outcome": "resolved",
        "toolCalls": [{"toolId": "t-invoice", "arguments": "SECRET"}],
    } | values


class Records:
    """The runtime's two reads over a list: fixed period, newest first, resumable."""

    def __init__(self):
        self.items, self.calls, self.failing, self.incomplete = [], [], set(), set()
        self.during = None

    async def _matching(self, kind, params):
        self.calls.append((kind, dict(params)))
        if self.during is not None:
            await self.during(kind)
        if kind in self.failing:
            raise RecordReadError("http_status_503")
        exact = {
            "channel": lambda item: item["channels"],
            "outcome": lambda item: [item.get("outcome")],
            "recordId": lambda item: [item["id"]],
            "revisionId": lambda item: [item["revision"]["id"]],
            "toolId": lambda item: [tool["toolId"] for tool in item["toolCalls"]],
            "agentId": lambda item: [item["currentAgentId"]],
            "communityId": lambda item: [item.get("firstCommunityId")],
        }
        at = datetime.fromisoformat
        return sorted(
            (
                item
                for item in self.items
                if at(params["from"]) <= at(item["startedAt"]) < at(params["to"])
                and all(params[key] in read(item) for key, read in exact.items() if key in params)
            ),
            key=lambda item: (at(item["startedAt"]), item["id"]),
            reverse=True,
        )

    async def list_records(self, params):
        found = await self._matching("list", params)
        size, start = int(params["pageSize"]), 0
        if token := params.get("continuationToken"):
            start = next(i for i, item in enumerate(found) if item["id"] == token) + 1
        page = found[start : start + size]
        return {
            "items": page,
            "continuationToken": page[-1]["id"] if len(found) > start + size else None,
            "potentiallyIncomplete": "list" in self.incomplete,
        }

    async def aggregates(self, params):
        total = len(await self._matching("number", params))
        return {"totals": {"total": total}, "potentiallyIncomplete": "number" in self.incomplete}

    def of(self, kind):
        return [params for name, params in self.calls if name == kind]


class Telemetry:
    def __init__(self):
        self.events = []

    def conversations_read(self, **fields):
        self.events.append(fields)


class Tab:
    """One browser tab of an editor, over synthetic records and revisions."""

    def __init__(self, app):
        self.app, self.records, self.telemetry = app, Records(), Telemetry()
        self.revisions, self.read = {"r13": REVISION}, []
        self.serve(self.records)
        self.sign_in(EDITOR)
        self.state = rx.State(_reflex_internal_init=True).get_substate(
            ConversationsState.get_full_name().split(".")
        )

    def serve(self, records):
        self.services = ConversationsServices(
            guard=self.app.conversations_services.guard,
            test_role=TESTER,
            records=records,
            read_revision=self.read_revision,
            telemetry=self.telemetry,
        )

    def sign_in(self, *roles):
        self.session = connect(self.app, *roles)

    async def read_revision(self, revision_id):
        self.read.append(revision_id)
        await asyncio.sleep(0)
        return self.revisions.get(revision_id)

    async def run(self, *events):
        for event in events:
            result = event.fn(self.state)
            if asyncio.iscoroutine(result):
                await result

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
    monkeypatch.setattr(
        ConversationsState, "_connection", lambda self: (result.services, *result.session)
    )
    monkeypatch.setattr(conversations, "_now", lambda: NOW)
    return result


LOAD, MORE = ConversationsState.load, ConversationsState.load_more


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
    assert [row.length for row in tab.state.rows] == [conversations.length(n) for n in newest_first]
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


def test_each_revision_is_read_once_and_names_its_own_conversations(tab):
    welcome, _, billing, *_ = REVISION["agents"]
    tab.revisions["r9"] = {"agents": [welcome, billing | {"name": "Invoices"}]}
    older = {"revision": {"id": "r9", "number": 9}, "handovers": []}
    tab.records.items = [record(1), record(2, 6, **older), record(3, 7, **older)]
    tab.go(LOAD, LOAD)
    assert sorted(tab.read) == ["r13", "r9"]
    assert [row.last for row in tab.state.rows] == ["Billing Desk", "Invoices", "Invoices"]


def test_a_failed_lookup_shows_unknown_agents_and_is_tried_again(tab):
    revision = tab.revisions.pop("r13")
    tab.records.items = [record(1)]
    tab.go(LOAD)
    assert tab.state.rows[0].last == "Unknown agent"
    tab.revisions["r13"] = revision
    tab.go(LOAD)
    assert tab.state.rows[0].last == "Billing Desk" and tab.read == ["r13", "r13"]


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
    assert [(r.start, r.channel, r.length, r.outcome) for r in tab.state.rows] == [
        ("26 Dec, 11:59", "Text", "—", "Running"),
        ("26 Dec, 11:58", "Voice", "1:05", "Tool timeout"),
        ("26 Dec, 11:57", "Voice", "1:02:05", "Other"),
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
                asyncio.run(read(*tab.session, query))
            assert refused.value.status_code == 403
        tab.go(LOAD)
        assert tab.state.failed and tab.state.rows == []
    assert len(tab.records.calls) == reads


def test_a_role_lost_between_two_reads_stops_the_second_one(tab):
    tab.records.items = [record(1)]

    async def lose(kind):
        tab.sign_in()

    tab.records.during = lose
    tab.go(LOAD)
    assert tab.records.of("number") == [] and tab.state.count_failed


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
