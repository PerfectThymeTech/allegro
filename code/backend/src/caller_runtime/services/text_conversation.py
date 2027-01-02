"""One text turn: admit a short session, continue the owner's stored conversation, store the result.

Each turn takes its own admission slot and releases it after verified cleanup, so a manager has
one in-flight turn. The conversation itself lives in the history store, keyed by the owner, so
follow-up turns can land on any backend instance. It is stored as version 2: every shared history
entry plus the agent position and a Routing transfer in progress. A conversation stored before
version 2 is closed: the request starts a new one, with the greeting (FR-025). Failure to read or
write the store stops the turn instead of answering without context.
"""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import Any, Protocol, TypeVar, cast
from uuid import uuid4

from pydantic import ValidationError

from caller_runtime.adapters.text_history_repository import (
    MAX_DOCUMENT_BYTES,
    ClosedConversation,
    HistoryScripts,
    StoredConversation,
    TextHistoryRepository,
    check_order,
)
from caller_runtime.api.connection import public_error, public_error_for
from caller_runtime.domain.conversation import StartPermit, WorkBudget, utc
from caller_runtime.domain.records import Failure
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.domain.text_history import TextConversation, new_conversation_id
from caller_runtime.observability import Telemetry, slot_failure
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.record_writer import Observer
from caller_runtime.services.turn_timing import TurnTiming

Emit = Callable[[dict[str, Any]], Awaitable[None]]
T = TypeVar("T")
STORE_BUDGET_SECONDS = 2
MAX_UNANSWERED = 1000


def turn_failure(error: BaseException) -> str:
    """The closed failure category of a text turn that ended with this error."""
    if isinstance(error, asyncio.CancelledError):
        # The client disconnected and the request was cancelled.
        return "browser"
    if isinstance(error, AdmissionError):
        return slot_failure(error.code)
    return slot_failure(error.args[0] if error.args else None)


class TextRuntime(Protocol):
    async def start(
        self, permit: StartPermit, *, emit: Emit, text_id: str | None = None
    ) -> ConversationExecutor: ...


@dataclass(frozen=True, slots=True)
class TurnResult:
    conversation_id: str
    completed: bool


@dataclass(slots=True)
class TurnRecording:
    observer: Observer | None = None
    disconnected: bool = False
    saving_goodbye: bool = False
    # When the request arrived, on the event loop's clock, and which events it asked for.
    received: float | None = None
    turn_timing: bool = False
    tool_status: bool = False
    timing: TurnTiming | None = None

    def disconnect(self) -> None:
        self.disconnected = True
        if self.timing:
            # A reply that completes later no longer reaches anyone.
            self.timing.finish()
        if self.observer:
            self.observer.disconnected(saving_goodbye=self.saving_goodbye)

    def time(self, timing: TurnTiming) -> None:
        self.timing = timing
        if self.disconnected:
            timing.finish()

    def attach(self, observer: Observer | None) -> None:
        self.observer = observer
        if self.disconnected:
            self.disconnect()

    def failed(self, error: BaseException) -> None:
        if (
            self.saving_goodbye
            and self.observer
            and (
                isinstance(error, asyncio.CancelledError)
                or (isinstance(error, PermissionError) and error.args == ("history_unavailable",))
            )
        ):
            # Only the primary can distinguish a rejected save from a lost acknowledgment.
            self.observer.uncertain_goodbye = True
            self.observer.end("goodbye")
            return
        self.saving_goodbye = False
        if self.disconnected or isinstance(error, asyncio.CancelledError):
            self.disconnect()
        elif self.observer:
            self.observer.waiting(cast(Failure, public_error_for(error).code))


