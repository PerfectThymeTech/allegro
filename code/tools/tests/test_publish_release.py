"""Offline registry and Docker boundaries for paired image releases."""

import json
import socket
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from publication_fixtures import (
    BLOBS,
    DIGESTS,
    DOCKER,
    INDEX,
    LIST,
    OCI,
    SOURCES,
    image_manifest,
    manifest_response,
)

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
ROOT = "ghcr.io/perfectthymetech/allegro"
SHA = "a" * 40
TAG = f"sha-{SHA}"
VERSION = "v1.2.3"
TRIVY = (
    "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"
)
PRIVATE = "synthetic-private-diagnostic"
TOKEN = "synthetic-token"
CLEAN = json.dumps(
    {
        "SchemaVersion": 2,
        "Results": [
            {
                "Target": "alpine",
                "Class": "os-pkgs",
                "Type": "alpine",
                "Packages": [{"Name": "busybox", "Version": "1.0-r0"}],
            }
        ],
    }
)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Release tests must not open network connections or launch processes")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.syspath_prepend(str(SCRIPTS))


class ReleaseRegistry:
    def __init__(self, summary):
        self.summary = summary
        self.manifests = {(image, TAG): digest for image, digest in DIGESTS.items()}
        self.responses = {}
        self.after_copy = {}
        self.history = []
        self.commands = []
        self.reports = {}
        self.failures = {}
        self.client = httpx.Client(transport=httpx.MockTransport(self.respond))

    def respond(self, request):
        assert request.method == "GET" and request.url.host == "ghcr.io"
        if request.url.path == "/token":
            assert "authorization" not in request.headers
            return httpx.Response(200, json={"token": TOKEN})
        assert request.headers["authorization"].split() == ["Bearer", TOKEN]
        package, kind, tag = request.url.path.removeprefix("/v2/").rsplit("/", 2)
        image = package.split("/")[-1]
        assert image in DIGESTS and f"ghcr.io/{package}" == f"{ROOT}/{image}"
        assert kind in ("blobs", "manifests")
        self.history.append(("read", image, tag))
        if (image, VERSION) in self.manifests and (image, tag) in self.after_copy:
            return self.after_copy[image, tag]
        if kind == "blobs":
            return httpx.Response(200, content=BLOBS[tag])
        if (image, tag) in self.responses:
            response = self.responses[image, tag]
            if isinstance(response, httpx.RequestError):
                raise response
            return response
        if tag in (TAG, DIGESTS[image]) and (image, TAG) in self.manifests:
            return SOURCES[image]
        digest = self.manifests.get((image, tag))
        if digest is None:
            return httpx.Response(404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}]})
        if digest == DIGESTS[image]:
            return SOURCES[image]
        return httpx.Response(200, headers={"Docker-Content-Digest": digest})

    def run(self, args, **kwargs):
        assert kwargs["capture_output"] and 0 < kwargs["timeout"] <= 660
        command = list(args)
        self.commands.append(command)
        if command[:2] == ["docker", "run"]:
            target = command[-1]
            self.history.append(("scan", target))
            stdout = self.reports.get(target, CLEAN)
        else:
            assert command[:6] == [
                "docker",
                "buildx",
                "imagetools",
                "create",
                "--prefer-index=false",
                "--tag",
            ]
            target, source = command[6:]
            evidence = self.summary.read_text(encoding="utf-8")
            assert SHA in evidence and all(digest in evidence for digest in DIGESTS.values())
            repository, tag = target.rsplit(":", 1)
            image = repository.split("/")[-1]
            assert image in DIGESTS and repository == f"{ROOT}/{image}"
            assert source.startswith(f"{repository}@")
            self.history.append(("copy", target, source))
            if self.failures.get(target) in (None, "after-write", "timeout"):
                self.manifests[image, tag] = source.split("@")[1]
            stdout = ""

        failure = self.failures.get(target)
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        result = subprocess.CompletedProcess(command, int(bool(failure)), stdout, PRIVATE)
        if kwargs.get("check"):
            result.check_returncode()
        return result

    def release(self):
        import publish_release

        def copy(command, *, timeout):
            self.run(command, timeout=timeout, capture_output=True, check=True)

        return publish_release.main(client=self.client, run=self.run, copy=copy)

    @property
    def copies(self):
        return [event for event in self.history if event[0] == "copy"]


@pytest.fixture
def registry(monkeypatch, tmp_path):
    fake = ReleaseRegistry(tmp_path / "summary.md")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(fake.summary))
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GITHUB_REF", f"refs/tags/{VERSION}")
    monkeypatch.setenv("RELEASE_VERSION", VERSION)
    monkeypatch.setenv("RELEASE_STARTED", str(int(time.monotonic())))
    monkeypatch.setenv("TRIVY", TRIVY)
    with fake.client:
        yield fake


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("store", ["classic", "containerd"])
def test_commit_provenance_uses_the_verified_manifest_and_config(
    registry, image, store, monkeypatch, capsys
):
    import commit_provenance
    import verify_published_images as verifier

    directory = registry.summary.parent
    metadata, inspect = build_evidence(image, monkeypatch, directory, store=store)
    assert commit_provenance.main(["--check"], run=inspect) == 0
    assert not (directory / "provenance.json").exists()
    output = directory / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    args = ["--operation", "anonymous-pull", "--image", f"{ROOT}/{image}", "--tag", TAG]
    assert verifier.main(args, client=registry.client) == 0
    values = dict(line.split("=", 1) for line in output.read_text().splitlines())
    monkeypatch.setenv("VERIFIED_DIGEST", values["digest"])
    monkeypatch.setenv("VERIFIED_CONFIG", values["config"])
    assert commit_provenance.main(["--record"], run=inspect) == 0
    raw = (directory / "provenance.json").read_text(encoding="utf-8")
    assert PRIVATE not in raw + assert_redacted(registry, capsys)
    proof = json.loads(raw)
    assert proof["digest"] == DIGESTS[image] and proof["image"] == f"{ROOT}/{image}"
    assert proof["config"] == SOURCES[image].json()["config"]["digest"]
    assert proof["commit"] == SHA and proof["run_id"] == "123" and proof["run_attempt"] == "2"
    assert proof["provenance"]["materials"] == ["sha256:" + "e" * 64]
    assert proof["provenance"]["buildType"] == metadata["buildx.build.provenance"]["buildType"]


