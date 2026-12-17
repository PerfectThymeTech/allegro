"""Publication, retention of referenced samples and private media failure boundaries."""

import asyncio
import json
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from azure.core.exceptions import ResourceNotFoundError

from evaluation.store import Store
from tests.samples import DATA, FRESH, PCM, TEXT, VOICE, new_draft, stage_voice, wav


def test_azure_objects_create_only_and_verify_absence():
    from evaluation.media import AzureBlob, Media

    async def run():
        container = AsyncMock()
        storage = Media(AzureBlob(container), Mock())
        download = Mock()
        download.chunks.return_value = aiter_of(PCM)
        container.download_blob.return_value = download
        await storage.promote("destination", PCM)
        container.upload_blob.assert_awaited_once_with("destination", PCM, overwrite=False)
        absent = ResourceNotFoundError()
        absent.error_code = "ContainerNotFound"
        client = AsyncMock()
        container.get_blob_client = Mock(return_value=client)
        client.get_blob_properties.side_effect = absent
        with pytest.raises(TimeoutError):
            await storage.erase("destination")
        absent.error_code = "BlobNotFound"
        await storage.erase("destination")
        assert container.download_blob.await_count == 1

    async def aiter_of(value):
        yield value

    asyncio.run(run())


def test_maximum_manifest_is_ordered_bounded_and_content_free(dataset_api, records, cosmos, audit):
    async def run():
        sample = {**FRESH, **TEXT, "expectedResult": "z" * 1100}
        body = {**DATA, "cases": [sample] * 2000}
        response = await dataset_api("POST", "/v1/datasets", 201, body)
        pin = response.headers["location"]
        ids = (await dataset_api("GET", pin, 200)).json()["content"]["cases"]
        assert len(ids) == len(set(ids)) == 2000
        page = (await dataset_api("GET", pin + "/cases?limit=100", 200)).json()
        assert page["total"] == 2000 and [c["id"] for c in page["items"]] == ids[:100]
        second = (
            await dataset_api("GET", pin + "/cases?limit=100&cursor=" + page["nextCursor"], 200)
        ).json()
        assert second["items"][0]["id"] == ids[100]
        await dataset_api("POST", "/v1/datasets", 422, {**DATA, "cases": [sample] * 2001})
        for item in (*records.records.values(), *cosmos.records.values(), *audit.events.values()):
            encoded = json.dumps(item)
            assert len(encoded.encode()) < 2_000_000
            assert TEXT["name"] not in encoded and "When do you open" not in encoded
            assert sample["expectedResult"] not in encoded

    asyncio.run(run())


def test_batch_version_shares_only_surviving_media(dataset_api, blob):
    send = dataset_api

    async def run():
        draft, case, etag = await stage_voice(send)
        created = await send("POST", draft + "/save", 201, etag=etag)
        pin = created.headers["location"]
        cases = [{"id": case}, {**TEXT, **FRESH}, {**TEXT, **FRESH, "name": "Another"}]
        version = await send(
            "POST", pin[:-3], 201, {**DATA, "cases": cases}, etag=created.headers["etag"]
        )
        assert version.json()["version"] == "v2"
        assert list(blob.objects.values()).count(PCM) == 1
        assert (await send("GET", pin, 200)).json()["content"]["cases"] == [case]
        await send("DELETE", pin, 204)
        assert (await send("GET", pin, 200)).json()["counts"] == {"cases": 1}
        path = version.headers["location"]
        assert len((await send("GET", path, 200)).json()["content"]["cases"]) == 3
        audio = path + "/cases/" + case + "/audio"
        played = await send("GET", audio, 200, roles=["Test.User"])
        assert (
            played.content == PCM and played.headers["content-type"] == "application/octet-stream"
        )
        await send("GET", audio, 403, roles=[])
        await send("DELETE", path, 204)
        assert not blob.objects

    asyncio.run(run())


