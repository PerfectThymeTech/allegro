"""Evaluation runs, their answers and their audit records in Azure Cosmos DB.

A run is one document, replaced only on condition of its ETag. The counter changes in the same
batch as a new run, so numbers and limits also hold when two instances overlap. Every fault becomes
the fixed code `unavailable`, so no storage detail reaches a caller. A document that can't be read
is an `EvaluationDamaged` with the same code.
"""

import asyncio
from collections.abc import AsyncIterable, Awaitable, Callable
from contextlib import AbstractContextManager, nullcontext, suppress
from datetime import UTC, datetime
from functools import partial
from typing import Any, Final, Literal

from azure.cosmos.exceptions import CosmosBatchOperationError, CosmosHttpResponseError
from pydantic import AwareDatetime, Field, TypeAdapter

from management_app.adapters.audit_repository import AuditContainer
from management_app.adapters.configuration_repository import (
    COSMOS_METADATA,
    BatchOperation,
    Document,
)
from management_app.adapters.evaluation_store import TIMEOUT_SECONDS, ControlContainer
from management_app.metrics import ManagementMetrics
from management_app.models.capabilities import ConfigurationModel
from management_app.models.evaluation import EvaluationDamaged, EvaluationRefused
from management_app.models.evaluation_runs import (
    LISTED_RUNS,
    OPEN_RUNS,
    Answer,
    CallerTry,
    DatasetRef,
    Message,
    Run,
    RunInfo,
)
from management_app.models.evaluation_speech import SpeechJob
from management_app.models.judging import Result
from management_app.services.configuration_validation import encoded

