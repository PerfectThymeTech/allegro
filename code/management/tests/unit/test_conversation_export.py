"""Export events: one whole and recorded file for an editor, or none, and never any content."""

import asyncio
import base64
import json
import re

import httpx
import pytest

from management_app.page_registry import LEGACY, V2
from management_app.state import conversation_export
from management_app.state.conversation_export import ConversationExport, ConversationExportState
from management_app.state.conversations import ConversationsState
from tests.contract.test_record_client import PAGE, RECORD, client
from tests.conversation_records import SUMMARY, handover, record
from tests.unit.test_conversations_state import PUBLISHED, Tab, tab  # noqa: F401  (fixture)
from tests.unit.test_overview_state import (  # noqa: F401  (fixture and helpers)
    EDITOR,
    TESTER,
    composed,
    connect,
    reflex_environment,
)

EXPORT = ConversationExportState.export
TOO_MUCH = "Too much for one export. Narrow the filters."
LIVE = {"id": "revision-13", "number": 13}


class Desk:
    """The page of one editor with the export, its audit records and its log events."""

    def __init__(self, tab):  # noqa: F811
        self.tab, self.audited, self.logged, self.during = tab, [], [], None
        tab.revisions[LIVE["id"]] = PUBLISHED
        self.serve(tab.records)
        self.state = tab.state.get_substate([ConversationExportState.get_name()])
        self.arrive()

    def serve(self, records):
        self.service = self.tab.app.conversation_export = ConversationExport(
            records=records,
            read_revision=self.tab.read_revision,
            audit=self.audit,
            environment="Integration",
            telemetry=self,
        )

    async def audit(self, entry):
        self.audited.append(entry)
        if self.during:
            await self.during()
        return True

    def conversations_export(self, **event):
        self.logged.append((event["outcome"], event["count"]))

    def arrive(self):
        ConversationExportState.arrive.fn(self.state)

    def leave(self):
        ConversationExportState.leave.fn(self.state)

    def list(self, *items):
        self.tab.records.items = list(items)
        self.tab.go(ConversationsState.load)

    async def export(self):
        return await EXPORT.fn(self.state)

    def run(self):
        return asyncio.run(self.export())

    def silent(self):
        """No message and no running export."""
        state = self.state
        return not (state.exporting or state.export_ready or state.export_problem)


@pytest.fixture
def desk(tab, monkeypatch):  # noqa: F811
    monkeypatch.setattr(conversation_export, "app_state", lambda: tab.app)
    return Desk(tab)


def saved(event):
    """The name and the lines of the file that the browser gets."""
    assert event.handler.fn.__qualname__ == "_download"
    args = {str(name): json.loads(str(value)) for name, value in event.args}
    kind, data = args["url"].split(";base64,")
    assert kind == "data:application/jsonl"
    text = base64.b64decode(data).decode()
    assert text.endswith("\n")
    return args["filename"], [json.loads(line) for line in text.splitlines()]


def test_the_file_holds_each_match_once_as_returned_with_names(desk):
    moved = handover("a-billing", communityId="c-money")
    items = [
        record(1, 1, channels=["text"]),
        record(
            2,
            2,
            handovers=[moved],
            firstCommunityId="c-gone",
            currentCommunityId="c-money",
            revision=LIVE,
        ),
        record(3, 3, currentAgentId="a-gone", revision={"id": "revision-1", "number": 1}),
    ]
    desk.list(*items)
    desk.tab.go(desk.tab.choice("channel", "Voice"))
    name, (head, *lines) = saved(desk.run())

    assert re.fullmatch(r"allegro-conversations-\d{8}T\d{6}Z\.jsonl", name)
    exported = head.pop("exportedAt")
    assert re.sub(r"\D", "", name) == re.sub(r"\D", "", exported)[:14]
    assert head == {
        "kind": "export",
        "schemaVersion": "1.0.0",
        "environment": "Integration",
        "filters": {
            "from": desk.state._query.period["from"],
            "to": desk.state._query.period["to"],
            "channel": {"id": "voice", "name": "Voice"},
        },
        "count": 2,
        "mayBeIncomplete": False,
    }
    names = [line.pop("names") for line in lines]
    assert lines == items[1:]
    assert names[0] == {
        "agents": {"a-billing": "Billing Desk", "a-hello": "Reception"},
        "communities": {"c-gone": "Unknown community", "c-money": "Money"},
    }
    assert set(names[1]["agents"].values()) == {"Unknown agent"}

    (entry,) = desk.audited
    assert entry.action == "conversations.export" and entry.outcome == "success"
    assert entry.actor_ref == conversation_export.editor_of(*desk.tab.session)
    assert entry.id == "audit-export-" + entry.correlation_id and entry.revision_id is None
    assert entry.filter_names == ["channel"] and entry.conversation_count == 2
    assert not re.search(r"revision-|0{20}|Voice|Integration", entry.model_dump_json())
    assert desk.logged == [("success", 2)]


