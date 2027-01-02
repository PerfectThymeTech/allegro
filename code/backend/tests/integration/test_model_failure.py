"""A conversation goes on with another model, or ends in an orderly way (issue 740)."""

import asyncio
import contextlib
import json
from concurrent.futures import CancelledError

import httpx2
import pytest
from starlette.websockets import WebSocketDisconnect

from caller_runtime.adapters import foundry_text
from caller_runtime.services.admission import AdmissionError
from tests.contract.test_voice_endpoint import (
    authority_slots,
    greeting_events,
    next_event,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import (
    reviewed_runtime_options as one_model_options,  # noqa: F401
)
from tests.integration.test_live_second_attempt import PRIVATE, log_entries, refusal_event
from tests.integration.test_live_second_attempt import refuse as refuse
from tests.integration.test_live_second_attempt_limits import JumpingClock, never
from tests.integration.test_live_second_attempt_limits import short_pause as short_pause
from tests.integration.test_live_second_attempt_limits import voice_start as voice_start
from tests.integration.test_slot_release_failures import starts_again
from tests.integration.test_text_models import FAST, MODES, STRONG
from tests.integration.test_text_models import talk as talk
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


@pytest.fixture
def faults(talk, monkeypatch):
    """What each text model does wrong, and which models were asked, in order."""
    monkeypatch.setattr(foundry_text, "FIRST_WORDS_SECONDS", 0.2)
    healthy, wrong, asked = talk.adapter._transport, {}, []

    async def dispatch(request):
        model = json.loads(request.content)["model"]
        asked.append(model)
        fault = wrong.get(model)
        if fault == "slow":
            await asyncio.Event().wait()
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
@pytest.mark.parametrize("fault", [503, 429, "slow"])
async def test_the_other_text_model_answers_the_same_request_once(
    talk, faults, mode, first, second, fault
):
    await talk.start(mode, *(["routing"] if first == FAST else []))
    faults[first] = fault
    await talk.ask("Synthetic beta request")
    assert faults["asked"][:2] == [first, second]
    assert answers(talk) == 1 and "error" not in [message["type"] for message in talk.messages]
    code = "strong_failed" if first == STRONG else "fast_failed"
    assert set(replaced(talk)) == {code}
    entries = [(entry["model"], entry["outcome"]) for entry in talk.entries()[:2]]
    names = {STRONG: "strong", FAST: "fast"}
    assert entries == [(names[first], "failure"), (names[second], "success")]
    assert PRIVATE not in json.dumps(talk.controls["telemetry"].events)
    await talk.end()


@pytest.mark.anyio
@pytest.mark.parametrize("line", ["greeting", "goodbye", "ready"])
@pytest.mark.parametrize("fault", [503, "slow"])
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
    with pytest.raises(PermissionError, match="work_deadline_exceeded"):
        await talk.adapter.ready(talk.controller.policy.slot, work, instructions="Synthetic")
    assert faults["asked"] == [STRONG] and not replaced(talk)
    await talk.end()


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
