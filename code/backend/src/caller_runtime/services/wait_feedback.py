"""Spoken remarks while a voice delegation waits for its answer (feature 008, R10, FR-024).

One `WaitFeedback` per open voice delegation. When no answer output has come 2.5 s after the
delegation, the runtime appends a remark cue as `session.commentary.append` with the delegation
id, and GPT-Live says it in the conversation's language. When GPT-Live says something itself
first, that remark comes 4 s after its words. Later ones follow after 5, 6, 7 and then 8 s without
a word of GPT-Live (feature 582). A remark waits while the caller speaks or GPT-Live speaks words
(a transcript delta in the last 0.5 s); output audio without a transcript never holds one back.
The wait ends at the first answer output, a failure, a cancellation, the work budget or the start
of a server-side end, and is reported once as `test.wait`. Only a remark that is really sent counts.
The open waits of a call share one rotation of the cues. Cues are application constants: no caller
or model text reaches them.
"""

import asyncio
import math
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final, Literal

from caller_runtime.observability import Telemetry

FIRST_REMARK_SECONDS: Final = 2.5
# The first remark after words that GPT-Live said itself.
AFTER_WORDS_SECONDS: Final = 4.0
# The pauses before the second, third and fourth remark, and before all later ones.
REMARK_PAUSES_SECONDS: Final = (5.0, 6.0, 7.0, 8.0)
# A transcript delta this recent means someone is speaking words.
SPEAKING_SECONDS: Final = 0.5
MAX_REMARKS: Final = 10
# How often the runner looks at the clock while nothing is due.
POLL_SECONDS: Final = 0.1
_SHAPE: Final = (
    " Say it in one short sentence, in the language of the conversation, worded differently "
    "from your earlier remarks, with no results and no promises."
)
REMARK_CUES: Final = tuple(
    cue + _SHAPE
    for cue in (
        "Let the caller know you are still working on their request.",
        "Tell the caller you are checking the details.",
        "Reassure the caller that their request is still in progress.",
        "Thank the caller for their patience while you look into it.",
        "Tell the caller you are still gathering the information.",
        "Let the caller know you are still on it.",
    )
)
EndReason = Literal["answer", "failed", "cancelled", "budget", "closing"]
END_REASONS: Final[tuple[EndReason, ...]] = ("answer", "failed", "cancelled", "budget", "closing")


@dataclass(frozen=True, slots=True)
class WaitReport:
    """How one wait ended, as `test.wait` reports it."""

    reason: EndReason
    remarks: int
    wait_seconds: float
    first_remark_seconds: float | None


class WaitFeedback:
    """The remark timetable of one voice delegation, on a monotonic clock in seconds."""

    def __init__(
        self,
        *,
        started: float,
        cues: deque[str] | None = None,
        telemetry: Telemetry | None = None,
        correlation_id: str | None = None,
    ) -> None:
        self.started = started
        # The next cue comes first; the waits of one call share this rotation.
        self.cues = deque(REMARK_CUES) if cues is None else cues
        self.remarks = 0
        self.report: WaitReport | None = None
        self._telemetry, self._correlation_id = telemetry, correlation_id
        # The last remark of any open wait and how many there were, and the last words of either
        # side.
        self._last: float | None = None
        self._heard = 0
        self._first_remark: float | None = None
        self._caller = self._words = -math.inf

    @property
    def ended(self) -> bool:
        return self.report is not None

    def other_remark(self, now: float) -> None:
        """A remark for another open wait was sent: it counts here too, for the pauses only."""
        if not self.ended:
            self._last = now
            self._heard += 1

    def caller(self, now: float) -> None:
        """The caller's words arrived (an input transcript delta)."""
        self._caller = max(self._caller, now)
        if self._words <= self.started:
            # A late transcript: words from before the delegation may be from before the request.
            self._words = -math.inf

    def words(self, now: float) -> None:
        """GPT-Live's words arrived (an output transcript delta)."""
        self._words = max(self._words, now)

    def ready_at(self) -> float | None:
        """When the next remark may be spoken, or None when no more come."""
        if self.ended or self.remarks >= MAX_REMARKS:
            return None
        if self._last is None:
            due = max(self.started + FIRST_REMARK_SECONDS, self._words + AFTER_WORDS_SECONDS)
        else:
            pause = REMARK_PAUSES_SECONDS[min(self._heard, len(REMARK_PAUSES_SECONDS)) - 1]
            due = max(self._last, self._words) + pause
        return max(due, self._caller + SPEAKING_SECONDS, self._words + SPEAKING_SECONDS)

    def due(self, now: float) -> bool:
        """Whether a remark may be spoken now; asking counts nothing."""
        ready = self.ready_at()
        return ready is not None and now >= ready

    def remark(self, now: float) -> str | None:
        """Count the remark that is sent now and return its cue, or None when none is due."""
        if not self.due(now):
            return None
        cue = self.cues[0]
        self.cues.rotate(-1)
        self.remarks += 1
        self._heard += 1
        self._last = now
        if self._first_remark is None:
            self._first_remark = now
        return cue

    def end(self, reason: EndReason, now: float) -> WaitReport | None:
        """End the wait once and report it; later calls return None."""
        if self.report is not None:
            return None
        first = None if self._first_remark is None else self._first_remark - self.started
        self.report = WaitReport(
            reason=reason,
            remarks=self.remarks,
            wait_seconds=round(max(0.0, now - self.started), 3),
            first_remark_seconds=None if first is None else round(max(0.0, first), 3),
        )
        if self._telemetry is not None:
            fields: dict[str, str | bool | float] = {"remarks": str(self.remarks)}
            if self.report.first_remark_seconds is not None:
                fields["first_remark_seconds"] = min(600.0, self.report.first_remark_seconds)
            self._telemetry.event(
                "test.wait",
                "failure" if reason in {"failed", "budget"} else "success",
                correlation_id=self._correlation_id,
                mode="speech",
                reason=reason,
                measurement="wait_seconds",
                value=min(600.0, self.report.wait_seconds),
                fields=fields,
            )
        return self.report

    async def run(
        self,
        clock: Callable[[], float],
        say: Callable[[str], Awaitable[None]],
        *,
        over: Callable[[], bool],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Offer remarks on the timetable until the wait ends; `over` ends it as `budget`.

        `say` calls `remark` when it sends the cue. A remark that fails before that is skipped:
        its pause passes, but it isn't counted.
        """
        while self.report is None:
            now = clock()
            if over():
                self.end("budget", now)
                return
            if self.due(now):
                try:
                    await say(self.cues[0])
                except Exception:
                    if self.due(clock()):
                        self.other_remark(clock())
                now = clock()
            ready = self.ready_at()
            # A remark that was withheld is still due: look again after the usual time.
            await sleep(
                POLL_SECONDS if ready is None or ready <= now else min(POLL_SECONDS, ready - now)
            )
