"""The one answer to what the Quality page says about a draft, a version or a dataset.

What passed is decided in `run_summary`. Here is only which run counts and what that means.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from management_app.models.evaluation_runs import Run
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.notifications import Sender, send_quality_run
from management_app.services.run_reading import Latest, latest_of

QualityState = Literal[
    "none", "going_on", "damaged", "scoring", "outdated", "passed", "failed", "no_verdict"
]


@dataclass(frozen=True, slots=True)
class TestedDraft:
    """A draft whose owner is known already."""

    __test__ = False  # Not a test class, whatever its name says to pytest.

    account: str
    created: datetime | None
    fingerprint: str


@dataclass(frozen=True, slots=True)
class QualityResult:
    # The newest Quality run of the target, whether or not it has ended.
    latest: Latest | None = None
    # The draft has other content than the one that `latest` tested.
    outdated: bool = False
    # The stored run of `latest`.
    stored: Run | None = field(default=None, repr=False)

    @property
    def state(self) -> QualityState:
        """The first match wins."""
        if self.latest is None:
            return "none"
        verdict = self.latest.summary.verdict if self.latest.summary else None
        if self.latest.run.ended_at is None:
            return "going_on"
        if verdict is None:
            return "damaged"
        if verdict == "cancelled" or verdict == "stopped":
            return "none"
        if verdict == "scoring":
            return "scoring"
        return "outdated" if self.outdated else verdict

    @property
    def unchecked(self) -> bool:
        """The run passed, but a limit that blocks a release had too few answers or no times."""
        summary = self.latest.summary if self.latest else None
        return self.state == "passed" and summary is not None and summary.unchecked

    @property
    def stopped(self) -> str | None:
        """Why the run stopped on its own."""
        summary = self.latest.summary if self.latest else None
        if self.latest is None or summary is None or summary.verdict != "stopped":
            return None
        return self.latest.run.reason

    @property
    def share(self) -> tuple[int, int] | None:
        """The conversations that passed and that ended, for a verdict about them."""
        if self.state not in {"passed", "failed"} or not self.latest or not self.latest.summary:
            return None
        share = self.latest.summary.share
        # A missed limit can fail a run in which no conversation counts.
        return share if share[1] else None


@dataclass(frozen=True, slots=True)
class DatasetResult:
    """The newest finished run of a dataset; without `share` its result can't be shown."""

    state: Literal["scored", "scoring", "damaged"]
    version: int
    share: tuple[int, int] | None
    draft: bool
    revision_number: int


async def result_of(
    runs: EvaluationRuns, target: TestedDraft | str, known: Latest | None = None
) -> QualityResult:
    """The answer for a draft, or for the version with this ID.

    Whoever asks has checked that the person may read it. A `known` result with all its scores
    isn't counted again.
    """
    if isinstance(target, str):
        newest = await runs.store.revision_run(target)
        return await _result(runs, newest, known)
    newest = await runs.store.draft_run(target.account)
    if newest is not None and target.created is not None and newest.started_at < target.created:
        newest = None  # It tested an earlier draft.
    outdated = bool(newest and newest.draft and newest.draft.fingerprint != target.fingerprint)
    return await _result(runs, newest, known, outdated)


async def _result(
    runs: EvaluationRuns, newest: Run | None, known: Latest | None, outdated: bool = False
) -> QualityResult:
    if newest is None:
        return QualityResult()
    return QualityResult(await latest_of(runs, newest, known), outdated, newest)


async def tell_starter(sender: Sender, runs: EvaluationRuns, run: Run) -> None:
    """Send the result of a run that has all its scores, or why it stopped."""
    outcome = run.reason or QualityResult(await latest_of(runs, run, None)).state
    send_quality_run(sender, run, outcome)


async def live_result(runs: EvaluationRuns, actor: Actor) -> tuple[int, QualityResult]:
    """The number of the live version and its result, for an editor or a tester."""
    runs.require_reader(actor)
    live = await runs.live_revision()
    return live.number, await result_of(runs, live.id)


async def dataset_result(
    runs: EvaluationRuns, actor: Actor, dataset_id: str
) -> DatasetResult | None:
    """The last result of a dataset that this person may read, or None if it has none."""
    runs.require_reader(actor)
    run = await runs.store.dataset_run(dataset_id, reader=actor.key if actor.editor else "")
    if run is None:
        return None
    version = next(ref.version for ref in run.datasets if ref.id == dataset_id)
    summary = (await latest_of(runs, run, None)).summary
    share = summary.datasets.get((dataset_id, version)) if summary and summary.scored else None
    return DatasetResult(
        state="damaged" if summary is None else "scored" if summary.scored else "scoring",
        version=version,
        share=share,
        draft=run.draft is not None,
        revision_number=run.revision_number,
    )
