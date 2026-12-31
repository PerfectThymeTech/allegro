"""An agent is told what the other communities and their agents do (feature 672).

The communities and arrows are those of revision R16. The two communities aren't connected, so each
agent reaches the other one only through Routing; Tech Desk is also checked with the connection
from Billing to Technical Support. The tests read what the model gets while the agent is active.
"""

import pytest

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

AGENTS = (
    ("bill-1", "Billing Desk", "billing", "Invoices, payments, orders and deliveries"),
    ("bill-2", "Order Status", "billing", "Where an order is and when its delivery comes"),
    ("tech-1", "Tech Desk", "tech", "Broken devices, faults and outages"),
    ("tech-2", "Device Repair", "tech", "Repairs of phones and routers"),
    ("int-1", "Internal desk", "internal", "Internal escalations"),
    ("int-2", "Internal peer", "internal", "Internal reviews"),
)
COMMUNITIES = (
    ("billing", "Billing", "Bills, refunds, orders and deliveries", "bill-1", True),
    ("tech", "Technical Support", "Devices that are broken or in repair", "tech-1", True),
    ("internal", "Internal", "Internal escalations only", "int-1", False),
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def graph_of_r16(monkeypatch, connections):
    """`runtime_revision_v2` builds its graph from these tables."""
    monkeypatch.setattr(paths, "AGENTS", AGENTS)
    monkeypatch.setattr(paths, "COMMUNITIES", COMMUNITIES)
    peers = (("bill-1", "bill-2"), ("tech-1", "tech-2"), ("int-1", "int-2"))
    monkeypatch.setattr(paths, "PEERS", peers)
    monkeypatch.setattr(paths, "CONNECTIONS", connections)


@MODES
@pytest.mark.parametrize(
    ("agent", "other", "connections"),
    [
        ("bill-1", "tech", ()),
        ("bill-2", "tech", ()),
        ("tech-1", "billing", ()),
        ("tech-2", "billing", ()),
        ("tech-1", "billing", (("billing", "tech"),)),
    ],
)
async def test_an_agent_is_told_what_the_other_community_does(
    mode,
    agent,
    other,
    connections,
    admission_case,
    live_case,
    text_execution_case,
    runtime_revision_v2,
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controls["wire_actions"] = [(hand(revision, "routing", agent), {})]
    await ask(session, text_execution_case, "Could you help me?")
    assert session.controller.policy.active_agent_id == agent

    told = handover_tools(streamed(requests)[-1])[hand(revision, agent, "routing")]
    (community,) = [row for row in COMMUNITIES if row[0] == other]
    colleagues = [row for row in AGENTS if row[2] == other]
    assert community[1] in told
    expected = [community[2], *(text for row in colleagues for text in (row[1], row[3]))]
    assert [text for text in expected if text not in told] == []
    assert "Internal" not in told
    await finish(session, adapter)
