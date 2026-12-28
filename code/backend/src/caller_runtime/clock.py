"""One clock for test sessions that a small correction of the system clock can't turn back."""

import math
from collections.abc import Callable
from datetime import datetime


class SteadyClock:
    """The system time, held still after a backward step of at most `skew` seconds.

    After a larger step, or if the elapsed-time clock goes back, it gives out the changed system
    time for the callers' own checks to refuse, and calls `refused` once.
    """

    def __init__(
        self,
        utc_now: Callable[[], datetime],
        monotonic: Callable[[], float],
        skew: float,
        refused: Callable[[], None],
    ) -> None:
        self._utc_now, self._monotonic, self._skew = utc_now, monotonic, skew
        self._refused = refused
        self._last: tuple[datetime, float, datetime] | None = None

    def __call__(self) -> datetime:
        now, tick = self._utc_now(), self._monotonic()
        highest = now
        steady = math.isfinite(tick)
        if steady and self._last is not None:
            previous, prior, highest = self._last
            steady = (
                tick >= prior
                and abs((now - previous).total_seconds() - (tick - prior)) <= self._skew
                and (highest - now).total_seconds() <= self._skew
            )
        if not steady:
            self._last = (now, tick, now) if math.isfinite(tick) else None
            self._refused()
            return now
        highest = max(highest, now)
        self._last = now, tick, highest
        return highest
