"""A conversation goes on with another model, or ends in an orderly way (issue 740)."""

import asyncio
import contextlib
import json
import time
from concurrent.futures import CancelledError
from datetime import timedelta

import httpx2
import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.adapters import foundry_text
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.model_health import ModelHealth
from tests.contract.test_text_endpoint import endpoint as text_endpoint  # noqa: F401
from tests.contract.test_voice_endpoint import (
    authority_slots,
    greeting_events,
    next_event,
    provider_event,
    refusal,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import model_capped, model_reply, parse_sse
from tests.integration.test_conversation import (
    reviewed_runtime_options as one_model_options,  # noqa: F401
)
from tests.integration.test_live_second_attempt import PRIVATE, log_entries, refusal_event
from tests.integration.test_live_second_attempt import refuse as refuse
from tests.integration.test_live_second_attempt_limits import JumpingClock, never
from tests.integration.test_live_second_attempt_limits import short_pause as short_pause
from tests.integration.test_live_second_attempt_limits import voice_start as voice_start
from tests.integration.test_slot_release_failures import released, starts_again
from tests.integration.test_text_models import FAST, MODES, STRONG
from tests.integration.test_text_models import talk as talk
from tests.integration.test_voice_session_end import (
    caller_says,
    end_events,
    forwarded,
    outcome,
    said,
    settle,
    speak,
    start,
)
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

OTHER = "other-voice-fixture"


@pytest.fixture
def reviewed_runtime_options(one_model_options):  # noqa: F811
    """An environment with both voice models."""
    return one_model_options | {
        "live_other_deployment": OTHER,
        "live_other_model": "gpt-live-1.2",
    }


@pytest.fixture
def other():
    from caller_runtime.adapters.gpt_live import LiveVoice

    return LiveVoice(OTHER, "gpt-live-1.2", "Synthetic other instructions")


def alerts(endpoint):
    return [entry["reason_code"] for entry in log_entries(endpoint, "test.alert")]


def voices(sockets):
    """The voice model that each connection asked for."""
    return [socket.start["session"]["model"] for socket in sockets]


def test_a_call_begins_with_the_other_voice_after_two_refusals(
    endpoint, refuse, short_pause, text_execution_case
):
    controls = text_execution_case[4]
    controls["greeting"] = "Hello"
    refuse([refusal_event(), refusal_event("rate_limit_exceeded")])
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready", ready
        wait_for(lambda: greeting_events(endpoint))
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        next_event(socket, "ended")
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    starts = [provider.sent[0]["session"] for provider in endpoint.provider_sockets]
    assert [start["model"] for start in starts] == ["gpt-live-1", "gpt-live-1", OTHER]
    # Each voice model hears its own words for the same instructions.
    assert "<|SpawnThinking|>" in starts[0]["instructions"]
    assert "<|SpawnThinking|>" not in starts[2]["instructions"]
    assert starts[0]["audio"] == starts[2]["audio"]
    assert len(controls["greeting_requests"]) == 1 == len(greeting_events(endpoint))
    (entry,) = log_entries(endpoint, "test.model.replaced")
    assert (entry["error_code"], entry["kind"]) == ("voice_failed", "voice")
    assert PRIVATE not in json.dumps(endpoint.client.app.state.telemetry.events)


REFUSED = {"recv": refusal_event()}
SIGN_IN = {"recv": refusal_event("invalid_api_key")}
INVALID = {"recv": "not json"}


@pytest.mark.parametrize(
    "scripts, asked, logged",
    [
        ([REFUSED], ["gpt-live-1"] * 2, ["second_attempt success"]),
        ([SIGN_IN], ["gpt-live-1"], ["failure provider_invalid_api_key"]),
        ([INVALID], ["gpt-live-1"], ["failure invalid_live_event"]),
        (
            [REFUSED, SIGN_IN],
            ["gpt-live-1"] * 2,
            ["failure provider_invalid_api_key", "second_attempt failure"],
        ),
        (
            [REFUSED, REFUSED],
            ["gpt-live-1", "gpt-live-1", OTHER],
            ["second_attempt failure", "replaced voice_failed"],
        ),
        (
            [REFUSED, REFUSED, {"recv": refusal_event("rate_limit_exceeded")}],
            ["gpt-live-1", "gpt-live-1", OTHER],
            [
                "failure provider_rate_limit_exceeded",
                "second_attempt failure",
                "replaced voice_failed",
            ],
        ),
    ],
    ids=["second-works", "sign-in", "invalid", "then-sign-in", "other-works", "none-works"],
)
def test_the_other_voice_follows_only_after_two_refusals(
    voice_start, short_pause, other, scripts, asked, logged
):
    voice_start.scripts.extend(scripts)
    begins = len(asked) > len(scripts)

    async def scenario():
        with contextlib.nullcontext() if begins else pytest.raises(PermissionError):
            session = await voice_start.start(other=other)
            assert session.model == (other.model if len(asked) == 3 else "gpt-live-1")
        live = await voice_start.live()
        # Each new attempt settles the one before.
        assert (live.attempted, live.settled) == (len(asked), len(asked) - 1)

    asyncio.run(scenario())
    assert voices(voice_start.sockets) == asked
    assert all(socket.closed for socket in voice_start.sockets[: -1 if begins else None])
    assert voice_start.calls == ([] if begins else [False])
    events = [
        event
        for event in voice_start.telemetry.events
        if event["event"].startswith(("test.live.", "test.model."))
    ]
    assert [
        event["event"].rpartition(".")[2]
        + " "
        + event["outcome" if event["event"] == "test.live.second_attempt" else "error_code"]
        for event in events
    ] == logged
    assert PRIVATE not in json.dumps(events)


def test_all_three_attempts_share_the_ten_seconds_of_one_start(voice_start, other):
    async def refused_late():
        await asyncio.sleep(3)
        return refusal_event()

    voice_start.scripts.extend([{"recv": refused_late}, {"recv": refused_late}, {"recv": never}])

    async def scenario():
        began = asyncio.get_running_loop().time()
        with pytest.raises(PermissionError, match="^live_unavailable$"):
            await voice_start.start(other=other)
        return asyncio.get_running_loop().time() - began

    elapsed = asyncio.run(scenario(), loop_factory=JumpingClock().loop)
    assert elapsed == pytest.approx(10, abs=0.01)
    assert len(voice_start.sockets) == 3
    assert all(socket.closed for socket in voice_start.sockets)


def test_the_other_voice_can_still_begin_in_the_last_second(voice_start, other):
    """Only the repeated start waits a second, so only that one needs it."""

    async def refused_late():
        await asyncio.sleep(4.3)
        return refusal_event()

    voice_start.scripts.extend([{"recv": refused_late}] * 2)

    async def scenario():
        return await voice_start.start(other=other)

    session = asyncio.run(scenario(), loop_factory=JumpingClock().loop)
    assert session.model == other.model


def test_a_caller_who_hangs_up_during_the_third_start_leaves_a_free_place(
    endpoint, refuse, short_pause, live_case, monkeypatch
):
    refuse([refusal_event(), refusal_event()])
    socket_type = type(live_case[3])
    original, cancelled = socket_type.recv, []

    async def recv(self):
        if len(endpoint.provider_sockets) == 3 and not cancelled:
            task = asyncio.current_task()
            cancelled.append(task)
            task.cancel()
            await never()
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
    assert len(endpoint.provider_sockets) == 3
    assert all(provider.closed for provider in endpoint.provider_sockets)
    starts_again(endpoint, 2, "manager-cancel")


@pytest.mark.parametrize(
    "changes",
    [
        {"live_other_model": None},
        {"live_other_deployment": None},
        {"live_other_deployment": "gpt-live-1"},
        {"live_other_deployment": "reasoning-fixture"},
    ],
    ids=["no-model", "no-deployment", "same-voice", "text-model"],
)
def test_another_voice_needs_a_deployment_of_its_own_and_its_model(
    reviewed_runtime_options, changes
):
    from caller_runtime.composition import RuntimeOptions

    assert RuntimeOptions(**reviewed_runtime_options).live_other_deployment == OTHER
    with pytest.raises(ValueError):
        RuntimeOptions(**(reviewed_runtime_options | changes))


@pytest.fixture
def anyio_backend():
    return "asyncio"


LATE = "Synthetic late words"


@pytest.fixture
def faults(talk, monkeypatch):
    """What each text model does wrong, and which models were asked, in order."""
    # Long enough for the first request of a new process, which also loads the client library.
    monkeypatch.setattr(foundry_text, "FIRST_WORDS_SECONDS", 1.0)
    talk.adapter._health = ModelHealth(talk.controls["telemetry"])
    healthy, wrong, asked = talk.adapter._transport, {}, []

    async def dispatch(request):
        model = json.loads(request.content)["model"]
        asked.append(model)
        fault = wrong.get(model)
        if fault == "slow":
            await asyncio.Event().wait()
        if fault == "late":
            # Its answer arrives although the runtime has given up on it.
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.Event().wait()
            monkeypatch.setitem(talk.controls, "reply", LATE)
            late = await healthy.handle_async_request(request)
            monkeypatch.setitem(talk.controls, "reply", "Synthetic answer")
            return late
        if fault in {"wordless", "capped"}:
            # It answers, but with nothing that a person could hear or read.
            empty = model_reply() | {"output": []}
            if not json.loads(request.content).get("stream"):
                return httpx2.Response(200, json=empty)
            event = {"type": "response.completed", "response": empty}
            if fault == "capped":
                event = {"type": "response.incomplete", "response": model_capped()}
            return httpx2.Response(
                200,
                headers={"Content-Type": "text/event-stream"},
                content=f"data: {json.dumps(event | {'sequence_number': 0})}\n\n",
            )
        if fault is not None:
            return httpx2.Response(fault, json={"error": {"message": PRIVATE}})
        return await healthy.handle_async_request(request)

    talk.adapter._transport = httpx2.MockTransport(dispatch)
    wrong["asked"] = asked
    return wrong


def replaced(talk):
    return [
        event["error_code"]
        for event in talk.controls["telemetry"].events
        if event["event"] == "test.model.replaced"
    ]


def answers(talk):
    """How many answers the person got: in text a message, in a call the words for GPT-Live."""
    if talk.mode == "speech":
        return json.dumps(talk.socket.sent).count("Synthetic answer")
    return [message["type"] for message in talk.messages].count("text.completed")


@pytest.mark.anyio
@pytest.mark.usefixtures("answers_are_spoken")
@MODES
@pytest.mark.parametrize("first, second", [(STRONG, FAST), (FAST, STRONG)])
@pytest.mark.parametrize("fault", [503, 429, "slow", "late", "wordless", "capped"])
async def test_the_other_text_model_answers_the_same_request_once(
    talk, faults, mode, first, second, fault
):
    await talk.start(mode, *(["routing"] if first == FAST else []))
    faults[first] = fault
    await talk.ask("Synthetic beta request")
    assert faults["asked"][:2] == [first, second]
    assert answers(talk) == 1 and "error" not in [message["type"] for message in talk.messages]
    code = "strong_failed" if first == STRONG else "fast_failed"
    # Only a late answer comes from the first model after all, and nobody gets it.
    assert talk.requests[0]["model"] == (first if fault == "late" else second)
    sent = talk.socket.sent if mode == "speech" else []
    assert LATE not in json.dumps([talk.messages, sent])
    assert set(replaced(talk)) == {code}
    entries = [(entry["model"], entry["outcome"]) for entry in talk.entries()[:2]]
    names = {STRONG: "strong", FAST: "fast"}
    assert entries == [(names[first], "failure"), (names[second], "success")]
    assert PRIVATE not in json.dumps(talk.controls["telemetry"].events)
    await talk.end()


@pytest.mark.anyio
@pytest.mark.parametrize("line", ["greeting", "goodbye", "ready"])
@pytest.mark.parametrize("fault", [503, "slow", "wordless"])
async def test_a_short_line_and_the_check_before_a_call_also_change_the_model(
    talk, faults, line, fault
):
    await talk.start("text")
    talk.controls.update(greeting="Synthetic hello", goodbye="Synthetic bye", prepare=True)
    faults[STRONG] = fault
    slot, work, adapter = talk.controller.policy.slot, talk.work(), talk.adapter
    if line == "greeting":
        said = await adapter.greeting(slot, work, instructions="Synthetic", prompt="Synthetic")
        assert said == "Synthetic hello"
        assert not await adapter.wait_for_greeting()
    elif line == "goodbye":
        inputs = [{"role": "user", "content": "Synthetic"}]
        # The stand-in tells a goodbye from a greeting by its instructions.
        assert await adapter.goodbye(slot, work, instructions="Synthetic", inputs=inputs)
    else:
        await adapter.ready(slot, work, instructions="Synthetic")
    assert faults["asked"] == [STRONG, FAST] and replaced(talk) == ["strong_failed"]
    await talk.end()


@pytest.mark.anyio
@pytest.mark.parametrize("case", ["both", "one_model", "sign_in"])
async def test_a_request_without_a_successor_ends_as_today_and_the_next_one_is_answered(
    talk, faults, case
):
    if case == "one_model":
        talk.adapter.fast_deployment = None
    await talk.start("text")
    fault = 401 if case == "sign_in" else 503
    faults.update({STRONG: fault, FAST: fault})
    await talk.ask("Synthetic beta request")
    assert faults["asked"] == ([STRONG, FAST] if case == "both" else [STRONG])
    assert talk.messages[-1]["code"] == "work_unavailable" and not answers(talk)
    del faults[STRONG]
    await talk.ask("Synthetic beta request")
    assert answers(talk) == 1
    await talk.end()


@pytest.mark.anyio
async def test_two_silent_models_dont_block_the_next_request(talk, faults, monkeypatch):
    await talk.start("text")
    faults.update({STRONG: "slow", FAST: "slow"})
    accepted = await talk.controller.submit_text("text-1", "Synthetic beta request")
    talk.clock.advance(accepted.receipt.work.remaining(talk.clock.utc_now()) - 1.6)
    # From here on, the clock of the adapter runs, so both timers of the turn end together.
    now, started = talk.clock.utc_now(), time.monotonic()
    with monkeypatch.context() as running:
        running.setattr(
            talk.adapter, "utc_now", lambda: now + timedelta(seconds=time.monotonic() - started)
        )
        await talk.controller.process_next(emit=talk.emit)
    assert faults["asked"] == [STRONG, FAST] and not answers(talk)
    assert talk.controller.unanswered == 1
    for model in (STRONG, FAST):
        del faults[model]
    await talk.ask("Synthetic beta request")
    assert answers(talk) == 1 and talk.controller.unanswered == 0
    await talk.end()


@pytest.mark.anyio
async def test_no_other_model_after_the_first_words(talk, faults):
    await talk.start("text")
    await talk.controller.policy.handover("routing", "lifecycle", talk.work())
    talk.controls["initial_flow"] = False
    pause = talk.controls["pause"] = type("Pause", (), {})()
    pause.after, pause.fails = "Synthetic", True
    pause.reached, pause.go = asyncio.Event(), asyncio.Event()
    pause.go.set()
    await talk.ask("Synthetic beta request")
    assert pause.reached.is_set()
    assert faults["asked"] == [STRONG] and not replaced(talk) and not answers(talk)
    await talk.end()


@pytest.mark.anyio
async def test_the_whole_time_counts_if_less_is_left_than_for_the_first_words(
    talk, faults, monkeypatch
):
    monkeypatch.setattr(foundry_text, "FIRST_WORDS_SECONDS", 60)
    await talk.start("text")
    faults[STRONG] = "slow"
    work = talk.work()
    talk.clock.advance(14.8)
    health = talk.adapter._health
    fail(health, 2, "strong")
    with pytest.raises(PermissionError, match="work_deadline_exceeded"):
        await talk.adapter.ready(talk.controller.policy.slot, work, instructions="Synthetic")
    assert faults["asked"] == [STRONG] and not replaced(talk)
    # There was no answer, so it counts as a failure of the model.
    assert health.avoided("strong", "fast")
    await talk.end()


@pytest.mark.anyio
@pytest.mark.parametrize("left, limited, wait", [(10, True, 6), (5, False, 5)])
async def test_a_model_has_six_seconds_for_its_first_words(left, limited, wait):
    async with asyncio.timeout(left) as limit:
        await asyncio.sleep(0)
        assert foundry_text.FoundryTextAdapter._limit_first_words(limit) is limited
        assert limit.when() - asyncio.get_running_loop().time() == pytest.approx(wait, abs=0.5)


@pytest.mark.anyio
async def test_a_faulty_store_asks_no_other_model(talk, faults, monkeypatch):
    await talk.start("text")
    talk.controls["prepare"] = True

    async def settle(*_arguments, **_options):
        raise AdmissionError("admission_unavailable")

    monkeypatch.setattr(talk.service, "settle_attempt", settle)
    monkeypatch.setattr(talk.adapter, "_request_cap", 0.2)
    with pytest.raises(PermissionError):
        await talk.adapter.ready(talk.controller.policy.slot, talk.work(), instructions="Synthetic")
    assert faults["asked"] == [STRONG] and not replaced(talk)
    await talk.end()


@pytest.mark.anyio
async def test_a_tool_that_ran_does_not_run_again(talk, faults):
    """The handover to beta happened with the first request; only the second one is repeated."""
    await talk.start("text")
    healthy, handovers = talk.adapter._transport, []

    async def dispatch(request):
        body = json.loads(request.content)
        handovers.append(json.dumps(body["input"]).count('"function_call_output"'))
        if len(handovers) == 2:
            faults[STRONG] = 503
        return await healthy.handle_async_request(request)

    talk.adapter._transport = httpx2.MockTransport(dispatch)
    await talk.ask("Synthetic beta request")
    assert faults["asked"] == [STRONG, STRONG, FAST] and answers(talk) == 1
    assert handovers[1] == handovers[2]
    await talk.end()


def ended_at_the_start(socket):
    """The only message of a start that no model answered, and how the connection closed."""
    message = socket.receive_json()
    with pytest.raises(WebSocketDisconnect) as closed:
        socket.receive_json()
    assert (closed.value.code, closed.value.reason) == (1000, "service_unavailable")
    return message


NO_MODEL_AT_THE_START = {
    "type": "ended",
    "code": "service_unavailable",
    "cleanupStatus": "pending",
}


@pytest.fixture
def no_text_model(endpoint, monkeypatch):
    """Let every text request of the composed runtime fail; the number of requests."""
    asked = []

    async def refused(request):
        asked.append(json.loads(request.content))
        return httpx2.Response(503, json={"error": {"message": PRIVATE}})

    def begin():
        monkeypatch.setattr(endpoint.runtime._text_transport, "handler", refused)
        for controller in endpoint.runtime._sessions.values():
            monkeypatch.setattr(controller.text_adapter._transport, "handler", refused)
        return asked

    return begin


def test_a_start_without_a_working_voice_ends_with_service_unavailable(
    endpoint, refuse, short_pause
):
    refuse([refusal_event()] * 3)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-none"))
        assert ended_at_the_start(socket) == NO_MODEL_AT_THE_START
    assert len(endpoint.provider_sockets) == 3
    assert alerts(endpoint) == ["service_unavailable"]
    released(endpoint, failure="live_start", unconfirmed=True)
    starts_again(endpoint, 2, "manager-none")


def test_a_start_without_a_working_text_model_ends_with_service_unavailable(
    endpoint, no_text_model
):
    endpoint.controls["prepare"] = False
    asked = no_text_model()
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-none"))
        assert ended_at_the_start(socket) == NO_MODEL_AT_THE_START
    assert asked and not endpoint.provider_sockets
    assert alerts(endpoint) == ["service_unavailable"]
    wait_for(lambda: not authority_slots(endpoint), timeout=10)


def test_a_voice_that_never_answers_ends_with_service_unavailable(endpoint, live_case, monkeypatch):
    async def silent(self, raw):
        self.sent.append(json.loads(raw))

    monkeypatch.setattr(type(live_case[3]), "send", silent)
    message = endpoint.message(1)
    # About a second is left of the ten that a start has.
    endpoint.clock.advance(8)
    with endpoint.connect() as socket:
        socket.send_json(message)
        assert ended_at_the_start(socket) == NO_MODEL_AT_THE_START
    assert len(endpoint.provider_sockets) == 1
    assert alerts(endpoint) == ["service_unavailable"]


@pytest.mark.parametrize("fault", ["sign_in", "configuration"])
def test_a_start_that_fails_for_another_reason_keeps_its_code(endpoint, refuse, monkeypatch, fault):
    if fault == "sign_in":
        refuse([refusal_event("invalid_api_key")])
    else:

        async def unreachable(**options):
            return False

        monkeypatch.setattr(endpoint.runtime._configuration, "refresh", unreachable)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        errors, _code = refusal(socket)
    assert [error["code"] for error in errors] == ["upstream_unavailable"]
    assert not alerts(endpoint)


def delegate_words(endpoint, browser, number, text):
    browser.capture()
    wait_for(lambda: forwarded(endpoint.provider_sockets[-1]) == number)
    caller_says(endpoint, text, end_ms=number * 20)
    provider_event(
        endpoint,
        {
            "type": "session.delegation.created",
            "delegation": {
                "id": f"delegation_{number}",
                "type": "delegation",
                "target": "client",
            },
            "offset_ms": number * 20 + 5,
        },
    )


LAST_WORDS = "I'm sorry, I can't help right now. Please try again later."


@pytest.mark.parametrize("spoken", [True, False])
def test_two_requests_without_an_answer_end_the_call_with_the_fixed_sentence(
    endpoint, no_text_model, monkeypatch, spoken
):
    from caller_runtime.services import conversation, session_end

    asked = "End the call now. Say only this, in the language of the conversation: " + LAST_WORDS
    if not spoken:
        # The slot allows 15 s for the goodbye; the voice stays silent for all of it.
        monkeypatch.setattr(session_end, "CLOSE_BY_MARGIN_SECONDS", 14.0)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        settle(endpoint)
        no_text_model()
        delegate_words(endpoint, browser, 1, "Synthetic first request")
        line = conversation.WORK_FAILED_LINE
        wait_for(lambda: line in str(provider.sent), timeout=10)
        # One failed request doesn't end the call.
        assert browser.until_ended()[-1]["cleanupStatus"] == "active"
        assert not said(provider, asked)
        assert authority_slots(endpoint)[0].closing is None
        delegate_words(endpoint, browser, 2, "Synthetic second request")
        wait_for(lambda: said(provider, asked), timeout=10)
        if spoken:
            speak(endpoint, LAST_WORDS)
        events = browser.until_ended()
    assert (events[-1]["type"], events[-1]["code"]) == ("ended", "service_unavailable")
    assert "goodbye_requests" not in endpoint.controls
    [end] = end_events(endpoint)
    heard = ("success", "other", "fallback") if spoken else ("failure", "other", "not_delivered")
    assert outcome(end) == (*heard, "false")
    assert alerts(endpoint)[-1] == "service_unavailable"
    assert alerts(endpoint).count("service_unavailable") == 1
    wait_for(lambda: not authority_slots(endpoint), timeout=10)


def test_a_broken_voice_ends_the_call_and_the_next_one_finds_a_free_place(endpoint):
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket, actor="manager-broken")
        settle(endpoint)

        async def broken():
            async def lost():
                raise ConnectionResetError("synthetic connection lost")

            provider.recv = lost
            await provider.events.put("{}")

        endpoint.client.portal.call(broken)
        events = browser.until_ended()
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    ended = events[-1]
    assert (ended["type"], ended["code"]) == ("ended", "service_unavailable")
    assert not [event for event in events if event["type"] == "error"]
    assert (closed.value.code, closed.value.reason) == (1000, "service_unavailable")
    assert [entry["error_code"] for entry in log_entries(endpoint, "test.session.failure")] == [
        "live_unavailable"
    ]
    assert alerts(endpoint) == ["service_unavailable"]
    released(endpoint, failure="live_connection")
    starts_again(endpoint, 2, "manager-broken")


