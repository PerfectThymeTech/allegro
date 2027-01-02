"""Fast phase-aware conversation deadlines; no real-minute sleeps or model calls."""

import asyncio
import json
import re
from dataclasses import replace
from datetime import timedelta
from functools import partial

import pytest

from caller_runtime.domain.ai_introduction import AGENT_RULE, answer_request
from caller_runtime.domain.configuration import ALREADY_SAID, PASSED_ON
from caller_runtime.domain.sound_marks import HELD_LIMIT
from caller_runtime.services import modality_defaults
from caller_runtime.services.conversation import HandoverRefused, StepActions
from caller_runtime.services.delegation import MAX_WORK_STEPS
from caller_runtime.services.speech_parts import ANSWER_NOTE, FIRST_NOTE, REST_NOTE
from tests.doubles import LOOKUP, answer_lookup, model_capped, model_reply, model_stream
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken")


def handoff_to(body, description):
    """The `handover_<n>` tool of a model request whose description names the destination."""
    from caller_runtime.services.handover_rules import FALLBACK

    names = [
        tool["name"]
        for tool in body.get("tools", [])
        if tool["name"].startswith("handover_")
        # Next to further agents, Routing sees the name of the community first.
        and re.sub(r"^(Alpha|Beta|Gamma): ", "", tool.get("description", "")).removesuffix(FALLBACK)
        == description
    ]
    assert len(names) == 1, (description, [tool.get("description") for tool in body["tools"]])
    return names[0]


async def caller_says(controller, text, *, start_ms=0.0, end_ms=None):
    """Feed one verified caller transcript delta, as the voice endpoint does."""
    await controller.accept_transcript(
        {
            "type": "session.input_transcript.delta",
            "delta": text,
            "start_ms": start_ms,
            "end_ms": start_ms + 50 if end_ms is None else end_ms,
        },
        generation=controller.policy.slot.generation,
        input_audio_accepted=False,
    )


def test_shared_policy_routes_initial_entry_but_rejects_missing_agent_edge(admission_case):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        assert policy.active_agent_id == "welcome"
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover("a-entry", "routing", work)
        await policy.handover("routing", "lifecycle", work)
        record = await policy.handover("a-entry", "routing", work)
        assert policy.active_agent_id == "a-entry" and policy.active_community_id == "alpha"
        assert (record.source_role, record.destination_agent_id, record.outcome) == (
            "routing",
            "a-entry",
            "applied",
        )
        previous = policy.agent_epoch
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover(
                "a-source", "peer", work, source_agent_id="a-entry", source_agent_epoch=previous
            )
        assert policy.active_agent_id == "a-entry" and policy.agent_epoch == previous

    asyncio.run(scenario())


def test_shared_policy_keeps_source_through_routing_and_denies_stale_epochs(admission_case):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        await policy.handover("routing", "lifecycle", work)
        assert [item.agent_id for item in policy.offered()] == [
            *("a-entry", "b-entry", "goodbye"),
            *("a-peer", "a-source", "b-peer"),
        ]
        await policy.handover("b-entry", "routing", work)
        # beta has no connection to alpha, so Routing is the way there; it must name the target.
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover("routing", "routing", work)
        record = await policy.handover("routing", "routing", work, community_id="alpha")
        assert (record.path, record.target_community_id) == ("routing", "alpha")
        assert policy.active_agent_id == "routing" and policy.active_community_id == "beta"
        assert policy.pending_destination == "alpha"
        # During a transfer only the agents of the pending destination are enabled.
        assert [item.agent_id for item in policy.offered() if policy.enabled(item)] == [
            *("a-entry", "a-peer", "a-source"),
        ]
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover("b-entry", "routing", work)
        await policy.handover("a-entry", "routing", work)
        assert policy.active_agent_id == "a-entry" and policy.active_community_id == "alpha"
        assert policy.pending_destination is None
        old_epoch = policy.agent_epoch
        await policy.handover(
            "b-entry", "direct", work, source_agent_id="a-entry", source_agent_epoch=old_epoch
        )
        assert policy.active_agent_id == "b-entry" and policy.active_community_id == "beta"
        with pytest.raises(PermissionError, match="stale_agent_epoch"):
            await policy.handover(
                "b-peer", "peer", work, source_agent_id="b-entry", source_agent_epoch=old_epoch
            )
        await policy.handover("b-peer", "peer", work)
        await policy.handover("goodbye", "lifecycle", work)
        assert policy.active_agent_id == "goodbye" and policy.active_community_id == "beta"
        with pytest.raises(PermissionError, match="handover_not_allowed"):
            await policy.handover("routing", "lifecycle", work)

    asyncio.run(scenario())


def test_speech_handover_keeps_the_one_live_session_and_its_generation(live_case):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, segment = await opened()
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        await policy.handover("routing", "lifecycle", work)
        await policy.handover("b-entry", "routing", work)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        # An agent change raises the agent epoch only; the Live session stays open (FR-013).
        assert observed.active_agent_id == "b-entry"
        assert observed.agent_epoch == slot.agent_epoch + 2
        assert observed.generation == slot.generation
        assert observed.resources["live"].attempted == 1
        assert observed.resources["live"].settled == 0 and observed.closure_receipt is None
        assert socket.closed == 0 and not segment.protocol.closed
        await segment.close()

    asyncio.run(scenario())


OPEN = ["unknown", "redirect", "gateway-timeout"]


@pytest.mark.parametrize(
    ("outcome", "changes"),
    [(outcome, False) for outcome in ("success", "revoked", "stopped", "late", *OPEN)]
    + [(outcome, True) for outcome in OPEN],
)
def test_capability_dispatch_is_bound_intent_gated_and_never_replayed(
    admission_case, monkeypatch, outcome, changes
):
    from types import SimpleNamespace

    import httpx

    from caller_runtime.adapters.capability_client import (
        CapabilityTimeout,
        ConversationCapabilityClient,
    )
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.cleanup import CleanupObservations
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, container, clock, permit, cache = admission_case
    requests, scopes, recorded = [], [], []

    class Credentials:
        async def get_token(self, scope):
            scopes.append(scope)
            if outcome == "stopped":
                await service.mark_terminal(policy.slot.session_id, policy.slot.owner_epoch)
            return SimpleNamespace(
                token="synthetic-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def dispatch(request):
        document = json.loads(request.content)
        requests.append(document)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["capability"].attempt is not None
        assert document["agentId"] == "b-entry" and document["agentEpoch"] == policy.agent_epoch
        assert document["singleAttempt"] is True
        assert document["deadlineAt"] == work.work_deadline_utc.isoformat()
        assert request.url == "https://management.fixture.example/v1/runtime/capabilities/execute"
        if outcome == "unknown":
            raise httpx.ReadError("synthetic-unknown")
        if outcome == "redirect":
            return httpx.Response(
                302,
                text="synthetic-private-error-payload",
                headers={"Location": "https://foreign.example.invalid/"},
            )
        if outcome == "revoked":
            return httpx.Response(403, json={"code": "capability_not_allowed"})
        if outcome == "gateway-timeout":
            return httpx.Response(504, text="synthetic-private-error-payload")
        if outcome == "late":
            clock.advance(11)
        return httpx.Response(
            200,
            json={key: document[key] for key in ("requestId", "sessionId", "agentId", "agentEpoch")}
            | {"result": {"name": "Synthetic public result"}},
        )

    async def scenario():
        nonlocal policy, work
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        initial = WorkBudget.accept(limits, clock.utc_now())
        await policy.handover("routing", "lifecycle", initial)
        await policy.handover("b-entry", "routing", initial)
        clock.advance(60)
        work = WorkBudget.accept(limits, clock.utc_now())
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)

        async def disposed():
            return True

        observations.register(policy.slot, disposed=disposed)
        policy.observer = SimpleNamespace(
            tool=lambda *call: recorded.append(call[-1]),
            writer=SimpleNamespace(utc_now=clock.utc_now),
        )
        client = ConversationCapabilityClient(
            endpoint="https://management.fixture.example",
            approved_hosts=frozenset({"management.fixture.example"}),
            audience="11111111-2222-4333-8444-555555555555",
            credential=Credentials(),
            admission=service,
            utc_now=clock.utc_now,
            transport=httpx.MockTransport(dispatch),
            settlement_observer=observations,
        )
        if changes:
            changing_tool(monkeypatch)
        if outcome == "success":
            result = await policy.capability(client, "beta-tool", "public-lookup", {}, work)
            assert result == {"name": "Synthetic public result"}
        else:
            with pytest.raises((PermissionError, RuntimeError)) as failure:
                await policy.capability(client, "beta-tool", "public-lookup", {}, work)
            assert "synthetic-private-error-payload" not in str(failure.value)
            if outcome in {"late", "gateway-timeout"}:
                assert isinstance(failure.value, CapabilityTimeout)
                assert failure.value.args == (
                    "capability_outcome_unknown" if changes else "capability_unavailable",
                )
                assert recorded == ["timeout"]
        if client._closing is not None:
            await client._closing[2]
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        progress = observed.resources["capability"]
        assert len(requests) == (0 if outcome == "stopped" else 1)
        assert progress.attempted == (0 if outcome == "stopped" else 1)
        assert scopes == ["api://11111111-2222-4333-8444-555555555555/.default"]
        if changes:
            assert progress.settled == 0
            with pytest.raises(PermissionError, match="capability_outcome_unknown"):
                await policy.capability(client, "beta-tool", "public-lookup", {}, work)
            assert len(requests) == len(scopes) == 1
        elif outcome in OPEN:
            # Closed as "no answer", so the tool that only reads is called again.
            assert progress.settled == 1 and progress.settlement_ref.startswith("no-answer-")
            with pytest.raises((CapabilityTimeout, RuntimeError), match="capability_unavailable"):
                await policy.capability(client, "beta-tool", "public-lookup", {}, work)
            assert len(requests) == 2
            await client._closing[2]
        else:
            assert progress.settled == progress.attempted
        assert observed.resources["live"].attempted == 0
        terminal = await service.mark_terminal(policy.slot.session_id, policy.slot.owner_epoch)
        proof = await observations.observe(terminal, asyncio.get_running_loop().time() + 1)
        assert (proof is not None) == (not changes)

    policy = work = None
    asyncio.run(scenario())


def changing_tool(monkeypatch, *effects):
    """The tools change something, as from #170 on; `effects` names it for each call in turn."""
    from caller_runtime.adapters.capability_client import ConversationCapabilityClient

    select, reads = ConversationCapabilityClient._select, iter(effects)
    monkeypatch.setattr(
        ConversationCapabilityClient,
        "_select",
        staticmethod(lambda *values: (select(*values)[0], next(reads, False))),
    )


@pytest.fixture
def console_tool(admission_case):
    """A session whose client asks `tool.console`; `tool.call` makes one call of the tool."""
    from types import SimpleNamespace

    import httpx

    from caller_runtime.adapters.capability_client import ConversationCapabilityClient
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.cleanup import CleanupObservations
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, _container, clock, permit, cache = admission_case

    class Credentials:
        async def get_token(self, scope):
            expires = clock.utc_now().timestamp() + 900
            return SimpleNamespace(token="synthetic-token", expires_on=expires)

    class Tool:
        def __init__(self):
            self.service, self.clock, self.sent, self.status = service, clock, 0, 200

        async def start(self):
            await repository.initialize(
                now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
            )
            slot = await service.reserve(permit(1))
            await service.mark_ready(slot.session_id, slot.owner_epoch)
            self.policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
            self.limits = SessionLimits(
                started_at=slot.started_at,
                admission_deadline_utc=slot.admission_deadline_utc,
                auth_expires_at=slot.auth_expires_at,
            )
            self.limits.mark_ready(clock.utc_now())
            work = WorkBudget.accept(self.limits, clock.utc_now())
            await self.policy.handover("routing", "lifecycle", work)
            await self.policy.handover("b-entry", "routing", work)
            self.observations = CleanupObservations(
                owner_id=service.owner_id, utc_now=clock.utc_now
            )

            async def disposed():
                return True

            self.observations.register(self.policy.slot, disposed=disposed)
            self.client = ConversationCapabilityClient(
                endpoint="https://management.fixture.example",
                approved_hosts=frozenset({"management.fixture.example"}),
                audience="11111111-2222-4333-8444-555555555555",
                credential=Credentials(),
                admission=service,
                utc_now=clock.utc_now,
                transport=httpx.MockTransport(self._asked),
                settlement_observer=self.observations,
            )

        async def _asked(self, request):
            self.sent += 1
            await self.console()
            document = json.loads(request.content)
            bound = ("requestId", "sessionId", "agentId", "agentEpoch")
            return httpx.Response(
                self.status,
                json={key: document[key] for key in bound} | {"result": {"name": "Found"}},
            )

        async def works(self):
            pass

        console = works

        async def fails(self):
            raise httpx.ReadError("synthetic-unknown")

        async def call(self):
            work = WorkBudget.accept(self.limits, clock.utc_now())
            return await self.policy.capability(self.client, "beta-tool", "public-lookup", {}, work)

        async def slot(self):
            deadline = asyncio.get_running_loop().time() + 1
            (slot,) = (await repository.read(deadline=deadline)).authority.slots
            return slot

    return Tool()


@pytest.mark.parametrize("changes", [False, True])
def test_an_interrupted_call_is_repeated_only_for_a_tool_that_reads(
    console_tool, monkeypatch, changes
):
    async def scenario():
        tool, running = console_tool, asyncio.Event()
        await tool.start()
        if changes:
            changing_tool(monkeypatch)

        async def waits():
            running.set()
            await asyncio.Event().wait()

        tool.console = waits
        call = asyncio.create_task(tool.call())
        async with asyncio.timeout(5):
            await running.wait()
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        tool.console = tool.works
        if changes:
            with pytest.raises(PermissionError, match="capability_outcome_unknown"):
                await tool.call()
            assert tool.sent == 1
        else:
            assert await tool.call() == {"name": "Found"}
            assert tool.sent == 2

    asyncio.run(scenario())


@pytest.mark.parametrize("problem", ["no answer", "late answer"])
def test_after_an_unclear_change_no_tool_is_called_in_this_conversation(
    console_tool, monkeypatch, problem
):
    async def scenario():
        tool = console_tool
        await tool.start()
        # The first call changes something, and the later ones would only read.
        changing_tool(monkeypatch, False, True, True)

        async def late():
            tool.clock.advance(21)

        tool.console = tool.fails if problem == "no answer" else late
        with pytest.raises(RuntimeError, match="capability_outcome_unknown"):
            await tool.call()
        tool.console = tool.works
        for _ in range(2):
            with pytest.raises(PermissionError, match="capability_outcome_unknown"):
                await tool.call()
        assert tool.sent == 1

    asyncio.run(scenario())


def test_a_change_that_worked_or_was_refused_blocks_no_later_call(console_tool, monkeypatch):
    async def scenario():
        await console_tool.start()
        changing_tool(monkeypatch)
        console_tool.status = 403
        with pytest.raises(PermissionError, match="capability_not_allowed"):
            await console_tool.call()
        console_tool.status = 200
        for _ in range(2):
            assert await console_tool.call() == {"name": "Found"}

    asyncio.run(scenario())


