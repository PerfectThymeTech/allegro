"""Synthetic turn samples only: v1.0.0 has no timing fields."""

from itertools import chain

from caller_runtime.services.record_aggregates import percentiles


def test_empty_and_single_turn_distributions():
    assert percentiles([]) == {"p50": None, "p95": None, "p99": None}
    assert percentiles([0]) == {"p50": 0, "p95": 0, "p99": 0}


def test_range_ranks_use_all_turns_not_bucket_summaries():
    small = [1000, 1000]
    large = list(range(100, 0, -1))
    assert percentiles(small) == {"p50": 1000, "p95": 1000, "p99": 1000}
    assert percentiles(large) == {"p50": 50, "p95": 95, "p99": 99}
    assert percentiles(chain(small, large)) == {"p50": 51, "p95": 97, "p99": 1000}
    assert large == list(range(100, 0, -1))
