"""Handover load and failure behavior at the declared capacity (feature 007, T078, SC-005).

Five voice sessions occupy the five slots at once. In each, the first delegation is condensed
first, then handed from Routing to beta's entry agent, which tries a handover it may not make
(refused) and answers; the second delegation arrives before its transcript has caught up and is
handed on to a colleague. Nothing is refused at admission, every answer after a handover starts
within the work budget, each session keeps its one Live attempt, and every slot is released.

A second test offers Routing, and an agent, the largest configuration, 200 agents in 50
communities (features 587 and 672).
"""

import copy
import json
import struct
import time
from contextlib import ExitStack

from caller_runtime.services.speech_parts import ANSWER_NOTE
from tests.contract.test_voice_endpoint import admission_case as admission_case
from tests.contract.test_voice_endpoint import authority_slots, wait_for
from tests.contract.test_voice_endpoint import authority_store as authority_store
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import live_case as live_case
from tests.contract.test_voice_endpoint import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.contract.test_voice_endpoint import signed_test_permit as signed_test_permit
from tests.contract.test_voice_endpoint import text_execution_case as text_execution_case
from tests.load.test_greeting_capacity import SLOTS, open_voice_sessions, provider_event, stop
from tests.unit.test_conversation import handoff_to
from tests.unit.test_handover_rules import snapshot_of

REPLY = "Synthetic shared streamed reply"
# The first answer of a conversation without a greeting says once that it is an AI (feature 604).
# This double never speaks an answer, so the caller hasn't heard it and the next one says it, too.
FIRST_REPLY = f"I'm your digital assistant \u2013 {REPLY}"
WORK_BUDGET_SECONDS = 30


def route(body):
    """The model double's choice for one request, by agent and by what came last."""
    instructions, items = body["instructions"], body["input"]
    last = items[-1] if items else {}
    if "Synthetic routing prompt" in instructions:
        return handoff_to(body, "Synthetic beta routing"), {}
    if "Synthetic prompt for b-entry" in instructions:
        if last.get("output") == "applied":
            # An argument a colleague handover does not take: refused_graph.
            return handoff_to(body, "b-peer"), {"community_id": "alpha"}
        if last.get("role") == "user":
            return handoff_to(body, "b-peer"), {}
    return None


def transcript(text, start_ms, end_ms, event_id):
    return {
        "type": "session.input_transcript.delta",
        "delta": text,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "event_id": event_id,
    }


def delegation(identifier, offset_ms):
    return {
        "type": "session.delegation.created",
        "delegation": {"id": identifier, "type": "delegation", "target": "client"},
        "offset_ms": offset_ms,
    }


SPOKEN = ANSWER_NOTE + REPLY


def answered(provider, delegation_id):
    return [
        event["content"]
        for event in provider.sent
        if event["type"] == "session.commentary.append" and event["delegation_id"] == delegation_id
    ]


def test_five_voice_sessions_hand_over_refuse_condense_and_release_their_slots(
    endpoint, monkeypatch
):
    from caller_runtime.api import voice
    from caller_runtime.services import condensing, conversation

    # The first caller turn alone is above the lowered threshold, so each session condenses once.
    monkeypatch.setattr(condensing, "CONDENSE_ABOVE", 2048)
    monkeypatch.setattr(condensing, "CONDENSE_BELOW", 1536)
    monkeypatch.setattr(condensing, "SUMMARY_BYTES", 64)
    # The double never speaks a remark or an answer, and these sockets send nothing while the five
    # sessions work in turn; neither the waits for words nor the client-silence end is under test.
    monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 0.2)
    monkeypatch.setattr(conversation, "ANSWER_START_SECONDS", 0.2)
    monkeypatch.setattr(voice, "CLIENT_SILENCE_SECONDS", 60.0)
    endpoint.controls["route"] = route
    telemetry = endpoint.client.app.state.telemetry
    with ExitStack() as stack:
        sessions = open_voice_sessions(endpoint, stack)
        endpoint.controls["prepare"] = False
        providers = endpoint.provider_sockets
        assert len(providers) == SLOTS
        for socket, ready in sessions:
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        for index, provider in enumerate(providers):
            wait_for(
                lambda provider=provider: [
                    e for e in provider.sent if e["type"] == "session.input_audio.append"
                ]
            )
            provider_event(
                endpoint, index, transcript("First request " + "x" * 3000, 0, 40, "event_first")
            )
            provider_event(endpoint, index, delegation(f"delegation-first-{index}", 40))
        for index, provider in enumerate(providers):
            wait_for(
                lambda p=provider, i=index: (
                    ANSWER_NOTE + FIRST_REPLY in answered(p, f"delegation-first-{i}")
                ),
                timeout=10,
            )
        # The second delegation comes before the rest of its transcript (a slow transcript).
        for index in range(SLOTS):
            provider_event(endpoint, index, transcript("Second", 2000, 2050, "event_second"))
            provider_event(endpoint, index, delegation(f"delegation-second-{index}", 2100))
        time.sleep(0.2)
        for index in range(SLOTS):
            provider_event(endpoint, index, transcript(" request", 2050, 2100, "event_rest"))
        for index, provider in enumerate(providers):
            wait_for(
                lambda p=provider, i=index: (
                    ANSWER_NOTE + FIRST_REPLY in answered(p, f"delegation-second-{i}")
                ),
                timeout=10,
            )
        # One Live attempt per session, across both agent changes.
        assert all(
            [e["type"] for e in provider.sent].count("session.start") == 1 for provider in providers
        )
        for socket, ready in sessions:
            stop(socket, ready)
    # Every slot is released and its Live attempt settled.
    assert not authority_slots(endpoint)
    events = telemetry.events
    handovers = [e for e in events if e["event"] == "test.handover"]
    applied = [(e["path"]) for e in handovers if e["outcome"] == "success"]
    assert sorted(applied) == sorted(["lifecycle", "routing", "peer"] * SLOTS)
    refused = [e["reason_code"] for e in handovers if e["outcome"] == "failure"]
    assert refused == ["refused_graph"] * SLOTS
    condensed = [e for e in events if e["event"] == "test.history" and e["reason_code"] != "ready"]
    assert [e["reason_code"] for e in condensed] == ["condensed"] * SLOTS
    # SC-005 target: no answer after a handover outside the work budget.
    delays = [float(e["value"]) for e in events if e.get("measurement") == "handover_seconds"]
    assert len(delays) == 2 * SLOTS and all(delay <= WORK_BUDGET_SECONDS for delay in delays)
    assert not [e for e in events if e.get("reason_code") == "refused_budget"]
    assert not [e for e in events if e["event"] == "test.work" and e["outcome"] == "failure"]
    admissions = [e for e in events if e["event"] == "test.admission"]
    assert admissions and all(e["outcome"] == "success" for e in admissions)
    delegations = [e for e in events if e["event"] == "test.delegation"]
    assert len(delegations) == 2 * SLOTS
    assert sorted(e["handed_on"] for e in delegations) == ["true"] * (2 * SLOTS)
    assert "First request" not in json.dumps(events)


