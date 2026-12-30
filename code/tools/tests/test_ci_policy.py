"""Protects today's CI: required jobs, pinned actions and no skipped steps."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"
# These don't read specs/, so a pull request that changes only specs/ may skip them.
# The merge queue skips them if the pull request's CI has tested the same code, and a
# push to main if the queue has just tested the same commit.
SKIPPABLE = ("browser", "runtime", "images", "terraform", "e2e")
SKIP = "${{ !cancelled() && needs.changes.outputs.code != 'false' }}"


def test_foundation_retains_independent_gates_and_full_ubuntu_work():
    ci = yaml.load((WORKFLOWS / "ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert ci["permissions"] == {"contents": "read"}
    assert {"pull_request", "merge_group", "push"} <= ci["on"].keys()
    jobs = ci["jobs"]
    assert {jobs[k]["name"] for k in ("project", "harness", "dependency-review")} == {
        "Project checks",
        "Harness checks",
        "Dependency review",
    }
    assert not {"harness", "dependency-review", "delivery"}.intersection(jobs["project"]["needs"])
    sdd = yaml.load((WORKFLOWS / "sdd-gates.yml").read_text(), Loader=yaml.BaseLoader)
    assert "SDD gates" in {job.get("name") for job in sdd["jobs"].values()}
    for name, suite in (
        ("native", "management-core"),
        ("browser", "management-browser"),
        ("runtime", "backend"),
    ):
        job = str(jobs[name])
        assert "ubuntu-24.04" in job
        assert job.count("ci.py test") == job.count(f"ci.py test --only {suite}") == 1
        assert "upload-artifact" not in job and "ci.py diagnostics" not in job
    for job in jobs.values():
        for step in job["steps"]:
            if "uses" in step:
                assert re.search("@[0-9a-f]{40}$", step["uses"])


@pytest.mark.parametrize(
    ("workflow", "required"),
    [
        (
            "ci.yml",
            {"native", *SKIPPABLE, "candidate-history"},
        ),
        ("windows-validation.yml", {"windows"}),
    ],
)
def test_draft_predictions_cannot_route_or_skip_validation(workflow, required):
    config = yaml.load((WORKFLOWS / workflow).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert not re.search(
        r"shadow|selection|github\.event\.pull_request\.draft",
        str(config),
        re.IGNORECASE,
    )
    for event in config["on"].values():
        if isinstance(event, dict):
            assert not {"paths", "paths-ignore"}.intersection(event)
    for name in required:
        job = config["jobs"][name]
        if workflow == "ci.yml" and name in SKIPPABLE:
            assert (job["needs"], job["if"]) == ("changes", SKIP)
        else:
            assert not {"if", "needs"} & job.keys()
        assert "continue-on-error" not in job
        assert all("if" not in step and "continue-on-error" not in step for step in job["steps"])
    if workflow == "ci.yml":
        assert set(config["jobs"]["project"]["needs"]) == {*required, "changes"}
        assert config["jobs"]["project"]["if"] == "always()"


def test_checks_that_read_specs_run_in_a_job_that_is_never_skipped():
    jobs = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)[
        "jobs"
    ]
    for command in ("ci.py check", "verify_docs.py", "tests/contract/test_record_schema.py"):
        users = [
            name
            for name, job in jobs.items()
            if any(command in step.get("run", "") for step in job["steps"])
        ]
        assert users == ["native"]


def test_proof_for_the_merge_queue_comes_last_and_only_after_a_full_run():
    """A weaker condition would let the merge queue count untested code as tested."""
    jobs = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)[
        "jobs"
    ]
    collect, *proof = jobs["project"]["steps"]
    assert "if" not in collect and "continue-on-error" not in collect
    assert [step["if"] for step in proof] == [
        "github.event_name == 'pull_request' && needs.changes.outputs.code == 'true'"
    ] * 2
    assert proof[1]["with"]["name"] == "tested-${{ needs.changes.outputs.key }}"
    assert jobs["changes"]["permissions"]["actions"] == "read"


SKIPPED = dict.fromkeys(SKIPPABLE, "skipped")
DECIDED_EVENTS = ("pull_request", "merge_group", "push")
OTHER_EVENTS = ("workflow_dispatch",)


@pytest.mark.parametrize(
    ("event", "code", "results", "passes"),
    [
        *((event, "true", {}, True) for event in DECIDED_EVENTS),
        *((event, "false", SKIPPED, True) for event in DECIDED_EVENTS),
        *((event, "false", {}, True) for event in DECIDED_EVENTS),
        *((event, None, {"changes": "skipped"}, True) for event in OTHER_EVENTS),
        # Skipped for any other reason
        *((event, "true", SKIPPED, False) for event in DECIDED_EVENTS),
        *((event, None, SKIPPED, False) for event in DECIDED_EVENTS),
        *(("pull_request", "true", {name: "skipped"}, False) for name in SKIPPABLE),
        *((event, None, {"changes": "skipped", **SKIPPED}, False) for event in OTHER_EVENTS),
        *((event, "false", SKIPPED, False) for event in OTHER_EVENTS),
        # The decision itself is missing
        *(
            (event, code, {**SKIPPED, "changes": result}, False)
            for event in DECIDED_EVENTS
            for code in ("false", None)
            for result in ("failure", "cancelled", "skipped", None)
        ),
        ("pull_request", None, {"changes": "failure"}, False),
        # Never skipped, failed, cancelled or missing, also when only specs/ changed
        *(
            (event, "false", {**SKIPPED, name: result}, False)
            for event in DECIDED_EVENTS
            for name in ("native", "candidate-history")
            for result in ("skipped", "failure", "cancelled", None)
        ),
        *(
            ("pull_request", "false", {**SKIPPED, name: result}, False)
            for name in SKIPPABLE
            for result in ("failure", "cancelled", None)
        ),
        *(
            ("merge_group", "true", {name: result}, False)
            for name in ("native", *SKIPPABLE, "candidate-history")
            for result in ("skipped", "failure", "cancelled", None)
        ),
    ],
)
def test_project_checks_accepts_only_allowed_skips(tmp_path, event, code, results, passes):
    """Run the real step. A result of None means that the job is missing."""
    bash = shutil.which("bash")
    if not bash or not shutil.which("jq"):
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("bash and jq are required in CI")
        pytest.skip("bash or jq is not installed")
    config = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    project = config["jobs"]["project"]
    step = project["steps"][0]
    assert step["env"] == {"EVENT": "${{ github.event_name }}", "JOBS": "${{ toJSON(needs) }}"}
    results = {**dict.fromkeys(project["needs"], "success"), **results}
    jobs = {name: {"result": result, "outputs": {}} for name, result in results.items() if result}
    if code and "changes" in jobs:
        jobs["changes"]["outputs"]["code"] = code
    script = tmp_path / "step.sh"
    script.write_text(step["run"], encoding="utf-8", newline="\n")
    run = subprocess.run(
        [bash, "-e", script.as_posix()],
        env={**os.environ, "EVENT": event, "JOBS": json.dumps(jobs)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert (run.returncode, "::error::" in run.stdout) == ((0, False) if passes else (1, True))


@pytest.mark.parametrize(
    "ref,version",
    [
        ("refs/heads/main", ""),
        ("refs/tags/v1.2.3", "v1.2.3"),
        ("refs/tags/v1.2", ""),
        ("refs/tags/v1.2.3-rc.1", ""),
        ("refs/heads/v1.2.3", ""),
    ],
)
def test_images_step_recognizes_only_a_version_tag_as_a_release(tmp_path, ref, version):
    """Run the real step: without its version output, a release would build like any other run."""
    bash = shutil.which("bash")
    if not bash:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("bash is required in CI")
        pytest.skip("bash is not installed")
    config = yaml.load(
        (WORKFLOWS / "images.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    [step] = [step for step in config["jobs"]["publish"]["steps"] if step.get("id") == "tags"]
    script, output, commit = tmp_path / "step.sh", tmp_path / "output", "a" * 40
    script.write_text(step["run"], encoding="utf-8", newline="\n")
    subprocess.run(
        [bash, "-e", script.as_posix()],
        env={
            **os.environ,
            "GITHUB_REF": ref,
            "GITHUB_SHA": commit,
            "GITHUB_OUTPUT": output.as_posix(),
        },
        timeout=30,
        check=True,
    )
    tags = f"sha-{commit} {version}".rstrip()
    assert output.read_text(encoding="utf-8") == f"tags={tags}\nversion={version}\n"
