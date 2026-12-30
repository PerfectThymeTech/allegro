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


VERSION = "v1.2.3"
OTHER = "sha256:" + "c" * 64
PUBLISHED = {("runtime", TAG): DIGEST, ("management", TAG): OTHER}


def registry_with(tags):
    """A registry with both images: a digest per tag, or the status or error it answers with."""

    def respond(request):
        assert request.method == "GET", "the checks only read"
        if request.url.path == "/token":
            return httpx.Response(200, json={"token": "synthetic-token"})
        _, _, _, _, image, _, tag = request.url.path.split("/")
        answer = tags.get((image, tag), 404)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return httpx.Response(answer)
        return httpx.Response(200, headers={"Docker-Content-Digest": answer})

    return httpx.Client(transport=httpx.MockTransport(respond))


def release_check(module, tags, monkeypatch, tmp_path):
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    arguments = ["--operation", "release-check", "--image", IMAGE, "--tag", VERSION]
    code = module.main([*arguments, "--source", TAG], client=registry_with(tags))
    return code, output.read_text(encoding="utf-8") if output.exists() else ""


@pytest.mark.parametrize(
    "versions,missing",
    [
        ({}, "true"),
        ({("management", VERSION): OTHER}, "true"),
        ({("runtime", VERSION): DIGEST}, "false"),
        ({("runtime", VERSION): DIGEST, ("management", VERSION): OTHER}, "false"),
    ],
)
def test_a_release_check_says_whether_the_image_needs_the_version(
    module, monkeypatch, tmp_path, versions, missing
):
    code, output = release_check(module, PUBLISHED | versions, monkeypatch, tmp_path)
    assert (code, output) == (0, f"digest={DIGEST}\nmissing={missing}\n")


@pytest.mark.parametrize(
    "tags,reason",
    [
        ({("runtime", VERSION): OTHER}, "published_image_tag_exists"),
        ({("management", VERSION): DIGEST}, "published_image_tag_exists"),
        *(
            ({(image, tag): answer}, "published_image_lookup_failed")
            for image in ("runtime", "management")
            for tag in (TAG, VERSION)
            for answer in (401, 403, 500, httpx.ConnectError("unreachable"), "sha256:short")
        ),
    ],
)
def test_a_release_check_stops_on_another_digest_or_an_unclear_answer(
    module, monkeypatch, tmp_path, capsys, tags, reason
):
    assert release_check(module, PUBLISHED | tags, monkeypatch, tmp_path) == (2, "")
    assert f'"reason": "{reason}"' in capsys.readouterr().out


@pytest.mark.parametrize(
    "missing,names",
    [
        (["runtime"], "runtime"),
        (["management"], "management"),
        (["runtime", "management"], "runtime and management"),
    ],
)
def test_a_release_check_says_to_publish_the_commit_first(
    module, monkeypatch, tmp_path, capsys, missing, names
):
    tags = {key: value for key, value in PUBLISHED.items() if key[0] not in missing}
    assert release_check(module, tags, monkeypatch, tmp_path) == (2, "")
    output = capsys.readouterr().out
    assert '"reason": "published_image_commit_missing"' in output
    assert (
        f"::error::This commit has no published image yet for {names}: "
        "publish the commit from main first, then run the release again.\n"
    ) in output


@pytest.mark.parametrize("tag,source", [(TAG, TAG), (VERSION, VERSION), (VERSION, "latest")])
def test_a_release_check_accepts_only_a_version_and_a_commit(module, tag, source):
    with pytest.raises(ValueError, match="published_image_reference_invalid"):
        module.release_check(registry_with(PUBLISHED), IMAGE, tag, source)


@pytest.mark.parametrize(
    "arguments", [["release-check"], ["tag-free", "--source", TAG]], ids=["missing", "unused"]
)
def test_the_source_is_required_for_a_release_and_rejected_where_it_has_no_use(module, arguments):
    with pytest.raises(SystemExit):
        module.main(["--image", IMAGE, "--tag", VERSION, "--operation", *arguments])


def test_the_digest_report_compares_with_the_source(module):
    equal = registry_with(PUBLISHED | {("runtime", VERSION): DIGEST})
    assert module.digest(equal, IMAGE, VERSION, TAG)["digest"] == DIGEST
    different = registry_with(PUBLISHED | {("runtime", VERSION): OTHER})
    assert module.digest(different, IMAGE, VERSION)["digest"] == OTHER
    with pytest.raises(ValueError, match="published_image_digest_mismatch"):
        module.digest(different, IMAGE, VERSION, TAG)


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


def test_a_release_scans_the_published_image_before_it_adds_the_version():
    _, job = images_job()
    steps = {step["name"]: step for step in job["steps"]}
    names = list(steps)
    scan = "Scan the image for secrets and HIGH or CRITICAL vulnerabilities"
    get = "Get the published image"
    add = "Add the version to the published image"
    assert names.index(get) < names.index(scan) < names.index(add)
    # The one scan step checks the local name that the build and the pull both give the image.
    local = '"$IMAGE:sha-${GITHUB_SHA}"'
    assert steps[scan]["run"].rstrip().endswith(local)
    assert f"docker build --tag {local}" in steps["Build the image"]["run"]
    assert 'docker pull "$IMAGE@$DIGEST"' in steps[get]["run"]
    assert f'docker tag "$IMAGE@$DIGEST" {local}' in steps[get]["run"]
    assert "docker buildx imagetools create --prefer-index=false" in steps[add]["run"]
    assert steps[add]["run"].rstrip().endswith('--tag "$IMAGE:$VERSION" "$IMAGE@$DIGEST"')
    for name in ("Check the published images of the release", get, add):
        assert "${{" not in steps[name]["run"]
    outputs = "${{ steps.release.outputs.digest }}", "${{ steps.tags.outputs.version }}"
    assert steps[get]["env"] == {"DIGEST": outputs[0]}
    assert steps[add]["env"] == {"DIGEST": outputs[0], "VERSION": outputs[1]}
    check = steps["Check the published images of the release"]
    assert check["id"] == "release"
    assert check["env"] == {"VERSION": outputs[1], "GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
    assert '--tag "$VERSION" --source "sha-${GITHUB_SHA}"' in check["run"]
    assert '--source "sha-${GITHUB_SHA}"' in steps["Report the digests"]["run"]


def test_runs_wait_only_for_a_run_of_the_same_commit():
    workflow, job = images_job()
    assert workflow["concurrency"] == {
        "group": "images-${{ github.sha }}",
        "cancel-in-progress": "false",
    }
    assert "concurrency" not in job
