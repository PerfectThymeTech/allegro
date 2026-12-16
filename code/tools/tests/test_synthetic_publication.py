"""Publication checks use offline GitHub responses and immutable in-memory OCI bytes."""

import hashlib
import json
from pathlib import Path

import pytest
from synthetic_fixtures import github_responses, reviewed_release


@pytest.fixture
def publication(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import synthetic_publication

    return synthetic_publication


@pytest.mark.parametrize(
    "fault", ["fork", "head", "author", "bot", "permission", "dismissed", "changes", "none"]
)
def test_effective_review_at_exact_head(publication, fault):
    data = github_responses()
    release = reviewed_release()
    review = data["reviews"][0]
    if fault == "fork":
        data["pull"]["head"]["repo"]["id"] = 42
    elif fault == "head":
        data["pull"]["head"]["sha"] = "1" * 40
    elif fault == "author":
        data["commit"]["author"] = review["user"]
    elif fault == "bot":
        review["user"]["type"] = "Bot"
    elif fault == "permission":
        data["permission"]["permission"] = "read"
    elif fault != "none":
        state = "DISMISSED" if fault == "dismissed" else "CHANGES_REQUESTED"
        data["reviews"].append({**review, "id": 999, "state": state})
    if fault == "none":
        assert publication.review(release, data) == review["id"]
    else:
        with pytest.raises(ValueError):
            publication.review(release, data)


def test_reviews_are_not_truncated_at_first_page(publication):
    calls = []

    def fetch(path):
        calls.append(path)
        return list(range(100)) if len(calls) == 1 else [100]

    assert publication.pages(fetch, "pulls/101/reviews") == list(range(101))
    assert calls[-1].endswith("per_page=100&page=2")


def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def image(release):
    blobs = {}

    def descriptor(data, kind):
        blobs[sha(data)] = data
        return {
            "digest": sha(data),
            "size": len(data),
            "mediaType": "application/vnd.oci.image." + kind,
        }

    config = json.dumps(
        {
            "os": "linux",
            "architecture": "amd64",
            "config": {
                "Labels": {
                    "org.opencontainers.image.revision": release["source_sha"],
                    "allegro.fixture": release["fixture_hash"],
                }
            },
        }
    ).encode()
    manifest = json.dumps(
        {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": descriptor(config, "config.v1+json"),
            "layers": [descriptor(b"synthetic-layer", "layer.v1.tar")],
        }
    ).encode()
    release["digest"] = sha(manifest)
    return manifest, blobs


@pytest.mark.parametrize(
    "fault", ["layer", "manifest", "tag", "artifact", "fixture", "missing", "scan", "none"]
)
def test_verify_bytes_and_trusted_publisher_binding(publication, fault):
    release = reviewed_release()
    manifest, blobs = image(release)
    proof = release.copy()
    artifact = github_responses()["artifact"]
    if fault == "layer":
        blobs[sha(b"synthetic-layer")] = b"substitution"
    elif fault == "manifest":
        manifest += b" "
    elif fault == "tag":
        release["digest"] = "latest"
    elif fault == "artifact":
        artifact["id"] += 1
    elif fault == "fixture":
        release["fixture_hash"] = "1" * 64
    elif fault == "missing":
        proof.clear()
    elif fault == "scan":
        proof["scan"] = "failed"
    if fault == "none":
        publication.verify_image(release, artifact, proof, manifest, blobs.__getitem__)
    else:
        with pytest.raises(ValueError):
            publication.verify_image(release, artifact, proof, manifest, blobs.__getitem__)


@pytest.mark.parametrize("job", ["build", "publish"])
def test_publication_jobs_never_get_azure_or_extra_authority(publication, job):
    permissions = (
        {"contents": "read"} if job == "build" else {"actions": "read", "packages": "write"}
    )
    publication.check_permissions(job, permissions)
    for extra in ({"id-token": "write"}, {"contents": "write"}):
        with pytest.raises(ValueError):
            publication.check_permissions(job, permissions | extra)
    if job == "build":
        with pytest.raises(ValueError):
            publication.check_permissions(job, permissions | {"packages": "write"})


def test_scan_only_verified_bytes_and_fail_if_scanner_refuses(publication, monkeypatch):
    import io
    import subprocess
    import tarfile

    release = reviewed_release()
    raw, blobs = image(release)
    blobs[sha(raw)] = raw
    index = {
        "schemaVersion": 2,
        "manifests": [
            {
                "digest": sha(raw),
                "size": len(raw),
                "mediaType": publication.OCI + "manifest.v1+json",
            }
        ],
    }
    files = {"blobs/sha256/" + key[7:]: value for key, value in blobs.items()}
    files.update(
        {"index.json": json.dumps(index).encode(), "oci-layout": b'{"imageLayoutVersion":"1.0.0"}'}
    )
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        for name, value in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(value)
            archive.addfile(entry, io.BytesIO(value))
    artifact = github_responses()["artifact"]
    artifact["digest"] = release["checksum"] = sha(buf.getvalue())
    calls = []

    def scan(args, **kwargs):
        assert kwargs["check"] and Path(args[3]).read_bytes() == buf.getvalue()
        calls.append(args[5])
        if len(calls) == 2:
            raise subprocess.CalledProcessError(1, "trivy")

    monkeypatch.setattr(publication.subprocess, "run", scan)
    with pytest.raises(ValueError):
        publication.scan_archive(buf.getvalue() + b"changed", release, artifact)
    with pytest.raises(subprocess.CalledProcessError):
        publication.scan_archive(buf.getvalue(), release, artifact)
    assert calls == ["vuln", "secret"]
