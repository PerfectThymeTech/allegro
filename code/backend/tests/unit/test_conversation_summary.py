"""One summary after the end, and everything else about the conversation as without it."""

import asyncio
import gc
import json
import logging
from datetime import timedelta
from functools import partial
from types import SimpleNamespace

import pytest
from azure.core import MatchConditions

from caller_runtime.adapters.foundry_judge import Tokens
from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.observability import Telemetry
from caller_runtime.services import conversation_summary
from caller_runtime.services.conversation_summary import ConversationSummaries
from tests.record_doubles import RecordStore
from tests.unit.test_judging import entry
from tests.unit.test_metrics import measured as measured
from tests.unit.test_record_writer import anyio_backend as anyio_backend
from tests.unit.test_record_writer import start, worker

pytestmark = pytest.mark.anyio
SAID = "Zebra invoice"
KEPT = "Zebra charged twice"
ANSWER = {
    "reason": KEPT,
    "result": "Refund promised",
    "next_step": None,
    "open_question": None,
    "mood": "good",
}
STORED = {"reason": KEPT, "result": "Refund promised", "mood": "good"}


@pytest.fixture(autouse=True)
def short_polls(monkeypatch):
    monkeypatch.setattr(conversation_summary, "POLL_SECONDS", 0.001)


class Case:
    def __init__(self, telemetry=None):
        self.store = RecordStore()
        self.replica = self.store.replica("summary")
        self.now = self.store.clock.utc_now
        self.asked, self.answer, self.meanwhile = [], json.dumps(ANSWER), None
        self.entries = [
            entry("agent_answer", "Hello"),
            entry("user_text", SAID, agent=None),
            entry("tool_result", "secret tool result", call_id="c", name="lookup"),
        ]
        repository = RecordRepository(container=self.replica, utc_now=self.now)

        async def opened():
            return repository

        self.summaries = ConversationSummaries(self, opened, utc_now=self.now, telemetry=telemetry)

    async def summary(self, question):
        self.asked.append(question)
        if self.meanwhile:
            await self.meanwhile()
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer, Tokens(120, 30)

    def hangs(self, monkeypatch):
        """The request ends with the time limit, which passes as soon as the request runs."""
        limits = []

        def timeout(delay):
            assert delay == 30
            limits.append(asyncio.timeout(delay))
            return limits[-1]

        async def meanwhile():
            limits[-1].reschedule(asyncio.get_running_loop().time())
            await asyncio.Event().wait()

        self.meanwhile = meanwhile
        patched = SimpleNamespace(**vars(asyncio) | {"timeout": timeout})
        monkeypatch.setattr(conversation_summary, "asyncio", patched)

    async def words(self):
        return self.entries

    def turn(self, writer, *, new=True, key="chat"):
        turn = writer.begin(start(self.store, key, "text"), new=new)
        turn.summarize = partial(self.summaries.ended, self.words)
        return turn

    async def idle(self, writer):
        self.store.clock.advance(30)
        await writer.sweep()
        await writer.flush()

    async def settled(self):
        tasks = [task for *_, task in self.summaries._tasks.values()]
        if tasks:
            _, late = await asyncio.wait(tasks, timeout=5)
            assert not late

    def row(self, key="chat"):
        return self.store._container.records[key]

    def rest(self):
        own = {"summary", "turnId", "recent", "mutationId", "_etag", "_ts", "ttl"}
        return {key: value for key, value in self.row().items() if key not in own}


async def ended(case, kind):
    async with worker(case.store) as writer:
        turn = case.turn(writer)
        await writer.flush()
        case.store.clock.advance(5)
        if kind == "goodbye":
            turn.end("goodbye")
            await writer.flush()
        else:
            turn.waiting()
            await writer.flush()
            await asyncio.sleep(0.01)
            assert not case.asked
            await case.idle(writer)
        await case.settled()


@pytest.mark.parametrize("kind", ["goodbye", "idle"])
async def test_an_end_gets_one_summary_and_keeps_the_rest(kind, monkeypatch):
    case, without = Case(), Case()
    await ended(case, kind)
    monkeypatch.setattr(without.summaries, "ended", lambda *_: None)
    await ended(without, kind)
    assert case.row()["summary"] == STORED and case.row()["endReason"] == kind
    assert "summary" not in without.row() and not without.asked
    assert case.rest() == without.rest()
    [(instructions, document)] = case.asked
    assert SAID in document and SAID not in instructions and "secret" not in document


