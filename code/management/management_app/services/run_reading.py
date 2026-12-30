"""Read a run for a page: what came out, and one conversation with what the judges say."""

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Literal

from management_app.models.evaluation import (
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    Judge,
    ReadingJudge,
    SpeechJudge,
    TurnTakingJudge,
)
from management_app.models.evaluation_runs import (
    AnswerTime,
    CallerEnding,
    DatasetRef,
    JudgeRef,
    Message,
    Run,
    RunCaller,
    RunDetails,
    RunFigures,
    RunItem,
    TryReason,
    as_spoken,
)
from management_app.models.judging import Result
from management_app.services.evaluation_runs import EvaluationRuns, details
from management_app.services.run_summary import RunSummary, summarize
from management_app.services.turn_taking import longest_wait


@dataclass(frozen=True, slots=True)
class Latest:
    """The newest run of a page that ended."""

    run: RunDetails
    callers: list[RunCaller]
    # None when a part of it can't be read, so that nothing looks like a verdict.
    summary: RunSummary | None
    # The name of each dataset case by its position in the run.
    cases: dict[int, str] = field(default_factory=dict)
    # Older runs have none.
    figures: RunFigures | None = None


@dataclass(frozen=True, slots=True)
class Score:
    """A judge of a conversation; without a result it hasn't scored it."""

    name: str
    gate: bool
    result: Result | None = field(repr=False)
    # The longest wait for a sound in milliseconds, for a judge that checks the times of the call.
    longest_wait: int | None = None


@dataclass(frozen=True, slots=True)
class CallerConversation:
    # The name of the simulated caller or of the dataset case.
    caller: str
    ending: CallerEnding | None
    reason: TryReason | None
    messages: list[Message] = field(repr=False)
    scores: list[Score] = field(repr=False)
    # The dataset of a case. The conversation of a caller has none.
    dataset: str | None = None
    # What the tested version of the case expects, and the ID of its dataset or of the caller.
    expected: str | None = field(default=None, repr=False)
    expected_agent: str | None = None
    dataset_id: str | None = None
    caller_id: str | None = None
    spoken: bool = False
    # The recording of the call. Without one, the call wasn't recorded.
    recording: str | None = None
    # When the call began and ended. It can end before anybody spoke.
    started_at: datetime | None = None
    ended_at: datetime | None = None
    # The times to the answers of a call. One from before they were kept has none.
    answers: list[AnswerTime] | None = None


async def latest_of(
    runs: EvaluationRuns, run: Run, known: Latest | None, results: list[Result] | None = None
) -> Latest:
    """What came out of a run. A `known` result with all its scores isn't counted again.

    Whoever has read the `results` of the run already passes them.
    """
    if known and known.run.number == run.number and known.summary and known.summary.scored:
        # The figures are stored after the last score, and a missed limit can change the verdict.
        if known.figures == run.figures:
            return known
    try:
        refs = [ref for caller in run.callers or [] for ref in caller.judges]
        versions = await _judges(runs, refs + (run.judges or []))
        if results is None:
            results = await runs.store.results(run.number)
        summary = summarize(run, results, versions)
        datasets = {(ref.id, ref.version): await _dataset(runs, ref) for ref in run.datasets}
        cases = {
            item.position: datasets[item.dataset_id, item.dataset_version].cases[item.case].name
            for item in run.items
            if isinstance(item, RunItem)
        }
    except EvaluationDamaged, LookupError:
        summary, cases = None, {}
    return Latest(details(run), run.callers or [], summary, cases, run.figures)


async def conversation_of(runs: EvaluationRuns, run: Run, position: int) -> CallerConversation:
    """One conversation of a caller or a case with what each of its judges says."""
    item = run.items[position] if 0 <= position < len(run.items) else None
    if item is None:
        raise EvaluationRefused("not_found")
    refs = run.judges_of(item)
    versions = await _judges(runs, refs)
    results = {result.judge.id: result for result in await runs.store.results(run.number, position)}
    judges = [(versions[ref.id, ref.version], results.get(ref.id)) for ref in refs]
    scores = [Score(judge.name, judge.gate, result) for judge, result in judges]
    if isinstance(item, RunItem):
        dataset = await _dataset(runs, DatasetRef(id=item.dataset_id, version=item.dataset_version))
        case = dataset.cases[item.case]
        said = await _said(runs, run, position, [str(turn) for turn in case.turns])
        return CallerConversation(
            caller=case.name,
            ending=None,
            reason=item.reason,
            messages=said,
            scores=scores,
            dataset=dataset.name,
            expected=case.expected_outcome,
            expected_agent=case.expected_agent,
            dataset_id=item.dataset_id,
        )
    callers = run.callers or []
    messages = await runs.store.messages(run.number, position)
    spoken = item.channel == "voice"
    slowest = longest_wait(messages)
    scores = [
        replace(score, longest_wait=slowest) if isinstance(judge, TurnTakingJudge) else score
        for score, (judge, _) in zip(scores, judges, strict=True)
    ]
    return CallerConversation(
        caller=next(entry.name for entry in callers if entry.id == item.simulated_caller.id),
        ending=item.ending,
        reason=item.reason,
        messages=as_spoken(messages) if spoken else messages,
        scores=scores,
        caller_id=item.simulated_caller.id,
        spoken=spoken,
        recording=item.recording,
        started_at=item.started_at,
        ended_at=item.ended_at,
        answers=item.answers,
    )


async def _said(runs: EvaluationRuns, run: Run, position: int, turns: list[str]) -> list[Message]:
    """The turns of a case, each before its answer. The first answer is the greeting."""
    said: list[Message] = []
    for answer in await runs.store.answers(run.number, position):
        spoken: list[tuple[Literal["caller", "agent"], str]] = []
        if 0 < answer.turn <= len(turns):
            spoken.append(("caller", turns[answer.turn - 1]))
        spoken.extend(("agent", text) for text in answer.texts)
        for speaker, text in spoken:
            said.append(
                Message(
                    run=run.number,
                    item=position,
                    position=len(said),
                    turn=answer.turn,
                    speaker=speaker,
                    text=text,
                    at=answer.at,
                )
            )
    return said


async def _dataset(runs: EvaluationRuns, ref: DatasetRef) -> Dataset:
    version = await runs.datasets.version(ref.id, ref.version)
    content = version and version.content
    if not isinstance(content, Dataset):
        raise EvaluationDamaged
    return content


async def _judges(runs: EvaluationRuns, refs: list[JudgeRef]) -> dict[tuple[str, int], Judge]:
    found = {}
    for key in dict.fromkeys((ref.id, ref.version) for ref in refs):
        version = await runs.datasets.version(*key)
        content = version and version.content
        if not isinstance(content, ReadingJudge | SpeechJudge):
            raise EvaluationDamaged
        found[key] = content
    return found
