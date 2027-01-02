"""The caller hears that the work goes on (feature 008, US3, R10, FR-024 to FR-029).

The cases run the composed runtime with the scripted GPT-Live double. The remark timetable is
shortened (first remark after 0.3 s, then every 0.4 s), so a wait of about a second has remarks.
"""

import asyncio
import base64
import struct
import threading
import time
from datetime import timedelta

import pytest

from caller_runtime.services.conversation_policy import ConversationPolicy
from tests.contract.test_voice_endpoint import (
    authority_slots,
    provider_event,
    release_model,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import LOOKUP
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import (
    GOODBYE,
    caller_says,
    end_events,
    forwarded,
    said,
    settle,
    speak,
    start,
    to_idle_limit,
)
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

ANSWER = "I'm your digital assistant \u2013 Synthetic shared streamed reply"


@pytest.fixture(autouse=True)
def quick_remarks(monkeypatch):
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    monkeypatch.setattr(wait_feedback, "AFTER_WORDS_SECONDS", 0.4)
    monkeypatch.setattr(wait_feedback, "REMARK_PAUSES_SECONDS", (0.4,))
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.1)
    # A remark GPT-Live never speaks holds the answer only briefly.
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 0.5)
    # A goodbye request cut off by its 5 s budget is abandoned at the close, not 7 s later.
    monkeypatch.setattr(conversation, "CLOSE_SECONDS", conversation.RELEASE_RESERVE_SECONDS + 0.5)


def delegate(endpoint, delegation_id):
    provider_event(
        endpoint,
        {
            "type": "session.delegation.created",
            "delegation": {"id": delegation_id, "type": "delegation", "target": "client"},
            "offset_ms": 40,
        },
    )


def commentary(provider, delegation_id):
    return [
        event["content"]
        for event in provider.sent
        if event["type"] == "session.commentary.append" and event["delegation_id"] == delegation_id
    ]


def remarks(provider, delegation_id):
    from caller_runtime.services.wait_feedback import REMARK_CUES

    return [text for text in commentary(provider, delegation_id) if text in REMARK_CUES]


def answers(provider, delegation_id, text=ANSWER):
    """The times this answer was sent, with or without the fixed text in front of it."""
    return [sent for sent in commentary(provider, delegation_id) if sent.endswith(text)]


def wait_events(endpoint):
    return [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.wait"
    ]


def play(browser):
    """Play the next audio frame, so the call listens again."""
    while (frame := browser.socket.receive()).get("bytes") is None:
        pass
    _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
    browser.command({"type": "audio.played", "generation": generation, "audioSequence": sequence})


def hang_up(browser):
    """Stop the call; a work error (`cleanupStatus` active) before `ended` is skipped."""
    browser.command({"type": "stop"})
    while True:
        events = browser.until_ended()
        if events[-1]["type"] == "ended":
            return events[-1]
        assert events[-1].get("cleanupStatus") == "active", events


def asked(endpoint, browser, provider, delegation_id):
    """The caller asks something; GPT-Live delegates it and the answer is being written."""
    endpoint.controls["prepare"] = False
    browser.capture()
    wait_for(lambda: forwarded(provider) == 1)
    caller_says(endpoint, "Synthetic caller request")
    delegate(endpoint, delegation_id)
    wait_for(endpoint.entered.is_set)


def test_remarks_fill_the_wait_and_stop_at_the_answer(endpoint):
    from caller_runtime.services.wait_feedback import REMARK_CUES

    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-wait")
        wait_for(lambda: remarks(provider, "delegation-wait"))
        # Output audio without a transcript does not hold the remarks back.
        provider_event(
            endpoint,
            {
                "type": "session.output_audio.delta",
                "delta": base64.b64encode(b"\0\x10" * 480).decode(),
            },
        )
        wait_for(lambda: len(remarks(provider, "delegation-wait")) >= 3)
        release_model(endpoint)
        wait_for(lambda: answers(provider, "delegation-wait"))
        speak(endpoint, ANSWER)
        time.sleep(0.9)
        spoken = commentary(provider, "delegation-wait")
        # Remarks only while waiting, each with the delegation id; the answer ends them.
        assert answers(provider, "delegation-wait") == spoken[-1:]
        cues = spoken[:-1]
        assert len(cues) >= 3 and all(cue in REMARK_CUES for cue in cues)
        assert all(first != second for first, second in zip(cues, cues[1:], strict=False))
        assert hang_up(browser)["code"] == "stopped"
    wait_for(lambda: wait_events(endpoint))
    [event] = wait_events(endpoint)
    assert (event["outcome"], event["reason_code"], event["kind"]) == ("success", "answer", "voice")
    assert int(event["remarks"]) == len(cues)
    assert 0.3 <= float(event["first_remark_seconds"]) < 2
    assert event["measurement"] == "wait_seconds" and float(event["value"]) >= 0.3
    assert not any(cue in str(endpoint.client.app.state.telemetry.events) for cue in REMARK_CUES)