BUCKET: Final = "runs"
COUNTER: Final = "counter"
# Another instance can win a write a few times in a row, but not for long.
ATTEMPTS: Final = 5
_FIELDS = ", ".join(f"c.{field.alias}" for field in RunInfo.model_fields.values())
_RUNS = f"SELECT TOP @limit {_FIELDS} FROM c WHERE c.recordType = 'evaluation-run-v1'"
# Nobody else sees that a run on someone's draft exists.
_READABLE = f"{_RUNS} AND (NOT IS_DEFINED(c.draft) OR c.startedBy = @reader)"
RUNS: Final = f"{_READABLE} ORDER BY c.number DESC"
DATASET_RUNS: Final = f"{_READABLE} AND ARRAY_LENGTH(c.datasets) > 0 ORDER BY c.number DESC"
OPEN_NUMBERS: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "AND IS_NULL(c.endedAt) ORDER BY c.number"
)
UNSETTLED: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "AND c.settled = false ORDER BY c.number"
)
UNJUDGED: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "AND (IS_DEFINED(c.judges) OR IS_DEFINED(c.callers)) AND NOT IS_DEFINED(c.judgedAt) "
    "ORDER BY c.number"
)
# Older Quality runs have `quality` and no purpose.
_IS_QUALITY = "(IS_DEFINED(c.quality) OR c.purpose = 'quality')"
# At most one run with callers is open, so the newest one that ended is always among these.
CALLER_RUNS: Final = (
    "SELECT TOP 2 VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "AND IS_DEFINED(c.callers) AND NOT IS_DEFINED(c.quality) AND NOT IS_DEFINED(c.purpose) "
    "ORDER BY c.number DESC"
)
_QUALITY_RUN = (
    "SELECT TOP 1 VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    f"AND {_IS_QUALITY} "
)
DRAFT_RUN: Final = (
    f"{_QUALITY_RUN}AND IS_DEFINED(c.draft) AND c.startedBy = @reader ORDER BY c.number DESC"
)
REVISION_RUN: Final = f"{_QUALITY_RUN}AND c.revisionId = @revision ORDER BY c.number DESC"
# The newest one of this published version, never one on a draft.
FINISHED_REVISION_RUN: Final = (
    f"{_QUALITY_RUN}AND c.state = 'finished' AND c.revisionId = @revision "
    "AND NOT IS_DEFINED(c.draft) ORDER BY c.number DESC"
)
# The one before a run of the same published version, never one on a draft.
EARLIER_REVISION_RUN: Final = (
    f"{_QUALITY_RUN}AND c.state = 'finished' AND c.revisionId = @revision "
    "AND NOT IS_DEFINED(c.draft) AND c.number < @number ORDER BY c.number DESC"
)
# The newest one with a result for this dataset. A run on a draft exists only for its starter.
DATASET_RUN: Final = (
    _QUALITY_RUN + "AND c.state = 'finished' "
    "AND EXISTS(SELECT VALUE d FROM d IN c.datasets WHERE d.id = @dataset) "
    "AND (NOT IS_DEFINED(c.draft) OR c.startedBy = @reader) ORDER BY c.number DESC"
)
# The last eight runs up to the shown one. Older runs don't have the number.
_FIGURES = (
    "SELECT TOP 8 VALUE c.figures.{figure} FROM c WHERE c.recordType = 'evaluation-run-v1' "
    f"AND {_IS_QUALITY} AND c.state = 'finished' AND c.number <= @number "
    "AND (NOT IS_DEFINED(c.draft) OR c.startedBy = @reader) "
    "AND IS_NUMBER(c.figures.{figure}) ORDER BY c.number DESC"
)
PASS_RATES: Final = _FIGURES.replace("{figure}", "passRate")
RESPONSE_TIMES: Final = _FIGURES.replace("{figure}", "responseMs")
# Only one of these is open at a time.
OPEN_LONG_RUNS: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    f"AND IS_NULL(c.endedAt) AND (IS_DEFINED(c.callers) OR {_IS_QUALITY}) "
    "ORDER BY c.number"
)
_SINGLE_RUN = (
    "SELECT TOP 1 VALUE c.number FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "AND c.purpose = 'single' AND c.startedBy = @starter "
)
# CASE is a word of the query language, so the field needs the brackets.
SINGLE_RUN: Final = (
    f"{_SINGLE_RUN}AND c.items[0].datasetId = @dataset AND c.items[0].datasetVersion = @version "
    'AND c.items[0]["case"] = @case ORDER BY c.number DESC'
)
OPEN_SINGLE_RUN: Final = f"{_SINGLE_RUN}AND IS_NULL(c.endedAt) ORDER BY c.number DESC"
ANSWERS: Final = "SELECT * FROM c WHERE c.recordType = 'evaluation-answer-v1' AND c.item = @item"
# A try without a conversation isn't the last one, so the one before stays. A recording counts:
# otherwise, nobody could find and delete it.
LAST_TRY: Final = (
    "SELECT TOP 1 VALUE c.number FROM c WHERE c.recordType = 'evaluation-try-v1' "
    "AND c.items[0].simulatedCaller.id = @caller "
    "AND (IS_NULL(c.endedAt) OR c.items[0].messages > 0 OR IS_DEFINED(c.items[0].recording)) "
    "ORDER BY c.number DESC"
)
# Runs and tries alike. Only those whose starter chose to record have the ID.
RECORDED_END: Final = "SELECT VALUE c.endedAt FROM c WHERE c.recordings = @recordings"
UNSETTLED_TRIES: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-try-v1' "
    "AND c.settled = false ORDER BY c.number"
)
UNSETTLED_JOBS: Final = (
    "SELECT VALUE c.number FROM c WHERE c.recordType = 'evaluation-speech-v1' "
    "AND c.settled = false ORDER BY c.number"
)
LAST_JOB: Final = (
    "SELECT TOP 1 VALUE c.number FROM c WHERE c.recordType = 'evaluation-speech-v1' "
    "AND c.dataset.id = @dataset ORDER BY c.number DESC"
)
MESSAGES: Final = "SELECT * FROM c WHERE c.recordType = 'evaluation-message-v1' AND c.run = @run"
ITEM_MESSAGES: Final = (
    "SELECT * FROM c WHERE c.recordType = 'evaluation-message-v1' AND c.item = @item"
)
RUN_RESULTS: Final = "SELECT * FROM c WHERE c.recordType = 'evaluation-result-v1'"
RESULTS: Final = f"{RUN_RESULTS} AND c.item = @item"


