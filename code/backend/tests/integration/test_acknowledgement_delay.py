"""A voice start asks GPT-Live to wait before its own "let me check" (issue 704)."""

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


def test_a_voice_start_asks_for_the_wait(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        (provider,) = endpoint.provider_sockets
        assert provider.sent[0]["session"]["delegation"] == {
            "type": "client",
            "acknowledgement_delay_ms": 800,
        }
        # A stop during the greeting's request would first report a pending cleanup.
        wait_for_failed_greeting(endpoint)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
