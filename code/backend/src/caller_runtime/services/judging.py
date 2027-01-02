"""Judge one test conversation, write a simulated caller or its next message, review a prompt, or
summarize a finished conversation. People keep their capacity: a model is asked only while a
conversation slot is free, and at most two requests run at a time."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence

from caller_runtime.adapters.foundry_judge import ANSWER_SECONDS, FoundryJudge, Tokens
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
from caller_runtime.domain.prompt_review import (
    PromptReview,
    PromptReviewRequest,
    check_review,
    review_question,
)
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.domain.summary import summary_format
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
# How long a busy or unreachable model gets before the caller's model is asked again, and how often
# a summary looks for a free place.
BUSY_SECONDS = 1.0


async def require_free_slot(admission: TestAdmissionService | None) -> None:
    if admission is None:
        raise JudgeRefused("upstream_unavailable")
    deadline = asyncio.get_running_loop().time() + READ_SECONDS
    try:
        snapshot = await admission.repository.read(deadline=deadline)
    except Exception:
        raise JudgeRefused("upstream_unavailable") from None
    if len(snapshot.authority.slots) >= MAX_CONVERSATIONS:
        raise JudgeRefused("capacity_unavailable")


async def asked_twice[Answer](
    ask: Callable[[], Awaitable[str]], check: Callable[[str], Answer], *, when_busy: bool = False
) -> Answer:
    """The checked answer of a caller's model, which is asked once more if it can't be used.

    `when_busy` also asks a busy or unreachable model again, after `BUSY_SECONDS`. Both requests
    together have the time of one answer.
    """
    try:
        async with asyncio.timeout(ANSWER_SECONDS):
            try:
                return check(await ask())
            except JudgeRefused as refused:
                busy = refused.code in ("capacity_unavailable", "upstream_unavailable")
                if refused.code != "unusable_answer" and not (when_busy and busy):
                    raise
            if busy:
                await asyncio.sleep(BUSY_SECONDS)
            return check(await ask())
    except TimeoutError:
        raise JudgeRefused("unusable_answer") from None


class JudgeService:
    def __init__(
        self,
        *,
        history: Callable[[], TextHistoryRepository | None],
        admission: Callable[[], TestAdmissionService | None],
        model: FoundryJudge,
        summary_model: FoundryJudge | None = None,
    ) -> None:
        self._history, self._admission, self._model = history, admission, model
        self._summary_model = summary_model or model
        self._running = asyncio.Semaphore(MAX_REQUESTS)
        self._summarizing = asyncio.Lock()

    async def judge(self, permit: JudgePermit, request: JudgeRequest) -> tuple[Verdict, str | None]:
        """The verdict, and the model that gave it."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            entries = await self._entries(permit) if needs_trace(request) else ()
            if not isinstance(request, ModelJudgeRequest):
                return apply_rule(request, entries), None
            instructions, document = model_input(request, entries)
            await require_free_slot(self._admission())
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
            question = turn_input(request)

            async def ask() -> str:
                await require_free_slot(self._admission())
                return await self._model.answer(*question, turn_format())

            return await asked_twice(ask, check_turn), self._model.deployment

    async def written_caller(self, request: WrittenCallerRequest) -> WrittenCaller:
        """A caller who repeats the conversation of the request. No stored one is read."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            await require_free_slot(self._admission())
            answer = await self._model.answer(*written_input(request), written_format())
            return check_written(answer)

    async def summary(self, question: tuple[str, str]) -> tuple[str, Tokens]:
        """The model's answer for one finished conversation, asked once. Unlike a judge, a summary
        waits for a free place, until its caller stops it."""
        async with self._summarizing:
            while True:
                if await self._has_place():
                    async with self._running:
                        return await self._summary_model.counted_answer(*question, summary_format())
                await asyncio.sleep(BUSY_SECONDS)

    async def _has_place(self) -> bool:
        if self._running.locked():
            return False
        try:
            await require_free_slot(self._admission())
        except JudgeRefused:
            return False
        # A judge may have taken the last place during the read.
        return not self._running.locked()

    async def prompt_review(self, request: PromptReviewRequest) -> PromptReview:
        """What to improve in the prompt of the request. The model is asked exactly once."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            await require_free_slot(self._admission())
            return check_review(request, await self._model.answer(*review_question(request)))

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
