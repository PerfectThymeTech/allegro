"""Make one call of a simulated caller, for a try and for a run."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Set
from contextlib import suppress
from datetime import datetime
from typing import Any, Final

from management_app.adapters.caller_voice_client import (
    CALLER_ACTOR,
    CallerVoiceClient,
    caller_text,
)
from management_app.models.evaluation import Caller
from management_app.models.evaluation_runs import MAX_ANSWERS, AnswerTime, CallerEnding
from management_app.models.recording import RECORDING
from management_app.models.test_session import StartPermit
from management_app.services.evaluation_talk import Talk, Talks
from management_app.services.voice_conversation import KeepPart, Listeners, VoiceCall

# Longer than a greeting takes until it is stored, even a slow one.
START_SECONDS: Final = 60
# How often a call of a run is checked, and how long a check takes at most.
CHECK_SECONDS: Final = 0.5


def _recording(said: Any, permit: StartPermit) -> str | None:
    """The ID of the recording that the permit asked for. Anything else means that there is none."""
    asked, found = permit.recording, said.get("id") if isinstance(said, dict) else None
    if asked is None or not isinstance(found, str) or said.get("active") is not True:
        return None
    known = RECORDING.fullmatch(found) and found.startswith(f"r_{asked.run_id}_")
    return found if known else None


def _timed(call: VoiceCall) -> dict[str, Any]:
    """The fields of the ended conversation that hold the times to its answers."""
    answers = [
        AnswerTime(
            turn=turn,
            answer_ms=timing.total_ms,
            first_sound_ms=timing.first_sound_ms,
            handover=any(handover.result == "applied" for handover in timing.handovers),
            estimated=timing.estimated,
        )
        for turn, timing in call.times[:MAX_ANSWERS]
        if timing.total_ms is not None
    ]
    return {"answers": answers, "untimed": call.untimed}


async def hold_call(
    caller: Caller,
    talk: Talk,
    talks: Talks,
    voice: CallerVoiceClient,
    *,
    clock: Callable[[], datetime],
    keep: KeepPart,
    go_on: Callable[[], Awaitable[None]],
    watch: Callable[[], Awaitable[None]],
    closing: Set[str],
    listeners: Listeners,
) -> CallerEnding:
    """Hold a spoken conversation: the caller's side first, so a refusal greets nobody."""
    await go_on()
    text, described = caller_text(caller)
    # Both sides name the language, so that the caller gets another voice than the one that answers.
    language = caller.persona.language
    named = {} if language is None else {"language": language}
    talk.permit = talk.permit.model_copy(update=named)
    permit = talks.permit(
        CALLER_ACTOR,
        "simulated_caller",
        talk.permit.revision,
        mode="speech",
        described=described,
    ).model_copy(update=named)
    async with voice.open(permit, text) as speaking, voice.open(talk.permit) as answering:
        talk.conversation, talk.opened_at = answering.session_id, clock()
        talk.recording = _recording(answering.recording, talk.permit)
        talk.deadline = asyncio.get_running_loop().time() + talk.time.total_seconds()
        call = VoiceCall(
            caller,
            talk,
            speaking,
            answering,
            clock=clock,
            keep=keep,
            go_on=go_on,
            watch=watch,
            closing=closing,
            listeners=listeners,
        )
        try:
            return await call.hold()
        finally:
            talk.timed = _timed(call)


async def checked[Result](
    work: Coroutine[Any, Any, Result], check: Callable[[], Awaitable[None]]
) -> Result:
    """Do the work until it ends or the check raises. A check that takes too long is repeated."""

    async def checks() -> None:
        while True:
            await asyncio.sleep(CHECK_SECONDS)
            with suppress(TimeoutError):
                async with asyncio.timeout(CHECK_SECONDS):
                    await check()

    working, checking = asyncio.create_task(work), asyncio.create_task(checks())
    try:
        await asyncio.wait({working, checking}, return_when=asyncio.FIRST_COMPLETED)
        if not working.done():
            await checking
        return await working
    finally:
        working.cancel()
        checking.cancel()
        await asyncio.gather(working, checking, return_exceptions=True)
