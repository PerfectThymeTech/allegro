"""The background sounds of simulated voice callers. Change how loud they are here.

`code/tools/scripts/create_background_sounds.py` makes the files.
"""

import math
import struct
import wave
from array import array
from pathlib import Path
from statistics import fmean
from typing import Final

from management_app.adapters.caller_voice_client import STEP_BYTES

FOLDER: Final = Path(__file__).resolve().parents[1] / "background_sounds"
# How far normal speech is below the loudest value, in dB, on average. This is an assumption: the
# caller's voice wasn't measured.
SPEECH_BELOW_LOUDEST: Final = 26
# Each background that has a sound: its file, and how many dB it is below normal speech.
SOUNDS: Final = {
    "Train, light noise": ("train.wav", 20),
    "Street": ("street.wav", 10),
    "Busy office": ("office.wav", 10),
}
NAMES: Final = tuple(SOUNDS)


def _load(file: str, below_speech: int) -> tuple[bytes, ...]:
    with wave.open(str(FOLDER / file)) as sound:
        samples = array("h", sound.readframes(sound.getnframes()))
    strength = math.sqrt(fmean(sample * sample for sample in samples))
    factor = 32768 / 10 ** ((SPEECH_BELOW_LOUDEST + below_speech) / 20) / strength
    pcm = struct.pack(f"<{len(samples)}h", *(round(sample * factor) for sample in samples))
    return tuple(pcm[at : at + STEP_BYTES] for at in range(0, len(pcm), STEP_BYTES))


# Loaded when the app starts, because it takes longer than a call can wait.
_STEPS: Final = {name.casefold(): _load(*sound) for name, sound in SOUNDS.items()}


def noise_steps(background: str) -> tuple[bytes, ...]:
    """The sound of a background in steps of 20 ms, to be repeated; empty if it has none."""
    return _STEPS.get(background.strip().casefold(), ())
