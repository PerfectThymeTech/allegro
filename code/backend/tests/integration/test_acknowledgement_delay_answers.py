"""What a voice start does with each answer to its wait before "let me check" (issue 704).

The regression itself is in `test_acknowledgement_delay.py`, which stays as it was when it failed.
"""

import json

import pytest

from caller_runtime.adapters.gpt_live import GptLiveProtocol
from tests.contract import test_caller_voice_endpoint as simulated
from tests.contract.test_voice_endpoint import (
    authority_slots,
    greeting_events,
    next_event,
    refusal,
    wait_for,
    wait_for_failed_greeting,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import live_started
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_live_second_attempt import log_entries
from tests.integration.test_live_second_attempt_limits import short_pause as short_pause
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

DELAY = "acknowledgement_delay_ms"
PRIVATE = "Synthetic private detail"


def refused(**detail):
    """The service refuses a start; each keyword is a field of its error."""
    raw = json.dumps({"type": "error", "error": {"message": PRIVATE} | detail})
    return lambda start: raw


def begun(**delegation):
    """The service begins the session and reports this delegation instead of the one asked for."""

    def answer(start):
        event = json.loads(live_started(start, "sess-case-fixture"))
        event["session"]["delegation"] = {"type": "client"} | delegation
        return json.dumps(event)

    return answer


NAMED = refused(type="invalid_request_error", param=f"session.delegation.{DELAY}")
UNNAMED = refused(type="invalid_request_error", code="invalid_value")


@pytest.fixture
def answers(live_case, monkeypatch):
    """Script how the voice service answers the next starts; then it confirms what is asked for."""
    socket_type = type(live_case[3])
    send, recv = socket_type.send, socket_type.recv
    left = []

    async def scripted_send(self, raw):
        event = json.loads(raw)
        if event["type"] == "session.start" and left:
            self.start = event
            self.sent.append(event)
            await self.events.put(left.pop(0)(event))
        else:
            await send(self, raw)

    async def scripted_recv(self):
        event = await recv(self)
        if isinstance(event, Exception):
            raise event
        return event

    monkeypatch.setattr(socket_type, "send", scripted_send)
    monkeypatch.setattr(socket_type, "recv", scripted_recv)
    return lambda *scripts: left.extend(scripts)


def asked(sockets):
    """The wait that each attempt asked for."""
    return [socket.sent[0]["session"]["delegation"].get(DELAY) for socket in sockets]


def call(endpoint, number):
    """One call that begins and ends as normal; return what each of its attempts asked for."""
    before, greeted = len(endpoint.provider_sockets), len(greeting_events(endpoint))
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(number))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        wait_for_failed_greeting(endpoint, sessions=greeted + 1)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    return asked(endpoint.provider_sockets[before:])


def failed_call(endpoint, number):
    """One call that the service doesn't begin; return what each of its attempts asked for."""
    before = len(endpoint.provider_sockets)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(number))
        errors, _code = refusal(socket)
    assert [error["code"] for error in errors] == ["upstream_unavailable"]
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    return asked(endpoint.provider_sockets[before:])


@pytest.mark.parametrize(
    "answer,attempts,next_call",
    [
        (begun(**{DELAY: 800}), [800], [800]),
        (begun(), [800], [800]),
        (begun(**{DELAY: 0}), [800], [800]),
        (NAMED, [800, None], [None]),
        (UNNAMED, [800, None], [None]),
    ],
    ids=["confirmed", "left-out", "another-time", "refused-by-name", "refused-without-a-name"],
)
def test_a_call_begins_whatever_the_service_answers(
    endpoint, answers, short_pause, answer, attempts, next_call
):
    answers(answer)
    assert call(endpoint, 1) == attempts
    assert call(endpoint, 2) == next_call


OTHER_CODES = [
    "model_not_deployed",
    "ModelNotDeployed",
    "model_not_found",
    "ModelNotFound",
    "deployment_not_found",
    "DeploymentNotFound",
    "rate_limit_exceeded",
    "RateLimitExceeded",
    "rate_limit_reached",
    "RateLimitReached",
    "too_many_requests",
    "TooManyRequests",
    "insufficient_quota",
    "InsufficientQuota",
    "quota_exceeded",
    "QuotaExceeded",
    "server_error",
    "ServerError",
    "internal_error",
    "InternalError",
    "internal_server_error",
    "InternalServerError",
    "service_unavailable",
    "ServiceUnavailable",
    "invalid_api_key",
    "InvalidApiKey",
    "authentication_error",
    "AuthenticationError",
    "permission_error",
    "PermissionError",
    "permission_denied",
    "PermissionDenied",
    "unauthorized",
    "Unauthorized",
    "forbidden",
    "Forbidden",
]
INVALID = {"type": "invalid_request_error"}