@pytest.mark.anyio
@pytest.mark.usefixtures("answers_are_spoken")
async def test_only_requests_in_a_row_that_no_model_answered_count(talk, faults, monkeypatch):
    await talk.start("speech")
    faults[STRONG] = faults[FAST] = 503
    await talk.ask("Synthetic beta request")
    assert (talk.controller.unanswered, talk.controller.no_model) == (1, False)
    del faults[STRONG], faults[FAST]
    await talk.ask("Synthetic beta request")
    assert talk.controller.unanswered == 0
    # A sign-in that both models refuse isn't a model that fails.
    faults[STRONG] = faults[FAST] = 401
    await talk.ask("Synthetic beta request")
    await talk.ask("Synthetic beta request")
    assert (talk.controller.unanswered, talk.controller.no_model) == (0, False)
    faults[STRONG] = faults[FAST] = 503
    await talk.ask("Synthetic beta request")
    await talk.ask("Synthetic beta request")
    assert talk.controller.no_model
    await talk.end()


NO_ANSWER = ("error", {"code": "upstream_unavailable", "reason": "runtime_unavailable"})
NO_MODEL = ("ended", {"code": "service_unavailable"})


@pytest.fixture
def text_chat(text_endpoint, monkeypatch):  # noqa: F811
    """One text conversation; each call sends a message and returns the last event."""
    transport = text_endpoint.runtime._text_transport
    works = transport.handler
    numbers = iter(range(2, 1000))

    async def refused(request):
        return httpx2.Response(503, json={"error": {"message": PRIVATE}})

    def begin(number=1):
        actor = f"manager-{number}"
        opened = text_endpoint.post(number * 1000, actor=actor)
        assert opened.status_code == 200, opened.text
        identifier = parse_sse(opened.text)[0][1]["conversationId"]

        def ask(answered):
            monkeypatch.setattr(transport, "handler", works if answered else refused)
            number_ = number * 1000 + next(numbers)
            response = text_endpoint.post(number_, actor=actor, conversationId=identifier)
            assert response.status_code == 200, response.text
            events = parse_sse(response.text)
            assert events[0] == ("conversation", {"conversationId": identifier})
            assert len([kind for kind, _ in events if kind in ("error", "ended")]) <= 1
            assert PRIVATE not in response.text
            return events[-1]

        def record():
            text_endpoint.client.portal.call(text_endpoint.runtime.records.flush)
            return text_endpoint.records._container.records[identifier]

        ask.record = record
        return ask

    return begin


