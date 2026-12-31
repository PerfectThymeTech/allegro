"""An agent that isn't sure who can help lets Routing choose (feature 672).

The communities and arrows are those of revision R16, as in `test_know_other_teams.py`. One more
community is connected to Technical Support, so its agents reach it directly and Routing can't
after "not sure".
"""

import hashlib
from datetime import timedelta

import pytest

from caller_runtime.domain.configuration import (
    GRAPH_FIELDS,
    OPTIONAL_GRAPH_FIELDS,
    RevisionSnapshot,
    encoded,
)
from caller_runtime.domain.conversation import WorkBudget
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.handover_rules import NOT_SURE
from tests.contract.test_text_endpoint import FIRST_REPLY, REPLY
from tests.contract.test_text_endpoint import endpoint as endpoint
from tests.doubles import parse_sse
from tests.integration import test_handover_paths as paths
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_handover_boundaries import (
    MODES,
    ask,
    finish,
    handover_tools,
    refusals,
    start,
    streamed,
)
from tests.integration.test_handover_paths import hand
from tests.integration.test_handover_paths import runtime_revision_v2 as runtime_revision_v2
from tests.integration.test_handover_return import applied
from tests.integration.test_handover_way_back import starting_at
from tests.integration.test_know_other_teams import AGENTS, COMMUNITIES
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken")

UNSURE = {"community_id": NOT_SURE}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def graph_of_r16(monkeypatch):
    """`runtime_revision_v2` builds its graph from these tables."""
    shop = ("shop-1", "Shop Desk", "shop", "New phones and contracts")
    monkeypatch.setattr(paths, "AGENTS", (*AGENTS, shop))
    community = ("shop", "Shop", "New phones and contracts", "shop-1", True)
    monkeypatch.setattr(paths, "COMMUNITIES", (*COMMUNITIES, community))
    peers = (("bill-1", "bill-2"), ("tech-1", "tech-2"), ("int-1", "int-2"))
    monkeypatch.setattr(paths, "PEERS", peers)
    monkeypatch.setattr(paths, "CONNECTIONS", (("tech", "shop"),))


def routed(revision, *agents):
    """The names under which Routing is offered these agents."""
    return {hand(revision, "routing", agent) for agent in agents}


