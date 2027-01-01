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
# `native` does, so it may be skipped only on main.
# The merge queue skips them if the pull request's CI has tested the same code, and a
# push to main if the queue has just tested the same commit.
SKIPPABLE = ("browser", "runtime", "images", "terraform", "e2e")
SKIP = "${{ !cancelled() && needs.changes.outputs.code != 'false' }}"
SKIP_ON_MAIN = (
    "${{ !cancelled() && (github.event_name != 'push' || needs.changes.outputs.code != 'false') }}"
)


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


# The steps of `native` that a pull request with changes only in specs/ replaces with the short one.
COMPLETE = ("ci.py check", "ci.py test --only management-core", "verify_failure_gate.py")
SHORT = "ci.py check-specs"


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
        elif name == "native":
            assert (job["needs"], job["if"]) == ("changes", SKIP_ON_MAIN)
        else:
            assert not {"if", "needs"} & job.keys()
        assert "continue-on-error" not in job
        assert all("continue-on-error" not in step for step in job["steps"])
        conditional = [step["run"].split("scripts/")[-1] for step in job["steps"] if "if" in step]
        assert sorted(conditional) == (sorted((*COMPLETE, SHORT)) if name == "native" else [])
    if workflow == "ci.yml":
        assert set(config["jobs"]["project"]["needs"]) == {*required, "changes"}
        assert config["jobs"]["project"]["if"] == "always()"


def test_checks_that_read_specs_run_in_the_job_that_no_pull_request_skips():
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


def test_check_specs_runs_every_tooling_test_that_names_a_file_in_specs(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "code/tools/scripts"))
    import ci

    readers = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "code/tools/tests").rglob("*.py")
        for name in re.findall(r"specs/[\w./-]*\w", path.read_text(encoding="utf-8"))
        if (ROOT / name).exists()
    }
    assert set(ci.SPECS_TESTS) == readers


def holds(condition, event, code):
    """Evaluate a real condition as GitHub does. Without a value, an output is empty."""
    text = condition.removeprefix("${{").removesuffix("}}")
    for name, value in (
        ("github.event_name", repr(event)),
        ("needs.changes.outputs.code", repr(code)),
        ("!cancelled()", "True"),
        ("&&", "and"),
        ("||", "or"),
    ):
        text = text.replace(name, value)
    assert re.fullmatch(r"(?:True|and|or|[=!]=|[()\s]|'[a-z_]*')+", text), condition
    return eval(text.strip())


CASES = [
    (event, code)
    for event in ("pull_request", "merge_group", "push", "workflow_dispatch")
    for code in ("true", "false", "")
]


def test_native_checks_are_skipped_only_on_main_after_the_queue():
    native = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)[
        "jobs"
    ]["native"]
    condition = native.get("if", "True")
    assert [case for case in CASES if not holds(condition, *case)] == [("push", "false")]
    assert native["needs"] == "changes"
    # Without `!cancelled()`, GitHub skips the job if `changes` failed or was skipped.
    assert condition.startswith("${{ !cancelled() && (") and condition.endswith(") }}")