def build_evidence(image, monkeypatch, directory, *, store="docker", revision=SHA):
    repository = f"{ROOT}/{image}"
    config = SOURCES[image].json()["config"]["digest"]
    monkeypatch.setenv("RUNNER_TEMP", str(directory))
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("IMAGE", repository)
    metadata = {
        "containerimage.config.digest": config,
        "containerimage.digest": DIGESTS[image],
        "containerimage.descriptor": {
            "mediaType": SOURCES[image].headers["Content-Type"],
            "digest": DIGESTS[image],
        },
        "buildx.build.provenance": {
            "buildType": "https://mobyproject.org/buildkit@v1",
            "invocation": {"environment": {"platform": "linux/amd64"}, "parameters": PRIVATE},
            "materials": [{"digest": {"sha256": "e" * 64}, "uri": PRIVATE}],
        },
    }
    if store == "classic":
        del metadata["containerimage.descriptor"]
        metadata["containerimage.digest"] = config
    if store == "containerd":
        del metadata["containerimage.config.digest"]
    (directory / "buildx.json").write_text(json.dumps(metadata), encoding="utf-8")

    def inspect(command, **kwargs):
        assert command[:3] == ["docker", "image", "inspect"]
        assert command[-1] == f"{repository}:{TAG}"
        assert kwargs["check"] and kwargs["capture_output"] and 0 < kwargs["timeout"] <= 30
        labels = {
            "org.opencontainers.image.revision": revision,
            "io.allegro.build": f"{repository}:123:2",
        }
        data = {"Id": config, "Os": "linux", "Architecture": "amd64", "Config": {"Labels": labels}}
        if store == "containerd":
            data["Descriptor"] = metadata["containerimage.descriptor"]
        return subprocess.CompletedProcess(command, 0, json.dumps(data), PRIVATE)

    return metadata, inspect


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize(
    "problem", ["missing", "index", "config", "run", "commit", "source", "digest", "remote-config"]
)
def test_commit_provenance_rejects_missing_or_mismatched_evidence(
    registry, image, problem, monkeypatch, capsys
):
    import commit_provenance

    directory = registry.summary.parent
    metadata, inspect = build_evidence(
        image, monkeypatch, directory, revision="f" * 40 if problem == "commit" else SHA
    )
    monkeypatch.setenv("VERIFIED_DIGEST", DIGESTS[image])
    monkeypatch.setenv("VERIFIED_CONFIG", metadata["containerimage.config.digest"])
    if problem == "missing":
        del metadata["buildx.build.provenance"]
    elif problem == "index":
        metadata["containerimage.descriptor"]["mediaType"] = INDEX
    elif problem == "config":
        metadata["containerimage.config.digest"] = "sha256:" + "d" * 64
    elif problem == "run":
        monkeypatch.setenv("GITHUB_RUN_ID", "456")
    elif problem == "source":
        metadata["buildx.build.provenance"]["invocation"]["configSource"] = {
            "digest": {"sha1": "f" * 40}
        }
    elif problem == "digest":
        monkeypatch.setenv("VERIFIED_DIGEST", "sha256:" + "f" * 64)
    elif problem == "remote-config":
        monkeypatch.setenv("VERIFIED_CONFIG", "sha256:" + "f" * 64)
    (directory / "buildx.json").write_text(json.dumps(metadata), encoding="utf-8")
    if problem not in ("digest", "remote-config"):
        assert commit_provenance.main(["--check"], run=inspect) == 2
    assert commit_provenance.main(["--record"], run=inspect) == 2
    captured = capsys.readouterr()
    assert PRIVATE not in captured.out + captured.err
    assert not (directory / "provenance.json").exists()


@pytest.mark.parametrize("image", DIGESTS)
def test_commit_summary_uses_only_the_fully_pulled_digest(registry, image):
    import verify_published_images

    moved = manifest_response(image_manifest(OCI, "d"), OCI)

    def move_tag_during_pull(request):
        if "/blobs/" in request.url.path:
            registry.responses[image, TAG] = moved

    registry.client.event_hooks["request"].append(move_tag_during_pull)
    repository = f"{ROOT}/{image}"
    args = ["--operation", "anonymous-pull", "--image", repository, "--tag", TAG]
    assert verify_published_images.main(args, client=registry.client) == 0
    assert registry.history.count(("read", image, TAG)) == 1
    summary = registry.summary.read_text(encoding="utf-8")
    assert f"{repository}:{TAG}" in summary and DIGESTS[image] in summary
    assert "verified=yes" in summary and moved.headers["Docker-Content-Digest"] not in summary


@pytest.mark.parametrize("image", DIGESTS)
def test_commit_digest_is_reported_to_the_job_summary(registry, image):
    import verify_published_images

    repository = f"{ROOT}/{image}"
    args = ["--operation", "digest", "--image", repository, "--tag", TAG]
    assert verify_published_images.main(args, client=registry.client) == 0
    assert registry.history == [("read", image, TAG)]
    summary = registry.summary.read_text(encoding="utf-8")
    assert f"{repository}:{TAG}" in summary and DIGESTS[image] in summary


