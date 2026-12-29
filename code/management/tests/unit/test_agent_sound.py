"""The agent's side of a call, kept in memory for a judge that listens."""

import asyncio
import math
import struct

import pytest

from management_app.services import agent_sound
from management_app.services.agent_sound import WAIT_SECONDS, AgentSound, Sounds
from tests.integration.test_evaluation_runs import play
from tests.voice_double import LOUD, QUIET


def tone(hertz, seconds=1):
    """The 20 ms steps of a tone as a call has them."""
    samples = [
        round(10_000 * math.sin(2 * math.pi * hertz * at / 24_000))
        for at in range(24_000 * seconds)
    ]
    pcm = struct.pack(f"<{len(samples)}h", *samples)
    return [pcm[start : start + 960] for start in range(0, len(pcm), 960)]


def kept(steps, voice=LOUD):
    sound = AgentSound()
    for answer in steps:
        sound.step(voice, answer)
    return sound


def strength(pcm, hertz):
    """How strong a tone is in sound with 16,000 samples a second."""
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)[1000:]
    turns = [2 * math.pi * hertz * at / 16_000 for at in range(len(samples))]
    wave = [
        math.sumprod(samples, [part(turn) for turn in turns]) / len(samples)
        for part in (math.sin, math.cos)
    ]
    return 2 * math.hypot(*wave)


def test_a_tone_keeps_its_length_pitch_and_strength_and_the_caller_is_left_out():
    sound = kept(tone(1000))
    assert len(sound.pcm) == 2 * 16_000 and sound.unheard is None
    assert strength(sound.pcm, 1000) == pytest.approx(10_000, rel=0.02)
    # The new rate can't hold this tone, which would come back at 5,000 Hz.
    assert strength(kept(tone(11_000)).pcm, 5_000) < 100
    silent = kept([QUIET] * 50)
    assert silent.unheard == "agent_silent" and max(silent.pcm[1::2]) == 0


def test_silence_skips_the_filter_and_what_is_said_around_it_stays_the_same(monkeypatch):
    said = tone(1000)[:5]
    alone, sound = kept(said).pcm, kept([QUIET, *said, QUIET, QUIET])
    step = agent_sound.STEP
    assert sound.pcm[:step] == bytes(step) and sound.pcm[-step:] == bytes(step)
    # The filter still sees the end of the tone in the step after it, and the silence before it.
    assert any(sound.pcm[-2 * step : -step])
    assert sound.pcm[step + 48 : 6 * step] == alone[48:]
    monkeypatch.setattr(agent_sound, "AT", None)
    assert kept([QUIET] * 2).pcm == bytes(2 * step)


def test_a_call_over_the_limit_keeps_nothing(monkeypatch):
    monkeypatch.setattr(agent_sound, "LIMIT", 50 * agent_sound.STEP)
    sound = kept([LOUD] * 50)
    assert len(sound.pcm) == agent_sound.LIMIT and sound.unheard is None
    sound.step(LOUD, LOUD)
    sound.step(LOUD, LOUD)
    assert sound.unheard == "call_too_long" and not sound.pcm


def test_three_sounds_wait_for_ten_minutes_and_one_that_is_used_a_little_longer():
    async def scenario():
        sounds, spoken = Sounds(), kept([LOUD]).pcm

        def found():
            seen = []
            for position in range(5):
                with sounds.used((1, position)) as sound:
                    seen.append(sound)
            return seen

        for position in range(4):
            sounds.keep((1, position), kept([LOUD]))
        sounds.keep((1, 4), kept([QUIET]))
        assert found() == [spoken] * 3 + [None, "agent_silent"]
        sounds.drop((1, 0))
        with sounds.used((1, 1)) as sound:
            await asyncio.sleep(WAIT_SECONDS + 1)
            assert sound == spoken
            sounds.keep((1, 5), kept([LOUD]))
            sounds.keep((1, 6), kept([LOUD]))
            sounds.keep((1, 7), kept([LOUD]))
        assert found() == [None] * 5
        with sounds.used((1, 6)) as sound, sounds.used((1, 7)) as fourth:
            assert sound == spoken and fourth is None

    play(scenario)
