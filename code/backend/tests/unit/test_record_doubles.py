"""Verify timing and conditional writes before relying on the shared record double."""

import asyncio
from datetime import timedelta

import pytest
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError

from tests.record_doubles import RecordStore

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_commit_visibility_and_delayed_deletion_are_independent():
    store = RecordStore(deletion_delay=2)
    first, second = store.replica("a"), store.replica("b")
    first.commit_delay = 1
    first.propagation_delay = 3
    start = store.clock.utc_now()
    pending = asyncio.create_task(first.create_item({"id": "c1", "ttl": 5}))
    await asyncio.sleep(0)
    assert not pending.done()
    with pytest.raises(CosmosHttpResponseError) as error:
        await first.read_item("c1", "c1")
    assert error.value.status_code == 404

    store.clock.advance(1)
    created = await pending
    assert created["_ts"] == (start + timedelta(seconds=1)).timestamp()
    assert await first.read_item("c1", "c1") == created
    with pytest.raises(CosmosHttpResponseError) as error:
        await second.read_item("c1", "c1")
    assert error.value.status_code == 404
    store.clock.advance(3)
    assert await second.read_item("c1", "c1") == created
    store.clock.advance(2)
    assert await second.read_item("c1", "c1") == created  # expired, not yet deleted
    store.clock.advance(2)
    with pytest.raises(CosmosHttpResponseError) as error:
        await first.read_item("c1", "c1")
    assert error.value.status_code == 404


async def test_stale_replica_cannot_overwrite_a_commit_and_retries_count():
    store = RecordStore()
    first, second = store.replica("a"), store.replica("b")
    body = {"id": "c1", "ttl": 5, "events": []}
    created = await first.create_item(body)
    with pytest.raises(CosmosHttpResponseError) as error:
        await second.create_item(body)
    assert error.value.status_code == 409
    store.clock.advance(4)
    condition = {"etag": created["_etag"], "match_condition": MatchConditions.IfNotModified}
    first.propagation_delay = 2
    first.failures.append(429)
    with pytest.raises(CosmosHttpResponseError) as error:
        await first.replace_item("c1", body, **condition)
    assert error.value.status_code == 429
    body["events"].append(1)
    updated = await first.replace_item("c1", body, **condition)
    assert updated["_etag"] != created["_etag"]
    assert (await second.read_item("c1", "c1"))["events"] == []
    with pytest.raises(CosmosHttpResponseError) as error:
        await second.replace_item("c1", body, **condition)
    assert error.value.status_code == 412
    assert [(a.time, a.replica) for a in store.attempts] == [
        (0, "a"),
        (0, "b"),
        (4, "a"),
        (4, "a"),
        (4, "b"),
    ]
    store.clock.advance(2)
    assert await second.read_item("c1", "c1") == updated
    await first.create_item({"id": "model:voice", "ttl": -1})
    store.clock.advance(100)
    assert (await second.read_item("model:voice", "model:voice"))["ttl"] == -1