def test_a_failed_call_is_closed_again_when_the_store_had_failed(console_tool, monkeypatch):
    async def scenario():
        tool = console_tool
        await tool.start()
        settle, failures = tool.service.settle_attempt, 2

        async def unreliable(*values, **options):
            nonlocal failures
            if failures:
                failures -= 1
                raise RuntimeError("synthetic-store-problem")
            return await settle(*values, **options)

        monkeypatch.setattr(tool.service, "settle_attempt", unreliable)
        tool.console = tool.fails
        with pytest.raises(RuntimeError, match="capability_unavailable"):
            await tool.call()
        tool.console = tool.works
        # Each of these finds the attempt open, sends nothing and tries to close it.
        for _ in range(2):
            with pytest.raises(RuntimeError, match="capability_unavailable"):
                await tool.call()
            assert tool.sent == 1
        assert await tool.call() == {"name": "Found"}
        progress = (await tool.slot()).resources["capability"]
        assert progress.attempted == progress.settled == tool.sent == 2

    asyncio.run(scenario())


def test_a_session_ends_cleanly_while_a_failed_call_is_closed(console_tool, monkeypatch):
    async def scenario():
        tool, go = console_tool, asyncio.Event()
        await tool.start()
        settle = tool.service.settle_attempt

        async def slow(*values, **options):
            await go.wait()
            return await settle(*values, **options)

        monkeypatch.setattr(tool.service, "settle_attempt", slow)
        tool.console = tool.fails
        with pytest.raises(RuntimeError, match="capability_unavailable"):
            await tool.call()
        slot = tool.policy.slot
        await tool.service.mark_terminal(slot.session_id, slot.owner_epoch)
        go.set()
        await tool.client._closing[2]
        terminal = await tool.slot()
        progress = terminal.resources["capability"]
        assert terminal.terminal_fence and progress.attempted == progress.settled == 1
        deadline = asyncio.get_running_loop().time() + 1
        assert await tool.observations.observe(terminal, deadline) is not None

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "tool_id,action_id,inputs",
    [
        ("foreign-tool", "public-lookup", {}),
        ("beta-tool", "foreign-action", {}),
        ("beta-tool", "public-lookup", {"oversized": "x" * (64 * 1024)}),
    ],
    ids=["foreign-tool", "foreign-action", "oversized-input"],
)
def test_capability_invalid_input_never_requests_credentials_or_records_intent(
    admission_case, tool_id, action_id, inputs
):
    from caller_runtime.adapters.capability_client import ConversationCapabilityClient
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, container, clock, permit, cache = admission_case

    class Credentials:
        async def get_token(self, scope):
            raise AssertionError("invalid_input_requested_credentials")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        await policy.handover("routing", "lifecycle", work)
        await policy.handover("b-entry", "routing", work)
        client = ConversationCapabilityClient(
            endpoint="https://management.fixture.example",
            approved_hosts=frozenset({"management.fixture.example"}),
            audience="11111111-2222-4333-8444-555555555555",
            credential=Credentials(),
            admission=service,
            utc_now=clock.utc_now,
        )
        with pytest.raises(PermissionError):
            await policy.capability(client, tool_id, action_id, inputs, work)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.attempted_through == 0

    asyncio.run(scenario())


def test_work_queue_keeps_acceptance_deadline_duplicates_and_one_pending(admission_case):
    from caller_runtime.services.delegation import DelegationQueue

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        clock.advance(60)
        queue = DelegationQueue()
        first = queue.accept(slot, task_id="text-1", text="Synthetic first", now=clock.utc_now())
        assert (
            not first.duplicate
            and first.receipt.work.work_deadline_utc == clock.utc_now() + timedelta(seconds=20)
        )
        executing = queue.take(now=clock.utc_now())
        clock.advance(3)
        second = queue.accept(slot, task_id="text-2", text="Synthetic pending", now=clock.utc_now())
        repeated = queue.accept(
            slot, task_id="text-1", text="Changed duplicate is not executed", now=clock.utc_now()
        )
        assert repeated.duplicate and repeated.receipt == first.receipt
        with pytest.raises(PermissionError, match="work_queue_full"):
            queue.accept(slot, task_id="text-3", text="Synthetic overflow", now=clock.utc_now())
        for _ in range(8):
            executing.step(clock.utc_now())
        with pytest.raises(PermissionError, match="work_step_limit"):
            executing.step(clock.utc_now())
        queue.finish(first.receipt)
        clock.advance(20)
        with pytest.raises(PermissionError, match="work_deadline_exceeded"):
            queue.take(now=clock.utc_now())
        assert second.receipt.work.work_deadline_utc <= clock.utc_now()
        assert queue.take(now=clock.utc_now()) is None
        assert queue.accept(
            slot, task_id="text-2", text="Duplicate expired", now=clock.utc_now()
        ).duplicate
        queue.close()
        with pytest.raises(PermissionError, match="work_queue_closed"):
            queue.accept(slot, task_id="text-new", text="After close", now=clock.utc_now())

    asyncio.run(scenario())


def test_delegation_queue_correlates_actual_segment_and_requires_clear_task(live_case):
    from caller_runtime.services.delegation import DelegationQueue

    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, segment = await opened()
        queue = DelegationQueue()
        slot = await service.check_output(
            slot.session_id, slot.owner_epoch, generation=slot.generation
        )
        with pytest.raises(PermissionError, match="stale_generation"):
            queue.accept(
                slot,
                task_id="speech-foreign",
                text=None,
                now=clock.utc_now(),
                provider_session_id="foreign-segment",
                delegation_id="delegation-1",
            )
        accepted = queue.accept(
            slot,
            task_id="speech-1",
            text=None,
            now=clock.utc_now(),
            provider_session_id=segment.provider_session_id,
            delegation_id="delegation-1",
        )
        item = queue.take(now=clock.utc_now())
        assert item.clarification_required and item.text is None
        queue.finish(accepted.receipt)
        repeated = queue.accept(
            slot,
            task_id="speech-other-task",
            text="Guessed task",
            now=clock.utc_now(),
            provider_session_id=segment.provider_session_id,
            delegation_id="delegation-1",
        )
        assert repeated.duplicate and repeated.receipt == accepted.receipt
        assert queue.take(now=clock.utc_now()) is None
        await segment.close()

    asyncio.run(scenario())


def goodbye_request(body):
    """Whether a model request is the Goodbye agent's: its last input is the closing note."""
    inputs = body.get("input")
    return (
        isinstance(inputs, list)
        and bool(inputs)
        and isinstance(inputs[-1], dict)
        and inputs[-1].get("role") == "developer"
        and str(inputs[-1].get("content", "")).startswith("The call is ending.")
    )


@pytest.fixture
def text_execution_case(admission_case):
    from types import SimpleNamespace

    import httpx2

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, container, clock, permit, cache = admission_case
    entered, release = asyncio.Event(), asyncio.Event()
    controls = {"blocked": False, "oversized": False}
    requests, messages = [], []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-text-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Chunks(httpx2.AsyncByteStream):
        def __init__(self, body=None):
            self.body = body
            self.action = controls["wire_actions"].pop(0) if controls.get("wire_actions") else None
            if self.action is not None:
                controls.setdefault("wire_action_observations", []).append(
                    (len(requests), self.action[0])
                )

        async def __aiter__(self):
            if controls.get("stream_block"):
                # The response has started; the answer is still being written.
                entered.set()
                await release.wait()
            text = (
                "x" * 65537
                if controls["oversized"]
                else controls.get("reply", "Synthetic shared streamed reply")
            )
            call = None
            if self.action is not None:
                call_name, arguments = self.action
                call = (call_name, arguments)
            elif controls.get("route") is not None:
                # Concurrent sessions: the call follows this request, not a shared order.
                call = controls["route"](self.body)
            elif controls.get("initial_flow") and len(requests) == 1:
                # Welcome hands over to Routing without a model step; Routing picks beta.
                call = (handoff_to(requests[-1], "Synthetic beta routing"), {})
            elif controls.get("handover") and len(requests) == 1:
                call = (handoff_to(requests[-1], "b-peer"), {})
            before_call = controls.get("text_with_call")
            if before_call is True:
                before_call = "Synthetic greeting that the live model streams before it routes"
            written = ""
            for chunk in model_stream((before_call or None) if call else text, call):
                yield chunk
                pause = controls.get("pause")
                if pause is None:
                    continue
                # The model has written this far and goes on, or fails, only when a test says so.
                written += json.loads(chunk.removeprefix(b"data: ")).get("delta", "")
                if pause.after in written:
                    del controls["pause"]
                    pause.reached.set()
                    await pause.go.wait()
                    if pause.fails:
                        raise httpx2.ReadError("synthetic-private-provider-response")

    async def dispatch(request):
        body = json.loads(request.content)
        if body.get("max_output_tokens") == 256 and goodbye_request(body):
            # The Goodbye agent's request at a server-side end (feature 008, R9).
            controls.setdefault("goodbye_requests", []).append(body)
            if controls.get("goodbye_block"):
                await asyncio.Event().wait()
            if "goodbye" not in controls:
                return httpx2.Response(
                    400, json={"error": {"message": "synthetic-private-provider-response"}}
                )
            return httpx2.Response(200, json=model_reply(controls["goodbye"]))
        if body.get("max_output_tokens") == 256:
            # Greeting requests are kept apart so dispatch counts stay those of the work.
            controls.setdefault("greeting_requests", []).append(body)
            if controls.get("greeting_delays"):
                # Load tests draw Welcome-agent latency from a fixed list, one per request.
                delay = controls["greeting_delays"].pop(0)
                controls["greeting_in_flight"] = controls.get("greeting_in_flight", 0) + 1
                controls["greeting_peak"] = max(
                    controls.get("greeting_peak", 0), controls["greeting_in_flight"]
                )
                try:
                    await asyncio.sleep(delay)
                finally:
                    controls["greeting_in_flight"] -= 1
            if controls.get("greeting_block"):
                entered.set()
                await release.wait()
                if controls.get("greeting_release_delay"):
                    await asyncio.sleep(controls["greeting_release_delay"])
            if "greeting" not in controls or controls.get("greeting_status"):
                return httpx2.Response(
                    controls.get("greeting_status", 400),
                    json={"error": {"message": "synthetic-private-provider-response"}},
                )
            return httpx2.Response(200, json=model_reply(controls["greeting"]))
        if body.get("max_output_tokens") == 2048 and not body.get("stream"):
            # Condensing requests (R11) are kept apart like greetings.
            controls.setdefault("condense_requests", []).append(body)
            if controls.get("condense_status"):
                return httpx2.Response(
                    controls["condense_status"],
                    json={"error": {"message": "synthetic-private-provider-response"}},
                )
            return httpx2.Response(
                200, json=model_reply(controls.get("condensed", "Synthetic condensed account"))
            )
        requests.append(body)
        if controls.get("prepare") and not body.get("stream"):
            assert not body.get("tools") and body["store"] is False
            if controls.get("prepare_error"):
                status = controls.get("prepare_error_status", 503)
                controls.setdefault("prepare_statuses", []).append(status)
                return httpx2.Response(
                    status, json={"error": {"message": "synthetic-private-provider-response"}}
                )
            if controls.get("prepare_late"):
                clock.advance(11)
            return httpx2.Response(
                200, json=model_capped(controls.get("prepare_reason", "max_output_tokens"))
            )
        assert body["stream"] is True and body["store"] is False
        controls.setdefault("timeouts", []).append(request.extensions["timeout"])
        if controls.get("stream_status"):
            return httpx2.Response(
                controls["stream_status"],
                json={"error": {"message": "synthetic-private-provider-response"}},
            )
        entered.set()
        if controls["blocked"]:
            await release.wait()
        return httpx2.Response(
            200, headers={"Content-Type": "text/event-stream"}, stream=Chunks(body)
        )

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(dispatch),
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def setup():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        work = WorkBudget.accept(limits, clock.utc_now())
        if not controls.get("initial_flow"):
            await policy.handover("routing", "lifecycle", work)
            await policy.handover("b-entry", "routing", work)
        adapter._telemetry = controls.get("telemetry")
        return ConversationExecutor(
            policy=policy,
            text_adapter=adapter,
            utc_now=clock.utc_now,
            cleanup_observations=controls.get("observations"),
            telemetry=controls.get("telemetry"),
            max_input_tokens=adapter.max_input_tokens,
        )

    async def emit(message):
        messages.append(message)

    return setup, emit, messages, requests, controls, entered, release, adapter


