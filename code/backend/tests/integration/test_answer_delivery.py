"""The caller hears the answer, and nothing about waiting follows it (feature 542).

The cases run the composed runtime with the scripted GPT-Live double, which says only what a
test lets it say. The times are shortened: no word within 0.6 s means that GPT-Live stays silent,
and 0.2 s without a word means that nobody is speaking.
"""

import time

import pytest

from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import release_model, wait_for
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import caller_says, speak, start
from tests.integration.test_voice_wait_feedback import (
    ANSWER,
    answers,
    asked,
    delegate,
    hang_up,
)
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

REQUEST = "delegation-delivery"
GIVEN = f"[Result given to the voice assistant] {ANSWER}"
LOST = f"[Not delivered] {ANSWER}"


@pytest.fixture(autouse=True)
def quick_delivery(monkeypatch):
    from caller_runtime.services import conversation, wait_feedback

    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 30.0)
    monkeypatch.setattr(wait_feedback, "SPEAKING_SECONDS", 0.2)
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 0.6)
    monkeypatch.setattr(conversation, "CLOSE_SECONDS", conversation.RELEASE_RESERVE_SECONDS + 0.5)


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
            if entry["content"].startswith(("[Result given", "[Not delivered]"))
        ]

    return read


def test_an_answer_that_nobody_speaks_is_sent_twice_and_recorded_as_not_delivered(
    endpoint, results
):
    endpoint.controls.update(clarity=True, stream_block=True)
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
    endpoint.controls.update(clarity=True, stream_block=True)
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


@pytest.mark.parametrize("late_words", [False, True])
def test_an_answer_that_is_spoken_is_sent_once(endpoint, results, late_words):
    endpoint.controls.update(clarity=True, stream_block=True)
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
