"""Graceful server-side end of a voice session: the Goodbye agent says goodbye, then it ends (R9).

When the idle limit is reached while the caller is expected to respond (`inactivity`), 25 s before
the session's time limit (`time_limit`), or for another server reason (`other`: 25 s before the
manager's sign-in expires, or the conversation reaching its size limit), the runtime does not cut
the call. It moves the slot to `closing`, stops forwarding caller audio, drops a request still in
progress (`time_limit`, `other`), has the published Goodbye agent write a goodbye of at most two
sentences within 5 s (or uses a fixed guidance), lets GPT-Live speak it and waits until the
browser has played it. Then the session closes normally and the browser gets `ended` with
`inactivity`, `time_limit` or `ended_by_server`. If the text models don't answer (feature 740),
GPT-Live says a fixed sentence and the browser gets `service_unavailable`. A broken connection or
a restart skips all of this (FR-023).
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final, Literal

from caller_runtime.domain.conversation import (
    ClosingReason,
    TestSlot,
    WorkBudget,
    utc,
)
from caller_runtime.observability import Telemetry
from caller_runtime.services.speech_parts import split_reply

if TYPE_CHECKING:
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services.conversation import ConversationExecutor

FALLBACK_GOODBYE: Final = (
    "End the call now: thank the caller and say goodbye in one short sentence, in the language "
    "of the conversation."
)
# The fallback when a request was cancelled: the caller still learns it was not finished (R9).
FALLBACK_CANCELLED_GOODBYE: Final = (
    "End the call now: tell the caller that their last request could not be finished in this "
    "call, thank them and say goodbye in at most two short sentences, in the language of the "
    "conversation."
)
# No text model answers, so none can write the goodbye (feature 740).
NO_MODEL_GOODBYE: Final = (
    "End the call now. Say only this, in the language of the conversation: I'm sorry, I can't "
    "help right now. Please try again later."
)
# The time-limit and sign-in goodbyes start this long before their deadline.
END_LEAD: Final = timedelta(seconds=25)
# The idle goodbye starts this long before the idle limit: the admission gates refuse up to the
# clock skew (at most 1 s) early, and its closing write must land first (int, 2026-12-07).
INACTIVITY_LEAD: Final = timedelta(seconds=3)
GOODBYE_WRITE_SECONDS: Final = 5.0
# The authority watcher ends a closing session up to the clock skew (at most 1 s) before
# `closeBy`; the goodbye wait stops earlier, so the end stays an `ended` and not an error.
CLOSE_BY_MARGIN_SECONDS: Final = 1.5
# Delivered: output seen, then the browser's playback drained for this long.
DELIVERED_QUIET_SECONDS: Final = 0.5
ENDED_CODES: Final[dict[str, str]] = {
    "inactivity": "inactivity",
    "time_limit": "time_limit",
    "other": "ended_by_server",
}
GoodbyeOutcome = Literal["delivered", "fallback", "not_delivered"]


def due(
    slot: TestSlot, now: datetime, *, listening: bool, idle_deadline: datetime
) -> ClosingReason | None:
    """The reason the service ends this voice test now, or None.

    `idle_deadline` is the newest idle limit the session knows (renewals update it at once).
    """
    now = utc(now)
    if now >= slot.expires_at - END_LEAD:
        return "time_limit"
    if now >= slot.auth_expires_at - END_LEAD:
        return "other"
    if listening and now >= max(idle_deadline, slot.idle_expires_at) - INACTIVITY_LEAD:
        return "inactivity"
    return None


class Delivery:
    """Whether the goodbye was heard: output after it began, then playback drained 0.5 s."""

    def __init__(
        self,
        pending_bytes: Callable[[], int],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._pending, self._clock = pending_bytes, clock
        self._armed = False
        self.seen = False
        self._last_output = 0.0

    def arm(self) -> None:
        self._armed, self.seen = True, False

    def output(self) -> None:
        if self._armed:
            self.seen = True
            self._last_output = self._clock()

    async def wait(self, deadline: float) -> bool:
        """Until delivered or the monotonic `deadline`."""
        drained_since: float | None = None
        while True:
            now = self._clock()
            if self.seen and self._pending() == 0:
                drained_since = now if drained_since is None else drained_since
                if (
                    now - drained_since >= DELIVERED_QUIET_SECONDS
                    and now - self._last_output >= DELIVERED_QUIET_SECONDS
                ):
                    return True
            else:
                drained_since = None
            if now >= deadline:
                return False
            await asyncio.sleep(min(0.05, max(0.0, deadline - now)))


@dataclass(slots=True)
class EndRecord:
    """One server-side end of a voice session, reported in `test.session.end` and `ended`."""

    reason: ClosingReason
    started_at: datetime
    close_by: datetime
    goodbye: GoodbyeOutcome
    cancelled_wait: bool
    seconds: float
    no_model: bool = False

    @property
    def code(self) -> str:
        return "service_unavailable" if self.no_model else ENDED_CODES[self.reason]


async def end_session(
    *,
    session: ConversationExecutor,
    segment: GptLiveSession,
    reason: ClosingReason,
    delivery: Delivery,
    utc_now: Callable[[], datetime],
    stop_caller_audio: Callable[[], None],
    telemetry: Telemetry | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> EndRecord:
    """Steps 1-9 of research R9; raises when the slot cannot move to `closing`."""
    started = clock()
    admission, slot = session.policy.admission, session.policy.slot
    closed = await admission.begin_closing(slot.session_id, slot.owner_epoch, reason=reason)
    closing = closed.closing
    assert closing is not None
    # An open wait's remarks stop before the goodbye (R10).
    session.end_waits("closing")
    deadline = started + max(
        0.0,
        (closing.close_by - utc(utc_now())).total_seconds() - CLOSE_BY_MARGIN_SECONDS,
    )
    stop_caller_audio()
    if session.listening is not None:
        session.listening.stop()
        session.listening.producing(True)
    cancelled = session.begin_closing()
    if observer := session.policy.observer:
        if cancelled:
            # A queued request can be discarded before the worker clears the prior answer.
            observer.facts(working=True, last_answer=False)
        else:
            observer.facts(working=False)
    text: str | None = None
    try:
        written = utc(utc_now())
        work = WorkBudget(
            written,
            min(written + timedelta(seconds=GOODBYE_WRITE_SECONDS), closing.close_by),
        )
        if not session.no_model:
            async with asyncio.timeout(GOODBYE_WRITE_SECONDS) as limit:
                text = await session.goodbye_text(
                    reason, work, cancelled_request=cancelled, limit=limit
                )
    except Exception:
        text = None
    finally:
        admission.goodbye_done(slot.session_id)
    parts = [part for part in split_reply(text) if part.strip()] if text else []
    fallback = FALLBACK_CANCELLED_GOODBYE if cancelled else FALLBACK_GOODBYE
    delivery.arm()
    try:
        for part in parts or [NO_MODEL_GOODBYE if session.no_model else fallback]:
            await segment.append_context(None, part)
        heard = await delivery.wait(deadline)
    except Exception:
        heard = False
    record = EndRecord(
        reason=reason,
        started_at=closing.started_at,
        close_by=closing.close_by,
        goodbye=("delivered" if parts else "fallback") if heard else "not_delivered",
        cancelled_wait=cancelled,
        seconds=max(0.0, clock() - started),
        no_model=session.no_model,
    )
    if telemetry is not None:
        telemetry.event(
            "test.session.end",
            "success" if heard else "failure",
            mode="speech",
            reason=reason,
            measurement="goodbye_seconds",
            value=min(record.seconds, 600),
            fields={"goodbye": record.goodbye, "cancelled_wait": cancelled},
        )
    return record
