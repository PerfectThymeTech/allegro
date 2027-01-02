"""The agent's side of the calls that a judge listens to. It is only ever in memory.

A sound waits for its judge for a limited time and is never written, logged or shown.
"""

import asyncio
import math
import struct
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final, Literal

from management_app.adapters.caller_voice_client import AUDIBLE_PEAK, audible, samples_of
from management_app.models.evaluation_runs import CALLS_AT_ONCE
from management_app.services.voice_conversation import Listeners

# The model hears 16,000 samples a second. A call has 24,000.
STEP: Final = 640
LIMIT: Final = 10 * 60 * 50 * STEP
WAIT_SECONDS: Final = 10 * 60
WAITING_CALLS: Final = 3 * CALLS_AT_ONCE

Key = tuple[int, int]
Unheard = Literal["call_too_long", "agent_silent"]
TAPS: Final = 24
# Tones above this can't be kept at the lower rate and would come back as others.
CUTOFF: Final = 7_200 / 24_000


def _filter(center: float) -> list[float]:
    weights = []
    for tap in range(TAPS):
        at = tap - center
        wave = 1.0 if at == 0 else math.sin(2 * math.pi * CUTOFF * at) / (2 * math.pi * CUTOFF * at)
        weights.append(wave * (0.5 + 0.5 * math.cos(2 * math.pi * at / (TAPS + 1))))
    return [weight / sum(weights) for weight in weights]


# Two new samples come from three old ones: one at the first, and one halfway between the others.
AT, BETWEEN = _filter(11), _filter(11.5)


class AgentSound(Listeners):
    """Keeps what the agent says in one call, with its pauses, up to the limit."""

    def __init__(self) -> None:
        super().__init__()
        self.pcm = bytearray()
        self.unheard: Unheard | None = "agent_silent"
        self._before = [0.0] * (TAPS - 1)

    def step(self, voice: bytes, answer: bytes) -> None:
        super().step(voice, answer)
        if self.unheard == "call_too_long":
            return
        if len(self.pcm) + STEP > LIMIT:
            self.pcm, self.unheard = bytearray(), "call_too_long"
            return
        if self.unheard and audible(answer):
            self.unheard = None
        samples = self._before + [float(sample) for sample in samples_of(answer)]
        self._before = samples[1 - TAPS :]
        if max(map(abs, samples)) < AUDIBLE_PEAK:
            self.pcm += bytes(STEP)
            return
        found = []
        for start in range(0, len(samples) - TAPS, 3):
            for weights, first in ((AT, start), (BETWEEN, start + 1)):
                value = round(math.sumprod(weights, samples[first : first + TAPS]))
                found.append(max(-32_768, min(32_767, value)))
        self.pcm += struct.pack(f"<{len(found)}h", *found)

    def taken(self) -> bytearray:
        """What was kept so far. The error of a call can still refer to this object afterwards."""
        pcm, self.pcm = self.pcm, bytearray()
        return pcm


class _Waiting:
    def __init__(self, sound: bytearray | Unheard, timer: asyncio.TimerHandle) -> None:
        self.sound, self.timer = sound, timer
        self.used = self.late = False


class Sounds:
    """The sounds that wait for a judge, by run and position. `WAITING_CALLS` limits them."""

    def __init__(self) -> None:
        self._waiting: dict[Key, _Waiting] = {}

    def keep(self, key: Key, heard: AgentSound) -> None:
        """Without a free place it isn't kept, so the memory has a fixed limit."""
        pcm = heard.taken()
        full = sum(isinstance(kept.sound, bytearray) for kept in self._waiting.values())
        if heard.unheard is None and full >= WAITING_CALLS:
            return
        timer = asyncio.get_running_loop().call_later(WAIT_SECONDS, self._expire, key)
        self._waiting[key] = _Waiting(heard.unheard or pcm, timer)

    @contextmanager
    def used(self, key: Key) -> Iterator[bytearray | Unheard | None]:
        """The sound of a call, why there is nothing to hear, or None when it is gone.

        A sound that is used when its time ends stays until the end of the block.
        """
        kept = self._waiting.get(key)
        if kept is None:
            yield None
            return
        kept.used = True
        try:
            yield kept.sound
        finally:
            kept.used = False
            if kept.late:
                self.drop(key)

    def _expire(self, key: Key) -> None:
        if self._waiting[key].used:
            self._waiting[key].late = True
        else:
            self.drop(key)

    def drop(self, key: Key) -> None:
        if kept := self._waiting.pop(key, None):
            kept.timer.cancel()
