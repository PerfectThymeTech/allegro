"""Whether a failed conversation of a draft is new, compared with a run of the live version."""

import asyncio
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass, field, replace
from typing import Final, Literal

from management_app.models.evaluation_runs import (
    CallerItem,
    RunAnswers,
    RunDetails,
    RunFigures,
    RunItem,
)
from management_app.models.judging import Result
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.run_reading import Latest, latest_of
from management_app.services.run_summary import RunSummary, passes

READ_SECONDS: Final = 5

Label = Literal["new", "not_compared", "also_live"]


@dataclass(frozen=True, slots=True)
class LiveRun:
    """A scored run of the live version, without what its judges wrote."""

    latest: Latest
    results: list[Result] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Comparison:
    """`missing` also stands for a run that can't be read. Only `ready` has labels and a run."""

    state: Literal["missing", "scoring", "ready"]
    live: LiveRun | None = None
    # By the position of the failed conversation in the draft's run.
    labels: dict[int, Label] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EarlierTimes:
    """The run that the times to the answer are compared with. An older one has no times."""

    run: int
    answers: RunAnswers | None
    at_once: int = 1


def _times(run: RunDetails, figures: RunFigures | None) -> EarlierTimes:
    return EarlierTimes(run.number, figures.answers if figures else None, run.calls_at_once or 1)


def live_times(comparison: Comparison | None) -> EarlierTimes | None:
    """The times of the live version, for a draft."""
    if comparison is None or comparison.live is None:
        return None
    latest = comparison.live.latest
    return _times(latest.run, latest.figures)


async def earlier_times(runs: EvaluationRuns, shown: Latest) -> EarlierTimes | None:
    """The times of the finished run before this one on the same published version.

    A slow or broken storage never holds up the page.
    """
    try:
        async with asyncio.timeout(READ_SECONDS):
            run = await runs.store.earlier_revision_run(shown.run.revision_id, shown.run.number)
    except Exception:
        return None
    return _times(run, run.figures) if run else None


def _tested(item: RunItem | CallerItem) -> tuple[str | int, ...]:
    """What makes it the same conversation in another run."""
    if isinstance(item, CallerItem):
        return item.simulated_caller.id, item.simulated_caller.version
    return item.dataset_id, item.dataset_version, item.case


def compare(
    run: RunDetails, summary: RunSummary, live: RunDetails, results: Iterable[Result]
) -> dict[int, Label]:
    """A label for each failed conversation of `run`, from what the same judge said live."""
    there = {_tested(item): item for item in live.items}
    said = {(result.item, result.judge.id, result.judge.version): result for result in results}

    def label(position: int, judge: tuple[str, int]) -> Label:
        item = there.get(_tested(run.items[position]))
        if item is None or item.state != "finished":
            return "not_compared"
        result = said.get((item.position, *judge))
        if result is None or result.outcome in {"error", "not_applicable"}:
            return "not_compared"
        return "new" if passes(result) else "also_live"

    return {
        found.position: label(found.position, (found.judged_by.id, found.judged_by.version))
        for found in summary.conversations
        if found.standing == "failed" and found.judged_by
    }


async def compared(
    runs: EvaluationRuns, draft: Latest, live: str, known: LiveRun | None
) -> Comparison:
    """Compare a draft's result with the newest finished run of this live version.

    A `known` run isn't read again while it is the newest one, and stays if that can't be checked.
    A slow or broken storage never holds up the page.
    """
    if draft.summary is None:
        return Comparison("missing")
    found = known
    with suppress(Exception):
        async with asyncio.timeout(READ_SECONDS):
            number = await runs.store.finished_revision_number(live)
            if found is None or found.latest.run.number != number:
                found = None
                found = await _read(runs, number)
    if found is None or found.latest.summary is None:
        return Comparison("missing")
    if not found.latest.summary.scored:
        return Comparison("scoring")
    labels = compare(draft.run, draft.summary, found.latest.run, found.results)
    return Comparison("ready", found, labels)


async def _read(runs: EvaluationRuns, number: int | None) -> LiveRun | None:
    stored = None if number is None else await runs.store.run(number)
    if stored is None:
        return None
    run, _ = stored
    results = await runs.store.results(run.number)
    latest = await latest_of(runs, run, None, results)
    if latest.summary:
        silent = [
            replace(found, reason=None, advice=None) for found in latest.summary.conversations
        ]
        latest = replace(latest, summary=replace(latest.summary, conversations=silent))
    return LiveRun(latest, [result.model_copy(update={"reason": None}) for result in results])
