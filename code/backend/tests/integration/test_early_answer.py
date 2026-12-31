"""The first sentence of a spoken answer is said while the agent writes the rest (feature 587).

The scripted model stops after the beginning of the second sentence until a test lets it go on. The
scripted GPT-Live says what it got as soon as a test allows it. A lost sentence would be noticed
only after 5 s here, so a case that ends sooner didn't wait for words that can't come.
"""

import asyncio
import hashlib
import json
import time
from types import SimpleNamespace

import pytest

from caller_runtime.services.conversation import WORK_FAILED_LINE
from caller_runtime.services.speech_parts import (
    ANSWER_NOTE,
    FIRST_NOTE,
    HEARD_LINE,
    REST_NOTE,
)
from caller_runtime.services.wait_feedback import REMARK_CUES
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import provider_event, release_model, wait_for
from tests.integration import test_voice_delegation_context as direct
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_delegation_context import say, voice
from tests.integration.test_voice_session_end import speak, start
from tests.integration.test_voice_wait_feedback import asked, commentary, delegate, hang_up
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import handoff_to
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.anyio

FIRST = "Your order left the warehouse this morning. "
REST = "It arrives tomorrow before noon."
CHECK = "I will ask the depot now."
NEXT = "The depot confirms the new delivery date."
LOOKUP = "public_" + hashlib.sha256(b"beta-tool:public-lookup").hexdigest()[:32]
NOTES = (ANSWER_NOTE, FIRST_NOTE, REST_NOTE)
MOMENTS = ("before", "writing", "sent", "heard")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 30.0)
    monkeypatch.setattr(wait_feedback, "POLL_SECONDS", 0.02)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.1)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 5.0)


async def until(condition, within=3.0):
    end = time.monotonic() + within
    while not condition():
        assert time.monotonic() < end, "condition_not_reached"
        await asyncio.sleep(0.005)


class Call:
    """A voice call at the agent `b-entry`, with a scripted model and a scripted GPT-Live."""

    def __init__(self, text_execution_case):
        self.emit, _, self.requests, self.controls = text_execution_case[1:5]
        self.adapter = text_execution_case[7]
        self.given, self.quiet = [], []
        self.writing, self.sent = asyncio.Event(), asyncio.Event()
        self.written, self.words = asyncio.Event(), asyncio.Event()
        self.asked, self.acked = asyncio.Event(), asyncio.Event()
        self.written.set()
        self.acked.set()
        self.at, self.helpers = 0, []
        self.tool_calls, self.pauses = [], []
        # How many times GPT-Live drops the rest of an answer instead of saying it.
        self.drops = 0
        # Whether the caller heard a greeting, which says that this is an AI (feature 604).
        self.greeted = True

    async def open(self, live_case):
        from caller_runtime.domain.conversation import SessionLimits, WorkBudget
        from caller_runtime.observability import Telemetry

        self.telemetry = Telemetry("caller-runtime", "local")
        self.controller, self.segment, self.socket = await voice(
            live_case, self.case, telemetry=self.telemetry, capability_client=self
        )
        self.controller.introduced = self.greeted
        clock, slot = live_case[2], self.controller.policy.slot
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        await self.controller.policy.handover("routing", "lifecycle", work)
        await self.controller.policy.handover("b-entry", "routing", work)
        original = self.socket.send

        async def send(raw):
            event = json.loads(raw)
            spoken = event["type"] == "session.commentary.append"
            if spoken:
                self.given.append(event["content"])
                self.writing.set()
                await self.written.wait()
            elif event["type"] == "session.thinking.append":
                self.quiet.append(event["content"])
            await original(raw)
            if spoken:
                if "event_id" in event:
                    self.helpers.append(asyncio.create_task(self.acknowledge(event["event_id"])))
                self.sent.set()
                self.helpers.append(asyncio.create_task(self.speak(event["content"])))

        self.socket.send = send
        return self

    async def execute(self, **request):
        """The tool: what the voice had got when it ran."""
        self.tool_calls.append((list(self.given), self.controller._early))
        return {"name": "Synthetic result"}

    async def speak(self, text):
        await self.words.wait()
        if text.startswith(REST_NOTE) and self.drops:
            self.drops -= 1
            return
        self.at += 100
        for note in NOTES:
            text = text.removeprefix(note)
        await say(self.controller, "assistant", text, self.at, self.at + 50)

    async def acknowledge(self, event_id):
        await self.acked.wait()
        await self.socket.events.put(
            json.dumps({"type": "session.commentary.appended", "client_event_id": event_id})
        )

    async def hear(self, text, speaker="output"):
        """Words of one side. Only accepted audio of the caller counts as heard, as in a call."""
        self.at += 100
        await self.controller.accept_transcript(
            {
                "type": f"session.{speaker}_transcript.delta",
                "delta": text,
                "start_ms": self.at,
                "end_ms": self.at + 50,
            },
            generation=self.controller.policy.slot.generation,
            input_audio_accepted=speaker == "input",
        )

    async def ask(self, text="Where is my order?"):
        self.at += 100
        await say(self.controller, "caller", text, self.at, self.at + 50)
        await direct.delegate(self.controller, self.segment, self.socket, self.at + 50, text)

    def write(self, after=FIRST + REST[:4], *, fails=False):
        """The model stops when it has written this, by default with its second sentence begun."""
        pause = SimpleNamespace(
            after=after, reached=asyncio.Event(), go=asyncio.Event(), fails=fails
        )
        self.controls["pause"] = pause
        self.pauses.append(pause)
        return pause

    def read(self):
        """Take the events of GPT-Live, as the voice endpoint does."""

        async def reading():
            while True:
                event = await self.segment.next_event()
                if event["type"] == "session.delegation.created":
                    await self.controller.submit_delegation(
                        self.segment, event, task_text="And my invoice?"
                    )
                    self.asked.set()

        self.helpers.append(asyncio.create_task(reading()))

    async def ask_again(self):
        """A newer request while `read` runs."""
        self.at += 100
        await say(self.controller, "caller", "And my invoice?", self.at, self.at + 50)
        await self.socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": f"delegation-{self.at}",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": self.at + 50,
                }
            )
        )
        await until(self.asked.is_set)

    def results(self):
        return [
            (entry.delivery == "not_delivered", entry.content)
            for entry in self.controller.history.entries
            if entry.kind == "delegation_result"
        ]

    def events(self, name):
        return [event for event in self.telemetry.events if event["event"] == name]

    async def finish(self, before):
        """No task of the answer is left; then the call ends."""
        for pause in self.pauses:
            pause.go.set()

        def left():
            # The model adapter reads an abandoned answer to its end by itself.
            return [
                task.get_coro().__qualname__
                for task in asyncio.all_tasks() - before - set(self.helpers)
                if not task.get_coro().__qualname__.startswith("FoundryTextAdapter.")
            ]

        await until(lambda: not left())
        for helper in self.helpers:
            helper.cancel()
        await asyncio.gather(*self.helpers, return_exceptions=True)
        await self.segment.close()
        await self.adapter.close()
        logged = json.dumps(self.telemetry.events, default=str)
        self.telemetry.close()
        held = json.dumps(self.controller.history.render())
        for note in NOTES:
            assert note.strip() not in held and note.strip()[:40] not in logged
        assert FIRST.strip() not in logged


