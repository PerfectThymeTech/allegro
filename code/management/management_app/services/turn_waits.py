"""How long the caller waits in each turn of a call, from the times stored with its parts."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from management_app.models.evaluation_runs import Message


def turn_waits(parts: Iterable[Message]) -> list[int]:
    """The waits in milliseconds, by turn, from the end of the caller until the agent is heard.

    Turn 0 is the greeting. A turn without an answer has no wait, and neither has one where the
    agent began before the caller had stopped. Only understood sound is stored as a part.
    """
    stopped: dict[int, datetime] = {}
    heard: dict[int, datetime] = {}
    for part in parts:
        if part.started_at is None or part.stopped_at is None:
            continue
        if part.speaker == "caller":
            stopped[part.turn] = max(part.stopped_at, stopped.get(part.turn, part.stopped_at))
        else:
            heard[part.turn] = min(part.started_at, heard.get(part.turn, part.started_at))
    return [
        (heard[turn] - stopped[turn]) // timedelta(milliseconds=1)
        for turn in sorted(stopped.keys() & heard.keys())
        if turn and heard[turn] > stopped[turn]
    ]
