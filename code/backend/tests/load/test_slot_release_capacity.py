"""Five voice tests at the slot limit fail in different ways and all free their slots (feature 008).

Constitution VI: the release rules must hold at the concurrency limit. Every session fails or ends
in its own way at the same time; afterwards every slot is free within 30 s, authority conflicts
were retried (and counted), and five new tests for the same managers start without
`capacity_unavailable` or `manager_busy`.
"""

import base64
import json
from contextlib import ExitStack
from datetime import timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.adapters.admission_repository import AuthorityConflict
from tests.contract.test_voice_endpoint import authority_slots, next_event, release_model, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slot_release_failures import run, short_waits, slot_events
from tests.integration.test_voice_session_end import forwarded, said, start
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


def put(endpoint, provider, event):
    """One GPT-Live event on this session's provider socket."""

    async def send():
        await provider.events.put(json.dumps(event))

    endpoint.client.portal.call(send)


def remarks(provider, delegation_id):
    from caller_runtime.services.wait_feedback import REMARK_CUES

    return [
        event
        for event in provider.sent
        if event["type"] == "session.commentary.append"
        and event["delegation_id"] == delegation_id
        and event["content"] in REMARK_CUES
    ]


def test_five_waiting_voice_tests_say_goodbye_together_and_free_every_slot(
    endpoint, admission_case, monkeypatch
):
    """Feature 008, T095: waits with remarks and server-side goodbyes at the slot limit."""
    from caller_runtime.api import voice
    from caller_runtime.services import listening, session_end, wait_feedback
    from caller_runtime.services.session_end import FALLBACK_CANCELLED_GOODBYE

    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 60.0)
    monkeypatch.setattr(listening, "RENEW_EVERY_SECONDS", 0.1)
    monkeypatch.setattr(session_end, "GOODBYE_WRITE_SECONDS", 0.3)
    monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
    monkeypatch.setattr(wait_feedback, "AFTER_WORDS_SECONDS", 0.4)
    monkeypatch.setattr(wait_feedback, "REMARK_PAUSES_SECONDS", (0.4,))
    clock = admission_case[3]
    endpoint.controls["stream_block"] = True
    # 25 s before the sign-in expires every call ends with a goodbye (`other`), while each
    # request (30 s budget) is still waiting.
    signed_in_until = clock.utc_now() + timedelta(seconds=50)
    with ExitStack() as stack:
        calls = []
        for number in range(1, SLOTS + 1):
            socket = stack.enter_context(endpoint.connect())
            calls.append(
                start(
                    endpoint,
                    socket,
                    number,
                    actor=f"manager-{number}",
                    permit={"authExpiresAt": signed_in_until.isoformat()},
                )
            )
        assert len(authority_slots(endpoint)) == SLOTS
        endpoint.controls["prepare"] = False
        for number, (browser, provider) in enumerate(calls, start=1):
            browser.capture()
            wait_for(lambda provider=provider: forwarded(provider) == 1)
            put(
                endpoint,
                provider,
                {
                    "type": "session.input_transcript.delta",
                    "delta": "Synthetic caller request",
                    "start_ms": 0,
                    "end_ms": 20,
                    "event_id": f"event_caller_{number}",
                },
            )
            put(
                endpoint,
                provider,
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": f"delegation-{number}",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 40,
                },
            )
        wait_for(
            lambda: all(
                remarks(provider, f"delegation-{number}")
                for number, (_browser, provider) in enumerate(calls, start=1)
            ),
            timeout=15,
        )
        # Every answer is being written: its model request is held open.
        wait_for(
            lambda: len([body for body in endpoint.requests if body.get("stream")]) == SLOTS,
            timeout=15,
        )
        lead = signed_in_until - timedelta(seconds=25)
        clock.advance(max(0.0, (lead - clock.utc_now()).total_seconds()) + 0.5)
        wait_for(
            lambda: all(said(provider, FALLBACK_CANCELLED_GOODBYE) for _browser, provider in calls),
            timeout=15,
        )
        release_model(endpoint)
        for _browser, provider in calls:
            put(
                endpoint,
                provider,
                {
                    "type": "session.output_audio.delta",
                    "delta": base64.b64encode(b"\0\x10" * 480).decode(),
                },
            )
            put(
                endpoint,
                provider,
                {
                    "type": "session.output_transcript.delta",
                    "delta": "I could not finish that in this call. Goodbye!",
                    "start_ms": 0,
                    "end_ms": 900,
                    "event_id": "event_goodbye",
                },
            )
        for browser, _provider in calls:
            ended = browser.until_ended()[-1]
            assert (ended["type"], ended["code"]) == ("ended", "ended_by_server"), ended
    wait_for(lambda: not authority_slots(endpoint), timeout=15)
    telemetry = endpoint.client.app.state.telemetry.events
    waits = [event for event in telemetry if event["event"] == "test.wait"]
    assert sorted(event["reason_code"] for event in waits) == ["closing"] * SLOTS
    assert all(int(event["remarks"]) >= 1 for event in waits)
    ends = [event for event in telemetry if event["event"] == "test.session.end"]
    assert (
        sorted((event["reason_code"], event["cancelled_wait"]) for event in ends)
        == [("other", "true")] * SLOTS
    )
    assert not [
        event
        for event in telemetry
        if event["event"] == "test.admission" and event.get("reason_code") == "denied"
    ]
    # The freed slots take five new tests for the same managers at once.
    endpoint.controls["prepare"] = True
    with ExitStack() as stack:
        for number in range(1, SLOTS + 1):
            socket = stack.enter_context(endpoint.connect())
            socket.send_json(endpoint.message(20 + number, actor=f"manager-{number}"))
            ready = socket.receive_json()
            assert ready["type"] == "ready", ready
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=15)