@pytest.fixture
def call(text_execution_case):
    call = Call(text_execution_case)
    call.case = text_execution_case
    call.controls["reply"] = FIRST + REST
    return call


def test_the_notes_leave_room_for_a_first_part():
    from caller_runtime.services.speech_parts import PART_BYTES, answer_parts

    for note in NOTES:
        parts = answer_parts("A sentence about an order. " * 40, note)
        assert len((note + parts[0]).encode()) <= PART_BYTES
        assert "".join(parts) == "A sentence about an order. " * 40


async def test_the_voice_gets_the_first_sentence_before_the_last_one_is_written(live_case, call):
    before = asyncio.all_tasks()
    await call.open(live_case)
    pause = call.write()
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: call.given == [FIRST_NOTE + FIRST])
    assert not work.done()
    pause.go.set()
    await asyncio.wait_for(work, 4)
    assert call.given == [FIRST_NOTE + FIRST, REST_NOTE + REST]
    assert call.results() == [(False, FIRST + REST)]
    await call.finish(before)


FAILED = ANSWER_NOTE + WORK_FAILED_LINE
WHOLE = ([ANSWER_NOTE + FIRST + REST], [(False, FIRST + REST)])
HEARD = [(False, FIRST)]
DROPPED = ([FIRST_NOTE + FIRST], [*HEARD, (True, REST)])
UNHEARD = [(True, FIRST + REST)]
# What the voice gets and what the history says: withdrawn, and then for each later moment.
WAYS_OUT = {
    "complete": (WHOLE, ([FIRST_NOTE + FIRST, REST_NOTE + REST], [(False, FIRST + REST)])),
    "tool": (
        ([ANSWER_NOTE + NEXT], [(False, NEXT)]),
        ([FIRST_NOTE + FIRST, ANSWER_NOTE + NEXT], [*HEARD, (False, NEXT)]),
    ),
    "handover": (
        ([ANSWER_NOTE + NEXT], [(False, NEXT)]),
        ([FIRST_NOTE + FIRST, ANSWER_NOTE + NEXT], [*HEARD, (False, NEXT)]),
    ),
    "refused handover": (
        ([ANSWER_NOTE + NEXT], [(False, NEXT)]),
        ([FIRST_NOTE + FIRST, ANSWER_NOTE + NEXT], [*HEARD, (False, NEXT)]),
    ),
    # Nothing is spoken yet, so there is nothing to interrupt.
    "interruption": (WHOLE, DROPPED),
    "new request": (
        ([*WHOLE[0], ANSWER_NOTE + NEXT], [*WHOLE[1], (False, NEXT)]),
        ([FIRST_NOTE + FIRST, ANSWER_NOTE + NEXT], [*UNHEARD, (False, NEXT)]),
    ),
    "failure": (([FAILED], []), ([FIRST_NOTE + FIRST, FAILED], HEARD)),
    "time limit": (([FAILED], []), ([FIRST_NOTE + FIRST, FAILED], HEARD)),
    "goodbye": (([], []), ([FIRST_NOTE + FIRST], [(True, FIRST)])),
    "end of the call": (([], []), ([FIRST_NOTE + FIRST], [])),
}
ACTIONS = ("tool", "handover", "refused handover")
# Words that came before it make the difference here.
AFTER_WORDS = {
    "new request": (
        [FIRST_NOTE + FIRST, ANSWER_NOTE + NEXT],
        [*HEARD, (True, REST), (False, NEXT)],
    ),
    "goodbye": ([FIRST_NOTE + FIRST], HEARD),
}


