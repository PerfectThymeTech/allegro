"""Start, cancel and read evaluation runs.

Every operation checks the role before it reads. A refusal carries a fixed code and at most the ID
and number of a dataset version. Results name who started a run, but never show the user's ID.
"""

import asyncio
import math
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final

from pydantic import ValidationError

from management_app.adapters.configuration_repository import Publication
from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import Case, Dataset, EvaluationRefused, Problem
from management_app.models.evaluation_runs import (
    RUN_ITEMS,
    RUNNING_ITEMS,
    Answer,
    Counts,
    DatasetRef,
    LiveRevision,
    Run,
    RunDetails,
    RunInfo,
    RunItem,
)
from management_app.services.evaluation import Actor

# A rough constant between the target for a greeting and the time limit for the work of a turn.
TURN_SECONDS: Final = 10

Datasets = Sequence[tuple[str, int]]


@dataclass(frozen=True, slots=True)
class Estimate:
    conversations: int
    seconds: int


def _details(run: Run) -> RunDetails:
    return RunDetails(**{name: getattr(run, name) for name in RunDetails.model_fields})


def _now() -> datetime:
    return datetime.now(UTC)


class EvaluationRuns:
    def __init__(
        self,
        datasets: EvaluationStore,
        store: EvaluationRunStore,
        read_active: Callable[[], Awaitable[Publication | None]],
        *,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._datasets, self._store = datasets, store
        self._read_active, self._clock = read_active, clock
        # Every change of a run takes it, so no turn starts after a cancel has returned.
        self._changes = asyncio.Lock()

    async def estimate(self, actor: Actor, datasets: Datasets) -> Estimate:
        """The number of conversations and roughly how long they take."""
        self._require_reader(actor)
        found = await self._cases(datasets)
        turns = [1 + len(case.turns) for _, cases in found for case in cases]
        return Estimate(len(turns), math.ceil(sum(turns) * TURN_SECONDS / RUNNING_ITEMS))

    async def start(self, actor: Actor, datasets: Datasets) -> RunDetails:
        """Queue a run with one item per case of these dataset versions."""
        self._require_editor(actor)
        found = await self._cases(datasets)
        chosen = [
            (dataset, position) for dataset, cases in found for position, _ in enumerate(cases)
        ]
        items = [
            RunItem(
                position=position,
                dataset_id=dataset.id,
                dataset_version=dataset.version,
                case=case,
            )
            for position, (dataset, case) in enumerate(chosen)
        ]
        async with self._changes:
            revision = await self._live_revision()
            moment = self._clock()

            def build(number: int) -> Run:
                return Run(
                    id=f"run-{number}",
                    number=number,
                    state="waiting",
                    revision_id=revision.id,
                    revision_number=revision.number,
                    datasets=[dataset for dataset, _ in found],
                    started_at=moment,
                    started_by=actor.key,
                    started_by_name=actor.name,
                    counts=Counts.of(items),
                    items=items,
                )

            return _details(await self._settled(await self._store.start(build)))

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        """Cancel the waiting items at once; running ones end after their current turn."""
        self._require_editor(actor)

        def cancelled(run: Run) -> Run:
            if run.state not in {"waiting", "active"}:
                return run
            moment = self._clock()
            items = [
                item.model_copy(update={"state": "cancelled", "ended_at": moment})
                if item.state == "waiting"
                else item
                for item in run.items
            ]
            running = any(item.state == "running" for item in items)
            return run.changed(
                state="cancelled",
                cancelled_at=moment,
                cancelled_by=actor.key,
                ended_at=None if running else moment,
                items=items,
            )

        async with self._changes:
            run = await self._store.change(number, cancelled)
            return _details(await self._settled(run))

    async def runs(self, actor: Actor) -> list[RunInfo]:
        """The newest runs with their counts, newest first."""
        self._require_reader(actor)
        return await self._store.runs()

    async def run(self, actor: Actor, number: int) -> RunDetails:
        self._require_reader(actor)
        return _details(await self._found(number))

    async def answers(self, actor: Actor, number: int, item: int) -> list[Answer]:
        """The answers of one item in the order of its turns."""
        self._require_reader(actor)
        run = await self._found(number)
        if not 0 <= item < len(run.items):
            raise EvaluationRefused("not_found")
        return await self._store.answers(number, item)

    @staticmethod
    def _require_reader(actor: Actor) -> None:
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")

    @staticmethod
    def _require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    async def _found(self, number: int) -> Run:
        found = await self._store.run(number)
        if found is None:
            raise EvaluationRefused("not_found")
        return found[0]

    async def _settled(self, run: Run) -> Run:
        """The change is stored already, so a missing audit record is only written later."""
        with suppress(EvaluationRefused):
            return await self._store.settle(run)
        return run

    async def _live_revision(self) -> LiveRevision:
        try:
            active = await self._read_active()
            if active is not None:
                document, _ = active
                return LiveRevision(id=document["id"], number=document["revisionNumber"])
        except Exception:
            raise EvaluationRefused("unavailable") from None
        raise EvaluationRefused("unavailable")

    async def _cases(self, datasets: Datasets) -> list[tuple[DatasetRef, list[Case]]]:
        """The cases of every dataset version, or a refusal that names each one at fault."""
        if not datasets:
            raise EvaluationRefused("invalid", (("datasets", "empty"),))
        # Every dataset version needs a case, so more versions can't fit either.
        if len(datasets) > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        problems: list[Problem] = []
        found: list[tuple[DatasetRef, list[Case]]] = []
        seen: set[tuple[str, int]] = set()
        for index, (dataset_id, version) in enumerate(datasets):
            try:
                dataset = DatasetRef(id=dataset_id, version=version)
            except ValidationError:
                # A malformed ID could hold any text, so only its position is named.
                problems.append((f"datasets.{index}", "not_found"))
                continue
            path = f"{dataset.id}-v{dataset.version}"
            if (dataset.id, dataset.version) in seen:
                problems.append((path, "duplicate"))
                continue
            seen.add((dataset.id, dataset.version))
            cases = await self._read_cases(dataset)
            if isinstance(cases, str):
                problems.append((path, cases))
            else:
                found.append((dataset, cases))
        if problems:
            raise EvaluationRefused("invalid", tuple(problems))
        if sum(len(cases) for _, cases in found) > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        return found

    async def _read_cases(self, dataset: DatasetRef) -> list[Case] | str:
        """The cases, or the code of what is wrong with this version."""
        item = await self._datasets.item(dataset.id)
        if item is None:
            return "not_found"
        if item[0].archived:
            return "archived"
        version = await self._datasets.version(dataset.id, dataset.version)
        if version is None or not isinstance(version.content, Dataset):
            return "not_found"
        if not version.content.cases:
            return "empty"
        if any(case.channel == "voice" for case in version.content.cases):
            return "voice_only"
        return version.content.cases
