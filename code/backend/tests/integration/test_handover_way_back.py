"""What else holds for the way back to an agent's own entry agent (feature 659).

`test_handover_return.py` stays as it was when it reproduced the fault, so these tests have their
own file. They use the same communities and arrows, those of revision R16.
"""

import hashlib
from datetime import timedelta

import httpx2
import pytest

from caller_runtime.services.delegation import DelegationQueue
from tests.contract.test_text_endpoint import FIRST_REPLY, REPLY
from tests.doubles import LOOKUP
from tests.integration import test_handover_paths as paths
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


SENTENCE = (
    "Another agent already had this request and passed it on: don't hand the same part of it back, "
    "and if no other agent clearly fits, say what you can't do and what you can."
)
TO_ENTRY, TO_COLLEAGUE = ("bill-2", "bill-1"), ("bill-1", "bill-2")


def note(request):
    """The last paragraph of an agent's instructions."""
    return request["instructions"].rpartition("\n\n")[2]


def names(request):
    return sorted(tool["name"] for tool in request.get("tools", []))


@pytest.fixture
def order_lookup(arrows_of_r16, monkeypatch):
    """Order Status has a tool."""
    monkeypatch.setattr(paths, "TOOL_USERS", ("bill-2",))


@MODES
async def test_a_loop_ends_with_an_answer_instead_of_an_error(
    mode, order_lookup, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controller = session.controller
    controller.capability_client = object()
    # Steps: Routing (1) and its handoff (2), Order Status (3, 4), Billing Desk (5, 6) and Order
    # Status again (7), which has no handover left.
    controls["wire_actions"] = [
        (hand(revision, "routing", "bill-2"), {}),
        (hand(revision, *TO_ENTRY), {}),
        (hand(revision, *TO_COLLEAGUE), {}),
    ]
    await ask(session, text_execution_case, "Change the bank account of the company.")
    routing, first, second, last = streamed(requests)
    assert applied(controller)[1:] == [(*TO_ENTRY, "peer"), (*TO_COLLEAGUE, "peer")]
    assert SENTENCE not in routing["instructions"] + first["instructions"]
    assert note(second) == SENTENCE
    assert LOOKUP in names(first) and names(last) == []
    assert SENTENCE not in last["instructions"]
    assert note(last).startswith("Answer the caller now")
    assert "Say what you can't do and what you can." in note(last)
    answer = controller.history.entries[-1]
    assert (answer.agent_id, answer.content) == ("bill-2", FIRST_REPLY)
    assert refusals(controller) == []
    assert not any(message["type"] == "error" for message in messages)

    await ask(session, text_execution_case, "Where is order 4711?")
    request = streamed(requests)[-1]
    assert "Answer the caller now" not in request["instructions"]
    assert SENTENCE not in request["instructions"]
    assert set(handover_tools(first)) == set(handover_tools(request))
    assert controller.history.entries[-1].content == REPLY
    assert not any(message["type"] == "error" for message in messages)
    await finish(session, adapter)


async def test_the_second_part_of_a_request_can_go_back(
    admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start("text", admission_case, live_case, text_execution_case)
    controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    await ask(session, text_execution_case, "Where is order 4711?")
    # Steps: Order Status (1, 2), Billing Desk (3, 4), Order Status (5).
    controls["wire_actions"] = [
        (hand(revision, *TO_ENTRY), {}),
        (hand(revision, *TO_COLLEAGUE), {}),
    ]
    await ask(session, text_execution_case, "I was charged twice. And where is order 4712?")
    back = streamed(requests)[-1]
    assert session.controller.policy.active_agent_id == "bill-2"
    assert note(back) == SENTENCE and handover_tools(back)
    await finish(session, adapter)


def starting_at(monkeypatch, steps):
    """The next request starts with this many steps used."""
    take = DelegationQueue.take

    def used(self, *, now):
        item = take(self, now=now)
        if item is not None:
            item.steps = steps
        return item

    monkeypatch.setattr(DelegationQueue, "take", used)


@MODES
@pytest.mark.parametrize("step", [6, 7, 8])
async def test_a_request_that_nobody_handed_on_has_tools_until_the_last_steps(
    mode,
    step,
    order_lookup,
    monkeypatch,
    admission_case,
    live_case,
    text_execution_case,
    runtime_revision_v2,
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    session.controller.capability_client = object()
    controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    await ask(session, text_execution_case, "Where is order 4711?")
    starting_at(monkeypatch, step - 1)
    await ask(session, text_execution_case, "And my invoice?")
    request = streamed(requests)[-1]
    assert bool(handover_tools(request)) is (step == 6)
    assert set(names(request)) - set(handover_tools(request)) == ({LOOKUP} if step == 6 else set())
    assert note(request).startswith("Answer the caller now") is (step > 6)
    assert "Say what you can't do" not in request["instructions"]
    assert session.controller.history.entries[-1].content == REPLY
    await finish(session, adapter)


@MODES
@pytest.mark.parametrize(("step", "goes_on"), [(6, True), (7, False), (8, False)])
async def test_an_answer_of_routing_in_the_last_steps_ends_a_transfer(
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
    controls["wire_actions"] = [(hand(revision, "routing", "tech-2"), {})]
    await ask(session, text_execution_case, "My phone is broken.")
    # Device Repair starts the transfer two steps before Routing answers.
    controls["wire_actions"] = [(hand(revision, "tech-2", "routing"), {"community_id": "billing"})]
    with monkeypatch.context() as patch:
        starting_at(patch, step - 3)
        await ask(session, text_execution_case, "I was charged twice.")
    assert policy.active_agent_id == "routing"
    assert policy.pending_destination == ("billing" if goes_on else None)
    await ask(session, text_execution_case, "My phone is broken again.")
    offered = handover_tools(streamed(requests)[-1])
    assert (hand(revision, "routing", "tech-1") in offered) is not goes_on
    await finish(session, adapter)


@pytest.mark.parametrize("step", [3, 7])
async def test_goodbye_is_told_nothing_about_a_request_that_was_passed_on(
    step, monkeypatch, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start("text", admission_case, live_case, text_execution_case)
    controls["wire_actions"] = [(hand(revision, "routing", "bill-2"), {})]
    await ask(session, text_execution_case, "Where is order 4711?")
    controls["wire_actions"] = [(hand(revision, "bill-2", "goodbye"), {})]
    starting_at(monkeypatch, step - 3)
    await ask(session, text_execution_case, "That was all, thank you.")
    assert session.controller.policy.active_agent_id == "goodbye"
    assert SENTENCE not in requests[-1]["instructions"]
    assert "Answer the caller now" not in requests[-1]["instructions"]
    await finish(session, adapter)


@MODES
async def test_a_failing_model_in_the_last_step_gives_the_same_message_as_before(
    mode, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    calls = iter(
        [
            hand(revision, "routing", "bill-2"),
            hand(revision, *TO_ENTRY),
            hand(revision, *TO_COLLEAGUE),
        ]
    )

    def route(body):
        name = next(calls, None)
        if name is None:
            raise httpx2.ConnectError(
                "synthetic failure", request=httpx2.Request("POST", "https://x")
            )
        return name, {}

    controls["route"] = route
    await ask(session, text_execution_case, "Change the bank account of the company.")
    errors = [message for message in messages if message["type"] == "error"]
    assert [error["code"] for error in errors] == ["work_unavailable"]
    assert not session.controller._failed
    await finish(session, adapter)


async def test_the_sentence_counts_toward_the_size_of_the_model_request(
    monkeypatch, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start("text", admission_case, live_case, text_execution_case)
    seen = []
    handoffs = session.controller._handoffs

    def recorded(*args, **kwargs):
        seen.append(kwargs["asked"])
        return handoffs(*args, **kwargs)

    monkeypatch.setattr(session.controller, "_handoffs", recorded)
    controls["wire_actions"] = [
        (hand(revision, "routing", "bill-2"), {}),
        (hand(revision, *TO_ENTRY), {}),
    ]
    await ask(session, text_execution_case, "I was charged twice.")
    assert seen[-1].endswith("\n\n" + SENTENCE)
    assert not any(SENTENCE in asked for asked in seen if asked != seen[-1])
    assert SENTENCE not in seen[0]
    await finish(session, adapter)


@MODES
async def test_the_sentence_follows_the_stored_rules_of_an_older_revision(
    mode, monkeypatch, admission_case, live_case, text_execution_case, runtime_revision_v2
):
    from caller_runtime.domain.configuration import RevisionSnapshot

    current = RevisionSnapshot.for_runtime
    older = {"textPlatformRules": "Older stored rules", "voicePlatformRules": "Older stored rules"}

    def with_older_rules(self):
        graph = current(self)
        return graph | {"conversationSettings": (graph.get("conversationSettings") or {}) | older}

    monkeypatch.setattr(RevisionSnapshot, "for_runtime", with_older_rules)
    revision = runtime_revision_v2()
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    session = await start(mode, admission_case, live_case, text_execution_case)
    controls["wire_actions"] = [
        (hand(revision, "routing", "bill-2"), {}),
        (hand(revision, *TO_ENTRY), {}),
    ]
    await ask(session, text_execution_case, "I was charged twice.")
    first, last = streamed(requests)[1], streamed(requests)[-1]
    assert "Older stored rules" in first["instructions"] and SENTENCE not in first["instructions"]
    assert "Older stored rules" in last["instructions"] and note(last) == SENTENCE
    await finish(session, adapter)