def assert_redacted(registry, capsys):
    captured = capsys.readouterr()
    summary = registry.summary.read_text(encoding="utf-8")
    assert PRIVATE not in captured.out + captured.err + summary
    return summary


def test_release_promotes_only_scanned_digests_for_each_version(registry, monkeypatch, capsys):
    for version in (VERSION, "v1.2.4"):
        monkeypatch.setenv("GITHUB_REF", f"refs/tags/{version}")
        monkeypatch.setenv("RELEASE_VERSION", version)
        registry.history.clear()
        assert registry.release() == 0
        summary = assert_redacted(registry, capsys)
        assert SHA in summary and version in summary
        assert registry.copies == [
            ("copy", f"{ROOT}/{image}:{version}", f"{ROOT}/{image}@{digest}")
            for image, digest in DIGESTS.items()
        ]
        first_copy = registry.history.index(registry.copies[0])
        for image, digest in DIGESTS.items():
            assert digest in summary
            assert registry.manifests[image, TAG] == registry.manifests[image, version] == digest
            scan = registry.history.index(("scan", f"{ROOT}/{image}@{digest}"))
            assert scan < first_copy
            for tag in (TAG, version):
                assert ("read", image, tag) in registry.history[:scan]
                assert ("read", image, tag) in registry.history[first_copy + 1 :]


@pytest.mark.parametrize("missing", [("runtime",), ("management",), ("runtime", "management")])
def test_missing_commit_images_block_release_until_main_publishes(registry, missing, capsys):
    for image in missing:
        del registry.manifests[image, TAG]
    before = registry.manifests.copy()
    assert registry.release() != 0
    assert not registry.commands and registry.manifests == before
    summary = assert_redacted(registry, capsys)
    assert "preflight" in summary and "no writes" in summary
    for image in DIGESTS:
        assert (f"{image}: missing commit image" in summary) == (image in missing)
    assert TAG in summary and "main" in summary and "publish" in summary and "rerun" in summary

    for image in missing:
        registry.manifests[image, TAG] = DIGESTS[image]
    assert registry.release() == 0
    assert len(registry.copies) == 2
    for image, digest in DIGESTS.items():
        assert ("scan", f"{ROOT}/{image}@{digest}") in registry.history
        assert registry.manifests[image, TAG] == registry.manifests[image, VERSION] == digest


@pytest.mark.parametrize("partial", [False, True], ids=["complete", "runtime-only"])
def test_moved_version_rechecks_both_packages_without_writing(registry, monkeypatch, partial):
    if partial:
        registry.failures[f"{ROOT}/runtime:{VERSION}"] = "after-write"
    assert (registry.release() == 0) == (not partial)
    registry.failures.clear()
    published = ["runtime"] if partial else list(DIGESTS)
    assert [target for _, target, _ in registry.copies] == [
        f"{ROOT}/{image}:{VERSION}" for image in published
    ]

    moved = "d" * 40
    monkeypatch.setenv("GITHUB_SHA", moved)
    for image, hex_digit in zip(DIGESTS, "ef", strict=True):
        response = manifest_response(image_manifest(DOCKER, hex_digit), DOCKER)
        registry.responses[image, f"sha-{moved}"] = response
        registry.manifests[image, f"sha-{moved}"] = response.headers["Docker-Content-Digest"]
    before = registry.manifests.copy()
    start = len(registry.history)
    assert registry.release() != 0
    assert registry.manifests == before
    assert sorted(registry.history[start:]) == sorted(
        ("read", image, tag) for image in DIGESTS for tag in (f"sha-{moved}", VERSION)
    )


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("same_digest", [True, False])
def test_duplicate_blocks_the_pair_even_if_equal(registry, image, same_digest, capsys):
    registry.manifests[image, VERSION] = DIGESTS[image] if same_digest else "sha256:" + "d" * 64
    before = registry.manifests.copy()
    assert registry.release() != 0
    assert not registry.commands and before == registry.manifests
    summary = assert_redacted(registry, capsys)
    assert image in summary and "exists" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("duplicate", [True, False], ids=["taken", "unproven-absence"])