@pytest.mark.parametrize("moment", MOMENTS)
@pytest.mark.parametrize("way", WAYS_OUT)
async def test_each_way_out_says_nothing_twice(live_case, call, monkeypatch, way, moment):
    before = asyncio.all_tasks()
    await call.open(live_case)
    controller, controls = call.controller, call.controls
    pause = call.write(fails=way == "failure")
    if way in ACTIONS:
        controls["text_with_call"] = FIRST + CHECK
        pause.after = FIRST + CHECK[:4]
        controls["route"] = lambda body: (
            None
            if len(call.requests) > 1
            else (LOOKUP, {"inputs": {}})
            if way == "tool"
            else (handoff_to(body, "b-peer"), {} if way == "handover" else {"unknown": 1})
        )
    if way == "time limit":
        controller.queue._speech_work_seconds = 1
    if moment == "writing":
        call.written.clear()

    async def talking():
        # GPT-Live says something else, so the first sentence has to wait.
        while True:
            controller._assistant_words_at = time.monotonic()
            await asyncio.sleep(0.01)

    talk = asyncio.create_task(talking()) if moment == "before" else None
    if moment == "heard":
        call.words.set()
    await call.ask()
    call.read()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: controller._early is not None)
    if way in {*ACTIONS, "new request"}:
        controls["reply"] = NEXT
    if moment == "writing":
        await call.writing.wait()
    elif moment == "sent":
        await call.sent.wait()
    elif moment == "heard":
        await until(lambda: controller._early.given)
    else:
        assert call.given == []

    closing = None
    if way == "interruption":
        controller.interrupt_speech()
    elif way == "new request":
        # The voice endpoint does the same for a newer delegation.
        controller.interrupt_speech()
        # Its quiet update waits for the write that is on its way.
        newer = asyncio.create_task(call.ask_again())
        if moment != "writing":
            await newer
    elif way == "goodbye":
        controller.begin_closing()
    elif way == "end of the call":
        closing = asyncio.create_task(controller.close())
    if way not in {"time limit", "end of the call"}:
        pause.go.set()
    if moment == "before":
        await until(lambda: controller._early is None)
        talk.cancel()
    else:
        # The way out waits for what is already on its way.
        await asyncio.sleep(0.03)
    call.written.set()
    if way == "new request":
        await newer
    if way == "new request" and moment in {"writing", "sent"}:
        await until(lambda: call.sent.is_set() and controller._early is None)
    if way != "goodbye":
        call.words.set()
    if closing is not None:
        await asyncio.wait_for(closing, 4)
        await asyncio.gather(work, return_exceptions=True)
    else:
        await asyncio.wait_for(work, 4)
    while way == "new request" and controller.queue.busy:
        await asyncio.wait_for(controller.process_next(emit=call.emit), 4)

    withdrawn, spoken = WAYS_OUT[way]
    given, results = withdrawn if moment == "before" else spoken
    if moment == "heard":
        given, results = AFTER_WORDS.get(way, (given, results))
    assert call.given == given
    assert call.results() == results
    said = " ".join(call.given)
    assert all(said.count(text.strip()) <= 1 for text in (FIRST, REST, CHECK, NEXT))
    assert controller._early is None and not controller._speaking
    if way in ACTIONS:
        # The next step knows what the caller heard, and the caller waits anew.
        sent = call.requests[-1]["input"]
        lines = [entry for entry in sent if entry.get("role") == "developer"]
        # The application's own words are fixed; what an agent said stays the agent's.
        assert lines == (
            [] if moment == "before" else [{"role": "developer", "content": HEARD_LINE}]
        )
        if lines:
            assert sent[sent.index(lines[0]) - 1] == {
                "role": "assistant",
                "content": FIRST.strip(),
            }
        assert len(call.events("test.wait")) == (1 if moment == "before" else 2)
    if way == "tool":
        # It ran only when the first sentence was settled.
        assert call.tool_calls == [([] if moment == "before" else [FIRST_NOTE + FIRST], None)]
    if (True, REST) in results:
        assert REST in "".join(call.quiet)
    assert not call.events("test.delivery") or way in {"new request", "goodbye"}
    await call.finish(before)


