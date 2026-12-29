"""What the page of simulated callers needs to run them all and to show what came out."""

from dataclasses import dataclass

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import Run, RunDetails
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import (
    Estimate,
    EvaluationRuns,
    PlannedCaller,
    details,
    estimated,
)
from management_app.services.run_reading import (
    CallerConversation,
    Latest,
    Score,
    conversation_of,
    latest_of,
)

__all__ = ["CallerConversation", "CallerRuns", "Latest", "Overview", "Score"]


@dataclass(frozen=True, slots=True)
class Overview:
    callers: list[PlannedCaller]
    # The enabled callers that a run leaves out, because they speak.
    left_out: int
    # The run that waits or goes on.
    going_on: RunDetails | None
    # A Quality run goes on, so none can start here.
    quality_goes_on: bool
    latest: Latest | None

    @property
    def open_run(self) -> bool:
        """Whether a run of either page waits or goes on."""
        return self.going_on is not None or self.quality_goes_on

    def estimate(self, conversations: int) -> Estimate:
        """The next run with this number of conversations for each caller, even if it's too many."""
        return estimated([caller.seconds for caller in self.callers] * conversations)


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
        latest = await latest_of(self._runs, ended, known) if ended else None
        other = None if going_on else await self._runs.store.open_long_run()
        return Overview(
            callers, left_out, details(going_on) if going_on else None, bool(other), latest
        )

    async def start(self, actor: Actor, conversations: int, total: int) -> RunDetails:
        """Queue every text caller, unless the total isn't the one that the editor saw."""
        return await self._runs.start(actor, conversations=conversations, total=total)

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        self._runs.require_editor(actor)
        await self._found(actor, number)
        return await self._runs.cancel(actor, number)

    async def conversation(self, actor: Actor, number: int, position: int) -> CallerConversation:
        return await conversation_of(self._runs, await self._found(actor, number), position)

    async def _found(self, actor: Actor, number: int) -> Run:
        """A run with callers. A Quality run or one of datasets only isn't found here."""
        run = await self._runs.found(actor, number)
        if run.callers is None or run.quality:
            raise EvaluationRefused("not_found")
        return run