@pytest.mark.parametrize(
    ("count", "incomplete", "message"),
    [
        (1, False, "Export ready: 1 conversation"),
        (1000, False, "Export ready: 1,000 conversations"),
        (2, True, "Export ready: 2 conversations. Some may be missing."),
        (1001, False, TOO_MUCH),
        (0, False, "No conversations match these filters"),
    ],
)
def test_an_export_holds_1_to_1000_conversations(desk, count, incomplete, message):
    desk.list(record(1))
    desk.tab.records.items = [record(number) for number in range(count)]
    desk.tab.records.incomplete = {"list"} if incomplete else set()
    event, state = desk.run(), desk.state
    if message.startswith("Export ready"):
        _, (head, *lines) = saved(event)
        assert head["count"] == len({line["id"] for line in lines}) == len(lines) == count
        assert head["mayBeIncomplete"] is incomplete
        assert (state.export_ready, state.export_problem) == (message, "")
        assert desk.logged == [("success", count)] and len(desk.audited) == 1
    else:
        assert event is None and desk.audited == [] and desk.logged == [("success", None)]
        assert (state.export_ready, state.export_problem) == ("", message)


def test_the_file_holds_the_summary_and_the_audit_record_does_not(desk):
    desk.list(record(1, 1, summary=SUMMARY), record(2, 2))
    _, (_, with_summary, without) = saved(desk.run())
    assert with_summary["summary"] == SUMMARY and "summary" not in without
    (entry,) = desk.audited
    assert entry.filter_names == [] and entry.conversation_count == 2
    assert not any(str(text) in entry.model_dump_json() for text in SUMMARY.values())

    desk.tab.sign_in(TESTER)
    assert desk.run() is None and len(desk.audited) == 1


def test_a_test_on_a_draft_is_exported_with_unknown_names(desk, monkeypatch):
    """It names a frozen copy, for which the repository raises an error."""
    read = desk.tab.read_revision

    async def strict(revision):
        if not revision.startswith("revision-"):
            raise RuntimeError("configuration_store_unavailable")
        return await read(revision)

    monkeypatch.setattr(desk.tab, "read_revision", strict)
    desk.serve(desk.tab.records)
    draft = {"id": "test-copy-1", "number": 1}
    desk.list(record(1, 1, revision=LIVE), record(2, 2, revision=draft, firstCommunityId="c-money"))
    _, (_, live, tested) = saved(desk.run())
    assert live["names"]["agents"]["a-billing"] == "Billing Desk"
    assert set(tested["names"]["agents"].values()) == {"Unknown agent"}
    assert tested["names"]["communities"] == {"c-money": "Unknown community"}


@pytest.mark.parametrize(("count", "pages"), [(200, 2), (1000, 3)])
def test_an_export_stops_as_soon_as_its_lines_pass_10_mb(desk, count, pages):
    desk.list(record(1))
    # About 4 MB for each page of 100.
    desk.tab.records.items = [record(number, padding="x" * 40_000) for number in range(count)]
    before = len(desk.tab.records.of("list"))
    event = desk.run()
    assert len(desk.tab.records.of("list")) - before == pages
    assert (event is not None) is (count == 200) and len(desk.audited) == (count == 200)
    assert desk.state.export_problem == ("" if event else TOO_MUCH)


def fail_second_page(desk, monkeypatch):
    read = desk.tab.records.list_records

    async def once(params, **options):
        if "continuationToken" in params:
            raise RuntimeError("record_store_unavailable")
        return await read(params, **options)

    monkeypatch.setattr(desk.tab.records, "list_records", once)


def fail_names(desk, monkeypatch):
    async def read(revision):
        raise RuntimeError("configuration_store_unavailable")

    monkeypatch.setattr(desk.tab, "read_revision", read)
    desk.serve(desk.tab.records)


def fail_audit(desk, monkeypatch):
    async def refuse():
        raise RuntimeError("audit_store_unavailable")

    desk.during = refuse


def run_out_of_time(desk, monkeypatch):
    monkeypatch.setattr(conversation_export, "EXPORT_SECONDS", 0)


def switch_records_off(desk, monkeypatch):
    desk.serve(None)


def refuse_reads(desk, monkeypatch):
    desk.tab.records.failing = {"list"}


@pytest.mark.parametrize(
    "fault",
    [fail_second_page, fail_names, fail_audit, run_out_of_time, switch_records_off, refuse_reads],
)
def test_any_failure_gives_no_file_and_says_so(desk, monkeypatch, fault):
    desk.list(*(record(number, revision=LIVE) for number in range(120)))
    fault(desk, monkeypatch)
    assert desk.run() is None
    assert desk.state.export_problem == "Export failed" and not desk.state.exporting
    assert desk.logged == [("failure", None)]
    assert len(desk.audited) == (fault is fail_audit)

    # Other filters remove the message.
    desk.tab.go(ConversationsState.load)
    assert desk.state.export_problem == ""


