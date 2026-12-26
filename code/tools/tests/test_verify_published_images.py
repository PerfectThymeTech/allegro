"""Contracts for the published-image checks, using a fake registry."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from publication_fixtures import (
    BLOBS,
    DIGESTS,
    INDEX,
    OCI,
    SOURCES,
    descriptor,
    image_manifest,
    manifest_response,
)

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
WORKFLOW = SCRIPTS.parents[2] / ".github/workflows/images.yml"
IMAGE = "ghcr.io/perfectthymetech/allegro/runtime"
OLD_PATH = "ghcr.io/marvinbuss/caller-ai"
SHA = "a" * 40
TAG = "sha-" + SHA
DIGEST = "sha256:" + "b" * 64
MISSING = {"errors": [{"code": "MANIFEST_UNKNOWN"}]}


@pytest.fixture
def module(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    import verify_published_images

    return verify_published_images


def registry(manifest_status=200, seen=None, *, listing=None, manifest_body=None, token=None):
    def respond(request):
        if seen is not None:
            seen.append(request)
        if request.url.path == "/token":
            return token or httpx.Response(200, json={"token": "synthetic-token"})
        if request.url.path.endswith("/tags/list"):
            if listing is not None:
                return listing
            name = request.url.path.removeprefix("/v2/").removesuffix("/tags/list")
            return httpx.Response(200, json={"name": name, "tags": ["v1.0.0"]})
        if "/manifests/" in request.url.path:
            authorized = request.headers.get("Authorization") == "Bearer synthetic-token"
            if not authorized:
                return httpx.Response(401)
            if manifest_status == "timeout":
                raise httpx.ReadTimeout("manifest lookup timed out", request=request)
            if manifest_status == 200:
                return httpx.Response(200, headers={"Docker-Content-Digest": DIGEST})
            if isinstance(manifest_body, str):
                return httpx.Response(
                    manifest_status,
                    headers={"Content-Type": "application/json"},
                    text=manifest_body,
                )
            return httpx.Response(manifest_status, json=manifest_body)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(respond))


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize("detail", [None, "private diagnostic"], ids=["absent", "string"])
def test_tag_free_requires_package_access_and_explicit_manifest_absence(module, image, detail):
    name = f"perfectthymetech/allegro/{image}"
    repository = f"ghcr.io/{name}"
    with registry(200) as client, pytest.raises(ValueError, match="published_image_tag_exists"):
        module.tag_free(client, repository, TAG)

    seen = []
    body = (
        MISSING if detail is None else {"errors": [{"code": "MANIFEST_UNKNOWN", "detail": detail}]}
    )
    with registry(404, seen, manifest_body=body) as client:
        assert module.tag_free(client, repository, TAG)["result"] == "tag_free"
    assert {request.url.path for request in seen} == {
        "/token",
        f"/v2/{name}/tags/list",
        f"/v2/{name}/manifests/{TAG}",
    }
    assert len({r.headers.get("authorization") for r in seen if r.url.path != "/token"}) == 1


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize("stage", ["listing", "manifest"])
@pytest.mark.parametrize("problem", ["expired", "oversized"])
def test_commit_preflight_bounds_each_read_under_one_deadline(
    module, monkeypatch, image, stage, problem, capsys
):
    name = f"perfectthymetech/allegro/{image}"
    now = 0
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    seen = []

    class SlowOrLargeDocument(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal now
            data = {"name": name, "tags": []} if stage == "listing" else MISSING
            yield json.dumps({**data, "detail": "private diagnostic"}).encode()
            if problem == "expired":
                now = 30
                yield b" "
            else:
                yield b" " * (4 * 1024 * 1024)
            pytest.fail("read beyond the commit preflight limit")

    def respond(request):
        nonlocal now
        assert request.method == "GET" and request.url.host == "ghcr.io"
        if request.url.path == "/token":
            now += 10
            return httpx.Response(200, json={"token": "synthetic-token"})
        assert request.headers["authorization"] == "Bearer synthetic-token"
        if request.url.path == f"/v2/{name}/tags/list":
            seen.append("listing")
            if stage == "listing":
                return httpx.Response(200, stream=SlowOrLargeDocument())
            now += 10
            return httpx.Response(200, json={"name": name, "tags": []})
        assert request.url.path == f"/v2/{name}/manifests/{TAG}"
        seen.append("manifest")
        return httpx.Response(404, stream=SlowOrLargeDocument())

    args = ["--operation", "tag-free", "--image", f"ghcr.io/{name}", "--tag", TAG]
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        assert module.main(args, client=client) == 2
    assert seen == (["listing"] if stage == "listing" else ["listing", "manifest"])
    captured = capsys.readouterr()
    assert not captured.err
    assert json.loads(captured.out) == {
        "result": "published_image_check_failed",
        "reason": "published_image_lookup_failed",
    }


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize(
    "status,body",
    [
        (401, None),
        (403, None),
        (404, None),
        (404, {"errors": [{"code": "NAME_UNKNOWN"}]}),
        (404, {"errors": [{"code": "MANIFEST_UNKNOWN"}, {"code": "DENIED"}]}),
        (302, None),
        ("timeout", None),
    ],
)
def test_commit_check_stops_on_inconclusive_manifest(module, image, status, body):
    repository = f"ghcr.io/perfectthymetech/allegro/{image}"
    args = ["--operation", "tag-free", "--image", repository, "--tag", TAG]
    with registry(status, manifest_body=body) as client:
        assert module.main(args, client=client) == 2


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize("case", ["denied", "unreadable", "wrong-name", "invalid-tags", "listed"])
def test_missing_manifest_cannot_override_package_evidence(module, image, case):
    name = f"perfectthymetech/allegro/{image}"
    listing = {
        "denied": httpx.Response(403),
        "unreadable": httpx.Response(404),
        "wrong-name": httpx.Response(200, json={"name": "other", "tags": []}),
        "invalid-tags": httpx.Response(200, json={"name": name, "tags": "v1.0.0"}),
        "listed": httpx.Response(200, json={"name": name, "tags": ["v1.0.0", TAG]}),
    }[case]
    args = ["--operation", "tag-free", "--image", f"ghcr.io/{name}", "--tag", TAG]
    with registry(404, listing=listing, manifest_body=MISSING) as client:
        assert module.main(args, client=client) == 2


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize(
    "case", ["token", "name", "tags", "metadata", "errors", "code", "nan", "inf", "negative-inf"]
)
def test_invalid_registry_json_never_proves_a_commit_tag_free(module, image, case, capsys):
    name = f"perfectthymetech/allegro/{image}"
    listing = json.dumps({"name": name, "tags": []})
    prefix = {
        "name": '"name":"private",',
        "tags": f'"tags":["{TAG}"],',
        "metadata": '"detail":{"id":"private","id":"other"},',
        "nan": '"detail":[{"id":NaN}],',
    }.get(case, "")
    body = {
        "errors": '{"errors":[{"code":"DENIED"}],"errors":[{"code":"MANIFEST_UNKNOWN"}]}',
        "code": r'{"errors":[{"code":"DENIED","co\u0064e":"MANIFEST_UNKNOWN"}]}',
        "inf": '{"errors":[{"code":"MANIFEST_UNKNOWN","detail":[Infinity]}]}',
    }.get(case, MISSING)
    token = None
    if case == "token":
        token = httpx.Response(200, text='{"token":"private","token":"synthetic-token"}')
    if case == "negative-inf":
        token = httpx.Response(200, text='{"token":"synthetic-token","ignored":-Infinity}')
    args = ["--operation", "tag-free", "--image", f"ghcr.io/{name}", "--tag", TAG]
    response = httpx.Response(200, text="{" + prefix + listing[1:])
    with registry(404, listing=response, manifest_body=body, token=token) as client:
        assert module.main(args, client=client) == 2
    captured = capsys.readouterr()
    assert not captured.err
    assert json.loads(captured.out) == {
        "result": "published_image_check_failed",
        "reason": "published_image_token_invalid"
        if token is not None
        else "published_image_lookup_failed",
    }


def test_tag_free_fails_on_an_unexpected_registry_answer(module):
    with pytest.raises(ValueError, match="published_image_lookup_failed"):
        module.tag_free(registry(500), IMAGE, TAG)


@pytest.mark.parametrize("image", DIGESTS)
@pytest.mark.parametrize("missing", [None, 0, 1, 2], ids=["ok", "config", "first", "last"])
def test_anonymous_pull_checks_every_blob_without_credentials(
    module, monkeypatch, tmp_path, image, missing, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", "synthetic-credential")
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    seen = []
    document = SOURCES[image].json()
    expected = [part["digest"] for part in [document["config"], *document["layers"]]]
    name = f"perfectthymetech/allegro/{image}"

    def respond(request):
        assert request.url.host == "ghcr.io" and request.method == "GET"
        if request.url.path == "/token":
            assert "authorization" not in request.headers
            return httpx.Response(200, json={"token": "synthetic-token"})
        assert request.headers["authorization"] == "Bearer synthetic-token"
        if request.url.path == f"/v2/{name}/manifests/{TAG}":
            return SOURCES[image]
        assert request.url.path.startswith(f"/v2/{name}/blobs/")
        digest = request.url.path.split("/")[-1]
        seen.append(digest)
        if missing is not None and digest == expected[missing]:
            return httpx.Response(403, text="private diagnostic")
        return httpx.Response(200, content=BLOBS[digest])

    args = ["--operation", "anonymous-pull", "--image", f"ghcr.io/{name}", "--tag", TAG]
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        assert module.main(args, client=client) == (0 if missing is None else 2)
    captured = capsys.readouterr()
    assert not captured.err and "private" not in captured.out
    if missing is None:
        assert seen == expected and json.loads(captured.out)["result"] == "anonymous_pull_ok"
    else:
        assert json.loads(captured.out)["reason"] == "published_image_not_anonymously_pullable"
        evidence = summary.read_text(encoding="utf-8")
        assert f"ghcr.io/{name}:{TAG}" in evidence and DIGESTS[image] in evidence
        assert "verified=no" in evidence and "anonymous pull failed" in evidence
        assert "private" not in evidence and "synthetic" not in evidence


def test_invalid_manifest_does_not_report_unvalidated_digest(module, tmp_path, monkeypatch):
    summary = tmp_path / "summary"
    summary.touch()
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    args = ["--operation", "anonymous-pull", "--image", IMAGE, "--tag", TAG]
    with registry(200) as client:
        assert module.main(args, client=client) == 2
    assert DIGEST not in summary.read_text(encoding="utf-8")


@pytest.mark.parametrize("image", DIGESTS)
def test_commit_pull_refuses_even_a_readable_one_platform_index(module, image):
    source = SOURCES[image]
    child = descriptor(source.headers["Content-Type"], source.content)
    index = manifest_response({"schemaVersion": 2, "mediaType": INDEX, "manifests": [child]}, INDEX)

    def respond(request):
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        if request.url.path.endswith(f"/manifests/{TAG}"):
            return index
        if request.url.path.endswith(f"/manifests/{DIGESTS[image]}"):
            return source
        return httpx.Response(200, content=BLOBS[request.url.path.split("/")[-1]])

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(module.AnonymousPullFailed):
            module.anonymous_pull(client, f"ghcr.io/perfectthymetech/allegro/{image}", TAG)


def test_blob_redirect_only_sends_anonymous_authorization_to_registry(module):
    transfers = []

    def respond(request):
        if request.url.host == "pkg-containers.githubusercontent.com":
            assert "authorization" not in request.headers
            digest = request.url.path.removeprefix("/")
            transfers.append(digest)
            return httpx.Response(200, content=BLOBS[digest])
        assert request.url.host == "ghcr.io"
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        if "/manifests/" in request.url.path:
            return SOURCES["runtime"]
        digest = request.url.path.split("/")[-1]
        return httpx.Response(
            307, headers={"Location": f"https://pkg-containers.githubusercontent.com/{digest}"}
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = module.anonymous_pull(client, IMAGE, TAG)
    assert result["digest"] == DIGESTS["runtime"] and len(transfers) == 3


@pytest.mark.parametrize(
    "problem", ["corrupt", "truncated", "timeout", "redirect", "too-many", "too-large"]
)
def test_anonymous_pull_fails_closed_on_unverifiable_content(module, problem):
    def respond(request):
        assert request.url.host == "ghcr.io"
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        if "/manifests/" in request.url.path:
            document = image_manifest(OCI, "a")
            if problem == "too-many":
                document["layers"] *= 256
            if problem == "too-large":
                document["layers"][0]["size"] = module.MAX_PULL_BYTES
            return manifest_response(document, OCI)
        assert problem not in ("too-many", "too-large")
        if problem == "timeout":
            raise httpx.ReadTimeout("private")
        if problem == "redirect":
            return httpx.Response(307, headers={"Location": "https://untrusted.invalid/blob"})
        body = BLOBS[request.url.path.split("/")[-1]]
        return httpx.Response(200, content=body[:-1] + (b"x" if problem == "corrupt" else b""))

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(ValueError, match="published_image_not_anonymously_pullable"):
            module.anonymous_pull(client, IMAGE, TAG)


def test_anonymous_pull_requires_a_readable_manifest(module):
    with pytest.raises(ValueError, match="published_image_not_anonymously_pullable"):
        module.anonymous_pull(registry(404), IMAGE, TAG)


def test_pull_stops_reading_anonymous_authorization_at_deadline(module, monkeypatch, capsys):
    now = 0
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(module, "PULL_SECONDS", 3)
    reads = []

    class SlowAuthorization(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal now
            for chunk in (b'{"token":"private', b'-value"', b"}"):
                now += 2
                reads.append(now)
                yield chunk

    def respond(request):
        assert request.url.path == "/token" and "authorization" not in request.headers
        assert request.extensions["timeout"]["read"] <= 3
        return httpx.Response(200, stream=SlowAuthorization())

    args = ["--operation", "anonymous-pull", "--image", IMAGE, "--tag", TAG]
    with httpx.Client(transport=httpx.MockTransport(respond), timeout=30) as client:
        assert module.main(args, client=client) == 2
    assert reads == [2, 4]
    captured = capsys.readouterr()
    assert not captured.err and "private" not in captured.out
    assert json.loads(captured.out)["reason"] == "published_image_not_anonymously_pullable"


def test_pull_bounds_authorization_before_the_first_body_chunk(module, monkeypatch):
    monkeypatch.setattr(module, "PULL_SECONDS", 0.1)

    def stalled(request):
        assert request.url.path == "/token"
        assert 0 < request.extensions["timeout"]["read"] <= 0.1
        if sys.platform == "linux":
            time.sleep(2)
            pytest.fail("Ubuntu publication must interrupt a stalled authorization request")
        raise httpx.ReadTimeout("no response")

    with httpx.Client(transport=httpx.MockTransport(stalled)) as client:
        with pytest.raises(module.AnonymousPullFailed) as failure:
            module.anonymous_pull(client, IMAGE, TAG)
    assert failure.value.observed is None


def test_pull_rejects_expiry_while_finishing_the_last_layer(module, monkeypatch):
    now = 0
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: now))
    last = SOURCES["runtime"].json()["layers"][-1]["digest"]

    class LateEnd(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal now
            yield BLOBS[last]
            now = module.PULL_SECONDS

    def respond(request):
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        if "/manifests/" in request.url.path:
            return SOURCES["runtime"]
        digest = request.url.path.split("/")[-1]
        if digest == last:
            return httpx.Response(200, stream=LateEnd())
        return httpx.Response(200, content=BLOBS[digest])

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(ValueError, match="published_image_not_anonymously_pullable"):
            module.anonymous_pull(client, IMAGE, TAG)


def test_digest_returns_the_manifest_digest(module):
    assert module.digest(registry(200), IMAGE, TAG)["digest"] == DIGEST
    with pytest.raises(ValueError, match="published_image_digest_unavailable"):
        module.digest(registry(404), IMAGE, TAG)


@pytest.mark.parametrize(
    "image,tag",
    [
        ("ghcr.io/other/runtime", TAG),
        ("ghcr.io/perfectthymetech/allegro/runtime/../x", TAG),
        (IMAGE, "latest"),
        (IMAGE, "v1.2"),
    ],
)
def test_only_the_project_images_and_immutable_tags_are_accepted(module, image, tag):
    with pytest.raises(ValueError, match="published_image_reference_invalid"):
        module.digest(registry(200), image, tag)


def test_main_reports_failures_without_a_traceback(module, capsys):
    code = module.main(
        ["--operation", "tag-free", "--image", IMAGE, "--tag", TAG], client=registry(200)
    )
    assert code == 2 and "published_image_tag_exists" in capsys.readouterr().out


@pytest.fixture
def images_workflow():
    import yaml

    return yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def classify(workflow, tmp_path, event, ref, deleted=False):
    job = workflow["jobs"]["classify"]
    [selector] = job["steps"]
    assert selector["shell"] == "bash"
    assert selector["env"]["DELETED"] == "${{ github.event.deleted }}"
    assert job["outputs"] == {
        key: "${{ steps." + selector["id"] + ".outputs." + key + " }}"
        for key in ("mode", "version")
    }
    for forbidden in ("${{", "docker", "ghcr.io", "uv run"):
        assert forbidden not in selector["run"]
    output = tmp_path / "outputs"
    output.write_bytes(b"")
    bash = "bash"
    shell_env = {}
    if os.name == "nt":
        # A bare bash.exe can select the WSL launcher instead of Git for Windows.
        git = shutil.which("git.exe")
        assert git, "Git for Windows is required to run the workflow classifier"
        bash = str(Path(git).parents[1] / "bin" / "bash.exe")
        shell_env["SystemRoot"] = os.environ["SystemRoot"]
    subprocess.run(
        [bash, "-eo", "pipefail", "-c", selector["run"]],
        cwd=tmp_path,
        env={
            **shell_env,
            "GITHUB_OUTPUT": output.name,
            "GITHUB_EVENT_NAME": event,
            "GITHUB_REF": ref,
            "GITHUB_SHA": SHA,
            "DELETED": str(deleted).lower(),
        },
        check=True,
        timeout=10,
    )
    return dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())


@pytest.mark.parametrize(
    "event,ref,deleted,expected",
    [
        ("push", "refs/heads/main", False, {"mode": "commit"}),
        ("workflow_dispatch", "refs/heads/v1.2.3", False, {"mode": "commit"}),
        ("workflow_dispatch", "refs/tags/v1.2.3", False, {"mode": "release", "version": "v1.2.3"}),
        ("push", "refs/tags/v12.34.56", False, {"mode": "release", "version": "v12.34.56"}),
        ("push", "refs/tags/v1.2", False, {"mode": "commit"}),
        ("push", "refs/tags/v1.2.3-rc1", False, {"mode": "commit"}),
        ("push", "refs/tags/v1x2x3", False, {"mode": "commit"}),
        ("push", "refs/tags/v1.2.3$(exit 1)", False, {"mode": "commit"}),
        ("push", "refs/tags/v1.2.3", True, {}),
        ("push", "refs/heads/main", True, {}),
    ],
)
def test_publication_classifier(images_workflow, tmp_path, event, ref, deleted, expected):
    assert images_workflow["on"]["push"] == {"branches": ["main"], "tags": ["v*"]}
    assert "workflow_dispatch" in images_workflow["on"]
    assert classify(images_workflow, tmp_path, event, ref, deleted) == expected


@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
def test_classifier_rejects_overlength_versions_before_either_output(
    images_workflow, tmp_path, event
):
    version = "v1.2." + "3" * 123
    ref = f"refs/tags/{version}"
    assert classify(images_workflow, tmp_path, event, ref) == {
        "mode": "release",
        "version": version,
    }
    with pytest.raises(subprocess.CalledProcessError) as error:
        classify(images_workflow, tmp_path, event, ref + "4")
    assert error.value.returncode == 1
    assert (tmp_path / "outputs").read_bytes() == b""


@pytest.mark.parametrize("image", ["runtime", "management"])
def test_release_requires_only_the_version_tag_to_be_free(images_workflow, image, tmp_path, module):
    import publish_release

    selected = classify(images_workflow, tmp_path, "push", "refs/tags/v1.2.3")
    assert selected["mode"] == "release"
    job = images_workflow["jobs"]["release"]
    assert job["env"]["RELEASE_VERSION"] == "${{ needs.classify.outputs.version }}"
    assert "needs.classify.outputs.version != ''" in job["if"]
    assert not any("--operation tag-free" in step.get("run", "") for step in job["steps"])
    requests = []

    def respond(request):
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        requests.append(request.url.path)
        if request.url.path.endswith(f"/manifests/{TAG}"):
            return SOURCES[request.url.path.split("/")[-3]]
        return httpx.Response(404, json=MISSING)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        pair, blockers = publish_release.resolve(
            client, TAG, selected["version"], deadline=time.monotonic() + 60
        )
    repository = f"ghcr.io/perfectthymetech/allegro/{image}"
    assert not blockers and repository in {candidate.repository for candidate in pair}
    assert f"/v2/perfectthymetech/allegro/{image}/manifests/v1.2.3" in requests


def test_publications_share_only_conflicting_keys(images_workflow):
    commit = images_workflow["concurrency"]
    release = images_workflow["jobs"]["release"]["concurrency"]
    assert commit["cancel-in-progress"] == release["cancel-in-progress"] == "false"
    assert commit["group"] == "images-commit-${{ github.sha }}"
    assert release["group"] == "images-version-${{ needs.classify.outputs.version }}"

    def keys(sha, version=None):
        groups = {commit["group"].replace("${{ github.sha }}", sha)}
        if version:
            groups.add(release["group"].replace("${{ needs.classify.outputs.version }}", version))
        return groups

    other = "b" * 40
    first = keys(SHA, "v1.2.3")
    assert first & keys(SHA)
    assert first & keys(SHA, "v1.2.4")
    assert first & keys(other, "v1.2.3")
    assert first.isdisjoint(keys(other, "v1.2.4"))
    assert first.isdisjoint(keys(other))


def test_only_release_coordinates_the_pair(images_workflow):
    jobs = images_workflow["jobs"]
    assert [
        role
        for role, job in jobs.items()
        for step in job["steps"]
        if "publish_release.py" in step.get("run", "")
    ] == ["release"]
    for role in ("publish", "release"):
        job = jobs[role]
        assert "needs.classify.result == 'success'" in job["if"]
        assert "TRIVY" not in job["env"]
        [checkout] = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        [login] = [s for s in job["steps"] if "docker login" in s.get("run", "")]
        assert "--password-stdin" in login["run"]
    release = jobs["release"]["steps"]
    assert "publish_release.py" in release[-1]["run"]
    assert all(
        "docker build" not in s.get("run", "") and "docker push" not in s.get("run", "")
        for s in release
    )


def test_release_budget_starts_before_checkout_and_login(images_workflow, module):
    import publish_release

    job = images_workflow["jobs"]["release"]
    first, *setup, coordinator = job["steps"]
    assert "time.monotonic()" in first["run"] and '"$GITHUB_OUTPUT"' in first["run"]
    assert "started=" in first["run"]
    assert (
        coordinator["env"]["RELEASE_STARTED"] == "${{ steps." + first["id"] + ".outputs.started }}"
    )
    assert any(step.get("uses", "").startswith("actions/checkout@") for step in setup)
    assert any("docker login" in step.get("run", "") for step in setup)
    assert publish_release.JOB_SECONDS == int(job["timeout-minutes"]) * 60


@pytest.mark.parametrize("image", ["runtime", "management"])
def test_local_scan_blocks_low_secret_before_push(
    images_workflow, image, tmp_path, monkeypatch, capsys
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import scan_publication

    pin = images_workflow["env"]["TRIVY"]
    assert pin == scan_publication.SCANNER
    monkeypatch.setenv("TRIVY", pin)
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    publish = images_workflow["jobs"]["publish"]
    commands = [step.get("run", "").strip() for step in publish["steps"]]
    [scan] = [cmd for cmd in commands if "scan_publication.py" in cmd]
    assert scan == (
        "uv run --project code/tools --locked python code/tools/scripts/scan_publication.py "
        '"$IMAGE:sha-${GITHUB_SHA}"'
    )
    assert 'docker push --platform linux/amd64 "$IMAGE:sha-${GITHUB_SHA}"' in commands
    assert "--severity" not in WORKFLOW.read_text(encoding="utf-8")
    target = publish["env"]["IMAGE"].replace("${{ matrix.image }}", image) + ":" + TAG
    private = "synthetic-private-match"

    def run(command, **kwargs):
        assert command[-1] == target and pin in command and kwargs["capture_output"]
        assert "--severity" not in command
        result = {
            "Target": image,
            "Class": "os-pkgs",
            "Type": "alpine",
            "Packages": [{"Name": "busybox", "Version": "1.0-r0"}],
            "Secrets": [{"Severity": "LOW", "Match": private}],
        }
        return subprocess.CompletedProcess(
            command, 0, json.dumps({"SchemaVersion": 2, "Results": [result]}), private
        )

    assert scan_publication.main([target], run=run) != 0
    output = capsys.readouterr()
    report = summary.read_text(encoding="utf-8")
    assert "secret found" in report
    assert private not in output.out + output.err + report


def test_main_and_release_share_a_concurrency_group_for_the_same_commit(images_workflow):
    group = images_workflow["concurrency"]["group"].replace("${{ github.sha }}", SHA)
    main = group.replace("${{ github.ref }}", "refs/heads/main")
    release = group.replace("${{ github.ref }}", "refs/tags/v1.2.3")
    assert main == release
    assert SHA in main


def test_the_images_workflow_never_deletes_or_prunes_package_versions():
    source = WORKFLOW.read_text(encoding="utf-8")
    for forbidden in ("delete-package-versions", "-X DELETE", "--method DELETE", "prune"):
        assert forbidden not in source
    assert "tag-free" in source and "anonymous-pull" in source


def test_only_publishers_have_package_write_permission(images_workflow):
    read = {"contents": "read"}
    write = {"contents": "read", "packages": "write"}
    assert images_workflow["permissions"] == read
    jobs = images_workflow["jobs"]
    assert {name: job["permissions"] for name, job in jobs.items()} == {
        "classify": read,
        "publish": write,
        "release": write,
    }


def test_publication_jobs_are_bounded_and_pinned(images_workflow):
    limits = {"classify": 5, "publish": 30, "release": 45}
    for role, job in images_workflow["jobs"].items():
        assert job["timeout-minutes"] == str(limits[role])
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", step["uses"])
                if step["uses"].startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] == "false"
    publish = images_workflow["jobs"]["publish"]
    scanner = publish["env"].get("TRIVY", images_workflow.get("env", {}).get("TRIVY"))
    assert re.fullmatch(r"aquasec/trivy:[^@]+@sha256:[0-9a-f]{64}", scanner)


def test_commit_jobs_stop_before_build_on_failed_tag_check(images_workflow):
    job = images_workflow["jobs"]["publish"]
    assert job.get("continue-on-error", "false") == "false"
    assert job["strategy"]["fail-fast"] == "false"
    matrix = job["strategy"]["matrix"]["include"]
    assert sorted((entry["image"], entry["context"]) for entry in matrix) == [
        ("management", "code/management"),
        ("runtime", "code/backend"),
    ]
    steps = job["steps"]

    def required_step(*markers):
        matches = [
            i
            for i, step in enumerate(steps)
            if any(marker in step.get("run", "") for marker in markers)
        ]
        assert len(matches) == 1, markers
        [index] = matches
        assert steps[index].get("continue-on-error", "false") == "false"
        assert steps[index].get("if", "success()") == "success()"
        return index

    check = required_step("--operation tag-free")
    build = required_step("docker build")
    scan = required_step("--scanners vuln,secret", "scan_publication.py")
    login = required_step("docker login")
    push = required_step("docker push")
    pull = required_step("--operation anonymous-pull")
    proof = required_step("commit_provenance.py --check")
    record = required_step("commit_provenance.py --record")
    assert check < build < proof < scan < login < push < pull < record
    assert "docker buildx build --platform linux/amd64 --output type=docker" in steps[build]["run"]
    assert '--metadata-file "$RUNNER_TEMP/buildx.json"' in steps[build]["run"]
    assert '--label "org.opencontainers.image.revision=$GITHUB_SHA"' in steps[build]["run"]
    assert (
        '--label "io.allegro.build=$IMAGE:$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"'
        in steps[build]["run"]
    )
    assert steps[build]["env"]["BUILDX_METADATA_PROVENANCE"] == "min"
    assert steps[build]["env"]["BUILDX_NO_DEFAULT_ATTESTATIONS"] == "true"
    assert "--push" not in steps[build]["run"]
    assert steps[record]["env"] == {
        "VERIFIED_DIGEST": "${{ steps." + steps[pull]["id"] + ".outputs.digest }}",
        "VERIFIED_CONFIG": "${{ steps." + steps[pull]["id"] + ".outputs.config }}",
    }
    [upload] = [
        step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert steps.index(upload) > record and upload.get("if", "success()") == "success()"
    assert upload.get("continue-on-error", "false") == "false"
    assert upload["with"] == {
        "path": "${{ runner.temp }}/provenance.json",
        "name": "provenance-${{ matrix.image }}-${{ github.sha }}-"
        "${{ github.run_id }}-${{ github.run_attempt }}",
        "if-no-files-found": "error",
    }
    assert not any("--operation digest" in step.get("run", "") for step in steps)
    for index in (check, pull):
        command = steps[index]["run"]
        assert "verify_published_images.py" in command
        assert '--image "$IMAGE"' in command and '--tag "sha-${GITHUB_SHA}"' in command
    assert "||" not in steps[check]["run"]
    assert "$IMAGE:sha-${GITHUB_SHA}" in steps[build]["run"]
    assert "${{ matrix.context }}" in steps[build]["run"]
    assert "--password-stdin" in steps[login]["run"]
    assert 'docker push --platform linux/amd64 "$IMAGE:' in steps[push]["run"]


@pytest.mark.parametrize("image", ["runtime", "management"])
@pytest.mark.parametrize("tag", [TAG, "v1.2.3"])
def test_the_organization_path_is_accepted_and_the_old_path_is_rejected(module, image, tag):
    # Feature 098: the images moved to the organization-owned path; the old path is invalid.
    new = f"ghcr.io/perfectthymetech/allegro/{image}"
    assert module.digest(registry(200), new, tag)["digest"] == DIGEST
    with pytest.raises(ValueError, match="published_image_reference_invalid"):
        module.digest(registry(200), f"{OLD_PATH}/{image}", tag)


def test_the_images_publish_only_from_this_repository_under_the_organization_path(images_workflow):
    # Feature 008 (R5): the guard is the repository ID, so a rename keeps publishing.
    # Feature 098: the package path is owned by the PerfectThymeTech organization.
    source = WORKFLOW.read_text(encoding="utf-8")
    jobs = images_workflow["jobs"]
    assert "github.repository ==" not in source
    assert jobs["publish"]["env"]["IMAGE"] == "ghcr.io/perfectthymetech/allegro/${{ matrix.image }}"
    assert OLD_PATH not in source
    for role, mode in (("publish", "commit"), ("release", "release")):
        job = jobs[role]
        assert job.get("needs") in ("classify", ["classify"])
        assert "||" not in job["if"]
        guards = {part.strip() for part in job["if"].split("&&")}
        assert "github.repository_id == '1430241032'" in guards
        assert f"needs.classify.outputs.mode == '{mode}'" in guards
    assert "strategy" not in jobs["release"]
    [coordinator] = [
        step["run"]
        for step in jobs["release"]["steps"]
        if "publish_release.py" in step.get("run", "")
    ]
    assert "--image" not in coordinator
