"""A voice test the service ends says goodbye first (feature 008, US2, FR-019 to FR-023, FR-030).

The cases run the composed runtime with the scripted GPT-Live double and the fake clock. The clock
is moved to the idle limit, to `expiresAt` - 25 s or to `authExpiresAt` - 25 s; the test plays the
browser and acknowledges every audio frame it receives, like the Test page.
"""

import asyncio
import base64
import json
import struct
import threading
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.contract.test_text_endpoint import endpoint as text_endpoint
from tests.contract.test_voice_endpoint import (
    authority_slots,
    general_commentary,
    greeting_events,
    provider_event,
    release_model,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

__all__ = ["text_endpoint"]

pytestmark = pytest.mark.usefixtures("answers_are_spoken")

GOODBYE = "Thank you for calling. Goodbye!"
NEVER = datetime(2000, 1, 1, tzinfo=UTC)


@pytest.fixture(autouse=True)
def short_close(monkeypatch):
    from caller_runtime.services import conversation

    # A goodbye request cut off by its 5 s budget is abandoned at the close, not 7 s later.
    monkeypatch.setattr(conversation, "CLOSE_SECONDS", conversation.RELEASE_RESERVE_SECONDS + 0.5)


@pytest.fixture
def histories(monkeypatch):
    """The shared history (and the response in progress) of each voice session as it closes."""
    from caller_runtime.services.conversation import ConversationExecutor

    captured = []
    close = ConversationExecutor.close

    async def recording(self, **options):
        captured.append(json.dumps([self.history.render(), self._open_speech], default=str))
        return await close(self, **options)

    monkeypatch.setattr(ConversationExecutor, "close", recording)
    return captured


@pytest.fixture
def renewals(monkeypatch):
    """The outcome of each idle-clock renewal: `renewed` or the refusal's code."""
    from caller_runtime.services.admission import AdmissionError, TestAdmissionService

    outcomes = []
    renew = TestAdmissionService.renew_idle

    async def recording(self, *args, **options):
        try:
            slot = await renew(self, *args, **options)
        except AdmissionError as error:
            outcomes.append(error.code)
            raise
        outcomes.append("renewed")
        return slot

    monkeypatch.setattr(TestAdmissionService, "renew_idle", recording)
    return outcomes


class Browser:
    """Plays what the runtime sends and acknowledges it, like the Test page."""

    def __init__(self, socket, ready):
        self.socket, self.ready = socket, ready
        self.sequence = 0
        self.audio = 0

    def command(self, message):
        self.sequence += 1
        self.socket.send_json(
            message | {"sequence": self.sequence, "sessionId": self.ready["sessionId"]}
        )

    def capture(self):
        """One 20-ms frame of caller audio."""
        self.audio += 1
        self.socket.send_bytes(
            struct.pack(">BII", 1, self.ready["generation"], self.audio) + b"\x05\0" * 480
        )

    def until_ended(self):
        """Read until `ended` or `error`; return every control message."""
        events = []
        while True:
            frame = self.socket.receive()
            if frame.get("bytes") is not None:
                _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
                self.command(
                    {"type": "audio.played", "generation": generation, "audioSequence": sequence}
                )
                continue
            if frame.get("text") is None:
                raise AssertionError(("closed_before_ended", events, frame))
            event = json.loads(frame["text"])
            events.append(event)
            if event["type"] in {"ended", "error"}:
                return events

    def closed(self):
        with pytest.raises(WebSocketDisconnect) as closed:
            self.socket.receive_json()
        return closed.value


def start(endpoint, socket, number=1, **options):
    socket.send_json(endpoint.message(number, **options))
    ready = socket.receive_json()
    assert ready["type"] == "ready", ready
    return Browser(socket, ready), endpoint.provider_sockets[-1]


def settle(endpoint):
    """The greeting attempt is over and the session listens (its renewal, if any, is written)."""
    wait_for(lambda: greeting_events(endpoint))
    time.sleep(0.6)


def to_idle_limit(endpoint, clock):
    """Move the clock to half a second before the idle limit."""
    slot = authority_slots(endpoint)[0]
    clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() - 0.5)
    return slot


def past_the_question(endpoint, clock, provider):
    """A silent caller is asked first (feature 584); then the clock moves to the next limit."""
    from caller_runtime.services.idle_question import QUESTION

    to_idle_limit(endpoint, clock)
    wait_for(lambda: said(provider, QUESTION))
    return to_idle_limit(endpoint, clock)


