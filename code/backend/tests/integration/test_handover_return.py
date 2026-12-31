"""An agent can return to the entry agent of its own community (feature 659).

The communities and arrows are those of revision R16: Billing Desk and Tech Desk are the entry
agents, and an arrow leads only from them to Order Status and Device Repair, never back. The model
doubles choose the handover; the tests check that it is offered, applied and answered.
"""

import json

import pytest

from tests.contract.test_text_endpoint import REPLY
from tests.integration import test_handover_paths as paths
from tests.integration.test_handover_boundaries import (
    MODES,
    ask,
    finish,
    handover_tools,
    start,
    streamed,
)
from tests.integration.test_handover_paths import hand
from tests.integration.test_handover_paths import runtime_revision_v2 as runtime_revision_v2
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def arrows_of_r16(monkeypatch):
    """`runtime_revision_v2` builds its graph from these tables."""
    agents = (
        ("bill-1", "Billing Desk", "billing", "Invoices and payments"),
        ("bill-2", "Order Status", "billing", "Where an order is"),
        ("tech-1", "Tech Desk", "tech", "Faults and outages"),
        ("tech-2", "Device Repair", "tech", "Repairs of devices"),
        ("int-1", "Internal desk", "internal", "Internal escalations"),
        ("int-2", "Internal peer", "internal", "Internal reviews"),
    )
    monkeypatch.setattr(paths, "AGENTS", agents)
    peers = (("bill-1", "bill-2"), ("tech-1", "tech-2"), ("int-1", "int-2"))
    monkeypatch.setattr(paths, "PEERS", peers)


def applied(controller):
    return [
        (entry.handover.source_agent_id, entry.handover.destination_agent_id, entry.handover.path)
        for entry in controller.history.entries
        if entry.kind == "handover" and entry.handover.outcome == "applied"
    ]


@MODES
@pytest.mark.parametrize(
    ("agent", "entry", "community", "first", "then"),
    [
        (
            "bill-2",
            "bill-1",
            "billing",
            "Can you check order 4711 for me?",
            "I also think I was charged twice on invoice 2002.",
        ),
        (
            "tech-2",
            "tech-1",
            "tech",
            "Is my phone repaired?",
            "The internet at home is down as well.",
        ),
    ],
)
async def test_an_agent_returns_to_the_entry_agent_of_its_community(
    mode,
    agent,
    entry,
    community,
    first,
    then,
    admission_case,
    live_case,
    text_execution_case,
    runtime_revision_v2,
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controls["wire_actions"] = [(hand(revision, "routing", agent), {})]
    await ask(session, text_execution_case, first)
    assert controller.policy.active_agent_id == agent
    offered = [item for item in controller.policy.offered() if item.agent_id == entry]
    assert [(item.path, item.community_id) for item in offered] == [("peer", community)]
    assert offered[0].name in handover_tools(streamed(requests)[-1])

    controls["wire_actions"] = [(offered[0].name, {})]
    await ask(session, text_execution_case, then)
    assert controller.policy.active_agent_id == entry
    assert applied(controller)[-1] == (agent, entry, "peer")
    received = streamed(requests)[-1]
    assert "Synthetic prompt for " + entry in received["instructions"]
    seen = json.dumps(received["input"])
    assert first in seen and REPLY in seen and then in seen
    answer = controller.history.entries[-1]
    assert (answer.agent_id, answer.content) == (entry, REPLY)
    assert not any(message["type"] == "error" for message in messages)
    await finish(session, adapter)