class TextConversationService:
    def __init__(
        self,
        *,
        runtime: TextRuntime,
        history: Callable[[], TextHistoryRepository],
        history_scripts: Callable[[], HistoryScripts] | None = None,
        telemetry: Telemetry | Callable[[], Telemetry],
        utc_now: Callable[[], datetime],
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if any(port is None for port in (runtime, history, telemetry, utc_now)):
            raise ValueError("explicit_text_conversation_ports_required")
        self._runtime, self._history = runtime, history
        self._history_scripts = history_scripts
        self._telemetry, self._utc_now, self._monotonic = telemetry, utc_now, monotonic
        # The conversations whose last message no model answered, the oldest first.
        self._unanswered: dict[str, None] = {}

    async def _store(self, operation: Awaitable[T]) -> T:
        """Run one store call and record only its outcome and duration, never its content."""
        telemetry = self._telemetry() if callable(self._telemetry) else self._telemetry
        started = self._monotonic()
        try:
            result = await operation
        except BaseException:
            telemetry.event(
                "history.store",
                "failure",
                measurement="store_seconds",
                value=min(self._monotonic() - started, 2**31),
            )
            raise
        telemetry.event(
            "history.store",
            "success",
            measurement="store_seconds",
            value=min(self._monotonic() - started, 2**31),
        )
        return result

    def _second_miss(self, identifier: str) -> bool:
        """Count a message that no model answered; the second in a row ends the conversation."""
        if identifier in self._unanswered:
            del self._unanswered[identifier]
            telemetry = self._telemetry() if callable(self._telemetry) else self._telemetry
            telemetry.event("test.alert", "failure", mode="text", reason="service_unavailable")
            return True
        self._unanswered[identifier] = None
        if len(self._unanswered) > MAX_UNANSWERED:
            del self._unanswered[next(iter(self._unanswered))]
        return False

    @staticmethod
    def _deadline() -> float:
        return asyncio.get_running_loop().time() + STORE_BUDGET_SECONDS

    async def run(
        self,
        permit: StartPermit,
        *,
        text: str | None,
        conversation_id: str | None,
        emit: Emit,
        recording: TurnRecording | None = None,
    ) -> TurnResult:
        recording = recording or TurnRecording()
        owner = permit.actor_key
        stored: StoredConversation | None = None
        closed = False
        if text is None:
            # The open request starts a new conversation with the greeting and nothing else.
            if conversation_id is not None:
                raise PermissionError("invalid_control")
            return await self._open(permit, emit=emit, recording=recording)
        started = asyncio.get_running_loop().time()
        if conversation_id is not None:
            # Load before admission so an unknown or foreign id never takes a slot.
            loaded = await self._store(
                self._history().load(owner, conversation_id, deadline=self._deadline())
            )
            if loaded is None:
                raise PermissionError("conversation_not_found")
            if isinstance(loaded, ClosedConversation):
                # Stored before history version 2: a new conversation starts (FR-025).
                closed, conversation_id = True, None
            else:
                stored = loaded
        identifier = conversation_id or new_conversation_id()
        controller = await self._runtime.start(permit, emit=emit, text_id=identifier)
        controller.timing.asked = recording.turn_timing
        controller.tool_status = recording.tool_status
        controller.timing.text_received(
            started if recording.received is None else recording.received
        )
        recording.time(controller.timing)
        failure: str | None = None
        try:
            policy = controller.policy
            pinned = stored.conversation.policy_hash if stored else None
            if pinned and pinned != policy.slot.policy_hash:
                # A call goes on by text only with the version that it was held with.
                raise PermissionError("conversation_not_found")
            observer = policy.observe(
                getattr(self._runtime, "records", None), identifier, new=stored is None
            )
            summaries = getattr(self._runtime, "summaries", None)
            if observer and summaries:
                observer.summarize = partial(
                    summaries.ended, partial(self._words, owner, identifier)
                )
            if stored and observer:
                observer.late = stored.conversation.goodbye_order is not None
                observer.verified = False
                if self._history_scripts:
                    observer.verify_history = partial(
                        check_order, self._history_scripts, owner, identifier, stored.etag
                    )
            try:
                if stored is not None:
                    await self._resume(controller, stored.conversation)
            finally:
                if stored is not None and observer:
                    observer.restored(
                        policy.active_agent_id,
                        policy.active_community_id,
                        linked=stored.conversation.continued_from,
                    )
                recording.attach(observer)
            if closed:
                await emit({"type": "conversation", "conversationId": identifier})
                await controller.open_text(emit, started=started)
            await controller.submit_text("text-" + uuid4().hex, text)
            if not closed:
                await emit({"type": "conversation", "conversationId": identifier})
            completed = False

            async def watch(event: dict[str, Any]) -> None:
                nonlocal completed
                completed = completed or event.get("type") == "text.completed"
                if observer and event["type"] == "text.completed":
                    observer.replied()
                if event["type"] == "error":
                    if controller.unanswered and self._second_miss(identifier):
                        event = {"type": "ended", "code": "service_unavailable"}
                        if observer:
                            observer.end("service_unavailable")
                    elif observer:
                        observer.waiting(cast(Failure, public_error(str(event.get("code"))).code))
                await emit(event)

            while await controller.process_next(emit=watch):
                pass
            if completed:
                self._unanswered.pop(identifier, None)
                # A failed or cut-short turn writes nothing, so history never holds a half turn.
                await self._save(
                    controller, owner, identifier, stored, emit=emit, recording=recording
                )
                if observer and stored:
                    observer.history_saved()
            if observer:
                if completed and policy.at_goodbye:
                    observer.end("goodbye")
                else:
                    observer.waiting(None if completed else "internal_error")
            return TurnResult(identifier, completed)
        except BaseException as error:
            recording.failed(error)
            failure = turn_failure(error)
            raise
        finally:
            # Cleanup must finish even if the client disconnects and cancels this request. The
            # close fences first, so a failed turn's slot is released within 10 s (R7).
            await asyncio.shield(controller.close(failure=failure))

    async def _words(self, owner: str, identifier: str) -> Sequence[HistoryEntry]:
        loaded = await self._history().load(owner, identifier, deadline=self._deadline())
        return loaded.conversation.entries if isinstance(loaded, StoredConversation) else ()

    async def _open(
        self, permit: StartPermit, *, emit: Emit, recording: TurnRecording
    ) -> TurnResult:
        started = asyncio.get_running_loop().time()
        identifier = new_conversation_id()
        controller = await self._runtime.start(permit, emit=emit, text_id=identifier)
        failure: str | None = None
        try:
            recording.attach(
                controller.policy.observe(
                    getattr(self._runtime, "records", None), identifier, new=True
                )
            )

            async def watch(event: dict[str, Any]) -> None:
                if recording.observer and event["type"] == "text.completed":
                    recording.observer.replied()
                await emit(event)

            await emit({"type": "conversation", "conversationId": identifier})
            await controller.open_text(watch, started=started)
            await self._save(controller, permit.actor_key, identifier, None)
            if recording.observer:
                recording.observer.waiting()
            return TurnResult(identifier, True)
        except BaseException as error:
            recording.failed(error)
            failure = turn_failure(error)
            raise
        finally:
            await asyncio.shield(controller.close(failure=failure))

    async def _resume(
        self, controller: ConversationExecutor, conversation: TextConversation
    ) -> bool:
        """Restore the stored entries, agent and Routing transfer. A position the pinned revision
        no longer allows starts over at Welcome with all entries kept; Welcome then hands over
        to Routing without a new greeting."""
        slot = controller.policy.slot
        now = utc(self._utc_now())
        work = WorkBudget(
            now,
            min(
                now + timedelta(seconds=10),
                slot.auth_expires_at,
                slot.expires_at,
                slot.idle_expires_at,
            ),
        )
        controller.restore_history(conversation.entries)
        if not await controller.policy.restore_position(
            conversation.active_agent_id, conversation.active_community_id, work
        ):
            return False
        controller.policy.restore_pending(conversation.pending_destination)
        return True

    async def _save(
        self,
        controller: ConversationExecutor,
        owner: str,
        identifier: str,
        stored: StoredConversation | None,
        *,
        emit: Emit | None = None,
        recording: TurnRecording | None = None,
    ) -> None:
        conversation = self._document(controller, owner, identifier, stored)
        if self._size(conversation) > MAX_DOCUMENT_BYTES:
            if emit is None:
                raise PermissionError("conversation_context_limit")
            # Condensing runs first; if the document is still too large, the conversation ends.
            await controller.condense(emit)
            conversation = self._document(controller, owner, identifier, stored)
            if self._size(conversation) > MAX_DOCUMENT_BYTES:
                raise PermissionError("conversation_context_limit")
        # Only a completed, connected reply can begin a goodbye commit. Once the save
        # starts, its outcome decides both the marker and the record, not stream cleanup.
        order = controller.policy.slot.text_order
        if (
            recording
            and not recording.disconnected
            and controller.policy.at_goodbye
            and order is not None
            and conversation.goodbye_order is None
            and (recording.observer is None or not recording.observer.closed)
        ):
            recording.saving_goodbye = True
            if recording.observer and self._history_scripts:
                recording.observer.confirm_goodbye = partial(
                    check_order,
                    self._history_scripts,
                    owner,
                    identifier,
                    stored.etag if stored else "",
                )
            conversation = conversation.model_copy(update={"goodbye_order": order.nonce})
        if stored is None:
            await self._store(self._history().create(conversation, deadline=self._deadline()))
        else:
            await self._store(
                self._history().replace(stored, conversation, deadline=self._deadline())
            )

    @staticmethod
    def _size(conversation: TextConversation) -> int:
        return len(
            json.dumps(
                conversation.model_dump(
                    mode="json", by_alias=True, exclude={"saved_order", "goodbye_order"}
                ),
                ensure_ascii=False,
            ).encode("utf-8")
        )

    def _document(
        self,
        controller: ConversationExecutor,
        owner: str,
        identifier: str,
        stored: StoredConversation | None,
    ) -> TextConversation:
        now = utc(self._utc_now())
        policy = controller.policy
        order = policy.slot.text_order
        goodbye = stored.conversation.goodbye_order if stored else None
        saved = stored.conversation.saved_order if stored else None
        if order is not None:
            saved = order.nonce
        try:
            return TextConversation(
                id=identifier,
                ownerKey=owner,
                historyVersion=2,
                savedOrder=saved,
                goodbyeOrder=goodbye,
                entries=list(controller.history.entries),
                activeAgentId=policy.active_agent_id,
                activeCommunityId=policy.active_community_id,
                pendingDestination=policy.pending_destination,
                createdAt=stored.conversation.created_at if stored is not None else now,
                updatedAt=now,
                continuedFrom=stored.conversation.continued_from if stored else None,
                policyHash=stored.conversation.policy_hash if stored else None,
            )
        except ValidationError:
            # The model bounds the context, so overflow surfaces here, never as silent trimming.
            raise PermissionError("conversation_context_limit") from None
