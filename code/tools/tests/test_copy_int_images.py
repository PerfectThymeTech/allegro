"""Safety checks for the one-time int image copy."""

import importlib
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from publication_fixtures import BLOBS, INDEX, OCI, descriptor, image_manifest, manifest_response

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SOURCES = {
    image: manifest_response(image_manifest(OCI, digit), OCI)
    for image, digit in (("runtime", "a"), ("management", "b"))
}
DIGESTS = {image: response.headers["Docker-Content-Digest"] for image, response in SOURCES.items()}
BUILDX_VERSION = ["docker", "buildx", "version"]


@pytest.fixture
def copier(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("copy_int_images")


class Registry:
    def __init__(self, module):
        self.module = module
        self.destinations = {}
        self.requests = []
        self.commands = []
        self.failure = None
        self.inspect_error = None
        self.verify_failure = None
        self.sources = SOURCES
        self.digests = DIGESTS
        self.client = httpx.Client(transport=httpx.MockTransport(self.respond))

    def respond(self, request):
        self.requests.append(request)
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        assert request.headers.get("authorization") == "Bearer " + "synthetic-token"
        image = request.url.path.split("/")[4]
        if "/blobs/" in request.url.path:
            return httpx.Response(200, content=BLOBS[request.url.path.split("/")[-1]])
        if request.url.path.endswith("/manifests/" + DIGESTS[image]):
            return SOURCES[image]
        if request.url.path.endswith("/tags/list"):
            return httpx.Response(
                200, json={"name": f"perfectthymetech/allegro/{image}", "tags": ["v1.0.0"]}
            )
        if request.url.path.endswith("/manifests/v1.0.0"):
            return httpx.Response(200, headers={"Docker-Content-Digest": DIGESTS[image]})
        if self.failure and image == self.failure[0]:
            return self.failure[1]
        digest = self.destinations.get(image)
        if digest is None:
            return httpx.Response(404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}]})
        if self.verify_failure == image and any(
            cmd[cmd.index("--tag") + 1] == f"{self.module.NEW}/{image}:{self.module.TAG}"
            for cmd in self.copies
        ):
            return httpx.Response(503)
        if digest == self.digests[image]:
            return self.sources[image]
        return httpx.Response(200, headers={"Docker-Content-Digest": digest})

    def run(self, args, **kwargs):
        self.commands.append(args)
        if args == BUILDX_VERSION:
            return subprocess.CompletedProcess(args, 0)
        if "inspect" in args:
            image = args[-1].split("/")[-1].split(":")[0]
            assert args[args.index("--format") + 1] == "{{json .Manifest}}"
            if self.inspect_error and self.inspect_error[0] == args[-1]:
                return subprocess.CompletedProcess(args, 1, "", self.inspect_error[1])
            if args[-1].startswith(self.module.NEW):
                value = self.destinations.get(image)
                if value is None:
                    return subprocess.CompletedProcess(args, 1, "", f"ERROR: {args[-1]}: not found")
            else:
                value = self.digests[image]
            manifest = {"digest": value, **self.sources[image].json()}
            return subprocess.CompletedProcess(args, 0, json.dumps(manifest), "")
        assert "create" in args and "--prefer-index=false" in args
        destination = args[args.index("--tag") + 1]
        image = destination.split("/")[-1].split(":")[0]
        assert args[-1] == f"{self.module.OLD}/{image}@{self.digests[image]}"
        self.destinations[image] = self.digests[image]
        return subprocess.CompletedProcess(args, 0, "", "")

    def invoke(self, apply=False):
        return self.module.main(["--apply"] if apply else [], client=self.client, run=self.run)

    @property
    def copies(self):
        return [command for command in self.commands if "create" in command]


@pytest.fixture
def registry(copier):
    fake = Registry(copier)
    yield fake
    fake.client.close()


