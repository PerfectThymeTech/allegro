"""The console and the runtime know the same sounds of a listening caller (feature 587)."""

import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path

from management_app.services import turn_taking

SHARED = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "listening_vectors.py"))
START = datetime(2026, 12, 30, 12, tzinfo=UTC)


def test_the_sounds_and_their_limits_are_the_shared_ones():
    assert turn_taking.LISTENING_SOUNDS == SHARED["SOUNDS"]
    assert turn_taking.LISTENING_WORDS == SHARED["WORDS"]
    assert turn_taking.LISTENING_TIME == timedelta(milliseconds=SHARED["MILLISECONDS"])