@pytest.mark.parametrize("oversized", [False, True])
def test_text_executor_streams_real_sdk_reply_without_live_and_bounds_complete_reply(
    text_execution_case, admission_case, oversized
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        controls["oversized"] = oversized
        clock.advance(60)
        accepted = await controller.submit_text("text-1", "Synthetic user question")
        assert accepted.receipt.work.work_deadline_utc == clock.utc_now() + timedelta(seconds=20)
        await controller.process_next(emit=emit)
        assert len(requests) == 1
        expected = (
            modality_defaults.TEXT_PLATFORM_RULES
            + "\n"
            + AGENT_RULE
            + "\n\nSynthetic prompt for b-entry"
        )
        assert requests[0]["instructions"] == expected + "\n\n" + answer_request()
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["live"].attempted == 0
        if oversized:
            assert not any(message["type"] == "text.completed" for message in messages)
            assert messages[-1]["type"] == "error"
        else:
            assert (
                "".join(message["text"] for message in messages if message["type"] == "text.delta")
                == "I'm your digital assistant \u2013 Synthetic shared streamed reply"
            )
            assert messages[-1]["type"] == "text.completed"
            assert observed.resources["model"].attempted == observed.resources["model"].settled == 1
            old_idle = observed.idle_expires_at
            clock.advance(1)
            assert (await controller.submit_text("text-1", "Repeated text")).duplicate
            with pytest.raises(PermissionError, match="invalid_work_input"):
                await controller.submit_text("text-invalid", "\u00e9" * 2049)
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.idle_expires_at == old_idle
            assert not await controller.process_next(emit=emit)
        await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("steps", range(30))
def test_work_cancelled_while_its_model_run_ends_does_not_cancel_the_close(
    text_execution_case, steps
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-1", "Synthetic user question")

        async def replying(message):
            await emit(message)
            if message["type"] == "text.delta" and not work.cancelling():
                # The cancel lands `steps` loop steps after the reply, while the SDK cleans up.
                loop = asyncio.get_running_loop()
                cancel = work.cancel
                for _ in range(steps):
                    cancel = partial(loop.call_soon, cancel)
                loop.call_soon(cancel)

        work = asyncio.create_task(controller.process_next(emit=replying))
        await asyncio.wait({work})
        # Only a cancel of the close itself may leave it.
        await controller.close()
        assert controller._sdk_drained and adapter.disposed and not controller._runs

    asyncio.run(scenario())


def test_completed_model_run_is_freed_without_a_garbage_collection(
    text_execution_case, monkeypatch
):
    import gc
    import weakref

    from caller_runtime.services import conversation

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    runs, hooks = [], []
    run_streamed = conversation.Runner.run_streamed

    def tracked(*args, **kwargs):
        run = run_streamed(*args, **kwargs)
        runs.append(weakref.ref(run))
        return run

    async def streaming(message):
        if message["type"] == "text.delta":
            hooks.append(runs[0]()._sandbox_cleanup is not None)
        await emit(message)

    monkeypatch.setattr(conversation.Runner, "run_streamed", tracked)

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-1", "Synthetic user question")
        await controller.process_next(emit=streaming)
        # Fails once the SDK stops tying a run to itself: then the release is obsolete.
        assert hooks and all(hooks)
        assert not controller._runs
        await asyncio.sleep(0)
        assert len(requests) == len(runs) == 1
        assert runs[0]() is None
        await adapter.close()

    gc.collect()
    gc.disable()
    try:
        asyncio.run(scenario())
    finally:
        gc.enable()


def test_text_executor_has_one_pending_input_and_busy_does_not_refresh_idle(
    text_execution_case, admission_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        controls["blocked"] = True
        await controller.submit_text("text-1", "Synthetic first")
        processing = asyncio.create_task(controller.process_next(emit=emit))
        await asyncio.wait_for(entered.wait(), 1)
        clock.advance(1)
        second = await controller.submit_text("text-2", "Synthetic second")
        idle = (
            (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
            .authority.slots[0]
            .idle_expires_at
        )
        clock.advance(1)
        with pytest.raises(PermissionError, match="work_queue_full"):
            await controller.submit_text("text-3", "Synthetic excess")
        assert (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0].idle_expires_at == idle
        release.set()
        await processing
        assert await controller.process_next(emit=emit)
        assert len(requests) == 2 and second.receipt.work.work_accepted_at < clock.utc_now()
        await adapter.close()

    asyncio.run(scenario())


def further_agents(count, start=50, agent_id="b-peer"):
    """Handovers that may be left out, made by hand: they come after today's list."""
    from caller_runtime.services.handover_rules import Destination

    return [
        Destination(
            name=f"handover_{start + index}",
            path="routing",
            agent_id=agent_id,
            agent_name=f"Further {index}",
            role="ordinary",
            community_id="beta",
            description=f"Further agent {index}",
            optional=True,
        )
        for index in range(count)
    ]


def without_new_text(offered):
    """These handovers with the text for a request that is too large (feature 672)."""
    return [
        item
        if item.brief is None
        else replace(item, description=item.brief, brief=None, not_sure=False)
        for item in offered
    ]


def test_handovers_that_do_not_fit_into_the_model_request_are_left_out_from_the_end(
    text_execution_case,
):
    """FR-011: what fits here also passes the adapter's own check, to the byte."""
    from caller_runtime.adapters.foundry_text import request_size
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = telemetry = Telemetry("caller-runtime", "local")
    seen = []
    checked = adapter._settings

    def settings(instructions, inputs, model_settings, tools, handoffs, *rest):
        seen.append(request_size(instructions, inputs, tools, handoffs))
        return checked(instructions, inputs, model_settings, tools, handoffs, *rest)

    adapter._settings = settings

    async def scenario():
        controller = await setup()
        policy = controller.policy
        today = [item for item in without_new_text(policy.offered()) if not item.optional]
        asked = 0

        async def ask(extra, limit, words="Synthetic question"):
            nonlocal asked
            asked += 1
            controller.history.clear()
            # Every question is the first one, so the request for the half sentence counts too.
            controller.introduced = False
            policy.offered = lambda: [*today, *extra]
            controller.max_input_tokens = adapter.max_input_tokens = limit
            await controller.submit_text(f"text-{asked}", words)
            await controller.process_next(emit=emit)
            assert messages[-1]["type"] == "text.completed", messages[-1]
            return [tool["name"] for tool in requests[-1]["tools"]]

        required = await ask([], 131072)
        plain, plain_size = requests[-1], seen[-1]
        extra = further_agents(3)
        names = [item.name for item in extra]
        assert await ask(extra, 131072) == [*required, *names]
        exact = seen[-1]
        assert await ask(extra, exact) == [*required, *names]
        assert await ask(extra, exact - 1) == [*required, *names[:2]]
        # A longer question or longer instructions leave less room.
        assert await ask(extra, exact, "Synthetic question" + "x" * 1500) == [*required, names[0]]
        assert await ask(further_agents(120), plain_size) == required
        for part in ("tools", "instructions", "input"):
            assert json.dumps(requests[-1][part]) == json.dumps(plain[part])
        assert await ask(further_agents(120), plain_size) == required
        assert await ask(extra, 131072) == [*required, *names]
        offers = [event for event in telemetry.events if event["event"] == "test.routing.offer"]
        assert [(event["measurement"], event["value"]) for event in offers] == [
            ("agents_left_out", "1"),
            ("agents_left_out", "2"),
            ("agents_left_out", "120"),
        ]
        assert "Further" not in json.dumps(offers)
        await adapter.close()

    asyncio.run(scenario())
    telemetry.close()


def test_the_way_back_is_left_out_only_when_the_model_request_would_be_too_large(
    text_execution_case,
):
    """Feature 659: the event names it also when the agent before left out the same number."""
    from caller_runtime.adapters.foundry_text import request_size
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.handover_rules import WAY_BACK

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = telemetry = Telemetry("caller-runtime", "local")
    seen = []
    checked = adapter._settings

    def settings(instructions, inputs, model_settings, tools, handoffs, *rest):
        seen.append(request_size(instructions, inputs, tools, handoffs))
        return checked(instructions, inputs, model_settings, tools, handoffs, *rest)

    adapter._settings = settings

    async def scenario():
        controller = await setup()
        policy = controller.policy
        asked = 0

        async def ask(limit):
            nonlocal asked
            asked += 1
            controller.history.clear()
            controller.introduced = False
            controller.max_input_tokens = adapter.max_input_tokens = limit
            await controller.submit_text(f"text-{asked}", "Synthetic question")
            await controller.process_next(emit=emit)
            assert messages[-1]["type"] == "text.completed", messages[-1]
            return [tool["description"] for tool in requests[-1]["tools"]]

        def left_out():
            offers = [event for event in telemetry.events if event["event"] == "test.routing.offer"]
            return [event["value"] for event in offers]

        def choices():
            """The argument of the handover to Routing in the last request."""
            (tool,) = [
                tool
                for tool in requests[-1]["tools"]
                if tool["description"].startswith("Routing can reach")
            ]
            return tool["parameters"]["properties"]["community_id"]

        # The first agent leaves out one further agent.
        first = without_new_text(policy.offered())
        policy.offered = lambda: [*first, *further_agents(1)]
        await ask(131072)
        assert "Further agent 0" not in await ask(seen[-1] - 1)
        assert left_out() == ["1"]
        del policy.offered

        controller.max_input_tokens = adapter.max_input_tokens = 131072
        controls["wire_actions"] = [(handoff_to(requests[-1], "b-peer"), {})]
        everything = await ask(131072)
        assert policy.active_agent_id == "b-peer"
        assert everything[-1] == "b-entry" + WAY_BACK
        # Without the handover before it, the request is smaller.
        assert await ask(131072) == everything
        exact = seen[-1]
        assert await ask(exact) == everything and left_out() == ["1"]
        assert choices()["enum"] == ["alpha", "not sure"] and "description" in choices()
        # The text about other communities goes first, and costs no handover (feature 672).
        today = [
            "Routing can reach: Alpha" if text.startswith("Routing can reach") else text
            for text in everything
        ]
        assert today != everything
        assert await ask(exact - 1) == today and left_out() == ["1", "0"]
        assert choices() == {"type": "string", "enum": ["alpha"]}
        exact = seen[-1]
        assert await ask(exact) == today and left_out() == ["1", "0"]
        assert await ask(exact - 1) == today[:-1] and left_out() == ["1", "0", "1"]
        assert await ask(exact) == today and left_out() == ["1", "0", "1", "0"]
        # All of it fits again, so the next time it doesn't is a change.
        assert await ask(131072) == everything and left_out() == ["1", "0", "1", "0"]
        assert await ask(exact) == today and left_out() == ["1", "0", "1", "0", "0"]
        assert "b-entry" not in json.dumps(telemetry.events[-1])
        await adapter.close()

    asyncio.run(scenario())
    telemetry.close()


def test_long_instructions_leave_less_room_for_further_agents(text_execution_case, monkeypatch):
    from caller_runtime.services import conversation_agents

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    added = ""
    compose = conversation_agents.agent_instructions
    monkeypatch.setattr(
        conversation_agents, "agent_instructions", lambda *values: compose(*values) + added
    )

    async def scenario():
        nonlocal added
        controller = await setup()
        today = [item for item in controller.policy.offered() if not item.optional]
        controller.policy.offered = lambda: [*today, *further_agents(8)]
        counts = []
        for index, length in enumerate((0, 4000)):
            added = "x" * length
            await controller.submit_text(f"text-{index}", "Synthetic question")
            await controller.process_next(emit=emit)
            assert messages[-1]["type"] == "text.completed"
            offered = [tool["name"] for tool in requests[-1]["tools"]]
            assert {item.name for item in today} <= set(offered)
            counts.append(len(offered) - len(today))
        assert 0 < counts[1] < counts[0]
        await adapter.close()

    asyncio.run(scenario())


def test_text_executor_applies_an_sdk_handoff_and_the_destination_sees_everything(
    text_execution_case,
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        controls["handover"] = True
        original_epoch = controller.policy.agent_epoch
        await controller.submit_text("text-handover", "Synthetic original source-only detail")
        await controller.process_next(emit=emit)
        assert controller.policy.active_agent_id == "b-peer"
        assert controller.policy.agent_epoch == original_epoch + 1 and len(requests) == 2
        expected = (
            modality_defaults.TEXT_PLATFORM_RULES
            + "\n"
            + AGENT_RULE
            + "\n\nSynthetic prompt for b-peer"
        )
        expected += "\n\n" + answer_request() + "\n\n" + PASSED_ON
        assert requests[1]["instructions"] == expected
        # Only a call has a voice that may have said something already.
        assert not any(ALREADY_SAID in request["instructions"] for request in requests)
        assert not any("fifty, five zero" in request["instructions"] for request in requests)
        # No reset and no context filter: the destination continues with the full input (FR-007).
        target = requests[1]["input"]
        assert "Synthetic original source-only detail" in json.dumps(target)
        calls = [item for item in target if item.get("type") == "function_call"]
        outputs = [item for item in target if item.get("type") == "function_call_output"]
        assert [call["name"] for call in calls] == [handoff_to(requests[0], "b-peer")]
        assert [output["output"] for output in outputs] == ["applied"]
        assert outputs[0]["call_id"] == calls[0]["call_id"]
        assert not any(item.get("type") == "reasoning" for item in target)
        assert "Synthetic prompt for b-entry" not in json.dumps(target)
        # b-peer has its own handoffs, not b-entry's.
        told = (
            "Routing can reach:\nAlpha: Synthetic alpha routing. Agents: a-entry; a-peer; a-source"
        )
        assert handoff_to(requests[1], told)
        assert not any(tool.get("description") == "b-peer" for tool in requests[1]["tools"])
        changed = [message for message in messages if message["type"] == "agent.changed"]
        assert changed == [
            {
                "type": "agent.changed",
                "agentId": "b-peer",
                "communityId": "beta",
                "generation": controller.policy.slot.generation,
            }
        ]
        assert messages[-1]["type"] == "text.completed"
        kinds = [entry.kind for entry in controller.history.entries]
        assert kinds == ["user_text", "handover", "agent_answer"]
        handover = controller.history.entries[1].handover
        assert (handover.source_agent_id, handover.destination_agent_id, handover.path) == (
            "b-entry",
            "b-peer",
            "peer",
        )
        await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("words", [False, True], ids=["no words", "words before it"])
def test_a_refused_handoff_is_recorded_and_the_requesting_agent_hears_why(
    text_execution_case, monkeypatch, words
):
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def refuse(self, *arguments, **keywords):
        raise PermissionError("handover_not_allowed")

    async def scenario():
        controller = await setup()
        controls["handover"], controls["text_with_call"] = True, words
        monkeypatch.setattr(ConversationPolicy, "handover", refuse)
        epoch = controller.policy.agent_epoch
        await controller.submit_text("text-refused", "Synthetic refused request")
        await controller.process_next(emit=emit)
        assert controller.policy.active_agent_id == "b-entry"
        assert controller.policy.agent_epoch == epoch and len(requests) == 2
        # The requesting agent runs again with the handoff output `refused: <reason>`.
        expected = (
            modality_defaults.TEXT_PLATFORM_RULES
            + "\n"
            + AGENT_RULE
            + "\n\nSynthetic prompt for b-entry"
        )
        if not words:
            expected += "\n\n" + answer_request()
        assert requests[1]["instructions"] == expected
        outputs = [
            item["output"]
            for item in requests[1]["input"]
            if item.get("type") == "function_call_output"
        ]
        assert outputs == ["refused: refused_graph"]
        assert not any(message["type"] == "agent.changed" for message in messages)
        assert messages[-1]["type"] == "text.completed"
        refused = [entry for entry in controller.history.entries if entry.kind == "handover"]
        assert len(refused) == 1 and refused[0].handover.outcome == "refused"
        assert refused[0].handover.reason == "refused_graph"
        assert refused[0].items()[1]["output"] == "refused: refused_graph"
        # Words that the person read before it are stored, and the model gets them once.
        kinds = [entry.kind for entry in controller.history.entries]
        assert kinds == ["user_text", *["agent_answer"] * words, "handover", "agent_answer"]
        shown = "Synthetic greeting that the live model streams before it routes"
        assert json.dumps(requests[1]["input"]).count(shown) == int(words)
        await adapter.close()

    asyncio.run(scenario())


def test_a1_a6_a_colleague_sees_earlier_facts_and_tool_results_without_a_new_call(
    text_execution_case, monkeypatch
):
    answer_lookup(monkeypatch, {"status": "Order A-100 is shipped."})
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        controller.capability_client = object()
        # b-entry's sorted destinations: b-peer (handover_0), Goodbye, Routing.
        controls["wire_actions"] = [(LOOKUP, {"inputs": {}})]
        await controller.submit_text("text-a1", "My order number is A-100.")
        await controller.process_next(emit=emit)
        controls["wire_actions"] = [("handover_0", {})]
        await controller.submit_text("text-a6", "Can a colleague check the delivery?")
        await controller.process_next(emit=emit)
        assert controller.policy.active_agent_id == "b-peer"
        received = requests[-1]["input"]
        # A1: the order number said to the first agent is in the colleague's input.
        assert "My order number is A-100." in json.dumps(received)
        # A6: the earlier tool call and its result are there too, so no new call is needed.
        calls = [item["name"] for item in received if item.get("type") == "function_call"]
        assert calls == [LOOKUP, "handover_0"]
        assert "Order A-100 is shipped." in json.dumps(received)
        assert len(requests) == 4
        await adapter.close()

    asyncio.run(scenario())


def test_a3_after_a_transfer_through_routing_billing_sees_the_earlier_billing_exchange(
    text_execution_case,
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-billing", "Synthetic billing question")
        await controller.process_next(emit=emit)
        # b-entry → Routing naming alpha (beta has no connection to alpha) → a-entry.
        controls["wire_actions"] = [("handover_2", {"community_id": "alpha"}), ("handover_0", {})]
        await controller.submit_text("text-alpha", "Synthetic alpha question")
        await controller.process_next(emit=emit)
        assert controller.policy.active_agent_id == "a-entry"
        assert controller.policy.pending_destination is None
        # a-entry → b-entry directly over the alpha → beta connection.
        controls["wire_actions"] = [("handover_0", {})]
        await controller.submit_text("text-back", "Back to my bill, please.")
        await controller.process_next(emit=emit)
        assert controller.policy.active_agent_id == "b-entry"
        received = json.dumps(requests[-1]["input"])
        assert "Synthetic billing question" in received and "Synthetic alpha question" in received
        prompt = "Synthetic prompt for b-entry\n\n" + PASSED_ON
        assert requests[-1]["instructions"].endswith(prompt)
        paths = [e.handover.path for e in controller.history.entries if e.kind == "handover"]
        assert paths == ["routing", "routing", "direct"]
        await adapter.close()

    asyncio.run(scenario())


def test_a_handover_past_the_step_limit_is_still_refused(text_execution_case):
    """No agent is offered one there any more (feature 659); the check stays as a safety net."""
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-limit", "Synthetic question")
        item = controller.queue.take(now=controller.utc_now())
        item.steps = MAX_WORK_STEPS
        destination = controller.policy.offered()[0]
        source = controller.policy.slot
        with pytest.raises(HandoverRefused) as refused:
            await controller._apply_handoff(destination, item, source, StepActions(), "{}")
        assert refused.value.record.reason == "refused_step_limit"
        assert controller.policy.active_agent_id == source.active_agent_id
        await adapter.close()

    asyncio.run(scenario())


def test_a_chain_routing_entry_colleague_stays_within_the_step_limit(text_execution_case):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    # Routing's sorted destinations: a-entry, b-entry, Goodbye; b-entry's: b-peer, Goodbye, Routing.
    controls["wire_actions"] = [("handover_1", {}), ("handover_0", {})]

    async def scenario():
        controls["initial_flow"] = True
        controller = await setup()
        await controller.submit_text("text-chain", "Synthetic chain request")
        await controller.process_next(emit=emit)
        assert not any(message["type"] == "error" for message in messages), messages
        assert controller.policy.active_agent_id == "b-peer" and len(requests) == 3
        assert [m["agentId"] for m in messages if m["type"] == "agent.changed"] == [
            "routing",
            "b-entry",
            "b-peer",
        ]
        handovers = [e.handover for e in controller.history.entries if e.kind == "handover"]
        assert [(h.source_agent_id, h.destination_agent_id, h.path) for h in handovers] == [
            ("routing", "b-entry", "routing"),
            ("b-entry", "b-peer", "peer"),
        ]
        # Every step of the chain saw the request, and the last one both handoffs.
        assert all("Synthetic chain request" in json.dumps(r["input"]) for r in requests)
        assert [i["output"] for i in requests[2]["input"] if "output" in i] == ["applied"] * 2
        await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("path", "asked"),
    [
        # Routing answers, hands over to b-entry, or b-entry hands on to b-peer.
        ([], 1),
        (["Synthetic beta routing"], 2),
        (["Synthetic beta routing", "b-peer"], 3),
    ],
)
def test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer(
    text_execution_case, path, asked
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    status = {"state": "still_working", "message": "I'm looking into order 4711."}
    ahead = list(path)

    def route(body):
        # An agent that can write a status line does so before it hands over or answers.
        names = [tool["name"] for tool in body["tools"]]
        if "report_progress" in names and body["input"][-1].get("output") != '"reported"':
            return "report_progress", status
        return (handoff_to(body, ahead.pop(0)), {}) if ahead else None

    controls["route"] = route
    controls["initial_flow"] = True

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-order", "Can you check order 4711 for me?")
        assert await controller.process_next(emit=emit)
        assert messages[-1]["type"] == "text.completed" and not ahead
        assert len(requests) == asked
        assert not [message for message in messages if message["type"] == "progress"]
        kinds = [entry.kind for entry in controller.history.entries]
        assert kinds == ["user_text", *["handover"] * len(path), "agent_answer"]
        await adapter.close()

    asyncio.run(scenario())


def test_a_text_agent_that_still_reports_progress_loses_only_that_message(text_execution_case):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["telemetry"] = telemetry = Telemetry("caller-runtime", "local")
    words = "I'm looking into order 4711."
    controls["wire_actions"] = [
        ("report_progress", {"state": "still_working", "message": words}),
    ]

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-report", "Synthetic order request")
        assert await controller.process_next(emit=emit)
        assert [message["type"] for message in messages] == ["error"] and len(requests) == 1
        failures = [e for e in telemetry.events if e["event"] == "test.work.failure"]
        assert [event["error_code"] for event in failures] == ["progress_unavailable"]
        await controller.submit_text("text-next", "Synthetic next request")
        assert await controller.process_next(emit=emit)
        assert messages[-1]["type"] == "text.completed" and len(requests) == 2
        assert words not in json.dumps([messages, telemetry.events])
        await controller.close()

    asyncio.run(scenario())


def test_every_handover_is_reported_with_roles_path_size_and_latency_but_no_content(
    text_execution_case,
):
    # Feature 007, FR-018/FR-019: content-free events, one per handover, one session id.
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    # Routing → b-entry → b-peer.
    controls["wire_actions"] = [("handover_1", {}), ("handover_0", {})]

    async def scenario():
        from opentelemetry import trace

        controls["initial_flow"], controls["telemetry"] = True, telemetry
        controller = await setup()
        with telemetry.span("test.work", {"test.kind": "text", "test.phase": "active"}):
            trace_id = format(trace.get_current_span().get_span_context().trace_id, "032x")
            await controller.submit_text("text-chain", "Synthetic private chain request")
            await controller.process_next(emit=emit)
        await adapter.close()
        return controller, trace_id

    try:
        controller, trace_id = asyncio.run(scenario())
        new = [
            event
            for event in telemetry.events
            if event["event"] in {"test.handover", "test.history"}
            or event.get("measurement") == "handover_seconds"
        ]
        handovers = [e for e in new if e["event"] == "test.handover"]
        assert [
            (e["outcome"], e["reason_code"], e["source_role"], e["destination_role"], e["path"])
            for e in handovers
        ] == [
            ("success", "applied", "welcome", "routing", "lifecycle"),
            ("success", "applied", "routing", "ordinary", "routing"),
            ("success", "applied", "ordinary", "ordinary", "peer"),
        ]
        sizes = [e["history_kib"] for e in new if e["event"] == "test.history"]
        assert sizes == ["<16"] * 3
        latencies = [(e["path"], float(e["value"])) for e in new if "measurement" in e]
        assert [path for path, _ in latencies] == ["routing", "peer"]
        assert all(0 <= value <= 600 for _, value in latencies)
        assert all(e["kind"] == "text" for e in new)
        # One session correlation id and the work's trace on every new event.
        assert len({e["correlation_id"] for e in new}) == 1
        assert {e["trace_id"] for e in new} == {trace_id}
        shown = json.dumps(new)
        for marker in ("Synthetic private chain request", "Synthetic shared streamed reply"):
            assert marker not in shown
        # No prompt and no handoff name: the measurement name is the only "handover_" text.
        assert "Synthetic prompt for" not in shown
        assert "handover_" not in shown.replace("handover_seconds", "")
        assert controller.policy.active_agent_id == "b-peer"
    finally:
        telemetry.close()


def test_a_refused_handover_is_reported_as_a_failure_with_its_reason(text_execution_case):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    # b-entry's handoff to b-peer with an argument it does not take: refused_graph.
    controls["wire_actions"] = [("handover_0", {"community_id": "alpha"})]

    async def scenario():
        controls["telemetry"] = telemetry
        controller = await setup()
        await controller.submit_text("text-refused", "Synthetic request")
        await controller.process_next(emit=emit)
        await adapter.close()

    try:
        asyncio.run(scenario())
        refused = [
            e
            for e in telemetry.events
            if e["event"] == "test.handover" and e["outcome"] == "failure"
        ]
        assert [(e["reason_code"], e["path"], e["destination_role"]) for e in refused] == [
            ("refused_graph", "peer", "ordinary")
        ]
        assert not [e for e in telemetry.events if e.get("measurement") == "handover_seconds"]
    finally:
        telemetry.close()


def test_welcome_hands_over_to_routing_after_the_text_greeting_and_never_runs_a_request(
    text_execution_case,
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controls["initial_flow"] = True
        controls["greeting"] = "Welcome! How can I help?"
        controller = await setup()
        assert controller.policy.active_agent_id == "welcome"
        await controller.open_text(emit, started=asyncio.get_running_loop().time())
        assert controller.policy.active_agent_id == "routing"
        assert [m["type"] for m in messages] == ["text.delta", "text.completed", "agent.changed"]
        assert [entry.kind for entry in controller.history.entries] == ["agent_answer"]
        assert controller.history.entries[0].agent_id == "welcome"
        # The move happens once; a later call does nothing.
        assert not await controller.leave_welcome(emit)
        assert not requests
        await adapter.close()

    asyncio.run(scenario())


def test_the_first_answer_of_a_german_call_says_in_german_that_it_is_an_ai(
    live_case, text_execution_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.configuration.pin(), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
            language="German",
        )
        delegation = {"id": "delegation-german", "type": "delegation", "target": "client"}
        created = {
            "type": "session.delegation.created",
            "delegation": delegation,
            "offset_ms": 10,
        }
        event = segment.protocol.accept(json.dumps(created))
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        assert await controller.process_next(emit=emit)
        assert [e["content"] for e in socket.sent if e["type"] == "session.commentary.append"] == [
            ANSWER_NOTE + "Ich bin Ihr digitaler Assistent \u2013 Synthetic shared streamed reply"
        ]
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("clear", [False, True])
def test_speech_delegation_uses_shared_executor_and_exact_id_without_guessing(
    live_case, text_execution_case, clear
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.modality_defaults import VOICE_PLATFORM_RULES

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-bound",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        event = await segment.next_event()
        accepted = await controller.submit_delegation(
            segment,
            event,
            task_text="Synthetic correlated task" if clear else None,
        )
        await controller.process_next(emit=emit)
        assert len(requests) == int(clear)
        appended = [event for event in socket.sent if event["type"] == "session.commentary.append"]
        assert len(appended) == 1 and appended[0]["delegation_id"] == "delegation-bound"
        assert len(appended[0]["content"].encode("utf-8")) <= 500
        if clear:
            assert (
                appended[0]["content"]
                == ANSWER_NOTE + "I'm your digital assistant \u2013 Synthetic shared streamed reply"
            )
            assert (
                requests[0]["instructions"]
                == VOICE_PLATFORM_RULES
                + "\n"
                + AGENT_RULE
                + "\n\nSynthetic routing prompt\n\n"
                + answer_request()
                + "\n\n"
                + ALREADY_SAID
            )
        else:
            assert "clarify" in appended[0]["content"].lower()
        assert not any(event["type"].startswith("text.") for event in messages)
        assert (
            await controller.submit_delegation(segment, event, task_text="Duplicate guessed work")
        ).duplicate
        assert not await controller.process_next(emit=emit)
        assert accepted.receipt.delegation_id == "delegation-bound"
        await segment.close()
        await adapter.close()

    asyncio.run(scenario())


LONG_SPOKEN_REPLY = "This spoken sentence carries one part of a long answer to the caller. " * 30


@pytest.mark.parametrize(
    "scenario_name", ["acknowledged", "one by one", "unacknowledged", "interrupted", "spent"]
)
def test_long_speech_reply_is_delivered_in_paced_parts(
    live_case, text_execution_case, monkeypatch, scenario_name
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services import conversation
    from caller_runtime.services.conversation import WORK_FAILED_LINE, ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.speech_parts import QUIET_HANDOVER

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    controls["reply"] = LONG_SPOKEN_REPLY
    if scenario_name == "unacknowledged":
        monkeypatch.setattr(conversation, "PART_ACK_SECONDS", 0.05)
    elif scenario_name == "one by one":
        monkeypatch.setattr(conversation, "PART_ACK_SECONDS", 30.0)
    original_send = socket.send

    async def send(raw):
        await original_send(raw)
        event = json.loads(raw)
        if event["type"] != "session.commentary.append" or event.get("delegation_id") is None:
            return
        if scenario_name in {"acknowledged", "spent"} and "event_id" in event:
            await socket.events.put(
                json.dumps(
                    {"type": "session.commentary.appended", "client_event_id": event["event_id"]}
                )
            )
        if scenario_name == "spent" and event["content"].startswith(REST_NOTE):
            clock.advance(40)

    socket.send = send

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now, telemetry=telemetry
        )

        async def read():
            while True:
                await segment.next_event()

        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-long",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        event = await segment.next_event()
        reader = asyncio.create_task(read())
        await controller.submit_delegation(segment, event, task_text="Synthetic correlated task")
        work = asyncio.create_task(controller.process_next(emit=emit))
        if scenario_name == "interrupted":
            # The rest starts without the confirmation; its second piece waits for one.
            for _ in range(1000):
                given = [e for e in socket.sent if e["type"] == "session.commentary.append"]
                if len(given) == 2:
                    break
                await asyncio.sleep(0.01)
            controller.interrupt_speech()
        elif scenario_name == "one by one":
            # The rest starts without a confirmation, and each further piece needs its own.
            for count in range(2, 7):
                for _ in range(1000):
                    given = [e for e in socket.sent if e["type"] == "session.commentary.append"]
                    if len(given) >= count:
                        break
                    await asyncio.sleep(0.01)
                await asyncio.sleep(0.05)
                given = [e for e in socket.sent if e["type"] == "session.commentary.append"]
                assert len(given) == count
                if "event_id" not in given[-1]:
                    break
                confirmation = {
                    "type": "session.commentary.appended",
                    "client_event_id": given[-1]["event_id"],
                }
                await socket.events.put(json.dumps(confirmation))
        await asyncio.wait_for(work, 10)
        reader.cancel()
        await asyncio.wait({reader})
        spoken = [e for e in socket.sent if e["type"] == "session.commentary.append"]
        thinking = [e for e in socket.sent if e["type"] == "session.thinking.append"]
        # The first quiet append is the handover update; any after it is the dropped note.
        assert thinking[0]["content"] == QUIET_HANDOVER
        notes = thinking[1:]
        assert all(e["delegation_id"] == "delegation-long" for e in spoken + notes)
        assert all(len(e["content"].encode("utf-8")) <= 500 for e in spoken + notes)
        assert WORK_FAILED_LINE not in json.dumps(spoken)
        if scenario_name in {"acknowledged", "one by one", "unacknowledged"}:
            begun = "I'm your digital assistant \u2013 "
            cut = len(LONG_SPOKEN_REPLY) // 30
            assert spoken[0]["content"] == FIRST_NOTE + begun + LONG_SPOKEN_REPLY[:cut]
            rest = "".join(e["content"] for e in spoken[1:])
            assert rest == REST_NOTE + LONG_SPOKEN_REPLY[cut:]
            assert len(spoken) >= 5 and not notes
            assert all("event_id" in e for e in spoken[:-1]) and "event_id" not in spoken[-1]
        elif scenario_name == "interrupted":
            assert len(spoken) == 2 and 1 <= len(notes) <= 3
            assert notes[0]["content"].startswith("The rest of the earlier answer was not spoken: ")
        else:
            assert len(spoken) == 2 and not notes
        await segment.close()
        await adapter.close()
        return len(spoken)

    try:
        sent = asyncio.run(scenario())
        measured = {
            e["measurement"]: int(e["value"])
            for e in telemetry.events
            if e["event"] == "test.speech_parts"
        }
        assert measured["parts"] >= 5
        assert measured["dropped_parts"] == measured["parts"] - sent
    finally:
        telemetry.close()


def test_spoken_greeting_is_the_first_assistant_history_entry(live_case, text_execution_case):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        for speaker, start, delta in (
            ("output", 0, "Hello and welcome. "),
            # A cough of the caller, without its mark, splits nothing.
            ("input", 50, " "),
            ("output", 100, "How can I help?"),
        ):
            await controller.accept_transcript(
                {
                    "type": f"session.{speaker}_transcript.delta",
                    "delta": delta,
                    "start_ms": start,
                    "end_ms": start + 50,
                },
                generation=1,
                input_audio_accepted=False,
            )
        await caller_says(controller, "Synthetic correlated task", start_ms=150)
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-after",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 200,
                }
            )
        )
        event = await segment.next_event()
        await controller.submit_delegation(segment, event, task_text="Synthetic correlated task")
        await controller.accept_transcript(
            {
                "type": "session.output_transcript.delta",
                "delta": "Later answer speech",
                "start_ms": 300,
                "end_ms": 350,
            },
            generation=1,
            input_audio_accepted=False,
        )
        await controller.process_next(emit=emit)
        sent = requests[-1]["input"]
        assert sent[0] == {
            "role": "assistant",
            "content": "[Voice assistant, spoken] Hello and welcome. How can I help?",
        }
        assert sent[1] == {"role": "user", "content": "[Caller, spoken] Synthetic correlated task"}
        # Speech after the delegation is still in progress, so the work item does not see it.
        assert "Later answer speech" not in json.dumps(sent)
        await segment.close()
        await adapter.close()

    asyncio.run(scenario())


def test_text_executor_runs_initial_welcome_routing_and_exact_entry_on_one_budget(
    text_execution_case,
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controls["initial_flow"] = True
        controller = await setup()
        accepted = await controller.submit_text("text-initial", "Synthetic beta request")
        await controller.process_next(emit=emit)
        # Welcome hands over without a model step (FR-030); Routing hands off to beta's entry.
        assert controller.policy.active_agent_id == "b-entry" and len(requests) == 2
        assert [request["instructions"] for request in requests] == [
            f"{modality_defaults.TEXT_PLATFORM_RULES}\n{AGENT_RULE}\n\n{prompt}\n\n{answer_request()}"
            for prompt in ("Synthetic routing prompt", "Synthetic prompt for b-entry")
        ]
        # Routing's choices are its handoffs: the entry agents, described by the communities'
        # routing descriptions, and the other enabled agents.
        from caller_runtime.services.handover_rules import FALLBACK

        descriptions = {
            tool["description"]
            for tool in requests[0]["tools"]
            if tool["name"].startswith("handover")
        }
        assert {
            "Alpha: Synthetic alpha routing" + FALLBACK,
            "Beta: Synthetic beta routing" + FALLBACK,
            *("Alpha: a-source", "Alpha: a-peer", "Beta: b-peer"),
        } <= descriptions
        assert all("Synthetic beta request" in json.dumps(request["input"]) for request in requests)
        assert controller.queue.lookup("text-initial") == accepted.receipt
        assert [
            message["agentId"] for message in messages if message["type"] == "agent.changed"
        ] == [
            "routing",
            "b-entry",
        ]
        assert messages[-1]["type"] == "text.completed"
        await adapter.close()

    asyncio.run(scenario())


def test_a_reply_that_greets_and_routes_in_one_response_continues_to_the_entry(
    text_execution_case, admission_case, monkeypatch
):
    """The live model answers with text and a function call in the same Responses output, and the
    store answers slowly enough that stream gating overlaps the tool's own transition."""
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case
    read = container.read_item

    async def slow_read(*arguments, **keywords):
        await asyncio.sleep(0.02)
        return await read(*arguments, **keywords)

    monkeypatch.setattr(container, "read_item", slow_read)

    async def scenario():
        controls["initial_flow"] = True
        controls["text_with_call"] = True
        controller = await setup()
        await controller.submit_text("text-greeting", "Synthetic beta request")
        await controller.process_next(emit=emit)
        assert not any(message["type"] == "error" for message in messages), messages
        assert controller.policy.active_agent_id == "b-entry" and len(requests) == 2
        assert messages[-1]["type"] == "text.completed"
        await adapter.close()

    asyncio.run(scenario())


def test_speech_handover_keeps_the_socket_and_announces_the_agent_at_the_same_generation(
    live_case, text_execution_case, monkeypatch
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)

        async def connect(url, **options):
            raise AssertionError("an agent change must not open a second Live session")

        monkeypatch.setattr(segment.adapter, "_factory", connect)
        segments = SpeechSegments(current=segment)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now, speech_segments=segments
        )
        controls["initial_flow"] = True
        await caller_says(controller, "Synthetic beta request")
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-initial",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 100,
                }
            )
        )
        accepted = await controller.submit_delegation(
            segment,
            await segment.next_event(),
            task_text="Synthetic beta request",
        )
        await controller.process_next(emit=emit)
        assert policy.active_agent_id == "b-entry" and len(requests) == 2
        assert policy.slot.generation == slot.generation and socket.closed == 0
        assert segments.current is segment and not segment.protocol.closed
        # The answer goes to the delegation that asked, on the one Live session (FR-013).
        final = [event for event in socket.sent if event["type"] == "session.commentary.append"]
        assert len(final) == 1 and final[0]["delegation_id"] == "delegation-initial"
        assert (
            final[0]["content"]
            == ANSWER_NOTE + "I'm your digital assistant \u2013 Synthetic shared streamed reply"
        )
        changes = [message for message in messages if message["type"] == "agent.changed"]
        assert [(m["agentId"], m["generation"]) for m in changes] == [
            ("routing", slot.generation),
            ("b-entry", slot.generation),
        ]
        assert not any(message["type"] == "generation.changed" for message in messages)
        assert not any(event["type"].startswith("text.") for event in messages)
        # GPT-Live never receives tool calls, results or handovers (FR-013).
        assert not any("handover_" in json.dumps(event) for event in socket.sent)
        assert (
            controller.queue.lookup(
                accepted.receipt.task_id,
                accepted.receipt.provider_session_id,
                accepted.receipt.delegation_id,
            )
            == accepted.receipt
        )
        kinds = [entry.kind for entry in controller.history.entries]
        assert kinds == ["caller_speech", "handover", "delegation_result"]
        assert {entry.at_ms for entry in controller.history.entries[1:]} == {100.0}
        await segment.close()
        await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("fault", [False, True])
def test_speech_reader_keeps_one_session_across_agent_changes_and_never_fault_reconnects(
    live_case, monkeypatch, fault
):
    import base64

    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    service, repository, clock, socket, opened = live_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        entered = asyncio.Event()
        receive = socket.recv

        async def observed_receive():
            entered.set()
            if fault:
                raise ConnectionError("synthetic-provider-fault")
            return await receive()

        async def connect(url, **options):
            raise AssertionError("no reconnect")

        monkeypatch.setattr(socket, "recv", observed_receive)
        monkeypatch.setattr(segment.adapter, "_factory", connect)
        segments = SpeechSegments(current=segment)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        if fault:
            with pytest.raises(PermissionError):
                await segments.next_event()
            assert (
                (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
                .authority.slots[0]
                .terminal_fence
            )
        else:
            reader = asyncio.create_task(segments.next_event())
            await asyncio.wait_for(entered.wait(), 1)
            await policy.handover(
                "routing",
                "lifecycle",
                WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10)),
            )
            pcm = b"\0" * 960
            await socket.events.put(
                json.dumps(
                    {
                        "type": "session.output_audio.delta",
                        "delta": base64.b64encode(pcm).decode(),
                    }
                )
            )
            generation, event = await asyncio.wait_for(reader, 1)
            assert generation == policy.slot.generation == slot.generation and event["pcm"] == pcm
            await segments.current.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("completed", [False, True])
def test_text_stop_clears_volatile_context_but_only_definitive_work_releases(
    text_execution_case, admission_case, monkeypatch, completed
):
    from caller_runtime.services.admission import AdmissionError
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)
        controls["observations"] = observations
        monkeypatch.setattr(adapter, "_settlement_observer", observations)
        monkeypatch.setattr(
            service,
            "_cleanup_verifier",
            ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now),
        )
        controller = await setup()
        controls["blocked"] = not completed
        await controller.submit_text("text-cleanup", "Synthetic volatile private question")
        if completed:
            await controller.process_next(emit=emit)
            assert controller.retained_bytes > 0
            clock.advance(700)
        else:
            processing = asyncio.create_task(controller.process_next(emit=emit))
            await asyncio.wait_for(entered.wait(), 1)
        released = await controller.close()
        assert released is completed
        assert controller.retained_bytes == 0
        assert adapter.disposed is completed
        slots = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots
        if completed:
            assert not slots and await controller.close()
        else:
            assert slots[0].terminal_fence and slots[0].resources["model"].attempted == 1
            assert slots[0].resources["model"].settled == 0
            assert processing.done() and not await controller.close()
            # The held slot refuses the same manager until the stopped request finishes.
            with pytest.raises(AdmissionError, match="manager_busy"):
                await service.reserve(permit(2))
            # The stopped request finishes in the background; its outcome releases the slot.
            release.set()
            await asyncio.wait_for(controller._late_cleanup, 5)
            assert adapter.disposed and len(requests) == 1
            assert not (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots
            assert (await service.reserve(permit(3))).request_id == "request-3"

    asyncio.run(scenario())


def test_a_failed_model_call_keeps_the_session_and_its_stop_releases_the_slot_after_the_cap(
    text_execution_case, admission_case, monkeypatch
):
    from caller_runtime.services.admission import AdmissionError
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)
        controls["observations"] = observations
        monkeypatch.setattr(adapter, "_settlement_observer", observations)
        monkeypatch.setattr(adapter, "_request_cap", 0.5)
        monkeypatch.setattr(
            service,
            "_cleanup_verifier",
            ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now),
        )
        controller = await setup()
        controls["stream_status"] = 503
        await controller.submit_text("text-failed", "Synthetic private question")
        await controller.process_next(emit=emit)
        assert not controller.ended
        assert messages[-1]["code"] == "work_unavailable"
        assert messages[-1]["cleanupStatus"] == "active"
        # The provider's outcome is unknown, so the slot stays held until the cap.
        assert not await controller.close()
        with pytest.raises(AdmissionError, match="manager_busy"):
            await service.reserve(permit(2))
        await asyncio.wait_for(controller._late_cleanup, 5)
        assert not (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots
        assert (await service.reserve(permit(3))).request_id == "request-3"

    asyncio.run(scenario())


def test_speech_transcript_budget_is_volatile_and_only_verified_user_speech_refreshes_idle(
    live_case, text_execution_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        segments = SpeechSegments(current=segment)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now, speech_segments=segments
        )
        clock.advance(60)
        base = {
            "type": "session.output_transcript.delta",
            "delta": "Synthetic output",
            "start_ms": 0,
            "end_ms": 20,
            "event_id": "event_Eii7Pei1Kd9FKoUKP9eeQ",
        }
        await controller.accept_transcript(base, generation=1, input_audio_accepted=True)
        await controller.accept_transcript(
            base | {"type": "session.input_transcript.delta"},
            generation=1,
            input_audio_accepted=False,
        )
        unchanged = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert unchanged.idle_expires_at == slot.idle_expires_at
        await controller.accept_transcript(
            base | {"type": "session.input_transcript.delta"},
            generation=1,
            input_audio_accepted=True,
        )
        updated = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert updated.idle_expires_at == clock.utc_now() + timedelta(seconds=120)
        # The start of a mark for a sound can come on top of the longest piece.
        longest = base | {"delta": "x" * (8192 + HELD_LIMIT)}
        await controller.accept_transcript(longest, generation=1, input_audio_accepted=False)
        with pytest.raises(PermissionError, match="invalid_transcript"):
            longest["delta"] += "x"
            await controller.accept_transcript(longest, generation=1, input_audio_accepted=False)
        # Transcripts are history now: they count against the 256 KiB conversation limit.
        for index in range(9):
            await controller.accept_transcript(
                base
                | {"delta": "x" * 7000, "start_ms": index * 1000, "end_ms": (index + 1) * 1000},
                generation=1,
                input_audio_accepted=False,
            )
        assert 63000 < controller.retained_bytes < 256 * 1024
        with pytest.raises(PermissionError, match="transcript_limit"):
            for index in range(9, 60):
                await controller.accept_transcript(
                    base
                    | {
                        "delta": "x" * 7000,
                        "start_ms": index * 1000,
                        "end_ms": (index + 1) * 1000,
                    },
                    generation=1,
                    input_audio_accepted=False,
                )
        assert controller.retained_bytes == 0
        await controller.close()
        assert not requests and socket.closed == 1

    asyncio.run(scenario())


def test_failed_work_keeps_session_and_never_dispatches_expired_queue(
    text_execution_case, admission_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        controls["blocked"] = True
        await controller.submit_text("text-first", "Synthetic first volatile input")
        processing = asyncio.create_task(controller.process_next(emit=emit))
        await asyncio.wait_for(entered.wait(), 1)
        clock.advance(1)
        await controller.submit_text("text-pending", "Synthetic pending volatile input")
        clock.advance(21)
        release.set()
        await processing
        assert len(requests) == 1 and not any(
            message["type"] == "text.completed" for message in messages
        )
        assert messages[-1] == {
            "type": "error",
            "code": "work_unavailable",
            "generation": controller.policy.slot.generation,
            "messageId": "text-first",
            "cleanupStatus": "active",
        }
        # A failure bounded to one item keeps the session; the expired item is dropped unsent.
        assert not controller.ended
        assert await controller.process_next(emit=emit)
        assert len(requests) == 1 and messages[-1]["code"] == "work_unavailable"
        assert not await controller.process_next(emit=emit)
        assert not (
            (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
            .authority.slots[0]
            .terminal_fence
        )
        await controller.close()
        assert controller.retained_bytes == 0
        await asyncio.wait_for(adapter.drained(), 5)
        assert adapter.disposed

    asyncio.run(scenario())


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_zero_attempt_expired_start_releases_without_allocating_cleanup_model_or_live(
    text_execution_case, admission_case, monkeypatch, mode
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode=mode))
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)
        monkeypatch.setattr(
            service,
            "_cleanup_verifier",
            ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now),
        )
        policy = ConversationPolicy(slot=slot, snapshot=cache.pin(), admission=service)
        telemetry = Telemetry("caller-runtime", "local")
        try:
            controller = ConversationExecutor(
                policy=policy,
                text_adapter=adapter,
                utc_now=clock.utc_now,
                cleanup_observations=observations,
                telemetry=telemetry,
            )
            clock.advance(700)
            assert await controller.close()
            assert not requests and adapter.disposed and controller.retained_bytes == 0
            assert not (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots
            assert telemetry.events[-1]["event"] == "test.cleanup"
            assert (
                telemetry.events[-1]["kind"] == ("voice" if mode == "speech" else "text")
                and telemetry.events[-1]["outcome"] == "success"
            )
            serialized = json.dumps(telemetry.events)
            assert slot.session_id not in serialized and slot.actor_key not in serialized
        finally:
            telemetry.close()

    asyncio.run(scenario())


def test_cleanup_timeout_never_fabricates_disposal_and_always_purges(
    text_execution_case, admission_case, monkeypatch
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.conversation import ConversationExecutor

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        existing = await setup()
        telemetry = Telemetry("caller-runtime", "local")
        controller = ConversationExecutor(
            policy=existing.policy, text_adapter=adapter, utc_now=clock.utc_now, telemetry=telemetry
        )
        await controller.submit_text("text-pending-close", "Synthetic volatile stop content")
        actual_close = adapter.close

        async def blocked_close():
            await asyncio.Event().wait()

        monkeypatch.setattr(adapter, "close", blocked_close)
        try:
            assert not await controller.close(deadline=asyncio.get_running_loop().time() + 0.05)
            assert controller.retained_bytes == 0 and not adapter.disposed
            assert telemetry.events[-1]["reason_code"] == "cleanup_pending"
            pending_events = [
                event for event in telemetry.events if event.get("reason_code") == "cleanup_pending"
            ]
            assert len(pending_events) == 3
            assert len({event["correlation_id"] for event in pending_events}) == 1
            assert (
                (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
                .authority.slots[0]
                .terminal_fence
            )
        finally:
            await actual_close()
            telemetry.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("speech", [False, True])
def test_authority_loss_still_disposes_owned_resources_but_never_releases(
    text_execution_case, live_case, admission_case, monkeypatch, speech
):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, clock, socket, opened = live_case

    async def scenario():
        if speech:
            original, segment = await opened()
            slot = await service.check_output(
                original.session_id, original.owner_epoch, generation=1
            )
            segments = SpeechSegments(current=segment)
            policy = ConversationPolicy(
                slot=slot, snapshot=service.configuration.pin(), admission=service
            )
            controller = ConversationExecutor(
                policy=policy, text_adapter=adapter, utc_now=clock.utc_now, speech_segments=segments
            )
        else:
            controller = await setup()

        async def unavailable(*, deadline):
            raise AuthorityUnavailable()

        monkeypatch.setattr(repository, "read", unavailable)
        assert not await controller.close()
        assert adapter.disposed and controller.retained_bytes == 0
        if speech:
            assert socket.closed == 1 and segment.disposed
        assert not requests

    asyncio.run(scenario())


@pytest.mark.parametrize("fault", ["provider-body", "oversized"])
def test_wire_rejects_unreviewed_or_oversized_server_control_before_enqueue(
    text_execution_case, fault
):
    from types import SimpleNamespace

    from caller_runtime.api.voice import VoiceWire

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        wire = VoiceWire(SimpleNamespace())
        wire.session = controller
        event = (
            {
                "type": "session.delegation.created",
                "provider_body": "synthetic-private-provider-body",
            }
            if fault == "provider-body"
            else {"type": "text.delta", "messageId": "text-1", "text": "x" * 8193}
        )
        with pytest.raises(PermissionError):
            await wire.emit(event)
        assert wire._outbound.empty() and not requests
        await controller.close()

    asyncio.run(scenario())


def test_wire_control_queue_never_exceeds_sixty_four_pending_messages(text_execution_case):
    from types import SimpleNamespace

    from caller_runtime.api.voice import VoiceWire

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        wire = VoiceWire(SimpleNamespace())
        wire.session = controller
        for index in range(64):
            await wire.emit({"type": "pong", "nonce": "n" + str(index)})
        with pytest.raises(PermissionError, match="control_queue_full"):
            await wire.emit({"type": "pong", "nonce": "overflow"})
        assert wire._outbound.qsize() == 64
        generation, raw = wire._outbound.get_nowait()
        wire._outbound.task_done()
        envelope = json.loads(raw)
        assert envelope["sessionId"] == controller.policy.slot.session_id
        assert envelope["sequence"] == 1 and generation == envelope["generation"]
        await controller.close()

    asyncio.run(scenario())


def test_wire_rechecks_authority_before_queued_output_not_just_at_enqueue(
    text_execution_case, admission_case
):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from caller_runtime.api.voice import VoiceWire
    from caller_runtime.services.admission import AdmissionError

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        socket = SimpleNamespace(send_text=AsyncMock())
        wire = VoiceWire(socket)
        wire.session = controller
        await wire.emit({"type": "pong", "nonce": "queued-before-expiry"})
        clock.advance(121)
        with pytest.raises(AdmissionError, match="session_expired"):
            await asyncio.wait_for(wire.write(), 1)
        socket.send_text.assert_not_awaited()
        await controller.close()

    asyncio.run(scenario())


def test_audio_flow_bounds_capture_rate_sequences_and_generation_without_idle_flags():
    import struct

    from caller_runtime.api.voice import AudioFlow

    ticks = [0.0]
    flow = AudioFlow(generation=7, monotonic=lambda: ticks[0])
    pcm = b"\0" * 1920
    for sequence in range(1, 7):
        assert flow.input(struct.pack(">BII", 1, 7, sequence) + pcm) == (sequence, pcm)
    with pytest.raises(PermissionError, match="capture_credit_exhausted"):
        flow.input(struct.pack(">BII", 1, 7, 7) + b"\0" * 960)
    ticks[0] += 0.02
    assert flow.input(struct.pack(">BII", 1, 7, 7) + b"\0" * 960)[0] == 7
    with pytest.raises(PermissionError, match="invalid_audio_sequence"):
        flow.input(struct.pack(">BII", 1, 7, 7) + b"\0" * 960)
    # Capture of a retired generation that was still on the wire is dropped; a newer one fails.
    assert flow.input(struct.pack(">BII", 1, 6, 8) + b"\0" * 960) is None
    with pytest.raises(PermissionError, match="stale_generation"):
        flow.input(struct.pack(">BII", 1, 8, 8) + b"\0" * 960)
    assert flow.input_sequence == 7
    ticks[0] -= 1
    with pytest.raises(PermissionError, match="audio_clock_invalid"):
        flow.input(struct.pack(">BII", 1, 7, 8) + b"\0" * 960)


def test_audio_flow_played_ack_cannot_free_unsent_audio_or_exceed_500ms():
    import struct

    from caller_runtime.api.voice import AudioFlow

    flow = AudioFlow(generation=3, monotonic=lambda: 0.0)
    frames = flow.output(b"\0" * 24000, generation=3)
    assert len(frames) == 25 and flow.pending_bytes == 24000
    assert struct.unpack(">BII", frames[0][:9]) == (1, 3, 1)
    assert all(0 < len(frame) - 9 <= 1920 and (len(frame) - 9) % 2 == 0 for frame in frames)
    with pytest.raises(PermissionError, match="playback_credit_exhausted"):
        flow.output(b"\0" * 960, generation=3)
    with pytest.raises(PermissionError, match="invalid_played_ack"):
        flow.played(1, generation=3)
    for sequence in range(1, 11):
        flow.sent(sequence, generation=3)
    flow.played(10, generation=3)
    assert flow.pending_bytes == 14400
    flow.played(10, generation=3)
    assert flow.pending_bytes == 14400
    with pytest.raises(PermissionError, match="invalid_played_ack"):
        flow.played(9, generation=3)
    flow.output(b"\0" * 960, generation=3)
    flow.reset(4)
    assert flow.pending_bytes == 0
    with pytest.raises(PermissionError, match="stale_generation"):
        flow.played(10, generation=3)


def test_only_audible_output_counts_as_unplayed_speech():
    # GPT-Live streams silence between replies (sample peaks up to 34 on int, 2026-12-07).
    from caller_runtime.api.voice import AUDIBLE_PEAK, AudioFlow, PlaybackQueue, audible

    def pcm(peak, samples=480):
        return (peak.to_bytes(2, "little", signed=True) + b"\0\0") * (samples // 2)

    assert AUDIBLE_PEAK == 256
    assert not audible(b"") and not audible(pcm(0)) and not audible(pcm(34))
    assert not audible(pcm(255)) and audible(pcm(256)) and audible(pcm(-4096))
    flow = AudioFlow(generation=1, monotonic=lambda: 0.0)
    flow.output(pcm(34) + pcm(4096), generation=1)
    assert (flow.pending_bytes, flow.pending_audible_bytes) == (1920, 960)
    flow.sent(1, generation=1)
    flow.sent(2, generation=1)
    flow.played(1, generation=1)
    assert (flow.pending_bytes, flow.pending_audible_bytes) == (960, 960)
    flow.played(2, generation=1)
    assert (flow.pending_bytes, flow.pending_audible_bytes) == (0, 0)
    flow.output(pcm(4096), generation=1)
    flow.reset(2)
    assert flow.pending_audible_bytes == 0
    queue = PlaybackQueue(24000)
    queue.put(1, pcm(0))
    queue.put(1, pcm(512))
    assert (queue.retained_bytes, queue.retained_audible_bytes) == (1920, 960)
    queue.put(2, pcm(0))
    assert (queue.retained_bytes, queue.retained_audible_bytes) == (960, 0)


@pytest.mark.parametrize("fault", ["short", "protocol", "odd", "oversized"])
def test_audio_flow_rejects_malformed_before_pcm_acceptance(fault):
    import struct

    from caller_runtime.api.voice import AudioFlow

    frame = struct.pack(">BII", 2 if fault == "protocol" else 1, 1, 1)
    frame += b"\0" * (1922 if fault == "oversized" else 959 if fault == "odd" else 960)
    if fault == "short":
        frame = frame[:8]
    with pytest.raises(PermissionError):
        AudioFlow(generation=1, monotonic=lambda: 0.0).input(frame)


def test_wire_audio_shares_writer_budget_and_keeps_playing_across_an_agent_change(
    live_case, text_execution_case, monkeypatch
):
    import struct
    from types import SimpleNamespace

    from caller_runtime.api.voice import VoiceWire
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy, SpeechSegments

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        wire = VoiceWire(SimpleNamespace())
        segments = SpeechSegments(current=segment)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now, speech_segments=segments
        )
        wire.session = controller
        await wire.audio_output(b"\0" * 24000, generation=1)
        assert wire.audio.pending_bytes == 24000 and wire._outbound.qsize() == 25
        await policy.handover(
            "routing",
            "lifecycle",
            WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10)),
        )
        # An agent change keeps the generation, so queued speech is not discarded (FR-013).
        assert policy.slot.generation == 1
        assert wire.audio.pending_bytes == 24000 and wire._outbound.qsize() == 25
        generation, frame = wire._outbound.get_nowait()
        wire._outbound.task_done()
        assert isinstance(frame, bytes)
        assert struct.unpack(">BII", frame[:9]) == (1, 1, 1)
        wire.dispose()
        assert wire.audio.pending_bytes == 0 and wire._outbound.empty()
        await controller.close()

    asyncio.run(scenario())


def test_speech_fragments_correlate_bounded_verified_input_without_inventing_turns():
    from caller_runtime.services.delegation import SpeechFragments

    fragments = SpeechFragments()
    fragments.append("Synthetic ", start_ms=0, end_ms=100, generation=1, accepted=True)
    fragments.append("request?", start_ms=100, end_ms=200, generation=1, accepted=True)
    assert fragments.retained_bytes > 0
    assert fragments.consume(offset_ms=250, generation=1) == "Synthetic request?"
    assert fragments.retained_bytes == 0
    fragments.append("Unverified speech", start_ms=0, end_ms=100, generation=1, accepted=False)
    assert fragments.consume(offset_ms=150, generation=1) is None
    fragments.append("Old generation", start_ms=0, end_ms=100, generation=1, accepted=True)
    assert fragments.consume(offset_ms=150, generation=2) is None


@pytest.mark.parametrize("fault", ["malformed", "oversized"])
def test_speech_fragments_require_clarification_on_a_malformed_fragment(fault):
    from caller_runtime.services.delegation import SpeechFragments

    fragments = SpeechFragments()
    fragments.append("Synthetic ", start_ms=0, end_ms=100, generation=1, accepted=True)
    if fault == "malformed":
        fragments.append("backwards", start_ms=120, end_ms=110, generation=1, accepted=True)
    else:
        fragments.append("x" * 4097, start_ms=100, end_ms=200, generation=1, accepted=True)
    assert fragments.retained_bytes == 0
    assert fragments.consume(offset_ms=200, generation=1) is None


def test_speech_fragments_give_a_delegation_what_began_by_its_offset():
    from caller_runtime.services.delegation import SpeechFragments

    fragments = SpeechFragments()
    # Live's transcript runs past the delegation's offset and its deltas may overlap.
    fragments.append("Check my ", start_ms=0, end_ms=400, generation=1, accepted=True)
    fragments.append("order.", start_ms=380, end_ms=650, generation=1, accepted=True)
    fragments.append(" And ", start_ms=900, end_ms=950, generation=1, accepted=True)
    assert fragments.consume(offset_ms=600, generation=1) == "Check my order."
    fragments.append("my invoice.", start_ms=950, end_ms=1200, generation=1, accepted=True)
    # Speech long before a delegation still counts; the agent judges it in context.
    assert fragments.consume(offset_ms=9000, generation=1) == " And my invoice."
    assert fragments.consume(offset_ms=9100, generation=1) is None


def test_speech_fragments_keep_the_newest_four_kib():
    from caller_runtime.services.delegation import SpeechFragments

    fragments = SpeechFragments()
    fragments.append("o" * 3000, start_ms=0, end_ms=100, generation=1, accepted=True)
    fragments.append("n" * 2000, start_ms=100, end_ms=200, generation=1, accepted=True)
    assert fragments.retained_bytes == 2000
    assert fragments.consume(offset_ms=300, generation=1) == "n" * 2000


def test_correlated_fragments_go_to_the_active_agent_within_the_speech_budget(
    live_case, text_execution_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.modality_defaults import VOICE_PLATFORM_RULES

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        # The endpoint gives every transcript to the history, which is what the agent reads.
        await controller.accept_transcript(
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic correlated fragment text",
                "start_ms": 0,
                "end_ms": 20,
            },
            generation=1,
            input_audio_accepted=False,
        )
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-fragments",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 20,
                }
            )
        )
        accepted = await controller.submit_delegation(
            segment,
            event,
            task_text="Synthetic correlated fragment text",
        )
        deadline = accepted.receipt.work.work_deadline_utc
        # A speech delegation gets the longer speech budget; text keeps 10 s.
        assert deadline == accepted.receipt.work.work_accepted_at + timedelta(seconds=30)
        await controller.process_next(emit=emit)
        assert [request["stream"] for request in requests] == [True]
        # Welcome never runs a request: the move to Routing comes first (FR-030).
        expected = VOICE_PLATFORM_RULES + "\n" + AGENT_RULE + "\n\nSynthetic routing prompt"
        expected += "\n\n" + answer_request() + "\n\n" + ALREADY_SAID
        assert requests[0]["instructions"] == expected
        assert requests[0]["input"][-1] == {
            "role": "user",
            "content": "[Caller, spoken] Synthetic correlated fragment text",
        }
        assert requests[0]["reasoning"]["effort"] == "low"
        # Client timeouts are the background cap; the work budget bounds the wait.
        assert max(controls["timeouts"][0].values()) == 60
        final = [event for event in socket.sent if event["type"] == "session.commentary.append"]
        assert len(final) == 1 and final[0]["delegation_id"] == "delegation-fragments"
        assert (
            final[0]["content"]
            == ANSWER_NOTE + "I'm your digital assistant \u2013 Synthetic shared streamed reply"
        )
        assert (
            controller.queue.lookup(
                accepted.receipt.task_id,
                accepted.receipt.provider_session_id,
                accepted.receipt.delegation_id,
            ).work.work_deadline_utc
            == deadline
        )
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["capability"].attempted == 0
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def test_slow_speech_delegation_has_no_holding_line_then_fails_alone_and_next_delegation_runs(
    live_case, text_execution_case
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.conversation import WORK_FAILED_LINE, ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        telemetry = Telemetry("caller-runtime", "local")
        controller = ConversationExecutor(
            policy=policy,
            text_adapter=adapter,
            utc_now=clock.utc_now,
            telemetry=telemetry,
        )

        async def delegate(delegation_id):
            event = segment.protocol.accept(
                json.dumps(
                    {
                        "type": "session.delegation.created",
                        "delegation": {
                            "id": delegation_id,
                            "type": "delegation",
                            "target": "client",
                        },
                        "offset_ms": 20,
                    }
                )
            )
            return await controller.submit_delegation(
                segment, event, task_text="Synthetic clear request"
            )

        def said(delegation_id):
            return [
                event["content"]
                for event in socket.sent
                if event["type"] == "session.commentary.append"
                and event["delegation_id"] == delegation_id
            ]

        controls["blocked"] = True
        await delegate("delegation-slow")
        processing = asyncio.create_task(controller.process_next(emit=emit))
        await asyncio.wait_for(entered.wait(), 1)
        await asyncio.sleep(0.2)
        # The fixed holding line is gone; progress comes only from the agent (FR-023).
        assert said("delegation-slow") == []
        clock.advance(31)
        release.set()
        assert await asyncio.wait_for(processing, 5)
        # Only this item failed: without a final state the caller hears the fallback line.
        assert said("delegation-slow") == [ANSWER_NOTE + WORK_FAILED_LINE]
        assert [
            (e["outcome"], e["reason_code"])
            for e in telemetry.events
            if e["event"] == "test.progress"
        ] == [("failure", "fallback_line")]
        assert messages[-1]["code"] == "work_unavailable" and not controller.ended
        assert any(
            event["event"] == "test.work" and event["outcome"] == "failure"
            for event in telemetry.events
        )
        controls["blocked"] = False
        entered.clear()
        # The late reply is discarded but still settles the attempt, unblocking new work.
        await asyncio.wait_for(adapter.drained(), 5)
        await delegate("delegation-next")
        assert await controller.process_next(emit=emit)
        assert said("delegation-next") == [
            ANSWER_NOTE + "I'm your digital assistant \u2013 Synthetic shared streamed reply"
        ]
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert not observed.terminal_fence
        assert observed.resources["model"].attempted == observed.resources["model"].settled
        assert len(requests) == 2
        assert all(request["reasoning"]["effort"] == "low" for request in requests)
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def test_synchronous_fence_blocks_dispatch_before_awaited_socket_or_store_cleanup(
    text_execution_case, admission_case, monkeypatch
):
    from types import SimpleNamespace

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        token_entered, token_release = asyncio.Event(), asyncio.Event()

        async def token(scope):
            token_entered.set()
            await token_release.wait()
            return SimpleNamespace(
                token="synthetic-delayed-token", expires_on=clock.utc_now().timestamp() + 900
            )

        monkeypatch.setattr(adapter.credential, "get_token", token)
        await controller.submit_text("text-fence", "Synthetic volatile pending question")
        processing = asyncio.create_task(controller.process_next(emit=emit))
        await asyncio.wait_for(token_entered.wait(), 1)
        controller.fence()
        assert controller.ended and controller.retained_bytes == 0
        assert service._terminal[controller.policy.slot.session_id].is_set()
        token_release.set()
        await processing
        assert not requests
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.terminal_fence and observed.attempted_through == 0

    asyncio.run(scenario())


def test_wire_rejects_old_played_generation_even_when_audio_sequence_is_reused(
    live_case, text_execution_case
):
    from types import SimpleNamespace

    from caller_runtime.api.voice import VoiceWire
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        wire = VoiceWire(SimpleNamespace())
        wire.session = controller
        wire._advance(2)
        with pytest.raises(PermissionError, match="stale_generation"):
            wire.command(
                json.dumps(
                    {
                        "type": "audio.played",
                        "sequence": 1,
                        "sessionId": slot.session_id,
                        "audioSequence": 1,
                        "generation": 3,
                    }
                )
            )
        # An ack of generation 1 was on the wire when it was retired; it is taken and ignored.
        assert (
            wire.command(
                json.dumps(
                    {
                        "type": "audio.played",
                        "sequence": 1,
                        "sessionId": slot.session_id,
                        "audioSequence": 1,
                        "generation": 1,
                    }
                )
            )[1]
            is False
        )
        assert (
            wire.command(
                json.dumps(
                    {
                        "type": "audio.played",
                        "sequence": 2,
                        "sessionId": slot.session_id,
                        "audioSequence": 0,
                        "generation": 2,
                    }
                )
            )[1]
            is False
        )
        wire.dispose()
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "message",
    [
        {"type": "output.interrupt", "generation": 1},
        {"type": "input.mute", "muted": True},
    ],
)
def test_wire_refuses_the_removed_interrupt_and_mute_controls(
    live_case, text_execution_case, message
):
    from types import SimpleNamespace

    from caller_runtime.api.voice import VoiceWire
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.configuration.pin(), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
        )
        wire = VoiceWire(SimpleNamespace())
        wire.session = controller
        # Mute input and Mute output act only in the browser and send nothing (T047).
        with pytest.raises(PermissionError, match="invalid_control"):
            wire.command(json.dumps(message | {"sequence": 1, "sessionId": slot.session_id}))
        wire.dispose()
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "event",
    [
        {"type": "audio.credit", "availableSamples": 6001},
        {"type": "audio.credit", "availableSamples": True},
        {"type": "command.ack", "acceptedSequence": 0},
        {"type": "pong", "nonce": "bad nonce"},
        {
            "type": "transcript.delta",
            "speaker": "provider-body",
            "fragment": "private",
            "start_ms": 0,
            "end_ms": 1,
        },
        {
            "type": "transcript.delta",
            "speaker": "user",
            "fragment": "private",
            "start_ms": 20,
            "end_ms": 1,
        },
    ],
    ids=["credit-bound", "credit-type", "ack-sequence", "nonce", "speaker", "timeline"],
)
def test_server_control_field_values_are_closed_not_only_key_names(event):
    from caller_runtime.api.voice import server_control

    with pytest.raises(PermissionError):
        server_control(event)