def test_replacement_preserves_audio_and_original_clock(dataset_api, blob, clock, audit):
    async def run():
        draft = await new_draft(dataset_api)
        base = draft.headers["location"]
        options = {"etag": draft.headers["etag"], "key": "replay"}
        case = await dataset_api("POST", base + "/cases", 201, FRESH, **options)
        clock.advance(timedelta(days=1))
        first = clock.now()
        path = case.headers["location"]
        audio = await dataset_api(
            "PUT", path + "/audio", 204, wav(), media="audio/wav", etag=case.headers["etag"]
        )
        clock.advance(timedelta(days=2))
        replay = await dataset_api("POST", base + "/cases", 201, FRESH, **options)
        assert replay.json() == case.json() and replay.headers["etag"] == case.headers["etag"]
        saved = await dataset_api("PUT", path, 204, VOICE, etag=audio.headers["etag"])
        edit = await dataset_api(
            "PUT", path, 204, {**VOICE, "name": "Edited"}, etag=saved.headers["etag"]
        )
        assert len(blob.objects) == 2 and PCM in blob.objects.values()
        pin = await dataset_api("POST", base + "/save", 201, etag=edit.headers["etag"])
        case_url = pin.headers["location"] + "/cases/" + case.json()["caseId"]
        published = (await dataset_api("GET", case_url, 200)).json()
        assert published["firstStoredAt"] == first.isoformat()
        assert published["name"] == "Edited" and published["duration"] == 1
        audit.fail_next("append", TimeoutError())
        failed = await dataset_api("GET", case_url + "/audio", 503)
        assert failed.headers["content-type"] == "application/json"
        assert PCM not in failed.content
        await dataset_api("DELETE", "/v1/datasets/" + pin.json()["id"], 204)
        assert not blob.objects

    asyncio.run(run())


def test_staged_copy_cannot_be_reclassified_or_override_original(dataset_api, blob):
    async def run():
        source = await dataset_api(
            "POST", "/v1/datasets", 201, {**DATA, "cases": [{**FRESH, **TEXT}]}
        )
        pin = source.headers["location"]
        case = (await dataset_api("GET", pin, 200)).json()["content"]["cases"][0]
        draft = await new_draft(dataset_api)
        base = draft.headers["location"]
        origin = {
            "kind": "pinned_case_copy",
            "datasetId": source.json()["id"],
            "version": "v1",
            "caseId": case,
        }
        allocated = await dataset_api(
            "POST", base + "/cases", 201, {"origin": origin}, etag=draft.headers["etag"]
        )
        etag = allocated.headers["etag"]
        await dataset_api("PUT", allocated.headers["location"], 422, TEXT, etag=etag)
        lowered = await dataset_api(
            "PUT",
            base,
            422,
            {**DATA, "classification": "none", "cases": [allocated.json()["caseId"]]},
            etag=etag,
        )
        assert lowered.json()["code"] == "classification_downgrade"
        await dataset_api("DELETE", pin, 204)
        await dataset_api("POST", base + "/save", 201, etag=etag)
        assert len(blob.objects) == 1

    asyncio.run(run())


def test_pinned_copy_survives_source_deletion_and_keeps_clock(dataset_api, clock, blob):
    async def run():
        draft, case, etag = await stage_voice(dataset_api)
        source = await dataset_api("POST", draft + "/save", 201, etag=etag)
        original = source.headers["location"] + "/cases/" + case
        first = (await dataset_api("GET", original, 200)).json()["firstStoredAt"]
        clock.advance(timedelta(days=1))
        origin = {
            "kind": "pinned_case_copy",
            "datasetId": source.json()["id"],
            "version": "v1",
            "caseId": case,
        }
        dest = await dataset_api(
            "POST", "/v1/datasets", 201, {**DATA, "cases": [{"origin": origin}]}
        )
        assert list(blob.objects.values()).count(PCM) == 2
        await dataset_api("DELETE", source.headers["location"], 204)
        pin = dest.headers["location"]
        copied = (await dataset_api("GET", pin, 200)).json()["content"]["cases"][0]
        path = pin + "/cases/" + copied
        assert (await dataset_api("GET", path, 200)).json()["firstStoredAt"] == first
        assert (await dataset_api("GET", path + "/audio", 200)).content == PCM

    asyncio.run(run())