@pytest.mark.parametrize(
    "problem,source_reason",
    [
        ("missing", "missing commit image"),
        ("denied", "commit image unavailable"),
        ("timeout", "commit image unavailable"),
        ("malformed", "unsupported or ambiguous commit manifest"),
    ],
)
def test_failed_source_still_checks_destination_under_release_deadline(
    registry, release_clock, image, duplicate, problem, source_reason, capsys
):
    if problem == "missing":
        del registry.manifests[image, TAG]
    elif problem == "denied":
        registry.responses[image, TAG] = httpx.Response(403, text=PRIVATE)
    elif problem == "timeout":
        registry.responses[image, TAG] = httpx.ReadTimeout(PRIVATE)
    else:
        registry.responses[image, TAG] = manifest_response(PRIVATE.encode(), OCI)
    if duplicate:
        registry.manifests[image, VERSION] = DIGESTS[image]
    before = registry.manifests.copy()
    release_clock.now = release_clock.cutoff - 9
    timeouts = []

    def spend_time(request):
        if f"/{image}/manifests/" in request.url.path:
            timeouts.append(request.extensions["timeout"]["read"])
            release_clock.now += 4

    registry.client.event_hooks["request"].append(spend_time)
    assert registry.release() == 2
    assert not registry.commands and registry.manifests == before
    summary = assert_redacted(registry, capsys)
    destination_reason = "version already exists" if duplicate else "version lookup inconclusive"
    assert f"{image}: {source_reason}" in summary
    assert f"{image}: {destination_reason}" in summary
    assert "preflight failed; no writes" in summary
    assert ("`main`" in summary) == (problem == "missing")
    if problem == "missing":
        assert TAG in summary and "rerun" in summary
    assert timeouts == [9, 5]
    assert registry.history.count(("read", image, VERSION)) == 1


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize(
    "case",
    [
        "media",
        "index",
        "fields",
        "error-field",
        "detail",
        "mixed-type",
        "no-type",
        "null-detail",
        "numeric-detail",
        "boolean-detail",
        "array-detail",
        "object-detail",
    ],
)
def test_contradictory_404_is_never_absence(registry, image, case, capsys):
    import verify_published_images as verifier

    media = SOURCES[image].headers["Content-Type"]
    kind = {
        "media": media,
        "index": LIST if media == DOCKER else INDEX,
        "mixed-type": f"application/json, {media}",
        "no-type": None,
    }.get(case, "application/json")
    error: dict[str, object] = {"code": "MANIFEST_UNKNOWN", "message": PRIVATE}
    body = {"errors": [error]}
    if case == "fields":
        body.update(SOURCES[image].json())
    if case == "error-field":
        error["mediaType"] = media
    details = {
        "detail": [SOURCES[image].json()],
        "null-detail": None,
        "numeric-detail": 42,
        "boolean-detail": False,
        "array-detail": [PRIVATE],
        "object-detail": {"reference": PRIVATE},
    }
    if case in details:
        error["detail"] = details[case]

    def contradiction():
        headers = {"Content-Type": kind} if kind else {}
        return httpx.Response(404, headers=headers, content=json.dumps(body).encode())

    def respond(request):
        assert request.method == "GET" and request.url.host == "ghcr.io"
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": TOKEN})
        if request.url.path.endswith("/tags/list"):
            return httpx.Response(
                200, json={"name": f"perfectthymetech/allegro/{image}", "tags": []}
            )
        assert request.url.path.endswith(f"/manifests/{TAG}")
        return contradiction()

    args = ["--operation", "tag-free", "--image", f"{ROOT}/{image}", "--tag", TAG]
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        assert verifier.main(args, client=client) == 2
    captured = capsys.readouterr()
    assert not captured.err and json.loads(captured.out) == {
        "result": "published_image_check_failed",
        "reason": "published_image_lookup_failed",
    }

    registry.responses[image, VERSION] = contradiction()
    assert registry.release() == 2
    assert not registry.commands and (image, VERSION) not in registry.manifests
    summary = assert_redacted(registry, capsys)
    assert f"{image}: version lookup inconclusive" in summary
    assert "preflight failed; no writes" in summary
    del registry.responses[image, VERSION]
    registry.failures[f"{ROOT}/{image}:{VERSION}"] = "after-write"
    registry.after_copy[image, VERSION] = contradiction()
    summary = assert_stopped(registry, image, capsys)
    assert f"{image}: write=unknown, verified=no" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("tag", [TAG, VERSION])
@pytest.mark.parametrize(
    "body",
    [
        '{"errors":[{"code":"DENIED"}],"errors":[{"code":"MANIFEST_UNKNOWN"}]}',
        '{"errors":[{"code":"DENIED","code":"MANIFEST_UNKNOWN"}]}',
        '{"errors":[{"code":"MANIFEST_UNKNOWN","detail":{"id":1,"id":1}}]}',
        '{"errors":[{"code":"MANIFEST_UNKNOWN","detail":[{"value":NaN}]}]}',
        '{"errors":[{"code":"MANIFEST_UNKNOWN"}],"ignored":Infinity}',
        '{"errors":[{"code":"MANIFEST_UNKNOWN","detail":-Infinity}]}',
    ],
    ids=["errors", "code", "nested-detail", "nan", "infinity", "negative-infinity"],
)
def test_invalid_404_json_never_proves_absence(registry, image, tag, body, capsys):
    registry.responses[image, tag] = httpx.Response(
        404, headers={"Content-Type": "application/json"}, text=body
    )
    assert registry.release() == 2
    assert not registry.commands
    summary = assert_redacted(registry, capsys)
    reason = "commit image unavailable" if tag == TAG else "version lookup inconclusive"
    assert f"{image}: {reason}" in summary and "preflight failed; no writes" in summary
    assert "missing commit image" not in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize(
    "tag,response",
    [
        (TAG, httpx.Response(401)),
        (TAG, httpx.Response(403)),
        (TAG, httpx.Response(404, text=PRIVATE)),
        (TAG, httpx.ReadTimeout(PRIVATE)),
        (TAG, httpx.Response(200, headers={"Docker-Content-Digest": PRIVATE})),
        (VERSION, httpx.Response(401)),
        (VERSION, httpx.Response(403)),
        (VERSION, httpx.Response(404, text=PRIVATE)),
        (VERSION, httpx.Response(404, json={"errors": [{"code": "NAME_UNKNOWN"}]})),
        (VERSION, httpx.Response(404, json={"errors": [None]})),
        (VERSION, httpx.Response(404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}, {}]})),
        (VERSION, httpx.Response(302)),
        (VERSION, httpx.Response(500)),
    ],
)
def test_inconclusive_lookup_blocks_both_images(registry, image, tag, response, capsys):
    registry.responses[image, tag] = response
    assert registry.release() != 0
    assert not registry.commands
    summary = assert_redacted(registry, capsys)
    assert image in summary and "preflight" in summary
    if tag == TAG:
        assert f"{image}: commit image unavailable" in summary
        assert "missing commit image" not in summary and "main" not in summary


