"""A simulated caller that goes on without words waits, and its call goes on."""

import json

from tests.contract.test_caller_voice_endpoint import (
    READ,
    WORDS,
    connect,
    given,
    logged,
    opened,
    released,
    send,
    turn,
    until,
    wait_for,
)
from tests.contract.test_caller_voice_endpoint import asked as asked
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


def test_a_caller_that_goes_on_without_words_waits(endpoint, asked):
    requests, answer = asked
    answer["message"] = ""
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (provider,) = endpoint.provider_sockets
        turn(socket, ready)
        waits = until(socket, "turn")
        assert (waits["id"], waits["next"]) == ("turn-1", "wait")
        assert len(requests) == 1 and not given(provider)
        answer["message"] = WORDS
        turn(socket, ready, 2, heard=[])
        assert until(socket, "turn")["next"] == "go_on"
        wait_for(lambda: given(provider))
        assert given(provider) == [f"{READ}{WORDS}</say>"]
        # The caller said nothing before, so the model doesn't read empty words either.
        conversation = json.loads(requests[1]["input"])["conversation"]
        assert conversation == [{"speaker": "agent", "text": "Hello"}]
        send(socket, ready, 3, "stop")
        assert until(socket, "ended")["code"] == "stopped"
    released(endpoint)
    assert logged(endpoint) == ("success", "stopped")