@pytest.mark.parametrize("apply", [False, True], ids=["preview", "apply"])
@pytest.mark.parametrize(
    "failure",
    [
        subprocess.CompletedProcess(BUILDX_VERSION, 1, "private output", "private error"),
        FileNotFoundError("private path"),
        subprocess.TimeoutExpired(BUILDX_VERSION, 10, stderr=b"private error"),
    ],
    ids=["nonzero", "missing", "timeout"],
)
def test_buildx_unavailable_stops_before_lookup(registry, capsys, apply, failure):
    run = Mock(side_effect=[failure])
    argv = ["--apply"] if apply else []
    assert registry.module.main(argv, client=registry.client, run=run) == 2
    run.assert_called_once_with(
        BUILDX_VERSION, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    assert not registry.requests
    assert not registry.client.is_closed
    output = capsys.readouterr()
    assert not output.err
    assert len(output.out.splitlines()) == 1
    assert json.loads(output.out) == {"result": "failed", "reason": "buildx_unavailable"}


@pytest.mark.parametrize("apply", [False, True], ids=["preview", "apply"])
def test_buildx_probe_precedes_all_lookups(registry, apply):
    def run(args, **kwargs):
        if args == BUILDX_VERSION:
            assert not registry.commands and not registry.requests
        return registry.run(args, **kwargs)

    argv = ["--apply"] if apply else []
    assert registry.module.main(argv, client=registry.client, run=run) == 0
    assert registry.commands[0] == BUILDX_VERSION
    assert registry.commands.count(BUILDX_VERSION) == 1
    assert "inspect" in registry.commands[1]
    assert registry.requests


def test_preview_is_default_and_performs_no_writes(registry, capsys):
    assert registry.invoke() == 0
    assert not registry.copies
    output = capsys.readouterr().out
    for image, digest in DIGESTS.items():
        assert image in output and digest in output
    assert "copy" in output and "preview" in output


@pytest.mark.parametrize("media_type", [OCI, INDEX])
def test_missing_destinations_copy_digest_without_wrapping_and_verify(registry, media_type, capsys):
    if media_type == INDEX:
        registry.sources = {
            image: manifest_response(
                {
                    "schemaVersion": 2,
                    "mediaType": INDEX,
                    "manifests": [descriptor(OCI, source.content)],
                },
                INDEX,
            )
            for image, source in SOURCES.items()
        }
        registry.digests = {
            name: source.headers["Docker-Content-Digest"]
            for name, source in registry.sources.items()
        }
    assert registry.invoke(apply=True) == 0
    assert len(registry.copies) == 2
    image_commands = [cmd for cmd in registry.commands if cmd != BUILDX_VERSION]
    assert len(image_commands[:4]) == 4
    assert all("inspect" in cmd for cmd in image_commands[:4])
    output = capsys.readouterr().out
    assert all(digest in output for digest in registry.digests.values())
    assert output.count("verified") == 2
    assert sum("/blobs/" in request.url.path for request in registry.requests) == 6
    assert all(
        "authorization" not in request.headers
        for request in registry.requests
        if request.url.path == "/token"
    )


def test_equal_destination_is_skipped_and_verified(registry):
    registry.destinations.update(DIGESTS)
    assert registry.invoke(apply=True) == 0
    assert not registry.copies


def test_second_conflict_blocks_both_writes(registry):
    registry.destinations["management"] = "sha256:" + "c" * 64
    assert registry.invoke(apply=True) != 0
    assert not registry.copies


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(401),
        httpx.Response(404, json={"errors": [{"code": "NAME_UNKNOWN"}]}),
        httpx.Response(500),
        httpx.Response(200),
        httpx.Response(404, text="not found"),
    ],
)
def test_inconclusive_destination_blocks_both_writes(registry, response):
    registry.failure = ("management", response)
    assert registry.invoke(apply=True) != 0
    assert not registry.copies


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize("other_tag", [False, True])
@pytest.mark.parametrize("manifest_present", [False, True])
def test_listed_missing_destination_is_inconclusive(
    registry, capsys, apply, other_tag, manifest_present
):
    original = registry.respond

    def respond(request):
        if "/management/tags/list" in request.url.path:
            tags = ["v1.0.0"] if other_tag else []
            return httpx.Response(
                200,
                json={
                    "name": "perfectthymetech/allegro/management",
                    "tags": [*tags, registry.module.TAG],
                },
            )
        return original(request)

    if manifest_present:
        registry.failure = (
            "management",
            httpx.Response(200, headers={"Docker-Content-Digest": DIGESTS["management"]}),
        )
    registry.client.close()
    registry.client = httpx.Client(transport=httpx.MockTransport(respond))
    assert registry.invoke(apply=apply) != 0
    result = json.loads(capsys.readouterr().out)
    assert result["reason"].startswith("destination_lookup_inconclusive:")
    assert any(
        request.url.path.endswith(f"/management/manifests/{registry.module.TAG}")
        for request in registry.requests
    )
    assert not registry.copies


def test_rerun_after_partial_copy(registry):
    registry.destinations["runtime"] = DIGESTS["runtime"]
    assert registry.invoke(apply=True) == 0
    assert len(registry.copies) == 1
    assert "/management:" in registry.copies[0][registry.copies[0].index("--tag") + 1]
    registry.commands.clear()
    assert registry.invoke(apply=True) == 0
    assert not registry.copies