@pytest.mark.parametrize(
    "key,value",
    [
        ("GITHUB_SHA", "A" * 40),
        ("GITHUB_SHA", SHA + "\n"),
        ("GITHUB_REF", f"refs/heads/{VERSION}"),
        ("GITHUB_REF", f"refs/tags/{VERSION}-{PRIVATE}"),
        ("RELEASE_VERSION", "v1.2.4"),
        ("RELEASE_VERSION", ""),
        ("TRIVY", "untrusted:latest"),
    ],
)
def test_invalid_inputs_stop_before_lookups(registry, monkeypatch, key, value, capsys):
    monkeypatch.setenv(key, value)
    assert registry.release() != 0
    assert not registry.history
    assert "invalid" in assert_redacted(registry, capsys)


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("kind", [INDEX, LIST])
def test_index_blocks_pair_and_missing_tag_repair(registry, image, kind, capsys):
    import scan_publication
    import verify_published_images

    child = {"mediaType": DOCKER, "digest": DIGESTS["runtime"], "size": 123}
    response = manifest_response(
        {"schemaVersion": 2, "mediaType": kind, "manifests": [child]}, kind
    )
    digest = response.headers["Docker-Content-Digest"]
    registry.responses[image, TAG] = registry.responses[image, digest] = response
    assert registry.release() != 0
    assert f"{image}: unsupported" in assert_redacted(registry, capsys)
    args = ["--operation", "release-digest", "--image", f"{ROOT}/{image}", "--tag", TAG]
    assert verify_published_images.main(args, client=registry.client) != 0
    target = f"{ROOT}/{image}@{digest}"
    assert scan_publication.main([target], run=registry.run, client=registry.client) != 0
    assert ("read", image, digest) in registry.history
    assert not registry.commands


def ambiguous_sources(image):
    source = SOURCES[image]
    other = "management" if image == "runtime" else "runtime"
    media = source.headers["Content-Type"]
    document = source.json()
    return {
        "missing-type": manifest_response(document, None),
        "unknown-type": manifest_response(document, PRIVATE),
        "mixed-types": manifest_response(document, f"{media}; charset=utf-8, {INDEX}"),
        "type-mismatch": manifest_response(document, SOURCES[other].headers["Content-Type"]),
        "index-fields": manifest_response(document | {"manifests": []}, media),
        "schema": manifest_response(document | {"schemaVersion": 1}, media),
        "config": manifest_response(document | {"config": {}}, media),
        "layers": manifest_response(document | {"layers": [None]}, media),
        "duplicate-key": manifest_response(b'{"mediaType":"index",' + source.content[1:], media),
        "invalid-number": manifest_response(b'{"ignored":[NaN],' + source.content[1:], media),
        "malformed": manifest_response(PRIVATE.encode(), media),
        "digest-mismatch": httpx.Response(
            200,
            headers={"Docker-Content-Digest": DIGESTS[other], "Content-Type": media},
            content=source.content,
        ),
    }


@pytest.mark.parametrize(
    "image,response",
    [
        pytest.param(image, response, id=f"{image}-{case}")
        for image in SOURCES
        for case, response in ambiguous_sources(image).items()
    ],
)
def test_ambiguous_source_stops_release_before_scan(registry, image, response, capsys):
    registry.responses[image, TAG] = response
    before = registry.manifests.copy()
    assert registry.release() != 0
    assert not registry.commands and registry.manifests == before
    summary = assert_redacted(registry, capsys)
    assert f"{image}: unsupported or ambiguous commit manifest" in summary
    assert "preflight failed; no writes" in summary


@pytest.mark.parametrize("image", DIGESTS)
def test_repair_only_scans_the_original_single_manifest(registry, image):
    import scan_publication
    import verify_published_images

    args = ["--operation", "release-digest", "--image", f"{ROOT}/{image}", "--tag", TAG]
    assert verify_published_images.main(args, client=registry.client) == 0
    target = f"{ROOT}/{image}@{DIGESTS[image]}"
    assert scan_publication.main([target], run=registry.run, client=registry.client) == 0
    assert registry.history == [
        ("read", image, TAG),
        ("read", image, DIGESTS[image]),
        ("scan", target),
    ]
    registry.responses[image, DIGESTS[image]] = SOURCES[
        "management" if image == "runtime" else "runtime"
    ]
    assert scan_publication.main([target], run=registry.run, client=registry.client) != 0
    assert len(registry.commands) == 1


def test_coordinator_rejects_overlength_version_even_when_ref_matches(registry, monkeypatch):
    version = "v1.2." + "3" * 124
    monkeypatch.setenv("GITHUB_REF", f"refs/tags/{version}")
    monkeypatch.setenv("RELEASE_VERSION", version)
    assert registry.release() != 0
    assert not registry.history


def report(**findings):
    data = json.loads(CLEAN)
    data["Results"].append({"Target": PRIVATE, **findings})
    return json.dumps(data)


def ambiguous_result(fields):
    return CLEAN[:-2] + ',{"Target":"' + PRIVATE + '",' + fields + "}]}"


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize(
    "output",
    [
        '{"Results":[{"Secrets":[{"Match":"' + PRIVATE + '"}]}],' + CLEAN[1:],
        ambiguous_result('"Secrets":[{}],"Secrets":[]'),
        ambiguous_result('"Vulnerabilities":[{"Severity":"HIGH"}],"Vulnerabilities":[]'),
        ambiguous_result(r'"Vulnerabilities":[{"Severity":"CRITICAL","Sever\u0069ty":"LOW"}]'),
        ambiguous_result('"Metadata":[{"value":NaN}]'),
        ambiguous_result('"Metadata":Infinity'),
        ambiguous_result('"Metadata":-Infinity'),
    ],
    ids=["results", "secrets", "vulnerabilities", "nested-severity", "nan", "inf", "negative-inf"],
)
def test_invalid_scan_json_blocks_local_and_paired_publication(registry, image, output, capsys):
    import scan_publication

    local = f"{ROOT}/{image}:{TAG}"
    registry.reports[local] = registry.reports[f"{ROOT}/{image}@{DIGESTS[image]}"] = output
    assert scan_publication.main([local], run=registry.run) == 2
    assert f"`{local}`: scan failed" in assert_redacted(registry, capsys)

    assert registry.release() == 2
    assert not registry.copies
    summary = assert_redacted(registry, capsys)
    assert "preflight failed; no writes" in summary and f"{image}: scan failed" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("inventory", [{}, {"Packages": []}, {"Packages": [{}]}])