@pytest.mark.parametrize(
    "event",
    [
        {"type": "progress", "state": "unknown", "text": "Checking."},
        {"type": "progress", "state": "completed", "text": ""},
        {"type": "progress", "state": "completed", "text": "x" * 201},
        {"type": "progress", "state": "completed", "text": "Done.", "messageId": "m1"},
    ],
    ids=["state", "empty", "long", "extra-field"],
)
def test_voice_progress_control_is_validated(event):
    from caller_runtime.api.voice import server_control

    with pytest.raises(PermissionError):
        server_control(event)
    valid = {"type": "progress", "state": "still_working", "text": "Checking.", "generation": 1}
    assert server_control(valid) == valid


def test_voice_history_condensed_control_carries_no_fields():
    # Feature 007, R11: the Test page shows a status line; the content stays in the runtime.
    from caller_runtime.api.voice import server_control

    valid = {"type": "history.condensed", "generation": 1}
    assert server_control(valid) == valid
    with pytest.raises(PermissionError):
        server_control(valid | {"text": "Synthetic condensed account"})


@pytest.mark.parametrize(("setting", "sent"), [(None, True), (True, True), (False, False)])
def test_quiet_handover_follows_the_published_switch(
    live_case, text_execution_case, monkeypatch, setting, sent
):
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.speech_parts import QUIET_HANDOVER

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    settings = {} if setting is None else {"quietHandover": setting}
    monkeypatch.setattr(RevisionSnapshot, "conversation_settings", lambda self: dict(settings))

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-quiet",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text=None)
        quiet = [
            e["content"]
            for e in socket.sent
            if e["type"] == "session.thinking.append" and e["delegation_id"] == "delegation-quiet"
        ]
        assert quiet == ([QUIET_HANDOVER] if sent else [])
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def test_a_failure_in_voice_gives_the_fixed_sentence_once(
    live_case, text_execution_case, monkeypatch
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.conversation import WORK_FAILED_LINE, ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        telemetry = Telemetry("caller-runtime", "local")
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now, telemetry=telemetry
        )

        async def failing(item, emit):
            raise PermissionError("model_unavailable")

        monkeypatch.setattr(controller, "_execute", failing)
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-fail",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        assert await controller.process_next(emit=emit)
        spoken = [
            e["content"]
            for e in socket.sent
            if e["type"] == "session.commentary.append" and e["delegation_id"] == "delegation-fail"
        ]
        reasons = [e["reason_code"] for e in telemetry.events if e["event"] == "test.progress"]
        assert spoken == [ANSWER_NOTE + WORK_FAILED_LINE] and reasons == ["fallback_line"]
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def test_a_voice_agent_cannot_report_progress_and_its_question_is_sent_once(
    live_case, text_execution_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    question = "Which invoice do you mean?"
    controls["reply"] = question

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-question",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        assert await controller.process_next(emit=emit)
        spoken = [
            e["content"]
            for e in socket.sent
            if e["type"] == "session.commentary.append"
            and e["delegation_id"] == "delegation-question"
        ]
        assert spoken == [ANSWER_NOTE + "I'm your digital assistant \u2013 " + question]
        assert "report_progress" not in json.dumps(requests)
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def test_a_voice_test_shows_the_agent_and_the_tool_only_in_the_console(
    live_case, text_execution_case, monkeypatch
):
    from caller_runtime.observability import Telemetry
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.wait_feedback import FIRST_REMARK_SECONDS

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")
    remarks_due = []

    async def capability(self, *args, **kwargs):
        return {"name": "Synthetic public result"}

    def route(body):
        # Routing hands over to b-entry, which uses the same tool twice and then answers.
        if len(requests) == 1:
            return handoff_to(body, "Synthetic beta routing"), {}
        if len(requests) >= 4:
            return None
        tool = next(t["name"] for t in body["tools"] if t["name"].startswith("public_"))
        return tool, {"inputs": {}}

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    controls["route"] = route

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy,
            text_adapter=adapter,
            utc_now=clock.utc_now,
            capability_client=object(),
            telemetry=telemetry,
        )

        async def show(message):
            if message["type"] == "progress":
                remarks_due.extend(
                    wait.ready_at() - wait.started for wait in controller._waits.values()
                )
            await emit(message)

        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-lines",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        assert await controller.process_next(emit=show)
        shown = [message for message in messages if message["type"] == "progress"]
        assert shown == [
            {"type": "progress", "state": "still_working", "text": text, "generation": 1}
            for text in (
                "Routing is working on it",
                "b-entry is working on it",
                "b-entry is using public-lookup",
            )
        ]
        assert remarks_due == [pytest.approx(FIRST_REMARK_SECONDS)] * 3
        kept = [entry.items() for entry in controller.history.entries]
        for elsewhere in (socket.sent, requests, kept, telemetry.events):
            assert "is working on it" not in json.dumps(elsewhere)
            assert "is using" not in json.dumps(elsewhere)
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


