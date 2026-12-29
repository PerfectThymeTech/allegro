"""Lets the speech model listen to one call at a time, and only while a conversation slot is free."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from caller_runtime.adapters.foundry_listen import FoundryListener
from caller_runtime.domain.judging import JudgeRefused, Verdict
from caller_runtime.domain.listening import check_heard, instructions, parse_listening
from caller_runtime.services.admission import TestAdmissionService
from caller_runtime.services.judging import require_free_slot


class ListenService:
    def __init__(
        self,
        *,
        admission: Callable[[], TestAdmissionService | None],
        model: FoundryListener,
    ) -> None:
        self._admission, self._model = admission, model
        self._running = asyncio.Lock()

    @asynccontextmanager
    async def place(self) -> AsyncIterator[None]:
        """Held from before the sound is read, so that only one is in memory."""
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            await require_free_slot(self._admission())
            yield

    async def listen(self, body: bytearray) -> tuple[Verdict, str]:
        """The verdict, and the model that gave it."""
        request, sound = parse_listening(body)
        answer = await self._model.answer(instructions(request), sound)
        return check_heard(request, answer), self._model.deployment