def test_native_runs_either_every_check_or_only_those_that_read_specs():
    native = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)[
        "jobs"
    ]["native"]
    conditions = {
        step["run"].split("scripts/")[-1]: step.get("if")
        for step in native["steps"]
        if "run" in step
    }
    for event, code in CASES:
        if not holds(native["if"], event, code):
            continue
        only_specs = (event, code) == ("pull_request", "false")
        expected = {command: not only_specs for command in COMPLETE} | {SHORT: only_specs}
        assert {
            command: holds(conditions[command] or "True", event, code) for command in expected
        } == expected, (event, code)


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
        ("push", "false", {**SKIPPED, "native": "skipped"}, True),
        # Skipped for any other reason
        *((event, "true", SKIPPED, False) for event in DECIDED_EVENTS),
        *((event, None, SKIPPED, False) for event in DECIDED_EVENTS),
        *(("pull_request", "true", {name: "skipped"}, False) for name in SKIPPABLE),
        *((event, None, {"changes": "skipped", **SKIPPED}, False) for event in OTHER_EVENTS),
        *((event, "false", SKIPPED, False) for event in OTHER_EVENTS),
        *(
            (event, code, {"native": "skipped"}, False)
            for event in DECIDED_EVENTS
            for code in ("true", None)
        ),
        *(
            (event, code, {"changes": "skipped", "native": "skipped"}, False)
            for event in OTHER_EVENTS
            for code in ("false", None)
        ),
        # The decision itself is missing
        *(
            (event, code, {**SKIPPED, **native, "changes": result}, False)
            for event in DECIDED_EVENTS
            for native in ({}, {"native": "skipped"})
            for code in ("false", None)
            for result in ("failure", "cancelled", "skipped", None)
        ),
        ("pull_request", None, {"changes": "failure"}, False),
        # Never failed, cancelled or missing, also when only specs/ changed. Skipped only above
        *(
            (event, "false", {**SKIPPED, name: result}, False)
            for event in DECIDED_EVENTS
            for name in ("native", "candidate-history")
            for result in ("skipped", "failure", "cancelled", None)
            if (event, name, result) != ("push", "native", "skipped")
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


def queue_cleanup():
    return yaml.load(
        (WORKFLOWS / "queue-cleanup.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )


BASE, NEW, OLD = "a" * 40, "b" * 40, "c" * 40
QUEUE_BRANCH = f"gh-readonly-queue/main/pr-6-{BASE}"
CI_ID = 11


def queue_run(number, **changes):
    """An old run of #6, unless changed. Its ID is its run number; None removes a field."""
    run = {
        "id": number,
        "run_number": number,
        "workflow_id": CI_ID,
        "event": "merge_group",
        "status": "in_progress",
        "head_branch": QUEUE_BRANCH,
        "head_sha": OLD,
        **changes,
    }
    return {name: value for name, value in run.items() if value is not None}


# Answers like GitHub and notes each request to stop a run.
FAKE_GH = """
gh() {
  case "$*" in
    "api repos/o/r/actions/workflows/ci.yml/runs?event=merge_group&per_page=100")
      cat "${LIST}" ;;
    "api --method POST repos/o/r/actions/runs/"*"/cancel")
      local run="${4%/cancel}"
      echo "${run##*/}" >>"${REQUESTS}"
      [[ " ${ENDED} ${REFUSED} " != *" ${run##*/} "* ]] ;;
    "api repos/o/r/actions/runs/"*" --jq .status")
      if [[ " ${ENDED} " == *" ${2##*/} "* ]]; then echo completed; else echo in_progress; fi ;;
    *) echo "unexpected: gh $*" >&2; return 2 ;;
  esac
}
"""

# On Windows, jq ends its lines with CR LF without this option. Elsewhere it refuses the option.
JQ_ON_WINDOWS = 'jq() { command jq --binary "$@"; }\n'


def run_queue_cleanup(tmp_path, runs, branch=QUEUE_BRANCH, workflow=CI_ID, ended="", refused=""):
    """Run the real step for the new run 100. Return its exit code, output and requests."""
    (step,) = queue_cleanup()["jobs"]["cleanup"]["steps"]
    bash = shutil.which("bash")
    if not bash or not shutil.which("jq"):
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("bash and jq are required in CI")
        pytest.skip("bash or jq is not installed")
    listed, requests, script = (tmp_path / name for name in ("list.json", "requests", "step.sh"))
    if runs is not None:
        listed.write_text(json.dumps({"workflow_runs": runs}), encoding="utf-8")
    requests.touch()
    fakes = FAKE_GH + (JQ_ON_WINDOWS if os.name == "nt" else "")
    script.write_text(fakes + step["run"], encoding="utf-8", newline="\n")
    run = subprocess.run(
        [bash, "-e", script.as_posix()],
        env={
            **os.environ,
            "GITHUB_REPOSITORY": "o/r",
            "BRANCH": branch,
            "SHA": NEW,
            "NUMBER": "100",
            "WORKFLOW": str(workflow),
            "LIST": listed.as_posix(),
            "REQUESTS": requests.as_posix(),
            "ENDED": ended,
            "REFUSED": refused,
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    return run.returncode, run.stdout, [int(line) for line in requests.read_text().split()]


@pytest.mark.parametrize(
    ("new_run", "stopped", "code"),
    [
        ({}, [99, 98, 97], 0),
        ({"branch": "gh-readonly-queue/main/pr-6-"}, [], 1),
        ({"branch": f"gh-readonly-queue/release/pr-6-{BASE}"}, [], 1),
        # Another workflow with the same name counts its own runs
        ({"workflow": 12}, [], 0),
    ],
)
def test_queue_cleanup_stops_only_older_runs_of_the_same_pull_request(
    tmp_path, new_run, stopped, code
):
    present = [
        queue_run(101),
        queue_run(100, head_sha=NEW),
        queue_run(96, head_sha=NEW),
        queue_run(95, head_branch=f"gh-readonly-queue/main/pr-60-{BASE}"),
        queue_run(94, head_branch=f"gh-readonly-queue/main/pr-16-{BASE}"),
        queue_run(93, head_branch="main", event="push"),
        queue_run(92, head_branch="copilot/pr-6", event="pull_request"),
        queue_run(91, event="workflow_dispatch"),
        queue_run(90, event="push"),
        queue_run(89, status="completed"),
        queue_run(88, head_branch=f"{QUEUE_BRANCH}-x"),
        queue_run(87, head_branch=f"x/{QUEUE_BRANCH}"),
        queue_run(86, workflow_id=13),
        *(
            queue_run(number, **{field: None})
            for number, field in enumerate(
                ("head_branch", "head_sha", "run_number", "status", "event", "workflow_id"), 80
            )
        ),
    ]
    old = [
        queue_run(99),
        queue_run(98, status="queued"),
        queue_run(97, head_branch=f"gh-readonly-queue/main/pr-6-{OLD}"),
    ]
    result, _, requests = run_queue_cleanup(tmp_path, [*present, *old], **new_run)
    assert (result, requests) == (code, stopped)


@pytest.mark.parametrize(
    ("runs", "answers", "requests", "code"),
    [
        ([queue_run(99), queue_run(98)], {"ended": "99"}, [99, 98], 0),
        ([queue_run(99), queue_run(98)], {"refused": "99"}, [99, 98], 1),
        # The list can't be read
        (None, {}, [], 1),
    ],
)
def test_queue_cleanup_shows_errors_and_goes_on(tmp_path, runs, answers, requests, code):
    result, output, sent = run_queue_cleanup(tmp_path, runs, **answers)
    assert (result, sent) == (code, requests)
    assert ("::error::" in output) == bool(code)


def test_queue_cleanup_has_the_only_right_to_stop_runs_and_blocks_no_merge():
    config = queue_cleanup()
    assert config["on"] == {
        "workflow_run": {
            "workflows": ["Foundation CI"],
            "types": ["requested"],
            "branches": ["gh-readonly-queue/main/**"],
        }
    }
    assert config["permissions"] == {}
    (job,) = config["jobs"].values()
    assert job["if"] == "github.event.workflow_run.event == 'merge_group'"
    assert job["permissions"] == {"actions": "write"}
    (step,) = job["steps"]
    assert "uses" not in step and "${{" not in step["run"]
    assert step["env"] == {
        "GH_TOKEN": "${{ github.token }}",
        "BRANCH": "${{ github.event.workflow_run.head_branch }}",
        "SHA": "${{ github.event.workflow_run.head_sha }}",
        "NUMBER": "${{ github.event.workflow_run.run_number }}",
        "WORKFLOW": "${{ github.event.workflow_run.workflow_id }}",
    }

    rules = json.loads((ROOT / "tooling/repo/rulesets/main.json").read_text())["rules"]
    (checks,) = (r["parameters"] for r in rules if r["type"] == "required_status_checks")
    assert job["name"] not in {check["context"] for check in checks["required_status_checks"]}

    ci = yaml.load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert ci["name"] == "Foundation CI"
    assert all(
        ci_job.get("permissions", {}).get("actions") != "write" for ci_job in ci["jobs"].values()
    )


def test_ruleset_and_guide_keep_the_long_waiting_time_of_the_queue():
    """With only 60 minutes, the queue removes passing pull requests on a busy day."""
    rules = json.loads((ROOT / "tooling/repo/rulesets/main.json").read_text())["rules"]
    (queue,) = (rule["parameters"] for rule in rules if rule["type"] == "merge_queue")
    guide = " ".join((ROOT / "docs/setup.md").read_text(encoding="utf-8").split())
    assert queue["check_response_timeout_minutes"] == 180
    assert "The queue waits up to 180 minutes" in guide