def expiring_customer_system(service, clock, noticed_by):
    """The real client for customer systems; the session expires while its call is running."""
    from types import SimpleNamespace

    import httpx

    from caller_runtime.adapters.capability_client import ConversationCapabilityClient

    class Credentials:
        async def get_token(self, scope):
            if noticed_by == "call":
                clock.advance(121)
            return SimpleNamespace(
                token="synthetic-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def dispatch(request):
        assert noticed_by == "timeout"
        clock.advance(121)
        raise httpx.ReadTimeout("synthetic-timeout")

    return ConversationCapabilityClient(
        endpoint="https://management.fixture.example",
        approved_hosts=frozenset({"management.fixture.example"}),
        audience="11111111-2222-4333-8444-555555555555",
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx.MockTransport(dispatch),
    )


@pytest.mark.parametrize("noticed_by", ["call", "timeout"])
def test_an_expiry_during_a_call_to_a_customer_system_keeps_its_reason_in_voice(
    live_case, text_execution_case, noticed_by
):
    from caller_runtime.services.admission import AdmissionError
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    def route(body):
        if len(requests) == 1:
            return handoff_to(body, "Synthetic beta routing"), {}
        return LOOKUP, {"inputs": {}}

    controls["route"] = route

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.configuration.pin(), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
            capability_client=expiring_customer_system(service, clock, noticed_by),
        )
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-expiry",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        with pytest.raises(AdmissionError) as failure:
            await controller.process_next(emit=emit)
        assert failure.value.code == "session_expired" and clock.seconds == 121
        assert not [message for message in messages if message["type"] == "error"]
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("noticed_by", ["call", "timeout"])
def test_an_expiry_during_a_call_to_a_customer_system_ends_a_text_conversation_as_before(
    admission_case, text_execution_case, noticed_by
):
    service, repository, container, clock, permit, cache = admission_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    controls["wire_actions"] = [(LOOKUP, {"inputs": {}})]

    async def scenario():
        controller = await setup()
        controller.capability_client = expiring_customer_system(service, clock, noticed_by)
        await controller.submit_text("text-expiry", "Synthetic clear request")
        assert await controller.process_next(emit=emit)
        assert clock.seconds == 121
        assert (messages[-1]["type"], messages[-1]["code"]) == ("error", "work_unavailable")
        assert not await controller.process_next(emit=emit)
        await controller.close()

    asyncio.run(scenario())


