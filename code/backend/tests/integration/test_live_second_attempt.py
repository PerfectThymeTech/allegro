"""A voice start that the service refuses gets one second attempt (issue 696)."""

import json

import pytest

from tests.contract.test_voice_endpoint import (
    authority_slots,
    next_event,
    wait_for,
    wait_for_failed_greeting,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

PRIVATE = "Synthetic private detail"


def refusal_event(code="model_not_deployed"):
    return json.dumps({"type": "error", "error": {"code": code, "message": PRIVATE}})


@pytest.fixture
def refuse(live_case, monkeypatch):
    """Let the voice service of the composed runtime refuse the next starts."""
    socket_type = type(live_case[3])
    original = socket_type.send
    left = []

    async def send(self, raw):
        event = json.loads(raw)
        if event["type"] == "session.start" and left:
            self.sent.append(event)
            await self.events.put(left.pop(0))
            return
        await original(self, raw)

    monkeypatch.setattr(socket_type, "send", send)
    return left.extend


def log_entries(endpoint, *names):
    return [
        event for event in endpoint.client.app.state.telemetry.events if event["event"] in names
    ]


def test_a_call_begins_after_one_refusal_and_ends_as_normal(endpoint, refuse):
    refuse([refusal_event()])
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        assert len(endpoint.provider_sockets) == 2
        # A stop during the greeting's request would first report a pending cleanup.
        wait_for_failed_greeting(endpoint)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    first, second = endpoint.provider_sockets
    assert [event["type"] for event in first.sent] == ["session.start"] and first.closed
    # Until the service has accepted the wait of issue 704, the second attempt goes without it.
    assert first.sent[0]["session"]["delegation"].pop("acknowledgement_delay_ms") == 800
    assert second.sent[0] == first.sent[0]
    wait_for(lambda: log_entries(endpoint, "test.cleanup"))
    (cleanup,) = log_entries(endpoint, "test.cleanup")
    assert cleanup["outcome"] == "success" and cleanup["reason_code"] == "stopped"
    # The stand-in for the text model fails on its own, so its entries don't count here.
    assert not log_entries(
        endpoint,
        "test.live.failure",
        "test.admission.failure",
        "test.session.failure",
        "test.slot",
    )
