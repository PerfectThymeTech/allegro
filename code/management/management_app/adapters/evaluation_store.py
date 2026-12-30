"""Callers, datasets and judges as fixed versions in Azure Cosmos DB, and the limits for answers.

A version is only ever created, in the one batch that also moves its item to it. Every fault
becomes the fixed code `unavailable`, so no storage detail reaches a caller.
"""

import asyncio
from collections import Counter
from collections.abc import AsyncIterable, Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from datetime import UTC
from typing import Annotated, Any, Final, Literal, Protocol, Self

from azure.cosmos.exceptions import CosmosBatchOperationError, CosmosHttpResponseError
from pydantic import (
    AwareDatetime,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)
from pydantic.alias_generators import to_camel

from management_app.adapters.audit_repository import AuditContainer
from management_app.adapters.configuration_repository import (
    COSMOS_METADATA,
    BatchOperation,
    Document,
)
from management_app.metrics import ManagementMetrics
from management_app.models.answer_limits import AnswerLimits, LimitValues
from management_app.models.capabilities import ConfigurationModel
from management_app.models.evaluation import (
    ITEM_ID,
    KINDS,
    VERSION_BYTES,
    Clip,
    Content,
    EvaluationDamaged,
    EvaluationRefused,
    Kind,
    parse,
    parse_summary,
)
from management_app.services.configuration_validation import encoded

TIMEOUT_SECONDS = 2.0
# No person waits for the clean-up, which asks all versions.
CLIPS_SECONDS = 60.0
# The whole clip, so that a damaged one is noticed and not taken for an unused one.
CLIPS: Final = (
    "SELECT DISTINCT VALUE s.clip FROM c JOIN s IN c.content.cases "
    "WHERE c.recordType = 'evaluation-version-v1' AND IS_DEFINED(s.clip)"
)
# A dataset version whose cases are missing could use a clip that the query above can't see.
# A comparison with a missing field finds nothing, so the types are asked for first. The ID, which
# every document has, names the kind. The runbook for evaluation has the same query.
DAMAGED_CASES: Final = (
    "SELECT VALUE c.id FROM c "
    "WHERE c.recordType = 'evaluation-version-v1' AND STARTSWITH(c.id, 'dataset-') "
    "AND NOT (IS_NUMBER(c.cases) AND IS_ARRAY(c.content.cases) "
    "AND ARRAY_LENGTH(c.content.cases) = c.cases)"
)
PARTITION: Final = "default"
_CURRENT_ITEMS = "FROM c WHERE c.recordType = 'evaluation-item-v1' AND c.archived = false"
ITEMS: Final = f"SELECT * {_CURRENT_ITEMS} AND c.kind = @kind"
KINDS_IN_USE: Final = f"SELECT VALUE c.kind {_CURRENT_ITEMS}"
VERSIONS: Final = (
    "SELECT c.version, c.createdAt, c.createdByName, c.cases FROM c "
    "WHERE c.recordType = 'evaluation-version-v1' AND c.itemId = @item"
)


def scenarios_query(versions: int) -> str:
    """Read the scenarios of this many versions, without the rest of their cases."""
    identifiers = ", ".join(f"@id{number}" for number in range(versions))
    return (
        "SELECT c.itemId, c.version, "
        "ARRAY(SELECT VALUE s.scenario FROM s IN c.content.cases) AS scenarios FROM c "
        f"WHERE c.recordType = 'evaluation-version-v1' AND c.id IN ({identifiers})"
    )


ItemId = Annotated[str, StringConstraints(pattern=ITEM_ID)]
UserId = Annotated[str, StringConstraints(min_length=1, max_length=256)]
UserName = Annotated[str, StringConstraints(max_length=256)]


class _Stored(ConfigurationModel):
    model_config = ConfigDict(alias_generator=to_camel)


class Item(_Stored):
    id: ItemId
    record_type: Literal["evaluation-item-v1"] = "evaluation-item-v1"
    kind: Kind
    latest_version: int = Field(ge=1)
    archived: bool
    changed_at: AwareDatetime
    changed_by: UserId = Field(repr=False)
    changed_by_name: UserName = Field(repr=False)
    cases: int = Field(ge=0)
    summary: dict[str, Any] = Field(repr=False)

    @model_validator(mode="after")
    def check_stored(self) -> Self:
        """Lists and single reads both build an `Item`, so neither can show a damaged one."""
        if not self.id.startswith(f"{self.kind}-"):
            raise ValueError("invalid_item_kind")
        if parse_summary(self.kind, self.summary) != self.summary:
            raise ValueError("invalid_item_summary")
        return self


class VersionInfo(_Stored):
    version: int = Field(ge=1)
    created_at: AwareDatetime
    created_by_name: UserName = Field(repr=False)
    cases: int = Field(ge=0)


