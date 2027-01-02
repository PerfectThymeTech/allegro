"""When a tool of a text conversation starts and ends: the event `tool.status` (feature 660)."""

import asyncio
import json

import pytest

from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.conversation_policy import ConversationPolicy
from tests.contract.test_text_endpoint import PATH, WORKLOAD
from tests.contract.test_text_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import endpoint as voice_endpoint
from tests.contract.test_voice_endpoint import release_model
from tests.doubles import LOOKUP, answer_lookup, parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import start
from tests.integration.test_voice_wait_feedback import asked
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

__all__ = ["voice_endpoint"]

ASK = {"turnTiming": True, "toolStatus": True}
CALL = (LOOKUP, {"inputs": {}})
# Routing hands over to b-entry, which has the tool.
HANDOVER = ("handover_1", {})
STARTED = ("tool.status", {"toolId": "beta-tool", "state": "started"})
ENDED = ("tool.status", {"toolId": "beta-tool", "state": "ended"})


def statuses(events):
    return [event for event in events if event[0] == "tool.status"]


@pytest.fixture
def slow_tool(monkeypatch):
    """A tool that runs until the test lets it go on."""

    class Tool:
        def __init__(self):
            self.running, self.go = asyncio.Event(), asyncio.Event()

    tool = Tool()

    async def capability(self, *args, **kwargs):
        tool.running.set()
        await tool.go.wait()
        return {"status": "The order was found."}

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    return tool


class Request:
    """One text request whose events a test reads while the turn still runs."""

    def __init__(self, endpoint, number):
        self.application = endpoint.application
        self.document = json.dumps(endpoint.body(number, settings=ASK)).encode()
        self.chunks, self.left, self.sent = asyncio.Queue(), asyncio.Event(), False

    async def _receive(self):
        if self.sent:
            await self.left.wait()
            return {"type": "http.disconnect"}
        self.sent = True
        return {"type": "http.request", "body": self.document, "more_body": False}

    async def _send(self, message):
        if message["type"] == "http.response.body":
            await self.chunks.put(message.get("body", b"").decode())

    async def run(self):
        headers = WORKLOAD | {"host": "runtime.fixture.example", "content-type": "application/json"}
        await self.application(
            {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.3"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": PATH,
                "raw_path": PATH.encode(),
                "query_string": b"",
                "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                "client": ("192.0.2.1", 1234),
                "server": ("runtime.fixture.example", 443),
            },
            self._receive,
            self._send,
        )

    async def until(self, expected):
        """Read until this event came; return everything up to it."""
        events = []
        while expected not in events:
            events += parse_sse(await self.chunks.get())
        return events


def test_a_turn_reports_each_tool_call_only_to_a_client_that_asks(endpoint, monkeypatch):
    answer_lookup(monkeypatch, {"status": "The order was found."})
    endpoint.controls["wire_actions"] = [HANDOVER, CALL, CALL]
    told = parse_sse(endpoint.post(1, settings=ASK).text)
    kinds = [kind for kind, _ in told]
    # The tool belongs to the agent that took over, so its events come after the handover's.
    assert [event for event in told if event[0] in {"agent.changed", "tool.status"}][-5:] == [
        ("agent.changed", {"agentId": "b-entry", "communityId": "beta"}),
        STARTED,
        ENDED,
        STARTED,
        ENDED,
    ]
    assert kinds.index("text.delta") > max(i for i, k in enumerate(kinds) if k == "tool.status")
    phases = dict(told)["turn.timing"]["timing"]["phases"]
    assert [p["id"] for p in phases if p["kind"] == "tool"] == ["beta-tool"] * 2
    # The event is neither logged nor stored.
    kept = json.dumps([endpoint.runtime._telemetry.events, endpoint.history.records], default=str)
    assert "tool.status" not in kept and "toolStatus" not in kept

    endpoint.controls["wire_actions"] = [HANDOVER, CALL, CALL]
    plain = parse_sse(endpoint.post(2, settings={"turnTiming": True}).text)
    assert [kind for kind, _ in plain] == [kind for kind in kinds if kind != "tool.status"]
    words = [[data["text"] for kind, data in e if kind == "text.delta"] for e in (told, plain)]
    assert words[0] == words[1]


