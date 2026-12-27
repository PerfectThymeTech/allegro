"""What the page of simulated callers needs to run them all and to show what came out."""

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
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import (
    Estimate,
    EvaluationRuns,
    TextCaller,
    details,
    estimated,
)
from management_app.services.run_summary import RunSummary, summarize


@dataclass(frozen=True, slots=True)
class Latest:
    """The newest run with callers that ended."""

    run: RunDetails
    callers: list[RunCaller]
    # None when a part of it can't be read, so that nothing looks like a verdict.
    summary: RunSummary | None


@dataclass(frozen=True, slots=True)
class Overview:
    callers: list[TextCaller]
    # The enabled callers that a run leaves out, because they speak.
    left_out: int
    # The run that waits or goes on.
    going_on: RunDetails | None
    latest: Latest | None

    def estimate(self, conversations: int) -> Estimate:
        """The next run with this number of conversations for each caller, even if it's too many."""
        return estimated([caller.seconds for caller in self.callers] * conversations)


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


class CallerRuns:
    def __init__(self, runs: EvaluationRuns) -> None:
        self._runs = runs

    async def overview(self, actor: Actor, known: Latest | None = None) -> Overview:
        """All that both cards show. A `known` result with all its scores isn't counted again."""
        self._runs.require_reader(actor)
        callers, left_out = await self._runs.text_callers()
        found = await self._runs.store.caller_runs()
        going_on = next((run for run in found if run.ended_at is None), None)
        ended = next((run for run in found if run.ended_at is not None), None)
        latest = await self._latest(ended, known) if ended else None
        return Overview(callers, left_out, details(going_on) if going_on else None, latest)

    async def start(self, actor: Actor, conversations: int, total: int) -> RunDetails:
        """Queue every text caller, unless the total isn't the one that the editor saw."""
        return await self._runs.start(actor, conversations=conversations, total=total)

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        self._runs.require_editor(actor)
        await self._found(number)
        return await self._runs.cancel(actor, number)

    async def conversation(self, actor: Actor, number: int, position: int) -> CallerConversation:
        """One conversation of a caller with what each of its judges says."""
        self._runs.require_reader(actor)
        run, callers = await self._found(number)
        item = run.items[position] if 0 <= position < len(run.items) else None
        if not isinstance(item, CallerItem):
            raise EvaluationRefused("not_found")
        refs = run.judges_of(item)
        versions = await self._judges(refs)
        results = {
            result.judge.id: result for result in await self._runs.store.results(number, position)
        }
        return CallerConversation(
            caller=next(entry.name for entry in callers if entry.id == item.simulated_caller.id),
            ending=item.ending,
            reason=item.reason,
            messages=await self._runs.store.messages(number, position),
            scores=[
                Score(judge.name, judge.gate, results.get(ref.id))
                for ref in refs
                for judge in [versions[ref.id, ref.version]]
            ],
        )

    async def _found(self, number: int) -> tuple[Run, list[RunCaller]]:
        """A run and its callers. One of datasets only isn't found here."""
        found = await self._runs.store.run(number)
        if found is None or found[0].callers is None:
            raise EvaluationRefused("not_found")
        return found[0], found[0].callers

    async def _latest(self, run: Run, known: Latest | None) -> Latest:
        if known and known.run.number == run.number and known.summary and known.summary.scored:
            return known
        try:
            refs = [ref for caller in run.callers or [] for ref in caller.judges]
            versions = await self._judges(refs + (run.judges or []))
            summary = summarize(run, await self._runs.store.results(run.number), versions)
        except EvaluationDamaged:
            summary = None
        return Latest(details(run), run.callers or [], summary)

    async def _judges(self, refs: list[JudgeRef]) -> dict[tuple[str, int], Judge]:
        found = {}
        for key in dict.fromkeys((ref.id, ref.version) for ref in refs):
            version = await self._runs.datasets.version(*key)
            content = version and version.content
            if not isinstance(content, ModelJudge | HandoverJudge | ToolUseJudge):
                raise EvaluationDamaged
            found[key] = content
        return found
