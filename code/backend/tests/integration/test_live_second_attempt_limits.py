"""The limits of the second attempt of a voice start (issue 696).

The regression itself is in `test_live_second_attempt.py`, which stays as it was when it failed.
"""

import asyncio
import json
from types import SimpleNamespace

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosedError, InvalidStatus
from websockets.frames import Close
from websockets.http11 import Response

from caller_runtime.adapters.gpt_live import EVENT_LIMIT, GptLiveProtocol
from caller_runtime.domain.conversation import UNCONFIRMED_PREFIX
from tests.contract import test_caller_voice_endpoint as simulated
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import refusal
from tests.doubles import live_started
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_live_second_attempt import PRIVATE, log_entries, refusal_event
from tests.integration.test_live_second_attempt import refuse as refuse
from tests.integration.test_slot_release_failures import released, starts_again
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

    service, repository, _container, clock, permit, _cache = admission_case
    case = SimpleNamespace(
        service=service, clock=clock, scripts=[], sockets=[], times=[], calls=[], slot=None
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

    async def start():
        await repository.initialize(now=clock.utc_now(), deadline=deadline())
        case.slot = await service.reserve(permit(1, mode="speech"))
        return await case.adapter.start(case.slot, instructions="Synthetic voice instructions")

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
