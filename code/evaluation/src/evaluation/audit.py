"""Transactional audit outbox with create-only projection into the original UTC day."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from azure.cosmos.aio import ContainerProxy
from azure.cosmos.exceptions import CosmosResourceExistsError

from evaluation.observability import Telemetry
from evaluation.policy import Clock, ConditionalWriter, Document


class Documents(ConditionalWriter, Protocol):
    async def read(self, partition: str, key: str) -> Document: ...
    async def metadata(self, partition: str, key: str) -> Document | None: ...
    async def delete(self, partition: str, key: str) -> None: ...
    def scan(self, partition: str, prefix: str) -> AsyncIterator[Document]: ...


class Sink(Protocol):
    async def append(self, key: str, event: Document) -> None: ...


@dataclass
class CosmosAudit:
    container: ContainerProxy

    async def append(self, key: str, event: Document) -> None:
        try:
            await self.container.create_item({"id": key, "dayBucket": event["time"][:10], **event})
        except CosmosResourceExistsError:
            raise FileExistsError from None


class Action(StrEnum):
    CREATE = "create"
    VERSION = "version"
    CLASSIFY = "classification"
    DELETE = "delete"
    DRAFT = "draft"
    DISCARD = "discard"
    READ = "read"
    EXPIRY = "expiry"
    RATE = "rate"
    REQUEST = "request"


@dataclass
class Journal:
    partition: str
    control: Documents
    sink: Sink
    now: Clock
    telemetry: Telemetry

    def intent(
        self,
        actor: str,
        correlation: str,
        action: Action,
        kind: str,
        entity: str = "",
        version: str = "",
        *,
        denied: bool = False,
    ) -> Document:
        return {
            "actor": actor,
            "action": action.value,
            "kind": kind,
            "entityId": entity,
            "version": version,
            "outcome": "denied" if denied else "success",
            "time": self.now().isoformat(),
            "correlationId": correlation,
        }

    async def project(self, key: str, event: Document) -> None:
        try:
            try:
                await self.sink.append(key, event)
            except FileExistsError:
                # A crash after projection but before acknowledgement is safe to replay.
                pass
            await self.control.delete(self.partition, key)
        except Exception:
            self.telemetry.failure("audit")
            raise

    async def record(self, key: str, event: Document) -> None:
        await self.control.commit(self.partition, {key: (None, {"event": event})})
        await self.project(key, event)

    async def drain(self) -> None:
        async for item in self.control.scan(self.partition, "audit:"):
            if item["id"].startswith("audit:check:"):
                await self.control.delete(self.partition, item["id"])
                continue
            await self.project(item["id"], item["event"])
