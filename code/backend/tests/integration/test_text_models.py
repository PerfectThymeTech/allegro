"""Each request goes to the text model that its agent chose (feature 605).

`strong` is the deployment that every environment has, `fast` the optional second one. The scripted
model answers for both and keeps the deployment that each request named.
"""

import asyncio
import hashlib
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest

from caller_runtime.domain.conversation import WorkBudget
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_named_revision import KINDS
from tests.integration.test_named_revision import case as case
from tests.integration.test_voice_delegation_context import delegate, say, voice
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_configuration_cache import rehashed, schema_two_one
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]

STRONG, FAST = "reasoning-fixture", "fast-fixture"
MODES = pytest.mark.parametrize("mode", ["text", "speech"])


@pytest.fixture
def anyio_backend():
    return "asyncio"


def chosen(document, *agents):
    """The same version with "Fast" for these agents."""
    document = schema_two_one(document)
    for agent in document["agents"]:
        if agent["agentId"] in agents:
            agent["model"] = "fast"
            document["schemaVersion"] = "2.4.0"
    return rehashed(document)


@pytest.fixture
def talk(live_case, text_execution_case, admission_case, runtime_revision_v2, monkeypatch):
    """A conversation in either mode, with "Fast" for the agents that a test names."""
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, _, _, clock, permit, cache = admission_case
    adapter.fast_deployment = FAST
    talk = SimpleNamespace(
        adapter=adapter, controls=controls, messages=messages, clock=clock, hashes=[]
    )
    talk.emit, talk.requests = emit, requests
    talk.entered, talk.release = entered, release.set
    controls["initial_flow"] = True
    controls["reply"] = "Synthetic answer"
    begin = service.begin_attempt

    async def begin_attempt(*arguments, **options):
        if options["kind"] == "model":
            talk.hashes.append(options["binding_hash"])
        return await begin(*arguments, **options)

    monkeypatch.setattr(service, "begin_attempt", begin_attempt)

    def publish(number, *agents):
        cache.install(chosen(runtime_revision_v2(number), *agents), etag=f'"models-{number}"')

    async def start(mode, *agents):
        publish(2, *agents)
        if mode == "speech":
            talk.controller, talk.segment, talk.socket = await voice(live_case, text_execution_case)
        else:
            talk.controller = await setup()
        talk.mode, talk.at = mode, 0
        return talk

    async def ask(text):
        talk.at += 100
        if talk.mode == "speech":
            await say(talk.controller, "caller", text, talk.at, talk.at + 50)
            await delegate(talk.controller, talk.segment, talk.socket, talk.at + 50, text)
        else:
            await talk.controller.submit_text(f"text-{talk.at}", text)
        await talk.controller.process_next(emit=emit)

    async def end():
        if talk.mode == "speech":
            await talk.segment.close()
        await adapter.close()

    def work():
        now = clock.utc_now()
        return WorkBudget(now, now + timedelta(seconds=15))

    talk.publish, talk.start, talk.ask, talk.end, talk.work = publish, start, ask, end, work
    talk.permit, talk.service, talk.cache = permit, service, cache
    return talk


def models(requests):
    return [request["model"] for request in requests]


@MODES
async def test_routing_uses_the_fast_model_and_a_specialist_the_strong_one(talk, mode):
    await talk.start(mode, "routing")
    await talk.ask("Synthetic beta request")
    assert models(talk.requests) == [FAST, STRONG]
    assert "Synthetic routing prompt" in talk.requests[0]["instructions"]
    assert "Synthetic prompt for b-entry" in talk.requests[1]["instructions"]
    # Only the name of the deployment differs, and each of the two has a hash of its own.
    assert talk.requests[0].keys() == talk.requests[1].keys()
    assert talk.hashes[0] != talk.hashes[1] == talk.adapter.binding_hash
    await talk.end()


@MODES
@pytest.mark.parametrize("agent", ["welcome", "goodbye", None])
async def test_greeting_and_goodbye_follow_the_choice_of_their_own_agent(talk, mode, agent):
    await talk.start(mode, *([agent] if agent else []))
    talk.controls |= {"greeting": "Synthetic hello", "goodbye": "Synthetic goodbye"}
    work = talk.work()
    await talk.controller.greeting_text(mode, work)
    assert models(talk.controls["greeting_requests"]) == [FAST if agent == "welcome" else STRONG]
    if mode == "speech":
        await talk.controller.goodbye_text("idle", work, cancelled_request=False)
        asked = talk.controls["goodbye_requests"]
    else:
        talk.controls["initial_flow"] = False
        await talk.controller.leave_welcome(talk.emit, work)
        await talk.controller.policy.handover("goodbye", "lifecycle", work)
        await talk.ask("Synthetic farewell")
        asked = talk.requests
    assert models(asked) == [FAST if agent == "goodbye" else STRONG]
    await talk.end()