@pytest.mark.parametrize(
    "detail,because_of_the_wait",
    [
        ({"param": DELAY}, True),
        ({"code": "something_else", "message": f"Unknown parameter: '{DELAY}'."}, True),
        ({"param": f"session.delegation.{DELAY}", "code": "forbidden"}, True),
        (INVALID, True),
        (INVALID | {"param": "session.delegation"}, True),
        (INVALID | {"param": None, "code": None}, True),
        ({"code": "unknown_parameter"}, True),
        ({"code": "UnsupportedParameter"}, True),
        ({"code": "BadRequest"}, True),
        (INVALID | {"param": "session.audio.output.voice"}, False),
        *((INVALID | {"code": code}, False) for code in OTHER_CODES),
        ({"code": "something_else"}, False),
        ({"code": 400, "param": ["session"], "message": None}, False),
        ({}, False),
    ],
)
def test_an_error_names_the_wait_or_another_reason(detail, because_of_the_wait):
    error = json.dumps({"type": "error", "error": {"message": PRIVATE} | detail})
    for asks in (True, False):
        protocol = GptLiveProtocol(
            instructions="Synthetic", voice="marin", acknowledgement_delay=asks
        )
        with pytest.raises(ValueError):
            protocol.accept(error)
        # An attempt without the wait can't be refused because of it.
        assert protocol.delay_refused is (asks and because_of_the_wait)


@pytest.mark.parametrize(
    "answer",
    [
        refused(type="invalid_request_error", param="session.audio.output.voice"),
        refused(code="rate_limit_exceeded"),
        refused(code="something_else"),
        lambda start: ConnectionResetError(PRIVATE),
    ],
    ids=["another-part", "known-code", "unknown-form", "broken-connection"],
)
def test_a_start_refused_for_another_reason_keeps_the_wait_once_it_was_accepted(
    endpoint, answers, short_pause, answer
):
    answers(answer)
    assert call(endpoint, 1) == [800, None]
    assert call(endpoint, 2) == [800]
    answers(answer)
    assert call(endpoint, 3) == [800, 800]


@pytest.mark.parametrize(
    "answer",
    [
        refused(code="something_else", message=f"Unknown parameter: '{DELAY}'."),
        refused(code="forbidden", param=f"session.delegation.{DELAY}"),
    ],
    ids=["only-in-the-text", "with-a-sign-in-code"],
)
def test_a_refusal_that_names_the_wait_turns_it_off(endpoint, answers, short_pause, answer):
    answers(answer)
    assert call(endpoint, 1) == [800, None]
    assert call(endpoint, 2) == [None]


def test_a_refusal_turns_the_wait_off_after_an_earlier_acceptance(endpoint, answers, short_pause):
    assert call(endpoint, 1) == [800]
    answers(NAMED)
    assert call(endpoint, 2) == [800, None]
    assert call(endpoint, 3) == [None]


@pytest.mark.parametrize(
    "script,attempts",
    [([NAMED], [800]), ([NAMED, refused(code="server_error")], [800, None])],
    ids=["too-little-time", "second-attempt-fails"],
)
def test_a_start_that_fails_after_the_refusal_still_turns_the_wait_off(
    endpoint, answers, short_pause, monkeypatch, script, attempts
):
    from caller_runtime.adapters import gpt_live

    if len(attempts) == 1:
        monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", 11.0)
    answers(*script)
    assert failed_call(endpoint, 1) == attempts
    assert call(endpoint, 2) == [None]


def test_two_starts_refused_at_the_same_time_both_begin(
    endpoint, live_case, short_pause, monkeypatch
):
    socket_type = type(live_case[3])
    send, waiting = socket_type.send, []

    async def both_refused(self, raw):
        """Answer the first two starts only when both have arrived."""
        event = json.loads(raw)
        if event["type"] != "session.start" or len(waiting) == 2:
            return await send(self, raw)
        self.sent.append(event)
        waiting.append(self)
        if len(waiting) == 2:
            for socket in waiting:
                await socket.events.put(NAMED(event))

    monkeypatch.setattr(socket_type, "send", both_refused)
    with endpoint.connect() as one, endpoint.connect() as other:
        one.send_json(endpoint.message(1, actor="manager-one"))
        other.send_json(endpoint.message(2, actor="manager-other"))
        ready = [socket.receive_json() for socket in (one, other)]
        assert [event["type"] for event in ready] == ["ready", "ready"], ready
        assert asked(endpoint.provider_sockets) == [800, 800, None, None]
        wait_for_failed_greeting(endpoint, sessions=2)
        for socket, event in zip((one, other), ready, strict=True):
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": event["sessionId"]})
            assert next_event(socket, "ended")["code"] == "stopped"
    wait_for(lambda: not authority_slots(endpoint), timeout=10)