def said(provider, text):
    return [event for event in general_commentary(provider) if event["content"] == text]


def forwarded(provider):
    return len([e for e in provider.sent if e["type"] == "session.input_audio.append"])


def speak(endpoint, text):
    """GPT-Live speaks: one audio delta and its transcript."""
    provider_event(
        endpoint,
        {"type": "session.output_audio.delta", "delta": base64.b64encode(b"\0\x10" * 480).decode()},
    )
    provider_event(
        endpoint,
        {
            "type": "session.output_transcript.delta",
            "delta": text,
            "start_ms": 0,
            "end_ms": 900,
            "event_id": "event_goodbye",
        },
    )


def caller_says(endpoint, text, end_ms=20):
    provider_event(
        endpoint,
        {
            "type": "session.input_transcript.delta",
            "delta": text,
            "start_ms": 0,
            "end_ms": end_ms,
            "event_id": f"event_caller_{end_ms}",
        },
    )


def end_events(endpoint):
    return [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.session.end"
    ]


def outcome(event):
    return (event["outcome"], event["reason_code"], event["goodbye"], event["cancelled_wait"])


def assistant_words(events):
    return "".join(
        event["fragment"]
        for event in events
        if event["type"] == "transcript.delta" and event["speaker"] == "assistant"
    )


def test_silence_until_the_idle_limit_ends_with_the_goodbye_agents_words(
    endpoint, admission_case, histories, renewals
):
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        slot = past_the_question(endpoint, clock, provider)
        wait_for(lambda: said(provider, GOODBYE))
        closing = authority_slots(endpoint)[0]
        assert (closing.phase, closing.closing.reason) == ("closing", "inactivity")
        assert closing.closing.close_by == slot.idle_expires_at + timedelta(seconds=15)
        # While closing, caller audio is credited but not forwarded, and speech renews nothing.
        browser.capture()
        caller_says(endpoint, "Synthetic caller words")
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        ended = events[-1]
        assert ended["type"] == "ended", events
        assert (ended["code"], ended["cleanupStatus"]) == ("inactivity", "complete")
        # The goodbye reaches the transcript before the end (FR-022).
        assert assistant_words(events) == GOODBYE
        closed = browser.closed()
        assert (closed.code, closed.reason) == (1000, "inactivity")
    assert forwarded(provider) == 1
    assert any(
        event["type"] == "audio.credit" and event.get("acceptedAudioSequence") == 2
        for event in events
    )
    assert "session_closing" in renewals
    assert "renewed" not in renewals[renewals.index("session_closing") :]
    assert not authority_slots(endpoint)
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "inactivity", "delivered", "false")
    assert end["measurement"] == "goodbye_seconds" and 0 <= float(end["value"]) <= 15
    assert GOODBYE not in json.dumps(endpoint.client.app.state.telemetry.events)
    [request] = endpoint.controls["goodbye_requests"]
    assert not request.get("tools") and request["reasoning"] == {"effort": "low"}
    note = request["input"][-1]["content"]
    assert "has not responded" in note and "at most two sentences" in note
    assert "could not be finished" not in note
    # The goodbye is part of the shared history.
    assert GOODBYE in histories[0]


def test_gpt_live_streaming_silence_does_not_keep_the_call_busy(endpoint, admission_case):
    # On int GPT-Live streamed silent output audio all call long, so no idle goodbye ever came
    # (T101, 2026-12-07). Unacknowledged silence and silence just received count as quiet.
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    silence = base64.b64encode(b"\0\0" * 24).decode()
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        streaming = threading.Event()
        streaming.set()

        def stream():
            while streaming.is_set():
                provider_event(endpoint, {"type": "session.output_audio.delta", "delta": silence})
                time.sleep(0.1)

        streamer = threading.Thread(target=stream)
        streamer.start()
        try:
            time.sleep(0.6)
            past_the_question(endpoint, clock, provider)
            wait_for(lambda: said(provider, GOODBYE))
        finally:
            streaming.clear()
            streamer.join()
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "inactivity"), events
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "inactivity", "delivered", "false")


