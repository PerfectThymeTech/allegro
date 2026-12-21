"""Publication checks use offline GitHub responses and immutable in-memory OCI bytes."""

import hashlib
import json
import re
from pathlib import Path

import pytest
from synthetic_fixtures import (
    REFUSED,
    SUBSTITUTIONS,
    github_responses,
    reviewed_release,
    substituted_release,
)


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


def test_bot_authors_still_need_identifiable_independent_human_review(publication):
    data = github_responses()
    release = reviewed_release()
    for author in (data["pull"]["user"], data["commit"]["author"]):
        author["type"] = "Bot"
    assert publication.review(release, data) == release["review_id"]
    data["commit"]["author"]["id"] = data["permission"]["user"]["id"]
    with pytest.raises(ValueError):
        publication.review(release, data)
    data["commit"]["author"]["id"] = 0
    with pytest.raises(ValueError):
        publication.review(release, data)


def test_dispatch_revision_cannot_replace_publisher(publication):
    data = github_responses()
    release = reviewed_release()
    publication.artifact_binding(release, data["artifact"])
    data["artifact"]["workflow_run"]["head_sha"] = data["dispatch"]["head_sha"]
    with pytest.raises(ValueError):
        publication.artifact_binding(release, data["artifact"])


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
                    **(
                        {
                            "allegro.fixture": release["fixture_hash"],
                            "allegro.profile": release.get("profile"),
                        }
                        if "fixture_hash" in release
                        else {}
                    ),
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


@pytest.mark.parametrize("fault", REFUSED)
def test_matching_labels_cannot_override_profile_contract(publication, fault):
    release = substituted_release(fault)
    manifest, blobs = image(release)
    with pytest.raises(ValueError, match="synthetic_publication_invalid"):
        publication.verify_image(
            release, github_responses()["artifact"], release.copy(), manifest, blobs.__getitem__
        )


@pytest.mark.parametrize("fault", [*SUBSTITUTIONS, "missing"])
def test_published_smoke_proof_cannot_be_substituted(publication, fault):
    proof = reviewed_release()
    manifest, blobs = image(proof)
    release = substituted_release(fault)
    if fault != "digest":
        release["digest"] = proof["digest"]
    with pytest.raises(ValueError, match="synthetic_publication_invalid"):
        publication.verify_image(
            release, github_responses()["artifact"], proof, manifest, blobs.__getitem__
        )


@pytest.mark.parametrize("fault", ["none", *REFUSED, "source_sha"])
def test_recheck_refuses_unreviewed_profile_before_review(publication, fault):
    data = github_responses()
    release = reviewed_release() if fault == "none" else substituted_release(fault)
    api = {
        "pulls/101": data["pull"],
        "pulls/101/reviews?per_page=100&page=1": data["reviews"],
        "collaborators/fixture-reviewer/permission": data["permission"],
        "commits/" + release["source_sha"]: data["commit"],
    }
    if fault == "none":
        publication.recheck(api.__getitem__, release)
    else:
        with pytest.raises(ValueError, match="synthetic_publication_invalid"):
            publication.recheck(api.__getitem__, release)


