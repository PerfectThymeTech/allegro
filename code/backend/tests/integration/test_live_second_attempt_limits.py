"""The limits of the second attempt of a voice start (issue 696).

The regression itself is in `test_live_second_attempt.py`, which stays as it was when it failed.
"""

import asyncio
import contextlib
import json
import selectors
from concurrent.futures import CancelledError
from threading import Event
from types import SimpleNamespace

import pytest
from starlette.websockets import WebSocketDisconnect
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosedError, InvalidStatus
from websockets.frames import Close
from websockets.http11 import Response

from caller_runtime.adapters.gpt_live import EVENT_LIMIT, GptLiveProtocol
from caller_runtime.domain.conversation import UNCONFIRMED_PREFIX
from caller_runtime.services.admission import AdmissionError
from tests.contract import test_caller_voice_endpoint as simulated
from tests.contract.test_voice_endpoint import authority_slots, refusal, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import live_started
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_live_second_attempt import PRIVATE, log_entries, refusal_event
from tests.integration.test_live_second_attempt import refuse as refuse
from tests.integration.test_slot_release_failures import released, run, starts_again
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


@pytest.fixture
def short_pause(monkeypatch):
    from caller_runtime.adapters import gpt_live

    monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", 0.01)


@pytest.fixture
def voice_start(admission_case):
    """One start of the adapter on the real admission; each connection follows its script.

    A script names the step that fails (`connect`, `send` or `recv`) and its error, or gives the
    answer of the service. A connection without a script begins the session.
    """
    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, _cache = admission_case
    case = SimpleNamespace(
        service=service,
        container=container,
        clock=clock,
        scripts=[],
        sockets=[],
        times=[],
        calls=[],
        slot=None,
    )
    case.telemetry = Telemetry("caller-runtime", "local")

    class Socket:
        def __init__(self, script):
            self.script, self.closed = script, 0

        async def step(self, name):
            result = self.script.get(name)
            if callable(result):
                result = await result()
            if isinstance(result, BaseException):
                raise result
            return result

        async def send(self, raw):
            self.start = json.loads(raw)
            await self.step("send")

        async def recv(self):
            return await self.step("recv") or live_started(self.start, "sess-case-fixture")

        async def close(self):
            self.closed += 1
            case.times.append(("close", asyncio.get_running_loop().time()))
            await self.step("close")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def connect(url, **options):
        case.times.append(("connect", asyncio.get_running_loop().time()))
        socket = Socket(case.scripts.pop(0) if case.scripts else {})
        case.sockets.append(socket)
        await socket.step("connect")
        return socket

    case.adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=connect,
        telemetry=case.telemetry,
        call_observer=case.calls.append,
    )

    async def start(**options):
        await repository.initialize(now=clock.utc_now(), deadline=deadline())
        case.slot = await service.reserve(permit(1, mode="speech"))
        return await case.adapter.start(
            case.slot, instructions="Synthetic voice instructions", **options
        )

    async def live():
        """The stored progress of the voice attempts."""
        stored = (await repository.read(deadline=deadline())).authority.slots[0]
        return stored.resources["live"]

    def deadline():
        return asyncio.get_running_loop().time() + 1

    case.start, case.live = start, live
    return case


def http(status):
    return InvalidStatus(Response(status, PRIVATE, Headers()))


def broken(code, *, ours):
    """A connection that ended with a close code, sent first by this side or by the service."""
    close = Close(code, PRIVATE)
    return ConnectionClosedError(None if ours else close, close, None if ours else True)


@pytest.mark.parametrize(
    "script",
    [
        {"connect": OSError(PRIVATE)},
        {"connect": http(429)},
        {"connect": http(503)},
        {"send": ConnectionResetError(PRIVATE)},
        {"recv": ConnectionResetError(PRIVATE)},
        {"recv": ConnectionClosedError(None, None)},
        {"recv": broken(1011, ours=False)},
        {"recv": broken(1009, ours=False)},
        {"recv": refusal_event()},
        {"recv": refusal_event("rate_limit_exceeded")},
        {"recv": refusal_event("Not A Code")},
        {"recv": json.dumps({"type": "error"})},
    ],
    ids=[
        "no-connection",
        "http-429",
        "http-503",
        "send-fails",
        "connection-breaks",
        "connection-breaks-without-a-close",
        "service-closes",
        "service-closes-with-1009",
        "refused",
        "too-many-requests",
        "unknown-code",
        "no-code",
    ],
)
def test_a_start_that_fails_before_the_session_begins_gets_a_second_attempt(
    voice_start, short_pause, script
):
    voice_start.scripts.append(script)

    async def scenario():
        session = await voice_start.start()
        assert session.protocol.provider_session_id == "sess-case-fixture"
        first, second = voice_start.sockets
        assert first.closed == ("connect" not in script) and not second.closed
        live = await voice_start.live()
        assert (live.attempted, live.settled) == (2, 1)
        assert live.settlement_ref.startswith(UNCONFIRMED_PREFIX)
        assert live.attempt.provider_session_id == "sess-case-fixture"
        # A start that worked doesn't count as a failed call in the status of the voice service.
        assert voice_start.calls == []
        assert PRIVATE not in json.dumps(voice_start.telemetry.events)

    asyncio.run(scenario())


