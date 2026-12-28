"""Run every case and caller against the person's own draft or the live version, for one page."""

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final, Literal
from uuid import uuid4

from fastapi import HTTPException

from management_app.adapters.draft_repository import DraftView
from management_app.adapters.test_copies import RUN_COPY_SECONDS
from management_app.models.evaluation import Case, EvaluationDamaged, EvaluationRefused
from management_app.models.evaluation_runs import (
    RUN_ITEMS,
    DatasetRef,
    LiveRevision,
    Run,
    RunAgent,
    RunDetails,
    RunDraft,
)
from management_app.models.test_session import RevisionChoice
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import (
    Estimate,
    EvaluationRuns,
    TextCaller,
    case_seconds,
    details,
    estimated,
)
from management_app.services.judging import agents_of
from management_app.services.quality_result import TestedDraft, result_of
from management_app.services.run_reading import CallerConversation, Latest, conversation_of
from management_app.services.test_revisions import RevisionChoices, Verdict, limited_tools

_DRAFT: Final = RevisionChoice(kind="draft")


@dataclass(frozen=True, slots=True)
class Target:
    """What a run would test: the person's own draft, or else the live version."""

    kind: Literal["draft", "live"]
    id: str
    number: int
    fingerprint: str = ""


@dataclass(frozen=True, slots=True)
class Parts:
    """What a run holds, and how much of it is left out because it isn't text."""

    datasets: list[DatasetRef]
    callers: list[TextCaller]
    cases: int
    datasets_left_out: list[str]
    callers_left_out: int
    # Can be above the limit.
    estimate: Estimate
    # The names of current datasets that can't be read. With one of them no run can start.
    unread: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class QualityOverview:
    target: Target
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

    @property
    def open_run(self) -> bool:
        """Whether a run of either page waits or goes on."""
        return self.busy is not None


async def _answered[T](call: Awaitable[T]) -> T:
    """The draft's answer, or a refusal with a fixed code."""
    try:
        return await call
    except HTTPException as error:
        code: Literal["forbidden", "unavailable"] = (
            "forbidden" if error.status_code in {401, 403} else "unavailable"
        )
    except PermissionError:
        code = "forbidden"
    except Exception:
        code = "unavailable"
    raise EvaluationRefused(code)


def _refusal(verdict: Verdict) -> EvaluationRefused:
    if verdict.status == 403:
        return EvaluationRefused("forbidden")
    if verdict.reason == "test_not_found":
        return EvaluationRefused("conflict")
    if verdict.reason == "test_content_rejected":
        return EvaluationRefused("invalid", tuple(("draft", text) for text in verdict.problems))
    return EvaluationRefused("unavailable")


