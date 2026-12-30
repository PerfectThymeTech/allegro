"""The caller hears the answer, and nothing about waiting follows it (feature 542).

The cases run the composed runtime with the scripted GPT-Live double, which says only what a
test lets it say. The times are shortened: no word within 0.6 s means that GPT-Live stays silent,
and 0.2 s without a word means that nobody is speaking. Only the case of a slow first word uses the
real limit.
"""

import asyncio
import threading
import time
from datetime import timedelta

import pytest

from caller_runtime.domain.conversation import SPEECH_WORK_SECONDS
from caller_runtime.services.conversation import (
    ANSWER_START_SECONDS,
    CLARIFY_LINE,
    WORK_FAILED_LINE,
)
from caller_runtime.services.session_end import FALLBACK_CANCELLED_GOODBYE
from caller_runtime.services.speech_parts import ANSWER_NOTE, FIRST_NOTE, REST_NOTE
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import release_model, wait_for
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import (
    GOODBYE,
    caller_says,
    forwarded,
    said,
    speak,
    start,
)
from tests.integration.test_voice_wait_feedback import (
    ANSWER,
    answers,
    asked,
    commentary,
    delegate,
    hang_up,
    remarks,
    wait_events,
)
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

REQUEST = "delegation-delivery"
GIVEN = f"[Result given to the voice assistant] {ANSWER}"
LOST = f"[Not delivered] {ANSWER}"


def given_text(provider):
    """What the voice got of an answer with several sentences, without the fixed texts."""
    first, *rest = commentary(provider, REQUEST)
    assert first.startswith(FIRST_NOTE) and all(REST_NOTE not in part for part in rest[1:])
    return first.removeprefix(FIRST_NOTE) + "".join(rest).removeprefix(REST_NOTE)


@pytest.fixture(autouse=True)
def quick_delivery(monkeypatch):
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 30.0)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.2)
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 0.6)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.6)
    monkeypatch.setattr(conversation, "CLOSE_SECONDS", conversation.RELEASE_RESERVE_SECONDS + 0.5)


def long_reply(sentences):
    """A first answer that says that Allegro is an AI, so that nothing is added to it."""
    text = "This sentence is one part of a long answer to the caller. "
    return "I'm your digital assistant \u2013 " + text * sentences


def deliveries(endpoint):
    return [
        (event["outcome"], event["reason_code"])
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.delivery"
    ]


@pytest.fixture
def results(monkeypatch):
    """The answers in the shared history of the running call, as the agents see them."""
    from caller_runtime.services.conversation import ConversationExecutor

    executors = []
    submit = ConversationExecutor.submit_delegation

    async def recording(self, *args, **options):
        executors.append(self)
        return await submit(self, *args, **options)

    monkeypatch.setattr(ConversationExecutor, "submit_delegation", recording)

    def read():
        return [
            entry["content"]
            for entry in executors[-1].history.render()
            if str(entry.get("content")).startswith(("[Result given", "[Not delivered]"))
        ]

    return read


def test_an_answer_that_nobody_speaks_is_sent_twice_and_recorded_as_not_delivered(
    endpoint, results
):
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: ("failure", "no_words") in deliveries(endpoint))
        assert len(answers(provider, REQUEST)) == 2
        assert deliveries(endpoint) == [("success", "no_words"), ("failure", "no_words")]
        wait_for(lambda: results() == [LOST])
        assert hang_up(browser)["code"] == "stopped"


def test_an_answer_that_a_newer_request_replaces_is_not_sent_again(endpoint, results):
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        caller_says(endpoint, " Something else, please.", end_ms=1000)
        delegate(endpoint, "delegation-newer")
        wait_for(lambda: answers(provider, "delegation-newer"))
        speak(endpoint, ANSWER)
        time.sleep(0.9)
        assert len(answers(provider, REQUEST)) == len(answers(provider, "delegation-newer")) == 1
        assert deliveries(endpoint) == [("failure", "newer_request")]
        wait_for(lambda: results() == [LOST, GIVEN])
        assert hang_up(browser)["code"] == "stopped"


