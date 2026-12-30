"""How long the callers of a run waited for an answer, from the times that its calls kept."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from management_app.models.answer_limits import AnswerLimits
from management_app.models.evaluation_runs import AnswerGroup, CallerItem, RunAnswers
from management_app.targets import MIN_ANSWERS

Group = Literal["handover", "direct"]


@dataclass(frozen=True, slots=True)
class LimitResult:
    """One limit and the time that this share of the answers kept in a run."""

    group: Group
    share: Literal[50, 90]
    limit_ms: int
    # None with too few answers, or if the run has no times.
    measured_ms: int | None
    # The position of the conversation with the slowest answer of the group.
    slowest: int | None

    @property
    def state(self) -> Literal["kept", "missed", "open"]:
        if self.measured_ms is None:
            return "open"
        return "kept" if self.measured_ms <= self.limit_ms else "missed"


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


def judged_by(limits: AnswerLimits | None, answers: RunAnswers | None) -> list[LimitResult]:
    """Compare the times of a run with the limits of its start. A run without limits has none."""
    if limits is None:
        return []
    handover, direct = (answers.handover, answers.direct) if answers else (None, None)

    def result(
        name: Group, share: Literal[50, 90], limit: int, group: AnswerGroup | None
    ) -> LimitResult:
        if group is None:
            return LimitResult(name, share, limit, None, None)
        measured = group.half_ms if share == 50 else group.most_ms
        return LimitResult(name, share, limit, measured, group.slowest)

    return [
        result("handover", 50, limits.handover_half_ms, handover),
        result("handover", 90, limits.handover_most_ms, handover),
        result("direct", 50, limits.direct_half_ms, direct),
        result("direct", 90, limits.direct_most_ms, direct),
    ]