def test_a_slow_tool_is_reported_while_it_runs(endpoint, slow_tool):
    endpoint.controls["wire_actions"] = [HANDOVER, CALL]

    async def scenario():
        request = Request(endpoint, 1)
        turn = asyncio.create_task(request.run())
        async with asyncio.timeout(10):
            events = await request.until(STARTED)
            await slow_tool.running.wait()
            assert ENDED not in events and request.chunks.empty()
            slow_tool.go.set()
            await request.until(ENDED)
            await turn

    endpoint.client.portal.call(scenario)


def test_a_client_that_leaves_during_a_tool_causes_no_error(endpoint, slow_tool, monkeypatch):
    endpoint.controls["wire_actions"] = [HANDOVER, CALL]
    closed = asyncio.Event()
    close = ConversationExecutor.close

    async def watched(self, **options):
        try:
            return await close(self, **options)
        finally:
            closed.set()

    monkeypatch.setattr(ConversationExecutor, "close", watched)

    async def scenario():
        request = Request(endpoint, 1)
        turn = asyncio.create_task(request.run())
        async with asyncio.timeout(10):
            await request.until(STARTED)
            await slow_tool.running.wait()
            request.left.set()
            await turn
            slow_tool.go.set()
            await closed.wait()
        # Only the empty end of the response is left.
        assert not any(request.chunks.get_nowait() for _ in range(request.chunks.qsize()))

    endpoint.client.portal.call(scenario)
    # The turn went on without the client and is kept as always.
    (record,) = endpoint.history.records.values()
    assert record["entries"][-1]["kind"] == "agent_answer"
    logged = [event["event"] for event in endpoint.runtime._telemetry.events]
    assert "test.session" in logged and "test.work.failure" not in logged


def test_a_failed_tool_ends_before_the_answer(endpoint, monkeypatch):
    async def capability(self, *args, **kwargs):
        raise RuntimeError("capability_unavailable")

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    endpoint.controls["wire_actions"] = [HANDOVER, CALL]
    events = parse_sse(endpoint.post(1, settings=ASK).text)
    assert statuses(events) == [STARTED, ENDED]
    kinds = [kind for kind, _ in events]
    assert "error" not in kinds and "text.completed" in kinds
    assert events.index(ENDED) < kinds.index("text.delta")
    phases = dict(events)["turn.timing"]["timing"]["phases"]
    assert [(p["id"], p["ok"]) for p in phases if p["kind"] == "tool"] == [("beta-tool", False)]


def test_the_failure_of_a_tool_counts_when_its_end_cannot_be_sent(text_execution_case, monkeypatch):
    async def capability(self, *args, **kwargs):
        raise RuntimeError("capability_unavailable")

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    tried = []

    async def full(event):
        if event["type"] == "tool.status":
            tried.append(event["state"])
            if event["state"] == "ended":
                raise PermissionError("work_busy")
        await emit(event)

    async def scenario():
        controller = await setup()
        controller.capability_client = object()
        controller.tool_status = True
        controls["wire_actions"] = [CALL]
        await controller.submit_text("text-1", "Synthetic order question")
        await controller.process_next(emit=full)
        results = [entry for entry in controller.history.entries if entry.kind == "tool_result"]
        await controller.close()
        return results

    (result,) = asyncio.run(scenario())
    assert tried == ["started", "ended"]
    assert messages[-1]["type"] == "text.completed"
    assert result.content.startswith("failed: capability_unavailable. ")


def test_a_voice_call_accepts_the_setting_and_sends_no_such_event(voice_endpoint, monkeypatch):
    endpoint = voice_endpoint
    answer_lookup(monkeypatch, {"status": "The order was found."})
    endpoint.controls.update(
        greeting="Unused", greeting_block=True, stream_block=True, wire_actions=[HANDOVER, CALL]
    )
    received = []
    with endpoint.connect() as socket:
        settings = {"requestStatus": True, "toolStatus": True}
        browser, provider = start(endpoint, socket, settings=settings)
        asked(endpoint, browser, provider, "delegation-1")
        release_model(endpoint)
        while not any(event.get("state") == "ended" for event in received):
            frame = socket.receive()
            if frame.get("bytes") is None:
                received.append(json.loads(frame["text"]))
        browser.command({"type": "stop"})
        received += browser.until_ended()
    # The call used the tool, and says so in its own way.
    assert "is using" in json.dumps([e for e in received if e["type"] == "progress"])
    assert "tool.status" not in [event["type"] for event in received]