@pytest.mark.parametrize(
    "fault",
    ["layer", "manifest", "tag", "artifact", "fixture", "profile", "missing", "scan", "none"],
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
    elif fault == "profile":
        release["profile"] = proof["profile"] = "suite"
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


@pytest.mark.parametrize("target", ["synthetic_control", "synthetic_evaluation"])
def test_bounded_nonroot_image(target):
    directory = Path(__file__).resolve().parents[1] / target
    docker = (directory / "Dockerfile").read_text()
    bases = [line.split()[1] for line in docker.splitlines() if line.startswith("FROM ")]
    assert len(bases) == 3 and bases[1] == bases[2]
    assert all(re.fullmatch(r"\S+@sha256:[0-9a-f]{64}", name) for name in bases)
    controller = target == "synthetic_control"
    inputs = (
        ["__init__.py", "admission.py", "azure.py", "execution.py"]
        if controller
        else ["worker.py", "supervisor.py", "fixture.json"]
    )
    assert all((directory / name).is_file() for name in inputs)
    assert (directory / "Dockerfile.dockerignore").read_text().splitlines() == [
        "**",
        "!backend/",
        "backend/**",
        "!backend/pyproject.toml",
        "!backend/uv.lock",
        "!tools/",
        "tools/**",
        "!tools/synthetic_protocol.py",
        f"!tools/{target}/",
        f"tools/{target}/**",
        *(f"!tools/{target}/{file}" for file in inputs),
    ]
    assert "--mount=type=secret,id=package_index,env=UV_DEFAULT_INDEX,required=true" in docker
    assert "uv export --frozen --no-dev --no-emit-project" in docker
    assert "uv pip install --no-build --require-hashes" in docker
    command = "azure" if controller else "supervisor"
    assert docker.endswith(f'USER 10001:10001\nCMD ["python", "-m", "{target}.{command}"]\n')
    final = docker.rsplit("FROM ", 1)[1]
    rationale, upgrade = final.split("RUN apk add --no-cache --upgrade")
    for package in ("krb5-libs", "sqlite-libs", "busybox", "busybox-binsh", "ssl_client"):
        assert package in rationale and f"'{package}>=" in upgrade


@pytest.mark.parametrize("controller", [False, True])
@pytest.mark.parametrize(
    "fault",
    [
        "exit",
        "empty",
        "malformed",
        "missing",
        "wrong_os",
        "finding",
        "secret",
        "wrong_id",
        "oversize",
        "none",
    ],
)
def test_scan_only_verified_bytes_and_fail_if_scanner_refuses(
    publication, monkeypatch, controller, fault, capsys
):
    import io
    import subprocess
    import tarfile

    release = reviewed_release()
    if controller:
        release.update(image=publication.CONTROL, source_sha=release["control_sha"])
        del release["fixture_hash"]
        del release["profile"]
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
        assert args[:3] == ["trivy", "image", "--input"]
        assert args[-2:] == ["--exit-code", "1"]
        assert args[7].endswith("HIGH,CRITICAL")
        calls.append(args[5])
        if fault == "exit" and len(calls) == 2:
            raise subprocess.CalledProcessError(1, "trivy")
        report = {
            "SchemaVersion": 2,
            "Metadata": {"ImageID": json.loads(raw)["config"]["digest"]},
        }
        if args[5] == "vuln":
            entry = {"Target": "image", "Class": "os-pkgs", "Type": "alpine"}
            report["Results"] = [entry]
            if fault == "missing":
                del report["Results"]
            elif fault == "wrong_os":
                entry["Type"] = "debian"
            elif fault == "finding":
                entry["Vulnerabilities"] = [{"Severity": "HIGH"}]
        elif fault == "secret":
            report["Results"] = [{"Target": "image", "Secrets": [{"Match": "never-print"}]}]
        elif fault == "wrong_id":
            report["Metadata"]["ImageID"] = release["digest"]
        data = json.dumps(report).encode()
        if args[5] == "secret":
            if fault == "empty":
                data = b""
            elif fault == "malformed":
                data = b'{"never-print":'
            elif fault == "oversize":
                data += b" " * (4 * 1024**2)
        assert "--format" in args and args[args.index("--format") + 1] == "json"
        kwargs["stdout"].write(data)

    monkeypatch.setattr(publication.subprocess, "run", scan)
    with pytest.raises(ValueError):
        publication.scan_archive(
            buf.getvalue() + b"changed", release, artifact, controller=controller
        )
    if fault == "none":
        assert (
            publication.scan_archive(buf.getvalue(), release, artifact, controller=controller)
            == raw
        )
    else:
        with pytest.raises(
            subprocess.CalledProcessError if fault == "exit" else ValueError
        ) as error:
            publication.scan_archive(buf.getvalue(), release, artifact, controller=controller)
        assert "never-print" not in str(error.value)
    assert "never-print" not in str(capsys.readouterr())
    assert calls == (
        ["vuln"] if fault in ("missing", "wrong_os", "finding") else ["vuln", "secret"]
    )