def test_the_idle_goodbye_starts_before_the_gates_refuse_with_a_clock_skew(
    endpoint, admission_case
):
    # On int (skew 1 s) every gate refused from 1 s before the idle limit, so with the goodbye
    # due at that same moment the open microphone's next frame ended the call (2026-12-07).
    from caller_runtime.services.idle_question import QUESTION

    service, clock = admission_case[0], admission_case[3]
    service._skew = 1
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        for line in (QUESTION, GOODBYE):
            slot = authority_slots(endpoint)[0]
            clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() - 2.5)
            browser.capture()
            wait_for(lambda line=line: said(provider, line))
        assert authority_slots(endpoint)[0].closing.reason == "inactivity"
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "inactivity"), events
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "inactivity", "delivered", "false")


def idle_questions(endpoint):
    return [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.idle.question"
    ]


def renewed_now(endpoint, clock):
    return (authority_slots(endpoint)[0].last_user_at or NEVER) >= clock.utc_now()


def test_an_answer_goes_on_with_the_call_and_a_later_silence_gets_its_own_question(
    endpoint, admission_case
):
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        past_the_question(endpoint, clock, provider)
        caller_says(endpoint, "Yes, I am here")
        wait_for(lambda: renewed_now(endpoint, clock))
        # The request that follows is handled like any other.
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-after", "type": "delegation", "target": "client"},
                "offset_ms": 40,
            },
        )
        wait_for(
            lambda: [
                event
                for event in provider.sent
                if event["type"] == "session.commentary.append"
                and event["delegation_id"] == "delegation-after"
            ]
        )
        wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)
        time.sleep(0.6)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: len(said(provider, QUESTION)) == 2)
        assert not end_events(endpoint) and not said(provider, GOODBYE)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "inactivity"
    assert [(event["outcome"], event["reason_code"]) for event in idle_questions(endpoint)] == [
        ("success", "asked"),
        ("success", "asked"),
    ]


def test_the_second_idle_limit_counts_from_the_end_of_the_question(endpoint, admission_case):
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, QUESTION))
        asked = authority_slots(endpoint)[0].idle_expires_at
        clock.advance(10)
        speak(endpoint, "Are you still there?")
        while (frame := socket.receive()).get("bytes") is None:
            pass
        _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
        browser.command(
            {"type": "audio.played", "generation": generation, "audioSequence": sequence}
        )
        wait_for(lambda: renewed_now(endpoint, clock))
        spoken = authority_slots(endpoint)[0].idle_expires_at
        assert spoken == asked + timedelta(seconds=10)
        clock.advance((asked - clock.utc_now()).total_seconds())
        time.sleep(0.6)
        assert not said(provider, GOODBYE)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))


def test_a_caller_who_asked_for_a_moment_gets_60_seconds(endpoint, admission_case, monkeypatch):
    """The call of issue 584, with the idle limit of 30 seconds that `int` has."""
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.idle_question import QUESTION

    settings = RevisionSnapshot.conversation_settings
    monkeypatch.setattr(
        RevisionSnapshot,
        "conversation_settings",
        lambda self: settings(self) | {"idleTimeoutSeconds": 30},
    )
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        assert authority_slots(endpoint)[0].idle_seconds == 30
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        caller_says(endpoint, "One moment, I have to look for it.")
        speak(endpoint, "No problem. Take your time.")
        while (frame := socket.receive()).get("bytes") is None:
            pass
        _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
        browser.command(
            {"type": "audio.played", "generation": generation, "audioSequence": sequence}
        )
        time.sleep(1)
        quiet = clock.utc_now()
        # The idle limit passes twice, and the call only stays open.
        for _limit in range(2):
            to_idle_limit(endpoint, clock)
            wait_for(lambda: renewed_now(endpoint, clock))
        assert clock.utc_now() - quiet > timedelta(seconds=50)
        clock.advance((quiet - clock.utc_now()).total_seconds() + 59.5)
        time.sleep(0.6)
        assert not general_commentary(provider)
        clock.advance(1)
        wait_for(lambda: said(provider, QUESTION))
        assert authority_slots(endpoint)[0].phase == "active"
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "inactivity"
    [event] = idle_questions(endpoint)
    assert (event["outcome"], event["reason_code"], event["moment"]) == ("success", "asked", "true")