@pytest.mark.parametrize("text_endpoint", [RecordStore()], indirect=True)
def test_a_text_conversation_ends_after_two_messages_without_an_answer(
    text_chat,
    text_endpoint,  # noqa: F811
):
    ask = text_chat()
    assert ask(False) == NO_ANSWER
    assert ask.record()["status"] == "active"
    assert alerts(text_endpoint) == []
    assert ask(False) == NO_MODEL
    assert alerts(text_endpoint) == ["service_unavailable"]
    ended = ask.record()
    assert (ended["status"], ended["endReason"]) == ("ended", "service_unavailable")
    # Who writes again anyway gets an answer, or today's error first.
    assert ask(False) == NO_ANSWER
    assert ask(True)[0] == "text.completed"
    assert ask.record()["status"] == "active"


def test_an_answer_between_two_failures_starts_the_count_again(text_chat):
    ask = text_chat()
    assert [ask(answered)[0] for answered in (False, True, False, False)] == [
        "error",
        "text.completed",
        "error",
        "ended",
    ]


def test_each_text_conversation_has_its_own_count(text_chat, monkeypatch):
    from caller_runtime.services import text_conversation

    first, second = text_chat(1), text_chat(2)
    assert first(False) == second(False) == NO_ANSWER
    assert first(False) == second(False) == NO_MODEL
    # Above its limit, the runtime forgets the oldest count.
    monkeypatch.setattr(text_conversation, "MAX_UNANSWERED", 1)
    assert first(False) == second(False) == first(False) == NO_ANSWER
    assert first(False) == NO_MODEL


