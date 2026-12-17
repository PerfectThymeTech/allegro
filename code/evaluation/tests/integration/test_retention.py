"""Restricted fixtures must expire even when the primary application is stopped."""

import asyncio
from datetime import timedelta
from unittest.mock import Mock

import pytest

from evaluation.observability import Signal
from evaluation.retention import detail, projection, purge, sample_key
from tests.contract.test_schema import schema
from tests.http import API
from tests.samples import DATA, copy_of, publish_text


def test_original_deadline_and_structured_only_history(
    restricted, restart, dataset_api, clock, records, blob, audit
):
    async def run():
        entry = await restricted(shared=True, legacy=True)
        due = clock.now() + timedelta(days=89)
        path = "/v1/datasets/original/versions/v1"
        clock.advance(timedelta(days=89, microseconds=-1))
        before = projection({"case": entry}, clock.now(), restricted=True)
        assert before["nextExpiryAt"] == due.isoformat() and not before["pinnable"]
        await dataset_api("GET", path, 403)
        clock.advance(timedelta(microseconds=1))
        assert projection({"case": entry}, clock.now(), restricted=True) == {
            "nextExpiryAt": None,
            "expiredCases": [{"id": "case", "expiresAt": due.isoformat()}],
            "pinnable": False,
            "reasonCode": "dataset_case_expired",
        }
        expected = {
            "id": "case",
            "status": "expired",
            "scenarioTag": "hours",
            "channel": "voice",
            "duration": 1,
            "expectedTarget": {"kind": "agent", "id": "shop"},
            "expiresAt": due.isoformat(),
        }
        schema(API, "ExpiredCase").validate(expected)
        assert await detail(restart(), "case", entry, True) == expected
        for pin in (path, path[:-1] + "2"):
            await dataset_api("GET", pin + "/cases/case", 403)
            await dataset_api("GET", pin + "/cases/case/audio", 403)
        await dataset_api("POST", path[:-3], 403, {**DATA, "cases": ["case"]}, etag='"1"')
        await purge(restart())
        await purge(restart())
        assert not blob.objects and not blob.reads
        assert "legacy" not in records.reads and "invented derived" not in str(records.records)
        assert not any(k in str(records.records) for k in ("textRef", "audioRef", "firstStoredAt"))
        assert [e["action"] for e in audit.events.values()].count("expiry") == 1
        assert "invented" not in str(audit.events)

    asyncio.run(run())


def test_independent_recovery_retries_copies_drafts_and_legacy_results(
    restricted, restart, clock, records, blob, audit, cosmos
):
    async def run():
        entry = await restricted(legacy=True)
        await restricted("copy", member=True)
        await restricted("pending", draft=True)
        await purge(restart())
        assert set(blob.objects) == blob.tagged and len(blob.tagged) == 6
        assert not blob.reads
        clock.advance(timedelta(days=89))
        failed = restart()
        failures = failed.telemetry.signals[Signal.PURGE_FAILURE] = Mock()
        heartbeat = failed.telemetry.signals[Signal.HEARTBEAT] = Mock()
        blob.fail_next("delete", TimeoutError())
        audit.fail_next("append", TimeoutError())
        await purge(failed)
        assert failures.record.called and not heartbeat.record.called
        clock.advance(timedelta(minutes=5))
        retry = restart()
        late = retry.telemetry.signals[Signal.PURGE_LATE] = Mock()
        await purge(retry)
        assert late.record.called
        assert not blob.objects and not blob.reads
        assert "legacy" not in records.reads and ("tenant:legacy", "legacy") not in records.records
        assert "publication" not in cosmos.records.get(("tenant", sample_key(entry)), {})
        clock.advance(timedelta(hours=24))
        await purge(restart())
        await restart().recover()
        assert not blob.objects
        assert [e["action"] for e in audit.events.values()] == ["expiry"] * 3
        assert "invented" not in str(audit.events)

    asyncio.run(run())


@pytest.mark.parametrize("target", ["blob", "legacy"])
def test_silent_delete_failure_is_not_success(
    target, restricted, restart, clock, blob, records, audit, monkeypatch
):
    async def run():
        await restricted(legacy=True)
        clock.advance(timedelta(days=89))
        worker = restart()
        failure = worker.telemetry.signals[Signal.PURGE_FAILURE] = Mock()

        async def lost(*args):
            pass

        with monkeypatch.context() as patch:
            patch.setattr(blob if target == "blob" else records, "delete", lost)
            await purge(worker)
        assert failure.record.called and not audit.events
        await purge(restart())
        assert not blob.objects and not blob.reads
        assert "legacy" not in records.reads and ("tenant:legacy", "legacy") not in records.records
        assert len(audit.events) == 1

    asyncio.run(run())


def test_non_personal_copy_keeps_its_clock_and_survives_source_deletion(
    dataset_api, restart, clock, blob
):
    async def run():
        first = clock.now().isoformat()
        saved, case = await publish_text(dataset_api, DATA)
        clock.advance(timedelta(days=60))
        copied = await dataset_api(
            "POST", "/v1/datasets", 201, {**DATA, "cases": [copy_of(saved, case)]}
        )
        await dataset_api("DELETE", saved.headers["location"], 204)
        clock.advance(timedelta(days=100))
        await purge(restart())
        path = copied.headers["location"]
        snapshot = (await dataset_api("GET", path, 200)).json()
        assert snapshot["pinnable"] and not snapshot["nextExpiryAt"]
        uri = path + "/cases/" + snapshot["content"]["cases"][0]
        assert (await dataset_api("GET", uri, 200)).json()["firstStoredAt"] == first
        assert len(blob.objects) == 1 and not blob.tagged

    asyncio.run(run())


def test_retry_after_manifest_conflict_preserves_eligible_sibling(
    restricted, restart, clock, records, blob, audit
):
    async def run():
        await restricted(member=True)
        chunk = records.records["tenant:originalv1", "cases:0"]
        sibling = {"firstStoredAt": clock.now().isoformat(), "textRef": "ordinary.json"}
        chunk["entries"].append(["ordinary", sibling])
        blob.objects["ordinary.json"] = b"synthetic"
        worker = restart()
        pin = "pin:datasets:original:v1"
        locator = await worker._get(pin)
        await worker._fence({pin: {**locator, "count": 2}})
        clock.advance(timedelta(days=89))
        records.fail_next("commit", FileExistsError())
        await purge(worker)
        await purge(restart())
        entries = await worker._entries({**locator, "count": 2})
        assert entries["ordinary"] == sibling
        assert set(blob.objects) == {"ordinary.json"}
        assert not blob.reads and not blob.tagged
        assert len(audit.events) == 1
        assert projection(entries, clock.now())["reasonCode"] == "dataset_case_expired"

    asyncio.run(run())
