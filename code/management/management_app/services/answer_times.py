"""How long the callers of a run waited for an answer, from the times that its calls kept."""

from collections.abc import Iterable

from management_app.models.evaluation_runs import AnswerGroup, CallerItem, RunAnswers
from management_app.targets import MIN_ANSWERS


def answers_of(calls: Iterable[CallerItem]) -> RunAnswers | None:
    """The values of the finished calls; None without a call, or if one never kept its times."""
    listed = list(calls)
    if not listed or any(call.answers is None for call in listed):
        return None
    timed = [(call.position, answer) for call in listed for answer in call.answers or []]
    return RunAnswers(
        handover=_group((answer.answer_ms, at) for at, answer in timed if answer.handover),
        direct=_group((answer.answer_ms, at) for at, answer in timed if not answer.handover),
        untimed=sum(call.untimed or 0 for call in listed),
        estimated=sum(answer.estimated for _, answer in timed),
    )


def _group(answers: Iterable[tuple[int, int]]) -> AnswerGroup:
    """From the time of each answer and the position of its conversation."""
    waits = sorted(answers)
    if not waits:
        return AnswerGroup(count=0)

    def kept_by(percent: int) -> int | None:
        """The nearest rank: the shortest time that this share of the answers doesn't exceed."""
        if len(waits) < MIN_ANSWERS:
            return None
        return waits[-(-percent * len(waits) // 100) - 1][0]

    slowest = waits[-1][0]
    return AnswerGroup(
        count=len(waits),
        half_ms=kept_by(50),
        most_ms=kept_by(90),
        slowest=min(position for wait, position in waits if wait == slowest),
        slowest_ms=slowest,
    )
