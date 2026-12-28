"""Judge one test conversation, or write a simulated caller or its next message. People keep
their capacity: a model is asked only while a conversation slot is free, and at most two requests
run at a time."""

import asyncio
from collections.abc import Callable, Sequence

from caller_runtime.adapters.foundry_judge import FoundryJudge
from caller_runtime.adapters.text_history_repository import (
    StoredConversation,
    TextHistoryRepository,
)
from caller_runtime.domain.caller_turn import (
    CallerTurn,
    CallerTurnRequest,
    check_turn,
    turn_format,
    turn_input,
)
from caller_runtime.domain.judging import (
    JudgePermit,
    JudgeRefused,
    JudgeRequest,
    ModelJudgeRequest,
    Verdict,
    answer_format,
    apply_rule,
    check_answer,
    model_input,
    needs_trace,
)
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.domain.written_caller import (
    WrittenCaller,
    WrittenCallerRequest,
    check_written,
    written_format,
    written_input,
)
from caller_runtime.services.admission import TestAdmissionService

MAX_REQUESTS = 2
MAX_CONVERSATIONS = 5
READ_SECONDS = 3


class JudgeService:
    def __init__(
        self,
        *,
        history: Callable[[], TextHistoryRepository | None],
        admission: Callable[[], TestAdmissionService | None],
        model: FoundryJudge,
    ) -> None:
        self._history, self._admission, self._model = history, admission, model
        self._running = asyncio.Semaphore(MAX_REQUESTS)

    async def judge(self, permit: JudgePermit, request: JudgeRequest) -> tuple[Verdict, str | None]:
        """The verdict, and the model that gave it."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            entries = await self._entries(permit) if needs_trace(request) else ()
            if not isinstance(request, ModelJudgeRequest):
                return apply_rule(request, entries), None
            instructions, document = model_input(request, entries)
            await self._require_free_slot()
            answer = await self._model.answer(instructions, document, answer_format(request))
            return check_answer(request, answer), self._model.deployment

    async def caller_turn(
        self, permit: JudgePermit, request: CallerTurnRequest
    ) -> tuple[CallerTurn, str]:
        """The caller's next message, and the model that wrote it."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            # The conversation must exist for the technical caller in the permit.
            await self._entries(permit)
            await self._require_free_slot()
            answer = await self._model.answer(*turn_input(request), turn_format())
            return check_turn(answer), self._model.deployment

    async def written_caller(self, request: WrittenCallerRequest) -> WrittenCaller:
        """A caller who repeats the conversation of the request. No stored one is read."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            await self._require_free_slot()
            answer = await self._model.answer(*written_input(request), written_format())
            return check_written(answer)

    async def _entries(self, permit: JudgePermit) -> Sequence[HistoryEntry]:
        history = self._history()
        if history is None:
            raise JudgeRefused("upstream_unavailable")
        deadline = asyncio.get_running_loop().time() + READ_SECONDS
        try:
            stored = await history.load(permit.actor_key, permit.conversation_id, deadline=deadline)
        except PermissionError:
            raise JudgeRefused("upstream_unavailable") from None
        if not isinstance(stored, StoredConversation):
            raise JudgeRefused("trace_gone")
        return stored.conversation.entries

    async def _require_free_slot(self) -> None:
        admission = self._admission()
        if admission is None:
            raise JudgeRefused("upstream_unavailable")
        deadline = asyncio.get_running_loop().time() + READ_SECONDS
        try:
            snapshot = await admission.repository.read(deadline=deadline)
        except Exception:
            raise JudgeRefused("upstream_unavailable") from None
        if len(snapshot.authority.slots) >= MAX_CONVERSATIONS:
            raise JudgeRefused("capacity_unavailable")