def test_a_question_that_cannot_be_sent_still_ends_the_call(endpoint, admission_case, monkeypatch):
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    append = GptLiveSession.append_context

    async def refused(self, delegation_id, content, **options):
        if content == QUESTION:
            raise PermissionError("live_context_unavailable")
        return await append(self, delegation_id, content, **options)

    monkeypatch.setattr(GptLiveSession, "append_context", refused)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: idle_questions(endpoint))
        assert authority_slots(endpoint)[0].phase == "active"
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "inactivity"
    [event] = idle_questions(endpoint)
    assert (event["outcome"], event["reason_code"]) == ("failure", "unavailable")


def test_a_question_is_withheld_when_the_caller_speaks_before_it_is_sent(
    endpoint, admission_case, monkeypatch
):
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services import conversation
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    waiting, go = threading.Event(), threading.Event()
    send = GptLiveSession._send

    async def slow(self, event, **options):
        if event.get("content") == QUESTION:
            waiting.set()
            await asyncio.to_thread(go.wait, 30)
        return await send(self, event, **options)

    monkeypatch.setattr(GptLiveSession, "_send", slow)
    monkeypatch.setattr(conversation, "QUESTION_SEND_SECONDS", 30)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(waiting.is_set)
        clock.advance(1)
        caller_says(endpoint, "I have it now")
        wait_for(lambda: renewed_now(endpoint, clock))
        go.set()
        time.sleep(0.6)
        assert not said(provider, QUESTION) and not idle_questions(endpoint)
        # The next silence gets a question of its own.
        to_idle_limit(endpoint, clock)
        wait_for(lambda: idle_questions(endpoint))
        assert len(said(provider, QUESTION)) == 1
        assert authority_slots(endpoint)[0].phase == "active"
    assert [event["reason_code"] for event in idle_questions(endpoint)] == ["asked"]


def test_the_time_limit_comes_between_the_question_and_the_goodbye_for_silence(
    endpoint, admission_case
):
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    limit = clock.utc_now() + timedelta(seconds=160)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket, permit={"authExpiresAt": limit.isoformat()})
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: idle_questions(endpoint))
        slot = authority_slots(endpoint)[0]
        assert slot.idle_expires_at > limit - timedelta(seconds=25)
        clock.advance((limit - clock.utc_now()).total_seconds() - 24.5)
        wait_for(lambda: said(provider, GOODBYE))
        assert authority_slots(endpoint)[0].closing.reason == "other"
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "ended_by_server"
    assert len(idle_questions(endpoint)) == 1


def test_a_silent_text_conversation_gets_no_question(text_endpoint):
    assert text_endpoint.post(1).status_code == 200
    for _limit in range(2):
        text_endpoint.clock.advance(130)
        time.sleep(0.6)
    telemetry = text_endpoint.runtime._telemetry
    assert not [event for event in telemetry.events if event["event"] == "test.idle.question"]


def test_the_time_limit_goodbye_cancels_the_open_request_and_drops_its_answer(
    endpoint, admission_case, monkeypatch
):
    from caller_runtime.services import listening
    from caller_runtime.services.session_end import FALLBACK_CANCELLED_GOODBYE

    monkeypatch.setattr(listening, "RENEW_EVERY_SECONDS", 0.1)
    clock = admission_case[3]
    endpoint.controls.update(goodbye=GOODBYE, stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        # Readiness is done; every later request must be an agent's streamed one.
        endpoint.controls["prepare"] = False
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        caller_says(endpoint, "Synthetic caller request")
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-limit", "type": "delegation", "target": "client"},
                "offset_ms": 40,
            },
        )
        # The answer is being written: its model request stays open.
        wait_for(endpoint.entered.is_set)
        expires = datetime.fromisoformat(browser.ready["expiresAt"])
        lead = expires - timedelta(seconds=25)
        # The open request keeps the session busy, so the idle clock is renewed as time passes.
        while (lead - clock.utc_now()).total_seconds() > 60:
            clock.advance(60)
            now = clock.utc_now()
            wait_for(lambda now=now: (authority_slots(endpoint)[0].last_user_at or NEVER) >= now)
            browser.command({"type": "ping", "nonce": "alive"})
        clock.advance((lead - clock.utc_now()).total_seconds())
        # The Goodbye agent cannot write while the cancelled request still holds the model, so
        # the fallback guidance says the request could not be finished.
        wait_for(lambda: said(provider, FALLBACK_CANCELLED_GOODBYE))
        closing = authority_slots(endpoint)[0]
        assert closing.closing.reason == "time_limit"
        assert closing.closing.close_by == expires - timedelta(seconds=1)
        release_model(endpoint)
        wait_for(
            lambda: [
                e
                for e in endpoint.client.app.state.telemetry.events
                if e["event"] == "test.delegation"
            ]
        )
        speak(endpoint, "I could not finish that in this call. Goodbye!")
        events = browser.until_ended()
        ended = events[-1]
        assert (ended["type"], ended["code"]) == ("ended", "time_limit"), events
        assert browser.closed().code == 1000
    # The answer that arrived after the closing began was never spoken.
    assert not [
        e
        for e in provider.sent
        if e["type"] == "session.commentary.append" and e["delegation_id"] == "delegation-limit"
    ]
    wait_for(lambda: not authority_slots(endpoint))
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "time_limit", "fallback", "true")


