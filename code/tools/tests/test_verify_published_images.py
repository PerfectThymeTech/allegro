"""Contracts for the published-image checks, using a fake registry."""

import re
from pathlib import Path

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
IMAGE = "ghcr.io/perfectthymetech/allegro/runtime"
OLD_PATH = "ghcr.io/marvinbuss/caller-ai"
TAG = "sha-" + "a" * 40
DIGEST = "sha256:" + "b" * 64


@pytest.fixture
def module(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_published_images

    return verify_published_images


def registry(manifest_status=200, seen=None, public=True):
    def respond(request):
        if seen is not None:
            seen.append(request)
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        if "/manifests/" in request.url.path:
            authorized = request.headers.get("Authorization") == "Bearer synthetic-token"
            status = manifest_status if authorized and (public or True) else 401
            return httpx.Response(status, headers={"Docker-Content-Digest": DIGEST})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(respond))


def test_tag_free_fails_when_the_tag_exists_and_passes_when_it_does_not(module):
    with pytest.raises(ValueError, match="published_image_tag_exists"):
        module.tag_free(registry(200), IMAGE, TAG)
    assert module.tag_free(registry(404), IMAGE, TAG)["result"] == "tag_free"


def test_tag_free_fails_on_an_unexpected_registry_answer(module):
    with pytest.raises(ValueError, match="published_image_lookup_failed"):
        module.tag_free(registry(500), IMAGE, TAG)


def test_anonymous_pull_sends_no_credentials(module, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "synthetic-credential")
    seen = []
    assert module.anonymous_pull(registry(200, seen), IMAGE, TAG)["result"] == "anonymous_pull_ok"
    token_request = next(request for request in seen if request.url.path == "/token")
    assert "authorization" not in token_request.headers
    with pytest.raises(ValueError, match="published_image_not_anonymously_pullable"):
        module.anonymous_pull(registry(404), IMAGE, TAG)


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


def test_the_images_workflow_never_deletes_or_prunes_package_versions():
    import yaml

    path = SCRIPTS.parents[2] / ".github/workflows/images.yml"
    source = path.read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    for forbidden in ("delete-package-versions", "-X DELETE", "--method DELETE", "prune"):
        assert forbidden not in source
    assert workflow["permissions"] == {"contents": "read"}
    for job in workflow["jobs"].values():
        assert job["permissions"] == {"contents": "read", "packages": "write"}
    assert "tag-free" in source and "anonymous-pull" in source and "--operation digest" in source


@pytest.mark.parametrize("image", ["runtime", "management"])
def test_the_organization_path_is_accepted_and_the_old_path_is_rejected(module, image):
    # Feature 098: the images moved to the organization-owned path; the old path is invalid.
    new = f"ghcr.io/perfectthymetech/allegro/{image}"
    assert module.digest(registry(200), new, TAG)["digest"] == DIGEST
    with pytest.raises(ValueError, match="published_image_reference_invalid"):
        module.digest(registry(200), f"{OLD_PATH}/{image}", TAG)


def test_the_images_publish_only_from_this_repository_under_the_organization_path():
    # Feature 008 (R5): the guard is the repository ID, so a rename keeps publishing.
    # Feature 098: the package path is owned by the PerfectThymeTech organization.
    import yaml

    path = SCRIPTS.parents[2] / ".github/workflows/images.yml"
    source = path.read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    [job] = [job for job in workflow["jobs"].values() if "if" in job]
    assert job["if"] == "github.repository_id == '1430241032'"
    assert "github.repository ==" not in source
    assert job["env"]["IMAGE"] == "ghcr.io/perfectthymetech/allegro/${{ matrix.image }}"
    assert OLD_PATH not in source


def images_job():
    import yaml

    path = SCRIPTS.parents[2] / ".github/workflows/images.yml"
    workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    return workflow, workflow["jobs"]["publish"]


def steps_that_run(version, missing):
    # The conditions only compare the output of an earlier step with a fixed text.
    outputs = {("tags", "version"): version, ("release", "missing"): missing}
    names = []
    for step in images_job()[1]["steps"]:
        if "if" in step:
            condition = r"steps\.(\w+)\.outputs\.(\w+) (==|!=) '(\w*)'"
            found = re.fullmatch(condition, step["if"])
            assert found, step["if"]
            equal = outputs[found[1], found[2]] == found[4]
            if equal != (found[3] == "=="):
                continue
        names.append(step["name"])
    return names[names.index("Work out the immutable tags") + 1 :]


def test_a_release_of_a_published_commit_only_adds_its_version():
    scan = "Scan the image for secrets and HIGH or CRITICAL vulnerabilities"
    sign_in = "Sign in to the registry"
    checks = ["Prove the image can be pulled without credentials", "Report the digests"]
    assert steps_that_run("v1.2.3", "true") == [
        "Check the published images of the release",
        "Get the published image",
        scan,
        sign_in,
        "Add the version to the published image",
        *checks,
    ]
    assert steps_that_run("v1.2.3", "false") == [
        "Check the published images of the release",
        sign_in,
        *checks,
    ]
    assert steps_that_run("", "") == [
        "Fail when a tag already exists (tags are never overwritten)",
        "Build the image",
        scan,
        sign_in,
        "Publish the immutable tags",
        *checks,
    ]
