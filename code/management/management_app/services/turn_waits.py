"""How long the caller waits in each turn of a call, from the times stored with its parts."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from management_app.models.evaluation_runs import Message
from management_app.services.turn_taking import spoken


def turn_waits(parts: Iterable[Message]) -> list[int]:
    """The waits in milliseconds, by turn, from the end of the caller until the agent is heard.

    Turn 0 is the greeting. A turn without an answer has no wait, and neither has one where the
    agent began before the caller had stopped. A listening sound of either side counts neither as
    an answer nor as a turn. Only understood sound is stored as a part.
    """
    stopped: dict[int, datetime] = {}
    heard: dict[int, datetime] = {}
    messages = list(parts)
    for said in spoken(messages, "caller"):
        stopped[said.turn] = max(said.stop, stopped.get(said.turn, said.stop))
    for said in spoken(messages, "agent"):
        heard[said.turn] = min(said.start, heard.get(said.turn, said.start))
    return [
        (heard[turn] - stopped[turn]) // timedelta(milliseconds=1)
        for turn in sorted(stopped.keys() & heard.keys())
        if turn and heard[turn] > stopped[turn]
    ]