@pytest.mark.parametrize("writer", ["refused", "late"])
def test_the_fallback_guidance_stands_in_when_no_goodbye_text_is_ready(
    endpoint, admission_case, monkeypatch, writer
):
    from caller_runtime.services import session_end

    clock = admission_case[3]
    if writer == "late":
        endpoint.controls.update(goodbye=GOODBYE, goodbye_block=True)
        monkeypatch.setattr(session_end, "GOODBYE_WRITE_SECONDS", 0.3)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        past_the_question(endpoint, clock, provider)
        wait_for(lambda: said(provider, session_end.FALLBACK_GOODBYE))
        speak(endpoint, "Goodbye!")
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "inactivity"), events
    assert not said(provider, GOODBYE)
    assert len(endpoint.controls["goodbye_requests"]) == 1
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "inactivity", "fallback", "false")


def test_close_by_ends_the_call_and_records_the_goodbye_as_not_delivered(
    endpoint, admission_case, monkeypatch
):
    from caller_runtime.domain import conversation as domain

    monkeypatch.setattr(domain, "CLOSING_GRACE", timedelta(seconds=2.5))
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        past_the_question(endpoint, clock, provider)
        wait_for(lambda: said(provider, GOODBYE))
        # GPT-Live never speaks it.
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "inactivity"), events
    wait_for(lambda: not authority_slots(endpoint))
    [end] = end_events(endpoint)
    assert outcome(end) == ("failure", "inactivity", "not_delivered", "false")
    # It ended before `closeBy`, ahead of the authority's own check.
    assert float(end["value"]) < 3


def test_the_sign_in_expiry_ends_the_call_with_a_goodbye_as_ended_by_server(
    endpoint, admission_case
):
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    signed_in_until = clock.utc_now() + timedelta(seconds=60)
    with endpoint.connect() as socket:
        browser, provider = start(
            endpoint, socket, permit={"authExpiresAt": signed_in_until.isoformat()}
        )
        settle(endpoint)
        clock.advance(35.5)
        wait_for(lambda: said(provider, GOODBYE))
        closing = authority_slots(endpoint)[0]
        assert closing.closing.reason == "other"
        assert closing.closing.close_by == clock.utc_now() + timedelta(seconds=15)
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "ended_by_server"), events
        closed = browser.closed()
        assert (closed.code, closed.reason) == (1000, "ended_by_server")
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "other", "delivered", "false")
    assert (
        "has to end the call now"
        in endpoint.controls["goodbye_requests"][0]["input"][-1]["content"]
    )


def test_the_conversation_size_limit_ends_the_call_with_a_goodbye(endpoint, monkeypatch):
    from caller_runtime.api import voice

    monkeypatch.setattr(voice, "CONTEXT_END_BYTES", 0)
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        caller_says(endpoint, "Synthetic caller words")
        wait_for(lambda: said(provider, GOODBYE))
        assert authority_slots(endpoint)[0].closing.reason == "other"
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "ended_by_server"), events
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "other", "delivered", "false")


