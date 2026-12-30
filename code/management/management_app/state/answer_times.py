"""The words for the time to the answer, of one call and of a whole run."""

from collections.abc import Sequence
from typing import Final, Literal

from management_app.models.evaluation_runs import AnswerGroup, AnswerTime, RunAnswers
from management_app.services.answer_times import LimitResult
from management_app.services.audible_latency import seconds

UNMEASURED: Final = "Not measured"
TOO_FEW: Final = "Too few answers"
UNTIMED: Final = "No answer has a time"
# The list that a link to the slowest conversation of a group belongs to, and the name of the group.
GROUPS: Final[dict[str, tuple[Literal["handover", "direct"], str]]] = {
    "slowest-handover": ("handover", "With a handover"),
    "slowest-direct": ("direct", "Without a handover"),
}


def waits_of(answers: Sequence[AnswerTime] | None) -> dict[str, str]:
    """The slowest first sound and the slowest answer of a call, which can be in two turns."""
    if not answers:
        none = UNMEASURED if answers is None else UNTIMED
        return {"first_sound": none, "answer": none}
    sounds = [answer.first_sound_ms for answer in answers if answer.first_sound_ms is not None]
    slowest = max(answers, key=lambda answer: answer.answer_ms)
    estimated = ", estimated" if slowest.estimated else ""
    return {
        "first_sound": seconds(max(sounds)) if sounds else UNMEASURED,
        "answer": f"{seconds(slowest.answer_ms)}, in turn {slowest.turn}{estimated}",
    }


def group_of(answers: RunAnswers, listed: str) -> AnswerGroup:
    return answers.direct if GROUPS[listed][0] == "direct" else answers.handover


def answer_rows(answers: RunAnswers, names: Sequence[str]) -> list[dict[str, str]]:
    """One row for each group. `names` has the caller of each conversation, by its position."""
    rows = []
    for listed, (_, name) in GROUPS.items():
        group = group_of(answers, listed)
        half, most = (
            TOO_FEW if value is None else seconds(value) for value in (group.half_ms, group.most_ms)
        )
        row = {"listed": listed, "name": name, "half": half, "most": most}
        row |= {"count": str(group.count), "group": name.lower(), "slowest": ""}
        if group.slowest is not None and group.slowest_ms is not None:
            known = group.slowest < len(names)
            caller = names[group.slowest] if known else "Simulated caller"
            row["position"] = str(group.slowest)
            row["caller"] = caller
            row["slowest"] = f"Slowest {name.lower()}: {caller}, {seconds(group.slowest_ms)}"
        rows.append(row)
    return rows


def limit_name(limit: LimitResult) -> str:
    share = "half" if limit.share == 50 else f"{limit.share} %"
    return f"{share} {'with' if limit.group == 'handover' else 'without'} a handover"


def answer_notes(answers: RunAnswers) -> list[str]:
    """What the values rest on, so that silence can't make a run look fast."""
    notes = []
    if answers.untimed:
        have = "1 turn has" if answers.untimed == 1 else f"{answers.untimed} turns have"
        notes.append(
            f"{have} no time: the caller got no answer or spoke again before it, something "
            "failed, or the time is missing."
        )
    if answers.estimated:
        count = answers.estimated
        are = "1 of the times is" if count == 1 else f"{count} of the times are"
        notes.append(f"{are} estimated, because it wasn't clear when the caller stopped speaking.")
    return notes
