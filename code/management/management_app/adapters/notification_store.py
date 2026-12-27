"""Events and reading records in the `notifications` container of Azure Cosmos DB.

An event is only ever created. A reading record changes only with its matching ETag. Every fault
becomes `NotificationsUnavailable`, so no storage detail reaches a caller.
"""

import asyncio
from collections.abc import AsyncIterable, Awaitable, Callable
from datetime import datetime
from typing import Any, Final, Protocol

from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from pydantic import ValidationError

from management_app.adapters.configuration_repository import COSMOS_METADATA, Document
from management_app.models.notifications import EVENTS_OWNER, Event, Reading, Role
from management_app.services.configuration_validation import encoded

TIMEOUT_SECONDS = 2.0
LIST_LIMIT: Final = 100
EVENTS: Final = (
    "SELECT TOP @limit * FROM c WHERE c.at >= @since "
    "AND EXISTS(SELECT VALUE r FROM r IN c.audience WHERE ARRAY_CONTAINS(@roles, r)) "
    "AND (NOT IS_DEFINED(c.exceptFor) OR c.exceptFor != @person) "
    "AND (NOT IS_DEFINED(c.onlyFor) OR c.onlyFor = @person) "
    "ORDER BY c.at DESC"
)


class NotificationsUnavailable(RuntimeError):
    pass


class NotificationContainer(Protocol):
    async def create_item(self, *, body: Document, retry_write: int) -> Document: ...

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document: ...

    async def replace_item(
        self,
        *,
        item: str,
        body: Document,
        etag: str,
        match_condition: MatchConditions,
        retry_write: int,
    ) -> Document: ...

    def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterable[Any]: ...


def _stored(document: Document) -> bytes:
    return encoded({key: value for key, value in document.items() if key not in COSMOS_METADATA})


async def _guarded[Result](operation: Callable[[], Awaitable[Result]]) -> Result:
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            return await operation()
    except Exception:
        raise NotificationsUnavailable from None


class NotificationStore:
    def __init__(self, container: NotificationContainer) -> None:
        self._container = container

    async def add(self, event: Event) -> None:
        """Create the event; one with the same ID is already sent."""

        async def create() -> None:
            await self._create(event)

        await _guarded(create)

    async def events(
        self, person: str, roles: tuple[Role, ...], since: datetime
    ) -> tuple[list[Event], bool]:
        """The newest events for this person and their roles, and whether one is damaged."""

        async def query() -> list[Document]:
            values = {
                "@limit": LIST_LIMIT,
                "@since": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "@roles": list(roles),
                "@person": person,
            }
            rows = self._container.query_items(
                query=EVENTS,
                parameters=[{"name": name, "value": value} for name, value in values.items()],
                partition_key=EVENTS_OWNER,
                max_item_count=LIST_LIMIT,
            )
            return [document async for document in rows]

        documents = await _guarded(query)
        found = []
        for document in documents:
            try:
                found.append(Event.model_validate_json(_stored(document)))
            except ValidationError:
                continue
        return found, len(found) < len(documents)

    async def reading(self, person: str) -> tuple[dict[str, datetime], str | None]:
        """What the person has read, with the ETag of the record; nothing without a record."""

        async def read() -> tuple[dict[str, datetime], str | None]:
            try:
                document = await self._container.read_item(
                    item="reading",
                    partition_key=f"person:{person}",
                    initial_headers={"x-ms-consistency-level": "Strong"},
                )
            except CosmosHttpResponseError as error:
                if error.status_code == 404:
                    return {}, None
                raise
            return Reading.model_validate_json(_stored(document)).read, str(document["_etag"])

        return await _guarded(read)

    async def save_reading(self, person: str, read: dict[str, datetime], etag: str | None) -> bool:
        """Write the record; `False` when it changed since it was read."""
        record = Reading(owner=f"person:{person}", read=read)

        async def save() -> bool:
            if etag is None:
                return await self._create(record)
            try:
                await self._container.replace_item(
                    item=record.id,
                    body=record.model_dump(mode="json"),
                    etag=etag,
                    match_condition=MatchConditions.IfNotModified,
                    retry_write=0,
                )
            except CosmosHttpResponseError as error:
                # 404: the record expired in between.
                if error.status_code in (404, 412):
                    return False
                raise
            return True

        return await _guarded(save)

    async def _create(self, item: Event | Reading) -> bool:
        try:
            await self._container.create_item(
                body=item.model_dump(mode="json", exclude_none=True), retry_write=0
            )
        except CosmosHttpResponseError as error:
            if error.status_code == 409:
                return False
            raise
        return True
