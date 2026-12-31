"""Pinned active-agent position, handovers along the published graph, and the one Live session.

`ConversationPolicy` moves a session between agents and communities only along the pinned
configuration revision and only through admission transitions, so model text can never widen what
a session may reach. `handover` is the one way to change the active agent (feature 007): it
rechecks the destination against the same rules that offered it (`handover_rules`), applies the
transition within the work budget and returns the `Handover` record. A refusal raises with a fixed
code and leaves the position unchanged. `SpeechSegments` holds the one Live session of a voice
test, which an agent change never replaces.
"""

import asyncio
from time import monotonic_ns
from typing import Any
from uuid import uuid4

from caller_runtime.adapters.capability_client import (
    CapabilityTimeout,
    ConversationCapabilityClient,
)
from caller_runtime.adapters.gpt_live import GptLiveSession
from caller_runtime.domain.configuration import RevisionSnapshot
from caller_runtime.domain.conversation import TestSlot, WorkBudget
from caller_runtime.domain.records import ToolOutcome
from caller_runtime.domain.shared_history import Handover, HandoverReason
from caller_runtime.domain.visibility import CommunityVisibility
from caller_runtime.services.admission import (
    CONSOLE_TEST,
    AdmissionError,
    RecordSource,
    TestAdmissionService,
)
from caller_runtime.services.handover_rules import (
    NOT_SURE,
    Destination,
    HandoverPath,
    choices_through_routing,
    destinations,
    enabled,
)
from caller_runtime.services.record_writer import Observer, RecordWriter

# Policy and admission codes a handover refusal reports to the model (FR-008).
REFUSALS: dict[str, HandoverReason] = {
    "stale_agent_epoch": "refused_stale",
    "handover_not_allowed": "refused_graph",
    "work_deadline_exceeded": "refused_budget",
    "work_step_limit": "refused_step_limit",
}


