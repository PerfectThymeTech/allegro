"""The `notifications` container in memory, for the service, the API and the pages that use it."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError

from management_app.adapters.notification_store import EVENTS
from tests.evaluation_double import PRIVATE, _Double

NOW = datetime(2026, 12, 27, 9, 30, tzinfo=UTC)


def event(number: int, *, audience: tuple[str, ...] = ("editor", "tester"), **changes: Any):
    """A stored event; a higher revision is newer."""
    return {
        "id": f"revision-published:revision-{number}",
        "owner": "events",
        "type": "revision-published",
        "audience": list(audience),
        "at": (NOW - timedelta(minutes=1000 - number)).isoformat().replace("+00:00", "Z"),
        "revision": number,
        "person": "Kim Lee",
        "_etag": '"stored"',
        "_ts": 1,
    } | changes


class Log:
    """Keeps the names of what was logged."""

    def __init__(self) -> None:
        self.events: list[tuple[str, ...]] = []

    def event(self, name, outcome, *, fields=None):
        self.events.append((name, outcome, *(fields or {})))


FAILED = ("notification", "failure", "duration_ms")


@dataclass
class NotificationsDouble(_Double):
    """Keyed by partition and ID, with ETags. `racing` changes a record right before a write."""

    sequence: int = 0
    racing: int = field(default=0)

    def add(self, *events: dict[str, Any]) -> None:
        self.documents |= {(item["owner"], item["id"]): item for item in events}

    def _store(self, body: dict[str, Any]) -> dict[str, Any]:
        self.sequence += 1
        stored = json.loads(json.dumps(body)) | {"_etag": f'"{self.sequence}"'}
        self.documents[body["owner"], body["id"]] = stored
        return stored

    def _race(self, owner: str) -> None:
        if self.racing:
            self.racing -= 1
            known = self.documents.get((owner, "reading"))
            self._store(known or {"id": "reading", "owner": owner, "read": {}})

    async def create_item(self, *, body: dict[str, Any], retry_write: int) -> dict[str, Any]:
        assert retry_write == 0
        await self._call(f"create {body['id']}")
        if body["owner"] != "events":
            self._race(body["owner"])
        if (body["owner"], body["id"]) in self.documents:
            raise CosmosHttpResponseError(status_code=409, message=PRIVATE)
        return self._store(body)

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> dict[str, Any]:
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        await self._call(f"read {partition_key}")
        if (partition_key, item) not in self.documents:
            raise CosmosHttpResponseError(status_code=404, message=PRIVATE)
        return json.loads(json.dumps(self.documents[partition_key, item]))

    async def replace_item(
        self,
        *,
        item: str,
        body: dict[str, Any],
        etag: str,
        match_condition: MatchConditions,
        retry_write: int,
    ) -> dict[str, Any]:
        assert match_condition is MatchConditions.IfNotModified and retry_write == 0
        await self._call(f"replace {body['owner']}")
        self._race(body["owner"])
        if self.documents[body["owner"], item]["_etag"] != etag:
            raise CosmosHttpResponseError(status_code=412, message=PRIVATE)
        return self._store(body)

    async def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ):
        assert query == EVENTS and partition_key == "events"
        await self._call("query")
        values = {str(entry["name"]): entry["value"] for entry in parameters}
        rows = [
            row
            for (owner, _), row in self.documents.items()
            if owner == partition_key
            and row["at"] >= values["@since"]
            and set(row["audience"]) & set(values["@roles"])
            and row.get("exceptFor") != values["@person"]
            and row.get("onlyFor", values["@person"]) == values["@person"]
        ]
        for row in sorted(rows, key=lambda row: row["at"], reverse=True)[: values["@limit"]]:
            yield json.loads(json.dumps(row))
