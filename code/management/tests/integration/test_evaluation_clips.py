"""Made-up audio clips: who may upload, what is refused, what is stored and what is deleted."""

import asyncio
import json
import logging
import struct
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from management_app.adapters.clip_store import ClipStore
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.api.clips import create_router
from management_app.observability import Telemetry
from management_app.services import evaluation_clips
from management_app.services.evaluation import EvaluationService
from management_app.services.evaluation_clips import MAX_BYTES, Clips
from tests.contract.test_recordings import EDITOR, TESTER, browser
from tests.evaluation_double import (
    CALLER,
    DATASET,
    JUDGE,
    PRIVATE,
    AuditDouble,
    BlobsDouble,
    ControlDouble,
)
from tests.integration.test_evaluation import EDITOR as ACTOR
from tests.integration.test_evaluation import ITEM_IDS, documents, spoken
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key
from tests.wav import wav


@pytest.fixture
def setup(security, monkeypatch, tmp_path):
    identity, _ = security
    blobs, control, telemetry = BlobsDouble(), ControlDouble(), Mock()
    clips = Clips(
        ClipStore(blobs),
        EvaluationStore(control, AuditDouble()),
        telemetry,
        clock=lambda: blobs.now,
    )
    # A named file would stay visible here, if one were left behind.
    monkeypatch.setattr(evaluation_clips.tempfile, "tempdir", str(tmp_path))
    return SimpleNamespace(
        identity=identity,
        blobs=blobs,
        control=control,
        telemetry=telemetry,
        clips=clips,
        files=tmp_path,
        headers=browser(identity, roles=(EDITOR,)),
    )


async def send(setup, parts, headers=None, clips=None):
    """The status and the answer, and how many messages of the body were read."""
    app = FastAPI()
    app.include_router(create_router(setup.identity, TESTER, clips))
    messages = [{"type": "http.request", "body": part, "more_body": True} for part in parts]
    waiting, sent = iter([*messages, {"type": "http.request", "body": b""}]), []
    read = 0

    async def receive():
        nonlocal read
        read += 1
        return next(waiting)

    async def answer(message):
        sent.append(message)

    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/v1/evaluation/clips",
        "raw_path": b"/v1/evaluation/clips",
        "query_string": b"",
        "headers": [
            (name.lower().encode(), value.encode())
            for name, value in (setup.headers if headers is None else headers).items()
        ],
        "server": ("testserver", 443),
    }
    await app(scope, receive, answer)
    assert (b"cache-control", b"private, no-store") in sent[0]["headers"]
    return sent[0]["status"], json.loads(sent[1]["body"]), read


def upload(setup, data, headers=None):
    return asyncio.run(send(setup, [data], headers, setup.clips))[:2]


def test_an_editor_uploads_a_clip(setup):
    status, answer = upload(setup, wav(12_001, rate=24_000))
    assert status == 201 and answer["durationMs"] == 501
    ((name, blob),) = setup.blobs.blobs.items()
    assert name == f"clips/{answer['id']}" and blob.data == wav(12_001, rate=24_000)


def test_only_an_editor_with_the_setting_can_upload(setup):
    def refused(headers, clips):
        return asyncio.run(send(setup, [wav()], headers, clips))

    tester = browser(setup.identity, roles=(TESTER,))
    assert refused(tester, setup.clips) == (403, {"code": "forbidden"}, 0)
    signed_out = {name: value for name, value in setup.headers.items() if name != "Cookie"}
    assert refused(signed_out, setup.clips) == (401, {"code": "signed_out"}, 0)
    for change in ({"Origin": "https://other.example"}, {"X-CSRF-Token": "wrong"}):
        assert refused(setup.headers | change, setup.clips) == (403, {"code": "forbidden"}, 0)
    # Without a storage address, so with a missing setting and with `enabled`.
    assert refused(setup.headers, None) == (503, {"code": "unavailable"}, 0)
    assert not setup.blobs.blobs


