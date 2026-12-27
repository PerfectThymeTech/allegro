"""Read a run for a page: what came out, and one conversation with what the judges say."""

from dataclasses import dataclass, field

from management_app.models.evaluation import (
    EvaluationDamaged,
    EvaluationRefused,
    HandoverJudge,
    Judge,
    ModelJudge,
    ToolUseJudge,
)
from management_app.models.evaluation_runs import (
    CallerEnding,
    CallerItem,
    JudgeRef,
    Message,
    Run,
    RunCaller,
    RunDetails,
    TryReason,
)
from management_app.models.judging import Result
from management_app.services.evaluation_runs import EvaluationRuns, details
from management_app.services.run_summary import RunSummary, summarize


@dataclass(frozen=True, slots=True)
class Latest:
    """The newest run of a page that ended."""

    run: RunDetails
    callers: list[RunCaller]
    # None when a part of it can't be read, so that nothing looks like a verdict.
    summary: RunSummary | None


@dataclass(frozen=True, slots=True)
class Score:
    """A judge of a conversation; without a result it hasn't scored it."""

    name: str
    gate: bool
    result: Result | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class CallerConversation:
    caller: str
    ending: CallerEnding | None
    reason: TryReason | None
    messages: list[Message] = field(repr=False)
    scores: list[Score] = field(repr=False)


async def latest_of(runs: EvaluationRuns, run: Run, known: Latest | None) -> Latest:
    """What came out of a run. A `known` result with all its scores isn't counted again."""
    if known and known.run.number == run.number and known.summary and known.summary.scored:
        return known
    try:
        refs = [ref for caller in run.callers or [] for ref in caller.judges]
        versions = await _judges(runs, refs + (run.judges or []))
        summary = summarize(run, await runs.store.results(run.number), versions)
    except EvaluationDamaged:
        summary = None
    return Latest(details(run), run.callers or [], summary)


async def conversation_of(runs: EvaluationRuns, run: Run, position: int) -> CallerConversation:
    """One conversation of a caller with what each of its judges says."""
    item = run.items[position] if 0 <= position < len(run.items) else None
    if not isinstance(item, CallerItem):
        raise EvaluationRefused("not_found")
    refs = run.judges_of(item)
    versions = await _judges(runs, refs)
    results = {result.judge.id: result for result in await runs.store.results(run.number, position)}
    callers = run.callers or []
    return CallerConversation(
        caller=next(entry.name for entry in callers if entry.id == item.simulated_caller.id),
        ending=item.ending,
        reason=item.reason,
        messages=await runs.store.messages(run.number, position),
        scores=[
            Score(judge.name, judge.gate, results.get(ref.id))
            for ref in refs
            for judge in [versions[ref.id, ref.version]]
        ],
    )


async def _judges(runs: EvaluationRuns, refs: list[JudgeRef]) -> dict[tuple[str, int], Judge]:
    found = {}
    for key in dict.fromkeys((ref.id, ref.version) for ref in refs):
        version = await runs.datasets.version(*key)
        content = version and version.content
        if not isinstance(content, ModelJudge | HandoverJudge | ToolUseJudge):
            raise EvaluationDamaged
        found[key] = content
    return found
