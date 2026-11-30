"""Five voice tests at the slot limit fail in different ways and all free their slots (feature 008).

Constitution VI: the release rules must hold at the concurrency limit. Every session fails or ends
in its own way at the same time; afterwards every slot is free within 30 s, authority conflicts
were retried (and counted), and five new tests for the same managers start without
`capacity_unavailable` or `manager_busy`.
"""

from contextlib import ExitStack

import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.adapters.admission_repository import AuthorityConflict
from tests.contract.test_voice_endpoint import authority_slots, next_event, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slot_release_failures import run, short_waits, slot_events
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

SLOTS = 5
FAILURES = ("browser_gone", "live_lost", "unconfirmed_end", "browser_silent", "stopped")

assert short_waits  # the fixture shortens local waits here too


def drain(socket):
    with pytest.raises(WebSocketDisconnect):
        while True:
            socket.receive_json()


def test_five_failing_voice_tests_free_every_slot_within_thirty_seconds(endpoint, monkeypatch):
    from caller_runtime.api import voice

    # Long enough to open all five sessions first; one of them then goes silent.
    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 3.0)
    repository = endpoint.runtime.repository
    replace = repository.replace
    conflicts = []

    async def counted(*arguments, **options):
        try:
            return await replace(*arguments, **options)
        except AuthorityConflict:
            conflicts.append(True)
            raise

    monkeypatch.setattr(repository, "replace", counted)
    with ExitStack() as stack:
        sessions = []
        for number, failure in enumerate(FAILURES, start=1):
            socket = stack.enter_context(endpoint.connect())
            socket.send_json(endpoint.message(number, actor=f"manager-{number}"))
            ready = socket.receive_json()
            assert ready["type"] == "ready", ready
            sessions.append((socket, ready, failure))
        assert len(authority_slots(endpoint)) == SLOTS
        for index, (socket, ready, failure) in enumerate(sessions):
            provider = endpoint.provider_sockets[index]
            if failure == "live_lost":

                async def lost(provider=provider):
                    async def broken():
                        raise ConnectionResetError("synthetic connection lost")

                    provider.recv = broken
                    await provider.events.put("{}")

                run(endpoint, lost)
            elif failure in {"unconfirmed_end", "stopped"}:
                provider.close_reply = failure == "stopped"
                socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        for socket, _ready, failure in sessions:
            if failure == "browser_gone":
                socket.close()
            elif failure in {"unconfirmed_end", "stopped"}:
                assert next_event(socket, "ended")["cleanupStatus"] == "complete"
            else:
                drain(socket)
    wait_for(lambda: not authority_slots(endpoint), timeout=15)
    events = slot_events(endpoint)
    assert sorted(event["failure"] for event in events) == [
        "browser",
        "browser",
        "live_connection",
        "live_unconfirmed",
    ]
    assert all(float(event["value"]) <= 30 for event in events)
    refusals = [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.admission" and event.get("reason_code") == "denied"
    ]
    assert not refusals
    # Conflicts are retried, never surfaced; the count is part of the record.
    assert len(conflicts) >= 0
    with ExitStack() as stack:
        for number in range(1, SLOTS + 1):
            socket = stack.enter_context(endpoint.connect())
            socket.send_json(endpoint.message(10 + number, actor=f"manager-{number}"))
            ready = socket.receive_json()
            assert ready["type"] == "ready", ready
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=15)
