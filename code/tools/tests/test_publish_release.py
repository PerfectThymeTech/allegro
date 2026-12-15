"""Offline registry and Docker boundaries for paired image releases."""

import json
import socket
import subprocess
from pathlib import Path

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
ROOT = "ghcr.io/perfectthymetech/allegro"
SHA = "a" * 40
TAG = f"sha-{SHA}"
VERSION = "v1.2.3"
DIGESTS = {"runtime": "sha256:" + "b" * 64, "management": "sha256:" + "c" * 64}
TOKEN = "synthetic-token"
CLEAN = json.dumps(
    {
        "SchemaVersion": 2,
        "Results": [{"Target": "alpine", "Class": "os-pkgs", "Type": "alpine"}],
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
    monkeypatch.syspath_prepend(str(SCRIPTS))


class ReleaseRegistry:
    def __init__(self, summary):
        self.summary = summary
        self.manifests = {(image, TAG): digest for image, digest in DIGESTS.items()}
        self.responses = {}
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
        package, tag = request.url.path.removeprefix("/v2/").split("/manifests/")
        image = package.split("/")[-1]
        assert image in DIGESTS and f"ghcr.io/{package}" == f"{ROOT}/{image}"
        self.history.append(("read", image, tag))
        if (image, tag) in self.responses:
            return self.responses[image, tag]
        digest = self.manifests.get((image, tag))
        if digest is None:
            return httpx.Response(404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}]})
        return httpx.Response(200, headers={"Docker-Content-Digest": digest})

    def run(self, args, **kwargs):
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
        result = subprocess.CompletedProcess(command, int(bool(failure)), stdout, "")
        if kwargs.get("check"):
            result.check_returncode()
        return result


@pytest.fixture
def registry(monkeypatch, tmp_path):
    fake = ReleaseRegistry(tmp_path / "summary.md")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(fake.summary))
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GITHUB_REF", f"refs/tags/{VERSION}")
    with fake.client:
        yield fake


@pytest.mark.parametrize("image", DIGESTS)
def test_commit_digest_is_reported_to_the_job_summary(registry, image):
    import verify_published_images

    repository = f"{ROOT}/{image}"
    args = ["--operation", "digest", "--image", repository, "--tag", TAG]
    assert verify_published_images.main(args, client=registry.client) == 0
    assert registry.history == [("read", image, TAG)]
    summary = registry.summary.read_text(encoding="utf-8")
    assert f"{repository}:{TAG}" in summary and DIGESTS[image] in summary