@pytest.mark.parametrize("way", ["tool", "handover"])
async def test_no_first_sentence_starts_once_an_action_was_called(
    live_case, call, monkeypatch, way
):
    """The agent's text is read late, after its tool or its handover has started."""
    before = asyncio.all_tasks()
    await call.open(live_case)
    controller, controls = call.controller, call.controls
    controls["text_with_call"], controls["reply"] = FIRST + CHECK, NEXT
    controls["route"] = lambda body: (
        None
        if len(call.requests) > 1
        else (LOOKUP, {"inputs": {}})
        if way == "tool"
        else (handoff_to(body, "b-peer"), {})
    )
    called, gate, ended, started = asyncio.Event(), controller._gate, [], []
    speech_before_action, start_early = controller._speech_before_action, controller._start_early

    async def late(item, **options):
        slot = await gate(item, **options)
        if asyncio.current_task() is work and controller._runs:
            await asyncio.wait_for(called.wait(), 3)
        return slot

    async def before_action(item):
        await speech_before_action(item)
        ended.append(controller._early)
        called.set()

    def start(item, sentence, **options):
        started.append(sentence)
        return start_early(item, sentence, **options)

    monkeypatch.setattr(controller, "_gate", late)
    monkeypatch.setattr(controller, "_speech_before_action", before_action)
    monkeypatch.setattr(controller, "_start_early", start)
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await asyncio.wait_for(work, 4)
    assert started == [] and set(ended) == {None}
    assert call.given == [ANSWER_NOTE + NEXT]
    assert call.results() == [(False, NEXT)]
    await call.finish(before)


@pytest.mark.parametrize(
    ("pieces", "kept"),
    [
        ([(" Okay.", 1000, 1300)], True),
        ([(" Mm", 1000, 1200), ("-hmm.", 1200, 1500)], True),
        # Two stretches: each only listens.
        ([(" Oh, okay.", 1000, 1300), (" Mm-hmm.", 2500, 2800)], True),
        ([(" Stop.", 1000, 1300)], False),
        ([(" No.", 1000, 1300)], False),
        ([(" Okay,", 1000, 1300), (" stop.", 1400, 1700)], False),
        ([(" Okay", 1000, 1200), (" okay", 1200, 1400), (" okay.", 1400, 1600)], False),
        ([(" Mmm.", 1000, 2100)], False),
        ([(" Okay.", 1000, 1300), "new request"], False),
    ],
)
async def test_a_caller_who_only_listens_gets_the_rest(endpoint, pieces, kept):
    """The composed runtime hears the caller while the agent still writes the rest."""

    def scenario():
        pause = SimpleNamespace(
            after=FIRST + REST[:4], reached=asyncio.Event(), go=asyncio.Event(), fails=False
        )
        endpoint.controls.update(reply=FIRST + REST, pause=pause, stream_block=True)
        with endpoint.connect() as socket:
            browser, provider = start(endpoint, socket)
            for controller in endpoint.runtime._sessions.values():
                controller.introduced = True
            asked(endpoint, browser, provider, "delegation-early")
            release_model(endpoint)
            wait_for(lambda: commentary(provider, "delegation-early") == [FIRST_NOTE + FIRST])
            speak(endpoint, FIRST)
            wait_for(pause.reached.is_set)
            for piece in pieces:
                if piece == "new request":
                    delegate(endpoint, "delegation-newer")
                    continue
                text, start_ms, end_ms = piece
                provider_event(
                    endpoint,
                    {
                        "type": "session.input_transcript.delta",
                        "delta": text,
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                        "event_id": f"event_caller_{end_ms}",
                    },
                )
            time.sleep(0.1)
            endpoint.client.portal.call(pause.go.set)
            if kept:
                wait_for(lambda: len(commentary(provider, "delegation-early")) == 2)
                speak(endpoint, REST)
            time.sleep(0.2)
            given = commentary(provider, "delegation-early")
            assert given == [FIRST_NOTE + FIRST] + ([REST_NOTE + REST] if kept else [])
            assert hang_up(browser)["code"] == "stopped"

    await asyncio.to_thread(scenario)


async def test_a_first_sentence_that_nobody_hears_is_sent_once_more_and_then_all_is_dropped(
    live_case, call, monkeypatch
):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.2)
    before = asyncio.all_tasks()
    await call.open(live_case)
    pause = call.write()
    await call.ask()
    call.read()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: len(call.given) == 2)
    pause.go.set()
    await asyncio.wait_for(work, 4)
    assert call.given == [FIRST_NOTE + FIRST] * 2
    assert call.results() == [(True, FIRST + REST)]
    assert [event["outcome"] for event in call.events("test.delivery")] == ["success", "failure"]
    await call.finish(before)


ONCE, AGAIN = [FIRST_NOTE + FIRST, REST_NOTE + REST], [FIRST_NOTE + FIRST, *[REST_NOTE + REST] * 2]
SPOKEN, LOST_REST = [(False, FIRST + REST)], [(False, FIRST), (True, REST)]