class CaseScenarios(_Stored):
    """The scenario of each case in one version."""

    item_id: ItemId
    version: int = Field(ge=1)
    scenarios: list[str] = Field(repr=False)


class Version(VersionInfo):
    id: str
    record_type: Literal["evaluation-version-v1"] = "evaluation-version-v1"
    kind: Kind
    item_id: ItemId
    created_by: UserId = Field(repr=False)
    content: Content = Field(repr=False)

    def check_size(self) -> None:
        if len(encoded(_document(self))) > VERSION_BYTES:
            raise EvaluationRefused("invalid", (("cases", "too_long"),))


LIMITS_ID: Final = "answer-limits"


class StoredLimits(_Stored, LimitValues):
    """The one record with the limits for the time to the answer, and who changed it last."""

    id: Literal["answer-limits"] = "answer-limits"
    record_type: Literal["evaluation-limits-v1"] = "evaluation-limits-v1"
    version: int = Field(ge=1)
    changed_at: AwareDatetime
    changed_by: UserId = Field(repr=False)
    changed_by_name: UserName = Field(repr=False)

    @property
    def values(self) -> AnswerLimits:
        """What the pages and the runs use of it."""
        return AnswerLimits.model_validate(self.model_dump(include=set(AnswerLimits.model_fields)))


_KIND: TypeAdapter[Kind] = TypeAdapter(Kind)


class ControlContainer(Protocol):
    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document: ...

    def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterable[Any]: ...

    async def execute_item_batch(
        self, *, batch_operations: Sequence[BatchOperation], partition_key: str, retry_write: int
    ) -> Sequence[Document]: ...


def _document(stored: Item | Version | StoredLimits) -> Document:
    return stored.model_dump(mode="json", by_alias=True) | {"organizationId": PARTITION}


def _parse[Model: _Stored](model: type[Model], document: Document) -> Model:
    hidden = COSMOS_METADATA | {"organizationId"}
    clean = {key: value for key, value in document.items() if key not in hidden}
    if "record_type" in model.model_fields and "recordType" not in clean:
        raise ValueError("missing_record_type")
    return model.model_validate_json(encoded(clean))