def test_a_fault_of_the_store_doesnt_count_as_a_missing_answer(
    text_chat,
    monkeypatch,
):
    from caller_runtime.adapters.text_history_repository import TextHistoryRepository

    async def unavailable(self, *args, **options):
        raise PermissionError("history_unavailable")

    ask = text_chat()
    for _ in range(2):
        with monkeypatch.context() as broken:
            broken.setattr(TextHistoryRepository, "replace", unavailable)
            assert ask(True) == (
                "error",
                {"code": "upstream_unavailable", "reason": "history_unavailable"},
            )


def fail(health, times, *models):
    for model in models:
        for _ in range(times):
            health.count(model, False, "text")


def test_new_calls_begin_with_the_other_voice_after_three_failures(
    endpoint, refuse, short_pause, monkeypatch
):
    def call(number):
        before = len(endpoint.provider_sockets)
        starts_again(endpoint, number, f"manager-{number}")
        sockets = endpoint.provider_sockets[before:]
        return [provider.sent[0]["session"]["model"] for provider in sockets]

    refuse([refusal_event()] * 2)
    assert call(1) == ["gpt-live-1", "gpt-live-1", OTHER]
    refuse([refusal_event()] * 2)
    assert call(2) == ["gpt-live-1", "gpt-live-1", OTHER]
    assert not log_entries(endpoint, "test.model.broken")
    refuse([refusal_event()] * 2)
    assert call(3) == ["gpt-live-1", "gpt-live-1", OTHER]
    assert call(4) == [OTHER]
    # Broken means last, not never.
    refuse([refusal_event()] * 2)
    assert call(5) == [OTHER, OTHER, "gpt-live-1"]
    # That start worked, so the voice of the environment is no longer broken.
    assert call(6) == ["gpt-live-1"]

    (broken,) = log_entries(endpoint, "test.model.broken")
    assert (broken["error_code"], broken["kind"]) == ("voice", "voice")
    assert alerts(endpoint) == ["model_broken"]
    assert [entry["error_code"] for entry in log_entries(endpoint, "test.model.replaced")] == [
        *["voice_failed"] * 3,
        *["voice_avoided"] * 2,
        "other_voice_failed",
    ]


