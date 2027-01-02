"""One slow or failed check of the stored state doesn't end a running call (issue 709).

The composed runtime runs with controlled doubles and a clock that follows real time. The store is
disturbed only where a check reads it: starts, writes and the heartbeat always get their answer.
"""

import asyncio
import base64
import itertools
import json
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from types import SimpleNamespace

import pytest

from tests.contract import test_caller_voice_endpoint as caller_voice
from tests.contract import test_text_endpoint as text_contract
from tests.contract.test_voice_endpoint import (
    ask_for_work,
    authority_slots,
    provider_event,
    refusal,
    release_model,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slot_release_failures import slot_events
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

text_endpoint = text_contract.endpoint
PRIVATE = "synthetic-private-store-detail"
SOUND = {
    "type": "session.output_audio.delta",
    "delta": base64.b64encode(b"\0\x10" * 480).decode(),
}


@pytest.fixture(autouse=True)
def patient_clients(monkeypatch):
    from caller_runtime.api import caller_voice as simulated
    from caller_runtime.api import voice

    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 30.0)
    monkeypatch.setattr(simulated, "CLIENT_SILENCE_SECONDS", 30.0)


def disturbed(endpoint, monkeypatch):
    """Let the clock run, and return how the next checks of the store go wrong.

    `bad` holds one entry for each of the next checks: `slow`, `failed` or None. Once it is empty,
    `always` decides, and then the store works.
    """
    admission, clock = endpoint.runtime.admission, endpoint.clock
    repository = admission.repository
    container = repository._container
    offset = [clock.seconds - time.monotonic()]

    def advance(_, seconds):
        offset[0] = seconds - time.monotonic()

    running = property(lambda _: time.monotonic() + offset[0], advance)
    monkeypatch.setattr(type(clock), "seconds", running)
    monkeypatch.setattr(admission, "_skew", 0.1)
    monkeypatch.setattr(endpoint.runtime._utc_now, "_skew", 0.1)
    store = SimpleNamespace(bad=[], always=None, began=None, reads=0, slow=1.5)
    checking = ContextVar("checking", default=False)
    writing = ContextVar("writing", default=False)
    read, read_item, change = repository.read, container.read_item, admission._change

    async def changed(*arguments, **options):
        token = writing.set(True)
        try:
            return await change(*arguments, **options)
        finally:
            writing.reset(token)

    async def checked(*, deadline):
        # Only a check gives the store about a second; a start and a release have up to ten.
        remaining = deadline - asyncio.get_running_loop().time()
        check = remaining <= 1.05 and not writing.get()
        token = checking.set(check)
        try:
            return await read(deadline=deadline)
        finally:
            checking.reset(token)

    async def stored(**options):
        if checking.get():
            store.reads += 1
            fault = store.bad.pop(0) if store.bad else store.always
            if fault is not None and store.began is None:
                store.began = time.monotonic()
            if fault == "slow":
                await asyncio.sleep(store.slow)
            elif fault == "failed":
                raise RuntimeError(PRIVATE)
        return await read_item(**options)

    monkeypatch.setattr(admission, "_change", changed)
    monkeypatch.setattr(repository, "read", checked)
    monkeypatch.setattr(container, "read_item", stored)
    return store


def voice_call(endpoint, kind, number=1):
    """A voice call or a simulated caller that has just begun."""
    if kind == "voice":
        socket = endpoint.connect()
        socket.__enter__()
        socket.send_json(endpoint.message(number, actor=f"manager-{number}"))
        ready = socket.receive_json()
        if ready["type"] != "ready":
            socket.__exit__(None, None, None)
            pytest.fail(f"call_not_ready: {ready}")
        return socket, ready
    socket = caller_voice.connect(endpoint)
    socket.__enter__()
    return socket, caller_voice.opened(endpoint, socket, number=number)


def piece(socket):
    """Wait for the next piece of sound."""
    while (data := socket.receive()).get("bytes") is None:
        assert data["type"] != "websocket.close", "call_closed"
        event = json.loads(data["text"])
        assert event["type"] != "error", ("call_ended", event["code"], event["reason"])
    return data["bytes"]


class Writing:
    """A text conversation whose model writes its answer up to one word after the other."""

    REPLY = "Synthetic alpha then bravo then charlie then delta at last."

    def __init__(self, endpoint, turn):
        self.endpoint, self.turn, self.pause = endpoint, turn, None

    def until(self, word, *, fails=False):
        """Go on writing until the answer has reached this word, and stay silent there."""
        pause = SimpleNamespace(
            after=word, reached=asyncio.Event(), go=asyncio.Event(), fails=fails
        )
        self.endpoint.controls["pause"] = pause
        if self.pause is not None:
            self.go()
        self.pause = pause
        return pause

    def go(self):
        async def write():
            self.pause.go.set()

        self.endpoint.client.portal.call(write)

    def reached(self):
        wait_for(self.pause.reached.is_set, timeout=10)

    def events(self, within=10):
        return parse_sse(self.turn.result(timeout=within).text)


@contextmanager
def text_call(endpoint):
    """A running text conversation whose model has written its first words and is silent."""
    writing = Writing(endpoint, None)
    endpoint.controls["reply"] = writing.REPLY
    writing.until("alpha")
    with ThreadPoolExecutor(1) as pool:
        writing.turn = pool.submit(endpoint.post, 1)
        try:
            writing.reached()
            yield writing
        finally:
            endpoint.controls.pop("pause", None)
            if not writing.turn.done():
                writing.go()


