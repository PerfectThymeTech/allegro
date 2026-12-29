"""Makes the background sounds of simulated voice callers: a train, a street and an office.

All of it is filtered noise from a fixed start value. No recording and no speech goes in, so the
sounds need no license and hold no words. Every sound is equally strong; how loud it is in a call
is set in `management_app/services/caller_background.py`.

It needs only Python and runs from the repository root:

    python code/tools/scripts/create_background_sounds.py
"""

import math
import random
import wave
from array import array
from collections.abc import Iterable
from pathlib import Path

FOLDER = Path("code/management/management_app/background_sounds")
RATE = 24000
SECONDS = 8
COUNT = RATE * SECONDS
# The average strength of each file, 20 dB below the loudest value.
STRENGTH = 3277


def smooth(samples: list[float], hertz: float) -> list[float]:
    """Soften what is higher than `hertz`. The second time around, the start follows the end."""
    share, level = 1 - math.exp(-math.tau * hertz / RATE), 0.0
    for _ in range(2):
        found = []
        for sample in samples:
            level += share * (sample - level)
            found.append(level)
    return found


def noise(rng: random.Random, low: float, high: float) -> list[float]:
    """Noise between two frequencies, with a strength of 1."""
    soft = smooth(smooth([rng.uniform(-1, 1) for _ in range(COUNT)], high), high)
    band = [one - other for one, other in zip(soft, smooth(soft, low), strict=True)]
    return scaled(band, 1)


def scaled(samples: list[float], strength: float) -> list[float]:
    factor = strength / math.sqrt(math.fsum(sample * sample for sample in samples) / COUNT)
    return [sample * factor for sample in samples]


def swells(places: Iterable[tuple[float, float]], seconds: float) -> list[float]:
    """How loud something is that rises and falls at each (second, height), around the end too."""
    found, length = [0.0] * COUNT, round(seconds * RATE)
    for second, height in places:
        for step in range(length):
            place = (round(second * RATE) + step) % COUNT
            found[place] += height * math.sin(math.pi * step / length) ** 2
    return found


def train(rng: random.Random) -> list[float]:
    """A low rumble, some air, and two soft beats of the wheels each second."""
    beats = swells(((n + late, 1.0) for n in range(SECONDS) for late in (0.0, 0.17)), 0.12)
    layers = zip(
        noise(rng, 30, 160), noise(rng, 300, 1200), noise(rng, 50, 250), beats, strict=True
    )
    return [rumble + 0.15 * air + 1.2 * wheel * beat for rumble, air, wheel, beat in layers]


def street(rng: random.Random) -> list[float]:
    """A distant rumble and two passing cars."""
    cars = swells([(0.8, 1.0), (4.6, 0.7)], 3.0)
    layers = zip(noise(rng, 40, 250), noise(rng, 200, 1500), cars, strict=True)
    return [0.7 * rumble + (0.15 + car) * tires for rumble, tires, car in layers]


def office(rng: random.Random) -> list[float]:
    """A soft hum, a few keys and a murmur: dull noise in the rhythm of syllables, without words."""
    hum = noise(rng, 60, 250)
    keys = swells(((rng.uniform(0, SECONDS), rng.uniform(0.4, 1)) for _ in range(24)), 0.02)
    found = [
        low + 0.5 * click * key
        for low, click, key in zip(hum, noise(rng, 800, 2500), keys, strict=True)
    ]
    for _ in range(3):
        syllables = ((n / 4 + rng.uniform(0, 0.1), rng.uniform(0, 0.8)) for n in range(4 * SECONDS))
        voice = zip(noise(rng, 150, 450), swells(syllables, 0.3), strict=True)
        found = [other + dull * loud for other, (dull, loud) in zip(found, voice, strict=True)]
    return found


def sounds() -> dict[str, array[int]]:
    """Each file name with its samples."""
    return {
        make.__name__: array("h", map(round, scaled(make(random.Random(492)), STRENGTH)))
        for make in (train, street, office)
    }


def main() -> None:
    FOLDER.mkdir(exist_ok=True)
    for name, samples in sounds().items():
        with wave.open(str(FOLDER / f"{name}.wav"), "wb") as file:
            file.setparams((1, 2, RATE, COUNT, "NONE", "not compressed"))
            file.writeframes(samples.tobytes())


if __name__ == "__main__":
    main()