class _Counter(ConfigurationModel):
    id: Literal["counter"] = "counter"
    record_type: Literal["evaluation-run-counter-v1"] = Field(
        default="evaluation-run-counter-v1", alias="recordType"
    )
    last_number: int = Field(alias="lastNumber", ge=1)
    # The container's default expiry must not delete the counter: numbers would start again.
    ttl: Literal[-1] = -1


_NUMBER: TypeAdapter[int] = TypeAdapter(int)
_END: TypeAdapter[datetime | None] = TypeAdapter(AwareDatetime | None)


def _document(stored: ConfigurationModel, bucket: str, **fields: str) -> Document:
    return stored.model_dump(mode="json", by_alias=True) | {"bucket": bucket} | fields


def _parse[Model: ConfigurationModel](model: type[Model], document: Document) -> Model:
    hidden = COSMOS_METADATA | {"bucket"}
    clean = {key: value for key, value in document.items() if key not in hidden}
    if "record_type" in model.model_fields and "recordType" not in clean:
        raise ValueError("missing_record_type")
    return model.model_validate_json(encoded(clean))


def _etag(document: Document) -> str:
    etag = document["_etag"]
    if not isinstance(etag, str) or not etag:
        raise ValueError("invalid_etag")
    return etag


def _audit_records(run: Run | CallerTry) -> list[Document]:
    """The records that are due now, derived from the run, so each can be written again."""
    tested: dict[str, object]
    if isinstance(run, Run):
        tested = {"datasets": [dataset.model_dump(by_alias=True) for dataset in run.datasets]}
        if run.callers is not None:
            tested["simulatedCallers"] = [
                {"id": caller.id, "version": caller.version} for caller in run.callers
            ]
    else:
        tested = {"simulatedCaller": run.item.simulated_caller.model_dump(by_alias=True)}

    def record(name: str, action: str, moment: datetime, **fields: object) -> Document:
        moment = moment.astimezone(UTC)
        return {
            "id": f"{run.id}-{name}",
            "recordType": "evaluation-run-audit-v1",
            "dayBucket": moment.date().isoformat(),
            "action": action,
            "run": run.number,
            "revisionId": run.revision_id,
            **tested,
            "timestamp": moment.isoformat(),
            **fields,
        }

    due = [record("started", "start", run.started_at, actorId=run.started_by)]
    if run.cancelled_at is not None:
        due.append(record("cancelled", "cancel", run.cancelled_at, actorId=run.cancelled_by))
    elif run.ended_at is not None:
        counts = run.counts.model_dump(by_alias=True)
        due.append(
            record(
                "finished",
                "finish",
                run.ended_at,
                state=run.state,
                reason=run.reason,
                counts=counts,
            )
        )
    return due


def _speech_audit_records(job: SpeechJob) -> list[Document]:
    """Like those of a run, without the choices and the names."""

    def record(name: str, action: str, moment: datetime, **fields: object) -> Document:
        moment = moment.astimezone(UTC)
        return {
            "id": f"{job.id}-{name}",
            "recordType": "evaluation-speech-audit-v1",
            "dayBucket": moment.date().isoformat(),
            "action": action,
            "job": job.number,
            "datasetId": job.dataset.id,
            "total": job.total,
            "timestamp": moment.isoformat(),
            **fields,
        }

    due = [record("started", "start", job.started_at, actorId=job.started_by)]
    if job.cancelled_at is not None:
        due.append(record("cancelled", "cancel", job.cancelled_at, actorId=job.cancelled_by))
    # A version saved meanwhile makes a cancelled or failed job a finished one: a second record.
    if job.ended_at is not None and job.state != "cancelled":
        due.append(record(job.state, "finish", job.ended_at, state=job.state, reason=job.reason))
    return due