def test_remarks_fill_the_wait_for_a_slow_tool_that_fails(endpoint, monkeypatch):
    running, fail = threading.Event(), threading.Event()

    async def capability(self, *args, **kwargs):
        running.set()
        await asyncio.to_thread(fail.wait, 20)
        raise TimeoutError("capability_timeout")

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    # Routing hands over to b-entry, which has the tool.
    endpoint.controls["wire_actions"] = [("handover_1", {}), (LOOKUP, {"inputs": {}})]
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-tool")
        wait_for(running.is_set)
        before = len(remarks(provider, "delegation-tool"))
        wait_for(lambda: len(remarks(provider, "delegation-tool")) >= before + 3)
        assert not answers(provider, "delegation-tool")
        fail.set()
        wait_for(lambda: answers(provider, "delegation-tool"))
        speak(endpoint, ANSWER)
        time.sleep(0.9)
        assert answers(provider, "delegation-tool") == commentary(provider, "delegation-tool")[-1:]
        assert hang_up(browser)["code"] == "stopped"


def test_the_callers_words_hold_back_a_remark_when_the_voice_clock_is_far_ahead(
    endpoint, monkeypatch
):
    # Issue 580: the clock of GPT-Live runs ahead in longer calls, and these words still count.
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 1.0)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.5)
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-ahead")
        for index in range(30):
            spoken_until = time.monotonic()
            caller_says(endpoint, f" And also this, {index}.", end_ms=60000 + 100 * index)
            time.sleep(0.05)
        assert not remarks(provider, "delegation-ahead")
        wait_for(lambda: remarks(provider, "delegation-ahead"))
        assert time.monotonic() - spoken_until >= wait_feedback.SPEAKING_SECONDS
        release_model(endpoint)
        wait_for(lambda: answers(provider, "delegation-ahead"))
        speak(endpoint, ANSWER)
        assert hang_up(browser)["code"] == "stopped"


def test_open_requests_share_one_rotation_of_the_remarks(endpoint, monkeypatch):
    from caller_runtime.services import wait_feedback
    from caller_runtime.services.wait_feedback import REMARK_CUES

    monkeypatch.setattr(wait_feedback, "REMARK_PAUSES_SECONDS", (30.0, 0.4, 30.0))
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-first")
        wait_for(lambda: remarks(provider, "delegation-first"))
        delegate(endpoint, "delegation-second")

        def said_cues():
            return [
                event["content"]
                for event in provider.sent
                if event["type"] == "session.commentary.append" and event["content"] in REMARK_CUES
            ]

        # The second request's own first remark, then the first request's second one.
        wait_for(lambda: len(said_cues()) >= 3)
        assert said_cues()[:3] == list(REMARK_CUES[:3])
        assert remarks(provider, "delegation-second")[0] == REMARK_CUES[1]
        release_model(endpoint)
        wait_for(lambda: answers(provider, "delegation-first"))
        speak(endpoint, ANSWER)
        assert hang_up(browser)["code"] == "stopped"
    # Each request reports only its own remarks.
    assert [event["remarks"] for event in wait_events(endpoint)] == [
        str(len(remarks(provider, name))) for name in ("delegation-first", "delegation-second")
    ]


