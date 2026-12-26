"""Deterministic Cosmos record writes and session-consistent replica views."""

import asyncio
import json
import math
from collections import deque
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from tests.doubles import ContainerDouble


def assert_content_free(value):
    encoded = json.dumps(value, default=str).lower()
    for marker in (
        "sentinel-private",
        "synthetic question",
        "synthetic prompt",
        "synthetic result",
        "manager-fixture",
        "synthetic-management-workload",
        "the order was found",
        "203.0.113.44",
        "+15550100999",
        '"actorid"',
        '"tenantid"',
        '"arguments"',
        '"transcript"',
        '"audio"',
        '"permit"',
        '"token"',
        '"prompt"',
        '"output"',
    ):
        if marker in encoded:
            pytest.fail("Forbidden content in conversation record observation")


class RecordClock:
    def __init__(self) -> None:
        # Accumulating fractional ticks in a float can put a write just before its deadline.
        self._ns = 0
        self._tick = asyncio.Event()

    def monotonic(self) -> float:
        return self._ns / 1_000_000_000

    def monotonic_ns(self) -> int:
        return self._ns

    def utc_now(self) -> datetime:
        return datetime(2026, 12, 1, tzinfo=UTC) + timedelta(seconds=self.monotonic())

    def advance(self, seconds: float) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("invalid_fixture_clock_advance")
        self._ns += round(seconds * 1_000_000_000)
        self._tick.set()
        self._tick = asyncio.Event()

    async def sleep(self, seconds: float) -> None:
        deadline = self._ns + round(seconds * 1_000_000_000)
        while self._ns < deadline:
            await self._tick.wait()


class WriteAttempt(NamedTuple):
    time_ns: int
    replica: str
    operation: str
    item: str

    @property
    def time(self) -> float:
        return self.time_ns / 1_000_000_000


class _Version(NamedTuple):
    writer: str
    visible_at: float
    document: dict


@dataclass
class RecordStore:
    clock: RecordClock = field(default_factory=RecordClock)
    deletion_delay: float = 0
    attempts: list[WriteAttempt] = field(default_factory=list)
    _container: ContainerDouble = field(default_factory=ContainerDouble)
    _versions: dict[str, list[_Version]] = field(default_factory=dict)

    def replica(self, name: str) -> RecordReplica:
        return RecordReplica(self, name)

    def _deleted(self, document: dict) -> bool:
        ttl = document["ttl"]
        return ttl != -1 and self.clock.utc_now().timestamp() >= (
            document["_ts"] + ttl + self.deletion_delay
        )


@dataclass
class RecordReplica:
    store: RecordStore
    name: str
    commit_delay: float = 0
    propagation_delay: float = 0
    failures: deque[int] = field(default_factory=deque)

    async def query_items(self, query, *, parameters, **kwargs):
        if "ORDER BY c.startedAt DESC, c.id DESC" in query:
            values = {p["name"]: p["value"] for p in parameters}
            assert "c.kind = 'record'" in query and kwargs["max_item_count"] <= 100
            live = "c.dueAt > @at" in query
            if live:
                assert "c.status = 'active'" in query and "@start" not in values
            else:
                assert "c.startedAt >= @start" in query and "c.startedAt < @end" in query
            assert all(key in query for key in values)
            rows = []
            for item in list(self.store._versions):
                try:
                    row = await self.read_item(item, item)
                except CosmosHttpResponseError:
                    continue
                if row["kind"] != "record":
                    continue
                if live:
                    if row["status"] != "active" or row["dueAt"] <= values["@at"]:
                        continue
                elif not values["@start"] <= row["startedAt"] < values["@end"]:
                    continue
                if "@before" in values and (row["startedAt"], item) >= (
                    values["@before"],
                    values["@id"],
                ):
                    continue
                if "c.truncated = true" in query and not row["truncated"]:
                    continue
                if all(
                    values.get(key, value) == value
                    for key, value in (
                        ("@recordId", item),
                        ("@origin", row["origin"]),
                        ("@channel", row["channels"][0]),
                    )
                ):
                    rows.append(row)
            # Leave delayed deletions visible so the reader must also check TTL.
            for row in sorted(rows, key=lambda r: (r["startedAt"], r["id"]), reverse=True):
                if query.startswith("SELECT VALUE c "):
                    yield row
                else:
                    columns = query.removeprefix("SELECT ").partition(" FROM c ")[0]
                    keys = [column.removeprefix("c.") for column in columns.split(", ")]
                    yield {key: row[key] for key in keys if key in row}
            return
        assert "dueAt" in query and "active" in query and "record" in query
        now = next(p["value"] for p in parameters if p["name"] == "@now")
        for item in list(self.store._versions):
            try:
                row = await self.read_item(item, item)
            except CosmosHttpResponseError:
                continue
            if row["kind"] == "record" and row["status"] == "active" and row["dueAt"] <= now:
                yield {"id": item}

    async def read_item(self, item, partition_key, **kwargs):
        assert item == partition_key
        for version in reversed(self.store._versions.get(item, [])):
            if version.writer == self.name or version.visible_at <= self.store.clock.monotonic():
                if self.store._deleted(version.document):
                    break
                return deepcopy(version.document)
        raise CosmosHttpResponseError(status_code=404)

    async def create_item(self, body, **kwargs):
        return await self._write("create", body["id"], body, **kwargs)

    async def replace_item(self, item, body, **kwargs):
        assert item == body["id"]
        return await self._write("replace", item, body, **kwargs)

    async def _write(self, operation, item, body, **kwargs):
        assert_content_free(body)
        clock = self.store.clock
        self.store.attempts.append(WriteAttempt(clock.monotonic_ns(), self.name, operation, item))
        if self.failures:
            raise CosmosHttpResponseError(status_code=self.failures.popleft())
        snapshot = deepcopy(body)
        await clock.sleep(self.commit_delay)
        # Evaluate the condition against the latest commit, not the writer's delayed view.
        container = self.store._container
        if item in container.records and self.store._deleted(container.records[item]):
            del container.records[item]
            del self.store._versions[item]
        snapshot["_ts"] = int(clock.utc_now().timestamp())
        if operation == "create":
            committed = await container.create_item(snapshot, **kwargs)
        elif item in container.records:
            committed = await container.replace_item(item, snapshot, **kwargs)
        else:
            raise CosmosHttpResponseError(status_code=404)
        self.store._versions.setdefault(item, []).append(
            _Version(self.name, clock.monotonic() + self.propagation_delay, container.records[item])
        )
        return committed