def test_interrupted_promotion_and_restart(
    dataset_api, blob, clock, settings, cosmos, records, audit, catalogue, monkeypatch
):
    async def run():
        draft, case, etag = await stage_voice(dataset_api)
        original = blob.objects.copy()
        create = blob.create

        async def lost_reply(key, data):
            await create(key, data)
            raise TimeoutError("synthetic failure")

        with monkeypatch.context() as m:
            m.setattr(blob, "create", lost_reply)
            await dataset_api("POST", draft + "/save", 503, etag=etag)
        clock.advance(timedelta(minutes=10))
        restarted = Store(
            settings, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue
        )
        await restarted.recover()
        assert blob.objects == original
        assert (await dataset_api("GET", draft + "/cases/" + case + "/audio", 200)).content == PCM
        blob.fail_next("delete", TimeoutError())
        await dataset_api("DELETE", draft, 202, etag=etag)
        await restarted.recover()
        assert not blob.objects

    asyncio.run(run())


def test_delete_wins_before_publication_fence(dataset_api, blob, cosmos, monkeypatch):
    async def run():
        draft, case, etag = await stage_voice(dataset_api)
        source = await dataset_api("POST", draft + "/save", 201, etag=etag)
        pin = source.headers["location"]
        commit = cosmos.commit

        async def remove_before_commit(partition, writes):
            if any(k.startswith("pin:") and k.endswith(":v2") for k in writes):
                await dataset_api("DELETE", pin, 204)
            await commit(partition, writes)

        monkeypatch.setattr(cosmos, "commit", remove_before_commit)
        await dataset_api(
            "POST",
            pin[:-3],
            409,
            {**DATA, "cases": [{"id": case}, {**TEXT, **FRESH}]},
            etag=source.headers["etag"],
        )
        assert not blob.objects
        await dataset_api("GET", pin[:-1] + "2", 404)

    asyncio.run(run())


def test_stale_locator_cannot_hide_last_reference(dataset_api, blob, cosmos, monkeypatch):
    async def run():
        draft, _, etag = await stage_voice(dataset_api)
        source = await dataset_api("POST", draft + "/save", 201, etag=etag)
        key = f"pin:datasets:{source.json()['id']}:v1"
        read = cosmos.read
        stale = await read("tenant", key)

        async def delayed(partition, item):
            if item == key:
                return stale.copy()
            return await read(partition, item)

        with monkeypatch.context() as m:
            m.setattr(cosmos, "read", delayed)
            result = await dataset_api(
                "DELETE", source.headers["location"], (202, 204), key="delete"
            )
            if result.status_code == 204:
                assert not blob.objects
        await dataset_api("DELETE", source.headers["location"], 204, key="delete")
        assert not blob.objects

    asyncio.run(run())


def test_wav_ceiling_and_stream_abort():
    from evaluation.media import pcm, stream
    from evaluation.validation import Refusal

    assert len(pcm(wav(bytes(28_800_000)))) == 28_800_000
    with pytest.raises(Refusal) as error:
        pcm(wav(bytes(28_800_002)))
    assert error.value.status == 413 and error.value.code == "audio_too_large"

    async def broken():
        yield PCM
        raise TimeoutError("provider details")

    async def run():
        failures = []
        output = stream(broken(), failures.append)
        assert await anext(output) == PCM
        with pytest.raises(RuntimeError, match="media_unavailable"):
            await anext(output)
        assert failures == ["blob"]

    asyncio.run(run())