def test_incomplete_alpine_inventory_blocks_local_and_release(registry, image, inventory, capsys):
    import scan_publication

    result = {"Target": PRIVATE, "Class": "os-pkgs", "Type": "alpine", **inventory}
    output = json.dumps({"SchemaVersion": 2, "Results": [result]})
    local = f"{ROOT}/{image}:{TAG}"
    registry.reports[local] = registry.reports[f"{ROOT}/{image}@{DIGESTS[image]}"] = output
    assert scan_publication.main([local], run=registry.run) == 2
    assert f"`{local}`: incomplete scan" in assert_redacted(registry, capsys)
    assert registry.release() == 2
    assert not registry.copies
    assert f"{image}: incomplete scan" in assert_redacted(registry, capsys)


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("remote", [True, False], ids=["release", "local"])
@pytest.mark.parametrize(
    "output,failure,allowed",
    [
        (CLEAN, None, True),
        (report(Vulnerabilities=[{"Severity": "MEDIUM"}]), None, True),
        (report(Vulnerabilities=[{"Severity": "HIGH"}]), None, False),
        (report(Vulnerabilities=[{"Severity": "CRITICAL"}]), None, False),
        (report(Vulnerabilities=[{"Severity": "MEDIUM"}], Secrets=[{}]), None, False),
        (report(Vulnerabilities=[{}]), None, False),
        (report(Secrets={}), None, False),
        (PRIVATE, None, False),
        ('{"SchemaVersion":2,"Results":[]}', None, False),
        ('{"SchemaVersion":2,"Results":[{"Target":"app","Class":"lang-pkgs"}]}', None, False),
        (CLEAN, "error", False),
        (CLEAN, "timeout", False),
        *[
            (report(Secrets=[{"Severity": severity, "Match": PRIVATE}]), None, False)
            for severity in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")
        ],
    ],
)
def test_publication_scan_policy(registry, image, remote, output, failure, allowed, capsys):
    target = f"{ROOT}/{image}" + (f"@{DIGESTS[image]}" if remote else f":{TAG}")
    registry.reports[target] = output
    registry.failures[target] = failure
    if remote:
        status = registry.release()
        assert len(registry.copies) == (2 if allowed else 0)
        assert sum(event[0] == "scan" for event in registry.history) == 2
    else:
        import scan_publication

        status = scan_publication.main([target], run=registry.run)
        assert registry.history == [("scan", target)]
    assert (status == 0) == allowed
    assert image in assert_redacted(registry, capsys)
    [scan] = [cmd for cmd in registry.commands if cmd[-1] == target and cmd[1] == "run"]
    assert "--log-driver=none" in scan[2 : scan.index(TRIVY)]
    assert scan[scan.index(TRIVY) + 1] == "image"
    options = scan[scan.index(TRIVY) + 2 : -1]
    assert options.count("--cache-backend") == 1
    assert options[options.index("--cache-backend") + 1] == "memory"
    assert scan[scan.index("--image-src") + 1] == ("remote" if remote else "docker")
    assert scan[scan.index("--scanners") + 1] == "vuln,secret"
    assert "--list-all-pkgs" in scan
    assert scan[scan.index("--format") + 1] == "json"
    assert scan[scan.index("--timeout") + 1] == "10m"
    assert "--severity" not in scan and "--exit-code" not in scan
    assert ("docker.sock" in " ".join(scan)) == (not remote)


def assert_stopped(registry, image, capsys):
    assert registry.release() != 0
    attempted = ["runtime"] if image == "runtime" else ["runtime", "management"]
    assert [event[1] for event in registry.copies] == [f"{ROOT}/{i}:{VERSION}" for i in attempted]
    summary = assert_redacted(registry, capsys)
    for name, digest in DIGESTS.items():
        assert digest in summary
        [line] = [line for line in summary.splitlines() if name in line and "write=" in line]
        if name not in attempted:
            assert "write=not attempted" in line and "verified=no" in line
        elif name != image:
            assert "write=written" in line and "verified=yes" in line
        else:
            assert "verified=no" in line
    return summary


@pytest.fixture
def release_clock(monkeypatch):
    import publish_release
    import scan_publication
    import verify_published_images

    clock = SimpleNamespace(now=100, cutoff=100 + 43 * 60)
    clock.monotonic = lambda: clock.now
    for module in (publish_release, scan_publication, verify_published_images):
        monkeypatch.setattr(module, "time", clock)
    monkeypatch.setenv("RELEASE_STARTED", "100")
    return clock


@pytest.mark.parametrize("started", [None, "not-a-time", "101"])
def test_release_requires_a_valid_job_start(registry, release_clock, monkeypatch, started, capsys):
    if started is None:
        monkeypatch.delenv("RELEASE_STARTED")
    else:
        monkeypatch.setenv("RELEASE_STARTED", started)
    assert registry.release() == 2
    assert not registry.history
    assert "invalid inputs" in assert_redacted(registry, capsys)