def test_one_byte_too_much_is_refused(setup):
    declared = setup.headers | {"Content-Length": str(MAX_BYTES + 1)}
    result = asyncio.run(send(setup, [b"x"], declared, setup.clips))
    assert result == (413, {"code": "too_large"}, 0)
    parts = [bytes(MAX_BYTES), b"x", b"never read"]
    result = asyncio.run(send(setup, parts, None, setup.clips))
    assert result == (413, {"code": "too_large"}, 2)
    assert upload(setup, wav(600 * 8000 + 1)) == (422, {"code": "too_long"})
    assert not setup.blobs.blobs
    # The longest clip fits in the size limit at the highest rate.
    assert upload(setup, wav(600 * 24_000, rate=24_000))[1]["durationMs"] == 600_000


def test_other_parts_may_repeat_but_not_the_format(setup):
    note = struct.pack("<4sI", b"LIST", 4) + b"note"
    assert upload(setup, wav(extra=note * 2))[1]["durationMs"] == 100
    form = wav()[12:36]
    assert upload(setup, wav(extra=form)) == (422, {"code": "damaged"})
    assert upload(setup, wav(extra=note * 100)) == (422, {"code": "damaged"})


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"ID3\x04" + bytes(400), "format"),
        (wav(channels=2), "format"),
        (wav(bits=8), "format"),
        (wav(tag=3, bits=32), "format"),
        (wav(tag=3), "format"),
        (wav(rate=44_100), "format"),
        (wav()[:-100], "damaged"),
        (wav() + b"more", "damaged"),
        (wav(claimed=0xFFFFFFFF), "damaged"),
        (wav(claimed=800), "damaged"),
        (wav(0), "damaged"),
        (wav()[:9], "damaged"),
        (b"", "damaged"),
    ],
)
def test_a_wrong_or_damaged_file_is_refused(setup, data, code):
    assert upload(setup, data) == (422, {"code": code})
    assert not setup.blobs.blobs


def test_a_refused_or_broken_upload_stores_nothing(setup, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)

    async def broken():
        yield wav()[:100]
        raise ConnectionResetError

    async def slow():
        yield wav()
        await asyncio.sleep(3600)

    async def refused(parts):
        with pytest.raises(evaluation_clips.ClipRefused) as error:
            await setup.clips.add(parts)
        assert not setup.blobs.blobs and not list(setup.files.iterdir())
        return error.value.code

    assert asyncio.run(refused(broken())) == "unavailable"
    monkeypatch.setattr(evaluation_clips, "UPLOAD_SECONDS", 0.05)
    assert asyncio.run(refused(slow())) == "time_limit"
    monkeypatch.undo()
    setup.blobs.failing = True
    assert upload(setup, wav()) == (503, {"code": "unavailable"})
    # A refusal frees its place.
    setup.blobs.failing = False
    assert upload(setup, wav())[0] == 201
    assert PRIVATE not in caplog.text and "clip-" not in caplog.text


def test_a_third_upload_at_a_time_is_refused(setup):
    async def scenario():
        release = asyncio.Event()

        async def waiting():
            await release.wait()
            yield wav()

        first = [asyncio.create_task(setup.clips.add(waiting())) for _ in range(2)]
        await asyncio.sleep(0)
        assert (await send(setup, [wav()], None, setup.clips))[:2] == (429, {"code": "busy"})
        release.set()
        await asyncio.gather(*first)
        assert (await send(setup, [wav()], None, setup.clips))[0] == 201

    asyncio.run(scenario())


def cleanup(setup, hours):
    setup.blobs.now += timedelta(hours=hours)
    asyncio.run(setup.clips.clean())
    return setup.telemetry.event.call_args.args


def stored_clip(setup):
    upload(setup, wav())
    ((name, blob),) = setup.blobs.blobs.items()
    return {
        "id": name.removeprefix("clips/"),
        "durationMs": 100,
        "digest": blob.metadata["digest"],
    }