def test_an_answer_right_after_a_remark_waits_until_the_remark_is_spoken(endpoint, monkeypatch):
    # On int an answer appended 0.34 s after a remark cue was never spoken (2026-12-03).
    from caller_runtime.services import wait_feedback

    monkeypatch.setattr(wait_feedback, "REMARK_PAUSES_SECONDS", (30.0,))
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-race")
        wait_for(lambda: remarks(provider, "delegation-race"))
        release_model(endpoint)
        # GPT-Live starts the remark only after the answer is ready; its words hold the answer.
        for index in range(6):
            time.sleep(0.05)
            speak(endpoint, f"Still checking, part {index}.")
        spoken_until = time.monotonic()
        assert not answers(provider, "delegation-race")
        wait_for(lambda: answers(provider, "delegation-race"))
        assert time.monotonic() - spoken_until >= wait_feedback.SPEAKING_SECONDS
        speak(endpoint, ANSWER)
        assert answers(provider, "delegation-race") == commentary(provider, "delegation-race")[-1:]
        assert hang_up(browser)["code"] == "stopped"
    [event] = wait_events(endpoint)
    assert (event["reason_code"], event["remarks"]) == ("answer", "1")


def test_an_answer_lost_to_the_caller_is_sent_again_once(endpoint, monkeypatch):
    # On int the caller spoke right after the answer was sent, and no word of it was spoken.
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 30.0)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.5)
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 1.0)
    endpoint.controls.update(stream_block=True)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, "delegation-lost")
        release_model(endpoint)
        wait_for(lambda: answers(provider, "delegation-lost"))
        for index in range(6):
            spoken_until = time.monotonic()
            caller_says(endpoint, f" Are you there, {index}?", end_ms=1000 + 100 * index)
            time.sleep(0.05)
        assert len(answers(provider, "delegation-lost")) == 1
        # It comes again only after the caller has finished.
        wait_for(lambda: len(answers(provider, "delegation-lost")) == 2)
        assert time.monotonic() - spoken_until >= wait_feedback.SPEAKING_SECONDS
        speak(endpoint, ANSWER)
        time.sleep(1.5)
        assert len(answers(provider, "delegation-lost")) == 2
        assert hang_up(browser)["code"] == "stopped"


def test_a_failed_request_ends_the_remarks_and_the_failure_line_is_spoken(endpoint, monkeypatch):
    from caller_runtime.services.conversation import WORK_FAILED_LINE, ConversationExecutor
    from caller_runtime.services.wait_feedback import REMARK_CUES

    async def failing(self, item, emit):
        await asyncio.sleep(1.2)
        raise PermissionError("model_unavailable")

    monkeypatch.setattr(ConversationExecutor, "_execute", failing)
    endpoint.controls["greeting"], endpoint.controls["greeting_block"] = "Unused", True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        delegate(endpoint, "delegation-failing")
        wait_for(lambda: answers(provider, "delegation-failing", WORK_FAILED_LINE))
        speak(endpoint, WORK_FAILED_LINE)
        time.sleep(0.9)
        spoken = commentary(provider, "delegation-failing")
        # The existing failure line comes last (FR-028); no remark follows it.
        assert answers(provider, "delegation-failing", WORK_FAILED_LINE) == spoken[-1:]
        assert spoken[:-1] and all(cue in REMARK_CUES for cue in spoken[:-1])
        release_model(endpoint)
        assert hang_up(browser)["code"] == "stopped"
    [event] = wait_events(endpoint)
    assert (event["outcome"], event["reason_code"]) == ("failure", "failed")
    assert int(event["remarks"]) == len(spoken) - 1


def test_the_question_to_a_silent_caller_comes_only_without_an_open_request(
    endpoint, admission_case, monkeypatch
):
    """Feature 584: the idle limit brings no question while remarks fill a wait."""
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.idle_question import QUESTION

    settings = RevisionSnapshot.conversation_settings
    monkeypatch.setattr(
        RevisionSnapshot,
        "conversation_settings",
        lambda self: settings(self) | {"idleTimeoutSeconds": 30},
    )
    clock = admission_case[3]
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        asked(endpoint, browser, provider, "delegation-wait")
        wait_for(lambda: remarks(provider, "delegation-wait"))
        # The question is due 3 s before the idle limit; the request's 30 s aren't over yet.
        limit = authority_slots(endpoint)[0].idle_expires_at
        clock.advance((limit - clock.utc_now()).total_seconds() - 2)
        before = len(remarks(provider, "delegation-wait"))
        wait_for(lambda: len(remarks(provider, "delegation-wait")) >= before + 3)
        assert not said(provider, QUESTION)
        release_model(endpoint)
        wait_for(lambda: answers(provider, "delegation-wait"))
        speak(endpoint, ANSWER)
        play(browser)
        wait_for(lambda: wait_events(endpoint))
        wait_for(lambda: not endpoint.runtime._sessions[browser.ready["sessionId"]].working)
        time.sleep(1)
        spoken = remarks(provider, "delegation-wait")
        assert not said(provider, QUESTION)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, QUESTION))
        time.sleep(0.9)
        assert len(said(provider, QUESTION)) == 1
        assert remarks(provider, "delegation-wait") == spoken
        assert hang_up(browser)["code"] == "stopped"


