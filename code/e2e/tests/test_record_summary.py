"""The summary of a finished conversation, from the runtime's store to the console's rows."""

import asyncio
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.api import records
from caller_runtime.domain.records import Facts, Record, Revision
from caller_runtime.domain.summary import Summary
from fastapi import FastAPI
from management_app.adapters.record_client import RecordClient

from .doubles import RuntimeStore

SUMMARY = Summary(
    reason="Late invoice", result="Sent again.", mood="good", nextStep="A refund follows."
)


class RecordsStore(RuntimeStore):
    """Adds the time of the last write, and a query that returns every record."""

    async def create_item(self, body, **keywords):
        return await super().create_item(body | {"_ts": int(time.time())}, **keywords)

    async def query_items(self, query, **keywords):
        for key in self.records:
            yield await self.read_item(key, key)


async def read(on, asked):
    def now():
        return datetime.now(UTC)

    repository = RecordRepository(container=RecordsStore(), utc_now=now)
    record = Record.start(
        id="c1",
        channel="voice",
        at=now(),
        revision=Revision(id="r1", number=1),
        entry_agent_id="welcome",
    ).finish(now(), "stopped", Facts())
    await repository.save(record.model_copy(update={"summary": SUMMARY}), mutation_id="a" * 32)
    app = FastAPI()
    app.include_router(
        records.create_router(
            workload_identity=SimpleNamespace(require_runtime=AsyncMock(return_value="console")),
            repository=AsyncMock(return_value=repository),
            utc_now=now,
            summaries=on,
        )
    )
    token = SimpleNamespace(token="workload", expires_on=time.time() + 600)
    client = RecordClient(
        endpoint="https://runtime.fixture.example",
        approved_hosts=frozenset({"runtime.fixture.example"}),
        audience="11111111-1111-4111-8111-111111111111",
        credential=SimpleNamespace(get_token=AsyncMock(return_value=token)),
        transport=httpx.ASGITransport(app=app),
    )
    day = now().replace(hour=0, minute=0, second=0, microsecond=0)
    period = {
        name: value.isoformat().replace("+00:00", "Z")
        for name, value in {"from": day, "to": day + timedelta(days=1)}.items()
    }
    page = await client.list_records(period, summaries=asked)
    return page["items"], await client.detail("c1", summaries=asked)


@pytest.mark.parametrize(("on", "asked"), [(True, True), (True, False), (False, True)])
def test_the_console_gets_a_summary_only_when_it_asks_and_summaries_are_on(on, asked):
    [row], detail = asyncio.run(read(on, asked))
    expected = {
        "reason": "Late invoice",
        "result": "Sent again.",
        "mood": "good",
        "nextStep": "A refund follows.",
    }
    assert row["id"] == detail["id"] == "c1"
    assert row.get("summary") == detail.get("summary") == (expected if on and asked else None)
