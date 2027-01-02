"""A tool that fails never ends the conversation, by text and by voice (feature 764)."""

import json
from types import SimpleNamespace

import httpx
import pytest

from caller_runtime.adapters.capability_client import ConversationCapabilityClient
from tests.integration.test_voice_delegation_context import delegate, say, voice
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_console_tools import CALL, INPUTS, QUESTION
from tests.unit.test_console_tools import action as action
from tests.unit.test_console_tools import runtime_revision_v2 as runtime_revision_v2
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]

NO_ANSWER = (
    "The tool gave no answer. Say so in a natural way and go on with everything else. "
    "You can offer to try again."
)
PRIVATE = "synthetic-private-tool-problem"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.parametrize("problem", ["time limit", "error response", "unreachable"])
@pytest.mark.parametrize("mode", ["text", "voice"])
async def test_a_failed_tool_never_ends_the_conversation(
    request, admission_case, text_execution_case, mode, problem
):
    service, _repository, _container, clock, _permit, _cache = admission_case
    setup, emit, messages, requests, controls, _entered, _release, adapter = text_execution_case
    # As in int: a request with a whole result is larger than the double's limit.
    adapter.max_input_tokens = 128 * 1024
    calls, works = [], False

    async def console(call):
        document = json.loads(call.content)
        calls.append(document["inputs"])
        if works:
            bound = {key: document[key] for key in ("requestId", "sessionId", "agentId")}
            bound["agentEpoch"] = document["agentEpoch"]
            return httpx.Response(200, json=bound | {"result": {"result": "Use the portal."}})
        if problem == "error response":
            return httpx.Response(503, text=PRIVATE)
        if problem == "unreachable":
            raise httpx.ConnectError(PRIVATE)
        clock.advance(10)
        raise httpx.ReadTimeout(PRIVATE)

    class Credentials:
        async def get_token(self, scope):
            expires = clock.utc_now().timestamp() + 900
            return SimpleNamespace(token="synthetic-token", expires_on=expires)

    if mode == "text":
        controller = await setup()
    else:
        live = request.getfixturevalue("live_case")
        controller, segment, socket = await voice(live, text_execution_case)
    controller.capability_client = ConversationCapabilityClient(
        endpoint="https://management.fixture.example",
        approved_hosts=frozenset({"management.fixture.example"}),
        audience="11111111-2222-4333-8444-555555555555",
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx.MockTransport(console),
    )

    async def ask(number):
        """One question; returns what the agent got back from its call of the tool."""
        controls["wire_actions"] = [CALL]
        if mode == "text":
            await controller.submit_text(f"text-{number}", QUESTION)
        else:
            if number == 1:
                # Routing hands over to b-entry, which has the tool.
                controls["wire_actions"].insert(0, ("handover_1", {}))
            await say(controller, "caller", QUESTION, number * 1000, number * 1000 + 100)
            await delegate(controller, segment, socket, number * 1000 + 100, QUESTION)
        answered = len(requests)
        await controller.process_next(emit=emit)
        assert [message for message in messages if message["type"] == "error"] == []
        assert len(requests) > answered + 1
        return [
            entry.content for entry in controller.history.entries if entry.kind == "tool_result"
        ][-1]

    try:
        failed = await ask(1)
        assert failed == "failed: capability_unavailable. " + NO_ANSWER
        assert failed in json.dumps(requests[-1]["input"])
        works = True
        assert "Use the portal." in await ask(2)
        assert "Use the portal." in json.dumps(requests[-1]["input"])
        assert calls == [INPUTS, INPUTS]
        assert PRIVATE not in json.dumps([requests, messages])
    finally:
        await adapter.close()
