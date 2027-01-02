"""The figures and the verdict of the capacity measurement (feature 735)."""

import pytest

from tests.load.capacity import report


def step(calls=5, **changes):
    values = {
        "held": calls,
        "handovers": calls,
        "seconds": 10,
        "processors": 0.254,
        "memory_mb": 197.4,
        "sound_in": [1.0],
        "sound_out": [2.0],
        "added": [3.0] * 10,
        "unanswered": 0,
        "database": {"reads": 130, "writes": 30, "repeated": 4},
        "lost": {},
        "own": [1.0],
    }
    return report.step(calls=calls, **values | changes)


def result(*steps):
    return {
        "format": 1,
        "time": "2027-01-02T12:00:00+00:00",
        "commit": "abc1234",
        "computer": {
            "processor": "Example",
            "processors": 4,
            "memory_mb": 16000,
            "system": "Linux",
        },
        "limits": {"processors": 0.5, "memory_mb": 1024},
        "stand_ins": {"read of the database": {"seconds": 0.02, "source": "a note"}},
        "seconds": 120,
        "steps": list(steps),
    }


def test_shares_take_the_value_that_covers_half_90_and_99_percent():
    assert report.shares(range(1, 201)) == [100, 180, 198]
    assert report.shares([7]) == [7, 7, 7]
    assert report.shares([]) is None
    assert report.shares([1.0] * 9 + [float("inf")]) == [1, 1, None]


@pytest.mark.parametrize(
    ("answered", "model", "expected"),
    [
        (10.5, [], 500),
        (11.5, [(10.1, 11.1)], 500),
        # Overlapping and nested times of the models count once.
        (12.5, [(10.1, 11.1), (10.6, 12.1), (10.7, 10.8)], 500),
        # Only the model got slower.
        (21.5, [(10.1, 21.1)], 500),
        # What a model did before the request or after the answer isn't part of it.
        (10.5, [(9.0, 10.1), (10.4, 12.0)], 300),
    ],
)
def test_added_time_leaves_out_the_work_of_the_models(answered, model, expected):
    assert report.added_ms(10.0, answered, model) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("changes", "broken"),
    [
        ({"sound_in": [100.0], "sound_out": [100.0], "added": [500.0]}, []),
        ({"sound_in": [100.1]}, ["sound in"]),
        ({"sound_out": [100.1]}, ["sound out"]),
        ({"added": [500.1]}, ["added time"]),
        ({"sound_in": [1.0] * 99 + [900.0]}, []),
        # Sound that still waits at the end is one more late value.
        ({"sound_in": [1.0] * 98 + [900.0] * 2}, ["sound in"]),
        ({"sound_out": []}, ["sound out"]),
        ({"added": [3.0] * 9, "unanswered": 1}, []),
        ({"added": [3.0] * 8, "unanswered": 2}, ["added time"]),
        ({"added": []}, ["added time"]),
        ({"held": 4, "lost": {"refused: capacity_unavailable": 1}}, ["lost calls"]),
    ],
)
def test_each_limit_breaks_just_above_its_value(changes, broken):
    assert step(**changes)["broken"] == broken


def test_a_step_has_every_field_and_rates_per_second():
    assert step() == {
        "calls": 5,
        "held": 5,
        "handovers": 5,
        "processors": 0.25,
        "memory_mb": 197,
        "sound_in_ms": [1, 1, 1],
        "sound_out_ms": [2, 2, 2],
        "added_ms": [3, 3, 3],
        "answers": 10,
        "unanswered": 0,
        "reads": 13,
        "writes": 3,
        "repeated_writes": 0.4,
        "lost": {},
        "reliable": True,
        "broken": [],
    }


@pytest.mark.parametrize(("own", "reliable"), [([20.0], True), ([20.1], False), ([], False)])
def test_late_callers_or_stand_ins_make_a_step_unreliable(own, reliable):
    one = step(own=own)
    assert one["reliable"] is reliable
    assert report.cells(one)[-1] == ("carried" if reliable else "not reliable")


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        ([step(5), step(20)], "One copy carries 20 calls, and no step broke a limit."),
        (
            [step(50), step(20, sound_in=[101.0], added=[501.0]), step(5)],
            "One copy carries 5 calls; with 20, sound in, added time broke first.",
        ),
        (
            [step(5), step(20, own=[21.0]), step(50)],
            "One copy carries 5 calls; with 20, the measurement itself broke first.",
        ),
        ([step(5, lost={"refused": 1})], "One copy carries 0 calls; with 5, lost calls broke"),
    ],
)
def test_only_an_unbroken_row_of_steps_counts(steps, expected):
    assert report.sentence(steps).startswith(expected)


def test_the_table_marks_steps_with_lost_calls_and_names_its_sources():
    text = report.render(result(step(5), step(20, held=18, added=[], lost={"ended: closed": 2})))
    small, large = text.splitlines()[2:4]
    assert small.startswith("| 5 (5) | 0.25 | 197 | 1 / 1 / 1 | 2 / 2 / 2 | 3 / 3 / 3 |")
    assert small.endswith("| 13.0 / 3.0 / 0.4 | 0 | carried |")
    assert large.startswith("| 20 (18) | 0.25 \\* | 197 \\* | 1 / 1 / 1 \\* |")
    assert "| none \\* | 13.0 / 3.0 / 0.4 \\* |" in large
    assert large.endswith("| 2 ended: closed | lost calls, added time |")
    assert "Only from the calls that were left" in text
    assert "- read of the database: 20 ms (a note)" in text
    assert "Example, 4 processors, 16000 MB, Linux; runtime: 0.5 processors, 1024 MB" in text
    assert "runtime: no limits" in report.render(result(step()) | {"limits": None})
    assert "Only from" not in report.render(result(step()))