@pytest.mark.parametrize("words", ["late", "none"])
def test_a_question_that_waits_to_be_sent_gives_way_to_a_request(
    endpoint, admission_case, monkeypatch, words
):
    """GPT-Live's request can come before the caller's words, or without them."""
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services import conversation
    from caller_runtime.services.conversation import CLARIFY_LINE
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    waiting, go, decided = threading.Event(), threading.Event(), threading.Event()
    send = GptLiveSession._send

    async def slow(self, event, **options):
        if event.get("content") != QUESTION or decided.is_set():
            return await send(self, event, **options)
        waiting.set()
        await asyncio.to_thread(go.wait, 30)
        try:
            return await send(self, event, **options)
        finally:
            decided.set()

    monkeypatch.setattr(GptLiveSession, "_send", slow)
    monkeypatch.setattr(conversation, "QUESTION_SEND_SECONDS", 30)
    endpoint.controls["stream_block"] = True
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        endpoint.controls["prepare"] = False
        session = endpoint.runtime._sessions[browser.ready["sessionId"]]
        browser.capture()
        wait_for(lambda: forwarded(provider) == 1)
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(waiting.is_set)
        delegate(endpoint, "delegation-early")
        wait_for(lambda: session.working)
        go.set()
        wait_for(decided.is_set)
        assert not said(provider, QUESTION)
        if words == "late":
            caller_says(endpoint, "Synthetic caller request")
            wait_for(endpoint.entered.is_set)
            wait_for(lambda: len(remarks(provider, "delegation-early")) >= 2)
            release_model(endpoint)
        answer = ANSWER if words == "late" else CLARIFY_LINE
        wait_for(lambda: answers(provider, "delegation-early", answer))
        speak(endpoint, answer)
        play(browser)
        wait_for(lambda: not session.working)
        time.sleep(1)
        assert not said(provider, QUESTION)
        # The next silence gets a question of its own, not the goodbye.
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, QUESTION))
        assert authority_slots(endpoint)[0].phase == "active"
        assert hang_up(browser)["code"] == "stopped"


def test_a_server_side_end_cancels_the_remarks(endpoint, admission_case):
    from caller_runtime.services.session_end import FALLBACK_CANCELLED_GOODBYE

    clock = admission_case[3]
    endpoint.controls.update(goodbye=GOODBYE, stream_block=True)
    signed_in_until = clock.utc_now() + timedelta(seconds=40)
    with endpoint.connect() as socket:
        browser, provider = start(
            endpoint, socket, permit={"authExpiresAt": signed_in_until.isoformat()}
        )
        asked(endpoint, browser, provider, "delegation-closing")
        wait_for(lambda: remarks(provider, "delegation-closing"))
        # 25 s before the sign-in expires the service ends the call (`other`), within the
        # request's 30 s budget.
        lead = signed_in_until - timedelta(seconds=25)
        clock.advance((lead - clock.utc_now()).total_seconds() + 0.5)
        wait_for(lambda: said(provider, FALLBACK_CANCELLED_GOODBYE))
        assert authority_slots(endpoint)[0].closing.reason == "other"
        time.sleep(0.9)
        release_model(endpoint)
        speak(endpoint, "I could not finish that in this call. Goodbye!")
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "ended_by_server"), events
    sent = [
        (event["type"], event["delegation_id"], event["content"])
        for event in provider.sent
        if event["type"] == "session.commentary.append"
    ]
    goodbye = sent.index(("session.commentary.append", None, FALLBACK_CANCELLED_GOODBYE))
    # Every remark came before the goodbye, and the dropped answer was never spoken.
    assert [entry for entry in sent[goodbye:] if entry[1] == "delegation-closing"] == []
    assert not answers(provider, "delegation-closing")
    [event] = wait_events(endpoint)
    assert (event["outcome"], event["reason_code"]) == ("success", "closing")
    assert int(event["remarks"]) == len(remarks(provider, "delegation-closing")) >= 1
    [end] = end_events(endpoint)
    assert (end["reason_code"], end["cancelled_wait"]) == ("other", "true")