@MODES
async def test_a_published_change_reaches_only_new_conversations(talk, mode):
    from caller_runtime.services.conversation_agents import build_agents

    await talk.start(mode, "routing", "b-entry")
    talk.publish(3)
    await talk.ask("Synthetic beta request")
    await talk.ask("Synthetic second request")
    assert models(talk.requests) == [FAST, FAST, FAST]
    new = talk.cache.pin()
    assert new.revision_number == 3
    slot, work = talk.controller.policy.slot, talk.work()
    strong = talk.adapter.model_for(slot, work)
    fast = talk.adapter.model_for(slot, work, fast=True)
    agents = build_agents(
        new,
        model=strong,
        fast_model=fast,
        mode=mode,
        capabilities=lambda _: [],
        policy_tools=lambda _: [],
    )
    assert {agent.model for agent in agents.values()} == {strong}
    await talk.end()


@MODES
async def test_fast_without_a_second_model_uses_the_strong_one(talk, mode):
    talk.adapter.fast_deployment = None
    await talk.start(mode, "routing", "b-entry")
    await talk.ask("Synthetic beta request")
    assert models(talk.requests) == [STRONG, STRONG]
    assert set(talk.hashes) == {talk.adapter.binding_hash}
    await talk.end()


@MODES
async def test_without_a_choice_the_requests_are_those_of_today(talk, mode):
    await talk.start(mode)
    await talk.ask("Synthetic beta request")
    assert models(talk.requests) == [STRONG, STRONG]
    # The hash that a runtime from before the second model records for this binding.
    binding = {
        "deployment": STRONG,
        "endpoint": "https://approved-fixture.openai.azure.com",
        "mode": "responses",
    }
    today = hashlib.sha256(json.dumps(binding, separators=(",", ":")).encode()).hexdigest()
    assert set(talk.hashes) == {today}
    await talk.end()


@MODES
@pytest.mark.parametrize("fault", ["failed", "slow"])
async def test_a_faulty_fast_request_ends_as_with_the_strong_model(talk, mode, fault):
    await talk.start(mode, "routing")
    if fault == "failed":
        talk.controls["stream_status"] = 503
        await talk.ask("Synthetic beta request")
    else:
        talk.controls["blocked"] = True
        asking = asyncio.create_task(talk.ask("Synthetic beta request"))
        await asyncio.wait_for(talk.entered.wait(), 1)
        talk.clock.advance(31 if mode == "speech" else 21)
        talk.release()
        await asking
    # No second request, and above all none to the strong model instead.
    assert models(talk.requests) == [FAST]
    assert "text.completed" not in [message["type"] for message in talk.messages]
    await talk.end()


async def test_shortening_and_the_check_before_a_call_stay_strong(talk):
    await talk.start("text", "welcome", "routing", "goodbye", "b-entry")
    talk.controls["prepare"] = True
    slot, work = talk.controller.policy.slot, talk.work()
    await talk.adapter.ready(slot, work, instructions="Synthetic instructions")
    await talk.adapter.condense(
        slot, work, instructions="Synthetic instructions", inputs=[{"role": "user", "content": "x"}]
    )
    assert models(talk.requests) == models(talk.controls["condense_requests"]) == [STRONG]
    await talk.end()


@pytest.mark.parametrize("kind", KINDS)
def test_a_tested_draft_uses_its_own_choice_and_the_judge_stays_strong(
    case, kind, text_execution_case
):
    controls, requests = text_execution_case[4], text_execution_case[3]
    controls["greeting"] = "Synthetic hello"
    mode = "speech" if kind == "speech" else "text"
    chosen(case.tested, "welcome")
    case.runtime.options = case.runtime.options.model_copy(update={"text_fast_deployment": FAST})

    async def scenario():
        permit = case.permit(1, actor="manager-1", mode=mode)
        beside = await case.runtime.start(permit, emit=case.emit)
        tested = await case.runtime.start(case.named(2, kind), emit=case.emit)
        for controller in (beside, tested):
            now = case.clock.utc_now()
            before = len(controls.get("greeting_requests", []))
            await controller.greeting_text(mode, WorkBudget(now, now + timedelta(seconds=9)))
            assert len(controls["greeting_requests"]) == before + 1
        assert models(controls["greeting_requests"][-2:]) == [STRONG, FAST]
        # The check before a voice call, for both.
        assert set(models(requests)) <= {STRONG}
        for controller in (beside, tested):
            assert await controller.close()

    case.run(scenario)
    # Judges and the words of simulated callers.
    case.runtime.router()
    assert case.runtime.caller_model.deployment == STRONG
