"""Where the time of a turn goes, measured through the real conversation (feature 125)."""

import asyncio
import hashlib

import pytest

from tests.contract.test_text_endpoint import PATH, WORKLOAD
from tests.contract.test_text_endpoint import endpoint as endpoint
from tests.doubles import parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import handoff_to
from tests.unit.test_conversation import text_execution_case as text_execution_case

LOOKUP = "public_" + hashlib.sha256(b"beta-tool:public-lookup").hexdigest()[:32]


@pytest.fixture
def anyio_backend():
    return "asyncio"


def turns(telemetry):
    return [event for event in telemetry.events if event["event"] == "test.turn"]


def slow_model(adapter, seconds):
    """Every model request takes `seconds` longer."""
    original = adapter._transport.handler

    async def handler(request):
        await asyncio.sleep(seconds)
        return await original(request)

    adapter._transport.handler = handler


class SlowTool:
    def __init__(self, seconds):
        self.seconds = seconds

    async def execute(self, **request):
        await asyncio.sleep(self.seconds)
        return {"name": "Synthetic result"}


def near(phase, start_ms, duration_ms):
    return abs(phase["startMs"] - start_ms) <= 50 and abs(phase["durationMs"] - duration_ms) <= 50


@pytest.mark.anyio
async def test_a_text_turn_shows_each_agent_with_its_tool_calls(text_execution_case):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controller = await setup()
    # The first model request of a process also builds the client, so it isn't measured.
    await controller.submit_text("text-0", "Synthetic first question")
    await controller.process_next(emit=emit)
    messages.clear()
    telemetry = controller._telemetry = Telemetry("caller-runtime", "local")
    # b-entry calls a tool between two model steps, then hands over to b-peer.
    controls["wire_actions"] = [
        (LOOKUP, {"inputs": {}}),
        (handoff_to(requests[0], "b-peer"), {}),
    ]
    slow_model(adapter, 0.1)
    controller.capability_client = SlowTool(0.2)
    controller.timing.asked = True
    controller.timing.text_received(asyncio.get_running_loop().time() - 0.3)
    await controller.submit_text("text-1", "Synthetic user question")
    while await controller.process_next(emit=emit):
        pass

    kinds = [message["type"] for message in messages]
    assert kinds.count("turn.timing") == 1 and kinds[-2:] == ["turn.timing", "text.completed"]
    timing = messages[-2]["timing"]
    assert [(phase["kind"], phase["id"]) for phase in timing["phases"]] == [
        ("received", None),
        ("delegated", None),
        ("agent", "b-entry"),
        ("tool", "beta-tool"),
        ("agent", "b-peer"),
        ("reply", None),
    ]
    received, delegated, first, tool, second, reply = timing["phases"]
    assert near(received, 0, 300) and near(delegated, 300, 0)
    assert near(first, 300, 400) and near(second, 700, 100)
    assert near(tool, 400, 200) and tool["ok"] is True
    assert near(reply, 800, 0) and abs(timing["totalMs"] - 800) <= 50
    assert timing["messageId"] == messages[-1]["messageId"]
    assert timing["delegated"] and not timing["interrupted"] and not timing["estimated"]
    await controller.close()
    (entry,) = turns(telemetry)
    assert (entry["outcome"], entry["reason_code"]) == ("success", "completed")
    telemetry.close()


@pytest.mark.anyio
@pytest.mark.parametrize("asked", [True, False])
async def test_a_failed_text_turn_is_logged_and_sends_no_event(text_execution_case, asked):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = Telemetry("caller-runtime", "local")
    controls["stream_status"] = 400
    controller = await setup()
    controller.timing.asked = asked
    controller.timing.text_received(asyncio.get_running_loop().time())
    await controller.submit_text("text-1", "Synthetic user question")
    await controller.process_next(emit=emit)
    assert messages[-1]["type"] == "error"
    assert "turn.timing" not in [message["type"] for message in messages]
    await controller.close()
    (entry,) = turns(controls["telemetry"])
    assert (entry["outcome"], entry["reason_code"]) == ("failure", "failed")
    controls["telemetry"].close()


@pytest.mark.anyio
async def test_a_text_turn_whose_client_left_is_logged_as_failed(text_execution_case):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.text_conversation import TurnRecording

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = Telemetry("caller-runtime", "local")
    controls["blocked"] = True
    controller = await setup()
    recording = TurnRecording(turn_timing=True)
    controller.timing.asked = True
    controller.timing.text_received(asyncio.get_running_loop().time())
    recording.time(controller.timing)
    await controller.submit_text("text-1", "Synthetic user question")
    work = asyncio.create_task(controller.process_next(emit=emit))
    await asyncio.wait_for(entered.wait(), 5)
    recording.disconnect()
    release.set()
    await work
    assert "turn.timing" not in [message["type"] for message in messages]
    await controller.close()
    (entry,) = turns(controls["telemetry"])
    assert (entry["outcome"], entry["reason_code"]) == ("failure", "failed")
    controls["telemetry"].close()


def test_the_text_endpoint_sends_the_timing_only_to_a_client_that_asks(endpoint):
    asked = parse_sse(endpoint.post(1, settings={"turnTiming": True}).text)
    plain = parse_sse(endpoint.post(2).text)
    kinds = [kind for kind, _ in asked]
    assert kinds[-2:] == ["turn.timing", "text.completed"]
    timing = dict(asked)["turn.timing"]["timing"]
    assert timing["mode"] == "text" and timing["messageId"] == asked[-1][1]["messageId"]
    kinds.remove("turn.timing")
    assert [kind for kind, _ in plain] == kinds
    # Both turns are logged; a greeting isn't a turn.
    assert len(turns(endpoint.runtime._telemetry)) == 2


def test_a_text_greeting_is_no_turn(endpoint):
    endpoint.controls["greeting"] = "Synthetic greeting"
    body = endpoint.body(1, settings={"turnTiming": True})
    del body["text"]
    events = parse_sse(endpoint.client.post(PATH, headers=WORKLOAD, json=body).text)
    assert events and "turn.timing" not in [kind for kind, _ in events]
    assert not turns(endpoint.runtime._telemetry)