def test_a_lost_answer_is_not_sent_again_when_the_call_is_ending(
    endpoint, admission_case, results, monkeypatch
):
    from caller_runtime.services import conversation

    clock = admission_case[3]
    # Only the end of the call can end this wait for the first word.
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 30.0)
    endpoint.controls.update(goodbye=GOODBYE, stream_block=True)
    signed_in_until = clock.utc_now() + timedelta(seconds=40)
    with endpoint.connect() as socket:
        browser, provider = start(
            endpoint, socket, permit={"authExpiresAt": signed_in_until.isoformat()}
        )
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        # 25 s before the sign-in expires the service ends the call.
        lead = signed_in_until - timedelta(seconds=25)
        clock.advance((lead - clock.utc_now()).total_seconds() + 0.5)
        wait_for(lambda: deliveries(endpoint) == [("failure", "closing")])
        wait_for(lambda: results() == [LOST])
        wait_for(lambda: said(provider, GOODBYE) or said(provider, FALLBACK_CANCELLED_GOODBYE))
        speak(endpoint, "Goodbye!")
        assert browser.until_ended()[-1]["code"] == "ended_by_server"
    assert len(answers(provider, REQUEST)) == 1
    assert deliveries(endpoint) == [("failure", "closing")]


def test_a_lost_answer_is_not_sent_again_after_the_time_limit(endpoint, admission_case, results):
    clock = admission_case[3]
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        clock.advance(SPEECH_WORK_SECONDS)
        wait_for(lambda: deliveries(endpoint) == [("failure", "budget")])
        wait_for(lambda: results() == [LOST])
        assert len(answers(provider, REQUEST)) == 1
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("after", ["the answer", "the answer and the caller", "nothing"])
def test_the_first_word_may_come_after_the_time_limit(
    endpoint, admission_case, results, monkeypatch, after
):
    from caller_runtime.services import conversation
    from caller_runtime.services.delegation import DelegationQueue

    clock, limit, written = admission_case[3], 5, []
    speak_answer = conversation.ConversationExecutor._speak

    async def complete(self, *args, **options):
        written.append(True)
        return await speak_answer(self, *args, **options)

    monkeypatch.setattr(conversation.ConversationExecutor, "_speak", complete)
    create = DelegationQueue.__init__

    def short(self, **options):
        create(self, **options)
        self._speech_work_seconds = limit

    monkeypatch.setattr(DelegationQueue, "__init__", short)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", limit + 1.0)
    reply = long_reply(12)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: commentary(provider, REQUEST) and written)
        clock.advance(limit)
        # The real time passes the limit too, while the answer waits for its first word.
        time.sleep(limit + 0.2)
        if after != "nothing":
            speak(endpoint, "This sentence")
        if after == "the answer and the caller":
            caller_says(endpoint, " Thanks.", end_ms=1000)
        wait_for(lambda: len(results()) == (1 if after == "nothing" else 2))
        # Neither a second attempt nor the failure sentence follows.
        (first,) = commentary(provider, REQUEST)
        first = first.removeprefix(FIRST_NOTE)
        assert reply.startswith(first) and len(first) < len(reply)
        if after == "nothing":
            assert results() == [f"[Not delivered] {reply}"]
            assert deliveries(endpoint) == [("failure", "budget")]
        else:
            given = f"[Result given to the voice assistant] {first}"
            assert results() == [given, f"[Not delivered] {reply[len(first) :]}"]
            assert deliveries(endpoint) == []
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("stuck", ["before the answer is sent", "after it was sent"])
def test_only_the_check_of_the_first_word_gets_more_time(endpoint, monkeypatch, stuck):
    from caller_runtime.services import conversation
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.delegation import DelegationQueue

    limit, extra = 1, 1.5
    create = DelegationQueue.__init__
    step = "_others_spoken" if stuck.startswith("before") else "_lost"
    original = getattr(ConversationExecutor, step)
    reached = []

    def short(self, **options):
        create(self, **options)
        self._speech_work_seconds = limit

    async def once(self, *args):
        reached.append(time.monotonic())
        if len(reached) == 1:
            await asyncio.Event().wait()
        return await original(self, *args)

    monkeypatch.setattr(DelegationQueue, "__init__", short)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", extra)
    monkeypatch.setattr(ConversationExecutor, step, once)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        began = time.monotonic()
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST, WORK_FAILED_LINE), timeout=10)
        # Without the end of the work, the first step would never return.
        ended = reached[1] - began
        assert (
            limit <= ended < limit + extra if stuck.startswith("before") else ended >= limit + extra
        )
        speak(endpoint, WORK_FAILED_LINE)
        assert hang_up(browser)["code"] == "stopped"


