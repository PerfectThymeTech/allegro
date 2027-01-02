"""The words for the time to the answer, of one call and of a whole run."""

from collections.abc import Sequence
from typing import Final, Literal

from management_app.models.answer_limits import AnswerLimits
from management_app.models.evaluation_runs import AnswerGroup, AnswerTime, RunAnswers
from management_app.services.answer_times import LimitResult
from management_app.services.audible_latency import seconds, tenths
from management_app.services.quality_comparison import EarlierTimes
from management_app.services.run_summary import RunSummary
from management_app.targets import MIN_ANSWERS

UNMEASURED: Final = "Not measured"
TOO_FEW: Final = "Too few answers"
# The list that a link to the slowest conversation of a group belongs to, and the name of the group.
GROUPS: Final[dict[str, tuple[Literal["handover", "direct"], str]]] = {
    "slowest-handover": ("handover", "With a handover"),
    "slowest-direct": ("direct", "Without a handover"),
}


def waits_of(answers: Sequence[AnswerTime] | None) -> dict[str, str]:
    """The slowest first sound and the slowest answer of a call, which can be in two turns."""
    if not answers:
        return {"first_sound": UNMEASURED, "answer": UNMEASURED}
    sounds = [answer.first_sound_ms for answer in answers if answer.first_sound_ms is not None]
    slowest = max(answers, key=lambda answer: answer.answer_ms)
    estimated = ", estimated" if slowest.estimated else ""
    return {
        "first_sound": seconds(max(sounds)) if sounds else UNMEASURED,
        "answer": f"{seconds(slowest.answer_ms)}, in turn {slowest.turn}{estimated}",
    }


def group_of(answers: RunAnswers, listed: str) -> AnswerGroup:
    return answers.direct if GROUPS[listed][0] == "direct" else answers.handover


def calls_at_once(number: int) -> str:
    return "1 call at a time" if number == 1 else f"{number} calls at the same time"


def _change(own: int | None, other: int | None, apart: str) -> str:
    """Compare what the page shows, so that two equal values never differ.

    `apart` names the calls at the same time of the other run if this one held another number.
    """
    if own is None:
        return ""
    if other is None:
        return "No value to compare"
    if apart:
        return f"{seconds(other)} with {apart}"
    longer = tenths(own) - tenths(other)
    if not longer:
        return "No change"
    return f"{abs(longer) / 10:.1f} s {'slower' if longer > 0 else 'faster'}"


def compared_with(
    earlier: EarlierTimes | None, version: str, *, draft: bool, at_once: int = 1
) -> str:
    """Which run the times are compared with, or why there is none."""
    if earlier is None:
        run = "finished run" if draft else "earlier finished run"
        return f"Not compared: no {run} on {version} can be shown."
    if earlier.answers is None:
        return f"Not compared: run {earlier.run} on {version} has no times to the answer."
    if earlier.at_once != at_once:
        return (
            f"Run {earlier.run} on {version} held {calls_at_once(earlier.at_once)} and this run "
            f"{calls_at_once(at_once)}. That alone can change the times, so the page doesn't "
            "compare them."
        )
    return f"Compared with run {earlier.run} on {version}."


def answer_rows(
    answers: RunAnswers,
    names: Sequence[str],
    earlier: EarlierTimes | None = None,
    at_once: int = 1,
) -> list[dict[str, str]]:
    """One row for each group. `names` has the caller of each conversation, by its position."""
    rows = []
    apart = calls_at_once(earlier.at_once) if earlier and earlier.at_once != at_once else ""
    for listed, (_, name) in GROUPS.items():
        group = group_of(answers, listed)
        half, most = (
            TOO_FEW if value is None else seconds(value) for value in (group.half_ms, group.most_ms)
        )
        row = {"listed": listed, "name": name, "half": half, "most": most}
        there = group_of(earlier.answers, listed) if earlier and earlier.answers else None
        row["half_change"] = _change(group.half_ms, there.half_ms, apart) if there else ""
        row["most_change"] = _change(group.most_ms, there.most_ms, apart) if there else ""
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


def plain_seconds(ms: int) -> str:
    """A limit without a needless zero: 6 s, 2.5 s."""
    return f"{ms / 1000:g} s"


def limits_rule(limits: AnswerLimits) -> str:
    half, most, direct_half, direct_most = (
        plain_seconds(ms)
        for ms in (
            limits.handover_half_ms,
            limits.handover_most_ms,
            limits.direct_half_ms,
            limits.direct_most_ms,
        )
    )
    suggested = "" if limits.version else "These are the suggested limits. "
    return (
        f"with a handover, half within {half} and 90 % within {most}; without a handover, half "
        f"within {direct_half} and 90 % within {direct_most}. {suggested}A missed limit "
        f"{'blocks a release' if limits.blocks else 'is only advice'}."
    )


def _missed(limit: LimitResult) -> str:
    share = "half" if limit.share == 50 else f"{limit.share} %"
    measured = limit.measured_ms or 0
    came = seconds(measured)
    if tenths(measured) == tenths(limit.limit_ms):
        # Both would look the same. Rounded up, the measured time is above the limit.
        came = f"{-(-measured // 10) / 100:.2f} s"
    group = "with" if limit.group == "handover" else "without"
    return (
        f"{share} of the answers {group} a handover came within {came}, "
        f"the limit is {plain_seconds(limit.limit_ms)}"
    )


def limits_sentence(summary: RunSummary, answers: RunAnswers | None) -> str:
    """Whether the run keeps its limits, and what couldn't be checked."""
    if answers is None:
        unmeasured = "Time to the answer: not measured."
        if summary.applied is None:
            return unmeasured
        return (
            f"{unmeasured} The limits weren't checked, because times of this run are missing or "
            "damaged."
        )
    if summary.applied is None:
        return "No limits applied to this run."
    missed = [limit for limit in summary.limits if limit.state == "missed"]
    unchecked = {limit.group for limit in summary.limits if limit.measured_ms is None}
    if len(unchecked) == len(GROUPS):
        return (
            f"The limits weren't checked, because there were fewer than {MIN_ANSWERS} answers with "
            f"a handover and fewer than {MIN_ANSWERS} without."
        )
    if missed:
        sentence = f"Too slow: {'; '.join(_missed(limit) for limit in missed)}."
        if summary.applied.blocks:
            sentence += " This blocks a release."
    elif unchecked:
        sentence = "Fast enough: the run keeps the limits that could be checked."
    else:
        sentence = "Fast enough: the run keeps its limits."
    for group in unchecked:
        sentence += (
            f" The limits {'with' if group == 'handover' else 'without'} a handover weren't "
            f"checked, because there were fewer than {MIN_ANSWERS} such answers."
        )
    return sentence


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
