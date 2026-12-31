"""Contract of `WS /v1/evaluation/caller-voice` for a voice that starts late or stays silent."""

import asyncio
import base64
import itertools
import logging

import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.api import caller_voice
from caller_runtime.services.speech_parts import PART_BYTES
from tests.contract.test_caller_voice_endpoint import (
    LOUD,
    READ,
    WORDS,
    answers,
    connect,
    given,
    heard,
    opened,
    released,
    send,
    turn,
    until,
)
from tests.contract.test_caller_voice_endpoint import asked as asked
from tests.contract.test_caller_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import provider_event, wait_for
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

SECONDS = 1.0
FIRST = f"{READ}{WORDS}</say>"
BOTH = [FIRST, WORDS]


@pytest.fixture(autouse=True)
def shorter(monkeypatch):
    monkeypatch.setattr(caller_voice, "SOUND_SECONDS", SECONDS)
    for name in ("DROPPED_PAUSE_SECONDS", "DROPPED_BEGIN_SECONDS"):
        monkeypatch.setattr(caller_voice, name, 0)


def finished(endpoint):
    """Whether the runtime is done with the last turn and waits for the next one."""

    async def waits():
        coroutines = [task.get_coro() for task in asyncio.all_tasks()]
        return [c.cr_await.__name__ for c in coroutines if c.__name__ == "answer"] == ["get"]

    return endpoint.client.portal.call(waits)


def fields(endpoint):
    """How the call ended, its second attempts and silent turns, and its longest start."""
    released(endpoint)
    events = endpoint.client.app.state.telemetry.events
    (line,) = [event for event in events if event["event"] == "evaluation.caller_voice"]
    assert WORDS not in str(events)
    start = line.get("longest_start_seconds")
    return (
        line["reason_code"],
        line["second_attempts"],
        line["silent_turns"],
        start if start is None else float(start),
    )


def fails(socket):
    """The call ends because of its caller, with nothing else in the message."""
    assert until(socket, "error") == {
        "type": "error",
        "code": "upstream_unavailable",
        "reason": "caller_silent",
    }
    with pytest.raises(WebSocketDisconnect):
        until(socket, "ended")


@pytest.mark.parametrize(
    ("starts", "turns", "sent", "ending", "second", "silent", "longest"),
    [
        pytest.param([0.3], 1, [FIRST], "stopped", "0", "0", (0.3, SECONDS), id="late"),
        pytest.param([None, 0.1], 1, BOTH, "stopped", "1", "0", (SECONDS, 5), id="silent-once"),
        pytest.param([], 2, BOTH * 2, "failed", "2", "2", None, id="silent-always"),
    ],
)
def test_silent_words_are_given_once_more(
    endpoint, asked, caplog, starts, turns, sent, ending, second, silent, longest
):
    caplog.set_level(logging.DEBUG)
    numbers = itertools.count(1)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (provider,) = endpoint.provider_sockets
        answers(provider, *starts)
        for _ in range(turns):
            turn(socket, ready, next(numbers))
            until(socket, "turn")
        if ending == "stopped":
            assert heard(socket, ready, numbers, within=10)
            wait_for(lambda: finished(endpoint))
            send(socket, ready, next(numbers), "stop")
            until(socket, "ended")
        else:
            fails(socket)
        assert given(provider) == sent
    *counted, start = fields(endpoint)
    assert counted == [ending, second, silent]
    assert start is None if longest is None else longest[0] <= start <= longest[1]
    assert WORDS not in caplog.text


def test_a_heard_turn_between_two_silent_ones_starts_the_count_again(endpoint, asked):
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        answers(endpoint.provider_sockets[0], None, None, 0)
        for number in (1, 2, 3):
            turn(socket, ready, number)
            until(socket, "turn")
        wait_for(lambda: finished(endpoint), timeout=10)
        send(socket, ready, 4, "stop")
        until(socket, "ended")
    assert fields(endpoint)[:3] == ("stopped", "2", "2")


def test_a_drop_between_the_attempts_ends_them_and_leaves_the_count(endpoint, asked):
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (provider,) = endpoint.provider_sockets
        answers(provider)
        turn(socket, ready, 1)
        until(socket, "turn")
        turn(socket, ready, 2)
        until(socket, "turn")
        wait_for(lambda: len(given(provider)) == 3)
        send(socket, ready, 3, "drop", id="turn-2")
        turn(socket, ready, 4)
        until(socket, "turn")
        fails(socket)
        assert given(provider) == [*BOTH, FIRST, *BOTH]
    assert fields(endpoint) == ("failed", "2", "2", None)


@pytest.mark.parametrize("then", ["next", "dropped", "sound"])
def test_silent_words_were_only_said_when_their_sound_still_comes(endpoint, asked, then):
    numbers = itertools.count(1)
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        answers(endpoint.provider_sockets[0])
        turn(socket, ready, next(numbers), heard=["First question"])
        until(socket, "turn")
        wait_for(lambda: finished(endpoint), timeout=10)
        if then == "dropped":
            send(socket, ready, next(numbers), "drop", id="turn-1")
        elif then == "sound":
            delta = base64.b64encode(LOUD).decode()
            provider_event(endpoint, {"type": "session.output_audio.delta", "delta": delta})
            assert heard(socket, ready, numbers)
        turn(socket, ready, next(numbers), heard=["Second question"])
        until(socket, "turn")
        # The turn stays silent in the count, whatever comes after it.
        fails(socket)
    conversation = str(asked[0][1])
    assert (WORDS in conversation) is (then == "sound")
    assert "First question" in conversation and "Second question" in conversation
    *counted, start = fields(endpoint)
    assert counted == ["failed", "2", "2"]
    assert start is None if then != "sound" else start >= 2 * SECONDS


def test_the_second_attempt_has_only_the_words_in_parts(endpoint, asked):
    asked[1]["message"] = "<say> " + "Ein längerer Satz mit <Zeichen>. " * 28
    with connect(endpoint) as socket:
        ready = opened(endpoint, socket)
        (provider,) = endpoint.provider_sockets
        answers(provider)
        turn(socket, ready)
        until(socket, "turn")
        wait_for(lambda: finished(endpoint), timeout=10)
        first = [part for part in given(provider) if part.startswith(READ)]
        plain = given(provider)[len(first) :]
        send(socket, ready, 2, "stop")
        until(socket, "ended")
    words = "".join(part.removeprefix(READ).removesuffix("</say>") for part in first)
    assert len(plain) > 1 and "".join(plain) == words
    assert not {"<", ">"} & set(words)
    assert max(len(part.encode()) for part in first + plain) <= PART_BYTES