def test_verification_failure_stops_and_can_be_retried(registry, capsys):
    registry.verify_failure = "runtime"
    assert registry.invoke(apply=True) != 0
    failure = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert failure["reason"] == "published_image_not_anonymously_pullable"
    assert len(registry.copies) == 1
    registry.verify_failure = None
    registry.commands.clear()
    assert registry.invoke(apply=True) == 0
    assert len(registry.copies) == 1


@pytest.mark.parametrize("apply", [False, True], ids=["preview", "apply"])
def test_invalid_source_inspection_blocks_writes(registry, capsys, apply):
    source = f"{registry.module.OLD}/runtime:{registry.module.TAG}"
    registry.inspect_error = (source, "sensitive error")
    assert registry.invoke(apply=apply) == 2
    assert registry.commands[0] == BUILDX_VERSION
    assert json.loads(capsys.readouterr().out)["reason"] == f"inspection_inconclusive: {source}"
    assert not registry.copies


@pytest.mark.parametrize("operation", ["anonymous_pull", "digest"])
def test_verifier_failure_stops_copy_and_reports_no_sensitive_data(
    registry, monkeypatch, capsys, operation
):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("synthetic-secret")

    monkeypatch.setattr(registry.module.verifier, operation, fail)
    assert registry.invoke(apply=True) != 0
    assert len(registry.copies) == 1
    assert "synthetic-secret" not in capsys.readouterr().out


def test_verifier_digest_mismatch_stops_copy(registry, monkeypatch):
    monkeypatch.setattr(
        registry.module.verifier, "digest", lambda *args: {"digest": "sha256:" + "f" * 64}
    )
    assert registry.invoke(apply=True) != 0
    assert len(registry.copies) == 1


def test_inaccessible_package_is_not_confused_with_missing_tag(registry):
    original = registry.respond

    def respond(request):
        if "/management/tags/list" in request.url.path:
            return httpx.Response(403)
        return original(request)

    registry.client.close()
    registry.client = httpx.Client(transport=httpx.MockTransport(respond))
    assert registry.invoke(apply=True) != 0
    assert not registry.copies


def test_hidden_or_inaccessible_existing_reference_blocks_writes(registry):
    original = registry.respond

    def respond(request):
        if "/management/manifests/v1.0.0" in request.url.path:
            return httpx.Response(404, json={"errors": [{"code": "MANIFEST_UNKNOWN"}]})
        return original(request)

    registry.client.close()
    registry.client = httpx.Client(transport=httpx.MockTransport(respond))
    assert registry.invoke(apply=True) != 0
    assert not registry.copies


def test_copy_failure_can_be_retried(registry):
    original = registry.run

    def fail_second_copy(args, **kwargs):
        if "create" in args and "/management:" in args[args.index("--tag") + 1]:
            return subprocess.CompletedProcess(args, 1, "", "sensitive error")
        return original(args, **kwargs)

    assert registry.module.main(["--apply"], client=registry.client, run=fail_second_copy) != 0
    assert registry.destinations == {"runtime": DIGESTS["runtime"]}
    registry.commands.clear()
    assert registry.invoke(apply=True) == 0
    assert len(registry.copies) == 1


def test_new_conflict_after_preflight_does_not_get_overwritten(registry):
    original = registry.module.destination_digest
    calls = 0

    def race(client, image, run):
        nonlocal calls
        calls += 1
        if calls == 3:
            return "sha256:" + "f" * 64
        return original(client, image, run)

    registry.module.destination_digest = race
    try:
        assert registry.invoke(apply=True) != 0
        assert not registry.copies
    finally:
        registry.module.destination_digest = original


@pytest.mark.parametrize(
    "error", ["unauthorized", "network timeout", "ERROR: unrelated: not found", ""]
)
def test_signed_in_inspection_failure_is_inconclusive_even_if_anonymous_tag_is_missing(
    registry, error, capsys
):
    destination = f"{registry.module.NEW}/management:{registry.module.TAG}"
    registry.inspect_error = (destination, error)
    assert registry.invoke(apply=True) != 0
    failure = json.loads(capsys.readouterr().out)
    assert failure["reason"] == f"inspection_inconclusive: {destination}"
    assert not registry.copies


def test_signed_in_and_anonymous_destination_disagreement_blocks_writes(registry):
    original = registry.respond

    def respond(request):
        if "/management/manifests/" in request.url.path:
            return httpx.Response(200, headers={"Docker-Content-Digest": DIGESTS["management"]})
        return original(request)

    registry.client.close()
    registry.client = httpx.Client(transport=httpx.MockTransport(respond))
    assert registry.invoke(apply=True) != 0
    assert not registry.copies
