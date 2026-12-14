"""Synthetic retention drills with no dependency on the API process or model."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock

import pytest

from evaluation.observability import Signal
from evaluation.store import Store
from tests.contract.test_schema import schema
from tests.http import API
from tests.samples import DATA, REAL, TEXT, VOICE, copy_of, publish_text, reserve, wav


@pytest.fixture
def restart(settings, cosmos, records, audit, clock, blob):
    def create():
        # The scheduled job has no real-data read permission or inference client.
        return Store(settings, cosmos, records, audit, clock.now, blob=blob)

    return create


def test_late_model_reply_cannot_resurrect_expired_input(protected, restart, clock, blob):
    async def run():
        from evaluation.maintenance import enrich

        from evaluation.retention import purge

        saved, case = await publish_text(protected)
        worker = restart()
        worker.settings = replace(worker.settings, allow_real_personal_data=True)
        started = asyncio.Event()

        async def late(content, expires):
            started.set()
            clock.advance(timedelta(days=89))
            await purge(restart())
            assert not blob.objects
            return {
                key: {"status": "passed", "value": "late reply"}
                for key in ("name", "summary", "expectedResult")
            }

        await enrich(worker, late)
        assert started.is_set() and not blob.objects
        detail = await protected("GET", saved.headers["location"] + "/cases/" + case, 200)
        assert "late reply" not in detail.text

    asyncio.run(run())


def test_source_clock_versions_and_independent_purge(protected, restart, clock, blob, audit):
    async def run():
        from evaluation.retention import purge

        deadline = (clock.now() + timedelta(days=89)).isoformat()
        saved, case = await publish_text(protected)
        clock.advance(timedelta(days=60))
        copied = await protected(
            "POST", "/v1/datasets", 201, {**REAL, "cases": [copy_of(saved, case)]}
        )
        path = copied.headers["location"]
        copied_id = (await protected("GET", path, 200)).json()["content"]["cases"][0]
        await protected("DELETE", saved.headers["location"], 204)
        keep = {**REAL, "cases": [{"id": copied_id}]}
        newer = await protected("POST", path[:-3], 201, keep, etag=copied.headers["etag"])
        clock.advance(timedelta(days=29, microseconds=-1))
        detail = path + "/cases/" + copied_id
        assert (await protected("GET", detail, 200)).json()["expiresAt"] == deadline
        assert (await protected("GET", path, 200)).json()["nextExpiryAt"] == deadline
        clock.advance(timedelta(microseconds=1))
        for pin in [path, newer.headers["location"]]:
            projection = (await protected("GET", pin, 200)).json()
            assert projection["expiredCases"] == [{"id": copied_id, "expiresAt": deadline}]
            assert projection["nextExpiryAt"] is None and not projection["pinnable"]
            assert projection["reasonCode"] == "dataset_case_expired"
            page = (await protected("GET", pin + "/cases", 200)).json()
            assert page["items"][0]["status"] == "expired"
        expired = (await protected("GET", detail, 200)).json()
        schema(API, "ExpiredCase").validate(expired)
        assert TEXT["name"] not in str(expired)
        refused = await protected("POST", path[:-3], 422, keep, etag=newer.headers["etag"])
        assert refused.json()["code"] == "dataset_case_expired"
        assert refused.json()["path"] == "cases[0]"
        await protected(
            "POST", "/v1/datasets", 422, {**REAL, "cases": [copy_of(copied, copied_id)]}
        )
        assert blob.objects
        failed = restart()
        failure = Mock()
        failed.telemetry.signals[Signal.PURGE_FAILURE] = failure
        blob.fail_next("delete", TimeoutError())
        await purge(failed)
        failure.record.assert_called_once()
        clock.advance(timedelta(minutes=5))
        await purge(restart())
        assert not blob.objects
        clock.advance(timedelta(hours=24))
        await purge(restart())
        assert (await protected("GET", detail, 200)).json() == expired
        assert len([e for e in audit.events.values() if e["action"] == "expiry"]) == 1
        await protected("POST", path[:-3], 201, REAL, etag=newer.headers["etag"])

    asyncio.run(run())


def test_audio_draft_cutoff_and_no_wait_for_audit(protected, restart, clock, blob, audit):
    async def run():
        from evaluation.retention import purge

        paths = []
        for publish in (True, False):
            draft = await protected(
                "POST", "/v1/drafts", 201, {"kind": "datasets", "changes": REAL}
            )
            case = await reserve(protected, draft)
            path = case.headers["location"]
            upload = await protected(
                "PUT", path + "/audio", 204, wav(), media="audio/wav", etag=case.headers["etag"]
            )
            edit = await protected("PUT", path, 204, VOICE, etag=upload.headers["etag"])
            if publish:
                saved = await protected(
                    "POST", draft.headers["location"] + "/save", 201, etag=edit.headers["etag"]
                )
                path = saved.headers["location"] + "/cases/" + case.json()["caseId"]
            paths.append(path)
            await protected("GET", path + "/audio", 200)
            await protected("GET", path + "/audio", 403, roles=["Test.User"])
        assert len(blob.objects) == 4 and set(blob.objects) == blob.tagged
        clock.advance(timedelta(days=89))
        for path in paths:
            result = await protected("GET", path + "/audio", 410)
            assert result.json()["code"] == "case_expired"
        base = draft.headers["location"]
        assert (await protected("GET", base, 200)).json()["staging"] == []
        await protected("POST", base + "/save", 422, etag=edit.headers["etag"])
        audit.fail_next("append", TimeoutError())
        await purge(restart())
        assert not blob.objects
        await purge(restart())
        await restart().recover()
        assert len([e for e in audit.events.values() if e["action"] == "expiry"]) == 2
        assert (await protected("GET", paths[0], 200)).json()["duration"] == 1

    asyncio.run(run())


def test_raise_overdue_history_without_extending_lifetime(protected, restart, clock, blob):
    async def run():
        from evaluation.retention import purge

        kept, _ = await publish_text(protected, DATA)
        raised, case = await publish_text(protected, DATA)
        assert not blob.tagged
        clock.advance(timedelta(days=100))
        path = raised.headers["location"]
        await protected("POST", path[:-3], 201, REAL, etag=raised.headers["etag"])
        await purge(restart())
        assert (await protected("GET", path, 200)).json()["expiredCases"][0]["id"] == case
        assert len(blob.objects) == 1 and next(iter(blob.objects)).startswith(kept.json()["id"])

    asyncio.run(run())


def test_raise_tags_existing_objects_and_retries_unverified_delete(protected, restart, clock, blob):
    async def run():
        from evaluation.retention import purge

        saved, _ = await publish_text(protected, DATA)
        await protected(
            "POST", saved.headers["location"][:-3], 201, REAL, etag=saved.headers["etag"]
        )
        await purge(restart())
        assert blob.tagged and blob.tagged == set(blob.objects)
        clock.advance(timedelta(days=89))
        delete = blob.delete

        async def lost(key):
            pass

        blob.delete = lost
        worker = restart()
        failure = Mock()
        worker.telemetry.signals[Signal.PURGE_FAILURE] = failure
        await purge(worker)
        failure.record.assert_called_once()
        assert blob.objects
        blob.delete = delete
        await purge(restart())
        assert not blob.objects

    asyncio.run(run())
