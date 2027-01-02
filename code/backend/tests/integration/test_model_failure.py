"""A conversation goes on with another model, or ends in an orderly way (issue 740)."""

import asyncio
import contextlib
import json
from concurrent.futures import CancelledError

import pytest
from starlette.websockets import WebSocketDisconnect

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
