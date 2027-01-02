"""Run every case and caller against the person's own draft or the live version, for one page."""

import asyncio
import heapq
from dataclasses import dataclass, field, replace
from functools import partial
from typing import Literal

from management_app.models.evaluation import Case, EvaluationDamaged, EvaluationRefused
from management_app.models.evaluation_runs import (
    RUN_CALLS,
    RUN_ITEMS,
    DatasetRef,
    LiveRevision,
    Run,
    RunDetails,
    RunDraft,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import (
    Estimate,
    EvaluationRuns,
    PlannedCaller,
    case_seconds,
    deletable,
    details,
    estimated,
)
from management_app.services.quality_comparison import (
    READ_SECONDS,
    Comparison,
    EarlierTimes,
    compared,
    earlier_times,
    live_times,
)
from management_app.services.quality_result import QualityResult, TestedDraft, result_of
from management_app.services.run_reading import CallerConversation, Latest, conversation_of
from management_app.services.run_target import RunTargets, Target
from management_app.services.test_revisions import RevisionChoices, limited_tools


@dataclass(frozen=True, slots=True)
class Parts:
    """What a run holds, and how much of it is left out."""

    datasets: list[DatasetRef]
    callers: list[PlannedCaller]
    cases: int
    datasets_left_out: list[str]
    callers_left_out: int
    # Can be above the limit.
    estimate: Estimate
    # The names of current datasets that can't be read. With one of them no run can start.
    unread: list[str] = field(default_factory=list)
    # The callers that a run calls, in this order.
    voices: list[PlannedCaller] = field(default_factory=list)

    def call_seconds(self, at_once: int) -> int:
        """What the calls take at most: each one follows the call that ends first."""
        ends = [0] * at_once
        for caller in self.voices:
            heapq.heapreplace(ends, ends[0] + caller.seconds)
        return max(ends)

    @property
    def unjudged(self) -> list[str]:
        """The names of the callers whose calls get no verdict."""
        return [caller.entry.name for caller in self.voices if caller.unjudged]


@dataclass(frozen=True, slots=True)
class Trend:
    """What the last finished runs stored, oldest first. The two can come from other runs."""

    pass_rates: list[int]
    # In milliseconds.
    response_times: list[int]


@dataclass(frozen=True, slots=True)
class QualityOverview:
    # What the page shows and would run: `draft` or `live`.
    target: Target
    # The person's own draft, if there is one, and the live version.
    draft: Target | None
    live: Target
    parts: Parts
    # The Quality run that waits or goes on, if this person may read it.
    going_on: RunDetails | None
    # The page whose run keeps another one from starting.
    busy: Literal["callers", "quality"] | None
    latest: Latest | None
    # The draft has other content than the one that `latest` tested.
    outdated: bool
    # The tools of the draft that a run can't use, because the live version doesn't allow them.
    limited: list[str]
    # How the failures of the draft compare with the live version, if there is a result to list.
    comparison: Comparison | None = None
    # None without a finished result, or when it can't be read.
    trend: Trend | None = None
    # What the times to the answer are compared with. None without one, or when it can't be read.
    earlier: EarlierTimes | None = None
    # What the reader may delete now: the ID that the recordings of `latest` share.
    deletable: str | None = None

    @property
    def open_run(self) -> bool:
        """Whether a run of either page waits or goes on."""
        return self.busy is not None


class QualityRuns:
    """Made for one request: `session` names the draft, so no parameter could name another one.

    With the `wish` for the live version it shows that one, also to somebody with a draft.
    """

    def __init__(
        self,
        runs: EvaluationRuns,
        choices: RevisionChoices,
        session: str,
        wish: Literal["draft", "live"] = "draft",
    ) -> None:
        self._runs, self._targets = runs, RunTargets(runs, choices, session)
        self._wish = wish

    async def overview(self, actor: Actor, known: QualityOverview | None = None) -> QualityOverview:
        """All that the page shows. What is scored in the `known` answer isn't counted again."""
        self._runs.require_reader(actor)
        own = await self._targets.own(actor)
        live = await self._targets.live()
        target, draft = own if own and self._wish == "draft" else (live, None)
        # First what goes on and what came out, so that both show whatever the next run misses.
        going_on = await self._runs.store.open_long_run()
        tested = TestedDraft(actor.key, draft.created, target.fingerprint) if draft else target.id
        result = await result_of(self._runs, tested, known.latest if known else None)
        shown = going_on is not None and going_on.quality and self._runs.readable(actor, going_on)
        parts, comparison, trend, earlier = await asyncio.gather(
            self._parts(),
            self._comparison(target, live, result, known),
            self._trend(actor.key if draft else "", result.latest, known),
            self._earlier(target, result.latest, known),
        )
        return QualityOverview(
            target=target,
            parts=parts,
            going_on=details(going_on) if going_on and shown else None,
            busy=None if going_on is None else "quality" if going_on.quality else "callers",
            latest=result.latest,
            outdated=result.outdated,
            limited=limited_tools(draft.graph, draft.live[0]) if draft else [],
            comparison=comparison,
            trend=trend,
            earlier=live_times(comparison) if draft else earlier,
            draft=own[0] if own else None,
            live=live,
            deletable=deletable(result.stored, actor) if result.stored else None,
        )

    async def _comparison(
        self, target: Target, live: Target, result: QualityResult, known: QualityOverview | None
    ) -> Comparison | None:
        """The live side is kept while the same version is live and no newer run of it finished."""
        listed = result.state not in {"none", "going_on", "damaged"}
        if target.kind == "live" or result.latest is None or not listed:
            return None
        kept = known.comparison.live if known and known.comparison else None
        same = kept and kept.latest.run.revision_id == live.id
        return await compared(self._runs, result.latest, live.id, kept if same else None)

    async def _trend(
        self, reader: str, latest: Latest | None, known: QualityOverview | None
    ) -> Trend | None:
        """The lines up to the shown run. A slow or broken storage never holds up the page."""
        if latest is None or latest.run.state != "finished":
            return None
        if latest.summary is None or not latest.summary.scored:
            return None
        if known and known.trend and known.latest is latest:
            return known.trend
        try:
            async with asyncio.timeout(READ_SECONDS):
                return Trend(*await self._runs.store.trend(latest.run.number, reader))
        except Exception:
            return None

    async def _earlier(
        self, target: Target, latest: Latest | None, known: QualityOverview | None
    ) -> EarlierTimes | None:
        """For the live version, the run before the shown one, if that has times to compare."""
        if target.kind != "live" or latest is None:
            return None
        if latest.figures is None or latest.figures.answers is None:
            return None
        if known and known.earlier and known.latest is latest:
            return known.earlier
        return await earlier_times(self._runs, latest)

    async def recordable(self, actor: Actor) -> bool:
        """Whether a page can offer to record the calls of the next run."""
        self._runs.require_editor(actor)
        return await self._runs.recordable()

    async def start(
        self,
        actor: Actor,
        target: Target,
        total: int,
        *,
        record: bool = False,
        at_once: int = 1,
    ) -> RunDetails:
        """Queue all of it, unless the target or the total isn't the one that the editor saw.

        It holds up to `at_once` calls at the same time. With `record` they are recorded, as long
        as that is possible.
        """
        self._runs.require_editor(actor)
        parts = await self._parts()
        if parts.unread:
            raise EvaluationRefused("unavailable")
        # The store decides whether a run can start. Check here before preparing a copy.
        busy = await self._runs.store.open_long_run()
        own = await self._targets.own(actor) if target.kind == "draft" else None
        current, snapshot = own or (await self._targets.live(), None)
        if (current, parts.estimate.conversations) != (target, total):
            raise EvaluationRefused("conflict")
        if total > RUN_ITEMS or len(parts.voices) > RUN_CALLS:
            raise EvaluationRefused("limit_reached")
        if not total:
            raise EvaluationRefused("invalid", (("run", "empty"),))
        if busy is not None:
            raise EvaluationRefused("conflict")
        return await self._targets.start(
            actor, target, snapshot, partial(self._queue, actor, parts, record, at_once)
        )

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        self._runs.require_editor(actor)
        # Nothing is read before, so a slow storage doesn't keep a call going.
        return await self._runs.cancel(actor, number, quality=True)

    async def conversation(self, actor: Actor, number: int, position: int) -> CallerConversation:
        return await conversation_of(self._runs, await self._found(actor, number), position)

    async def _found(self, actor: Actor, number: int) -> Run:
        run = await self._runs.found(actor, number)
        if not run.quality:
            raise EvaluationRefused("not_found")
        return run

    async def _parts(self) -> Parts:
        gate = [
            item
            for item in await self._runs.datasets.items("dataset")
            if item.summary["intendedUse"] == "quality_gate" and not item.archived
        ]
        refs = [DatasetRef(id=item.id, version=item.latest_version) for item in gate]
        read = await asyncio.gather(*(self._cases(ref) for ref in refs))
        found: list[DatasetRef] = []
        excluded: list[str] = []
        unread: list[str] = []
        seconds: list[int] = []
        for item, ref, cases in zip(gate, refs, read, strict=True):
            if isinstance(cases, str):
                if cases == "archived":
                    continue
                (excluded if cases == "empty" else unread).append(item.summary["name"])
                continue
            text = [case for case in cases if case.channel != "voice"]
            if text:
                found.append(ref)
                seconds.extend(case_seconds(case) for case in text)
            else:
                excluded.append(item.summary["name"])
        callers, voices, both = await self._runs.callers()
        texts = estimated(seconds + [caller.seconds for caller in callers])
        return Parts(
            datasets=found,
            callers=callers,
            cases=len(seconds),
            datasets_left_out=excluded,
            callers_left_out=both,
            estimate=replace(
                texts,
                conversations=texts.conversations + len(voices),
                # With one call after the other.
                seconds=texts.seconds + sum(caller.seconds for caller in voices),
            ),
            unread=unread,
            voices=voices,
        )

    async def _cases(self, dataset: DatasetRef) -> list[Case] | str:
        try:
            return await self._runs.read_cases(dataset, quality=True)
        except EvaluationDamaged:
            return "not_found"

    async def _queue(
        self,
        actor: Actor,
        parts: Parts,
        record: bool,
        at_once: int,
        revision: LiveRevision,
        draft: RunDraft | None,
    ) -> RunDetails:
        return await self._runs.start(
            actor,
            [(ref.id, ref.version) for ref in parts.datasets],
            conversations=1 if parts.callers else None,
            calls=bool(parts.voices),
            total=parts.estimate.conversations,
            purpose="quality",
            revision=revision,
            draft=draft,
            record=record,
            at_once=at_once,
        )
