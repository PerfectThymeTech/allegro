"""The runtime and the console know the same sounds of a listening caller (feature 587)."""

import runpy
from pathlib import Path

import pytest

from caller_runtime.services import listening_sounds
from caller_runtime.services.listening_sounds import CallerSounds

SHARED = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "listening_vectors.py"))


def test_the_sounds_and_their_limits_are_the_shared_ones():
    assert listening_sounds.LISTENING_SOUNDS == SHARED["SOUNDS"]
    assert listening_sounds.LISTENING_WORDS == SHARED["WORDS"]
    assert listening_sounds.LISTENING_MS == SHARED["MILLISECONDS"]


@pytest.mark.parametrize(
    ("text", "length", "listens"),
    [(*said, True) for said in SHARED["LISTENS"]] + [(*said, False) for said in SHARED["SPEAKS"]],
)
def test_the_shared_examples_are_told_apart(text, length, listens):
    assert CallerSounds().only_listens(text, 2000, 2000 + length) is listens
