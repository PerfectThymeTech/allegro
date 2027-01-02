"""One slow or failed check of the stored state doesn't end a running call (issue 709).

The composed runtime runs with controlled doubles and a clock that follows real time. The store is
disturbed only where a check reads it: starts, writes and the heartbeat always get their answer.
"""

import asyncio
import base64
import itertools
import json
import time
from contextvars import ContextVar
from types import SimpleNamespace

import pytest

from tests.contract import test_caller_voice_endpoint as caller_voice
from tests.contract.test_voice_endpoint import (
    authority_slots,
    provider_event,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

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