@pytest.mark.parametrize("runtime", ["first", "restarted"])
def test_a_new_runtime_asks_again(endpoint, answers, short_pause, runtime):
    """Each case has its own runtime in the same process, and the first one ends refused."""
    answers(NAMED)
    assert call(endpoint, 1) == [800, None]
    assert call(endpoint, 2) == [None]


def test_a_simulated_caller_follows_the_same_rules_and_shares_what_was_learned(
    endpoint, answers, short_pause
):
    answers(NAMED)
    with simulated.connect(endpoint) as socket:
        ready = simulated.opened(endpoint, socket)
        simulated.send(socket, ready, 1, "stop")
        assert simulated.until(socket, "ended")
    simulated.released(endpoint)
    assert asked(endpoint.provider_sockets) == [800, None]
    assert call(endpoint, 2) == [None]


def test_a_time_that_the_service_reports_unasked_is_accepted(endpoint, answers, short_pause):
    answers(NAMED, begun(**{DELAY: 0}))
    assert call(endpoint, 1) == [800, None]


def changed(**parts):
    """The service begins the session with other parts than the ones asked for."""

    def answer(start):
        event = json.loads(live_started(start, "sess-case-fixture"))
        event["session"] |= parts
        return json.dumps(event)

    return answer


@pytest.mark.parametrize(
    "answer",
    [
        changed(audio={"output": {"voice": "cedar"}}),
        changed(model="another-model"),
        changed(instructions="Another text"),
        begun(type="server"),
        begun(another_setting=1),
    ],
    ids=["voice", "model", "text", "delegation", "another-setting"],
)
def test_any_other_change_still_ends_the_start_after_one_attempt(
    endpoint, answers, short_pause, answer
):
    answers(answer)
    assert failed_call(endpoint, 1) == [800]
    # It says nothing about the wait.
    answers(refused(code="server_error"))
    assert call(endpoint, 2) == [800, None]


@pytest.mark.parametrize(
    "answer,code",
    [
        (NAMED, "refused"),
        (UNNAMED, "refused"),
        (begun(), "unconfirmed"),
        (begun(**{DELAY: 0}), "unconfirmed"),
        (begun(**{DELAY: PRIVATE}), "unconfirmed"),
    ],
    ids=["by-name", "without-a-name", "left-out", "another-time", "not-a-time"],
)
def test_the_log_shows_what_the_service_did_with_the_wait(
    endpoint, answers, short_pause, answer, code
):
    answers(answer)
    call(endpoint, 1)
    (entry,) = log_entries(endpoint, "test.live.acknowledgement_delay")
    assert (entry["severity"], entry["kind"]) == ("WARNING", "voice")
    assert (entry["outcome"], entry["error_code"]) == ("failure", code)
    assert "error_class" not in entry
    # The entries about the start itself stay as they are, and the call began.
    repeated = log_entries(endpoint, "test.live.second_attempt")
    assert [event["outcome"] for event in repeated] == (["success"] if code == "refused" else [])
    assert not log_entries(endpoint, "test.live.failure")
    # After a refusal nothing is asked for, so there is nothing to report.
    answers(answer if code == "unconfirmed" else begun())
    call(endpoint, 2)
    entries = log_entries(endpoint, "test.live.acknowledgement_delay")
    assert [event["error_code"] for event in entries] == (
        [code] if code == "refused" else [code, code]
    )
    assert PRIVATE not in json.dumps(endpoint.client.app.state.telemetry.events)


def test_the_log_shows_a_refusal_also_if_the_start_fails(endpoint, answers, short_pause):
    answers(NAMED, refused(code="server_error"))
    failed_call(endpoint, 1)
    (entry,) = log_entries(endpoint, "test.live.acknowledgement_delay")
    assert entry["error_code"] == "refused"
    (failure,) = log_entries(endpoint, "test.live.failure")
    assert failure["error_code"] == "provider_server_error"


def test_the_log_says_nothing_about_the_wait_if_nothing_happened_to_it(
    endpoint, answers, short_pause
):
    call(endpoint, 1)
    answers(refused(code="server_error"))
    call(endpoint, 2)
    answers(changed(model="another-model"))
    failed_call(endpoint, 3)
    answers(begun(type="server"))
    failed_call(endpoint, 4)
    assert not log_entries(endpoint, "test.live.acknowledgement_delay")


def test_an_entry_that_cannot_be_written_does_not_stop_the_call(
    endpoint, answers, short_pause, monkeypatch
):
    def broken(*arguments, **options):
        raise RuntimeError(PRIVATE)

    monkeypatch.setattr(endpoint.client.app.state.telemetry, "diagnostic", broken)
    answers(begun(), NAMED)
    assert call(endpoint, 1) == [800]
    assert call(endpoint, 2) == [800, None]