def changed_answer():
    protocol = GptLiveProtocol(instructions="Synthetic voice instructions", voice="cedar")
    return live_started(protocol.start_event(), "sess-case-fixture")


@pytest.mark.parametrize(
    "script,code",
    [
        ({"connect": http(401)}, "connect_http_401"),
        ({"connect": http(403)}, "connect_http_403"),
        *(
            ({"recv": refusal_event(code)}, "provider_" + code)
            for code in (
                "invalid_api_key",
                "authentication_error",
                "permission_error",
                "permission_denied",
                "unauthorized",
                "forbidden",
            )
        ),
        ({"recv": "not json"}, "invalid_live_event"),
        ({"recv": json.dumps({"type": "session.unknown"})}, "live_not_started"),
        ({"recv": changed_answer()}, "changed_live_configuration"),
        ({"recv": refusal_event("x" * EVENT_LIMIT)}, "invalid_live_message"),
        ({"recv": broken(1002, ours=True)}, "await_started"),
        ({"recv": broken(1007, ours=True)}, "await_started"),
        ({"recv": broken(1009, ours=True)}, "await_started"),
    ],
)
def test_a_refused_sign_in_or_an_invalid_answer_gets_one_attempt(
    voice_start, short_pause, script, code
):
    voice_start.scripts.append(script)

    async def scenario():
        with pytest.raises(PermissionError, match="^live_unavailable$"):
            await voice_start.start()
        assert len(voice_start.sockets) == 1
        live = await voice_start.live()
        assert (live.attempted, live.settled) == (1, 0)
        assert voice_start.calls == [False]
        events = voice_start.telemetry.events
        assert [e["error_code"] for e in events if e["event"] == "test.live.failure"] == [code]
        assert PRIVATE not in json.dumps(events)

    asyncio.run(scenario())


def test_two_refusals_end_the_start_and_free_the_slot(endpoint, refuse, short_pause):
    refuse([refusal_event(), refusal_event("rate_limit_exceeded")])
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-twice"))
        errors, _code = refusal(socket)
    assert [error["code"] for error in errors] == ["upstream_unavailable"]
    assert len(endpoint.provider_sockets) == 2
    assert all(provider.closed for provider in endpoint.provider_sockets)
    (failure,) = log_entries(endpoint, "test.live.failure")
    assert failure["error_code"] == "provider_rate_limit_exceeded"
    assert log_entries(endpoint, "test.admission.failure")
    released(endpoint, failure="live_start", unconfirmed=True)
    starts_again(endpoint, 2, "manager-twice")


def test_the_second_attempt_begins_one_second_after_the_first_connection_is_closed(voice_start):
    voice_start.scripts.append({"recv": refusal_event()})
    asyncio.run(voice_start.start())
    (_, _), (_, closed), (_, again) = voice_start.times
    assert [name for name, _ in voice_start.times] == ["connect", "close", "connect"]
    assert again - closed >= 1


def test_the_voice_of_a_simulated_caller_gets_a_second_attempt(endpoint, refuse, short_pause):
    refuse([refusal_event()])
    with simulated.connect(endpoint) as socket:
        ready = simulated.opened(endpoint, socket)
        assert len(endpoint.provider_sockets) == 2 and endpoint.provider_sockets[0].closed
        simulated.send(socket, ready, 1, "stop")
        assert simulated.until(socket, "ended")
    simulated.released(endpoint)
    assert simulated.logged(endpoint) == ("success", "stopped")


