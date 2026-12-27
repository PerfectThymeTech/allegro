"""Percentiles from counts of fixed steps stay close to the exact values of single turns."""

import random

import pytest
from pydantic import ValidationError

from caller_runtime.domain.latency import (
    LIMITS,
    MAX_COUNT,
    Histogram,
    Latency,
    Tally,
)


def exact(waits, percent):
    ordered = sorted(waits)
    return ordered[(percent * len(ordered) - 1) // 100]


def histogram(waits, estimated=0):
    result = None
    for index, wait in enumerate(waits):
        turn = Histogram.of(wait, estimated=index < estimated)
        result = turn if result is None else result.plus(turn)
    return result


def distributions():
    source = random.Random(350)
    return {
        "even": [source.randint(100, 60_000) for _ in range(2_000)],
        "typical": [min(60_000, int(100 + source.lognormvariate(7, 0.6))) for _ in range(2_000)],
        "two groups": [source.choice((420, 9_800)) + source.randint(0, 40) for _ in range(500)],
        "one turn": [1_234],
        "two turns": [100, 60_000],
        "same": [2_048] * 41,
    }


@pytest.mark.parametrize("name", distributions())
def test_percentiles_are_at_most_ten_percent_off(name):
    waits = distributions()[name]
    summary = histogram(waits).summary(50, 95, 99)
    assert summary["turns"] == len(waits)
    for percent in (50, 95, 99):
        value = exact(waits, percent)
        assert abs(summary[f"p{percent}Ms"] - value) <= value / 10


def test_every_wait_from_100_ms_to_60_seconds_is_at_most_ten_percent_off():
    for wait in {*range(100, 60_001, 7), *LIMITS, *(limit - 1 for limit in LIMITS[1:])}:
        reported = Histogram.of(wait, estimated=False).summary(50)["p50Ms"]
        assert abs(reported - wait) <= wait / 10


def test_very_short_and_very_long_waits_have_their_own_steps():
    for wait, reported in ((0, 50), (99, 50), (60_000, 60_000), (3_600_000, 60_000)):
        assert Histogram.of(wait, estimated=False).summary(50)["p50Ms"] == reported


def test_many_histograms_add_up_to_the_percentiles_of_all_turns():
    source = random.Random(118)
    conversations = [
        [source.randint(200, 900)] * 50 if index % 10 else [source.randint(20_000, 50_000)] * 2
        for index in range(400)
    ]
    tally = Tally()
    assert tally.summary(50) is None
    for waits in conversations:
        tally.add(histogram(waits, estimated=1))
    summary = tally.summary(50, 95, 99)
    waits = [wait for conversation in conversations for wait in conversation]
    assert (summary["turns"], summary["estimated"]) == (len(waits), 400)
    for percent in (50, 95, 99):
        assert abs(summary[f"p{percent}Ms"] - exact(waits, percent)) <= exact(waits, percent) / 10
    # The mean of the conversations' own values would be far off.
    mean = sum(exact(waits, 95) for waits in conversations) / len(conversations)
    assert mean > 2 * exact(waits, 95)


def test_the_increment_since_an_earlier_state_is_exact():
    before = histogram([300, 5_000], estimated=1)
    after = before.plus(Histogram.of(300, estimated=True))
    assert after.minus(before) == Histogram.of(300, estimated=True)
    assert after.minus(None) == after
    assert after.minus(after) is None


def test_a_full_count_stays_at_its_maximum():
    full = Histogram(counts=(MAX_COUNT,) + (0,) * len(LIMITS), estimated=MAX_COUNT)
    assert full.plus(Histogram.of(1, estimated=True)) == full
    tally = Tally()
    tally.add(full)
    tally.add(full)
    assert tally.summary(50)["turns"] == 2 * MAX_COUNT


def test_only_valid_counts_of_these_steps_are_accepted():
    empty = [0] * (len(LIMITS) + 1)
    valid = {"counts": [1, *empty[1:]], "estimated": 1}
    assert Histogram.model_validate({**valid, "counts": tuple(valid["counts"])})
    for changes in (
        {"counts": empty, "estimated": 0},
        {"counts": [1]},
        {"counts": [1, *empty]},
        {"counts": [-1, 2, *empty[2:]]},
        {"counts": [MAX_COUNT + 1, *empty[1:]]},
        {"counts": [1.5, *empty[1:]]},
        {"counts": [True, *empty[1:]]},
        {"estimated": 2},
        {"estimated": -1},
        {"last": 5},
    ):
        body = {**valid, **changes}
        with pytest.raises(ValidationError):
            Histogram.model_validate({**body, "counts": tuple(body["counts"])})
    turn = Histogram.of(1, estimated=False)
    for body in (
        {"steps": 2, "reply": turn},
        {"steps": True, "reply": turn},
        {"reply": turn},
        {"steps": 1},
        {"steps": 1, "greeting": turn},
    ):
        with pytest.raises(ValidationError):
            Latency.model_validate(body)


def test_both_kinds_share_the_steps_and_a_missing_kind_is_not_stored():
    latency = Latency.of("audible", 800, estimated=True)
    assert latency.model_dump(exclude={"audible"}) == {"steps": 1}
    both = latency.plus(Latency.of("reply", 800, estimated=False))
    assert both.audible.counts == both.reply.counts
    assert both.minus(latency) == Latency.of("reply", 800, estimated=False)
    assert both.minus(both) is None and both.minus(None) == both