async def use(setup, clip):
    """Version 1 of a dataset has the clip, version 2 doesn't, and then it is archived."""
    case = DATASET["cases"][0] | {"channel": "voice", "clip": clip}
    store = EvaluationStore(setup.control, AuditDouble())
    etag = None
    for number, cases in ((1, [case]), (2, DATASET["cases"])):
        item, version = documents("dataset", DATASET | {"cases": cases}, number, archived=False)
        assert await store.commit(item, version, etag)
        _, etag = await store.item(item.id)
    archived, _ = documents("dataset", DATASET, 2, archived=True)
    assert await store.commit(archived, None, etag)


@pytest.mark.parametrize("losing", [False, True])
def test_a_clip_that_was_never_saved_is_deleted_within_24_hours(setup, losing):
    # Callers and judges have no cases, and that is no damage.
    store = EvaluationStore(setup.control, AuditDouble())
    for kind, content in (("caller", CALLER), ("judge", JUDGE)):
        assert asyncio.run(store.commit(*documents(kind, content), None))
    setup.blobs.losing = losing
    assert upload(setup, wav())[0] == (503 if losing else 201)
    assert cleanup(setup, 21) == ("evaluation.clip_cleanup", "success")
    assert len(setup.blobs.blobs) == 1
    assert cleanup(setup, 2) == ("evaluation.clip_cleanup", "success")
    assert not setup.blobs.blobs


def test_a_clip_in_an_old_version_of_an_archived_dataset_stays(setup):
    asyncio.run(use(setup, stored_clip(setup)))
    assert cleanup(setup, 1000) == ("evaluation.clip_cleanup", "success")
    assert len(setup.blobs.blobs) == 1


def test_a_clip_that_is_saved_while_the_clean_up_runs_stays(setup, monkeypatch):
    clip, listed = stored_clip(setup), setup.blobs.list_blobs

    async def list_blobs(**values):
        async for blob in listed(**values):
            yield blob
        await use(setup, clip)

    monkeypatch.setattr(setup.blobs, "list_blobs", list_blobs)
    cleanup(setup, 23)
    assert len(setup.blobs.blobs) == 1


@pytest.mark.parametrize(
    "damaged",
    ["", "clip", "a case", "all cases", "no number", "0 and no cases", "0 and a clip"],
)
def test_a_failed_or_damaged_query_deletes_nothing(setup, damaged):
    clip = stored_clip(setup)
    asyncio.run(use(setup, clip))
    if damaged:
        (version,) = [row for row in setup.control.documents.values() if row["id"].endswith("-v1")]
        if damaged == "clip":
            version["content"]["cases"][0]["clip"] = {"digest": clip["digest"]}
        elif damaged == "a case":
            version["content"]["cases"] = version["content"]["cases"][1:]
        elif damaged == "no number":
            del version["cases"]
        elif damaged.startswith("0"):
            version["cases"] = 0
        if damaged.endswith("no cases") or damaged == "all cases":
            del version["content"]["cases"]
    setup.control.failing = not damaged
    assert cleanup(setup, 23) == ("evaluation.clip_cleanup", "failure")
    assert len(setup.blobs.blobs) == 1


def player(setup, clips):
    app = FastAPI()
    app.include_router(create_router(setup.identity, TESTER, clips))
    return TestClient(app, base_url="https://testserver")


def test_only_editors_and_testers_can_play(setup):
    clip = stored_clip(setup)
    path = f"/v1/evaluation/clips/{clip['id']}/audio"
    with player(setup, setup.clips) as client:
        for role in (EDITOR, TESTER):
            whole = client.get(path, headers=browser(setup.identity, roles=(role,)))
            assert whole.status_code == 200 and whole.content == wav()
            assert whole.headers["content-type"] == "audio/wav"
            assert whole.headers["cache-control"] == "private, no-store"
        other = browser(setup.identity, roles=("Other.Role",))
        assert client.get(path, headers=other).status_code == 403
        client.cookies.clear()
        assert client.get(path).status_code == 401
    with player(setup, None) as client:
        assert client.get(path, headers=setup.headers).status_code == 503


