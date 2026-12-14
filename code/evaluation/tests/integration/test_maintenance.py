"""Run the ASGI lifespan and independent workers with synthetic providers."""

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from evaluation.api import create_app
from evaluation.observability import Signal
from evaluation.retention import purge
from evaluation.settings import EDITOR, READER
from evaluation.store import Store
from tests.http import sender
from tests.samples import DATA, REAL, TEXT, publish_text, reserve

CHECKS = {
    "name": {"status": "passed", "value": "Opening hours"},
    "expectedResult": {"status": "failed"},
    "summary": {"status": "missing"},
}


@pytest.fixture
def worker(real_settings, cosmos, records, audit, clock, blob):
    return Store(real_settings, cosmos, records, audit, clock.now, blob=blob)


def test_lifespan_wakes_after_save_without_waiting_for_inference(
    real_settings, cosmos, records, audit, clock, blob, catalogue, assertion
):
    async def run():
        started, release = asyncio.Event(), asyncio.Event()
        finished = asyncio.Event()
        append = audit.append

        async def observe(key, event):
            await append(key, event)
            if event["action"] == "check":
                finished.set()

        audit.append = observe

        async def process(case, due):
            assert set(case) == {"name", "expectedResult", "turns"}
            assert due == clock.now() + timedelta(days=89)
            started.set()
            await release.wait()
            return CHECKS

        app = create_app(
            real_settings,
            cosmos,
            records,
            audit,
            clock.now,
            blob=blob,
            catalogue=catalogue,
            processor=process,
        )
        send = sender(app, assertion)
        async with asyncio.timeout(5), app.router.lifespan_context(app):
            await asyncio.sleep(0)

            async def authorized(*args, **kwargs):
                return await send(*args, roles=[EDITOR, READER], **kwargs)

            saved, case = await publish_text(authorized)
            await started.wait()
            path = saved.headers["location"] + "/cases/" + case
            active = (await authorized("GET", path, 200)).json()
            assert active["checked"]["name"] == {"status": "pending"}
            release.set()
            await finished.wait()
            completed = (await authorized("GET", path, 200)).json()
            assert completed["checked"] == CHECKS and completed["name"] == TEXT["name"]

    asyncio.run(run())


def test_restart_reclassification_lease_and_partial_survival(
    protected, worker, clock, audit, blob, records
):
    async def run():
        from evaluation.maintenance import enrich

        saved, case = await publish_text(protected, DATA)
        draft = await protected("POST", "/v1/drafts", 201, {"kind": "datasets", "changes": REAL})
        reserved = await reserve(protected, draft)
        await protected(
            "PUT", reserved.headers["location"], 204, TEXT, etag=reserved.headers["etag"]
        )
        process = AsyncMock(return_value=CHECKS)
        await enrich(worker, process)
        process.assert_not_awaited()
        pin = saved.headers["location"]
        await protected(
            "POST", pin[:-3], 201, {**REAL, "cases": [{"id": case}]}, etag=saved.headers["etag"]
        )
        clock.advance(timedelta(hours=2))
        backlog = Mock()
        worker.telemetry.signals[Signal.BACKLOG] = backlog
        audit.fail_next("append", TimeoutError())
        await enrich(worker, process)
        await worker.recover()
        clock.advance(timedelta(minutes=6))
        await asyncio.gather(enrich(worker, process), enrich(worker, process))
        await enrich(worker, process)
        process.assert_awaited_once()
        assert any(c.args[0] >= 7200 for c in backlog.record.call_args_list)
        events = [e for e in audit.events.values() if e["action"] == "check"]
        assert len(events) == 3
        assert {e["field"]: e["outcome"] for e in events} == {
            k: v["status"] for k, v in CHECKS.items()
        }
        assert "Opening hours" not in str(audit.events)
        clock.advance(timedelta(days=89))
        late = Mock()
        worker.telemetry.signals[Signal.PURGE_LATE] = late
        await purge(worker)
        assert late.record.called and not blob.objects
        result = await protected("GET", pin + "/cases/" + case, 200)
        assert result.json()["checked"] == {"name": "Opening hours"}
        await protected("GET", pin + "/cases/" + case, 403, roles=[EDITOR])
        await protected("DELETE", "/v1/datasets/" + saved.json()["id"], 204)
        assert "Opening hours" not in str(records.records)

    asyncio.run(run())


def test_deletion_fences_reply_and_outage_has_terminal_field_audit(protected, worker, audit):
    async def run():
        from evaluation.maintenance import enrich

        saved, _ = await publish_text(protected)

        async def delete(case, due):
            await protected("DELETE", saved.headers["location"], 204)
            return CHECKS

        await enrich(worker, delete)
        assert "Opening hours" not in str((worker.control.records, worker.records.records))
        next_saved, next_case = await publish_text(protected)
        failure = AsyncMock(side_effect=TimeoutError("private detail"))
        await enrich(worker, failure)
        await enrich(worker, failure)
        failure.assert_awaited_once()
        detail = await protected("GET", next_saved.headers["location"] + "/cases/" + next_case, 200)
        assert detail.json()["checked"] == {key: {"status": "unverified"} for key in CHECKS}
        assert (
            len(
                [
                    e
                    for e in audit.events.values()
                    if e["action"] == "check" and e["entityId"] == next_case
                ]
            )
            == 3
        )
        assert "private detail" not in str(audit.events)

    asyncio.run(run())


def test_delete_during_read_prevents_disclosure(protected, worker, blob):
    async def run():
        from evaluation.maintenance import enrich

        saved, _ = await publish_text(protected)
        read = blob.read

        async def racing_read(key):
            data = await read(key)
            blob.read = read
            await protected("DELETE", saved.headers["location"], 204)
            return data

        blob.read = racing_read
        processor = AsyncMock(return_value=CHECKS)
        await enrich(worker, processor)
        processor.assert_not_awaited()
        assert not blob.objects

    asyncio.run(run())
