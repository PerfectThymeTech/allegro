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
from typing import Any, Final, Literal

from azure.cosmos.exceptions import CosmosBatchOperationError, CosmosHttpResponseError
from pydantic import Field, TypeAdapter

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
    Run,
    RunInfo,
)
from management_app.models.judging import Result
from management_app.services.configuration_validation import encoded

BUCKET: Final = "runs"
COUNTER: Final = "counter"
# Another instance can win a write a few times in a row, but not for long.
ATTEMPTS: Final = 5
_FIELDS = ", ".join(f"c.{field.alias}" for field in RunInfo.model_fields.values())
RUNS: Final = (
    f"SELECT TOP @limit {_FIELDS} FROM c WHERE c.recordType = 'evaluation-run-v1' "
    "ORDER BY c.number DESC"
)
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
    "AND IS_DEFINED(c.judges) AND NOT IS_DEFINED(c.judgedAt) ORDER BY c.number"
)
ANSWERS: Final = "SELECT * FROM c WHERE c.recordType = 'evaluation-answer-v1' AND c.item = @item"
RESULTS: Final = "SELECT * FROM c WHERE c.recordType = 'evaluation-result-v1' AND c.item = @item"


class _Counter(ConfigurationModel):
    id: Literal["counter"] = "counter"
    record_type: Literal["evaluation-run-counter-v1"] = Field(
        default="evaluation-run-counter-v1", alias="recordType"
    )
    last_number: int = Field(alias="lastNumber", ge=1)


_NUMBER: TypeAdapter[int] = TypeAdapter(int)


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


def _audit_records(run: Run) -> list[Document]:
    """The records that are due now, derived from the run, so each can be written again."""

    def record(name: str, action: str, moment: datetime, **fields: object) -> Document:
        moment = moment.astimezone(UTC)
        return {
            "id": f"{run.id}-{name}",
            "recordType": "evaluation-run-audit-v1",
            "dayBucket": moment.date().isoformat(),
            "action": action,
            "run": run.number,
            "revisionId": run.revision_id,
            "datasets": [dataset.model_dump(by_alias=True) for dataset in run.datasets],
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

    async def _read(self, identifier: str) -> Document | None:
        try:
            return await self._records.read_item(
                item=identifier,
                partition_key=BUCKET,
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

    async def start(self, build: Callable[[int], Run]) -> Run:
        """Store the run that `build` returns for the next number, unless too many are open."""

        async def last_number() -> tuple[int, str | None]:
            document = await self._read(COUNTER)
            if document is None:
                return 0, None
            return _parse(_Counter, document).last_number, _etag(document)

        for _ in range(ATTEMPTS):
            # The counter comes first: another start after this read makes the batch below fail.
            last, etag = await self._guarded(last_number)
            if len(await self.open_runs()) >= OPEN_RUNS:
                raise EvaluationRefused("limit_reached")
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
                found = await self.run(run.number)
                if found is None or found[0] != run:
                    raise
                return run
        raise EvaluationRefused("unavailable")

    async def run(self, number: int) -> tuple[Run, str] | None:
        """The run with the ETag that its next change needs."""

        async def read() -> tuple[Run, str] | None:
            document = await self._read(f"run-{number}")
            if document is None:
                return None
            run = _parse(Run, document)
            if run.number != number:
                raise ValueError("invalid_run")
            return run, _etag(document)

        return await self._guarded(read)

    async def runs(
        self, parsing: Callable[[], AbstractContextManager[None]] = nullcontext
    ) -> list[RunInfo]:
        """The newest runs, newest first. `parsing` surrounds each and can skip a damaged one."""

        async def read() -> list[RunInfo]:
            found = []
            async for row in self._query(RUNS, limit=LISTED_RUNS):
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

    async def _numbers(self, query: str) -> list[int]:
        async def read() -> list[int]:
            return [_NUMBER.validate_python(row) async for row in self._query(query)]

        return await self._guarded(read)

    async def change(self, number: int, update: Callable[[Run], Run]) -> Run:
        """Replace the run with what `update` returns; after a conflict it is read again."""
        for _ in range(ATTEMPTS):
            found = await self.run(number)
            if found is None:
                raise EvaluationRefused("not_found")
            run, etag = found
            changed = update(run)
            if changed == run:
                return run
            document = _document(changed, BUCKET)
            if await self._write(("replace", (run.id, document), {"if_match_etag": etag})):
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

    async def add_result(self, result: Result) -> bool:
        """Store a result unless the judge has one for this conversation already."""
        bucket = f"run-{result.run}"
        document = _document(result, bucket, id=result.id)
        return await self._write(("create", (document,)), bucket=bucket)

    async def results(self, number: int, item: int) -> list[Result]:
        """The results of one item, by the ID of the judge."""

        async def read() -> list[Result]:
            found = []
            async for row in self._query(RESULTS, f"run-{number}", item=item):
                identifier = row.pop("id")
                result = _parse(Result, row)
                if result.id != identifier:
                    raise ValueError("invalid_result_id")
                found.append(result)
            return found

        return sorted(await self._guarded(read), key=lambda result: result.judge.id)

    async def settle(self, run: Run) -> Run:
        """Write the audit records that are due and missing, and mark an ended run as settled."""
        if run.settled:
            return run
        for body in _audit_records(run):
            await self._record(body)
        if run.ended_at is None:
            return run
        return await self.change(run.number, lambda current: current.changed(settled=True))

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