class QualityRuns:
    """Made for one request: `session` names the draft, so no parameter could name another one."""

    def __init__(self, runs: EvaluationRuns, choices: RevisionChoices, session: str) -> None:
        self._runs, self._choices, self._session = runs, choices, session

    async def overview(self, actor: Actor, known: Latest | None = None) -> QualityOverview:
        """All that the page shows. A `known` result with all its scores isn't counted again."""
        self._runs.require_reader(actor)
        target, draft = await self._target(actor)
        # First what goes on and what came out, so that both show whatever the next run misses.
        going_on = await self._runs.store.open_long_run()
        tested = TestedDraft(actor.key, draft.created, target.fingerprint) if draft else target.id
        result = await result_of(self._runs, tested, known)
        shown = going_on is not None and going_on.quality and self._runs.readable(actor, going_on)
        return QualityOverview(
            target=target,
            parts=await self._parts(),
            going_on=details(going_on) if going_on and shown else None,
            busy=None if going_on is None else "quality" if going_on.quality else "callers",
            latest=result.latest,
            outdated=result.outdated,
            limited=limited_tools(draft.graph, draft.live[0]) if draft else [],
        )

    async def start(self, actor: Actor, target: Target, total: int) -> RunDetails:
        """Queue all of it, unless the target or the total isn't the one that the editor saw."""
        self._runs.require_editor(actor)
        parts = await self._parts()
        if parts.unread:
            raise EvaluationRefused("unavailable")
        # The store decides whether a run can start. Check here before preparing a copy.
        busy = await self._runs.store.open_long_run()
        current, snapshot = await self._target(actor)
        if (current, parts.estimate.conversations) != (target, total):
            raise EvaluationRefused("conflict")
        if total > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        if not total:
            raise EvaluationRefused("invalid", (("run", "empty"),))
        if busy is not None:
            raise EvaluationRefused("conflict")
        if snapshot is None:
            live = LiveRevision(id=target.id, number=target.number)
            return await self._queue(actor, parts, live, None)
        revision, draft = await self._freeze(actor, snapshot)
        try:
            return await self._queue(actor, parts, revision, draft)
        except EvaluationRefused as refused:
            # Without an answer of the storage the run may exist, so its copy stays.
            if refused.code != "unavailable":
                with self._runs.logged("evaluation.copy"):
                    await self._choices.discard(revision.id)
            raise

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        self._runs.require_editor(actor)
        await self._found(actor, number)
        return await self._runs.cancel(actor, number)

    async def conversation(self, actor: Actor, number: int, position: int) -> CallerConversation:
        return await conversation_of(self._runs, await self._found(actor, number), position)

    async def _found(self, actor: Actor, number: int) -> Run:
        run = await self._runs.found(actor, number)
        if not run.quality:
            raise EvaluationRefused("not_found")
        return run

    async def _target(self, actor: Actor) -> tuple[Target, DraftView | None]:
        """The target and, for a draft, the exact snapshot that it identifies."""
        found = await _answered(self._choices.draft(self._session)) if actor.editor else None
        if found is not None:
            view, fingerprint = found
            number = view.live[0]["revisionNumber"] + 1
            target = Target("draft", view.draft_id or "", number, fingerprint)
            return target, view
        live = await self._runs.live_revision()
        return Target("live", live.id, live.number), None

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
        callers, callers_left_out = await self._runs.text_callers()
        return Parts(
            datasets=found,
            callers=callers,
            cases=len(seconds),
            datasets_left_out=excluded,
            callers_left_out=callers_left_out,
            estimate=estimated(seconds + [caller.seconds for caller in callers]),
            unread=unread,
        )

    async def _cases(self, dataset: DatasetRef) -> list[Case] | str:
        try:
            return await self._runs.read_cases(dataset, quality=True)
        except EvaluationDamaged:
            return "not_found"

    async def _freeze(self, actor: Actor, snapshot: DraftView) -> tuple[LiveRevision, RunDraft]:
        """Check the draft as Test Lab does, record the decision and store the copy."""
        verdict = await _answered(
            self._choices.check(
                _DRAFT,
                application=False,
                editor=True,
                session=self._session,
                copy_seconds=RUN_COPY_SECONDS,
                snapshot=snapshot,
            )
        )
        await _answered(self._choices.record(verdict, _DRAFT, actor.key, str(uuid4())))
        if verdict.named is None or verdict.copy is None:
            raise _refusal(verdict)
        await _answered(self._choices.freeze(verdict.copy, self._session))
        content = verdict.copy["revision"]
        return LiveRevision(id=verdict.named.id, number=content["revisionNumber"]), RunDraft(
            fingerprint=verdict.named.fingerprint,
            expires_at=datetime.fromisoformat(verdict.copy["expiresAt"]),
            agents=[
                RunAgent.model_validate(found | {"role": agent["role"]})
                for found, agent in zip(agents_of(content), content["agents"], strict=True)
            ],
        )

    async def _queue(
        self, actor: Actor, parts: Parts, revision: LiveRevision, draft: RunDraft | None
    ) -> RunDetails:
        return await self._runs.start(
            actor,
            [(ref.id, ref.version) for ref in parts.datasets],
            conversations=1 if parts.callers else None,
            total=parts.estimate.conversations,
            quality=True,
            revision=revision,
            draft=draft,
        )