async def test_the_30_seconds_start_when_the_waiting_time_is_over(monkeypatch):
    case, limits = Case(), []

    def timeout(delay):
        limits.append((case.now(), delay))
        return asyncio.timeout(delay)

    patched = SimpleNamespace(**vars(asyncio) | {"timeout": timeout})
    monkeypatch.setattr(conversation_summary, "asyncio", patched)
    await ended(case, "idle")
    assert limits == [(case.now(), 30)] and case.row()["summary"] == STORED


async def test_the_guessed_end_after_a_restart_gets_no_summary_but_the_real_end_does(monkeypatch):
    case, late = Case(), []
    async with worker(case.store) as writer, worker(case.store, "b") as other:
        turn = case.turn(writer)
        await writer.flush()
        case.store.clock.advance(29)
        with monkeypatch.context() as slow:
            slow.setattr(writer, "enqueue", late.append)
            turn.end("stopped")
        case.store.clock.advance(2)
        await other.sweep()
        await other.flush()
        assert case.row()["endReason"] == "runtime_restart"
        await asyncio.sleep(0.02)
        assert not case.asked and "summary" not in case.row()
        writer.enqueue(*late)
        await writer.flush()
        await case.settled()
    assert case.row()["endReason"] == "stopped" and case.row()["summary"] == STORED
    assert len(case.asked) == 1


async def test_two_notices_of_one_end_lead_to_one_request():
    case = Case()
    async with worker(case.store) as writer:
        turn = case.turn(writer)
        await writer.flush()
        at = case.now()
        case.summaries.ended(case.words, turn, at + timedelta(seconds=60))
        turn.end("goodbye")
        case.summaries.ended(case.words, turn, at + timedelta(seconds=30))
        await writer.flush()
        await case.settled()
        case.summaries.ended(case.words, turn, at)
        await case.settled()
    assert len(case.asked) == 1 and case.row()["summary"] == STORED


@pytest.mark.parametrize("moment", ["before", "during", "after"])
async def test_going_on_leaves_no_summary_of_the_earlier_end(moment):
    case = Case()
    async with worker(case.store) as writer:

        async def go_on():
            case.meanwhile = None
            # Later than the earlier turn: both are compared by their time.
            case.store.clock.advance(1)
            turn = writer.begin(start(case.store, "chat", "text"), new=False)
            await writer.flush()
            return turn

        turn = case.turn(writer)
        await writer.flush()
        turn.waiting()
        await writer.flush()
        if moment == "before":
            await go_on()
        elif moment == "during":
            case.meanwhile = go_on
        await case.idle(writer)
        await case.settled()
        if moment == "after":
            assert case.row()["summary"] == STORED
            await go_on()
        assert "summary" not in case.row() and case.row()["turnId"] != turn.nonce
        assert len(case.asked) == (moment != "before")


async def test_the_end_after_going_on_gets_its_own_summary():
    case = Case()
    async with worker(case.store) as writer:
        case.turn(writer).waiting()
        await writer.flush()
        case.store.clock.advance(5)
        second = case.turn(writer, new=False)
        await writer.flush()
        second.end("goodbye")
        await writer.flush()
        await case.settled()
        await case.idle(writer)
    assert len(case.asked) == 1 and case.row()["summary"] == STORED


async def test_a_late_record_gets_its_summary_and_a_missing_one_none(monkeypatch):
    case = Case()
    async with worker(case.store) as writer:
        turn = case.turn(writer)
        await writer.flush()
        case.summaries.ended(case.words, turn, case.now())
        await asyncio.sleep(0.02)
        assert not case.asked
        turn.summarize = None
        turn.end("stopped")
        await writer.flush()
        await case.settled()
        assert case.row()["summary"] == STORED
        monkeypatch.setattr(conversation_summary, "LIMIT", timedelta(seconds=0.05))
        never = case.turn(writer, key="never")
        await writer.flush()
        case.summaries.ended(case.words, never, case.now())
        await case.settled()
        assert len(case.asked) == 1 and "summary" not in case.row("never")


@pytest.mark.parametrize("change", ["changed", 503, 429])
async def test_a_write_that_fails_is_not_repeated(change):
    case = Case()

    async def meanwhile():
        if change == "changed":
            row = case.row() | {"mutationId": "0" * 32}
            await case.store.replica("other").replace_item(
                "chat",
                row,
                etag=row.pop("_etag"),
                match_condition=MatchConditions.IfNotModified,
            )
        else:
            case.replica.failures.append(change)

    case.meanwhile = meanwhile
    await ended(case, "goodbye")
    assert "summary" not in case.row() and len(case.asked) == 1
    assert [attempt.replica for attempt in case.store.attempts].count("summary") == 1