def test_one_call_tries_the_broken_voice_again_after_a_minute(endpoint, refuse, short_pause):
    health, now = endpoint.runtime._health, [0.0]
    health._clock = lambda: now[0]
    fail(health, 3, "voice")
    starts_again(endpoint, 1, "manager-1")
    now[0] = 60
    refuse([refusal_event()] * 2)
    starts_again(endpoint, 2, "manager-2")
    # It failed again, so the next minute begins, without a new alarm.
    now[0] = 119
    starts_again(endpoint, 3, "manager-3")
    now[0] = 120
    starts_again(endpoint, 4, "manager-4")
    assert [provider.sent[0]["session"]["model"] for provider in endpoint.provider_sockets] == [
        *[OTHER, "gpt-live-1", "gpt-live-1", OTHER, OTHER, "gpt-live-1"]
    ]
    assert alerts(endpoint) == ["model_broken"]


@pytest.mark.parametrize(
    "scripts, broken",
    [
        ([{"recv": never}], True),
        ([REFUSED, REFUSED], True),
        ([INVALID], True),
        ([SIGN_IN], False),
        ([REFUSED], False),
    ],
    ids=["no-answer", "refused-twice", "invalid", "sign-in", "second-works"],
)
def test_a_voice_start_counts_once_if_the_model_did_not_work(voice_start, other, scripts, broken):
    voice_start.scripts.extend(scripts)
    health = voice_start.adapter._health
    fail(health, 2, "voice")

    async def scenario():
        with contextlib.suppress(PermissionError):
            await voice_start.start(other=other)

    asyncio.run(scenario(), loop_factory=JumpingClock().loop)
    assert health.avoided("voice", "other_voice") is broken