class EvaluationStore:
    def __init__(self, control: ControlContainer, audit: AuditContainer) -> None:
        self._control, self._audit = control, audit
        self.metrics: ManagementMetrics | None = None

    async def _guarded[Result](
        self, operation: Callable[[], Awaitable[Result]], seconds: float | None = None
    ) -> Result:
        try:
            async with asyncio.timeout(seconds or TIMEOUT_SECONDS):
                return await operation()
        except Exception as error:
            if self.metrics is not None:
                with suppress(Exception):
                    self.metrics.dependency_failure("evaluation_store", "unavailable")
            if isinstance(error, ValueError | EvaluationRefused):
                raise EvaluationDamaged from None
            raise EvaluationRefused("unavailable") from None

    async def _read(self, identifier: str) -> Document | None:
        try:
            return await self._control.read_item(
                item=identifier,
                partition_key=PARTITION,
                initial_headers={"x-ms-consistency-level": "Strong"},
            )
        except CosmosHttpResponseError as error:
            if error.status_code == 404:
                return None
            raise

    def _query(self, query: str, **values: object) -> AsyncIterable[Any]:
        return self._control.query_items(
            query=query,
            parameters=[{"name": f"@{name}", "value": value} for name, value in values.items()],
            partition_key=PARTITION,
            max_item_count=100,
        )

    async def item(self, item_id: str) -> tuple[Item, str] | None:
        """The item with the ETag that its next change needs."""

        async def read() -> tuple[Item, str] | None:
            document = await self._read(item_id)
            if document is None:
                return None
            item, etag = _parse(Item, document), document["_etag"]
            if item.id != item_id or not isinstance(etag, str) or not etag:
                raise ValueError("invalid_item")
            return item, etag

        return await self._guarded(read)

    async def version(self, item_id: str, number: int) -> Version | None:
        async def read() -> Version | None:
            identifier = f"{item_id}-v{number}"
            document = await self._read(identifier)
            if document is None:
                return None
            version = _parse(Version, document)
            if (version.id, version.item_id, version.version) != (identifier, item_id, number):
                raise ValueError("invalid_version")
            if not item_id.startswith(f"{version.kind}-"):
                raise ValueError("invalid_version_kind")
            parse(version.kind, version.content)
            return version

        return await self._guarded(read)

    async def items(self, kind: Kind) -> list[Item]:
        async def read() -> list[Item]:
            return [_parse(Item, row) async for row in self._query(ITEMS, kind=kind)]

        return await self._guarded(read)

    async def counts(self) -> dict[Kind, int]:
        async def read() -> dict[Kind, int]:
            found = Counter([_KIND.validate_python(row) async for row in self._query(KINDS_IN_USE)])
            return {kind: found[kind] for kind in KINDS}

        return await self._guarded(read)

    async def versions(self, item_id: str) -> list[VersionInfo]:
        async def read() -> list[VersionInfo]:
            return [_parse(VersionInfo, row) async for row in self._query(VERSIONS, item=item_id)]

        return await self._guarded(read)

    async def scenarios(self, versions: Mapping[str, int]) -> dict[str, list[str]]:
        """The scenario of each case in these versions, by item. A missing version is a fault."""
        if not versions:
            return {}

        async def read() -> dict[str, list[str]]:
            identifiers = {
                f"id{index}": f"{item_id}-v{number}"
                for index, (item_id, number) in enumerate(versions.items())
            }
            rows = self._query(scenarios_query(len(identifiers)), **identifiers)
            found = [_parse(CaseScenarios, row) async for row in rows]
            if {row.item_id: row.version for row in found} != dict(versions):
                raise ValueError("missing_version")
            return {row.item_id: row.scenarios for row in found}

        return await self._guarded(read)

    async def clips(self) -> set[str]:
        """The ids of the clips in all versions, also of archived datasets."""

        async def read() -> set[str]:
            used = {Clip.model_validate(row).id async for row in self._query(CLIPS)}
            if [row async for row in self._query(DAMAGED_CASES)]:
                raise ValueError("damaged_version")
            return used

        return await self._guarded(read, CLIPS_SECONDS)

    async def commit(self, item: Item, version: Version | None, etag: str | None) -> bool:
        """Create the item, or replace the one with this ETag; False when it has moved on."""
        change: BatchOperation = (
            ("create", (_document(item),))
            if etag is None
            else ("replace", (item.id, _document(item)), {"if_match_etag": etag})
        )
        batch: list[BatchOperation] = [change]
        if version is not None:
            batch.append(("create", (_document(version),)))
        return await self._write(batch)

    async def limits(self) -> tuple[StoredLimits, str] | None:
        """The saved limits with the ETag that their next change needs."""

        async def read() -> tuple[StoredLimits, str] | None:
            document = await self._read(LIMITS_ID)
            if document is None:
                return None
            limits, etag = _parse(StoredLimits, document), document["_etag"]
            if not isinstance(etag, str) or not etag:
                raise ValueError("invalid_limits")
            return limits, etag

        return await self._guarded(read)

    async def commit_limits(self, limits: StoredLimits, etag: str | None) -> bool:
        """Create the limits, or replace those with this ETag; False when they have moved on."""
        if etag is None:
            return await self._write([("create", (_document(limits),))])
        change = "replace", (LIMITS_ID, _document(limits)), {"if_match_etag": etag}
        return await self._write([change])

    async def _write(self, batch: Sequence[BatchOperation]) -> bool:
        """Write all of it or, when something has moved on, nothing."""

        async def write() -> bool:
            try:
                await self._control.execute_item_batch(
                    batch_operations=batch, partition_key=PARTITION, retry_write=0
                )
            except CosmosBatchOperationError as error:
                if error.status_code in {409, 412}:
                    return False
                raise
            return True

        return await self._guarded(write)

    async def record(self, item: Item) -> None:
        """Write the audit record of the item's latest change, unless it exists already."""
        moment = item.changed_at.astimezone(UTC)
        name = "archived" if item.archived else f"v{item.latest_version}"
        saved = "create" if item.latest_version == 1 else "save"
        identifier, day_bucket = f"{item.id}-{name}", moment.date().isoformat()
        body: Document = {
            "id": identifier,
            "recordType": "evaluation-audit-v1",
            "dayBucket": day_bucket,
            "action": "archive" if item.archived else saved,
            "kind": item.kind,
            "itemId": item.id,
            "version": item.latest_version,
            "actorId": item.changed_by,
            "timestamp": moment.isoformat(),
        }
        await self._record(body)

    async def record_limits(self, limits: StoredLimits) -> None:
        """Write the audit record of this change of the limits, unless it exists already."""
        moment = limits.changed_at.astimezone(UTC)
        values = LimitValues.model_validate(
            limits.model_dump(include=set(LimitValues.model_fields))
        ).model_dump(mode="json", by_alias=True)
        body: Document = {
            "id": f"{LIMITS_ID}-v{limits.version}",
            "recordType": "evaluation-audit-v1",
            "dayBucket": moment.date().isoformat(),
            "action": "limits",
            "version": limits.version,
            "actorId": limits.changed_by,
            "timestamp": moment.isoformat(),
        }
        await self._record(body | values)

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
