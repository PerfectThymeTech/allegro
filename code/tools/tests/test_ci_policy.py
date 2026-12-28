"""Protects today's CI: required jobs, pinned actions and no skipped steps."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"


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
            {"native", "browser", "runtime", "images", "terraform", "e2e", "candidate-history"},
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
        assert "if" not in job and "continue-on-error" not in job
        assert all("if" not in step and "continue-on-error" not in step for step in job["steps"])
    if workflow == "ci.yml":
        assert set(config["jobs"]["project"]["needs"]) == required
        assert config["jobs"]["project"]["if"] == "always()"