@pytest.mark.parametrize("stage", ["setup", "lookup", "scan"])
def test_setup_and_preflight_consume_release_budget(registry, release_clock, stage, capsys):
    clock = release_clock
    clock.now = clock.cutoff if stage == "setup" else clock.cutoff - 8
    requests = []

    def spend_lookup_time(request):
        requests.append(request.extensions["timeout"]["read"])
        if stage == "lookup":
            clock.now += 4

    registry.client.event_hooks["request"].append(spend_lookup_time)
    run = registry.run

    def slow_scan(command, **kwargs):
        assert kwargs["timeout"] == 8
        assert command[command.index("--timeout") + 1] == "8s"
        result = run(command, **kwargs)
        clock.now = clock.cutoff
        return result

    registry.run = slow_scan
    assert registry.release() == 2
    assert not registry.copies
    if stage == "setup":
        assert not requests
    elif stage == "lookup":
        assert requests == [8, 4]
    else:
        assert len(registry.commands) == 1
    summary = assert_redacted(registry, capsys)
    assert "deadline" in summary and "no writes" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("phase", ["written", "uncertain", "verify", "reconcile"])
def test_shared_deadline_preserves_both_outcomes_and_stops_writes(
    registry, release_clock, image, phase, capsys
):
    clock = release_clock
    clock.now = clock.cutoff - 12
    destination = f"{ROOT}/{image}:{VERSION}"
    if phase in ("uncertain", "reconcile"):
        registry.failures[destination] = "timeout"
    run = registry.run

    def slow_copy(command, **kwargs):
        if destination not in command:
            return run(command, **kwargs)
        assert kwargs["timeout"] == 12
        clock.now += 12 if phase in ("written", "uncertain") else 9
        return run(command, **kwargs)

    registry.run = slow_copy
    reads = []

    def spend_read_time(request):
        if (image, VERSION) in registry.manifests:
            reads.append(request.extensions["timeout"]["read"])
            clock.now += 3

    registry.client.event_hooks["request"].append(spend_read_time)
    summary = assert_stopped(registry, image, capsys)
    uncertain = phase in ("uncertain", "reconcile")
    state = "unknown" if uncertain else "written"
    status = "uncertain write" if uncertain and image == "runtime" else "partial publication"
    assert f"{image}: write={state}, verified=no" in summary
    assert status in summary and "deadline" in summary
    assert reads == ([] if phase in ("written", "uncertain") else [3])


def test_expiry_between_verified_runtime_and_management_copy(
    registry, release_clock, monkeypatch, capsys
):
    import publish_release

    promote = publish_release.promote

    def finish_first(*args, **kwargs):
        promote(*args, **kwargs)
        release_clock.now = release_clock.cutoff

    monkeypatch.setattr(publish_release, "promote", finish_first)
    assert registry.release() == 2
    assert len(registry.copies) == 1
    summary = assert_redacted(registry, capsys)
    assert "runtime: write=written, verified=yes" in summary
    assert "management: write=not attempted, verified=no" in summary
    assert "partial publication" in summary and "deadline" in summary


@pytest.mark.parametrize("image", DIGESTS)
def test_unconfirmed_copy_shutdown_skips_readback(registry, image, monkeypatch, capsys):
    from copy_process import CopyStopUnconfirmed

    run = registry.run

    def fail_to_stop(command, **kwargs):
        result = run(command, **kwargs)
        if f"{ROOT}/{image}:{VERSION}" in command:
            raise CopyStopUnconfirmed(PRIVATE)
        return result

    monkeypatch.setattr(registry, "run", fail_to_stop)
    summary = assert_stopped(registry, image, capsys)
    assert f"{image}: write=unknown, verified=no" in summary
    assert "termination unconfirmed" in summary
    assert registry.history[-1] == registry.copies[-1]


@pytest.mark.parametrize("image", DIGESTS)
def test_timed_out_copy_cannot_prove_absence_from_a_single_read(registry, image, capsys):
    registry.failures[f"{ROOT}/{image}:{VERSION}"] = "timeout"
    registry.after_copy[image, VERSION] = httpx.Response(
        404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}]}
    )
    summary = assert_stopped(registry, image, capsys)
    assert f"{image}: write=unknown, verified=no" in summary
    assert registry.history[-1] == ("read", image, VERSION)


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize(
    "failure,detail",
    [("before-write", None), ("before-write", PRIVATE), ("after-write", None), ("timeout", None)],
    ids=["before-write", "before-write-string-detail", "after-write", "timeout"],
)
def test_copy_failure_is_reconciled_without_retry(registry, image, failure, detail, capsys):
    if detail is not None:
        registry.responses[image, VERSION] = httpx.Response(
            404, json={"errors": [{"code": "MANIFEST_UNKNOWN", "detail": detail}]}
        )
    registry.failures[f"{ROOT}/{image}:{VERSION}"] = failure
    summary = assert_stopped(registry, image, capsys)
    assert ("read", image, VERSION) in registry.history[
        registry.history.index(registry.copies[-1]) + 1 :
    ]
    state = "absent" if failure == "before-write" else "written"
    assert f"{image}: write={state}" in summary
    if image == "runtime" and state == "absent":
        assert "write failed" in summary and "partial" not in summary
    else:
        assert "partial publication" in summary
        copies = registry.copies
        registry.failures.clear()
        assert registry.release() != 0
        assert registry.copies == copies


def test_lost_response_with_unreadable_destination_is_unknown(registry, capsys):
    registry.failures[f"{ROOT}/runtime:{VERSION}"] = "timeout"
    registry.after_copy["runtime", VERSION] = httpx.Response(503, text=PRIVATE)
    summary = assert_stopped(registry, "runtime", capsys)
    assert "uncertain" in summary and "runtime: write=unknown" in summary


@pytest.mark.parametrize("image", DIGESTS)
def test_conflicting_readback_keeps_the_observation_but_not_write_confirmation(
    registry, image, capsys
):
    registry.failures[f"{ROOT}/{image}:{VERSION}"] = "timeout"
    different = manifest_response(image_manifest(OCI, "e"), OCI)
    registry.after_copy[image, VERSION] = different
    summary = assert_stopped(registry, image, capsys)
    observed = different.headers["Docker-Content-Digest"]
    assert f"{image}: write=unknown, verified=no, version=`{observed}`" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("status", [200, 404])
