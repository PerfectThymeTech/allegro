"""A silent caller is asked whether they are still there before the goodbye (feature 584)."""

import pytest

from tests.contract.test_voice_endpoint import authority_slots, general_commentary, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import (
    GOODBYE,
    end_events,
    outcome,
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

pytestmark = pytest.mark.usefixtures("answers_are_spoken")


def test_a_silent_caller_is_asked_before_the_goodbye(endpoint, admission_case):
    clock = admission_case[3]
    endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        to_idle_limit(endpoint, clock)
        wait_for(lambda: general_commentary(provider))
        [question] = [event["content"] for event in general_commentary(provider)]
        assert "still there" in question, f"no question, but: {question}"
        assert authority_slots(endpoint)[0].phase == "active"
        assert "goodbye_requests" not in endpoint.controls
        to_idle_limit(endpoint, clock)
        wait_for(lambda: said(provider, GOODBYE))
        assert len(general_commentary(provider)) == 2
        speak(endpoint, GOODBYE)
        events = browser.until_ended()
        assert (events[-1]["type"], events[-1]["code"]) == ("ended", "inactivity"), events
    [end] = end_events(endpoint)
    assert outcome(end) == ("success", "inactivity", "delivered", "false")
