"""Voice sample API: the editor role, unknown voices, missing clips and playing a clip."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import IdentityDouble, problem
from tests.contract.test_releases_api import Audit

CLIP = b"RIFF" + bytes(96)
SAMPLE = "/v2/voices/quartz/sample"


@pytest.fixture
def samples(tmp_path):
    from management_app.api.voice_samples import create_router

    folder = tmp_path / "voice_samples"
    folder.mkdir()
    (folder / "quartz.wav").write_bytes(CLIP)
    (tmp_path / "private.wav").write_bytes(CLIP)
    identity, audit = IdentityDouble(), Audit()
    app = FastAPI()
    app.include_router(create_router(identity=identity, audit=audit, folder=folder))
    with TestClient(app) as client:
        yield client, identity, audit, folder


def test_an_editor_gets_the_clip_whole_or_in_part(samples):
    client, _identity, audit, _folder = samples
    whole = client.get(SAMPLE)
    assert (whole.status_code, whole.content) == (200, CLIP)
    assert whole.headers["content-type"] == "audio/wav"
    assert whole.headers["cache-control"] == "no-store"
    part = client.get(SAMPLE, headers={"Range": "bytes=0-3"})
    assert (part.status_code, part.content) == (206, b"RIFF")
    assert part.headers["cache-control"] == "no-store"
    assert audit.revisions == []


@pytest.mark.parametrize("mode,status", [("anonymous", 401), ("forbidden", 403)])
@pytest.mark.parametrize("voice", ["quartz", "unknown"])
def test_everyone_else_is_refused_before_the_voice_is_looked_at(samples, mode, status, voice):
    client, identity, audit, _folder = samples
    identity.mode = mode
    problem(client.get(f"/v2/voices/{voice}/sample"), status)
    assert audit.revisions == [("authorization.check", "denied", "anonymous")]


@pytest.mark.parametrize("voice", ["unknown", "QUARTZ", "quartz.wav", "..%2Fprivate", "%2e%2e"])
def test_a_name_that_is_not_in_the_list_never_becomes_a_path(samples, voice):
    client, *_ = samples
    assert client.get(f"/v2/voices/{voice}/sample").status_code == 404


def test_without_any_clip_every_voice_is_unknown(samples):
    from management_app.api.voice_samples import clips

    client, _identity, _audit, folder = samples
    (folder / "quartz.wav").unlink()
    folder.rmdir()
    assert clips(folder) == {}
    assert problem(client.get(SAMPLE), 404)["code"] == "voice_sample_not_found"


def test_a_folder_that_cannot_be_listed_is_a_problem_document(samples):
    client, _identity, _audit, folder = samples
    (folder / "quartz.wav").unlink()
    folder.rmdir()
    folder.touch()
    assert problem(client.get(SAMPLE), 503)["code"] == "voice_sample_unavailable"


def test_a_clip_that_cannot_be_read_is_a_problem_document(samples, monkeypatch):
    client, _identity, _audit, folder = samples
    monkeypatch.setattr(
        "management_app.api.voice_samples.clips", lambda _folder: {"quartz": folder / "gone.wav"}
    )
    assert problem(client.get(SAMPLE), 503)["code"] == "voice_sample_unavailable"