@pytest.mark.parametrize("problem", ["expired", "oversized", "malformed"])
def test_failed_copy_readback_is_bounded_and_inconclusive(
    registry, monkeypatch, capsys, image, status, problem
):
    import verify_published_images as verifier

    now = 0
    monkeypatch.setattr(verifier, "time", SimpleNamespace(monotonic=lambda: now))
    registry.failures[f"{ROOT}/{image}:{VERSION}"] = "timeout"
    source = SOURCES[image]
    headers = source.headers if status == 200 else {}
    body = source.content if status == 200 else b'{"errors":[{"code":"MANIFEST_UNKNOWN"}]}'

    class Readback(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal now
            if problem == "malformed":
                yield PRIVATE.encode()
                return
            yield body
            if problem == "expired":
                now += 20
                yield b" "
            else:
                yield b" " * (verifier.MAX_REGISTRY_DOCUMENT_BYTES + 1)
            pytest.fail("reconciliation kept reading past its budget")

    def spend_authorization_time(request):
        nonlocal now
        if request.url.path == "/token" and (image, VERSION) in registry.manifests:
            now += 11

    registry.client.event_hooks["request"].append(spend_authorization_time)
    registry.after_copy[image, VERSION] = httpx.Response(status, headers=headers, stream=Readback())
    summary = assert_stopped(registry, image, capsys)
    assert f"{image}: write=unknown, verified=no, version=`unknown`" in summary
    assert ("uncertain write" if image == "runtime" else "partial publication") in summary
    assert registry.history[-1] == ("read", image, VERSION)


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("missing", [0, 1, 2], ids=["config", "first-layer", "last-layer"])
def test_missing_blob_is_partial_and_stops_writes(registry, image, missing, capsys):
    source = SOURCES[image].json()
    descriptor = [source["config"], *source["layers"]][missing]
    registry.after_copy[image, descriptor["digest"]] = httpx.Response(404, text=PRIVATE)
    summary = assert_stopped(registry, image, capsys)
    assert "partial publication" in summary and "anonymous pull failed" in summary
    assert f"{image}: write=written, verified=no, version=`{DIGESTS[image]}`" in summary


def test_failed_pull_reports_the_observed_version_not_the_expected_digest(registry, capsys):
    changed = manifest_response(image_manifest(OCI, "d"), OCI)
    observed = changed.headers["Docker-Content-Digest"]
    registry.after_copy["runtime", VERSION] = changed
    registry.after_copy["runtime", changed.json()["config"]["digest"]] = httpx.Response(403)
    summary = assert_stopped(registry, "runtime", capsys)
    assert f"runtime: scanned `{DIGESTS['runtime']}`" in summary
    assert f"runtime: write=written, verified=no, version=`{observed}`" in summary
    assert "partial publication" in summary


@pytest.mark.parametrize("expired_request", [1, 2, 3], ids=["pull", "version", "commit"])
def test_release_authorization_shares_one_verification_deadline(
    registry, monkeypatch, capsys, expired_request
):
    import verify_published_images as verifier

    now = 0
    monkeypatch.setattr(verifier, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(verifier, "PULL_SECONDS", 10)
    timeouts = []

    def advance(request):
        nonlocal now
        if registry.copies and request.url.path == "/token":
            timeouts.append(request.extensions["timeout"]["read"])
            now += 10 if len(timeouts) == expired_request else 2

    registry.client.event_hooks["request"].append(advance)
    summary = assert_stopped(registry, "runtime", capsys)
    assert "partial publication" in summary
    assert timeouts == [10, 8, 6][:expired_request]
    expected = "unknown" if expired_request == 1 else DIGESTS["runtime"]
    assert f"runtime: write=written, verified=no, version=`{expected}`" in summary
    assert "management: write=not attempted" in summary


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("tag", [VERSION, TAG])
@pytest.mark.parametrize("problem", ["malformed", "wrong-bytes", "wrong-type"])
def test_invalid_recheck_cannot_verify_a_successful_pull(registry, image, tag, problem, capsys):
    source = SOURCES[image]
    last_layer = source.json()["layers"][-1]["digest"]

    def after_pull(request):
        if request.url.path.endswith(f"/{image}/blobs/{last_layer}"):
            headers = {
                "Docker-Content-Digest": DIGESTS[image],
                "Content-Type": INDEX
                if problem == "wrong-type"
                else source.headers["Content-Type"],
            }
            body = {
                "malformed": PRIVATE.encode(),
                "wrong-bytes": source.content + b"\n",
                "wrong-type": source.content,
            }[problem]
            registry.after_copy[image, tag] = httpx.Response(200, headers=headers, content=body)

    registry.client.event_hooks["request"].append(after_pull)
    summary = assert_stopped(registry, image, capsys)
    assert ("read", image, last_layer) in registry.history
    assert "partial publication" in summary and "digest lookup failed" in summary
    assert (
        f"{image}: write=written, verified=no, version=`{DIGESTS[image]}`, commit=`unknown`"
        in summary
    )


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("problem", ["anonymous", "commit", "version", "both"])
def test_failed_public_verification_is_partial(registry, image, problem, capsys):
    changed = manifest_response(image_manifest(OCI, "d"), OCI)
    other = changed.headers["Docker-Content-Digest"]
    if problem == "anonymous":
        registry.after_copy[image, VERSION] = httpx.Response(401, text=PRIVATE)
    if problem in ("version", "both"):
        registry.after_copy[image, VERSION] = changed
    if problem in ("commit", "both"):
        registry.after_copy[image, TAG] = changed
    summary = assert_stopped(registry, image, capsys)
    assert "partial publication" in summary and f"{image}: write=written" in summary
    if problem != "anonymous":
        assert other in summary
