"""In-memory evaluation dependencies with deterministic time and failure points."""

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class Identity:
    subject: str = "synthetic-user"
    roles: frozenset[str] = frozenset()


@dataclass
class Clock:
    instant: datetime = datetime(2026, 1, 1, tzinfo=UTC)

    def now(self) -> datetime:
        return self.instant

    def advance(self, delta: timedelta) -> None:
        self.instant += delta


@dataclass
class Faults:
    failures: dict[str, Exception] = field(default_factory=dict)

    def fail_next(self, operation: str, error: Exception) -> None:
        self.failures[operation] = error

    def check(self, operation: str) -> None:
        if error := self.failures.pop(operation, None):
            raise error


@dataclass
class Cosmos(Faults):
    records: dict[tuple[str, str], dict] = field(default_factory=dict)
    revision: int = 0
    reads: list[str] = field(default_factory=list)

    async def read(self, partition: str, key: str) -> dict:
        self.reads.append(key)
        self.check("read")
        return deepcopy(self.records[partition, key])

    async def exists(self, partition: str, key: str) -> bool:
        self.check("exists")
        return (partition, key) in self.records

    async def metadata(self, partition: str, key: str) -> dict | None:
        item = self.records.get((partition, key))
        if item is None:
            return None
        body = item.get("content", {})
        return {field: body[field] for field in ("classification", "source") if field in body}

    async def delete(self, partition: str, key: str) -> None:
        self.check("delete")
        self.records.pop((partition, key), None)

    async def scan(self, partition: str, prefix: str):
        self.check("scan")
        for (scope, key), body in list(self.records.items()):
            if scope == partition and key.startswith(prefix):
                yield {**deepcopy(body), "id": key}

    async def commit(self, partition: str, writes: dict[str, tuple[str | None, dict]]) -> None:
        """Apply one partition batch. A missing expected ETag means create only."""
        self.check("commit")
        staged = {}
        for key, (expected, body) in writes.items():
            current = self.records.get((partition, key))
            if (current["_etag"] if current is not None else None) != expected:
                raise FileExistsError("conditional_conflict")
            staged[partition, key] = {**deepcopy(body), "_etag": f'"{self.revision + 1}"'}
        self.records.update(staged)
        self.revision += 1
        self.check("after_commit")


@dataclass
class Blob(Faults):
    objects: dict[str, bytes] = field(default_factory=dict)
    tagged: set[str] = field(default_factory=set)
    reads: list[str] = field(default_factory=list)

    async def exists(self, key: str) -> bool:
        self.check("exists")
        return key in self.objects

    async def protect(self, key: str) -> None:
        self.check("protect")
        if key not in self.objects:
            raise KeyError
        self.tagged.add(key)

    async def create(self, key: str, data: bytes) -> None:
        self.check("create")
        if key in self.objects:
            raise FileExistsError("already_staged")
        self.objects[key] = data

    async def read(self, key: str) -> bytes:
        self.reads.append(key)
        self.check("read")
        return self.objects[key]

    async def chunks(self, key: str):
        data = await self.read(key)
        for offset in range(0, len(data), 8192):
            self.check("chunk")
            yield data[offset : offset + 8192]

    async def delete(self, key: str) -> None:
        self.check("delete")
        self.objects.pop(key, None)
        self.tagged.discard(key)


@dataclass
class Audit(Faults):
    events: dict[str, dict] = field(default_factory=dict)

    async def append(self, key: str, event: dict) -> None:
        self.check("append")
        if key in self.events:
            raise FileExistsError("duplicate_event")
        self.events[key] = deepcopy(event)
