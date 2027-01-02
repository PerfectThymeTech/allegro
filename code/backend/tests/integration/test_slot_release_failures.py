"""A failed test never blocks the next one (feature 008, US1, SC-001, SC-002).

Each case injects one kind of failure into a voice or text test on the composed runtime with
controlled doubles, then checks that the slot is gone within 30 s of the failure, that the release
was recorded as a closed `test.slot` event, and that the same manager can start again without
`manager_busy`. Local waits are shortened (GPT-Live close confirmation, browser silence, close
budget); the 20 s sweep rules run on the fake clock.
"""

import asyncio
import json
import time

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.contract.test_voice_endpoint import authority_slots, next_event, refusal, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

RELEASE_LIMIT_SECONDS = 30


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    from caller_runtime.adapters import gpt_live
    from caller_runtime.api import voice
    from caller_runtime.services import conversation

    monkeypatch.setattr(gpt_live, "CLOSE_CONFIRM_SECONDS", 0.2)
    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 0.5)
    monkeypatch.setattr(conversation, "CLOSE_SECONDS", conversation.RELEASE_RESERVE_SECONDS + 0.5)


def slot_events(endpoint):
    return [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.slot"
    ]


def released(endpoint, *, failure, by="close", unconfirmed=None):
    """Wait until the authority holds no slot; return the one matching `test.slot` event."""
    try:
        wait_for(lambda: not authority_slots(endpoint), timeout=RELEASE_LIMIT_SECONDS)
    except AssertionError:
        names = [
            (event["event"], event.get("reason_code"), event.get("error_code"))
            for event in endpoint.client.app.state.telemetry.events
            if event["event"].startswith("test.")
        ]
        raise AssertionError(("slot_not_released", names, authority_slots(endpoint))) from None
    wait_for(lambda: slot_events(endpoint), timeout=5)
    events = slot_events(endpoint)
    assert len(events) == 1, events
    event = events[0]
    assert (event["reason_code"], event["failure"], event["by"]) == ("released", failure, by)
    assert event["measurement"] == "slot_release_seconds"
    assert float(event["value"]) <= RELEASE_LIMIT_SECONDS
    if unconfirmed is not None:
        assert event["unconfirmed"] == ("true" if unconfirmed else "false")
    return event


def starts_again(endpoint, number, actor):
    """The same manager is admitted again: never `manager_busy` after the release."""
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(number, actor=actor))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)


def run(endpoint, operation):
    return endpoint.client.portal.call(operation)


def test_a_failed_voice_start_releases_its_slot(endpoint, live_case, monkeypatch):
    socket_type = type(live_case[3])
    original = socket_type.send

    async def refusing(self, raw):
        event = json.loads(raw)
        if event["type"] == "session.start":
            self.sent.append(event)
            self.start = event
            await self.events.put(
                json.dumps({"type": "error", "error": {"code": "invalid_value", "message": "x"}})
            )
            return
        await original(self, raw)

    monkeypatch.setattr(socket_type, "send", refusing)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-start"))
        errors, _code = refusal(socket)
    assert errors and errors[0]["type"] == "error"
    released(endpoint, failure="live_start", unconfirmed=True)
    monkeypatch.setattr(socket_type, "send", original)
    starts_again(endpoint, 2, "manager-start")


