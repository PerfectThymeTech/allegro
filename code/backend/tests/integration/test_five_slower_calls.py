"""Five calls at once hold, and their sound is on time, when the store is slower (issue 762)."""

import json
import struct
import time
from concurrent.futures import ThreadPoolExecutor

from tests.contract import test_caller_voice_endpoint as caller_voice
from tests.contract.test_voice_endpoint import authority_slots, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slow_state_read import SOUND, disturbed, piece, voice_call
from tests.integration.test_slow_state_read import patient_clients as patient_clients
from tests.integration.test_slower_database import slowed
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

CALLS, SECONDS, PIECE_SECONDS = 5, 30, 0.02


def put(endpoint, provider, event):
    endpoint.client.portal.call(provider.events.put, json.dumps(event))


def hold(endpoint, provider, socket, ready, start):
    """Speak and listen without a pause, and return how late each piece of sound came in and out.

    Each piece is due at a fixed time, so a delay also counts for the pieces that wait behind it.
    """
    pieces, arrived, late_out = round(SECONDS / PIECE_SECONDS), [], []
    send = provider.send

    async def stamped(raw):
        await send(raw)
        if json.loads(raw)["type"] == "session.input_audio.append":
            arrived.append(time.monotonic())

    provider.send = stamped
    due = [start + number * PIECE_SECONDS for number in range(pieces)]
    earliest = start
    for number, moment in enumerate(due, 1):
        # After a stall, a call may catch up with 0.2 seconds of sound at once; 0.25 would end it.
        earliest = max(earliest, time.monotonic() - 0.2)
        time.sleep(max(0, max(moment, earliest) - time.monotonic()))
        earliest += PIECE_SECONDS
        header = struct.pack(">BII", 1, ready["generation"], number)
        socket.send_bytes(header + b"\x05\0" * 480)
        put(endpoint, provider, SOUND)
        if number % 25 == 0:
            spoken = {"delta": "Synthetic words", "event_id": f"event_words_{number}"}
            times = {"start_ms": number * 20 - 400, "end_ms": number * 20}
            put(endpoint, provider, {"type": "session.input_transcript.delta"} | spoken | times)
        piece(socket)
        late_out.append(time.monotonic() - moment)
        played = {"audioSequence": number, "generation": ready["generation"]}
        caller_voice.send(socket, ready, number, "audio.played", **played)
    wait_for(lambda: len(arrived) >= pieces)
    return [came - moment for came, moment in zip(arrived, due, strict=True)], late_out


def test_five_calls_hold_with_a_slower_store(endpoint, monkeypatch):
    disturbed(endpoint, monkeypatch)
    calls = [voice_call(endpoint, "voice", number) for number in range(1, CALLS + 1)]
    try:
        slowed(endpoint.runtime.admission.repository._container)
        start = time.monotonic() + 0.1
        with ThreadPoolExecutor(CALLS) as callers:
            # A call that ends early raises here.
            held = list(
                callers.map(
                    lambda provider, call: hold(endpoint, provider, *call, start),
                    endpoint.provider_sockets,
                    calls,
                )
            )
        for direction, late in zip(("in", "out"), zip(*held, strict=True), strict=True):
            late = sorted(sum(late, []))
            half, most, nearly_all = (late[int(len(late) * part)] for part in (0.5, 0.9, 0.99))
            print(
                f"{direction}: {half * 1000:.0f} / {most * 1000:.0f} / {nearly_all * 1000:.0f} ms"
            )
            assert nearly_all <= 1, f"sound {direction} came late"
        assert len(authority_slots(endpoint)) == CALLS
    finally:
        for socket, _ready in calls:
            socket.__exit__(None, None, None)
    wait_for(lambda: not authority_slots(endpoint), timeout=20)