def test_later_parts_of_a_lost_answer_are_not_sent(endpoint, results):
    reply = long_reply(20)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: ("failure", "no_words") in deliveries(endpoint))
        wait_for(lambda: len(results()) == 1)
        first, again = commentary(provider, REQUEST)
        assert first == again
        assert reply.startswith(first.removeprefix(FIRST_NOTE)) and len(first) < len(reply)
        assert results() == [f"[Not delivered] {reply}"]
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("late_words", [False, True])
def test_an_answer_that_is_spoken_is_sent_once(endpoint, results, late_words):
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        if late_words:
            # The transcript of the request itself ends at its place in the audio (40 ms).
            caller_says(endpoint, " about my invoice", end_ms=40)
            time.sleep(0.1)
        speak(endpoint, ANSWER)
        time.sleep(0.9)
        assert len(answers(provider, REQUEST)) == 1
        assert deliveries(endpoint) == []
        wait_for(lambda: results() == [GIVEN])
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("caller", ["late words of the request", "new speech"])
def test_only_new_speech_drops_the_later_parts(endpoint, results, caller):
    reply = long_reply(20)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: commentary(provider, REQUEST))
        # Both come right after the first words of the answer; the request was made at 40 ms.
        speak(endpoint, "This sentence")
        caller_says(endpoint, " about my invoice", end_ms=40 if caller.startswith("late") else 1000)
        # Without acknowledgements each part follows after 2 s.
        wait_for(lambda: results(), timeout=15)
        time.sleep(0.2)
        sent = given_text(provider)
        given = f"[Result given to the voice assistant] {sent}"
        if caller.startswith("late"):
            assert sent == reply
            assert results() == [given]
        else:
            assert reply.startswith(sent) and len(sent) < len(reply)
            assert results() == [given, f"[Not delivered] {reply[len(sent) :]}"]
        assert deliveries(endpoint) == []
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize(
    ("limit", "quiet", "first_word"),
    [
        pytest.param(ANSWER_START_SECONDS, 0.2, 2.5, id="within the real limit"),
        # The caller's last words hold the second attempt back, so there is time for a late word.
        pytest.param(0.3, 2.0, 0.6, id="after the limit, before the second attempt"),
    ],
)
def test_an_answer_with_a_slow_first_word_is_sent_once(
    endpoint, results, monkeypatch, limit, quiet, first_word
):
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", limit)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", quiet)
    reply = long_reply(12)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: commentary(provider, REQUEST))
        time.sleep(first_word)
        assert len(commentary(provider, REQUEST)) == 1
        # A browser that sends nothing for 10 s ends the call, and the real limit takes almost that.
        browser.capture()
        speak(endpoint, "This sentence")
        wait_for(lambda: len(results()) == 1, timeout=10)
        # Long enough for a second attempt after these words.
        time.sleep(quiet + 0.3)
        assert given_text(provider) == reply
        assert deliveries(endpoint) == []
        assert results() == [f"[Result given to the voice assistant] {reply}"]
        assert hang_up(browser)["code"] == "stopped"