def test_a_lost_live_connection_releases_its_slot_as_unconfirmed(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-live"))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        provider = endpoint.provider_sockets[0]

        async def lost():
            async def broken():
                raise ConnectionResetError("synthetic connection lost")

            provider.recv = broken
            # Wakes the pending read; the connection then fails for every later read.
            await provider.events.put("{}")

        run(endpoint, lost)
        errors, _code = refusal(socket)
    assert errors
    released(endpoint, failure="live_connection", unconfirmed=True)
    # The GPT-Live socket is closed even though the session had failed.
    assert endpoint.provider_sockets[0].closed == 1
    starts_again(endpoint, 2, "manager-live")


def test_a_lost_live_connection_is_named_even_when_the_watcher_sees_the_fence_first(
    endpoint, monkeypatch
):
    """Convergence T116: the authority watcher can see the local fence that a GPT-Live failure
    sets before the voice relay re-raises the failure; the release still names the live loss."""
    import threading

    from caller_runtime.services import admission, conversation_policy

    watcher_done = threading.Event()
    watch = admission.TestAdmissionService.watch
    fail = conversation_policy.SpeechSegments._fail

    async def watched(self, *arguments, **options):
        try:
            return await watch(self, *arguments, **options)
        finally:
            watcher_done.set()

    async def failed_after_the_watcher(self):
        await fail(self)
        for _ in range(500):
            if watcher_done.is_set():
                return
            await asyncio.sleep(0.01)

    monkeypatch.setattr(admission.TestAdmissionService, "watch", watched)
    monkeypatch.setattr(conversation_policy.SpeechSegments, "_fail", failed_after_the_watcher)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-race"))
        assert socket.receive_json()["type"] == "ready"
        provider = endpoint.provider_sockets[0]

        async def lost():
            async def broken():
                raise ConnectionResetError("synthetic connection lost")

            provider.recv = broken
            await provider.events.put("{}")

        run(endpoint, lost)
        errors, _code = refusal(socket)
    assert errors
    assert watcher_done.is_set()
    released(endpoint, failure="live_connection", unconfirmed=True)


def test_an_end_that_gpt_live_never_confirms_is_released_as_unconfirmed(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-close"))
        ready = socket.receive_json()
        endpoint.provider_sockets[0].close_reply = False
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        ended = next_event(socket, "ended")
    assert ended["cleanupStatus"] == "complete"
    released(endpoint, failure="live_unconfirmed", unconfirmed=True)
    cleanup = [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.cleanup" and event.get("reason_code") == "unconfirmed"
    ]
    assert [event["unconfirmed"] for event in cleanup] == ["live"]
    starts_again(endpoint, 2, "manager-close")


def test_a_store_outage_ends_the_test_and_the_sweep_releases_its_slot_afterwards(
    endpoint, admission_case, monkeypatch
):
    from caller_runtime.api import voice

    service, repository, _container, clock, permit, cache = admission_case
    # The authority watcher reads once a second; the browser stays present meanwhile.
    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 10.0)
    container = endpoint.repository._container
    read, write = container.read_item, container.replace_item
    # Longer than the close's budget, so the close cannot fence or release the slot.
    outage = [0.0]

    async def unavailable(**options):
        if time.monotonic() < outage[0]:
            raise RuntimeError("synthetic store outage")
        return await read(**options)

    async def unwritable(*arguments, **options):
        if time.monotonic() < outage[0]:
            raise RuntimeError("synthetic store outage")
        return await write(*arguments, **options)

    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-store"))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        outage[0] = time.monotonic() + 9.0
        monkeypatch.setattr(container, "read_item", unavailable)
        monkeypatch.setattr(container, "replace_item", unwritable)
        errors, _code = refusal(socket)
    assert errors[0]["code"] == "upstream_unavailable"
    wait_for(lambda: time.monotonic() >= outage[0], timeout=10)
    held = authority_slots(endpoint)
    assert len(held) == 1 and not held[0].terminal_fence
    # The session ended locally; 20 s later the sweep fences and releases its slot.
    clock.advance(20)
    run(endpoint, endpoint.runtime.sweep_slots)
    event = slot_events(endpoint)
    assert event and event[0]["failure"] in {"state_store", "live_connection"}
    released(endpoint, failure=event[0]["failure"], by="sweep_fenced")
    starts_again(endpoint, 2, "manager-store")


def test_a_browser_that_disconnects_releases_its_slot(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-gone"))
        assert socket.receive_json()["type"] == "ready"
    released(endpoint, failure="browser")
    starts_again(endpoint, 2, "manager-gone")


def test_a_browser_that_goes_silent_for_the_limit_ends_the_test(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-silent"))
        assert socket.receive_json()["type"] == "ready"
        started = time.monotonic()
        with pytest.raises(WebSocketDisconnect):
            while True:
                socket.receive_json()
        # Ended by the silence limit, not by the browser.
        assert time.monotonic() - started >= 0.4
    released(endpoint, failure="browser")
    starts_again(endpoint, 2, "manager-silent")


def test_a_browser_that_keeps_pinging_is_never_ended_for_silence(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-pinging"))
        ready = socket.receive_json()
        deadline = time.monotonic() + 1.5
        sequence = 0
        while time.monotonic() < deadline:
            sequence += 1
            socket.send_json(
                {
                    "type": "ping",
                    "sequence": sequence,
                    "sessionId": ready["sessionId"],
                    "nonce": f"alive-{sequence}",
                }
            )
            assert next_event(socket, "pong")["nonce"] == f"alive-{sequence}"
            time.sleep(0.2)
        socket.send_json(
            {"type": "stop", "sequence": sequence + 1, "sessionId": ready["sessionId"]}
        )
        assert next_event(socket, "ended")["code"] == "stopped"
    assert not slot_events(endpoint)


def test_slots_of_an_owner_gone_after_a_restart_are_released_by_the_sweep(endpoint, admission_case):
    service, repository, container, clock, permit, cache = admission_case

    async def orphan():
        # Another replica reserved it, then stopped writing heartbeats.
        return await service.reserve(permit(30, actor="manager-restart", mode="speech"))

    slot = asyncio.run(orphan())
    assert [entry.session_id for entry in authority_slots(endpoint)] == [slot.session_id]
    run(endpoint, endpoint.runtime.sweep_slots)
    assert authority_slots(endpoint)
    clock.advance(20)
    run(endpoint, endpoint.runtime.sweep_slots)
    event = released(endpoint, failure="restart", by="sweep_owner", unconfirmed=False)
    assert float(event["value"]) == 20.0
    starts_again(endpoint, 31, "manager-restart")


def test_a_failure_during_cleanup_is_released_by_the_sweep(endpoint, admission_case, monkeypatch):
    service, repository, container, clock, permit, cache = admission_case
    admission = endpoint.runtime.admission

    async def failing_release(*arguments, **options):
        return False

    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-cleanup"))
        ready = socket.receive_json()
        monkeypatch.setattr(admission, "release", failing_release)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["cleanupStatus"] == "pending"
    held = authority_slots(endpoint)
    assert len(held) == 1 and held[0].terminal_fence
    monkeypatch.undo()
    clock.advance(20)
    run(endpoint, endpoint.runtime.sweep_slots)
    released(endpoint, failure="cleanup", by="sweep_fenced")
    starts_again(endpoint, 2, "manager-cleanup")


def test_a_failed_text_model_call_releases_its_slot_within_the_close_budget(
    endpoint, admission_case, monkeypatch
):
    service, repository, container, clock, permit, cache = admission_case
    endpoint.controls["stream_status"] = 503
    messages = []

    async def emit(event):
        messages.append(event)

    async def turn():
        from caller_runtime.services import conversation

        controller = await endpoint.runtime.start(
            permit(40, actor="manager-text", mode="text"), emit=emit
        )
        await controller.submit_text("text-failed", "Synthetic private question")
        await controller.process_next(emit=emit)
        await controller.close(failure="model")
        if conversation._LATE_CLEANUPS:
            await asyncio.gather(*tuple(conversation._LATE_CLEANUPS))

    run(endpoint, turn)
    assert any(message.get("code") == "work_unavailable" for message in messages)
    released(endpoint, failure="model", unconfirmed=True)
    endpoint.controls["stream_status"] = None

    async def again():
        controller = await endpoint.runtime.start(
            permit(41, actor="manager-text", mode="text"), emit=emit
        )
        assert await controller.close()

    run(endpoint, again)