def test_without_rows_or_with_a_searched_id_nothing_is_read(desk):
    desk.serve(None)
    desk.list()
    assert desk.run() is None
    desk.list(record(1))
    desk.tab.go((ConversationsState.search_for, f"{1:032x}"))
    assert desk.state.rows and desk.run() is None
    # A new choice waits for its rows.
    desk.tab.go((ConversationsState.search_for, ""))
    desk.state.period = "Last 7 days"
    assert desk.run() is None
    assert desk.silent() and desk.logged == []


@pytest.mark.parametrize("roles", [(TESTER,), ()])
def test_only_an_editor_is_offered_an_export_and_gets_one(desk, roles):
    desk.list(record(1))
    assert desk.state.export_offered
    asyncio.run(desk.tab.lose_role(""))
    desk.tab.sign_in(*roles)
    assert desk.run() is None and not desk.state.export_offered
    desk.arrive()
    assert not desk.state.export_offered
    assert desk.silent() and desk.audited == desk.logged == []


@pytest.mark.parametrize("ending", ["role", "page"])
@pytest.mark.parametrize("moment", ["read", "audit"])
def test_a_lost_role_or_a_left_page_ends_the_export_without_a_file(desk, ending, moment):
    desk.list(*(record(number) for number in range(120)))
    reads = len(desk.tab.records.of("list"))

    async def end(*_):
        if ending == "role":
            await desk.tab.lose_role("")
        else:
            desk.leave()
            desk.arrive()

    if moment == "read":
        desk.tab.records.during = end
    else:
        desk.during = end
    assert desk.run() is None
    assert desk.silent() and desk.state.export_offered is (ending == "page")
    # A role lost while the first page is read stops the second read.
    assert len(desk.tab.records.of("list")) - reads == (1 if moment == "read" else 2)
    # A record without a file is possible, a file without a record is not.
    assert len(desk.audited) == (moment == "audit") and desk.logged == [("success", None)]


@pytest.mark.parametrize("back", [True, False])
def test_a_dropped_connection_ends_an_export_only_if_it_stays_away(desk, back):
    desk.list(record(1))

    async def drop(*_):
        desk.tab.app.overview_services.guard.disconnect(desk.tab.session[0])
        if back:
            desk.tab.sign_in(EDITOR)

    desk.tab.records.during = drop
    assert (desk.run() is not None) is back
    assert desk.state.export_problem == ("" if back else "Export failed")
    assert desk.state.export_offered and len(desk.audited) == back


@pytest.mark.parametrize(("count", "message"), [(1001, ""), (0, ""), (1, "Export failed")])
def test_after_a_filter_change_only_a_failure_is_still_reported(desk, count, message):
    desk.list(record(1))

    async def change(*_):
        desk.tab.records.during = None
        await desk.tab.run(ConversationsState.load)
        if message:
            raise RuntimeError("record_store_unavailable")

    desk.tab.records.items = [record(number) for number in range(count)]
    desk.tab.records.during = change
    assert desk.run() is None and desk.state.export_problem == message


def test_a_second_click_and_other_filters_change_nothing_about_a_running_export(desk):
    desk.list(record(1), record(2, channels=["text"]))

    async def meanwhile(*_):
        desk.tab.records.during = None
        assert desk.state.exporting and await desk.export() is None
        await desk.tab.run(desk.tab.choice("channel", "Voice"))

    desk.tab.records.during = meanwhile
    _, (head, *lines) = saved(desk.run())
    assert head["count"] == len(lines) == 2 and "channel" not in head["filters"]
    assert desk.audited[0].filter_names == [] and len(desk.logged) == 1


@pytest.mark.parametrize("extra", [{}, {"transcript": "SECRET"}, {"callerId": "SECRET"}])
def test_an_answer_with_content_or_a_caller_gives_no_file(desk, extra):
    """The real client refuses every field that the runtime's contract doesn't know."""
    desk.list(record(1))
    answer = PAGE | {"items": [RECORD | extra]}

    desk.serve(client(lambda _: httpx.Response(200, json=answer)))
    event = desk.run()
    if extra:
        assert event is None and desk.state.export_problem == "Export failed"
        assert desk.audited == []
    else:
        _, (_, line) = saved(event)
        assert line.pop("names") and line == RECORD


def test_only_v2_has_the_export(monkeypatch, reflex_environment):  # noqa: F811
    assert isinstance(composed(monkeypatch, V2).conversation_export, ConversationExport)
    assert not hasattr(composed(monkeypatch, LEGACY), "conversation_export")