@pytest.mark.parametrize("confirmed", ["late", "never"])
async def test_the_rest_does_not_wait_for_the_confirmation(live_case, call, monkeypatch, confirmed):
    """The first word shows that GPT-Live speaks; the confirmation only that it got the text."""
    from caller_runtime.services import conversation

    # Only the confirmation could end this wait in time.
    monkeypatch.setattr(conversation, "PART_ACK_SECONDS", 30.0)
    before = asyncio.all_tasks()
    call.acked.clear()
    await call.open(live_case)
    pause = call.write()
    await call.ask()
    call.read()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await call.sent.wait()
    # The whole answer is written before the first word.
    pause.go.set()
    await asyncio.sleep(0.2)
    assert call.given == ONCE[:1]
    call.words.set()
    await until(lambda: call.given == ONCE, within=1.0)
    if confirmed == "late":
        call.acked.set()
    await asyncio.wait_for(work, 4)
    assert call.given == ONCE and call.results() == SPOKEN
    assert not call.segment._acks
    call.acked.set()
    await call.finish(before)


FAILS = [("failure", "caller_spoke")]
# How often the rest is dropped, what happens then, what the voice gets, the history, the log.
REST_LOST = {
    "nothing": (1, ONCE, SPOKEN, []),
    "a sound": (1, AGAIN, SPOKEN, [("success", "caller_spoke")]),
    "a sound, dropped twice": (
        2,
        AGAIN,
        LOST_REST,
        [("success", "caller_spoke"), ("failure", "no_words")],
    ),
    "a sound, then its words": (1, ONCE, SPOKEN, []),
    "stop": (1, ONCE, LOST_REST, FAILS),
    "a sound, then stop": (1, ONCE, LOST_REST, FAILS),
    "stop, then its words": (1, ONCE, SPOKEN, []),
    "a new request": (1, ONCE, LOST_REST, [("failure", "newer_request")]),
    "a sound, then goodbye": (1, ONCE, LOST_REST, [("failure", "closing")]),
    "goodbye": (1, ONCE, SPOKEN, []),
    # As before this check, a given answer stays an answer when the caller hangs up.
    "a sound, then the end": (1, ONCE, SPOKEN, []),
}


@pytest.mark.parametrize("then", REST_LOST)
async def test_a_rest_that_a_sound_of_the_caller_stops_is_given_once_more(
    live_case, call, monkeypatch, then
):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    call.drops, given, results, logged = REST_LOST[then]
    await call.open(live_case)
    controller = call.controller
    pause = call.write()
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: controller._early is not None and controller._early.given)
    assert controller.working
    pause.go.set()
    await until(lambda: call.given == ONCE)

    async def caller(text):
        call.at += 100
        # Only accepted audio counts as heard, as in a call.
        spoken = {"delta": text, "start_ms": call.at, "end_ms": call.at + 50}
        await controller.accept_transcript(
            {"type": "session.input_transcript.delta", **spoken},
            generation=controller.policy.slot.generation,
            input_audio_accepted=True,
        )
        if text == "Stop.":
            controller.interrupt_speech()

    await asyncio.sleep(0.05)
    # Nothing is left to write; that the voice says it is only watched.
    assert not controller.working
    if "a sound" in then:
        await caller("Okay.")
    if "stop" in then:
        await caller("Stop.")
    if "its words" in then:
        call.at += 100
        await say(controller, "assistant", REST, call.at, call.at + 50)
    if then == "a new request":
        await caller("And")
        await call.ask_again()
    if "goodbye" in then:
        assert controller.begin_closing() is False
    if "the end" in then:
        await asyncio.sleep(0.05)
        work.cancel()
    await asyncio.wait({work}, timeout=4)
    assert work.done() and work.cancelled() is ("the end" in then)
    assert call.given == given
    assert call.results() == results
    delivery = [(event["outcome"], event["reason_code"]) for event in call.events("test.delivery")]
    assert delivery == logged
    assert controller._early is None and not controller._speaking
    if then == "a new request":
        await controller.process_next(emit=call.emit)
        assert call.given[: len(given)] == given
    await call.finish(before)


# The example of the review: GPT-Live says all of it, in no more words than the first sentence has.
WRITTEN = "Ihre Bestellung mit der Nummer 4711 hat unser Lager heute Morgen verlassen. "
WRITTEN_REST = "Sie kommt morgen an."
SAID, SAID_REST = "Ihre Bestellung 4711 ist heute früh raus.", " Morgen ist sie bei Ihnen."
# When the pause of GPT-Live begins, what it says after it, and how often it gets the rest.
OWN_WORDS = {
    "the rest, after a pause": ("after", SAID_REST, 1),
    "the rest, the pause began before it was sent": ("before", SAID_REST, 1),
    # The second half of the first sentence came after a pause, but before the rest was sent.
    "nothing, the first sentence had a pause": ("within", "", 2),
}


