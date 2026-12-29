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
from management_app.models.evaluation_runs import CallerEnding
from management_app.services.evaluation_talk import Talk, Talks
from management_app.services.voice_conversation import KeepPart, Listeners, VoiceCall

# Longer than a greeting takes until it is stored, even a slow one.
START_SECONDS: Final = 60
# How often a call of a run is checked, and how long a check takes at most.
CHECK_SECONDS: Final = 0.5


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
    permit = talks.permit(
        CALLER_ACTOR,
        "simulated_caller",
        talk.permit.revision,
        mode="speech",
        described=described,
    )
    async with voice.open(permit, text) as speaking, voice.open(talk.permit) as answering:
        talk.conversation, talk.opened_at = answering.session_id, clock()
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
        return await call.hold()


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