class EvaluationRunStore:
    def __init__(self, records: ControlContainer, audit: AuditContainer) -> None:
        self._records, self._audit = records, audit
        self.metrics: ManagementMetrics | None = None

    async def _guarded[Result](self, operation: Callable[[], Awaitable[Result]]) -> Result:
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                return await operation()
        except Exception as error:
            if self.metrics is not None:
                with suppress(Exception):
                    self.metrics.dependency_failure("evaluation_store", "unavailable")
            if isinstance(error, ValueError):
                raise EvaluationDamaged from None
            raise EvaluationRefused("unavailable") from None

    async def _read(self, identifier: str, bucket: str = BUCKET) -> Document | None:
        try:
            return await self._records.read_item(
                item=identifier,
                partition_key=bucket,
                initial_headers={"x-ms-consistency-level": "Strong"},
            )
        except CosmosHttpResponseError as error:
            if error.status_code == 404:
                return None
            raise

    def _query(self, query: str, bucket: str = BUCKET, **values: object) -> AsyncIterable[Any]:
        return self._records.query_items(
            query=query,
            parameters=[{"name": f"@{name}", "value": value} for name, value in values.items()],
            partition_key=bucket,
            max_item_count=100,
        )

    async def _write(self, *operations: BatchOperation, bucket: str = BUCKET) -> bool:
        """Store all or nothing; False when a document has moved on or exists already."""

        async def write() -> bool:
            try:
                await self._records.execute_item_batch(
                    batch_operations=operations, partition_key=bucket, retry_write=0
                )
            except CosmosBatchOperationError as error:
                if error.status_code in {409, 412}:
                    return False
                raise
            return True

        return await self._guarded(write)

    async def start(
        self, build: Callable[[int], Run], *, long: bool = False, single: str | None = None
    ) -> Run:
        """Store the run that `build` returns for the next number, unless too many are open.

        Only one open run can be `long`: a Quality run or one with simulated callers. `single`
        is the person who starts a single run, because each can have only one that is open.
        """

        async def check() -> None:
            if long and await self.open_long_run() is not None:
                raise EvaluationRefused("conflict")
            if single is not None and await self.open_single_run(single) is not None:
                raise EvaluationRefused("conflict", (("run", "open"),))
            if len(await self.open_runs()) >= OPEN_RUNS:
                raise EvaluationRefused("limit_reached")

        return await self._start(build, check, self.run)

    async def start_try(self, build: Callable[[int], CallerTry], caller_id: str) -> CallerTry:
        """Store the try for the next number, unless this caller has one that runs."""

        async def check() -> None:
            last = await self.last_try(caller_id)
            if last is not None and last.ended_at is None:
                raise EvaluationRefused("conflict")

        return await self._start(build, check, self.caller_try)

    async def start_job(self, build: Callable[[int], SpeechJob], dataset_id: str) -> SpeechJob:
        """Store the job for the next number, unless this dataset has an open one."""

        async def check() -> None:
            last = await self.last_job(dataset_id)
            if last is not None and last.ended_at is None:
                raise EvaluationRefused("conflict", (("job", "open"),))
            if len(await self.unsettled_jobs()) >= OPEN_RUNS:
                raise EvaluationRefused("limit_reached")

        return await self._start(build, check, self.job)

    async def _start[Kept: (Run, CallerTry, SpeechJob)](
        self,
        build: Callable[[int], Kept],
        check: Callable[[], Awaitable[None]],
        read: Callable[[int], Awaitable[tuple[Kept, str] | None]],
    ) -> Kept:
        async def last_number() -> tuple[int, str | None]:
            document = await self._read(COUNTER)
            if document is None:
                return 0, None
            return _parse(_Counter, document).last_number, _etag(document)

        for _ in range(ATTEMPTS):
            # The counter comes first: another start after this read makes the batch below fail.
            last, etag = await self._guarded(last_number)
            await check()
            run = build(last + 1)
            counter = _document(_Counter(lastNumber=run.number), BUCKET)
            change: BatchOperation = (
                ("create", (counter,))
                if etag is None
                else ("replace", (COUNTER, counter), {"if_match_etag": etag})
            )
            try:
                if await self._write(change, ("create", (_document(run, BUCKET),))):
                    return run
            except EvaluationRefused:
                # The run can be stored although the reply was lost.
                found = await read(run.number)
                if found is None or found[0] != run:
                    raise
                return run
        raise EvaluationRefused("unavailable")

    async def run(self, number: int) -> tuple[Run, str] | None:
        """The run with the ETag that its next change needs."""
        return await self._found(Run, f"run-{number}")

    async def caller_try(self, number: int) -> tuple[CallerTry, str] | None:
        """The try with the ETag that its next change needs."""
        return await self._found(CallerTry, f"try-{number}")

    async def job(self, number: int) -> tuple[SpeechJob, str] | None:
        """The speech job with the ETag that its next change needs."""
        return await self._found(SpeechJob, f"speech-{number}")

    async def last_job(self, dataset_id: str) -> SpeechJob | None:
        """The newest speech job of a dataset."""
        for number in await self._numbers(LAST_JOB, dataset=dataset_id):
            found = await self.job(number)
            return found and found[0]
        return None

    async def unsettled_jobs(self) -> list[int]:
        """The numbers of the speech jobs that haven't ended or whose end isn't complete."""
        return await self._numbers(UNSETTLED_JOBS)

    async def _found[Kept: (Run, CallerTry, SpeechJob)](
        self, model: type[Kept], identifier: str
    ) -> tuple[Kept, str] | None:
        async def read() -> tuple[Kept, str] | None:
            document = await self._read(identifier)
            if document is None:
                return None
            run = _parse(model, document)
            if run.id != identifier:
                raise ValueError("invalid_run")
            return run, _etag(document)

        return await self._guarded(read)

    async def caller_runs(self) -> list[Run]:
        """The newest two runs of the page of simulated callers, newest first."""
        return await self._stored_runs(CALLER_RUNS)

    async def open_long_run(self) -> Run | None:
        """The open Quality run or run with simulated callers."""
        return next(iter(await self._stored_runs(OPEN_LONG_RUNS)), None)

    async def draft_run(self, reader: str) -> Run | None:
        """The newest Quality run that this person started on a draft."""
        return next(iter(await self._stored_runs(DRAFT_RUN, reader=reader)), None)

    async def revision_run(self, revision: str) -> Run | None:
        """The newest Quality run on this published version."""
        return next(iter(await self._stored_runs(REVISION_RUN, revision=revision)), None)

    async def finished_revision_number(self, revision: str) -> int | None:
        """The number of the newest Quality run on this published version that finished."""
        found = await self._numbers(FINISHED_REVISION_RUN, revision=revision)
        return next(iter(found), None)

    async def earlier_revision_run(self, revision: str, number: int) -> Run | None:
        """The finished Quality run on this published version before the one with this number."""
        found = await self._stored_runs(EARLIER_REVISION_RUN, revision=revision, number=number)
        return next(iter(found), None)

    async def dataset_run(self, dataset: str, *, reader: str) -> Run | None:
        """The newest finished Quality run of a dataset that this person may read."""
        found = await self._stored_runs(DATASET_RUN, dataset=dataset, reader=reader)
        return next(iter(found), None)

    async def trend(self, number: int, reader: str) -> tuple[list[int], list[int]]:
        """The last pass rates and response times (ms) up to this Quality run, oldest first.

        Without a `reader` only those of published versions.
        """
        rates, times = await asyncio.gather(
            self._numbers(PASS_RATES, number=number, reader=reader),
            self._numbers(RESPONSE_TIMES, number=number, reader=reader),
        )
        return rates[::-1], times[::-1]

    async def single_run(self, starter: str, dataset: DatasetRef, case: int) -> Run | None:
        """The newest single run that this person started for this case."""
        found = await self._stored_runs(
            SINGLE_RUN, starter=starter, dataset=dataset.id, version=dataset.version, case=case
        )
        return next(iter(found), None)

    async def open_single_run(self, starter: str) -> int | None:
        """The number of the single run of this person that hasn't ended."""
        return next(iter(await self._numbers(OPEN_SINGLE_RUN, starter=starter)), None)

    async def _stored_runs(self, query: str, **parameters: str | int) -> list[Run]:
        found = [await self.run(number) for number in await self._numbers(query, **parameters)]
        return [run for run, _ in filter(None, found)]

    async def last_try(self, caller_id: str) -> CallerTry | None:
        """The running try of a caller, or else its newest with a conversation or a recording."""

        async def read() -> list[int]:
            rows = self._query(LAST_TRY, caller=caller_id)
            return [_NUMBER.validate_python(row) async for row in rows]

        for number in await self._guarded(read):
            found = await self.caller_try(number)
            return found and found[0]
        return None

    async def unsettled_tries(self) -> list[int]:
        """The numbers of the tries that haven't ended or miss an audit record, oldest first."""
        return await self._numbers(UNSETTLED_TRIES)

    async def runs(
        self,
        parsing: Callable[[], AbstractContextManager[None]] = nullcontext,
        *,
        reader: str = "",
        with_datasets: bool = False,
    ) -> list[RunInfo]:
        """The newest runs that this person may read, newest first, or only those with datasets.

        `parsing` surrounds each and can skip a damaged one.
        """
        query = DATASET_RUNS if with_datasets else RUNS

        async def read() -> list[RunInfo]:
            found = []
            async for row in self._query(query, limit=LISTED_RUNS, reader=reader):
                with parsing():
                    found.append(_parse(RunInfo, row))
            return found

        return await self._guarded(read)

    async def open_runs(self) -> list[int]:
        """The numbers of the runs that haven't ended, oldest first."""
        return await self._numbers(OPEN_NUMBERS)

    async def unsettled(self) -> list[int]:
        """The numbers of the runs that haven't ended or miss an audit record, oldest first."""
        return await self._numbers(UNSETTLED)

    async def unjudged(self) -> list[int]:
        """The numbers of the runs with judges that miss results, oldest first."""
        return await self._numbers(UNJUDGED)

    async def goes_on(self, recordings: str, since: datetime) -> bool:
        """Whether the run or try with these recordings goes on or ended after `since`.

        One that isn't there any more doesn't.
        """

        async def read() -> bool:
            rows = self._query(RECORDED_END, recordings=recordings)
            ends = [_END.validate_python(row) async for row in rows]
            return any(ended is None or ended > since for ended in ends)

        return await self._guarded(read)

    async def _numbers(self, query: str, **parameters: str | int) -> list[int]:
        async def read() -> list[int]:
            rows = self._query(query, BUCKET, **parameters)
            return [_NUMBER.validate_python(row) async for row in rows]

        return await self._guarded(read)

    async def change(self, number: int, update: Callable[[Run], Run]) -> Run:
        """Replace the run with what `update` returns; after a conflict it is read again."""
        return await self._change(partial(self.run, number), update)

    async def change_job(self, number: int, update: Callable[[SpeechJob], SpeechJob]) -> SpeechJob:
        return await self._change(partial(self.job, number), update)

    async def change_try(
        self,
        number: int,
        update: Callable[[CallerTry], CallerTry],
        message: Message | None = None,
    ) -> CallerTry:
        """Change a try and, when that changes anything, create a message in the same step."""
        added: list[BatchOperation] = []
        if message is not None:
            identifier = f"try-{number}-item-{message.item}-message-{message.position}"
            added.append(("create", (_document(message, BUCKET, id=identifier),)))
        return await self._change(partial(self.caller_try, number), update, *added)

    async def _change[Kept: (Run, CallerTry, SpeechJob)](
        self,
        read: Callable[[], Awaitable[tuple[Kept, str] | None]],
        update: Callable[[Kept], Kept],
        *added: BatchOperation,
    ) -> Kept:
        for _ in range(ATTEMPTS):
            found = await read()
            if found is None:
                raise EvaluationRefused("not_found")
            run, etag = found
            changed = update(run)
            if changed == run:
                return run
            document = _document(changed, BUCKET)
            replace: BatchOperation = ("replace", (run.id, document), {"if_match_etag": etag})
            if await self._write(replace, *added):
                return changed
        raise EvaluationRefused("unavailable")

    async def add_answer(self, answer: Answer) -> None:
        bucket = f"run-{answer.run}"
        identifier = f"{bucket}-item-{answer.item}-turn-{answer.turn}"
        document = _document(answer, bucket, id=identifier)
        if not await self._write(("create", (document,)), bucket=bucket):
            raise EvaluationRefused("unavailable")

    async def answers(self, number: int, item: int) -> list[Answer]:
        """The answers of one item in the order of its turns."""

        async def read() -> list[Answer]:
            found = [row async for row in self._query(ANSWERS, f"run-{number}", item=item)]
            return [
                _parse(Answer, {key: value for key, value in row.items() if key != "id"})
                for row in found
            ]

        return sorted(await self._guarded(read), key=lambda answer: answer.turn)

    async def add_message(self, message: Message) -> bool:
        """Store a message of a run once. The same message again changes nothing."""
        bucket = f"run-{message.run}"
        identifier = f"{bucket}-item-{message.item}-message-{message.position}"
        document = _document(message, bucket, id=identifier)
        if not await self._write(("create", (document,)), bucket=bucket):
            stored = await self._guarded(partial(self._read, identifier, bucket))
            if {key: value for key, value in (stored or {}).items() if key in document} != document:
                raise EvaluationRefused("conflict")
        return True

    async def messages(self, number: int, item: int | None = None) -> list[Message]:
        """The messages of a try, or of one item of a run, in the order of the conversation."""

        async def read() -> list[Message]:
            rows = (
                self._query(MESSAGES, run=number)
                if item is None
                else self._query(ITEM_MESSAGES, f"run-{number}", item=item)
            )
            return [
                _parse(Message, {key: value for key, value in row.items() if key != "id"})
                async for row in rows
            ]

        return sorted(await self._guarded(read), key=lambda message: message.position)

    async def add_result(self, result: Result) -> bool:
        """Store a result unless the judge has one for this conversation already."""
        bucket = f"run-{result.run}"
        document = _document(result, bucket, id=result.id)
        return await self._write(("create", (document,)), bucket=bucket)

    async def results(self, number: int, item: int | None = None) -> list[Result]:
        """The results of a run, or of one of its items, by the ID of the judge."""

        async def read() -> list[Result]:
            found = []
            bucket = f"run-{number}"
            rows = (
                self._query(RUN_RESULTS, bucket)
                if item is None
                else self._query(RESULTS, bucket, item=item)
            )
            async for row in rows:
                identifier = row.pop("id")
                result = _parse(Result, row)
                if result.id != identifier:
                    raise ValueError("invalid_result_id")
                found.append(result)
            return found

        return sorted(await self._guarded(read), key=lambda result: result.judge.id)

    async def settle(self, run: Run) -> Run:
        """Write the audit records that are due and missing, and mark an ended run as settled."""
        if not await self._recorded(run):
            return run
        return await self.change(run.number, lambda current: current.changed(settled=True))

    async def settle_try(self, run: CallerTry) -> CallerTry:
        if not await self._recorded(run):
            return run
        return await self.change_try(run.number, lambda current: current.changed(settled=True))

    async def settle_job(self, job: SpeechJob) -> SpeechJob:
        if not await self._recorded(job):
            return job

        def settled(current: SpeechJob) -> SpeechJob:
            # Another end has another record.
            same = current.ended_at == job.ended_at and current.state == job.state
            return current.changed(settled=True) if same else current

        return await self.change_job(job.number, settled)

    async def _recorded(self, run: Run | CallerTry | SpeechJob) -> bool:
        """Write the records that are due; True when the run has ended and isn't settled yet."""
        if run.settled:
            return False
        due = _speech_audit_records(run) if isinstance(run, SpeechJob) else _audit_records(run)
        for body in due:
            await self._record(body)
        return run.ended_at is not None

    async def _record(self, body: Document) -> None:
        async def write() -> None:
            try:
                await self._audit.create_item(body=body, retry_write=0)
            except CosmosHttpResponseError as error:
                if error.status_code != 409:
                    raise
                stored = await self._audit.read_item(
                    item=body["id"],
                    partition_key=body["dayBucket"],
                    initial_headers={"x-ms-consistency-level": "Strong"},
                )
                clean = {key: value for key, value in stored.items() if key not in COSMOS_METADATA}
                if encoded(clean) != encoded(body):
                    raise ValueError("audit_identity_conflict") from None

        await self._guarded(write)
