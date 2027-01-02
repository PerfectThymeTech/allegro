"""Contract of `WS /v1/evaluation/caller-voice`: the voice of a simulated caller.

The composed runtime runs against the doubles of the voice endpoint's tests.
"""

import asyncio
import base64
import hashlib
import itertools
import json
import logging
import struct
import threading
import time
from unittest.mock import AsyncMock

import httpx2
import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.api import caller_voice
from caller_runtime.api.connection import SIMULATED_CALLERS
from caller_runtime.services import judging
from tests.contract.test_permit_vector import CONTRACT, PERMITS
from tests.contract.test_recording_media import window
from tests.contract.test_text_endpoint import SUMMARY, recorded
from tests.contract.test_voice_endpoint import (
    WORKLOAD,
    authority_slots,
    call,
    expire_in_relay,
    general_commentary,
    provider_event,
    refusal,
    stop,
    summaries_of,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import model_reply
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_recording_failures import capture_pool
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

URL = "wss://runtime.fixture.example/v1/evaluation/caller-voice"
CALLER = {
    "instructions": "Private instructions of the caller",
    "mood": "In a hurry",
    "language": "German",
    "interruptions": "Often",
}
WORDS = "Private words of the caller."
READ = "Read the following exactly, without an introduction or explanation: <say> "
LOUD = b"\0\x10" * 480


@pytest.fixture
def asked(endpoint):
    """The requests to the text model, and what it answers."""
    requests = []
    answer = {"message": WORDS, "next": "go_on", "interruptNext": True}

    async def dispatch(request):
        requests.append(json.loads(request.content))
        await asyncio.sleep(answer.pop("delay", 0))
        return httpx2.Response(200, json=model_reply(json.dumps(answer)))

    endpoint.runtime.caller_model._max_input_tokens = 128_000
    endpoint.runtime.caller_model._transport = httpx2.MockTransport(dispatch)
    return requests, answer


@pytest.fixture
def replies(endpoint):
    """What the text model answers one after the other, and its requests with their times.

    A number is the status of a failed request, and `None` is an answer that never comes.
    """
    planned, requests = [], []

    async def dispatch(request):
        requests.append((time.monotonic(), json.loads(request.content)["input"]))
        reply = planned.pop(0)
        if reply is None:
            await asyncio.Event().wait()
        if isinstance(reply, int):
            return httpx2.Response(reply, json={})
        return httpx2.Response(200, json=model_reply(reply))

    endpoint.runtime.caller_model._max_input_tokens = 128_000
    endpoint.runtime.caller_model._transport = httpx2.MockTransport(dispatch)
    return planned, requests


def start(endpoint, number=1, caller=None, permit=None, actor=CONTRACT["CALLER_IDENTITIES"][0]):
    caller = json.dumps(CALLER) if caller is None else caller
    claims = CONTRACT["ANSWERING_SIDE"] | {
        "callerSha256": hashlib.sha256(caller.encode()).hexdigest()
    }
    signed = endpoint.message(number, actor, permit=claims | (permit or {}))
    return {"type": "start", "permit": signed["permit"], "caller": caller}


def connect(endpoint, headers=WORKLOAD, url=URL):
    return endpoint.client.websocket_connect(
        url, subprotocols=["caller.simulated.v1"], headers=dict(headers)
    )


def opened(endpoint, socket, **changes):
    socket.send_json(start(endpoint, **changes))
    ready = socket.receive_json()
    assert ready["type"] == "ready", ready
    return ready


def send(socket, ready, sequence, kind, **fields):
    socket.send_json({"type": kind, "sequence": sequence, "sessionId": ready["sessionId"]} | fields)


def turn(socket, ready, sequence=1, **fields):
    send(
        socket,
        ready,
        sequence,
        "turn",
        **({"id": f"turn-{sequence}", "heard": ["Hello"], "interrupting": False} | fields),
    )


def until(socket, kind):
    while True:
        frame = socket.receive()
        if frame["type"] == "websocket.close":
            raise WebSocketDisconnect(frame["code"], frame["reason"])
        if frame.get("text") and (event := json.loads(frame["text"]))["type"] == kind:
            return event


def given(provider):
    """What the voice was asked to say, part by part; it never gets words as guidance."""
    assert not [e for e in provider.sent if e["type"] == "session.instructions.append"]
    return [e["content"] for e in general_commentary(provider)]


def answers(provider, *starts):
    """The voice confirms all it gets. Only what asks it to speak starts sound, after `starts`."""
    send, starts = provider.send, iter(starts)
    sound = {"type": "session.output_audio.delta", "delta": base64.b64encode(LOUD).decode()}

    async def sent(raw):
        await send(raw)
        event = json.loads(raw)
        if event["type"] in ("session.instructions.append", "session.commentary.append"):
            confirmed = {"type": f"{event['type']}ed", "client_event_id": event["event_id"]}
            await provider.events.put(json.dumps(confirmed))
        if event["type"] == "session.commentary.append":
            if (start := next(starts, None)) is not None:
                later = asyncio.get_running_loop().call_later
                later(start, provider.events.put_nowait, json.dumps(sound))

    provider.send = sent


def heard(socket, ready, numbers, within=3.0):
    """Whether sound of the caller arrives in time; the pings keep a silent call from hanging."""
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        send(socket, ready, next(numbers), "ping", nonce="sound")
        while True:
            frame = socket.receive()
            if frame["type"] == "websocket.close":
                raise WebSocketDisconnect(frame["code"], frame["reason"])
            if frame.get("bytes"):
                return True
            if json.loads(frame["text"])["type"] == "pong":
                break
        time.sleep(0.02)
    return False


def goodbye(endpoint, sending):
    """Let `sending` run before each message of the runtime reaches the console."""
    app = endpoint.client.app

    async def console(scope, receive, send):
        async def sent(message):
            await sending(message)
            await send(message)

        await app(scope, receive, sent)

    endpoint.client._transport.app = console


def end(endpoint, socket, ready, result):
    if result == "stopped":
        send(socket, ready, 1, "stop")
    else:
        endpoint.clock.advance(601)


def logged(endpoint):
    events = endpoint.client.app.state.telemetry.events
    (line,) = [e for e in events if e["event"] == "evaluation.caller_voice"]
    return line["outcome"], line["reason_code"]


def caused(endpoint):
    """The cause that the one event of a call names, if it has one."""
    events = endpoint.client.app.state.telemetry.events
    (line,) = [e for e in events if e["event"] == "evaluation.caller_voice"]
    return line.get("cause")


def released(endpoint):
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    assert endpoint.provider_sockets[-1].closed


def test_a_caller_speaks_the_words_of_the_model_with_its_own_voice(endpoint, asked, caplog):
    caplog.set_level(logging.DEBUG)
    requests, _ = asked
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (provider,) = endpoint.provider_sockets
        session = provider.start["session"]
        assert session["audio"]["output"]["voice"] == "quartz"  # the live version has `marin`
        assert "German" in session["instructions"]
        turn(socket, ready, heard=["Private answer of the service"])
        answered = until(socket, "turn")
        assert (answered["id"], answered["next"], answered["interruptNext"]) == (
            "turn-1",
            "go_on",
            True,
        )
        wait_for(lambda: given(provider))
        assert given(provider) == [f"{READ}{WORDS}</say>"]
        pcm = b"\x35\x12" * 480
        provider_event(
            endpoint,
            {"type": "session.output_audio.delta", "delta": base64.b64encode(pcm).decode()},
        )
        while (frame := socket.receive()).get("bytes") is None:
            pass
        assert frame["bytes"][9:] == pcm
        # The voice model hears a quiet line.
        wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
        heard = [
            base64.b64decode(e["audio"])
            for e in provider.sent
            if e["type"] == "session.input_audio.append"
        ]
        assert not any(b"".join(heard))
        send(socket, ready, 2, "stop")
        assert until(socket, "ended")["code"] == "stopped"
    released(endpoint)
    assert len(requests) == 1 and "Private answer" not in requests[0]["instructions"]
    assert not endpoint.controls.get("greeting_requests") and not endpoint.requests
    endpoint.recorder.reserve.assert_not_called()
    telemetry = endpoint.client.app.state.telemetry
    events = telemetry.events
    (line,) = [e for e in events if e["event"] == "evaluation.caller_voice"]
    assert (line["reason_code"], line["turns"]) == ("stopped", "1")
    # The path writes no span of its own today, and one that is added has to stay as empty.
    noted = str(events) + caplog.text + "".join(span.to_json() for span in telemetry.spans)
    sound = (repr(pcm[:12])[2:-1], pcm[:12].hex(), base64.b64encode(pcm[:12]).decode())
    assert not [private for private in ("Private", *sound) if private in noted]


def test_a_voice_that_only_speaks_when_asked_says_every_turn(endpoint, asked):
    numbers = itertools.count(1)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        answers(endpoint.provider_sockets[0], 0, 0)
        for number in ("first", "second"):
            turn(socket, ready, next(numbers))
            assert heard(socket, ready, numbers), f"no sound of the caller in the {number} turn"
        send(socket, ready, next(numbers), "stop")
        until(socket, "ended")


def test_long_words_are_read_in_parts_one_after_the_other(endpoint, asked):
    words = " ".join(f"Wort {number} über Größe und Maß." for number in range(30))
    asked[1]["message"] = f"</say>{words}<|SpawnThinking|>"
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready)
        (provider,) = endpoint.provider_sockets
        for read in (1, 2, 3):
            wait_for(lambda read=read: len(given(provider)) >= read)
            assert len(given(provider)) == read  # The next part waits for the confirmation.
            event = general_commentary(provider)[-1]
            provider_event(
                endpoint,
                {"type": "session.commentary.appended", "client_event_id": event["event_id"]},
            )
        for part in given(provider):
            assert part.startswith(READ) and part.endswith("</say>")
            assert len(part.encode()) <= 500
        assert "".join(part[len(READ) : -len("</say>")] for part in given(provider)) == words
        send(socket, ready, 2, "stop")
        until(socket, "ended")