class ConversationPolicy:
    def __init__(
        self,
        *,
        slot: TestSlot,
        snapshot: RevisionSnapshot,
        admission: TestAdmissionService,
        source: RecordSource = CONSOLE_TEST,
        voice: str | None = None,
    ) -> None:
        if (
            slot.revision_id != snapshot.revision_id
            or slot.policy_hash != snapshot.policy_hash
            or slot.graph_hash != snapshot.graph_hash
        ):
            raise ValueError("conversation_revision_mismatch")
        self.slot, self.snapshot, self.admission = slot, snapshot, admission
        self.source, self.voice = source, voice
        graph = snapshot.for_runtime()
        self.visibility = CommunityVisibility(graph)
        self._agents: dict[str, dict[str, Any]] = {
            agent["agentId"]: agent for agent in graph["agents"]
        }
        self._lock = asyncio.Lock()
        self._pending_destination: str | None = None
        # What Routing chooses from after `NOT_SURE`, worked out once: it is asked for each agent.
        self._unsure_choices: dict[str, tuple[str, ...]] = {}
        self.observer: Observer | None = None
        self.correlation_id = uuid4().hex

    def observe(
        self, writer: RecordWriter | None, identifier: str, *, new: bool
    ) -> Observer | None:
        if writer is not None:
            self.observer = writer.admit(
                identifier,
                "text" if self.slot.mode == "text" else "voice",
                new=new,
                restoring=not new,
                source=self.source,
                agent=self.active_agent_id,
                revision_id=self.slot.revision_id,
                number=self.snapshot.revision_number,
                idle=self.slot.idle_seconds,
                correlation_id=self.correlation_id,
                order=self.slot.text_order,
                voice=self.voice,
            )
        return self.observer

    def answered(self, agent_id: str) -> None:
        if self.observer:
            self.observer.answered(community=self._agents[agent_id]["role"] == "ordinary")

    @property
    def at_goodbye(self) -> bool:
        return self.active_agent_id == self.visibility.lifecycle_target("goodbye")

    @property
    def active_agent_id(self) -> str:
        return self.slot.active_agent_id

    @property
    def active_community_id(self) -> str | None:
        return self.slot.active_community_id

    @property
    def agent_epoch(self) -> int:
        return self.slot.agent_epoch

    @property
    def pending_destination(self) -> str | None:
        """The community a transfer through Routing is heading to, if one is in progress. The
        conversation's own community, which no agent can name, means that the agent wasn't sure."""
        return self._pending_destination

    def restore_pending(self, community_id: str | None) -> None:
        """Resume a stored Routing transfer; ignored unless Routing is active and may reach it, or
        one of the communities to choose from after `NOT_SURE`."""
        self._pending_destination = None
        if community_id is None or self._agents[self.active_agent_id]["role"] != "routing":
            return
        choices = self._choices(community_id)
        if any(enabled(destination, community_id, choices) for destination in self.offered()):
            self._pending_destination = community_id

    def _choices(self, pending: str | None) -> tuple[str, ...] | None:
        """What Routing chooses from after `NOT_SURE`; None in any other transfer."""
        if pending is None or pending != self.active_community_id:
            return None
        if pending not in self._unsure_choices:
            self._unsure_choices[pending] = choices_through_routing(self.snapshot, pending)
        return self._unsure_choices[pending]

    def offered(self) -> list[Destination]:
        """The handovers the active agent may request now, in their published order."""
        return destinations(self.snapshot, self.active_agent_id)

    def enabled(self, destination: Destination) -> bool:
        if self._agents[self.active_agent_id]["role"] != "routing":
            return True
        pending = self._pending_destination
        return enabled(destination, pending, self._choices(pending))

    async def settled(self) -> TestSlot:
        """Return the slot once any transition this policy is applying has finished."""
        async with self._lock:
            return self.slot

    def _source(
        self, agent_id: str | None = None, agent_epoch: int | None = None
    ) -> dict[str, Any]:
        if (agent_id is not None and agent_id != self.active_agent_id) or (
            agent_epoch is not None and agent_epoch != self.agent_epoch
        ):
            raise PermissionError("stale_agent_epoch")
        return self._agents[self.active_agent_id]

    async def _move(self, destination: str, community: str | None, work: WorkBudget) -> None:
        try:
            self.slot = await self.admission.transition(
                self.slot.session_id,
                self.slot.owner_epoch,
                source_agent_id=self.active_agent_id,
                source_agent_epoch=self.agent_epoch,
                target_agent_id=destination,
                target_community_id=community,
                work=work,
            )
        except AdmissionError as error:
            raise PermissionError(error.code) from None

    def record(
        self,
        destination_id: str,
        path: HandoverPath,
        *,
        community_id: str | None = None,
        reason: HandoverReason = "applied",
    ) -> Handover:
        """The Handover record of a request by the active agent, applied or refused. `NOT_SURE`
        names no community, so it isn't recorded as one."""
        if community_id == NOT_SURE:
            community_id = None
        source = self._agents[self.active_agent_id]
        destination = self._agents.get(destination_id, source)
        target = community_id if path == "routing" and community_id is not None else None
        if target is None:
            target = destination.get("communityId")
        return Handover.model_validate(
            {
                "sourceAgentId": source["agentId"],
                "sourceRole": source["role"],
                "destinationAgentId": destination["agentId"],
                "destinationRole": destination["role"],
                "targetCommunityId": target,
                "path": path,
                "outcome": "applied" if reason == "applied" else "refused",
                "reason": reason,
            }
        )

    async def handover(
        self,
        destination_id: str,
        path: HandoverPath,
        work: WorkBudget,
        *,
        community_id: str | None = None,
        source_agent_id: str | None = None,
        source_agent_epoch: int | None = None,
    ) -> Handover:
        """Apply one handover of the active agent (contracts/handover.md, applying a handover)."""
        async with self._lock:
            source = self._source(source_agent_id, source_agent_epoch)
            if source["role"] == "welcome":
                # Welcome never runs a request; the application moves it to Routing (R7).
                if (
                    path != "lifecycle"
                    or community_id is not None
                    or destination_id != self.visibility.lifecycle_target("routing")
                ):
                    raise PermissionError("handover_not_allowed")
                community, pending = None, None
            else:
                offered = next(
                    (
                        item
                        for item in self.offered()
                        if item.agent_id == destination_id and item.path == path
                    ),
                    None,
                )
                if offered is None or not self.enabled(offered):
                    raise PermissionError("handover_not_allowed")
                if offered.community_choices:
                    # Ordinary to Routing names its target; the position keeps its community.
                    community = pending = self.active_community_id
                    if not offered.not_sure or community_id != NOT_SURE:
                        if community_id not in offered.community_choices:
                            raise PermissionError("handover_not_allowed")
                        pending = community_id
                elif community_id is not None:
                    raise PermissionError("handover_not_allowed")
                elif offered.role == "goodbye":
                    community, pending = self.active_community_id, None
                else:
                    community, pending = offered.community_id, None
            record = self.record(destination_id, path, community_id=community_id)
            await self._move(destination_id, community, work)
            self._pending_destination = pending
            return record

    async def end_lifecycle(self, work: WorkBudget) -> Handover | None:
        """The application moves the conversation to Goodbye for a server-side end (R9).

        Like Welcome → Routing this is a quiet `lifecycle` move outside the agents' own
        handovers. None when Goodbye is already active.
        """
        async with self._lock:
            goodbye = self.visibility.lifecycle_target("goodbye")
            if self.active_agent_id == goodbye:
                return None
            record = self.record(goodbye, "lifecycle")
            await self._move(goodbye, self.active_community_id, work)
            self._pending_destination = None
            return record

    async def restore_position(
        self, agent_id: str, community_id: str | None, work: WorkBudget
    ) -> bool:
        """Resume a stored conversation at its agent if the pinned revision still allows it."""
        async with self._lock:
            agent = self._agents.get(agent_id)
            graph = self.snapshot.for_runtime()
            if agent is None or agent["enabled"] is not True:
                return False
            if agent["role"] == "ordinary" and community_id != agent.get("communityId"):
                return False
            if community_id is not None and not any(
                community["communityId"] == community_id and community["enabled"] is True
                for community in graph["communities"]
            ):
                return False
            if (agent_id, community_id) != (self.active_agent_id, self.active_community_id):
                await self._move(agent_id, community_id, work)
            return True

    async def capability(
        self,
        client: ConversationCapabilityClient,
        tool_id: str,
        action_id: str,
        inputs: dict[str, Any],
        work: WorkBudget,
        *,
        source_agent_id: str | None = None,
        source_agent_epoch: int | None = None,
    ) -> dict[str, Any]:
        observer = self.observer
        started = monotonic_ns() if observer else 0
        outcome: ToolOutcome = "error"
        try:
            async with self._lock:
                self._source(source_agent_id, source_agent_epoch)
                result = await client.execute(
                    snapshot=self.snapshot,
                    slot=self.slot,
                    tool_id=tool_id,
                    action_id=action_id,
                    inputs=inputs,
                    work=work,
                )
                outcome = "ok"
                return result
        except CapabilityTimeout, TimeoutError:
            outcome = "timeout"
            raise
        except PermissionError as error:
            if error.args[:1] == ("work_deadline_exceeded",):
                outcome = "timeout"
            elif error.args[:1] in (
                ("capability_not_allowed",),
                ("invalid_capability_input",),
                ("stale_agent_epoch",),
            ):
                outcome = "denied"
            raise
        except asyncio.CancelledError:
            if observer and observer.writer.utc_now() >= work.work_deadline_utc:
                outcome = "timeout"
            raise
        finally:
            # The gateway can reject arbitrary ids. Only a pinned grant names a recordable action.
            if observer and any(
                grant["toolId"] == tool_id and action_id in grant["permittedActionNames"]
                for agent in self._agents.values()
                for grant in agent["capabilityAssignments"]
            ):
                observer.tool(tool_id, action_id, started, outcome)