def test_words_that_react_to_the_caller_are_not_the_answer(endpoint, results):
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        caller_says(endpoint, " Are you still checking?", end_ms=1000)
        time.sleep(0.1)
        speak(endpoint, "Yes, one moment.")
        wait_for(lambda: len(answers(provider, REQUEST)) == 2)
        speak(endpoint, ANSWER)
        time.sleep(0.9)
        assert len(answers(provider, REQUEST)) == 2
        assert deliveries(endpoint) == [("success", "caller_spoke")]
        wait_for(lambda: results() == [GIVEN])
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("first", ["the caller", "the voice model"])
def test_who_speaks_first_decides_also_between_two_looks(endpoint, results, monkeypatch, first):
    from caller_runtime.services.conversation import ConversationExecutor

    look = threading.Event()
    lost = ConversationExecutor._lost

    async def after_both(self, *args):
        await asyncio.to_thread(look.wait, 5)
        return await lost(self, *args)

    monkeypatch.setattr(ConversationExecutor, "_lost", after_both)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        if first == "the caller":
            caller_says(endpoint, " Are you still checking?", end_ms=1000)
            speak(endpoint, "Yes, one moment.")
        else:
            speak(endpoint, ANSWER)
            caller_says(endpoint, " Thanks.", end_ms=1000)
        time.sleep(0.1)
        look.set()
        if first == "the caller":
            wait_for(lambda: len(answers(provider, REQUEST)) == 2)
            speak(endpoint, ANSWER)
        wait_for(lambda: results() == [GIVEN])
        assert len(answers(provider, REQUEST)) == (2 if first == "the caller" else 1)
        assert deliveries(endpoint) == (
            [("success", "caller_spoke")] if first == "the caller" else []
        )
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("meanwhile", ["a newer request", "late first words", "nothing"])
def test_the_second_attempt_is_checked_again_right_before_it_is_sent(
    endpoint, results, monkeypatch, meanwhile
):
    from caller_runtime.adapters.gpt_live import GptLiveSession

    held, go_on = threading.Event(), threading.Event()
    write = GptLiveSession._send
    attempts = []

    async def holding(self, event, **options):
        if event.get("delegation_id") == REQUEST and str(event.get("content")).endswith(ANSWER):
            attempts.append(event)
            if len(attempts) == 2:
                held.set()
                await asyncio.to_thread(go_on.wait, 5)
        return await write(self, event, **options)

    monkeypatch.setattr(GptLiveSession, "_send", holding)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(held.is_set)
        # It hasn't been sent yet, so nothing says that it was.
        assert deliveries(endpoint) == []
        if meanwhile == "a newer request":
            delegate(endpoint, "delegation-newer")
        elif meanwhile == "late first words":
            speak(endpoint, ANSWER)
        time.sleep(0.2)
        go_on.set()
        if meanwhile == "a newer request":
            wait_for(lambda: deliveries(endpoint) == [("failure", "newer_request")])
            wait_for(lambda: results()[:1] == [LOST])
        elif meanwhile == "late first words":
            wait_for(lambda: results() == [GIVEN])
            assert deliveries(endpoint) == []
        else:
            wait_for(lambda: deliveries(endpoint) == [("success", "no_words")])
        assert len(answers(provider, REQUEST)) == (2 if meanwhile == "nothing" else 1)
        assert hang_up(browser)["code"] == "stopped"


def test_an_answer_is_sent_at_once_when_nothing_is_waiting(endpoint, monkeypatch):
    from caller_runtime.services import conversation

    # Any wait for a remark or a report would now outlast the test.
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 60.0)
    monkeypatch.setattr(conversation, "REMARK_HOLD_SECONDS", 60.0)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        speak(endpoint, ANSWER)
        assert hang_up(browser)["code"] == "stopped"


def test_an_answer_waits_until_a_remark_before_it_was_spoken(endpoint, results, monkeypatch):
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        wait_for(lambda: remarks(provider, REQUEST))
        release_model(endpoint)
        for words in ("Still", " on it."):
            time.sleep(0.15)
            speak(endpoint, words)
        spoken_until = time.monotonic()
        assert not answers(provider, REQUEST)
        wait_for(lambda: answers(provider, REQUEST))
        assert time.monotonic() - spoken_until >= wait_feedback.SPEAKING_SECONDS
        speak(endpoint, ANSWER)
        assert commentary(provider, REQUEST)[1:] == [ANSWER_NOTE + ANSWER]
        wait_for(lambda: results() == [GIVEN])
        assert hang_up(browser)["code"] == "stopped"


def test_an_answer_does_not_wait_for_a_planned_remark(endpoint, monkeypatch):
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 1.5)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        asked_at = time.monotonic()
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST))
        assert time.monotonic() - asked_at < 1.5
        speak(endpoint, ANSWER)
        time.sleep(max(0.0, asked_at + 2.0 - time.monotonic()))
        assert commentary(provider, REQUEST) == [ANSWER_NOTE + ANSWER]
        assert hang_up(browser)["code"] == "stopped"