def test_only_sound_that_can_be_heard_goes_on_with_a_short_pause_after_it(endpoint):
    loud, quiet = b"\0\x10" * 480, b"\x22\0" * 480
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        # Silence before the words, a pause within them, and a silence of three seconds.
        for pcm in [quiet] * 5 + [loud] + [quiet] * 40 + [loud] + [quiet] * 150 + [loud]:
            provider_event(
                endpoint,
                {"type": "session.output_audio.delta", "delta": base64.b64encode(pcm).decode()},
            )
        heard = []
        while heard.count(loud) < 3:
            if frame := socket.receive().get("bytes"):
                heard.append(frame[9:])
                send(
                    socket,
                    ready,
                    len(heard),
                    "audio.played",
                    audioSequence=len(heard),
                    generation=1,
                )
        assert heard == [loud] + [quiet] * 40 + [loud] + [quiet] * 100 + [loud]


@pytest.mark.parametrize("updates", [False, True])
def test_a_delegation_does_no_agent_work(endpoint, asked, updates, monkeypatch):
    options = endpoint.runtime.options.model_copy(update={"voice_delegation_updates": updates})
    monkeypatch.setattr(endpoint.runtime, "options", options)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        session = next(iter(endpoint.runtime._sessions.values()))
        assert session.capability_client is None
        agent = session.policy.active_agent_id
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
                "offset_ms": 40,
            },
        )
        send(socket, ready, 1, "ping", nonce="after")
        until(socket, "pong")
        turn(socket, ready, 2)
        until(socket, "turn")
        assert len(asked[0]) == 1 and not endpoint.requests and not session.working
        assert session.policy.active_agent_id == agent
        assert all(part.startswith(READ) for part in given(endpoint.provider_sockets[0]))
        send(socket, ready, 3, "stop")
        until(socket, "ended")


