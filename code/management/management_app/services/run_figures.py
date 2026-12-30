"""The numbers that a finished run keeps, so that a page can compare runs without reading them."""

from collections.abc import Iterable

from management_app.models.evaluation_runs import Message, RunAnswers, RunFigures
from management_app.services.turn_waits import turn_waits
from management_app.targets import MIN_VOICE_TURNS


def figures(
    share: tuple[int, int],
    calls: Iterable[Iterable[Message]],
    answers: RunAnswers | None = None,
) -> RunFigures:
    """From how many conversations passed and count, and from the parts of each finished call.

    `answers` are the times to the answers of the same calls.
    """
    passed, counted = share
    waits = sorted(wait for call in calls for wait in turn_waits(call))
    return RunFigures(
        # Rounded down, as the page shows it.
        pass_rate=passed * 100 // counted if counted else None,
        # The nearest rank: the shortest wait that at least 95 % of the turns don't exceed.
        response_ms=waits[-(-95 * len(waits) // 100) - 1]
        if len(waits) >= MIN_VOICE_TURNS
        else None,
        voice_turns=len(waits),
        answers=answers,
    )