@pytest.mark.parametrize(
    "problem",
    ["greeting", "gone", "unusable", "unreadable", "capacity_unavailable", "broken", "hangs"],
)
async def test_without_a_summary_nothing_else_changes(problem, monkeypatch):
    case, without = Case(), Case()
    asked = problem not in ("greeting", "gone", "unreadable")
    if problem == "greeting":
        case.entries = case.entries[:1]
    elif problem == "gone":
        case.entries = ()
    elif problem == "unreadable":
        monkeypatch.setattr(case, "words", None)
    elif problem == "unusable":
        case.answer = json.dumps(ANSWER | {"result": "Write to zebra@example.com"})
    elif problem == "capacity_unavailable":
        case.answer = JudgeRefused("capacity_unavailable")
    elif problem == "broken":
        case.answer = ValueError(SAID)
    else:
        case.hangs(monkeypatch)
    await ended(case, "goodbye")
    monkeypatch.setattr(without.summaries, "ended", lambda *_: None)
    await ended(without, "goodbye")
    assert "summary" not in case.row() and len(case.asked) == asked
    assert case.rest() == without.rest()
    assert not [a for a in case.store.attempts if a.replica == "summary"]


async def test_the_257th_waiting_conversation_gets_no_summary():
    case = Case()
    async with worker(case.store) as writer:
        turns = [case.turn(writer, key=f"chat-{number}") for number in range(2)]
        await writer.flush()
        later = case.now() + timedelta(seconds=60)
        for number in range(256):
            other = SimpleNamespace(nonce="n", delta=SimpleNamespace(id=f"waiting-{number}"))
            case.summaries.ended(case.words, other, later)
        turns[0].end("goodbye")
        await writer.flush()
        assert len(case.summaries._tasks) == 256 and "chat-0" not in case.summaries._tasks
        await case.summaries.close()
        turns[1].end("goodbye")
        await writer.flush()
        await case.settled()
    assert "summary" not in case.row("chat-0") and case.row("chat-1")["summary"] == STORED


async def test_a_shutdown_ends_a_running_summary():
    case, entered = Case(), asyncio.Event()

    async def hangs():
        entered.set()
        await asyncio.Event().wait()

    case.meanwhile = hangs
    async with worker(case.store) as writer:
        case.turn(writer).end("goodbye")
        await asyncio.wait_for(entered.wait(), 5)
        await asyncio.wait_for(case.summaries.close(), 1)
    assert not case.summaries._tasks and "summary" not in case.row()


@pytest.mark.parametrize("problem", [None, "unusable", "broken", "store", "hangs"])
async def test_no_log_entry_has_a_word_or_leads_to_the_conversation(
    problem, measured, caplog, capfd, monkeypatch
):
    metrics, reader = measured
    telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    caplog.set_level(logging.DEBUG)
    case = Case(telemetry)
    if problem == "unusable":
        case.answer = json.dumps(ANSWER | {"result": f"{KEPT} zebra@example.com"})
    elif problem == "broken":
        case.answer = ValueError(f"{SAID} {KEPT}")
    elif problem == "store":

        async def meanwhile():
            case.replica.failures.append(503)

        case.meanwhile = meanwhile
    elif problem == "hangs":
        case.hangs(monkeypatch)
    with telemetry.span("http.request"):
        await ended(case, "goodbye")
    gc.collect()
    await asyncio.sleep(0)
    [event] = [e for e in telemetry.events if e["event"] == "conversation_record.summary"]
    assert event["reason_code"] == ("failed" if problem else "written")
    assert event["outcome"] == ("failure" if problem else "success")
    answered = problem not in ("broken", "hangs")
    assert event["question_tokens"] == str(120 * answered)
    assert event["answer_tokens"] == str(30 * answered)
    assert reader.get_metrics_data() is None
    spans = [(span.name, dict(span.attributes), span.events) for span in telemetry.spans]
    output = capfd.readouterr()
    everything = [telemetry.events, spans, caplog.text, output.out, output.err]
    assert "zebra" not in str(everything).lower() and "chat" not in str(event)
    telemetry.close()
