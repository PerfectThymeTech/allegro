"""Exercise primary retention, restart and independent legacy cleanup without providers."""

import asyncio
from datetime import timedelta
from inspect import signature
from unittest.mock import Mock

from evaluation import maintenance
from evaluation.api import create_app
from evaluation.observability import Signal
from evaluation.retention import purge, sample_key
from tests.http import sender
from tests.samples import DATA


def test_lifespan_wakes_after_save_without_processor(
    settings, cosmos, records, audit, clock, blob, catalogue, assertion, restricted, monkeypatch
):
    assert "processor" not in signature(create_app).parameters
    assert not hasattr(maintenance, "enrich")
    monkeypatch.setenv("EVALUATION_ALLOW_REAL_PERSONAL_DATA", "true")

    async def run():
        await restricted(legacy=True)
        first, expired = asyncio.Event(), asyncio.Event()

        async def observe(store):
            delay = await purge(store)
            (first if blob.objects else expired).set()
            return delay

        monkeypatch.setattr(maintenance, "purge", observe)
        app = create_app(
            settings, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue
        )
        send = sender(app, assertion)
        async with asyncio.timeout(5), app.router.lifespan_context(app):
            await first.wait()
            assert blob.tagged
            clock.advance(timedelta(days=89))
            await send("POST", "/v1/datasets", 201, DATA)
            await expired.wait()
        assert not blob.objects and not blob.reads
        assert "legacy" not in records.reads
        assert {e["action"] for e in audit.events.values()} == {"create", "expiry"}

    asyncio.run(run())


def test_stale_lease_and_expired_legacy_result_cannot_survive(
    restricted, restart, clock, blob, cosmos, records, audit
):
    async def run():
        entry = await restricted(legacy=True)
        cosmos.records["tenant", sample_key(entry)]["expired"] = True
        orphan = await restricted("orphan")
        await cosmos.commit(
            "tenant", {sample_key(orphan): (None, {"lease": "old", "until": 9999999999})}
        )
        clock.advance(timedelta(days=89))
        await purge(restart())
        await purge(restart())
        assert not blob.objects and not blob.reads
        assert "legacy" not in records.reads and "invented derived" not in str(records.records)
        assert "lease" not in str(cosmos.records)
        assert [event["action"] for event in audit.events.values()] == ["expiry"]

    asyncio.run(run())


def test_failed_inventory_does_not_claim_healthy_purge(restricted, restart, records, clock, blob):
    async def run():
        await restricted()
        clock.advance(timedelta(days=89))
        worker = restart()
        failure = worker.telemetry.signals[Signal.PURGE_FAILURE] = Mock()
        heartbeat = worker.telemetry.signals[Signal.HEARTBEAT] = Mock()
        records.fail_next("read", TimeoutError())
        await purge(worker)
        assert failure.record.called and not heartbeat.record.called
        await purge(restart())
        assert not blob.objects

    asyncio.run(run())