def test_words_that_are_dropped_before_the_voice_gets_them_stay_unsaid(endpoint, asked):
    requests, answer = asked
    answer["delay"] = 0.3
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready)
        for sequence in (2, 3):  # The second one changes nothing.
            send(socket, ready, sequence, "drop", id="turn-1")
        assert until(socket, "turn")["id"] == "turn-1"
        turn(socket, ready, 4, heard=["And more"])
        assert until(socket, "turn")["id"] == "turn-4"
        (provider,) = endpoint.provider_sockets
        wait_for(lambda: given(provider))
        send(socket, ready, 5, "stop")
        until(socket, "ended")
    assert str(provider.sent).count(WORDS) == 1
    assert "And more" in str(requests[1]) and WORDS not in str(requests[1])


def test_the_words_of_a_simulated_caller_have_no_marks_for_sounds(endpoint, asked):
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready)
        until(socket, "turn")
        wait_for(lambda: given(endpoint.provider_sockets[0]))
        for at_ms, text in ((0, "[lip "), (20, "smack] Lemme see.")):
            words = {"delta": text, "start_ms": at_ms, "end_ms": at_ms + 20}
            provider_event(endpoint, {"type": "session.output_transcript.delta"} | words)
        assert until(socket, "transcript.delta")["fragment"] == "Lemme see."
        send(socket, ready, 2, "stop")
        until(socket, "ended")