def test_status_lines_are_short_few_and_only_for_voice(text_execution_case, monkeypatch):
    from caller_runtime.services.conversation import ProgressState
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def capability(self, *args, **kwargs):
        return {"name": "Synthetic public result"}

    def route(body):
        tool = next(t["name"] for t in body["tools"] if t["name"].startswith("public_"))
        return (tool, {"inputs": {}}) if len(requests) == 1 else None

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    controls["route"] = route

    async def scenario():
        controller = await setup()
        controller.capability_client = object()
        item = await controller.submit_text("text-lines", "Synthetic clear request")
        assert await controller.process_next(emit=emit)
        assert len(requests) == 2 and messages[-1]["type"] == "text.completed"
        assert not [message for message in messages if message["type"] == "progress"]
        controller._progress[item.receipt.task_id] = ProgressState()
        for text in ("x" * 300, "x" * 250, "a", "a", "b", "a", "c", "d", "e"):
            await controller._status_line(item, text, emit)
        shown = [message["text"] for message in messages if message["type"] == "progress"]
        assert shown == ["x" * 200, "a", "b", "a", "c", "d"]
        await controller.close()

    asyncio.run(scenario())


def test_status_lines_keep_the_whole_name_of_the_tool(live_case, text_execution_case, monkeypatch):
    from types import SimpleNamespace

    from caller_runtime.services.conversation import (
        STATUS_LINE_CHARACTERS,
        ConversationExecutor,
        ProgressState,
        StepActions,
    )
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, repository, clock, socket, opened = live_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def capability(self, *args, **kwargs):
        return {"name": "Synthetic public result"}

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    names = ["lookup-" + "x" * 120 + end for end in "ab"]
    assert {len(name) for name in names} == {128}

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.configuration.pin(), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
            capability_client=object(),
        )
        event = segment.protocol.accept(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-long",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                }
            )
        )
        await controller.submit_delegation(segment, event, task_text="Synthetic clear request")
        item = controller.queue.take(now=clock.utc_now())
        controller._progress[item.receipt.task_id] = ProgressState()
        for name in names:
            tool = controller._tool(
                "public_lookup",
                {"inputs": {"type": "object"}},
                item,
                slot,
                StepActions(),
                tool_id="public",
                action_id=name,
                agent_name="Agent " + "y" * 122,
                emit=emit,
            )
            context = SimpleNamespace(tool_call_id="call_" + name[-1])
            await tool.on_invoke_tool(context, json.dumps({"inputs": {}}))
        shown = [message["text"] for message in messages if message["type"] == "progress"]
        assert [text.rpartition(" is using ")[2] for text in shown] == names
        assert all(text.startswith("Agent y") for text in shown)
        assert all(len(text) <= STATUS_LINE_CHARACTERS for text in shown)
        controller.queue.finish(item.receipt)
        await segment.close()
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("line", ["NO_PROGRESS_RULE", "NO_PROGRESS_TEXT_RULE"])
def test_the_model_request_accepts_the_added_texts_on_top_of_the_limit(text_execution_case, line):
    from agents import ModelSettings

    from caller_runtime.domain.ai_introduction import answer_request

    line = getattr(modality_defaults, line)
    adapter = text_execution_case[-1]
    # Only the limit of the instructions counts here, not the one of the whole request.
    adapter.max_input_tokens = 128 * 1024

    def check(text):
        adapter._settings(text, [], ModelSettings(), [], [], None, None, None)

    async def scenario():
        await text_execution_case[0]()
        full = "x" * 36 * 1024
        check(full)
        check("rules\n" + line + full[5:])
        asked = "\n\n" + answer_request()
        check(full + asked)
        for text in (full + "x", "rules\n" + line + full, full + "x" + asked):
            with pytest.raises(PermissionError, match="model_context_limit"):
                check(text)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("end_ms", "since_first_s", "since_last_s", "counts", "far_ahead"),
    [
        # Recorded on int: Live transcript time against time since the first forwarded frame.
        (8400, 8.86, 0.4, True, False),
        (75800, 73.38, 0.4, True, False),
        (297600, 293.88, 0.4, True, False),
        # Microphone paused for 25 s: Live ran 4 s past the 21.4 s actually forwarded.
        (25400, 46.35, 0.4, True, False),
        # A first utterance shortly after ready, with the Live clock a second ahead.
        (4600, 2.0, 0.4, True, False),
        # About ten minutes with Live's clock 12 s ahead.
        (612000, 600.0, 0.4, True, False),
        # Issue 580: the clock 13.9 s ahead after 147.7 s, and further ahead early and late.
        (161600, 147.749, 0.4, True, True),
        (14000, 3.0, 0.4, True, True),
        (700000, 600.0, 0.4, True, True),
        # Speech after the microphone stopped forwarding, whatever the clock says.
        (8000, 20.0, 10.5, False, False),
        (80000, 20.0, 10.5, False, True),
    ],
)
def test_input_speech_counts_while_audio_is_forwarded_however_far_the_live_clock_is_ahead(
    end_ms, since_first_s, since_last_s, counts, far_ahead
):
    from caller_runtime.api.voice import clock_far_ahead, observed_speech

    # Counting forwarded samples rejected speech once capture had gaps, so idle expired mid-answer.
    frames = (100.0 - since_first_s, 100.0 - since_last_s)
    assert observed_speech(frames, 100.0) is counts
    assert clock_far_ahead(end_ms, frames, 100.0) is far_ahead
    assert observed_speech(None, 100.0) is False


