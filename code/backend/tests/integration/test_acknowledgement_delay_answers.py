"""What a voice start does with each answer to its wait before "let me check" (issue 704)."""

import json

import pytest

from tests.contract.test_voice_endpoint import (
    authority_slots,
    next_event,
    wait_for,
    wait_for_failed_greeting,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import live_started
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_live_second_attempt_limits import short_pause as short_pause
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

DELAY = "acknowledgement_delay_ms"
PRIVATE = "Synthetic private detail"


def refused(**detail):
    """The service refuses a start; each keyword is a field of its error."""
    raw = json.dumps({"type": "error", "error": {"message": PRIVATE} | detail})
    return lambda start: raw


def begun(**delegation):
    """The service begins the session and reports this delegation instead of the one asked for."""

    def answer(start):
        event = json.loads(live_started(start, "sess-case-fixture"))
        event["session"]["delegation"] = {"type": "client"} | delegation
        return json.dumps(event)

    return answer


NAMED = refused(type="invalid_request_error", param=f"session.delegation.{DELAY}")
UNNAMED = refused(type="invalid_request_error", code="invalid_value")


@pytest.fixture
def answers(live_case, monkeypatch):
    """Script how the voice service answers the next starts; then it confirms what is asked for."""
    socket_type = type(live_case[3])
    send, recv = socket_type.send, socket_type.recv
    left = []

    async def scripted_send(self, raw):
        event = json.loads(raw)
        if event["type"] == "session.start" and left:
            self.start = event
            self.sent.append(event)
            await self.events.put(left.pop(0)(event))
        else:
            await send(self, raw)

    async def scripted_recv(self):
        event = await recv(self)
        if isinstance(event, Exception):
            raise event
        return event

    monkeypatch.setattr(socket_type, "send", scripted_send)
    monkeypatch.setattr(socket_type, "recv", scripted_recv)
    return lambda *scripts: left.extend(scripts)


def asked(sockets):
    """The wait that each attempt asked for."""
    return [socket.sent[0]["session"]["delegation"].get(DELAY) for socket in sockets]


def call(endpoint, number):
    """One call that begins and ends as normal; return what each of its attempts asked for."""
    before = len(endpoint.provider_sockets)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(number))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        wait_for_failed_greeting(endpoint, sessions=number)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    return asked(endpoint.provider_sockets[before:])


@pytest.mark.parametrize(
    "answer,attempts,next_call",
    [
        (begun(**{DELAY: 800}), [800], [800]),
        (begun(), [800], [800]),
        (begun(**{DELAY: 0}), [800], [800]),
        (NAMED, [800, None], [None]),
        (UNNAMED, [800, None], [None]),
    ],
    ids=["confirmed", "left-out", "another-time", "refused-by-name", "refused-without-a-name"],
)
def test_a_call_begins_whatever_the_service_answers(
    endpoint, answers, short_pause, answer, attempts, next_call
):
    answers(answer)
    assert call(endpoint, 1) == attempts
    assert call(endpoint, 2) == next_call
