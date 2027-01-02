"""One record as the panel's texts: which events, in which order, said how."""

import dataclasses

import pytest

from management_app.state.conversation_timeline import Entry, Line, Names, timeline
from tests.conversation_records import SUMMARY, handover, record, tool_call
from tests.unit.test_conversations_state import PUBLISHED

NAMES = Names.of(PUBLISHED)
AT = "2026-12-26T11:55:00Z"
START = Entry("", "Started", "Voice · R13", instant=AT)
END = Entry("+3:12", "Ended", "Resolved")


def entries(**values):
    return timeline(record(1, **values), NAMES).entries


def test_a_conversation_shows_its_events_in_the_order_they_happened():
    shown = timeline(
        record(
            1,
            handovers=[
                handover("a-route", at=2_000),
                handover("a-billing", at=11_400, fromAgentId="a-route", communityId="c-money"),
            ],
            toolCalls=[tool_call("timeout", 60_000, 5_000), tool_call(at=15_000)],
            interruptOffsetsMs=[42_000],
            latency={"audible": {"p50Ms": 840, "p95Ms": 1_520}},
            interruptCount=1,
        ),
        NAMES,
    )
    assert shown.entries == [
        START,
        Entry("+0:02", "Handover to Routing", "From Reception to Routing"),
        Entry("+0:11", "Handover to Money", "From Routing to Billing Desk"),
        Entry("+0:15", "lookup_billing", "Succeeded · 840 ms"),
        Entry("+0:42", "Interrupted"),
        Entry("+1:00", "lookup_billing", "Timed out · 5.0 s", "error"),
        END,
    ]
    assert (shown.start, shown.duration, shown.channel) == (AT, "3 min 12 s", "Voice")
    assert (shown.p50, shown.p95, shown.interrupts, shown.tools) == ("840 ms", "1,520 ms", 1, 2)


@pytest.mark.parametrize(
    "values, said",
    [
        ({"voice": "nuri"}, "Voice · R13 · Nuri"),
        ({"voice": "gone"}, "Voice · R13 · gone"),
        ({}, "Voice · R13"),
    ],
)
def test_the_first_entry_names_the_voice_that_spoke(values, said):
    first = timeline(record(1, **values), NAMES, {"nuri": "Nuri"}).entries[0]
    assert first == dataclasses.replace(START, detail=said)


def test_a_summary_becomes_one_labelled_line_for_each_value():
    def lines(**values):
        return timeline(record(1, **values), NAMES).summary

    everything = [
        Line("Reason", "Invoice charged twice"),
        Line("Result", "The second charge is refunded."),
        Line("Next step", "The refund arrives in … days."),
        Line("Open question", "Why was it charged twice?"),
        Line("Mood at the end", "Bad"),
    ]
    assert lines(summary=SUMMARY) == everything
    partly = {key: SUMMARY[key] for key in SUMMARY if key != "nextStep"}
    assert lines(summary=partly) == [line for line in everything if line.label != "Next step"]
    for key, mood in (
        ("good", "Good"),
        ("neutral", "Neutral"),
        ("bad", "Bad"),
        ("not_clear", "Not clear"),
    ):
        short = {"reason": SUMMARY["reason"], "result": SUMMARY["result"], "mood": key}
        assert lines(summary=short) == [*everything[:2], Line("Mood at the end", mood)]
    assert lines() == []


def test_a_test_case_gets_the_agents_tools_and_outcome_of_the_record():
    def flow(**values):
        shown = timeline(record(1, **values), NAMES)
        return shown.agents, shown.last_agent, shown.called, shown.outcome, shown.duration

    finished = flow(
        handovers=[
            handover("a-route"),
            handover("a-orders", "refused_graph", fromAgentId="a-route"),
            handover("a-billing", fromAgentId="a-route"),
        ],
        toolCalls=[tool_call(), tool_call("timeout"), tool_call(tool="t-removed")],
    )
    assert finished == (
        "Reception → Routing → Billing Desk",
        "Billing Desk",
        "lookup_billing, Unknown tool",
        "Resolved",
        "3 min 12 s",
    )
    running = flow(
        status="active", outcome=None, currentAgentId="a-route", handovers=[], toolCalls=[]
    )
    assert running == ("Reception → Routing", "Routing", "None", "Still running", "")