@pytest.mark.parametrize(
    "voice_broken, first", [(["voice"], OTHER), (["voice", "other_voice"], "")]
)
def test_two_broken_voices_keep_their_order(endpoint, voice_broken, first):
    fail(endpoint.runtime._health, 3, *voice_broken)
    starts_again(endpoint, 1, "manager-1")
    (provider,) = endpoint.provider_sockets
    assert provider.sent[0]["session"]["model"] == (first or "gpt-live-1")


@pytest.mark.parametrize("fast_broken", [False, True])
def test_the_next_message_asks_the_other_text_model_after_three_failures(
    text_endpoint,  # noqa: F811
    monkeypatch,
    fast_broken,
):
    transport, asked = text_endpoint.runtime._text_transport, []
    works, strong = transport.handler, text_endpoint.runtime.options.text_deployment

    async def strong_fails(request):
        model = json.loads(request.content)["model"]
        asked.append("strong" if model == strong else "fast")
        if model == strong:
            return httpx2.Response(503, json={"error": {"message": PRIVATE}})
        return await httpx2.MockTransport(works).handle_async_request(request)

    opened = text_endpoint.post(1, actor="manager-1")
    identifier = parse_sse(opened.text)[0][1]["conversationId"]
    monkeypatch.setattr(transport, "handler", strong_fails)
    options = text_endpoint.runtime.options.model_copy(update={"text_fast_deployment": "fast"})
    monkeypatch.setattr(text_endpoint.runtime, "options", options)

    def ask(number):
        asked.clear()
        response = text_endpoint.post(number, actor="manager-1", conversationId=identifier)
        assert parse_sse(response.text)[-1][0] == "text.completed"
        return asked[:2]

    for number in (2, 3, 4):
        assert ask(number) == ["strong", "fast"]
    if fast_broken:
        fail(text_endpoint.runtime._health, 3, "fast")
        assert ask(5) == ["strong", "fast"]
    else:
        assert ask(5)[0] == "fast" and "strong" not in asked
        assert log_entries(text_endpoint, "test.model.replaced")[-1]["error_code"] == (
            "strong_avoided"
        )
    assert alerts(text_endpoint)[0] == "model_broken"