@pytest.mark.parametrize("case", OWN_WORDS)
async def test_a_rest_that_gpt_live_says_in_fewer_words_is_not_given_again(
    live_case, call, monkeypatch, case
):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    pause_began, own, times = OWN_WORDS[case]
    call.controls["reply"] = WRITTEN + WRITTEN_REST
    await call.open(live_case)
    controller = call.controller
    pause = call.write(WRITTEN + WRITTEN_REST[:4])
    await call.ask()
    call.read()

    # GPT-Live speaks here with its own words; the helper never says what it was given.
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: call.sent.is_set())
    if pause_began == "within":
        await call.hear(SAID[:16])
        await asyncio.sleep(0.15)
        await call.hear(SAID[16:])
    else:
        await call.hear(SAID)
    await until(lambda: controller._early.given)
    if pause_began == "before":
        await asyncio.sleep(0.15)
    pause.go.set()
    rest = REST_NOTE + WRITTEN_REST
    await until(lambda: call.given == [FIRST_NOTE + WRITTEN, rest])
    if pause_began == "after":
        await asyncio.sleep(0.15)
    if own:
        await call.hear(own)
    await call.hear("Okay.", "input")
    if times == 2:
        await until(lambda: call.given.count(rest) == 2)
        await call.hear(SAID_REST)
    await asyncio.wait_for(work, 4)
    assert call.given == [FIRST_NOTE + WRITTEN, *[rest] * times]
    assert call.results() == [(False, WRITTEN + WRITTEN_REST)]
    assert len(call.events("test.delivery")) == times - 1
    await call.finish(before)


# What happens while the rest still waits to be written, what after it, and how often it is given.
AROUND_THE_WRITE = {
    "a sound before it": (["Okay."], [], 1),
    "a sound after it": ([], ["Okay."], 2),
    "a sound on both sides": (["Okay."], ["Okay."], 2),
    "a new request before it": (["And"], [], 1),
}


@pytest.mark.parametrize("hold", ["the acknowledgement", "the write"])
@pytest.mark.parametrize("case", AROUND_THE_WRITE)
async def test_the_watch_starts_when_the_rest_is_written(live_case, call, monkeypatch, case, hold):
    """GPT-Live says the second half of the first sentence before that, and nothing of the rest."""
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    earlier, later, times = AROUND_THE_WRITE[case]
    await call.open(live_case)
    controller, lock = call.controller, call.segment._write_lock
    pause = call.write()
    await call.ask()
    call.read()
    if hold == "the acknowledgement":
        call.acked.clear()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await call.sent.wait()
    await call.hear(FIRST[:10])
    await until(lambda: controller._early.given)
    if hold == "the write":
        await lock.acquire()
    pause.go.set()
    await asyncio.sleep(0.15)
    await call.hear(FIRST[10:])
    for text in earlier:
        await call.hear(text, "input")
    if case == "a new request before it":
        newest = controller._newest_request
        # It writes a quiet update as well, so it can only be finished after the held write.
        call.helpers.append(asyncio.create_task(call.ask_again()))
        await until(lambda: controller._newest_request != newest)
    assert call.given == ONCE[:1]
    if hold == "the write":
        lock.release()
    call.acked.set()
    await until(lambda: call.given == ONCE)
    for text in later:
        await asyncio.sleep(0.05)
        await call.hear(text, "input")
    if times == 2:
        await until(lambda: call.given == AGAIN)
        await call.hear(REST)
    await asyncio.wait_for(work, 4)
    assert call.given == [ONCE[0], *ONCE[1:] * times]
    assert call.results() == SPOKEN
    assert len(call.events("test.delivery")) == times - 1
    if case == "a new request before it":
        call.words.set()
        await asyncio.wait_for(controller.process_next(emit=call.emit), 4)
    await call.finish(before)


async def test_a_second_attempt_has_its_full_time_from_its_write(live_case, call, monkeypatch):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    call.drops = 1
    await call.open(live_case)
    lock, pause = call.segment._write_lock, call.write()
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    pause.go.set()
    await until(lambda: call.given == ONCE)
    call.words.clear()
    await call.hear("Okay.", "input")
    await lock.acquire()
    # The second attempt is due after 0.3 s of silence and then waits longer than its own 0.3 s.
    await asyncio.sleep(0.8)
    lock.release()
    await until(lambda: call.given == AGAIN)
    await asyncio.sleep(0.1)
    call.words.set()
    await asyncio.wait_for(work, 4)
    assert call.given == AGAIN and call.results() == SPOKEN
    assert [event["outcome"] for event in call.events("test.delivery")] == ["success"]
    await call.finish(before)


async def test_a_request_that_waits_starts_without_the_watch_for_the_rest(live_case, call):
    """GPT-Live says nothing of the rest, and the watch would take `ANSWER_START_SECONDS`."""
    before = asyncio.all_tasks()
    call.drops = 1
    await call.open(live_case)
    controller = call.controller
    begun = call.write(FIRST[:4])
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await begun.reached.wait()
    await call.ask_again()
    pause = call.write()
    begun.go.set()
    await until(lambda: controller._early is not None and controller._early.given)
    pause.go.set()
    # Far less than the 5 seconds of the watch.
    await asyncio.wait_for(work, 1)
    assert call.given[:2] == ONCE and call.results() == SPOKEN
    assert not call.events("test.delivery")
    await asyncio.wait_for(controller.process_next(emit=call.emit), 4)
    assert len(call.results()) == 2
    await call.finish(before)