def test_a_jump_gets_exactly_the_asked_bytes(setup, monkeypatch):
    monkeypatch.setattr(evaluation_clips, "PART_BYTES", 100)
    clip, data = stored_clip(setup), wav()
    # Only an old version of an archived dataset uses this clip.
    asyncio.run(use(setup, clip))
    path = f"/v1/evaluation/clips/{clip['id']}/audio"
    with player(setup, setup.clips) as client:

        def ask(span, path=path):
            return client.get(path, headers=setup.headers | {"Range": span})

        for span, part in (
            ("bytes=700-", data[700:]),
            ("bytes=44-345", data[44:346]),
            ("bytes=-50", data[-50:]),
        ):
            answer = ask(span)
            assert answer.status_code == 206 and answer.content == part
            first = len(data) - len(part) if span != "bytes=44-345" else 44
            last = first + len(part) - 1
            assert answer.headers["content-range"] == f"bytes {first}-{last}/{len(data)}"
        outside = ask(f"bytes={len(data)}-")
        assert outside.status_code == 416
        assert outside.headers["content-range"] == f"bytes */{len(data)}"
        for unknown in (f"clip-{0:032x}", "clips"):
            assert ask("bytes=0-", f"/v1/evaluation/clips/{unknown}/audio").status_code == 404
        # The storage fails, and its details stay on the server.
        setup.blobs.failing = True
        failed = ask("bytes=0-")
        assert (failed.status_code, failed.json()) == (503, {"code": "unavailable"})
        assert PRIVATE not in str(failed.headers)


def test_a_fifth_playback_at_a_time_is_refused(setup):
    path = f"/v1/evaluation/clips/{stored_clip(setup)['id']}/audio"
    with player(setup, setup.clips) as client:
        setup.clips.playing = evaluation_clips.PLAYBACKS
        assert client.get(path, headers=setup.headers).status_code == 429
        setup.clips.playing -= 1
        for _ in range(2):
            assert client.get(path, headers=setup.headers).status_code == 200


def test_nothing_private_is_in_logs_audit_record_or_addresses(setup, validator, caplog):
    caplog.set_level(logging.DEBUG)
    setup.clips.telemetry = Telemetry("management", "local")
    name, spoken_text, file_name, audio = private = (
        "Invented name of a case",
        "Invented words of a caller.",
        "invented-file-name.wav",
        "Invented sound, even",
    )
    # The last samples of the clip.
    data = wav()[: -len(audio)] + audio.encode()
    # The page sends no file name, but another client could.
    headers = setup.headers | {"Content-Disposition": f'attachment; filename="{file_name}"'}
    audit = AuditDouble()
    store = EvaluationStore(setup.control, audit)
    service = EvaluationService(store, validator.detector, clips=setup.clips)
    with player(setup, setup.clips) as client:
        sent = client.post("/v1/evaluation/clips", content=data, headers=headers)
        ((address, blob),) = setup.blobs.blobs.items()
        clip = sent.json() | {"digest": blob.metadata["digest"]}
        content = spoken(clip, name=name, turns=[spoken_text])
        asyncio.run(service.save(ACTOR, "dataset", ITEM_IDS["dataset"], content, 0))
        played = client.get(f"/v1/evaluation/clips/{clip['id']}/audio", headers=setup.headers)
    stored = str(setup.control.documents)
    assert name in stored and spoken_text in stored and played.content == data
    assert caplog.text and audit.documents
    answers = str([sent.headers, sent.text, played.headers, str(played.url)])
    seen = caplog.text + str(audit.documents) + address + str(blob.metadata) + answers
    assert not [text for text in private if text in seen]