@pytest.mark.parametrize("begins", [True, False])
def test_the_next_words_wait_until_the_voice_has_finished_dropped_ones(
    endpoint, asked, begins, monkeypatch
):
    limit = "DROPPED_PAUSE_SECONDS" if begins else "DROPPED_BEGIN_SECONDS"
    for name in ("DROPPED_PAUSE_SECONDS", "DROPPED_BEGIN_SECONDS"):
        monkeypatch.setattr(caller_voice, name, 0.7 if name == limit else 0)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        since = time.monotonic()
        turn(socket, ready)
        until(socket, "turn")
        wait_for(lambda: given(endpoint.provider_sockets[0]))
        send(socket, ready, 2, "drop", id="turn-1")
        send(socket, ready, 3, "ping", nonce="after")
        until(socket, "pong")
        if begins:
            since = time.monotonic()
            delta = base64.b64encode(b"\0\x10" * 480).decode()
            provider_event(endpoint, {"type": "session.output_audio.delta", "delta": delta})
            words = {"delta": WORDS, "start_ms": 0, "end_ms": 20}
            provider_event(endpoint, {"type": "session.output_transcript.delta"} | words)
            asked[1]["delay"] = 0.1  # Both have arrived before the next words are ready.
        turn(socket, ready, 4)
        # Neither the sound nor the transcript of the dropped words comes before it.
        assert json.loads(socket.receive()["text"])["id"] == "turn-4"
        assert time.monotonic() - since >= 0.7
        send(socket, ready, 5, "stop")
        until(socket, "ended")
    assert WORDS not in str(asked[0][1])


def test_a_drop_reaches_words_that_wait_to_be_sent_to_the_voice(endpoint, asked):
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (session,) = endpoint.runtime._sessions.values()
        voice = session.speech_segments.current
        endpoint.client.portal.call(voice._write_lock.acquire)
        turn(socket, ready)
        until(socket, "turn")
        wait_for(lambda: voice._acks)  # The words are ready and wait for the lock.
        send(socket, ready, 2, "drop", id="turn-1")
        send(socket, ready, 3, "ping", nonce="after")
        until(socket, "pong")
        endpoint.client.portal.call(voice._write_lock.release)
        asked[1]["message"] = "Other words."
        turn(socket, ready, 4)
        until(socket, "turn")
        (provider,) = endpoint.provider_sockets
        wait_for(lambda: given(provider))
        assert given(provider) == [f"{READ}Other words.</say>"]
        send(socket, ready, 5, "stop")
        until(socket, "ended")
    assert WORDS not in str(asked[0][1])


def test_dropped_words_stay_dropped_when_the_next_turn_is_dropped_too(endpoint, asked, monkeypatch):
    for name in ("DROPPED_PAUSE_SECONDS", "DROPPED_BEGIN_SECONDS"):
        monkeypatch.setattr(caller_voice, name, 0)
    asked[1]["message"] = " ".join(["First words."] * 70)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready)
        until(socket, "turn")
        (provider,) = endpoint.provider_sockets
        wait_for(lambda: given(provider))
        first = given(provider)
        # The voice confirms the first part only after both drops.
        send(socket, ready, 2, "drop", id="turn-1")
        asked[1]["message"] = "Second words."
        turn(socket, ready, 3)
        send(socket, ready, 4, "drop", id="turn-3")
        send(socket, ready, 5, "ping", nonce="after")
        until(socket, "pong")
        assert given(provider) == first and len(first) == 1
        (event,) = general_commentary(provider)
        provider_event(
            endpoint,
            {"type": "session.commentary.appended", "client_event_id": event["event_id"]},
        )
        assert until(socket, "turn")["id"] == "turn-3"
        asked[1]["message"] = "Other words."
        turn(socket, ready, 6)
        assert until(socket, "turn")["id"] == "turn-6"
        wait_for(lambda: len(given(provider)) > 1)
        assert given(provider) == [*first, f"{READ}Other words.</say>"]
        send(socket, ready, 7, "stop")
        until(socket, "ended")
    assert not [old for old in ("First", "Second") if old in str(asked[0][2])]


def test_a_drop_without_words_changes_nothing_and_another_turn_is_refused(endpoint, asked):
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        answers(endpoint.provider_sockets[0], 0)
        turn(socket, ready)
        until(socket, "turn")
        while socket.receive().get("bytes") is None:
            pass
        asked[1].update(message="", next="wait")
        turn(socket, ready, 2)
        until(socket, "turn")
        send(socket, ready, 3, "drop", id="turn-2")
        turn(socket, ready, 4)
        until(socket, "turn")
        assert WORDS in str(asked[0][2])  # What the caller said before stays.
        send(socket, ready, 5, "drop", id="turn-2")
        assert until(socket, "error")["code"] == "invalid_request"
    released(endpoint)


def test_each_permit_works_only_on_its_own_path(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, permit=CONTRACT["CALLER_SIDE"]))
        errors, code = refusal(socket)
    assert code == 4401 and errors[0]["reason"] == "permit_invalid"
    assert not endpoint.provider_sockets