def test_a_remark_held_back_until_the_answer_is_never_sent(endpoint, monkeypatch):
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services import conversation, wait_feedback
    from caller_runtime.services.wait_feedback import REMARK_CUES

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 4.0)
    # An answer that waits for the remark would now outlast the test.
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 60.0)
    monkeypatch.setattr(conversation, "REMARK_HOLD_SECONDS", 60.0)
    held, go_on = threading.Event(), threading.Event()
    write = GptLiveSession._send

    async def holding(self, event, **options):
        if event.get("content") in REMARK_CUES:
            held.set()
            await asyncio.to_thread(go_on.wait, 5)
        return await write(self, event, **options)

    monkeypatch.setattr(GptLiveSession, "_send", holding)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        wait_for(held.is_set)
        monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 30.0)
        [session] = endpoint.runtime._sessions.values()
        delegate(endpoint, "delegation-newer")
        wait_for(lambda: len(session._waits) == 2)
        other = list(session._waits.values())[-1]
        release_model(endpoint)
        wait_for(lambda: answers(provider, REQUEST), timeout=0.8)
        go_on.set()
        time.sleep(0.2)
        assert commentary(provider, REQUEST) == [ANSWER_NOTE + ANSWER]
        # The wait of the other request doesn't count it either.
        assert other.ready_at() == other.started + 30.0
        [event] = wait_events(endpoint)
        assert (event["reason_code"], event["remarks"]) == ("answer", "0")
        speak(endpoint, ANSWER)
        assert hang_up(browser)["code"] == "stopped"


def test_an_answer_waits_for_words_of_the_voice_model(endpoint):
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        speak(endpoint, "Sure,")
        release_model(endpoint)
        for words in (" I'm", " on", " it."):
            time.sleep(0.1)
            speak(endpoint, words)
        assert not answers(provider, REQUEST)
        wait_for(lambda: answers(provider, REQUEST))
        speak(endpoint, ANSWER)
        assert commentary(provider, REQUEST) == [ANSWER_NOTE + ANSWER]
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("words", ["after the caller", "before the caller", "late transcript"])
def test_only_words_after_the_caller_replace_the_first_remark(endpoint, monkeypatch, words):
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    monkeypatch.setattr(wait_feedback, "AFTER_WORDS_SECONDS", 3.0)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        if words == "after the caller":
            caller_says(endpoint, "Synthetic caller request")
        spoken = time.monotonic()
        speak(endpoint, "Sure, I'm on it.")
        if words == "before the caller":
            caller_says(endpoint, "Synthetic caller request")
        delegate(endpoint, REQUEST)
        if words == "late transcript":
            caller_says(endpoint, "Synthetic caller request")
        wait_for(lambda: commentary(provider, REQUEST), timeout=10)
        assert (time.monotonic() - spoken >= 3.0) is (words == "after the caller")
        release_model(endpoint)
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("line", [WORK_FAILED_LINE, CLARIFY_LINE])
def test_a_fixed_sentence_goes_the_way_of_an_answer(endpoint, results, monkeypatch, line):
    from caller_runtime.services import wait_feedback
    from caller_runtime.services.conversation import ConversationExecutor

    async def failing(self, item, emit):
        await asyncio.sleep(0.5)
        raise PermissionError("model_unavailable")

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    if line == WORK_FAILED_LINE:
        monkeypatch.setattr(ConversationExecutor, "_execute", failing)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        # Without words of the caller, the runtime asks for them after the transcription wait.
        delegate(endpoint, REQUEST)
        wait_for(lambda: remarks(provider, REQUEST))
        for words in ("I'm", " still", " on", " it."):
            time.sleep(0.1)
            speak(endpoint, words)
        assert not answers(provider, REQUEST, line)
        wait_for(lambda: len(deliveries(endpoint)) == 2)
        assert commentary(provider, REQUEST)[1:] == [ANSWER_NOTE + line] * 2
        assert deliveries(endpoint) == [("success", "no_words"), ("failure", "no_words")]
        assert results() == []
        assert hang_up(browser)["code"] == "stopped"
