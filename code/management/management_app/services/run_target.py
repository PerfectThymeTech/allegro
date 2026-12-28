"""What a run tests: the person's own draft or the live version, for every page that starts one."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal
from uuid import uuid4

from fastapi import HTTPException

from management_app.adapters.draft_repository import DraftView
from management_app.adapters.test_copies import RUN_COPY_SECONDS
from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import LiveRevision, RunAgent, RunDetails, RunDraft
from management_app.models.test_session import RevisionChoice
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.judging import agents_of
from management_app.services.test_revisions import RevisionChoices, Verdict

_DRAFT: Final = RevisionChoice(kind="draft")


@dataclass(frozen=True, slots=True)
class Target:
    """What a run would test: the person's own draft or the live version."""

    kind: Literal["draft", "live"]
    id: str
    number: int
    fingerprint: str = ""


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


class RunTargets:
    """Made for one request: `session` names the draft, so no parameter could name another one."""

    def __init__(self, runs: EvaluationRuns, choices: RevisionChoices, session: str) -> None:
        self._runs, self._choices, self._session = runs, choices, session

    async def chosen(self, actor: Actor) -> tuple[Target, DraftView | None]:
        """The own draft with the exact snapshot that it identifies, or else the live version."""
        return await self.own(actor) or (await self.live(), None)

    async def own(self, actor: Actor) -> tuple[Target, DraftView] | None:
        found = await _answered(self._choices.draft(self._session)) if actor.editor else None
        if found is None:
            return None
        view, fingerprint = found
        number = view.live[0]["revisionNumber"] + 1
        return Target("draft", view.draft_id or "", number, fingerprint), view

    async def live(self) -> Target:
        live = await self._runs.live_revision()
        return Target("live", live.id, live.number)

    async def start(
        self,
        actor: Actor,
        target: Target,
        snapshot: DraftView | None,
        queue: Callable[[LiveRevision, RunDraft | None], Awaitable[RunDetails]],
    ) -> RunDetails:
        """Queue a run on the live version, or on a checked copy of the draft's snapshot."""
        if snapshot is None:
            return await queue(LiveRevision(id=target.id, number=target.number), None)
        revision, draft = await self._freeze(actor, snapshot)
        try:
            return await queue(revision, draft)
        except EvaluationRefused as refused:
            # Without an answer of the storage the run may exist, so its copy stays.
            if refused.code != "unavailable":
                with self._runs.logged("evaluation.copy"):
                    await self._choices.discard(revision.id)
            raise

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