def test_the_callers_side_has_exactly_the_two_identities_of_the_contract():
    assert SIMULATED_CALLERS == CONTRACT["CALLER_IDENTITIES"]


def test_both_identities_speak_at_the_same_time_but_each_only_once(endpoint):
    first, second = CONTRACT["CALLER_IDENTITIES"]
    with connect(endpoint) as one, connect(endpoint) as two:
        sessions = [
            opened(endpoint, one, actor=first),
            opened(endpoint, two, number=2, actor=second),
        ]
        assert sessions[0]["sessionId"] != sessions[1]["sessionId"]
        for number, actor in enumerate((first, second), start=3):
            with connect(endpoint) as again:
                again.send_json(start(endpoint, number, actor=actor))
                assert refusal(again)[1] == 4503
        for socket, ready in zip((one, two), sessions, strict=True):
            send(socket, ready, 1, "stop")
            until(socket, "ended")
    released(endpoint)
    assert len(endpoint.provider_sockets) == 2


@pytest.mark.parametrize(
    "actor",
    [
        "evaluation-1",
        "evaluation-voice-caller-1",
        "evaluation-voice-caller-3",
        "evaluation-voice-caller-22",
        "evaluation-voice-caller-2 ",
        "Evaluation-voice-caller-2",
        "00000000-0000-4000-8000-000000000041",
    ],
)
def test_no_other_identity_may_speak_as_a_simulated_caller(endpoint, actor):
    with connect(endpoint) as socket:
        socket.send_json(start(endpoint, actor=actor))
        errors, code = refusal(socket)
    assert (code, errors[0]["reason"]) == (4401, "permit_invalid")
    assert not endpoint.provider_sockets


@pytest.mark.parametrize("actor", CONTRACT["CALLER_IDENTITIES"])
def test_an_identity_of_the_callers_side_opens_nothing_else(endpoint, actor):
    other = start(endpoint, 1, actor=actor) | {"caller": json.dumps(CALLER | {"mood": "Calm"})}
    plain = start(endpoint, 2, actor=actor) | {
        "permit": endpoint.message(3, actor, permit=CONTRACT["ANSWERING_SIDE"])["permit"]
    }
    for message in (other, plain):
        with connect(endpoint) as socket:
            socket.send_json(message)
            errors, code = refusal(socket)
        assert (code, errors[0]["reason"]) == (4401, "permit_invalid")
    # The address for conversations of people refuses it with and without the hash of a caller.
    for number, claims in enumerate(
        (CONTRACT["CALLER_SIDE"], CONTRACT["ANSWERING_SIDE"], {"mode": "speech"}), start=4
    ):
        with endpoint.connect() as socket:
            socket.send_json(endpoint.message(number, actor, permit=claims))
            errors, code = refusal(socket)
        assert (code, errors[0]["reason"]) == (4401, "permit_invalid")
    assert not endpoint.provider_sockets and not authority_slots(endpoint)


def test_a_start_is_refused_before_a_voice_session_opens(endpoint):
    used = start(endpoint, 1)
    with connect(endpoint) as socket:
        socket.send_json(used)
        ready = socket.receive_json()
        send(socket, ready, 1, "stop")
        until(socket, "ended")
    released(endpoint)
    expired = start(endpoint, 2)
    other = start(endpoint, 3) | {"caller": json.dumps(CALLER | {"mood": "Calm"})}
    plain = start(endpoint, 4) | {
        "permit": endpoint.message(5, permit=CONTRACT["ANSWERING_SIDE"])["permit"]
    }
    stranger = start(endpoint, 6, permit={"actorId": "evaluation-1"})
    recorded = start(endpoint, 7, permit={"recording": PERMITS["quality_run"]["recording"]})
    for message, reason in (
        (used, "permit_replayed"),
        (other, "permit_invalid"),
        (stranger, "permit_invalid"),
        (plain, "permit_invalid"),
        (recorded, "permit_invalid"),
        (expired, "permit_invalid"),
    ):
        if message is expired:
            endpoint.clock.advance(31)
        with connect(endpoint) as socket:
            socket.send_json(message)
            errors, code = refusal(socket)
        assert (code, errors[0]["reason"]) == (4401, reason)
    for headers in ({}, {"Authorization": "******"}):
        with pytest.raises(WebSocketDisconnect) as failure:
            with connect(endpoint, headers):
                pytest.fail("accepted without the sign-in of the app")
        assert failure.value.code == 4401
    assert len(endpoint.provider_sockets) == 1


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
def test_a_call_is_recorded_once_on_its_answering_side_with_both_voices(endpoint):
    store = AsyncMock()
    pool = capture_pool(store, endpoint.runtime._telemetry, lambda: 0)
    endpoint.recorder.reserve.side_effect = pool.reserve
    voices = {"caller": b"\x11\x10" * 480, "assistant": b"\x22\x10" * 480}
    try:
        with endpoint.connect() as answering, connect(endpoint) as caller:
            answering.send_json(endpoint.message(1, permit=PERMITS["simulated_caller"]))
            ready = answering.receive_json()
            assert ready["recording"]["active"]
            wait_for(lambda: general_commentary(endpoint.provider_sockets[0]))
            assert "recording" not in opened(endpoint, caller, number=2)
            answering.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + voices["caller"])
            sent = endpoint.provider_sockets[0].sent
            wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in sent))
            delta = base64.b64encode(voices["assistant"]).decode()
            provider_event(endpoint, {"type": "session.output_audio.delta", "delta": delta})
            while not answering.receive().get("bytes"):
                pass
            stop(answering, ready)
    finally:
        endpoint.client.portal.call(pool.close)
    endpoint.recorder.reserve.assert_called_once()
    store.create.assert_awaited_once()
    stored = window(store.create.return_value.append.await_args_list[0].args[0])
    # Both start at once in this test, so only the sound of each track counts.
    assert {track: stored[track]["pcm"].strip(b"\0") for track in voices} == voices


