"""How long callers wait in a call, and the numbers that a run keeps."""

from datetime import UTC, datetime, timedelta

import pytest

from management_app.models.evaluation_runs import Message
from management_app.services.run_figures import figures
from management_app.services.turn_waits import turn_waits

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def call(*said):
    """The stored parts of a call from (turn, speaker, start, stop) in seconds."""
    parts = []
    for position, (turn, speaker, start, stop) in enumerate(said):
        started, stopped = (NOW + timedelta(seconds=second) for second in (start, stop))
        times = {"at": started, "started_at": started, "stopped_at": stopped}
        who = {"turn": turn, "speaker": speaker, "text": "made up"}
        parts.append(Message(run=1, position=position, **who, **times))
    return parts


@pytest.mark.parametrize(
    ("said", "waits"),
    [
        ([(0, "agent", 0, 2), (1, "caller", 3, 5), (1, "agent", 5.7, 9)], [700]),
        # The pause between two parts of the caller isn't a wait, nor is one within the answer.
        (
            [
                (1, "caller", 3, 5),
                (1, "caller", 6, 7),
                (1, "agent", 8.5, 9),
                (1, "agent", 12, 13),
            ],
            [1500],
        ),
        # The caller cut in, so the next turn begins before the answer was stored.
        (
            [
                (1, "caller", 3, 5),
                (2, "caller", 7, 8),
                (1, "agent", 6, 7.5),
                (2, "agent", 8.2, 9),
            ],
            [1000, 200],
        ),
        # The agent began before the caller had stopped, or in the same moment.
        ([(1, "caller", 3, 5), (1, "agent", 4, 6), (1, "agent", 7, 8)], []),
        ([(1, "caller", 3, 5), (1, "agent", 5, 6)], []),
        ([(1, "caller", 3, 5), (2, "caller", 20, 21), (2, "agent", 22, 23)], [1000]),
        ([(0, "agent", 0, 2), (1, "agent", 4, 5)], []),
        ([], []),
    ],
)
def test_a_turn_counts_if_the_agent_is_heard_after_the_caller_has_stopped(said, waits):
    assert turn_waits(call(*said)) == waits


@pytest.mark.parametrize(
    ("turns", "response"),
    # 95 % of 20 turns are 19, and of 21 turns 19.95, so 20.
    [(0, None), (19, None), (20, 1900), (21, 2000)],
)
def test_the_response_time_needs_20_voice_turns_of_all_calls_together(turns, response):
    # The waits are 100 ms, 200 ms and so on, the longest first and in two calls.
    said = [
        part
        for turn in range(turns, 0, -1)
        for part in (
            (turn, "caller", 10 * turn, 10 * turn + 1),
            (turn, "agent", 10 * turn + 1 + turn / 10, 10 * turn + 5),
        )
    ]
    found = figures((2, 3), [call(*said[:14]), call(*said[14:])])
    assert (found.pass_rate, found.response_ms, found.voice_turns) == (66, response, turns)


def test_a_run_without_a_conversation_that_counts_has_no_pass_rate():
    assert figures((0, 0), []).pass_rate is None