@pytest.mark.parametrize("hold", ["the write", "the rest"])
async def test_no_remark_comes_after_the_first_sentence(live_case, call, monkeypatch, hold):
    """Neither one of this request nor one of the request that waits behind it."""
    from caller_runtime.services import wait_feedback

    before = asyncio.all_tasks()
    await call.open(live_case)
    begun = call.write(FIRST[:4])
    await call.ask()
    call.read()
    if hold == "the write":
        call.written.clear()
    call.words.set()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await begun.reached.wait()
    await call.ask_again()
    pause = call.write()
    begun.go.set()
    await pause.reached.wait()
    await call.writing.wait()
    # Both requests want their remark while the first sentence is written or the rest is awaited.
    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.0)
    monkeypatch.setattr(wait_feedback, "AFTER_WORDS_SECONDS", 0.0)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.0)
    await asyncio.sleep(0.3)
    call.written.set()
    await until(lambda: call.controller._early is not None and call.controller._early.given)
    await asyncio.sleep(0.3)
    pause.go.set()
    await asyncio.wait_for(work, 4)
    assert call.given[:2] == [FIRST_NOTE + FIRST, REST_NOTE + REST]
    # The answer is complete, so the other request may have its remark now.
    await until(lambda: len(call.given) > 2)
    assert call.given[2] in REMARK_CUES
    await asyncio.wait_for(call.controller.process_next(emit=call.emit), 4)
    await call.finish(before)


async def test_a_long_first_sentence_is_split_by_size_and_joined_without_a_gap(live_case, call):
    before = asyncio.all_tasks()
    long = "The order " + "with one more item " * 40 + "is here. "
    call.controls["reply"] = "  " + long + REST * 40
    await call.open(live_case)
    await call.ask()
    call.read()
    call.words.set()
    await asyncio.wait_for(call.controller.process_next(emit=call.emit), 4)
    notes = [text for text in call.given if text.startswith(NOTES)]
    assert len(notes) == 2 and all(len(text.encode()) <= 500 for text in call.given)
    said = "".join(call.given).replace(FIRST_NOTE, "").replace(REST_NOTE, "")
    assert said == long + REST * 40 and call.results() == [(False, said)]
    await call.finish(before)


async def test_a_text_conversation_streams_its_answer_as_before(text_execution_case):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["reply"] = FIRST + REST
    controller = await setup()
    controller.introduced = True
    await controller.submit_text("text-1", "Where is my order?")
    await controller.process_next(emit=emit)
    deltas = [message["text"] for message in messages if message["type"] == "text.delta"]
    text = FIRST + REST
    assert deltas == [text[start : start + 4] for start in range(0, len(text), 4)]
    assert messages[-1]["type"] == "text.completed"
    assert [entry.content for entry in controller.history.entries][-1] == text
    await controller.close()


# Without a greeting, the first answer says that this is an AI (feature 604).
AI = "I'm your digital assistant"
ADDED = AI + " \u2013 "
MARKED = f"\u27e6{AI}\u27e7, and your order left the warehouse this morning. "
JOINED = AI + ", and your order left the warehouse this morning. "
SAID_BY_THE_VOICE = "Hi, " + AI + "."
# What the agent writes first, when the voice says it itself, and the early sentence.
FIRST_ANSWERS = {
    "marked by the agent": (MARKED, None, JOINED),
    "left out by the agent": (FIRST, None, ADDED + FIRST),
    "after a first sentence without it": (
        "Good morning to you all! " + MARKED,
        None,
        "Good morning to you all! " + JOINED,
    ),
    "marked, but the voice said it": (MARKED, "\u27e6I'm", "And" + JOINED.partition(", and")[2]),
    "marked and a dash, but the voice said it": (
        f"\u27e6{AI}\u27e7 \u2013 " + FIRST,
        "\u27e6I'm",
        FIRST,
    ),
    "left out, and the voice said it": (FIRST, FIRST[:8], FIRST),
}


def says_it_once(call, voice=""):
    said = voice + "".join(call.given)
    assert said.count(AI) == 1
    kept = json.dumps([said, call.quiet, call.controller.history.render()], ensure_ascii=False)
    assert "\u27e6" not in kept and "\u27e7" not in kept


@pytest.mark.parametrize("case", FIRST_ANSWERS)
async def test_the_early_sentence_of_a_first_answer_says_that_it_is_an_ai(live_case, call, case):
    before = asyncio.all_tasks()
    written, said_at, early = FIRST_ANSWERS[case]
    call.greeted, call.controls["reply"] = False, written + REST
    await call.open(live_case)
    pause = call.write(said_at or written + REST[:4])
    await call.ask()
    call.read()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    if said_at:
        assert call.given == []
        await call.hear(SAID_BY_THE_VOICE)
        begun, pause = pause, call.write(written + REST[:4])
        begun.go.set()
        await pause.reached.wait()
    call.words.set()
    await until(lambda: call.given == [FIRST_NOTE + early])
    assert not work.done()
    pause.go.set()
    await asyncio.wait_for(work, 4)
    assert call.given == [FIRST_NOTE + early, REST_NOTE + REST]
    assert call.results() == [(False, early + REST)]
    says_it_once(call, SAID_BY_THE_VOICE if said_at else "")
    await call.finish(before)