def outdated():
    """Let the last confirmed state grow too old to be used again without a read."""
    time.sleep(0.6)


def ended(endpoint, failure):
    """The slot is free again, and the log names this failure once."""
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    wait_for(lambda: slot_events(endpoint))
    assert [event["failure"] for event in slot_events(endpoint)] == [failure]


def ends_after_five_seconds(store):
    elapsed = time.monotonic() - store.began
    assert 4.9 <= elapsed <= 6, elapsed


@pytest.mark.parametrize("fault", ["slow", "failed"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_one_bad_check_leaves_the_whole_answer(endpoint, monkeypatch, kind, fault):
    store = disturbed(endpoint, monkeypatch)
    numbers = itertools.count(1)
    socket, ready = voice_call(endpoint, kind)
    try:
        waits = []
        for number in range(1, 21):
            if number == 3:
                store.bad.append(fault)
            sent = time.monotonic()
            provider_event(endpoint, SOUND)
            piece(socket)
            waits.append(time.monotonic() - sent)
            caller_voice.send(
                socket, ready, next(numbers), "audio.played", audioSequence=number, generation=1
            )
            time.sleep(max(0, 0.1 - waits[-1]))
        assert store.began is not None and not store.bad
        assert len(waits) == 20 and max(waits) < 0.5
        caller_voice.send(socket, ready, next(numbers), "stop")
        assert caller_voice.until(socket, "ended")["code"] == "stopped"
    finally:
        socket.__exit__(None, None, None)
    wait_for(lambda: not authority_slots(endpoint), timeout=10)


@pytest.mark.parametrize("fault", ["slow", "failed"])
@pytest.mark.parametrize("position", [0, 1, 2])
def test_one_bad_check_leaves_the_whole_text(text_endpoint, monkeypatch, position, fault):
    store = disturbed(text_endpoint, monkeypatch)
    store.bad = [None] * position + [fault]
    with text_call(text_endpoint) as writing:
        for word in ("bravo", "charlie", "delta"):
            outdated()
            writing.until(word)
            writing.reached()
        # With the first read, a slow check has used up its limit while the answer is written.
        assert store.began is not None and not store.bad
        writing.go()
        events = writing.events()
    assert events[-1][0] == "text.completed"
    assert "".join(data["text"] for _, data in events if "text" in data).endswith(writing.REPLY)
    assert not authority_slots(text_endpoint)


@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_without_a_successful_check_ends_after_five_seconds(endpoint, monkeypatch, kind):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        store.always = "slow" if kind == "voice" else "failed"
        errors, _ = refusal(socket)
        ends_after_five_seconds(store)
    finally:
        socket.__exit__(None, None, None)
    assert [(error["code"], error["reason"]) for error in errors] == [
        ("upstream_unavailable", "authority_unavailable")
    ]
    ended(endpoint, "state_store")


@pytest.mark.parametrize("fault", ["slow", "failed"])
def test_a_text_call_without_a_successful_check_ends_while_the_model_is_silent(
    text_endpoint, monkeypatch, fault
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = fault
        outdated()
        writing.until("bravo")
        events = writing.events()
        ends_after_five_seconds(store)
    assert events[-1][0] == "error"
    assert (events[-1][1]["code"], events[-1][1]["reason"]) == (
        "upstream_unavailable",
        "authority_unavailable",
    )
    ended(text_endpoint, "state_store")


def test_a_stop_ends_a_text_call_at_once_while_a_check_is_repeated(text_endpoint, monkeypatch):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = "failed"
        outdated()
        writing.until("bravo")
        wait_for(lambda: store.reads >= 2)
        (slot,) = authority_slots(text_endpoint)
        stopped = time.monotonic()

        async def stop():
            text_endpoint.runtime.admission.fence_local(slot.session_id)

        text_endpoint.client.portal.call(stop)
        events = writing.events()
        assert time.monotonic() - stopped < 1
    assert events[-1][0] == "error"
    assert events[-1][1]["reason"] != "authority_unavailable"
    wait_for(lambda: not authority_slots(text_endpoint), timeout=10)


@pytest.mark.parametrize("fault", ["slow", "failed"])
def test_a_voice_call_keeps_the_reason_while_an_agent_works(endpoint, monkeypatch, fault):
    store = disturbed(endpoint, monkeypatch)
    endpoint.controls["blocked"] = True
    with endpoint.connect() as socket:
        try:
            ask_for_work(endpoint, socket)
            wait_for(lambda: any(body.get("stream") for body in endpoint.requests))
            store.always = fault
            errors, _ = refusal(socket)
            ends_after_five_seconds(store)
        finally:
            release_model(endpoint)
    assert [(error["code"], error["reason"]) for error in errors] == [
        ("upstream_unavailable", "authority_unavailable")
    ]
    ended(endpoint, "state_store")


def test_another_failure_of_the_agent_keeps_its_message_while_a_check_is_repeated(
    text_endpoint, monkeypatch
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = "failed"
        outdated()
        writing.until("bravo", fails=True)
        writing.reached()
        wait_for(lambda: store.reads >= 2)
        writing.go()
        events = writing.events()
    assert events[-1][0] == "error"
    assert events[-1][1]["reason"] != "authority_unavailable"