@pytest.fixture
def during_pause(monkeypatch):
    """Run a step at the moment of the pause instead of waiting for it."""
    from caller_runtime.adapters import gpt_live

    pause, original, steps = 0.0123, asyncio.sleep, []

    async def sleep(delay, *arguments):
        if delay == pause and steps:
            await steps.pop(0)()
        else:
            await original(delay, *arguments)

    monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", pause)
    monkeypatch.setattr(asyncio, "sleep", sleep)
    return steps.append


async def never():
    await asyncio.Event().wait()


@pytest.mark.parametrize(
    "limit",
    ["pause-too-long", "close-fails", "close-hangs", "call-ends", "attempt-not-recorded"],
)
def test_no_second_attempt_if_it_would_be_late_or_unsafe(
    voice_start, during_pause, monkeypatch, limit
):
    from caller_runtime.adapters import gpt_live

    script = {"recv": refusal_event()}
    voice_start.scripts.append(script)
    reached = []

    async def call_ends():
        # It would wait forever if the start kept the call's lock during the pause.
        slot = voice_start.slot
        await voice_start.service.mark_terminal(slot.session_id, slot.owner_epoch)
        reached.append(limit)

    async def store_fails():
        voice_start.container.failure = 503
        reached.append(limit)

    if limit == "pause-too-long":
        monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", 11.0)
    elif limit == "close-fails":
        script["close"] = OSError(PRIVATE)
    elif limit == "close-hangs":
        script["close"] = never
    else:
        during_pause(call_ends if limit == "call-ends" else store_fails)

    async def scenario():
        with pytest.raises(PermissionError, match="^live_unavailable$"):
            await voice_start.start()

    asyncio.run(scenario())
    assert reached == ([limit] if limit in {"call-ends", "attempt-not-recorded"} else [])
    (only,) = voice_start.sockets
    assert only.closed
    assert voice_start.calls == [False]
    events = voice_start.telemetry.events
    assert [e["error_code"] for e in events if e["event"] == "test.live.failure"] == [
        "provider_model_not_deployed"
    ]
    assert PRIVATE not in json.dumps(events)


def test_no_second_attempt_if_the_begun_session_cannot_be_recorded(
    voice_start, short_pause, monkeypatch
):
    async def unavailable(intent, *, provider_session_id):
        raise AdmissionError("authority_unavailable")

    monkeypatch.setattr(voice_start.service, "bind_live_session", unavailable)
    with pytest.raises(PermissionError, match="^authority_unavailable$"):
        asyncio.run(voice_start.start())
    (only,) = voice_start.sockets
    assert only.closed and voice_start.calls == [False]


class JumpingClock(selectors.DefaultSelector):
    """The time of an event loop that jumps to the next timer instead of waiting for it."""

    now = 0.0

    def select(self, timeout=None):
        self.now += timeout or 0
        return super().select(0)

    def loop(self):
        loop = asyncio.SelectorEventLoop(self)
        loop.time = lambda: self.now
        return loop


def test_both_attempts_share_the_ten_seconds_of_one_start(voice_start):
    async def refused_late():
        await asyncio.sleep(4)
        return refusal_event()

    # With ten seconds of its own, the second attempt would end after 15.
    voice_start.scripts.extend([{"recv": refused_late}, {"recv": never}])

    async def scenario():
        began = asyncio.get_running_loop().time()
        with pytest.raises(PermissionError, match="^live_unavailable$"):
            await voice_start.start()
        return asyncio.get_running_loop().time() - began

    elapsed = asyncio.run(scenario(), loop_factory=JumpingClock().loop)
    assert elapsed == pytest.approx(10, abs=0.01)
    assert len(voice_start.sockets) == 2 and voice_start.sockets[1].closed
    failures = [e for e in voice_start.telemetry.events if e["event"] == "test.live.failure"]
    assert [(e["error_class"], e["error_code"]) for e in failures] == [
        ("TimeoutError", "await_started")
    ]