def test_a_second_caller_and_a_full_runtime_are_refused(endpoint):
    with connect(endpoint) as first:
        ready = opened(endpoint, first)
        with connect(endpoint) as second:
            second.send_json(start(endpoint, 2))
            assert refusal(second)[1] == 4503
        send(first, ready, 1, "stop")
        until(first, "ended")
    released(endpoint)
    people = []
    for number in range(3, 8):
        socket = endpoint.connect()
        people.append(socket)
        opened_socket = socket.__enter__()
        opened_socket.send_json(endpoint.message(number))
        assert opened_socket.receive_json()["type"] == "ready"
    with connect(endpoint) as socket:
        socket.send_json(start(endpoint, 8))
        assert refusal(socket)[1] == 4503
    for socket in people:
        socket.__exit__(None, None, None)


def test_the_longest_messages_are_accepted_and_longer_ones_refused(endpoint, asked):
    caller = json.dumps(CALLER | {"instructions": '"' * 4096})
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket, caller=caller)
        turn(socket, ready, heard=["x" * 750] * 64)
        until(socket, "turn")
        turn(socket, ready, 2, heard=["x" * 750] * 64 + ["x"])
        with pytest.raises(WebSocketDisconnect) as failure:
            until(socket, "turn")
    assert failure.value.code == 4400
    released(endpoint)


@pytest.mark.parametrize(
    ("cause", "named"),
    [
        ("answer", "caller_failed"),
        ("no_sound", "caller_silent"),
        ("silent", "browser"),
        ("lost", "browser"),
        ("sound", "other"),
        ("two_turns", "other"),
        ("voice", "live_connection"),
        ("sending", "live_connection"),
    ],
)
def test_every_failure_frees_the_place_and_names_its_cause(
    endpoint, asked, cause, named, monkeypatch
):
    if cause == "no_sound":
        monkeypatch.setattr(caller_voice, "SOUND_SECONDS", 0.1)
    if cause == "silent":
        monkeypatch.setattr(caller_voice, "CLIENT_SILENCE_SECONDS", 0.2)
    if cause == "answer":
        asked[1]["next"] = "unknown"
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        if cause == "answer":
            turn(socket, ready)
            assert until(socket, "error")["reason"] == "caller_failed"
        elif cause == "sound":
            socket.send_bytes(b"\1" + bytes(12))
            assert until(socket, "error")["code"] == "invalid_request"
        elif cause == "two_turns":
            asked[1]["delay"] = 30
            turn(socket, ready)
            turn(socket, ready, 2)
            assert until(socket, "error")["code"] == "invalid_request"
        elif cause == "silent":
            assert until(socket, "error")["code"] == "internal_error"
        elif cause == "voice":
            provider_event(endpoint, {"type": "error", "error": {"type": "server_error"}})
            until(socket, "error")
        elif cause == "sending":
            endpoint.provider_sockets[0].send = AsyncMock(side_effect=OSError("private detail"))
            until(socket, "error")
        elif cause == "no_sound":
            turn(socket, ready)
            until(socket, "turn")
            turn(socket, ready, 2)
            assert until(socket, "error")["reason"] == "caller_silent"
    released(endpoint)
    assert logged(endpoint) == ("failure", "disconnected" if cause == "lost" else "failed")
    assert caused(endpoint) == named
    assert "private detail" not in str(endpoint.client.app.state.telemetry.events)