@pytest.mark.parametrize("cause", ["live_connection", "restart"])
def test_a_broken_connection_or_a_restart_ends_without_a_goodbye(endpoint, cause):
    from caller_runtime.services.session_end import FALLBACK_GOODBYE

    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)

        async def broken():
            if cause == "restart":
                # What a shutdown does first: every session is fenced (Q6, R7.3).
                for controller in tuple(endpoint.runtime._sessions.values()):
                    controller.fence()
                return

            async def lost():
                raise ConnectionResetError("synthetic connection lost")

            provider.recv = lost
            await provider.events.put("{}")

        endpoint.client.portal.call(broken)
        last = browser.until_ended()[-1]
    # A lost voice is an orderly end for the platform (feature 740).
    assert last["type"] == ("ended" if cause == "live_connection" else "error"), last
    assert not end_events(endpoint)
    assert "goodbye_requests" not in endpoint.controls
    assert not said(provider, GOODBYE) and not said(provider, FALLBACK_GOODBYE)


@pytest.mark.parametrize("other", ["relay_failure", "goodbye"])
def test_a_stop_decides_the_end_when_another_task_finishes_with_it(endpoint, monkeypatch, other):
    # The stop fences the call, which lets the relay fail (or the goodbye finish) in the event-loop
    # pass between the stop and the endpoint reading which tasks finished (#329).
    from caller_runtime.api import voice
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.session_end import Delivery

    endpoint.controls["goodbye"] = GOODBYE
    waiting, fenced = threading.Event(), asyncio.Event()

    async def heard_at_the_stop(self, deadline):
        waiting.set()
        await fenced.wait()
        return True

    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        fence = ConversationExecutor.fence

        def fence_and_wake(self):
            fence(self)
            if fenced.is_set():
                return
            fenced.set()
            if other == "relay_failure":
                # The relay reads this event, finds the call fenced and fails.
                provider.events.put_nowait(
                    json.dumps({"type": "session.output_audio.delta", "delta": "AAA="})
                )

        monkeypatch.setattr(ConversationExecutor, "fence", fence_and_wake)
        if other == "goodbye":
            monkeypatch.setattr(Delivery, "wait", heard_at_the_stop)
            monkeypatch.setattr(voice, "due", lambda *_args, **_options: "time_limit")
            wait_for(waiting.is_set)
        browser.command({"type": "stop"})
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "stopped"), events
        closed = browser.closed()
        assert (closed.code, closed.reason) == (1000, "stopped")
    wait_for(lambda: not authority_slots(endpoint))
    # The other task did finish with the stop: the goodbye was recorded as delivered.
    assert [outcome(event) for event in end_events(endpoint)] == (
        [("success", "time_limit", "delivered", "false")] if other == "goodbye" else []
    )
    assert not [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] in {"test.session.failure", "test.slot"}
    ]


def slot_times(*, idle, expires=600, auth=900):
    start = datetime(2026, 10, 30, tzinfo=UTC)
    return start, SimpleNamespace(
        idle_expires_at=start + timedelta(seconds=idle),
        expires_at=start + timedelta(seconds=expires),
        auth_expires_at=start + timedelta(seconds=auth),
    )


def test_due_names_the_reason_the_service_ends_a_call():
    from caller_runtime.services.session_end import due

    start, slot = slot_times(idle=120)

    def at(seconds, *, listening=True, idle_deadline=slot.idle_expires_at):
        return due(
            slot,
            start + timedelta(seconds=seconds),
            listening=listening,
            idle_deadline=idle_deadline,
        )

    assert at(116.9) is None
    assert at(117) == "inactivity"
    # Busy (a wait or an answer): the idle limit does not end the call.
    assert at(119, listening=False) is None
    # A renewal the authority watcher has not seen yet counts at once.
    assert at(119, idle_deadline=slot.idle_expires_at + timedelta(seconds=30)) is None
    assert at(575, listening=False) == "time_limit"
    _start, signed_in = slot_times(idle=120, auth=300)
    assert due(signed_in, start + timedelta(seconds=275), listening=False, idle_deadline=start) == (
        "other"
    )


def test_a_goodbye_counts_as_delivered_after_its_output_has_played_for_half_a_second():
    from caller_runtime.services.session_end import Delivery

    pending = [960]

    async def scenario():
        delivery = Delivery(lambda: pending[0])
        # Output before the goodbye began does not count.
        delivery.output()
        delivery.arm()
        assert not await delivery.wait(time.monotonic() + 0.2)
        delivery.output()
        # Still playing in the browser.
        assert not await delivery.wait(time.monotonic() + 0.7)
        pending[0] = 0
        began = time.monotonic()
        assert await delivery.wait(began + 3)
        return time.monotonic() - began

    assert 0.45 <= asyncio.run(scenario()) < 2