def test_shared_model_readiness_uses_pinned_welcome_before_initial_ready_without_tools(
    text_execution_case, admission_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.snapshot_for(slot), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
        )
        controls["prepare"] = True
        await controller.prepare()
        assert len(requests) == 1 and requests[0]["instructions"] == "Synthetic welcome prompt"
        # A full Welcome reply on the live reasoning model took 4-10 s; readiness must stay short.
        assert requests[0]["max_output_tokens"] == 16 and not requests[0].get("tools")
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert (
            observed.ready_at is None
            and observed.resources["model"].attempted == observed.resources["model"].settled == 1
        )
        assert (
            observed.resources["live"].attempted == observed.resources["capability"].attempted == 0
        )
        assert controller.retained_bytes == 0
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_greeting_request_uses_welcome_with_mode_rules_low_effort_and_no_tools(
    text_execution_case, admission_case, mode
):
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services import modality_defaults
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy
    from caller_runtime.services.greeting import greeting_input

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode=mode))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.snapshot_for(slot), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
        )
        controls["greeting"] = "  Hello, welcome to the service. How can I help?  "
        now = clock.utc_now()
        work = WorkBudget(now, now + timedelta(seconds=5))
        assert await controller.greeting_text(mode, work) == (
            "Hello, welcome to the service, I'm your digital assistant. How can I help?"
        )
        body = controls["greeting_requests"][-1]
        rules = (
            modality_defaults.VOICE_PLATFORM_RULES
            if mode == "speech"
            else modality_defaults.TEXT_PLATFORM_RULES
        )
        assert body["instructions"] == f"{rules}\n{AGENT_RULE}\n\nSynthetic welcome prompt"
        assert body["input"] == greeting_input(mode)
        assert body["reasoning"] == {"effort": "low"}
        assert body["max_output_tokens"] == 256 and body["store"] is False
        assert not body.get("tools") and not body.get("stream")
        with pytest.raises(PermissionError, match="^mode_mismatch$"):
            await controller.greeting_text("text" if mode == "speech" else "speech", work)
        await controller.close()

    asyncio.run(scenario())


