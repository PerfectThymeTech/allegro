"""Speak the text of one test case. People keep their capacity: the model is asked only while a
conversation slot is free, and one request runs at a time."""

import asyncio
from collections.abc import Callable

from caller_runtime.adapters.foundry_speech import FoundrySpeech
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.domain.speech import SpeechRefused, SpeechRequest, difference, model_input
from caller_runtime.services.admission import TestAdmissionService
from caller_runtime.services.judging import require_free_slot


class SpeechService:
    def __init__(
        self, *, admission: Callable[[], TestAdmissionService | None], model: FoundrySpeech
    ) -> None:
        self._admission, self._model = admission, model
        self._running = asyncio.Lock()

    async def speak(self, request: SpeechRequest) -> bytes:
        if self._running.locked():
            raise JudgeRefused("capacity_unavailable")
        async with self._running:
            await require_free_slot(self._admission())
            sound, spoken = await self._model.speak(*model_input(request), request.voice)
        kind = difference(request.text, spoken)
        if kind is not None:
            raise SpeechRefused(kind)
        return sound