@pytest.mark.anyio
async def test_an_interrupted_request_is_no_failure_of_the_model(talk, faults):
    await talk.start("text")
    talk.controls["prepare"], health = True, talk.adapter._health
    fail(health, 2, "strong")
    faults[STRONG] = "slow"
    slot = talk.controller.policy.slot
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await talk.adapter.ready(slot, talk.work(), instructions="Synthetic")
    assert faults["asked"] == [STRONG]
    assert not health.avoided("strong", "fast")
    fail(health, 1, "strong")
    assert health.avoided("strong", "fast")
    await talk.end()


@pytest.mark.anyio
async def test_a_conversation_keeps_the_order_that_it_began_with(talk, faults):
    await talk.start("text")
    await talk.ask("Synthetic beta request")
    fail(talk.adapter._health, 3, "strong")
    await talk.ask("Synthetic beta request")
    assert set(faults["asked"]) == {STRONG} and not replaced(talk)
    await talk.end()


@pytest.mark.anyio
@pytest.mark.parametrize("failed, kept", [(STRONG, FAST), (None, STRONG)])
async def test_a_call_keeps_the_text_model_that_passed_its_check(talk, faults, failed, kept):
    await talk.start("text")
    talk.controls["prepare"] = True
    faults.update({failed: 503} if failed else {})
    await talk.adapter.ready(talk.controller.policy.slot, talk.work(), instructions="Synthetic")
    faults.pop(failed, None)
    faults["asked"].clear()
    await talk.ask("Synthetic beta request")
    assert set(faults["asked"]) == {kept} and answers(talk) == 1
    await talk.end()


@pytest.mark.anyio
async def test_a_conversation_with_the_other_model_leaves_the_next_try_to_others(talk, faults):
    health, now = talk.adapter._health, [0.0]
    health._clock = lambda: now[0]
    await talk.start("text")
    fail(health, 3, "fast")
    now[0] = 60
    await talk.ask("Synthetic beta request")
    assert set(faults["asked"]) == {STRONG}
    assert not health.avoided("fast", "strong")
    await talk.end()