@pytest.mark.parametrize("waits_for", ["the voice", "the write"])
@pytest.mark.parametrize("written", [f"\u27e6{AI}\u27e7 \u2013 " + FIRST, FIRST])
async def test_an_early_sentence_is_withdrawn_when_the_voice_says_it_before_the_write(
    live_case, call, written, waits_for
):
    """The sentence with the half sentence is ready, but not on its way."""
    before = asyncio.all_tasks()
    call.greeted, call.controls["reply"] = False, written + REST
    await call.open(live_case)
    controller, lock = call.controller, call.segment._write_lock
    pause = call.write(written + REST[:4])
    await call.ask()
    call.read()
    # Words of GPT-Live hold the sentence back before its write, the lock during it.
    if waits_for == "the voice":
        begun, pause = pause, call.write(written[:8])
        work = asyncio.create_task(controller.process_next(emit=call.emit))
        await pause.reached.wait()
        await call.hear("Hi, ")
        go, pause = pause.go, call.write(begun.after)
        go.set()
        await pause.reached.wait()
    else:
        begun, pause = pause, call.write(written[:8])
        work = asyncio.create_task(controller.process_next(emit=call.emit))
        await pause.reached.wait()
        await lock.acquire()
        go, pause = pause.go, call.write(begun.after)
        go.set()
        await pause.reached.wait()
        await asyncio.sleep(0.1)
    await until(lambda: controller._early is not None)
    assert call.given == []
    await call.hear(AI + ".")
    if lock.locked():
        lock.release()
    await asyncio.sleep(0.1)
    call.words.set()
    pause.go.set()
    await asyncio.wait_for(work, 4)
    assert call.given == [ANSWER_NOTE + FIRST + REST]
    assert call.results() == SPOKEN
    says_it_once(call, AI)
    await call.finish(before)


@pytest.mark.parametrize("heard", [True, False])
@pytest.mark.parametrize("way", ACTIONS)
async def test_the_step_after_an_early_first_answer_says_it_only_when_nobody_heard_it(
    live_case, call, way, heard
):
    from caller_runtime.domain.ai_introduction import answer_request

    before = asyncio.all_tasks()
    call.greeted, controls = False, call.controls
    controls["text_with_call"], controls["reply"] = MARKED + CHECK, NEXT
    controls["route"] = lambda body: (
        None
        if len(call.requests) > 1
        else (LOOKUP, {"inputs": {}})
        if way == "tool"
        else (handoff_to(body, "b-peer"), {} if way == "handover" else {"unknown": 1})
    )
    await call.open(live_case)
    pause = call.write(MARKED + CHECK[:4] if heard else MARKED[:8])
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(call.controller.process_next(emit=call.emit))
    await pause.reached.wait()
    if heard:
        await until(lambda: call.controller._early is not None and call.controller._early.given)
    else:
        # The sentence waits for these words and is withdrawn when the action starts.
        await call.hear("One moment.")
    pause.go.set()
    await asyncio.wait_for(work, 4)
    says_it_once(call)
    sent = call.requests[-1]
    assert (answer_request() in sent["instructions"]) is not heard
    text = json.dumps(sent["input"], ensure_ascii=False)
    assert "\u27e6" not in text and "\u27e7" not in text
    if heard:
        assert call.given == [FIRST_NOTE + JOINED, ANSWER_NOTE + NEXT]
        assert call.results() == [(False, JOINED), (False, NEXT)]
        assert {"role": "assistant", "content": JOINED.strip()} in sent["input"]
        assert {"role": "developer", "content": HEARD_LINE} in sent["input"]
    else:
        assert call.given == [ANSWER_NOTE + ADDED + NEXT]
        assert call.results() == [(False, ADDED + NEXT)]
        assert HEARD_LINE not in text
    await call.finish(before)


async def test_a_stop_while_the_rest_waits_for_its_write_drops_the_rest(
    live_case, call, monkeypatch
):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.3)
    before = asyncio.all_tasks()
    await call.open(live_case)
    controller, lock = call.controller, call.segment._write_lock
    pause = call.write()
    await call.ask()
    call.read()
    call.words.set()
    work = asyncio.create_task(controller.process_next(emit=call.emit))
    await pause.reached.wait()
    await until(lambda: controller._early is not None and controller._early.given)
    await lock.acquire()
    pause.go.set()
    await until(lambda: lock._waiters)
    await call.hear("Stop.", "input")
    controller.interrupt_speech()
    lock.release()
    await asyncio.wait_for(work, 4)
    await asyncio.sleep(0.4)
    assert call.given == ONCE[:1]
    assert call.results() == LOST_REST
    assert REST in "".join(call.quiet)
    assert not call.events("test.delivery")
    assert controller._early is None and not controller._speaking
    await call.finish(before)
