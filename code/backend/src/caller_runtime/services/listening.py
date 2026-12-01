"""Whether a voice caller is expected to respond, and the idle clock that follows it (R8).

The voice session is **busy** while a delegation is in flight, GPT-Live output arrived in the last
0.5 s (the waiting sound included), the browser has unplayed output, or a greeting or goodbye is
being produced. Otherwise it is **listening**. The idle clock restarts on caller speech, on each
change from busy to listening, and every 10 s while busy, so the authority's idle limit never
passes during a wait or an answer. The minimum idle limit is 30 s, so a 10 s renewal is always
ahead of it.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Final

OUTPUT_QUIET_SECONDS: Final = 0.5
RENEW_EVERY_SECONDS: Final = 10.0
STEP_SECONDS: Final = 0.25


class ListeningState:
    def __init__(
        self,
        *,
        renew: Callable[[], Awaitable[datetime | None]],
        idle_deadline: datetime,
        pending_bytes: Callable[[], int] = lambda: 0,
        working: Callable[[], bool] = lambda: False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`renew` restarts the idle clock and returns the new idle deadline, or None when the
        session no longer renews (closing). `working` tells whether a delegation is in flight."""
        self._renew, self._pending, self._working, self._clock = (
            renew,
            pending_bytes,
            working,
            clock,
        )
        self.idle_deadline = idle_deadline
        self._last_output: float | None = None
        self._producing = 0
        self._was_busy = False
        self._last_renewal = clock()
        self._stopped = False

    def output(self) -> None:
        """GPT-Live output (audio or transcript) arrived."""
        self._last_output = self._clock()

    def producing(self, active: bool) -> None:
        """A greeting or goodbye is being written or spoken."""
        self._producing = max(0, self._producing + (1 if active else -1))

    def stop(self) -> None:
        """No more renewals: the session is closing or ended."""
        self._stopped = True

    @property
    def busy(self) -> bool:
        now = self._clock()
        return (
            self._working()
            or self._producing > 0
            or self._pending() > 0
            or (self._last_output is not None and now - self._last_output < OUTPUT_QUIET_SECONDS)
        )

    @property
    def listening(self) -> bool:
        return not self.busy

    def renewed(self, deadline: datetime) -> None:
        """The idle clock was restarted elsewhere (caller speech)."""
        if deadline > self.idle_deadline:
            self.idle_deadline = deadline
        self._last_renewal = self._clock()

    async def _renew_now(self) -> None:
        self._last_renewal = self._clock()
        deadline = await self._renew()
        if deadline is None:
            self.stop()
        elif deadline > self.idle_deadline:
            self.idle_deadline = deadline

    async def step(self) -> None:
        """Renew on busy \u2192 listening, and every 10 s while busy."""
        if self._stopped:
            return
        busy = self.busy
        if self._was_busy and not busy:
            await self._renew_now()
        elif busy and self._clock() - self._last_renewal >= RENEW_EVERY_SECONDS:
            await self._renew_now()
        self._was_busy = busy

    async def run(self, stopped: asyncio.Event) -> None:
        """Step until the session stops; a closing session (`stop()`) keeps this task waiting, so
        its end is never taken for the end of the session."""
        while not stopped.is_set():
            await self.step()
            try:
                async with asyncio.timeout(STEP_SECONDS):
                    await stopped.wait()
            except TimeoutError:
                continue