class SpeechSegments:
    """The one Live session of a voice test; it is settled only when the test ends (FR-013)."""

    def __init__(self, *, current: GptLiveSession) -> None:
        self._current = current
        self._adapter = current.adapter
        self._failed = False
        self._lost = False
        self._session_id, self._owner_epoch = current.intent.session_id, current.intent.owner_epoch

    @property
    def current(self) -> GptLiveSession:
        if self._failed:
            raise PermissionError("live_unavailable")
        return self._current

    @property
    def owned(self) -> GptLiveSession:
        """The session for cleanup, failed or not: its socket must be closed at the end."""
        return self._current

    @property
    def lost(self) -> bool:
        """GPT-Live itself failed (its connection, or it closed the session), not a fence."""
        return self._lost

    async def _fail(self) -> None:
        self._failed = True
        try:
            async with asyncio.timeout(1):
                await self._adapter.admission.mark_terminal(self._session_id, self._owner_epoch)
        except Exception:
            pass

    async def next_event(self) -> tuple[int, dict[str, Any]]:
        if self._failed:
            raise PermissionError("live_unavailable")
        try:
            event = await self._current.next_event()
        except PermissionError:
            self._lost = self._current.lost
            await self._fail()
            raise PermissionError("live_unavailable") from None
        if event["type"] == "session.closed":
            telemetry = self._adapter._telemetry
            if telemetry is not None:
                # The reason is one of the provider's fixed close reasons, checked on receipt.
                telemetry.diagnostic(
                    "test.live.failure",
                    mode="speech",
                    error="LiveClosed",
                    code="closed_" + event["reason"],
                )
            self._lost = True
            await self._fail()
            raise PermissionError("live_unavailable")
        return self._current.intent.generation, event