@pytest.mark.parametrize("moment", ["pause", "second-attempt"])
def test_a_start_cancelled_on_the_way_closes_its_connections_and_frees_the_slot(
    endpoint, refuse, during_pause, live_case, monkeypatch, moment
):
    refuse([refusal_event()])
    cancelled = []

    async def cancel():
        task = asyncio.current_task()
        cancelled.append(task)
        task.cancel()
        await never()

    if moment == "pause":
        during_pause(cancel)
    else:
        socket_type = type(live_case[3])
        original = socket_type.recv

        async def recv(self):
            if len(endpoint.provider_sockets) == 2 and not cancelled:
                await cancel()
            return await original(self)

        monkeypatch.setattr(socket_type, "recv", recv)
    with (
        contextlib.suppress(WebSocketDisconnect, asyncio.CancelledError, CancelledError),
        endpoint.connect() as socket,
    ):
        socket.send_json(endpoint.message(1, actor="manager-cancel"))
        while True:
            socket.receive_json()
    assert len(cancelled) == 1
    wait_for(lambda: not authority_slots(endpoint), timeout=30)
    entries = log_entries(endpoint, "test.live.second_attempt", "test.live.failure")
    assert [(entry["event"], entry["outcome"]) for entry in entries] == (
        [] if moment == "pause" else [("test.live.second_attempt", "failure")]
    )
    assert len(endpoint.provider_sockets) == (1 if moment == "pause" else 2)
    assert all(provider.closed for provider in endpoint.provider_sockets)
    starts_again(endpoint, 2, "manager-cancel")


@pytest.mark.parametrize("stored", [True, False], ids=["stored", "not-stored"])
def test_nothing_is_sent_if_the_second_write_is_unknown_and_the_slot_is_freed(
    endpoint, refuse, during_pause, monkeypatch, stored
):
    container = endpoint.repository._container
    replace, read = container.replace_item, container.read_item
    outage = []

    async def store_fails():
        outage.append("begins")

    async def unknown(*arguments, **options):
        if outage == ["begins"]:
            outage.append("unknown")
            if stored:
                await replace(*arguments, **options)
            raise RuntimeError("synthetic unknown write")
        if outage:
            raise RuntimeError("synthetic store outage")
        return await replace(*arguments, **options)

    async def unreadable(**options):
        if "unknown" in outage:
            raise RuntimeError("synthetic store outage")
        return await read(**options)

    monkeypatch.setattr(container, "replace_item", unknown)
    monkeypatch.setattr(container, "read_item", unreadable)
    during_pause(store_fails)
    refuse([refusal_event()])
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-unknown"))
        errors, _code = refusal(socket)
    assert [error["code"] for error in errors] == ["upstream_unavailable"]
    assert outage == ["begins", "unknown"]
    (only,) = endpoint.provider_sockets
    assert only.closed and [event["type"] for event in only.sent] == ["session.start"]
    (held,) = held_slots(container)
    # Only the write of the second attempt settles the first one.
    assert (held["resources"]["live"]["settled"] > 0) is stored
    outage.clear()

    def freed():
        run(endpoint, endpoint.runtime.sweep_slots)
        return not authority_slots(endpoint)

    endpoint.clock.advance(20)
    wait_for(freed, timeout=30)
    assert len(endpoint.provider_sockets) == 1
    starts_again(endpoint, 2, "manager-unknown")


@pytest.mark.parametrize(
    "end, failure", [("call-ends", "live_start"), ("start-cancelled", "browser")]
)
def test_a_second_attempt_that_is_stored_but_never_sent_frees_the_slot(
    endpoint, refuse, short_pause, monkeypatch, end, failure
):
    container = endpoint.repository._container
    replace = container.replace_item
    ended = []

    async def write(*arguments, **options):
        written = await replace(*arguments, **options)
        slots = held_slots(container)
        if not ended and slots and slots[0]["resources"]["live"]["settled"]:
            # The second attempt is stored, and `begin_attempt` hasn't returned it yet.
            ended.append(end)
            if end == "call-ends":
                endpoint.runtime.admission.fence_local(slots[0]["sessionId"])
            else:
                (start,) = endpoint.runtime._starting
                start.cancel()
                # The cancellation arrives before the write is confirmed.
                await asyncio.sleep(0)
        return written

    monkeypatch.setattr(container, "replace_item", write)
    refuse([refusal_event()])
    with (
        contextlib.suppress(WebSocketDisconnect, asyncio.CancelledError, CancelledError),
        endpoint.connect() as socket,
    ):
        socket.send_json(endpoint.message(1, actor="manager-unsent"))
        while True:
            socket.receive_json()
    assert ended == [end]
    # Nothing of the second attempt was sent, so no end is missing that the log would report.
    released(endpoint, failure=failure, unconfirmed=False)
    assert not log_entries(endpoint, "test.live.second_attempt")
    (only,) = endpoint.provider_sockets
    assert only.closed and [event["type"] for event in only.sent] == ["session.start"]
    starts_again(endpoint, 2, "manager-unsent")