def test_events_at_the_same_time_keep_one_order():
    titles = [
        entry.title
        for entry in entries(
            handovers=[handover("a-billing", at=7), handover("a-orders", at=7)],
            toolCalls=[tool_call(at=7)],
            interruptOffsetsMs=[7],
            failedTurns=[{"offsetMs": 7, "code": "SECRET"}],
            reopenOffsetsMs=[7],
        )
    ]
    assert titles == [
        "Started",
        "Conversation continued",
        "Handover to Billing Desk",
        "Handover to Order Status",
        "lookup_billing",
        "Interrupted",
        "Turn failed",
        "Ended",
    ]


@pytest.mark.parametrize(
    "event,title,detail,tone",
    [
        (
            {"handovers": [handover("a-orders", "refused_graph", communityId="c-shop")]},
            "Handover to Shop refused",
            "From Reception to Order Status",
            "warning",
        ),
        ({"toolCalls": [tool_call("error")]}, "lookup_billing", "Failed · 840 ms", "error"),
        ({"toolCalls": [tool_call("denied")]}, "lookup_billing", "Denied · 840 ms", "warning"),
        ({"failedTurns": [{"offsetMs": 0, "code": "SECRET"}]}, "Turn failed", "", "error"),
        (
            {"handovers": [handover("a-gone", communityId="c-gone")]},
            "Handover to Unknown agent",
            "From Reception to Unknown agent",
            "normal",
        ),
        ({"toolCalls": [tool_call(tool="t-gone")]}, "Unknown tool", "Succeeded · 840 ms", "normal"),
    ],
)
def test_what_went_wrong_or_has_no_name_is_said_in_words(event, title, detail, tone):
    shown = entries(**{"handovers": [], "toolCalls": []} | event)
    assert shown == [START, Entry("+0:00", title, detail, tone), END]


def test_a_running_conversation_has_no_end_and_no_length():
    running = record(1, status="active", channels=["text"], handovers=[], toolCalls=[])
    for ended in ("endedAt", "lengthSeconds", "outcome"):
        del running[ended]
    shown = timeline(running, NAMES)
    assert (shown.start, shown.duration) == (AT, "") and (shown.p50, shown.p95) == ("—", "—")
    assert shown.entries == [
        Entry("", "Started", "Text · R13", instant=AT),
        Entry("", "Still running"),
    ]


def test_missing_events_are_named_before_the_end_and_still_counted():
    shown = timeline(record(1, handovers=[], toolCallCount=300, truncated=True), NAMES)
    assert shown.tools == 300
    assert shown.entries[-2:] == [
        Entry("", "Later events weren't recorded", "", "warning"),
        END,
    ]
    # Only the list of its revisions was cut, so no event is missing.
    assert len(entries(handovers=[], truncated=True)) == 3


def test_a_continued_conversation_explains_the_jump_in_time():
    shown = timeline(
        record(
            1,
            handovers=[],
            toolCalls=[],
            reopenOffsetsMs=[3_600_000],
            endedAt="2026-12-26T12:57:11Z",
            lengthSeconds=251,
        ),
        NAMES,
    )
    assert (shown.start, shown.duration) == (AT, "4 min 11 s")
    assert shown.entries[1:] == [
        Entry("+1:00:00", "Conversation continued"),
        Entry("+1:02:11", "Ended", "Resolved"),
    ]


def test_each_part_of_a_switched_conversation_leads_to_the_other_at_the_switch():
    call = entries(linkedId="other", handovers=[], toolCalls=[])
    assert call == [START, END, Entry("", "Went on by text", link="other")]
    text = entries(linkedId="other", channels=["text"], handovers=[], toolCalls=[])
    assert text == [
        Entry("", "Began as a call", link="other"),
        dataclasses.replace(START, detail="Text · R13"),
        END,
    ]
    assert "other" not in repr(call + text)


def test_a_conversation_without_a_switch_has_no_line_for_it():
    for channel in ("voice", "text"):
        shown = entries(channels=[channel])
        assert (shown[0].title, shown[-1]) == ("Started", END)
        assert not any(entry.link for entry in shown)
