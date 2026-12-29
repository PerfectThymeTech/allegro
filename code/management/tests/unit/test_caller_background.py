"""The background sounds of simulated voice callers: their names, levels, loop and script."""

import importlib.util
import math
import wave
from array import array
from pathlib import Path
from statistics import fmean

import pytest

from management_app.adapters.caller_voice_client import STEP_BYTES, samples_of
from management_app.models.evaluation import PERSONA_SUGGESTIONS
from management_app.services.caller_background import FOLDER, NAMES, noise_steps

SCRIPT = Path(__file__).resolve().parents[3] / "tools/scripts/create_background_sounds.py"


def test_every_suggested_background_but_quiet_has_a_sound():
    assert set(NAMES) == set(PERSONA_SUGGESTIONS["background"]) - {"Quiet"}


# Normal speech counts as 26 dB below the loudest value.
@pytest.mark.parametrize(
    ("name", "level"),
    [("Train, light noise", -46), ("Street", -36), ("Busy office", -36)],
)
def test_a_sound_has_its_level_and_repeats_without_a_gap(name, level):
    steps = noise_steps(name)
    assert {len(step) for step in steps} == {STEP_BYTES}
    once = samples_of(b"".join(steps))
    strength = math.sqrt(fmean(sample * sample for sample in once))
    assert 20 * math.log10(strength / 32768) == pytest.approx(level, abs=1)
    inside = max(abs(after - before) for before, after in zip(once, once[1:], strict=False))
    # In a loop the first sample follows the last one, however often it repeats.
    assert abs(once[0] - once[-1]) <= inside


@pytest.mark.parametrize(
    ("typed", "name"),
    [
        (" street ", "Street"),
        ("BUSY OFFICE", "Busy office"),
        ("Quiet", None),
        ("Street, loud", None),
        ("", None),
    ],
)
def test_only_the_whole_name_has_a_sound(typed, name):
    assert noise_steps(typed) == (noise_steps(name) if name else ())


def test_the_script_makes_the_saved_sounds():
    spec = importlib.util.spec_from_file_location("create_background_sounds", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    made = script.sounds()
    assert {f"{name}.wav" for name in made} == {file.name for file in FOLDER.iterdir()}
    for name, samples in made.items():
        with wave.open(str(FOLDER / f"{name}.wav")) as saved:
            assert saved.getparams()[:3] == (1, 2, 24000)
            kept = array("h", saved.readframes(saved.getnframes()))
        # Another computer can round the last digit differently.
        assert len(kept) == len(samples)
        assert max(abs(one - other) for one, other in zip(kept, samples, strict=True)) <= 1
