"""Synthetic turn samples only."""

from itertools import chain

import pytest

from caller_runtime.domain.latency import Histogram, Tally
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


def test_totals_match_the_exact_ranks_over_all_turns_and_not_an_average():
    conversations = [[400] * 40, [9000], [9000, 12_000], []]
    totals = Tally()
    for waits in conversations:
        conversation = Tally()
        for wait_ms in waits:
            conversation.add(Histogram.of(wait_ms, estimated=False))
        totals.add(conversation)
    exact = percentiles(chain(*conversations))
    assert exact == {"p50": 400, "p95": 9000, "p99": 12_000}
    summary = totals.summary(50, 95, 99)
    assert summary["turns"] == 43
    assert [summary[f"{p}Ms"] for p in exact] == [pytest.approx(v, rel=0.1) for v in exact.values()]
