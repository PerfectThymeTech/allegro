"""Run one case of a dataset against the person's own draft or the live version.

The mark of such a run keeps it out of the Quality result. Any run that isn't a single run of this
person doesn't exist here.
"""

from dataclasses import dataclass
from functools import partial
from typing import Literal

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import (
    DatasetRef,
    LiveRevision,
    Run,
    RunDetails,
    RunDraft,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns, details
from management_app.services.run_reading import (
    CallerConversation,
    Latest,
    conversation_of,
    latest_of,
)
from management_app.services.run_target import RunTargets, Target
from management_app.services.test_revisions import RevisionChoices, limited_tools


@dataclass(frozen=True, slots=True)
class DatasetCase:
    """A case by its place in this version of the dataset, from 0."""

    dataset: DatasetRef
    place: int


@dataclass(frozen=True, slots=True)
class SingleOverview:
    draft: Target | None
    live: Target
    # The newest single run of this case: it waits or goes on, or else it is `latest`.
    going_on: RunDetails | None
    latest: Latest | None
    # The own draft no longer has the content that `latest` tested.
    outdated: bool
    # The tools of the draft that a run can't use, because the live version doesn't allow them.
    limited: list[str]

    @property
    def open_run(self) -> bool:
        return self.going_on is not None


def _conflict(cause: Literal["run", "dataset", "target"]) -> EvaluationRefused:
    return EvaluationRefused("conflict", ((cause, "open" if cause == "run" else "changed"),))


class SingleRuns:
    """Made for one request and one case: `session` names the draft, so no parameter could."""

    def __init__(
        self, runs: EvaluationRuns, choices: RevisionChoices, session: str, case: DatasetCase
    ) -> None:
        self._runs, self._targets, self._case = runs, RunTargets(runs, choices, session), case

    async def overview(self, actor: Actor, known: Latest | None = None) -> SingleOverview:
        """What can be tested, and the newest single run that this person started for the case."""
        self._runs.require_editor(actor)
        own = await self._targets.own(actor)
        live = await self._targets.live()
        run = await self._runs.store.single_run(actor.key, self._case.dataset, self._case.place)
        ended = run is not None and run.ended_at is not None
        tested = run.draft if run and ended else None
        return SingleOverview(
            draft=own[0] if own else None,
            live=live,
            going_on=details(run) if run and not ended else None,
            latest=await latest_of(self._runs, run, known) if run and ended else None,
            outdated=bool(tested and (own is None or own[0].fingerprint != tested.fingerprint)),
            limited=limited_tools(own[1].graph, own[1].live[0]) if own else [],
        )

    async def start(self, actor: Actor, target: Target) -> RunDetails:
        """Queue the case, unless something isn't as the editor saw it. A conflict names what."""
        self._runs.require_editor(actor)
        dataset = self._case.dataset
        found = await self._runs.datasets.item(dataset.id)
        if found is None or found[0].archived or found[0].latest_version != dataset.version:
            raise _conflict("dataset")
        # The store decides whether a run can start. Check here before preparing a copy.
        if await self._runs.store.open_single_run(actor.key) is not None:
            raise _conflict("run")
        own = await self._targets.own(actor) if target.kind == "draft" else None
        if target != (own[0] if own else await self._targets.live()):
            raise _conflict("target")
        try:
            return await self._targets.start(
                actor, target, own[1] if own else None, partial(self._queue, actor)
            )
        except EvaluationRefused as refused:
            # Without a cause, the draft or the live version changed after the check above.
            if refused.code == "conflict" and not refused.problems:
                raise _conflict("target") from None
            raise

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        await self._found(actor, number)
        return await self._runs.cancel(actor, number)

    async def conversation(self, actor: Actor, number: int, position: int) -> CallerConversation:
        return await conversation_of(self._runs, await self._found(actor, number), position)

    async def _found(self, actor: Actor, number: int) -> Run:
        self._runs.require_editor(actor)
        run = await self._runs.found(actor, number)
        if run.purpose != "single" or run.started_by != actor.key:
            raise EvaluationRefused("not_found")
        return run

    async def _queue(
        self, actor: Actor, revision: LiveRevision, draft: RunDraft | None
    ) -> RunDetails:
        dataset = self._case.dataset
        return await self._runs.start(
            actor,
            [(dataset.id, dataset.version)],
            purpose="single",
            case=self._case.place,
            revision=revision,
            draft=draft,
        )
