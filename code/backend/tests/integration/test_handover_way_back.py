"""What else holds for the way back to an agent's own entry agent (feature 659).

`test_handover_return.py` stays as it was when it reproduced the fault, so these tests have their
own file. They use the same communities and arrows, those of revision R16.
"""

import hashlib
from datetime import timedelta

import pytest

from tests.integration import test_handover_paths as paths
from tests.integration.test_handover_boundaries import (
    MODES,
    ask,
    finish,
    start,
)
from tests.integration.test_handover_paths import hand
from tests.integration.test_handover_paths import runtime_revision_v2 as runtime_revision_v2
from tests.integration.test_handover_return import applied
from tests.integration.test_handover_return import arrows_of_r16 as arrows_of_r16
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("answers_are_spoken")]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@MODES
async def test_the_entry_agent_hands_on_along_its_arrow_after_a_return(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    await ask(session, text_execution_case, "Where is order 4711?")
    controls["wire_actions"] = [(hand(revision, "bill-2", "bill-1"), {})]
    await ask(session, text_execution_case, "I was charged twice on invoice 2002.")
    controls["wire_actions"] = [(hand(revision, "bill-1", "bill-2"), {})]
    await ask(session, text_execution_case, "And where is order 4712?")
    assert controller.policy.active_agent_id == "bill-2"
    assert applied(controller)[-2:] == [("bill-2", "bill-1", "peer"), ("bill-1", "bill-2", "peer")]
    assert not any(message["type"] == "error" for message in messages)
    await finish(session, adapter)


@pytest.fixture
def refund_desk(arrows_of_r16, monkeypatch):
    """One more agent of Billing, to which no arrow leads."""
    agent = ("bill-3", "Refund Desk", "billing", "Refunds")
    monkeypatch.setattr(paths, "AGENTS", (*paths.AGENTS, agent))


async def test_a_colleague_without_an_arrow_is_neither_offered_nor_reached(
    refund_desk, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    from caller_runtime.domain.conversation import WorkBudget

    revision = runtime_revision_v2()
    clock = admission_case[3]
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start("text", admission_case, live_case, text_execution_case)
    policy = session.controller.policy
    controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    await ask(session, text_execution_case, "Where is order 4711?")
    now = clock.utc_now()
    work = WorkBudget(now, now + timedelta(seconds=20))
    for agent, target in (("bill-2", "bill-3"), ("bill-1", "bill-3")):
        assert policy.active_agent_id == agent
        assert target not in [item.agent_id for item in policy.offered()]
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover(target, "peer", work)
        assert policy.active_agent_id == agent
        if agent == "bill-2":
            await policy.handover("bill-1", "peer", work)
    await finish(session, adapter)


def test_a_revision_that_was_stored_before_the_change_offers_the_way_back(runtime_revision_v2):
    from caller_runtime.domain.configuration import GRAPH_FIELDS, RevisionSnapshot, encoded
    from caller_runtime.services.handover_rules import destinations

    document = runtime_revision_v2()
    # The first schema version, which has no descriptions yet.
    document["schemaVersion"] = "2.0.0"
    for agent in document["agents"]:
        agent.pop("description", None)
    policy = {key: document[key] for key in GRAPH_FIELDS}
    document["policyHash"] = hashlib.sha256(encoded(policy)).hexdigest()
    snapshot = RevisionSnapshot.validate(document, etag='"stored"')
    for agent, entry in (("bill-2", "bill-1"), ("tech-2", "tech-1"), ("int-2", "int-1")):
        assert destinations(snapshot, agent)[-1].agent_id == entry