def test_routing_reaches_the_agents_of_the_largest_configuration_that_fit(runtime_revision_v2):
    """200 agents in 50 communities (SC-005): the offer is built fast and fits the model request."""
    from agents import Agent

    from caller_runtime.adapters.foundry_text import request_size
    from caller_runtime.services.conversation_agents import destination_handoff
    from caller_runtime.services.handover_rules import destinations, with_fallback

    document = copy.deepcopy(runtime_revision_v2())
    fixed = [agent for agent in document["agents"] if agent["role"] != "ordinary"]
    pattern = next(agent for agent in document["agents"] if agent["agentId"] == "b-peer")
    pattern["capabilityAssignments"] = []
    community = document["communities"][0]
    document["agents"] = fixed + [
        {
            **pattern,
            "agentId": f"agent-{index}",
            "name": f"Agent {index:03}",
            "description": f"Handles synthetic requests of kind {index} " + "x" * 200,
            "communityId": f"community-{index % 50}",
        }
        for index in range(200 - len(fixed))
    ]
    document["communities"] = [
        {**community, "communityId": f"community-{index}", "entryAgentId": f"agent-{index}"}
        for index in range(50)
    ]
    document["relationships"] = document["communityConnections"] = document["tools"] = []
    snapshot = snapshot_of(document)
    started = time.perf_counter()
    offered = destinations(snapshot, "routing")
    assert time.perf_counter() - started < 1
    assert len(offered) == 198 and sum(item.optional for item in offered) == 147
    assert len({item.agent_id for item in offered}) == 198

    def size(items):
        handoffs = [
            destination_handoff(
                item, Agent(name=item.agent_name), enabled=True, invoke=lambda arguments: None
            )
            for item in with_fallback(items)
        ]
        return request_size("Synthetic routing prompt", "x" * 1000, [], handoffs)

    required = [item for item in offered if not item.optional]
    assert required == offered[:51] and size(required) <= 131072 < size(offered)
    fitting = max(count for count in range(51, 199) if size(offered[:count]) <= 131072)
    assert 51 < fitting < 128

    # An agent is still offered everything, and what it is told keeps its limit (feature 672).
    started = time.perf_counter()
    offered = destinations(snapshot, "agent-60")
    assert time.perf_counter() - started < 1
    assert [item.path for item in offered] == ["lifecycle", "routing", "peer"]
    assert len(offered[1].community_choices) == 49
    assert len(offered[1].description) <= 1000
    document["communityConnections"] = [
        {
            "connectionId": f"connection-{index}",
            "sourceCommunityId": "community-10",
            "targetCommunityId": f"community-{index}",
            "allowedContextFields": [],
        }
        for index in range(50)
        if index != 10
    ]
    offered = destinations(snapshot_of(document), "agent-60")
    direct = [item for item in offered if item.path == "direct"]
    assert len(direct) == 49 and len(offered) == 51
    assert all("Agents: Agent 0" in item.description for item in direct)
    assert max(len(item.description) for item in direct) <= 1000