def test_a_second_attempt_that_is_refused_before_it_is_sent_has_no_entry(
    endpoint, refuse, short_pause, monkeypatch
):
    from caller_runtime.services.admission import TestAdmissionService

    begin = TestAdmissionService.begin_attempt

    async def begin_and_end(service, session_id, *arguments, **options):
        intent = await begin(service, session_id, *arguments, **options)
        if options.get("replaces") is not None:
            # The call ends after the second attempt is returned and before it is sent.
            service.fence_local(session_id)
        return intent

    monkeypatch.setattr(TestAdmissionService, "begin_attempt", begin_and_end)
    refuse([refusal_event()])
    with contextlib.suppress(WebSocketDisconnect), endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-refused"))
        while True:
            socket.receive_json()
    wait_for(lambda: not authority_slots(endpoint), timeout=30)
    assert not log_entries(endpoint, "test.live.second_attempt")
    (only,) = endpoint.provider_sockets
    assert only.closed and [event["type"] for event in only.sent] == ["session.start"]
    starts_again(endpoint, 2, "manager-refused")


def test_a_page_closed_during_the_pause_is_noticed_after_the_start(endpoint, refuse, during_pause):
    pausing, closed = Event(), Event()

    async def close():
        pausing.set()
        await asyncio.to_thread(closed.wait, 10)

    during_pause(close)
    refuse([refusal_event()])
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-left"))
        assert pausing.wait(timeout=10)
        socket.close(1000)
        closed.set()
        wait_for(lambda: len(endpoint.provider_sockets) == 2, timeout=10)
        # The short session that nobody hears ends without anything else from the page.
        wait_for(lambda: not authority_slots(endpoint), timeout=30)
        assert all(provider.closed for provider in endpoint.provider_sockets)
    (entry,) = log_entries(endpoint, "test.live.second_attempt", "test.live.failure")
    assert (entry["event"], entry["outcome"]) == ("test.live.second_attempt", "success")
    starts_again(endpoint, 2, "manager-left")


def held_slots(container):
    (authority,) = container.records.values()
    return authority["slots"]


@pytest.mark.parametrize("refused", [0, 1])
def test_a_call_that_breaks_after_it_began_opens_no_other_connection(
    endpoint, refuse, short_pause, refused
):
    refuse([refusal_event()] * refused)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-broken"))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        provider = endpoint.provider_sockets[-1]

        async def lose():
            async def lost():
                raise ConnectionResetError("synthetic connection lost")

            provider.recv = lost
            # Wakes the pending read; the connection then fails for every later read.
            await provider.events.put("{}")

        run(endpoint, lose)
        errors, _code = refusal(socket)
    assert errors
    released(endpoint, failure="live_connection", unconfirmed=True)
    assert len(endpoint.provider_sockets) == refused + 1


REFUSED = ("ValueError", "provider_model_not_deployed")


@pytest.mark.parametrize(
    ("scripts", "expected"),
    [
        ([], []),
        ([{"recv": refusal_event()}], [("test.live.second_attempt", "success", *REFUSED)]),
        (
            [{"connect": http(503)}, {"recv": refusal_event()}],
            [
                ("test.live.failure", "failure", *REFUSED),
                ("test.live.second_attempt", "failure", "InvalidStatus", "connect_http_503"),
            ],
        ),
        (
            [{"recv": refusal_event("invalid_api_key")}],
            [("test.live.failure", "failure", "ValueError", "provider_invalid_api_key")],
        ),
    ],
    ids=["worked-at-once", "second-worked", "both-failed", "no-second"],
)
def test_the_log_names_each_start_that_needed_the_second_attempt(
    voice_start, short_pause, scripts, expected
):
    voice_start.scripts.extend(scripts)
    began = not expected or expected[-1][1] == "success"

    async def scenario():
        with contextlib.nullcontext() if began else pytest.raises(PermissionError):
            await voice_start.start()

    asyncio.run(scenario())
    events = voice_start.telemetry.events
    entries = [event for event in events if event["event"].startswith("test.live.")]
    assert [
        (entry["event"], entry["outcome"], entry["error_class"], entry["error_code"])
        for entry in entries
    ] == expected
    assert all(entry["severity"] == "WARNING" and entry["kind"] == "voice" for entry in entries)
    assert PRIVATE not in json.dumps(events)
