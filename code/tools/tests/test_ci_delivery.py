"""Offline replay of Foundation run and per-attempt job responses."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures/ci_delivery"


def response(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def delivery(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    import ci_delivery

    return ci_delivery


def replay(delivery, number, **options):
    raw = next(r for r in response("runs")["workflow_runs"] if r["id"] == number)
    pages = response("jobs_by_attempt")
    jobs = {i: pages[f"{number}/{i}"]["jobs"] for i in range(1, raw["run_attempt"] + 1)}
    commit = options.get("tested", raw["head_sha"])
    blob = response("workflow_by_commit").get(commit, {}).get("sha")
    return delivery.normalize_run(
        raw,
        options.pop("jobs", jobs),
        repository="example/fixture",
        workflow_sha=blob,
        inventories={
            ("a" * 40, "merge_group"): False,
            ("a" * 40, "push"): False,
            ("b" * 40, "pull_request"): True,
        },
        **options,
    )


def test_queue_execution_and_step_failure_are_distinct(delivery):
    run = replay(delivery, 101, earlier=[response("run_details")["101/attempts/1"]])
    assert (run.repository, run.workflow_id, run.id) == ("example/fixture", 10, 101)
    assert (run.event_class, run.tested, run.workflow_sha) == ("queue", "2" * 40, "a" * 40)
    assert run.created_at == "2026-12-15T22:38:30Z"
    assert run.retries == 1 and run.conclusion == "failure"
    first, retry = run.attempts[1], run.attempts[2]
    assert first.conclusion == "failure" and retry.number == 2
    assert retry.conclusion == "failure" and len(retry.jobs) == 2
    job = first.jobs[1011]
    assert (job.name, job.os, job.conclusion) == ("native", "ubuntu-24.04", "failure")
    assert first.jobs[1012].os == "windows-2022"
    assert (job.queue_s, job.execution_s) == (1347, 1036)
    assert [(p.id, p.elapsed_ms, p.outcome) for p in job.steps] == [
        ("prepare", 60000, "success"),
        ("test", 900000, "success"),
        ("audit", 20000, "failure"),
    ]
    assert retry.jobs[1021].conclusion == "success"
    assert job.observation_reason == "unavailable" and job.cache == "unknown"


def test_carried_and_duplicate_executions_count_once(delivery):
    pages = response("jobs_by_attempt")
    first, retry = pages["101/1"]["jobs"], pages["101/2"]["jobs"]
    run = replay(delivery, 101, jobs={2: [*retry, first[1]], 1: [*first, first[1]]})
    assert len(run.attempts[1].jobs) == 8
    assert set(run.attempts[2].jobs) == {1021, 1022}
    assert run.attempts[1].conclusion is None
    assert run.attempts[1].reason == "unavailable"


def test_conflicting_or_foreign_execution_is_not_evidence(delivery):
    jobs = response("jobs_by_attempt")["102/1"]["jobs"]
    jobs.append(dict(jobs[0], conclusion="failure"))
    jobs[1]["run_id"] = 999
    jobs[2]["run_attempt"] = True
    run = replay(delivery, 102, jobs={1: jobs})
    attempt = run.attempts[1]
    assert attempt.reason == "invalid"
    assert not {2011, 2012, 2013}.intersection(attempt.jobs)
    assert "images" in attempt.missing
    assert run.conclusion == "success"


def test_inventory_comes_from_workflow_revision_not_observed_job_count(delivery):
    main = replay(delivery, 102)
    assert (main.event_class, main.tested) == ("main", "1" * 40)
    assert not main.attempts[1].missing and "history" not in main.required
    draft = replay(delivery, 103, tested="4" * 40)
    assert draft.pr == 7 and draft.head == "3" * 40 and draft.base == "1" * 40
    assert draft.tested != draft.head and draft.workflow_sha == "b" * 40
    assert "history" in draft.required and not draft.attempts[1].missing
    history = draft.attempts[1].jobs[3018]
    assert (history.name, history.execution_s, history.conclusion) == ("history", 15, "success")
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    jobs = [j for j in jobs if j["id"] != 3018]
    jobs.append(dict(jobs[0], id=888))
    partial = replay(delivery, 103, tested="4" * 40, jobs={1: jobs})
    assert partial.attempts[1].missing == {"history": "not-started"}
    assert partial.attempts[1].reason == "invalid"


def test_source_head_does_not_prove_tested_commit_or_draft_state(delivery):
    draft, ready = (replay(delivery, n) for n in (103, 104))
    assert draft.head == ready.head and draft.id != ready.id
    assert draft.tested is draft.draft is draft.action is None
    assert draft.candidate_reason == "unavailable"
    assert draft.required is None and draft.workflow_sha is None


def test_zero_job_cancellation_retains_run_without_inventing_clocks(delivery):
    run = replay(delivery, 105)
    assert (run.id, run.conclusion, run.created_at) == (105, "cancelled", "2026-12-16T13:00:00Z")
    assert run.attempts[1].jobs == {} and run.attempts[1].reason == "not-started"
    assert run.attempts[1].updated_at == "2026-12-16T13:00:04Z"
    assert run.attempts[1].started_at is None
    assert run.tested is None and run.candidate_reason == "not-started"
    assert replay(delivery, 105, jobs={}).attempts[1].reason == "unavailable"


def test_interrupted_jobs_keep_known_clocks_and_distinguish_never_started(delivery):
    jobs = response("jobs_by_attempt")["102/1"]["jobs"]
    jobs[0].update(conclusion="cancelled", completed_at=None)
    jobs[1].update(conclusion="cancelled", started_at=None)
    jobs[2].update(conclusion="timed_out")
    attempt = replay(delivery, 102, jobs={1: jobs}).attempts[1]
    interrupted, queued = attempt.jobs[2011], attempt.jobs[2012]
    assert interrupted.queue_s == 8 and interrupted.execution_s is None
    assert interrupted.reason == interrupted.observation_reason == "interrupted"
    assert queued.started_at is queued.execution_s is queued.queue_s is None
    assert queued.reason == "not-started" and queued.created_at == "2026-12-16T10:00:02Z"
    assert attempt.jobs[2013].conclusion == "timed_out"


def test_bad_clocks_and_unknown_steps_are_not_reported_as_zero_or_raw_text(delivery):
    jobs = response("jobs_by_attempt")["101/1"]["jobs"]
    jobs[1]["started_at"] = "2026-12-15T22:38:35Z"
    jobs[2]["completed_at"] = "invalid-clock"
    jobs[0]["steps"][1]["completed_at"] = "2026-12-15T22:30:00Z"
    jobs[0]["steps"][0]["name"] = jobs[3]["name"] = "private input"
    run = replay(delivery, 101, jobs={1: jobs})
    normalized = run.attempts[1].jobs
    assert normalized[1012].queue_s is None and normalized[1012].reason == "invalid"
    assert normalized[1013].execution_s is None and normalized[1013].reason == "invalid"
    unknown, backwards, _ = normalized[1011].steps
    assert unknown.id == "unknown" and unknown.elapsed_ms == 60000
    assert backwards.elapsed_ms is None and backwards.reason == "invalid"
    assert normalized[1014].name == "unknown" and "private input" not in repr(run)


def test_manual_run_is_not_a_main_or_known_workflow_cohort(delivery):
    raw = dict(response("runs")["workflow_runs"][3], event="workflow_dispatch")
    run = delivery.normalize_run(raw, {}, repository="example/fixture", workflow_sha="c" * 40)
    assert run.event_class == "manual" and run.required is None and run.tested is None


def test_expensive_foundation_steps_have_stable_names(delivery):
    import yaml

    workflow = Path(__file__).resolve().parents[3] / ".github/workflows/ci.yml"
    jobs = yaml.load(workflow.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["jobs"]
    for key, expected in {
        "native": {"prepare", "check", "frontend", "test", "probe", "docs", "audit"},
        "images": {"prepare", "frontend", "images", "image-audit"},
        "terraform": {"prepare", "environment", "structure", "terraform", "pester"},
        "e2e": {"prepare", "journey"},
    }.items():
        assert expected <= {delivery.STEPS.get(s.get("name")) for s in jobs[key]["steps"]}


def test_wrong_attempt_and_run_identities_are_rejected(delivery):
    first = response("run_details")["101/attempts/1"]
    with pytest.raises(ValueError, match="identity"):
        replay(delivery, 101, earlier=[first, dict(first, conclusion="success")])
    with pytest.raises(ValueError, match="identity"):
        replay(delivery, 101, earlier=[dict(first, id=9)])
    with pytest.raises(ValueError, match="identity"):
        raw = dict(response("runs")["workflow_runs"][3], run_attempt=False)
        delivery.normalize_run(raw, {}, repository="example/fixture")