def test_configured_reasoning_effort_reaches_work_and_greeting_requests(text_execution_case):
    from caller_runtime.domain.conversation import WorkBudget

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        # CALLER_REASONING_EFFORT applies to every working agent and the greeting (T031).
        controller.reasoning_effort = adapter.reasoning_effort = "medium"
        await controller.submit_text("text-effort", "Synthetic effort request")
        await controller.process_next(emit=emit)
        assert [request["reasoning"] for request in requests] == [{"effort": "medium"}]
        controls["greeting"] = "Hello."
        now = controller.utc_now()
        await controller.greeting_text("text", WorkBudget(now, now + timedelta(seconds=5)))
        assert controls["greeting_requests"][-1]["reasoning"] == {"effort": "medium"}
        await controller.close()

    asyncio.run(scenario())


def test_greeting_request_is_cancellable_and_still_settles(text_execution_case, admission_case):
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.snapshot_for(slot), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
        )
        controls["greeting"], controls["greeting_block"] = "Late greeting", True
        now = clock.utc_now()
        task = asyncio.create_task(
            controller.greeting_text("speech", WorkBudget(now, now + timedelta(seconds=5)))
        )
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        release.set()
        await adapter.drained()
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["model"].attempted == observed.resources["model"].settled == 1
        await controller.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("outcome", ["model", "failed"])
def test_text_open_streams_the_greeting_and_keeps_it_as_the_first_assistant_turn(
    text_execution_case, outcome
):
    from caller_runtime.observability import Telemetry

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    telemetry = Telemetry("caller-runtime", "local")

    async def scenario():
        controls["telemetry"] = telemetry
        controller = await setup()
        controls["greeting"] = "Welcome! How can I help?"
        if outcome == "failed":
            controls["greeting_status"] = 429
        await controller.open_text(emit, started=asyncio.get_running_loop().time())
        start = "Welcome" if outcome == "model" else "Hello and welcome"
        end = "! How can I help?" if outcome == "model" else "! How can I help you today?"
        expected = start + ", I'm your digital assistant" + end
        assert [m["type"] for m in messages] == ["text.delta", "text.completed"]
        assert messages[0]["text"] == expected
        assert [(e.kind, e.content) for e in controller.history.entries] == [
            ("agent_answer", expected)
        ]
        # One request per turn: the open request makes only the greeting call.
        assert not requests and len(controls["greeting_requests"]) == 1
        with pytest.raises(PermissionError, match="^mode_mismatch$"):
            await controller.open_text(emit, started=asyncio.get_running_loop().time())
        await controller.close()

    try:
        asyncio.run(scenario())
        greeting = [e for e in telemetry.events if e["event"] == "test.greeting"]
        assert [(e["outcome"], e["reason_code"]) for e in greeting] == [
            ("success", "ready" if outcome == "model" else "fallback")
        ]
    finally:
        telemetry.close()


@pytest.mark.parametrize("reason", ["content_filter", "max_input_tokens"])
def test_readiness_fails_on_another_incomplete_reason_but_still_settles(
    text_execution_case, admission_case, reason
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        controller = ConversationExecutor(
            policy=ConversationPolicy(
                slot=slot, snapshot=service.snapshot_for(slot), admission=service
            ),
            text_adapter=adapter,
            utc_now=clock.utc_now,
        )
        controls["prepare"], controls["prepare_reason"] = True, reason
        with pytest.raises(PermissionError, match="^model_unavailable$"):
            await controller.prepare()
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["model"].attempted == observed.resources["model"].settled == 1
        await controller.close()

    asyncio.run(scenario())


def test_aggregate_context_overflow_fails_before_model_without_trimming_security_context(
    text_execution_case, admission_case
):
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        controller = await setup()
        for _ in range(5):
            controller.history.record_user_text("synthetic-private-context-" * 2300)
        assert controller.retained_bytes > 256 * 1024
        with pytest.raises(PermissionError, match="^conversation_context_limit$"):
            await controller.submit_text("text-overflow", "Synthetic new request")
        assert not requests and not messages
        await controller.close()
        assert controller.retained_bytes == 0 and adapter.disposed

    asyncio.run(scenario())


def test_configured_agent_registry_reuses_pinned_publication_and_reviewed_tools(
    runtime_revision_v2,
):
    from unittest.mock import Mock

    from agents import FunctionTool
    from agents.models.interface import Model

    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.conversation_agents import build_agents
    from caller_runtime.services.modality_defaults import TEXT_PLATFORM_RULES, VOICE_PLATFORM_RULES

    snapshot = RevisionSnapshot.validate(runtime_revision_v2(), etag='"agents-current"')
    model = Mock(spec=Model)
    selected = []

    async def invoke(context, arguments):
        return '{"name":"Synthetic approved result"}'

    def capabilities(agent):
        selected.append(agent["agentId"])
        if not agent["capabilityAssignments"]:
            return []
        return [
            FunctionTool(
                name="public_lookup",
                description="Synthetic public lookup",
                params_json_schema={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
                on_invoke_tool=invoke,
            )
        ]

    agents = build_agents(
        snapshot,
        model=model,
        mode="text",
        capabilities=capabilities,
    )
    configured = snapshot.for_runtime()["agents"]
    assert set(agents) == {agent["agentId"] for agent in configured}
    for agent in configured:
        sdk = agents[agent["agentId"]]
        assert sdk.name == agent["name"]
        assert (
            sdk.instructions == TEXT_PLATFORM_RULES + "\n" + AGENT_RULE + "\n\n" + agent["prompt"]
        )
        assert sdk.model is model and sdk.handoffs == []
        assert sdk.model_settings.store is False and sdk.model_settings.parallel_tool_calls is False
        assert sdk.model_settings.retry.max_retries == 0
        assert len(sdk.tools) == (1 if agent["capabilityAssignments"] else 0)
    assert selected == [agent["agentId"] for agent in configured if agent["role"] == "ordinary"]
    speech = build_agents(snapshot, model=model, mode="speech", capabilities=capabilities)
    for agent in configured:
        assert speech[agent["agentId"]].instructions == (
            VOICE_PLATFORM_RULES + "\n" + AGENT_RULE + "\n\n" + agent["prompt"]
        )


@pytest.mark.parametrize("corruption", ["hosted", "over-budget", "duplicate-name"])
def test_agent_registry_rejects_hosted_or_over_budget_tools_without_provider_work(
    runtime_revision_v2, corruption
):
    from unittest.mock import Mock

    from agents import FunctionTool, WebSearchTool
    from agents.models.interface import Model

    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.conversation_agents import build_agents

    snapshot = RevisionSnapshot.validate(runtime_revision_v2(), etag='"agents-current"')
    before = json.dumps(snapshot.for_runtime(), sort_keys=True)

    async def invoke(context, arguments):
        raise AssertionError("registry_validation_executed_tool")

    if corruption == "hosted":
        tools = [WebSearchTool()]
    else:
        tools = [
            FunctionTool(
                name="duplicate" if corruption == "duplicate-name" else f"lookup_{index}",
                description="Synthetic tool",
                params_json_schema={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
                on_invoke_tool=invoke,
            )
            for index in range(129 if corruption == "over-budget" else 2)
        ]
    with pytest.raises(PermissionError, match="unapproved_agent_tools"):
        build_agents(
            snapshot,
            model=Mock(spec=Model),
            mode="text",
            capabilities=lambda _agent: tools,
        )
    assert json.dumps(snapshot.for_runtime(), sort_keys=True) == before


@pytest.fixture
def limits(conversation_clock):
    from caller_runtime.domain.conversation import SessionLimits

    now = conversation_clock.utc_now()
    return SessionLimits(
        started_at=now,
        admission_deadline_utc=now + timedelta(seconds=10),
        auth_expires_at=now + timedelta(seconds=900),
    )


def test_ready_session_accepts_work_and_continuous_media_after_startup_expiry(
    limits, conversation_clock
):
    from caller_runtime.domain.conversation import WorkBudget

    conversation_clock.advance(4)
    limits.mark_ready(conversation_clock.utc_now())
    conversation_clock.advance(56)
    now = conversation_clock.utc_now()
    limits.require_media(now)
    work = WorkBudget.accept(limits, now)
    assert work.work_accepted_at == now
    assert work.work_deadline_utc == now + timedelta(seconds=10)
    assert work.remaining(now + timedelta(seconds=9)) == 1
    with pytest.raises(PermissionError, match="work_deadline_exceeded"):
        work.require(now + timedelta(seconds=10))
    limits.require_media(now + timedelta(seconds=11))


def test_first_ready_after_original_startup_deadline_rejects(limits, conversation_clock):
    conversation_clock.advance(10)
    with pytest.raises(PermissionError, match="admission_deadline_exceeded"):
        limits.mark_ready(conversation_clock.utc_now())
    assert limits.ready_at is None


def test_accepted_work_cannot_reset_its_queue_or_child_step_budget(limits, conversation_clock):
    from dataclasses import FrozenInstanceError

    from caller_runtime.domain.conversation import WorkBudget

    limits.mark_ready(conversation_clock.utc_now())
    accepted = WorkBudget.accept(limits, conversation_clock.utc_now())
    conversation_clock.advance(9)
    assert accepted.remaining(conversation_clock.utc_now()) == 1
    with pytest.raises(FrozenInstanceError):
        accepted.work_deadline_utc += timedelta(seconds=10)
    conversation_clock.advance(1)
    with pytest.raises(PermissionError, match="work_deadline_exceeded"):
        accepted.require(conversation_clock.utc_now())
    newer = WorkBudget.accept(limits, conversation_clock.utc_now())
    assert newer.work_deadline_utc > accepted.work_deadline_utc


@pytest.mark.parametrize("expiry", ["idle", "lifetime", "authentication", "terminal"])
def test_actual_session_expiry_still_denies_after_ready(limits, conversation_clock, expiry):
    limits.mark_ready(conversation_clock.utc_now())
    if expiry == "idle":
        conversation_clock.advance(120)
    elif expiry == "lifetime":
        for _index in range(5):
            conversation_clock.advance(110)
            limits.user_activity(conversation_clock.utc_now())
        conversation_clock.advance(50)
    elif expiry == "authentication":
        limits.auth_expires_at = conversation_clock.utc_now() + timedelta(seconds=1)
        conversation_clock.advance(1)
    else:
        limits.end()
    with pytest.raises(PermissionError):
        limits.require_media(conversation_clock.utc_now())


def test_idle_refresh_does_not_extend_already_accepted_work(limits, conversation_clock):
    from caller_runtime.domain.conversation import WorkBudget

    limits.mark_ready(conversation_clock.utc_now())
    conversation_clock.advance(115)
    work = WorkBudget.accept(limits, conversation_clock.utc_now())
    assert work.work_deadline_utc == limits.started_at + timedelta(seconds=120)
    conversation_clock.advance(4)
    limits.user_activity(conversation_clock.utc_now())
    assert limits.idle_expires_at > work.work_deadline_utc
    conversation_clock.advance(1)
    with pytest.raises(PermissionError, match="work_deadline_exceeded"):
        work.require(conversation_clock.utc_now())


def test_cleanup_budget_is_separate_after_all_business_deadlines_expire(limits, conversation_clock):
    limits.mark_ready(conversation_clock.utc_now())
    conversation_clock.advance(1000)
    limits.end()
    now = conversation_clock.utc_now()
    with pytest.raises(PermissionError):
        limits.require_media(now)
    assert limits.cleanup_deadline(now) == now + timedelta(seconds=10)