@pytest.mark.anyio
@MODES
async def test_routing_chooses_for_an_agent_that_is_not_sure(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    controls["wire_actions"] = [
        (hand(revision, "tech-1", "routing"), UNSURE),
        (hand(revision, "routing", "bill-2"), {}),
    ]
    await ask(session, text_execution_case, "Could you tell me where my order 4711 is?")
    # Only what Tech Desk could have named: not its own team, the connected Shop or Goodbye.
    routing = streamed(requests)[-2]
    assert set(handover_tools(routing)) == routed(revision, "bill-1", "bill-2")
    assert applied(controller)[-2:] == [
        ("tech-1", "routing", "routing"),
        ("routing", "bill-2", "routing"),
    ]
    records = [entry.handover for entry in controller.history.entries if entry.kind == "handover"]
    assert records[-2].target_community_id is None
    assert controller.policy.pending_destination is None
    answer = controller.history.entries[-1]
    assert (answer.agent_id, answer.content) == ("bill-2", REPLY)
    assert refusals(controller) == []
    assert not any(message["type"] == "error" for message in messages)
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
async def test_the_limit_holds_after_a_question_of_routing_and_ends_with_its_handover(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    policy = session.controller.policy
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    controls["wire_actions"] = [(hand(revision, "tech-1", "routing"), UNSURE)]
    await ask(session, text_execution_case, "Could you check something else?")
    assert (policy.active_agent_id, policy.active_community_id) == ("routing", "tech")
    assert policy.pending_destination == "tech"
    # A handover that Routing isn't offered meanwhile is refused.
    limited = routed(revision, "bill-1", "bill-2")
    refused = [item for item in policy.offered() if not policy.enabled(item)]
    assert {item.agent_id for item in refused} == {"tech-1", "tech-2", "shop-1", "goodbye"}
    controls["wire_actions"] = [(hand(revision, "routing", "bill-1"), {})]
    await ask(session, text_execution_case, "It's about my invoice.")
    assert set(handover_tools(streamed(requests)[-2])) == limited
    assert (policy.active_agent_id, policy.pending_destination) == ("bill-1", None)
    # The transfer is over: a later one to a named community has only this community.
    controls["wire_actions"] = [
        (hand(revision, "bill-1", "routing"), {"community_id": "tech"}),
    ]
    await ask(session, text_execution_case, "And my phone is broken.")
    offered = set(handover_tools(streamed(requests)[-1]))
    assert offered == routed(revision, "tech-1", "tech-2")
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
async def test_a_destination_outside_the_limit_is_refused(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    clock = admission_case[3]
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    policy = session.controller.policy
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    now = clock.utc_now()
    work = WorkBudget(now, now + timedelta(seconds=20))
    # Neither no choice, nor the own community, which only stands for "not sure" in the store.
    for choice in (None, "tech", "shop", "internal", "not_sure"):
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover("routing", "routing", work, community_id=choice)
    assert policy.active_agent_id == "tech-1"
    await policy.handover("routing", "routing", work, community_id=NOT_SURE)
    for agent, path in (("tech-2", "routing"), ("shop-1", "routing"), ("goodbye", "lifecycle")):
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover(agent, path, work)
    assert (policy.active_agent_id, policy.pending_destination) == ("routing", "tech")
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
@pytest.mark.parametrize(("step", "goes_on"), [(6, True), (7, False)])
async def test_an_answer_of_routing_in_the_last_steps_ends_the_limit(
    mode,
    step,
    goes_on,
    monkeypatch,
    admission_case,
    live_case,
    text_execution_case,
    runtime_revision_v2,
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    policy = session.controller.policy
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    controls["wire_actions"] = [(hand(revision, "tech-1", "routing"), UNSURE)]
    with monkeypatch.context() as patch:
        starting_at(patch, step - 3)
        await ask(session, text_execution_case, "Could you check something else?")
    assert policy.active_agent_id == "routing"
    assert policy.pending_destination == ("tech" if goes_on else None)
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
async def test_refused_handovers_to_routing_name_no_community(
    mode, monkeypatch, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    service = admission_case[0]
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    transition = service.transition

    async def raced(*arguments, **keywords):
        if keywords.get("target_agent_id") == "routing":
            raise AdmissionError("stale_agent_epoch")
        return await transition(*arguments, **keywords)

    monkeypatch.setattr(service, "transition", raced)
    controls["wire_actions"] = [
        # Without any choice, and with one that another request won.
        (hand(revision, "tech-1", "routing"), {}),
        (hand(revision, "tech-1", "routing"), UNSURE),
    ]
    await ask(session, text_execution_case, "Could you check something else?")
    assert refusals(controller) == [("routing", "refused_graph"), ("routing", "refused_stale")]
    records = [entry.handover for entry in controller.history.entries if entry.kind == "handover"]
    assert [record.target_community_id for record in records[-2:]] == [None, None]
    assert controller.policy.active_agent_id == "tech-1"
    assert controller.policy.pending_destination is None
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
async def test_a_revision_with_its_own_platform_rules_offers_not_sure(
    mode, monkeypatch, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    current = RevisionSnapshot.for_runtime
    older = {"textPlatformRules": "Older stored rules", "voicePlatformRules": "Older stored rules"}

    def with_older_rules(self):
        graph = current(self)
        return graph | {"conversationSettings": (graph.get("conversationSettings") or {}) | older}

    monkeypatch.setattr(RevisionSnapshot, "for_runtime", with_older_rules)
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    request = streamed(requests)[-1]
    assert "Older stored rules" in request["instructions"]
    name = hand(revision, "tech-1", "routing")
    (tool,) = [tool for tool in request["tools"] if tool["name"] == name]
    choice = tool["parameters"]["properties"]["community_id"]
    assert choice["enum"] == ["billing", NOT_SURE]
    assert "not sure" in choice["description"]
    await finish(session, adapter)


@pytest.mark.anyio
@MODES
async def test_two_agents_that_are_never_sure_end_with_an_answer(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    # Steps: Tech Desk (1, 2), Routing (3, 4), Billing Desk (5, 6), Routing (7), which only answers.
    controls["wire_actions"] = [
        (hand(revision, "tech-1", "routing"), UNSURE),
        (hand(revision, "routing", "bill-1"), {}),
        (hand(revision, "bill-1", "routing"), UNSURE),
    ]
    await ask(session, text_execution_case, "Who can help me with this?")
    assert handover_tools(streamed(requests)[-1]) == {}
    assert controller.history.entries[-1].content in (FIRST_REPLY, REPLY)
    assert controller.policy.pending_destination is None
    assert refusals(controller) == []
    assert not any(message["type"] == "error" for message in messages)
    await finish(session, adapter)


def stored_transfer(endpoint, revision):
    """A stored conversation in which Tech Desk wasn't sure and Routing asked the user."""
    endpoint.controls["wire_actions"] = [(hand(revision, "routing", "tech-1"), {})]
    key = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    endpoint.controls["wire_actions"] = [(hand(revision, "tech-1", "routing"), UNSURE)]
    parse_sse(endpoint.post(2, conversationId=key).text)
    record = endpoint.history.records[key]
    assert (record["activeAgentId"], record["activeCommunityId"]) == ("routing", "tech")
    assert record["pendingDestination"] == "tech"
    return key


def test_a_stored_conversation_goes_on_with_the_same_limit(endpoint, runtime_revision_v2):
    revision = runtime_revision_v2()
    key = stored_transfer(endpoint, revision)
    endpoint.controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    parse_sse(endpoint.post(3, conversationId=key, text="My order 4711.").text)
    routing = streamed(endpoint.requests)[-2]
    assert set(handover_tools(routing)) == routed(revision, "bill-1", "bill-2")
    record = endpoint.history.records[key]
    assert (record["activeAgentId"], record["pendingDestination"]) == ("bill-2", None)


def snapshot_of(document):
    policy = {
        key: document[key] for key in (*GRAPH_FIELDS, *OPTIONAL_GRAPH_FIELDS) if key in document
    }
    document["policyHash"] = hashlib.sha256(encoded(policy)).hexdigest()
    return RevisionSnapshot.validate(document, etag='"later"')


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("change", "reached"),
    [
        ("none", {"bill-1", "bill-2"}),
        # A later revision: what the agent could name now counts.
        ("disconnected", {"bill-1", "bill-2", "shop-1"}),
        ("alone", None),
        ("elsewhere", None),
    ],
)
async def test_a_restored_transfer_follows_the_current_revision(
    change,
    reached,
    admission_case,
    live_case,
    text_execution_case,
    runtime_revision_v2,
    monkeypatch,
):
    clock = admission_case[3]
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start("text", admission_case, live_case, text_execution_case)
    policy = session.controller.policy
    revision = runtime_revision_v2()
    if change == "disconnected":
        revision["communityConnections"] = []
    elif change == "alone":
        for community in revision["communities"]:
            community["routable"] = community["communityId"] == "tech"
    policy.snapshot = snapshot_of(revision)
    now = clock.utc_now()
    work = WorkBudget(now, now + timedelta(seconds=20))
    agent = "tech-1" if change == "elsewhere" else "routing"
    assert await policy.restore_position(agent, "tech", work)
    policy.restore_pending("tech")
    if reached is None:
        assert policy.pending_destination is None
        assert all(policy.enabled(item) for item in policy.offered())
    else:
        assert policy.pending_destination == "tech"
        offered = policy.offered()
        with monkeypatch.context() as patched:
            # The configuration isn't read again for each agent: there can be 200.
            patched.setattr(RevisionSnapshot, "for_runtime", lambda self: pytest.fail("read again"))
            allowed = {item.agent_id for item in offered if policy.enabled(item)}
        assert allowed == reached
    await finish(session, adapter)