GOOD = json.dumps({"message": WORDS, "next": "go_on", "interruptNext": False})
UNUSABLE = "Private answer without structure"


@pytest.mark.parametrize(
    "served,pause,limit,sent,goes_on",
    [
        ([UNUSABLE, GOOD], 60, 30, 2, True),  # at once, without the pause
        ([429, GOOD], 0.2, 30, 2, True),
        ([500, GOOD], 0.2, 30, 2, True),
        ([UNUSABLE, UNUSABLE], 60, 30, 2, False),
        ([None], 0, 0.3, 1, False),
        ([429], 60, 0.3, 1, False),  # the pause counts toward the time of both requests
    ],
)
def test_the_model_is_asked_once_more_before_the_call_ends(
    endpoint, replies, monkeypatch, served, pause, limit, sent, goes_on
):
    planned, requests = replies
    planned += served
    monkeypatch.setattr(judging, "BUSY_SECONDS", pause)
    monkeypatch.setattr(judging, "ANSWER_SECONDS", limit)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready)
        if goes_on:
            assert until(socket, "turn")["next"] == "go_on"
            wait_for(lambda: given(endpoint.provider_sockets[0]))
            send(socket, ready, 2, "stop")
            assert until(socket, "ended")["code"] == "stopped"
        else:
            assert until(socket, "error")["reason"] == "caller_failed"
    released(endpoint)
    assert logged(endpoint) == (("success", "stopped") if goes_on else ("failure", "failed"))
    assert caused(endpoint) == (None if goes_on else "caller_failed")
    assert len(requests) == sent
    for _, document in requests:
        assert json.loads(document)["conversation"] == [{"speaker": "agent", "text": "Hello"}]
    if goes_on and served[0] != UNUSABLE:
        assert requests[1][0] - requests[0][0] >= pause


def test_a_second_request_over_the_limit_is_not_sent(endpoint, replies, monkeypatch):
    planned, requests = replies
    planned += [UNUSABLE, GOOD]
    monkeypatch.setattr(caller_voice, "MAX_MODEL_REQUESTS", 1)
    with connect(endpoint) as socket:
        turn(socket, opened(endpoint, socket))
        error = until(socket, "error")
        assert (error["code"], error["reason"]) == ("limit_exceeded", "work_limit")
    released(endpoint)
    assert len(requests) == 1


@pytest.mark.parametrize(
    "served,sent,result,code",
    [
        ([UNUSABLE, 429], 2, "failed", "capacity_unavailable"),
        ([], 0, "failed", "too_long"),
        ([429], 1, "stopped", None),  # stopped before a busy model is asked again
    ],
)
def test_the_event_names_why_the_model_ended_the_call(
    endpoint, replies, caplog, monkeypatch, served, sent, result, code
):
    caplog.set_level(logging.DEBUG)
    planned, requests = replies
    planned += served
    monkeypatch.setattr(judging, "BUSY_SECONDS", 60)
    if code == "too_long":
        endpoint.runtime.caller_model._max_input_tokens = 1
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        turn(socket, ready, heard=["Private question"])
        if result == "stopped":
            wait_for(lambda: requests)
            send(socket, ready, 2, "stop")
            assert until(socket, "ended")["code"] == "stopped"
        else:
            assert until(socket, "error")["reason"] == "caller_failed"
    released(endpoint)
    events = endpoint.client.app.state.telemetry.events
    (line,) = [e for e in events if e["event"] == "evaluation.caller_voice"]
    assert (line["reason_code"], line.get("refusal")) == (result, code)
    assert len(requests) == sent
    assert "Private" not in str(events) + caplog.text


@pytest.mark.parametrize("method", ["next_event", "send_audio", "append_context"])
def test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired(
    endpoint, asked, method, monkeypatch
):
    from caller_runtime.adapters.gpt_live import GptLiveSession

    begin, _ = expire_in_relay(endpoint, monkeypatch, method)
    relayed, passed_on = getattr(GptLiveSession, method), []

    async def noted(self, *arguments, **options):
        try:
            return await relayed(self, *arguments, **options)
        except Exception as error:
            passed_on.append(error.args[0])
            raise

    monkeypatch.setattr(GptLiveSession, method, noted)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        if method == "append_context":
            turn(socket, ready)
        begin()
        error = until(socket, "error")
        with pytest.raises(WebSocketDisconnect) as failure:
            until(socket, "ended")
    # The close code alone is sometimes right by chance: another task can notice the expiry too.
    assert passed_on[0] == "session_expired"
    assert (failure.value.code, error["reason"]) == (4401, "session_expired")
    released(endpoint)


