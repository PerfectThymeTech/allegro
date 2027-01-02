"""A caller who asks for a moment gets 60 seconds, also when the voice stays quiet (feature 713).

The cases run the call of `test_voice_session_end.py` with the idle limit of 30 seconds that `int`
has. They wait until the runtime has heard the words or looked at the silence, never for a time.
"""

from datetime import timedelta

import pytest

from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import general_commentary, provider_event, wait_for
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import (
    GOODBYE,
    authority_slots,
    forwarded,
    idle_questions,
    renewed_now,
    said,
    settle,
    speak,
    start,
    to_idle_limit,
)
from tests.integration.test_voice_session_end import short_close as short_close
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken", "idle_limit_of_int", "stored_at_once")


@pytest.fixture
def idle_limit_of_int(monkeypatch):
    from caller_runtime.domain.configuration import RevisionSnapshot

    settings = RevisionSnapshot.conversation_settings
    monkeypatch.setattr(
        RevisionSnapshot,
        "conversation_settings",
        lambda self: settings(self) | {"idleTimeoutSeconds": 30},
    )


@pytest.fixture
def stored_at_once(monkeypatch):
    """These calls read the idle clock from the store, which otherwise gets it every two seconds."""
    monkeypatch.setattr("caller_runtime.services.admission.IDLE_WRITE_SECONDS", 0)


@pytest.fixture
def looked(monkeypatch, admission_case):
    """Wait until the runtime has decided about the silence at the clock's present time."""
    from caller_runtime.services.idle_question import IdleQuestion

    clock = admission_case[3]
    looks = []
    look = IdleQuestion.look

    def recording(self, now, *, listening, reached):
        step = look(self, now, listening=listening, reached=reached)
        if listening:
            looks.append(now)
        return step

    monkeypatch.setattr(IdleQuestion, "look", recording)

    def wait():
        looks.clear()
        # The second look begins only after the first one's decision was carried out.
        wait_for(lambda: looks.count(clock.utc_now()) >= 2)

    return wait


def words(endpoint, clock, browser, provider, speaker, text, *, start_ms):
    """One of the two speaks, and the runtime has heard it."""
    clock.advance(1)
    if speaker == "input":
        frames = forwarded(provider)
        browser.capture()
        wait_for(lambda: forwarded(provider) == frames + 1)
    provider_event(
        endpoint,
        {
            "type": f"session.{speaker}_transcript.delta",
            "delta": text,
            "start_ms": start_ms,
            "end_ms": start_ms + 500,
            "event_id": f"event_words_{start_ms}",
        },
    )
    while True:
        event = browser.socket.receive_json()
        assert event["type"] not in {"ended", "error"}, event
        if event["type"] == "transcript.delta" and event["fragment"] == text:
            break
    if speaker == "output":
        # The idle limit starts again when Allegro has finished.
        wait_for(lambda: renewed_now(endpoint, clock))


@pytest.mark.parametrize(
    ("request_words", "answer"),
    [
        ("One moment, I have to look for it.", None),
        ("Einen Moment, ich muss nachsehen.", None),
        ("One moment.", "Of course."),
    ],
)
def test_a_caller_who_asks_for_a_moment_gets_60_seconds(
    endpoint, admission_case, looked, request_words, answer
):
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        assert authority_slots(endpoint)[0].idle_seconds == 30
        settle(endpoint)
        words(endpoint, clock, browser, provider, "input", request_words, start_ms=1000)
        if answer:
            words(endpoint, clock, browser, provider, "output", answer, start_ms=2000)
        looked()
        quiet = clock.utc_now()
        # The idle limit passes twice, and the call only stays open.
        for _limit in range(2):
            to_idle_limit(endpoint, clock)
            wait_for(lambda: renewed_now(endpoint, clock))
        assert clock.utc_now() - quiet > timedelta(seconds=50)
        clock.advance((quiet - clock.utc_now()).total_seconds() + 59.5)
        looked()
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


def test_a_new_turn_gets_the_normal_limit(endpoint, admission_case, looked):
    from caller_runtime.services.idle_question import QUESTION

    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        words(endpoint, clock, browser, provider, "input", "One moment.", start_ms=1000)
        words(endpoint, clock, browser, provider, "output", "Of course.", start_ms=2000)
        words(endpoint, clock, browser, provider, "input", "It's order twelve.", start_ms=8000)
        looked()
        quiet = clock.utc_now()
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, QUESTION))
        assert clock.utc_now() - quiet <= timedelta(seconds=30)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))
        speak(endpoint, GOODBYE)
        assert browser.until_ended()[-1]["code"] == "inactivity"
    [event] = idle_questions(endpoint)
    assert (event["outcome"], event["reason_code"], event["moment"]) == (
        "success",
        "asked",
        "false",
    )