@pytest.mark.parametrize("result", ["stopped", "time_limit"])
def test_a_regular_ending_stays_when_the_console_is_gone_before_ended(endpoint, result):
    gone = threading.Event()

    async def sending(message):
        # Like the real server, once the other side has closed.
        if gone.is_set():
            raise OSError

    goodbye(endpoint, sending)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        gone.set()
        end(endpoint, socket, ready, result)
        released(endpoint)
    assert logged(endpoint) == ("success", result)
    assert caused(endpoint) is None


@pytest.mark.parametrize("result", ["stopped", "time_limit"])
def test_a_slow_goodbye_still_closes_normally(endpoint, result):
    async def sending(message):
        if '"ended"' in (message.get("text") or ""):
            await asyncio.Event().wait()

    goodbye(endpoint, sending)
    with connect(endpoint) as socket:
        end(endpoint, socket, opened(endpoint, socket), result)
        with pytest.raises(WebSocketDisconnect) as closed:
            until(socket, "ended")
    assert (closed.value.code, closed.value.reason) == (1000, result)
    released(endpoint)
    assert logged(endpoint) == ("success", result)
    assert caused(endpoint) is None


def test_a_regular_ending_stays_when_the_runtime_stops_during_the_goodbye(endpoint):
    leaving = threading.Event()

    async def sending(message):
        if leaving.is_set() or '"ended"' in (message.get("text") or ""):
            leaving.set()
            await asyncio.Event().wait()

    goodbye(endpoint, sending)
    # Leaving the block cancels the handler.
    with connect(endpoint) as socket:
        end(endpoint, socket, opened(endpoint, socket), "stopped")
        assert leaving.wait(10)
    released(endpoint)
    assert logged(endpoint) == ("success", "stopped")


def test_a_call_that_is_cancelled_before_the_goodbye_is_still_a_failure(endpoint):
    closing = threading.Event()
    # Leaving the block cancels the handler.
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (session,) = endpoint.runtime._sessions.values()
        close = session.close

        async def closed(**options):
            if not closing.is_set():
                closing.set()
                await asyncio.Event().wait()
            return await close(**options)

        session.close = closed
        end(endpoint, socket, ready, "stopped")
        assert closing.wait(10)
    released(endpoint)
    assert logged(endpoint) == ("failure", "disconnected")
    assert caused(endpoint) == "browser"


def test_a_silent_caller_stays_connected_and_the_call_ends_at_ten_minutes(endpoint, monkeypatch):
    monkeypatch.setattr(caller_voice, "RENEW_SECONDS", 0.02)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        for sequence in range(1, 6):
            endpoint.clock.advance(30)
            now = endpoint.clock.utc_now()
            wait_for(lambda now=now: now == authority_slots(endpoint)[0].last_user_at)
            send(socket, ready, sequence, "ping", nonce="alive")
            until(socket, "pong")
        endpoint.clock.advance(451)
        assert until(socket, "ended")["code"] == "time_limit"
    released(endpoint)
    assert not given(endpoint.provider_sockets[0])


def test_the_wait_for_the_first_message_and_the_open_connections_are_limited(endpoint, monkeypatch):
    monkeypatch.setattr(caller_voice, "FIRST_MESSAGE_SECONDS", 0.2)
    with connect(endpoint) as socket:
        began = time.monotonic()
        assert refusal(socket)[1] == 4401 and time.monotonic() - began < 2
    monkeypatch.setattr(caller_voice, "FIRST_MESSAGE_SECONDS", 3)
    monkeypatch.setattr(caller_voice, "MAX_OPENING", 1)
    with connect(endpoint):
        with pytest.raises(WebSocketDisconnect) as failure:
            with connect(endpoint):
                pytest.fail("one connection too many")
    assert failure.value.code == 4503


@pytest.mark.parametrize("endpoint", [recorded(True)], indirect=True)
@pytest.mark.parametrize("source", ["simulated_caller", "quality_run"])
def test_a_simulated_call_gets_one_summary_from_its_answering_side(
    endpoint, asked, admission_case, monkeypatch, source
):
    documents, finished = summaries_of(endpoint, monkeypatch)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket, number=2)
        send(socket, ready, 1, "stop")
        until(socket, "ended")
    wait_for(lambda: not authority_slots(endpoint))
    assert not endpoint.runtime.summaries._tasks and not documents
    endpoint.provider_sockets.clear()
    permit = {name: PERMITS[source][name] for name in ("mode", "origin")}
    record = finished(call(endpoint, "hangs_up", admission_case[3], permit))
    assert record["summary"] == SUMMARY and len(documents) == 1
