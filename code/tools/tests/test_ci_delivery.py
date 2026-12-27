"""Offline replay of Foundation run and per-attempt job responses."""

import io
import json
import re
import zipfile
from copy import deepcopy
from datetime import UTC, datetime, timedelta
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
        "native": {"prepare", "check", "frontend", "test", "probe"},
        "browser": {"prepare", "frontend", "test"},
        "runtime": {"prepare", "frontend", "test", "docs", "audit"},
        "images": {"prepare", "frontend", "images", "image-audit"},
        "terraform": {"prepare", "environment", "structure", "terraform", "pester"},
        "e2e": {"uv", "journey"},
    }.items():
        assert expected <= {delivery.STEPS.get(s.get("name")) for s in jobs[key]["steps"]}
    historical = delivery._steps(
        [{"name": "Prepare locked environments"}, jobs["e2e"]["steps"][-1]], None, None
    )
    assert [step.id for step in historical] == ["prepare", "journey"]


def test_wrong_attempt_and_run_identities_are_rejected(delivery):
    first = response("run_details")["101/attempts/1"]
    with pytest.raises(ValueError, match="identity"):
        replay(delivery, 101, earlier=[first, dict(first, conclusion="success")])
    with pytest.raises(ValueError, match="identity"):
        replay(delivery, 101, earlier=[dict(first, id=9)])
    with pytest.raises(ValueError, match="identity"):
        raw = dict(response("runs")["workflow_runs"][3], run_attempt=False)
        delivery.normalize_run(raw, {}, repository="example/fixture")


START = "2026-12-14T00:00:00Z"
END = "2026-12-21T00:00:00Z"
REPO = "example/fixture"
ALLEGRO = "PerfectThymeTech/allegro"
ORIGINAL = "423992ae6682b2de818150d275a6af6ccdc5c008"  # pragma: allowlist secret
UBUNTU = "4b9283f992c5c9a22341caa178baa29e2d121999"  # pragma: allowlist secret
COMBINED = "bed6734a18a7bef2281171e86785a7e43624e5dc"  # pragma: allowlist secret
STREAMLINED = "5fdb8b29beb50e1af665cf7040ab758f40906b0b"  # pragma: allowlist secret
WINDOWS = "ef7c7901767b19fbc8a00a702b245f3cffd2d2b7"  # pragma: allowlist secret
CORE = ("native:ubuntu-24.04", "images", "terraform", "e2e")
NATIVE_WINDOWS = "native:windows-2022"
HISTORY = "candidate-history"
RECEIPT_SLOTS = {
    ORIGINAL: CORE + (NATIVE_WINDOWS,),
    "b" * 40: CORE + (NATIVE_WINDOWS, HISTORY),  # Synthetic landing order only.
    UBUNTU: CORE,
    COMBINED: CORE + (HISTORY,),
}
OCCURRENCES = (
    ("pull_request", "opened", True),
    ("pull_request", "synchronize", False),
    ("merge_group", "checks_requested", None),
    ("push", "push", None),
    ("workflow_dispatch", "workflow_dispatch", None),
)


def receipt_fixture(blob, occurrence, run=100):
    event, action, draft = occurrence
    head = "1" * 40
    tested = "2" * 40 if event in ("pull_request", "workflow_dispatch") else head
    candidate = dict(
        workflow=398048547,
        blob=blob,
        event=event,
        action=action,
        draft=draft,
        run=run,
        attempt=2,
        head=head,
        tested=tested,
    )
    results = dict.fromkeys(RECEIPT_SLOTS[blob], "success")
    receipts = []
    for leg in results:
        # Validated dispatch checks out the head except for #235's resolved test merge.
        checkout = head if event == "workflow_dispatch" and leg != HISTORY else tested
        receipts.append(
            dict(candidate, leg=leg, checkout=checkout, scope="full", terminal="success")
        )
    return candidate, results, receipts


def receipt_mutations(receipt):
    """One deliberate difference per case; retain candidate SHA for substitution cases."""
    yield "checkout", "3" * 40
    yield "head", "4" * 40
    yield "tested", "5" * 40
    yield "workflow", 457635107
    yield "blob", "6" * 40
    yield "run", receipt["run"] - 1
    yield "attempt", 1
    yield "event", "schedule"
    yield "action", "reopened"
    yield "draft", not receipt["draft"]
    for scope in ("draft-only", "shadow", "partial", "profile", "notice"):
        yield "scope", scope
    for terminal in ("skipped", "failure", "timed_out", "cancelled", None):
        yield "terminal", terminal
    if receipt["leg"] == HISTORY:
        yield "leg", "repository-history"
        yield "leg", NATIVE_WINDOWS
    if receipt["leg"] == NATIVE_WINDOWS:
        yield "leg", HISTORY


def receipt_faults(receipts, index):
    row = receipts[index]
    if index == 0:
        yield "empty", []
    yield "missing", receipts[:index] + receipts[index + 1 :]
    yield "duplicate", [*receipts, row.copy()]
    for field, value in receipt_mutations(row):
        changed = receipts.copy()
        changed[index] = row | {field: value}
        yield field, changed


@pytest.mark.parametrize("blob", RECEIPT_SLOTS)
@pytest.mark.parametrize("occurrence", OCCURRENCES)
def test_receipt_fixture_membership_and_single_faults(blob, occurrence):
    candidate, results, receipts = receipt_fixture(blob, occurrence)
    assert set(results) == {row["leg"] for row in receipts}
    assert set(CORE) <= results.keys()
    assert (NATIVE_WINDOWS in results) == (blob not in (UBUNTU, COMBINED))
    assert (HISTORY in results) == (blob not in (ORIGINAL, UBUNTU))
    assert len(receipts) == len(results)
    assert all(result == "success" for result in results.values())
    assert results.keys() == {r["leg"] for r in receipts if r["terminal"] == "success"}
    for i, row in enumerate(receipts):
        leg = row["leg"]
        assert all(row[key] == value for key, value in candidate.items())
        for field, changed in receipt_faults(receipts, i):
            legs = [r["leg"] for r in changed]
            if field == "empty":
                assert not legs and results
                continue
            if field == "missing":
                assert results.keys() - set(legs) == {leg}
                continue
            if field == "duplicate":
                assert legs.count(leg) == 2 and changed[:-1] == receipts
                continue
            assert len(changed) == len(results)
            assert [j for j, r in enumerate(changed) if r != receipts[j]] == [i]
            assert {key for key in row if row[key] != changed[i][key]} == {field}
            if field == "leg":
                assert results.keys() - set(legs) == {leg}
            if field in ("workflow", "leg", "scope"):
                assert changed[i]["checkout"] == row["checkout"]


def valid_candidate(candidate):
    if not isinstance(candidate, dict) or candidate.keys() != {
        "workflow",
        "blob",
        "event",
        "action",
        "draft",
        "run",
        "attempt",
        "head",
        "tested",
    }:
        return False
    if not (
        type(candidate["workflow"]) is int
        and candidate["workflow"] == 398048547
        and all(type(candidate[k]) is int and candidate[k] > 0 for k in ("run", "attempt"))
        and all(
            isinstance(candidate[k], str) and re.fullmatch("[a-f0-9]{40}", candidate[k])
            for k in ("head", "tested", "blob")
        )
        and candidate["blob"] in RECEIPT_SLOTS
    ):
        return False
    event, action, draft = candidate["event"], candidate["action"], candidate["draft"]
    same_sha = candidate["head"] == candidate["tested"]
    if event == "pull_request":
        return (
            not same_sha
            and type(draft) is bool
            and (
                action in ("opened", "synchronize", "reopened")
                or (action == "ready_for_review" and not draft)
            )
        )
    return (
        draft is None
        and (event, action)
        in (
            ("merge_group", "checks_requested"),
            ("push", "push"),
            ("workflow_dispatch", "workflow_dispatch"),
        )
        and same_sha == (event != "workflow_dispatch")
    )


def receipt_failure(candidate, results, receipts):
    """Check synthetic receipts. Return only a known slot and reason, never raw input."""
    if not valid_candidate(candidate):
        return "candidate", "identity"
    required = RECEIPT_SLOTS[candidate["blob"]]
    if (
        not isinstance(results, dict)
        or not isinstance(receipts, list)
        or any(not isinstance(row, dict) or not isinstance(row.get("leg"), str) for row in receipts)
    ):
        return "candidate", "malformed"
    for leg in required:
        if results.get(leg) != "success":
            return leg, "result"
        if not any(row["leg"] == leg for row in receipts):
            return leg, "missing"
    if len(results) != len(required) or any(row["leg"] not in required for row in receipts):
        return "candidate", "membership"
    for leg in required:
        matches = [row for row in receipts if row["leg"] == leg]
        if len(matches) != 1:
            return leg, "duplicate"
        row = matches[0]
        if row.keys() != candidate.keys() | {"leg", "checkout", "scope", "terminal"}:
            return leg, "malformed"
        for key, value in candidate.items():
            if type(row[key]) is not type(value) or row[key] != value:
                return leg, key
        dispatch_head = candidate["event"] == "workflow_dispatch" and leg != HISTORY
        if row["checkout"] != candidate["head" if dispatch_head else "tested"]:
            return leg, "checkout"
        if row["scope"] != "full":
            return leg, "scope"
        if row["terminal"] != "success":
            return leg, "terminal"
    return None


@pytest.mark.parametrize("blob", RECEIPT_SLOTS)
@pytest.mark.parametrize("occurrence", OCCURRENCES)
def test_only_complete_current_named_receipts_pass(blob, occurrence):
    candidate, results, receipts = receipt_fixture(blob, occurrence)
    assert receipt_failure(candidate, results, receipts) is None
    for i, receipt in enumerate(receipts):
        leg = receipt["leg"]
        for field, changed in receipt_faults(receipts, i):
            reason = "missing" if field in ("empty", "leg") else field
            assert receipt_failure(candidate, results, changed) == (leg, reason)
        without = results.copy()
        del without[leg]
        assert receipt_failure(candidate, without, receipts) == (leg, "result")
        for status in (None, "failure", "skipped", "timed_out", "cancelled"):
            assert receipt_failure(candidate, results | {leg: status}, receipts) == (leg, "result")
        for malformed in ({"attempt": 2.0}, {"terminal": True}, {"checkout": None}):
            altered = receipts.copy()
            altered[i] = receipt | malformed
            assert receipt_failure(candidate, results, altered) == (leg, next(iter(malformed)))
        partial = receipts.copy()
        partial[i] = {k: v for k, v in receipt.items() if k != "terminal"}
        assert receipt_failure(candidate, results, partial) == (leg, "malformed")


def test_same_head_ready_occurrences_require_fresh_full_receipts():
    draft = ("pull_request", "opened", True)
    ready = ("pull_request", "ready_for_review", False)
    cases = [
        receipt_fixture(COMBINED, event, run)
        for run, event in enumerate((draft, ready, draft, ready), start=101)
    ]
    candidate, results, receipts = cases[-1]
    assert all(receipt_failure(*case) is None for case in cases)
    assert len({case[0]["run"] for case in cases}) == 4
    for previous, _, old in cases[:-1]:
        assert previous["tested"] == candidate["tested"]
        assert receipt_failure(candidate, results, old) is not None
    assert receipt_failure(candidate, results, receipts[:-1]) == (HISTORY, "missing")
    assert receipt_failure(candidate, results | {HISTORY: "failure"}, receipts) == (
        HISTORY,
        "result",
    )


def test_dispatch_validates_history_at_merge_and_other_jobs_at_head():
    candidate, results, receipts = receipt_fixture(COMBINED, OCCURRENCES[-1])
    assert receipts[-1]["checkout"] == candidate["tested"] != candidate["head"]
    assert receipts[0]["checkout"] == candidate["head"]
    for i in (0, -1):
        wrong = receipts.copy()
        wrong[i] = receipts[i] | {"checkout": receipts[-1 if i == 0 else 0]["checkout"]}
        assert receipt_failure(candidate, results, wrong) == (receipts[i]["leg"], "checkout")


def test_receipt_evaluation_rejects_malformed_or_unrelated_proof():
    candidate, results, receipts = receipt_fixture(COMBINED, OCCURRENCES[0])
    for change in (
        {"blob": "9" * 40},
        {"workflow": 457635107},
        {"event": "schedule"},
        {"attempt": True},
        {"run": 0},
        {"draft": 1},
        {"tested": candidate["head"]},
    ):
        assert receipt_failure(candidate | change, results, receipts) == ("candidate", "identity")
    for invalid in (None, [None], [{"leg": []}]):
        assert receipt_failure(candidate, results, invalid) == ("candidate", "malformed")
    assert receipt_failure(candidate, results, [*receipts, {"leg": "private"}]) == (
        "candidate",
        "membership",
    )
    assert receipt_failure(candidate, results | {"private": "success"}, receipts) == (
        "candidate",
        "membership",
    )


def shadow_fixture(delivery, blob=COMBINED, *, run_id=103):
    """Synthetic draft with parallel jobs, a nested step and serial disjoint test spans."""
    from ci_impact import classify

    raw = dict(History().runs[2], id=run_id, conclusion="failure")
    origin = datetime.fromisoformat(raw["created_at"])

    def stamp(seconds):
        return (origin + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def span(bucket, start, end, failures=0):
        return dict(bucket=bucket, start_ms=start * 1000, end_ms=end * 1000, failures=failures)

    jobs = []
    spans = {}

    def add(name, queue, duration, phases):
        execution = run_id * 100 + len(jobs)
        failed = any(p["failures"] for p in phases)
        jobs.append(
            dict(
                id=execution,
                name=name,
                run_id=run_id,
                run_attempt=1,
                created_at=stamp(0),
                started_at=stamp(queue),
                completed_at=stamp(queue + duration),
                conclusion="failure" if failed else "success",
            )
        )
        spans[execution] = phases

    add(
        "Native checks (ubuntu-24.04)",
        10,
        60,
        [span("quick", 0, 10, 2), span("browser", 10, 25), span("docs", 30, 40, 1)],
    )
    jobs[0]["steps"] = [
        dict(
            name="Test both applications and responsive shell",
            started_at=stamp(10),
            completed_at=stamp(35),
            conclusion="failure",
        )
    ]
    add("Linux image health and browser smoke", 8, 60, [span("images", 5, 25)])
    add("Terraform tests, structure and security scan", 5, 60, [span("terraform", 5, 25)])
    add("In-process end-to-end journey", 6, 60, [span("journey", 0, 20)])
    add("Harness checks", 4, 4, [])
    legs = CORE
    if NATIVE_WINDOWS in RECEIPT_SLOTS[blob]:
        add("Native checks (windows-2022)", 5, 60, [span("quick", 0, 10, 1)])
        legs += (NATIVE_WINDOWS,)
    if HISTORY in RECEIPT_SLOTS[blob]:
        add("Candidate package history", 1, 18, [span("fixed", 0, 18, 1)])
        legs += ("history",)
    add("Dependency review", 4, 4, [])
    add("Project checks", 70, 4, [])
    jobs[-1]["conclusion"] = "failure"
    run = delivery.normalize_run(
        raw,
        {1: jobs},
        repository=REPO,
        tested="4" * 40,
        workflow_sha=blob,
        inventories={(blob, "pull_request"): legs},
    )
    run.draft = True
    run.action = "opened"
    run.sdd_completed_at = stamp(75)
    run.sdd_conclusion = "success"
    delivery._signals(run)
    data = delivery.Slice(REPO, START, END, END, runs={run_id: run})
    evidence = dict(
        head=run.head,
        base=run.base,
        tested=run.tested,
        workflow_sha=blob,
        producer_started=True,
        selection=classify([{"status": "modified", "filename": "docs/testing.md"}], complete=True),
        spans=spans,
    )
    return data, {(run_id, 1): evidence}


@pytest.mark.parametrize("blob", RECEIPT_SLOTS)
def test_shadow_fixture_has_independent_cost_and_failure_oracles(delivery, blob):
    data, observations = shadow_fixture(delivery, blob)
    run = data.runs[103]
    jobs = run.attempts[1].jobs
    evidence = observations[103, 1]
    assert evidence["selection"].buckets == ("docs",)
    assert jobs.keys() == evidence["spans"].keys()
    assert {job.leg for job in jobs.values()} == {
        *run.required,
        "harness",
        "dependency-review",
        "project",
    }
    windows = NATIVE_WINDOWS in RECEIPT_SLOTS[blob]
    history = HISTORY in RECEIPT_SLOTS[blob]
    assert sum(j.execution_s for j in jobs.values()) == 252 + 60 * windows + 18 * history
    assert sum(p["failures"] for spans in evidence["spans"].values() for p in spans) == (
        3 + windows + history
    )
    native = next(j for j in jobs.values() if j.leg == CORE[0])
    quick, browser, docs = evidence["spans"][native.id]
    assert native.steps[0].elapsed_ms == browser["end_ms"] - quick["start_ms"] == 25000
    assert quick["end_ms"] == browser["start_ms"] < browser["end_ms"] < docs["start_ms"]
    assert quick["failures"] == 2 and docs["failures"] == 1
    for job in jobs.values():
        spans = evidence["spans"][job.id]
        assert all(0 <= p["start_ms"] < p["end_ms"] <= job.execution_s * 1000 for p in spans)
        if job.name == "history":
            assert spans[0]["bucket"] == "fixed" and job.conclusion == "failure"


def shadow_gap(delivery, reason):
    data, observations = shadow_fixture(delivery)
    evidence = observations[103, 1]
    run = data.runs[103]
    if reason in ("absent-producer", "missing-selection"):
        evidence.update(producer_started=reason == "missing-selection", selection=None)
    elif reason == "missing-span":
        del evidence["spans"][10301]
    elif reason == "overlap":
        evidence["spans"][10300][1]["start_ms"] = 5000
    elif reason == "unknown-outcome":
        evidence["spans"][10301][0]["failures"] = None
    elif reason == "cancelled":
        run.conclusion = run.attempts[1].conclusion = "cancelled"
    elif reason == "missing-history":
        del run.attempts[1].jobs[10305]
        run.attempts[1].missing["history"] = "not-started"
        del evidence["spans"][10305]
    elif reason == "diagnostic":
        data.workflow = delivery.WINDOWS
        run.workflow_id = 457635107
        run.workflow_sha = WINDOWS
        run.event, run.draft, run.action, run.required = "schedule", None, "schedule", None
        job = run.attempts[1].jobs[10300]
        job.os = "windows-2022"
        run.attempts[1].jobs = {job.id: job}
    else:
        raise AssertionError(reason)
    return data, observations


def test_shadow_gap_inputs_distinguish_absence_from_incomplete_observations(delivery):
    def observation(reason):
        return shadow_gap(delivery, reason)[1][103, 1]

    absent = observation("absent-producer")
    missing = observation("missing-selection")
    assert absent["selection"] is missing["selection"] is None
    assert not absent["producer_started"] and missing["producer_started"]
    assert 10301 not in observation("missing-span")["spans"]
    quick, browser, _ = observation("overlap")["spans"][10300]
    assert browser["start_ms"] < quick["end_ms"]
    assert observation("unknown-outcome")["spans"][10301][0]["failures"] is None
    assert shadow_gap(delivery, "cancelled")[0].runs[103].conclusion == "cancelled"
    partial = shadow_gap(delivery, "missing-history")[0].runs[103]
    assert "history" in partial.required and "history" in partial.attempts[1].missing
    diagnostic = shadow_gap(delivery, "diagnostic")[0]
    assert diagnostic.workflow == delivery.WINDOWS and diagnostic.runs[103].required is None


@pytest.mark.parametrize("blob", RECEIPT_SLOTS)
def test_shadow_cost_and_first_failure_use_only_disjoint_serial_work(delivery, blob):
    data, inputs = shadow_fixture(delivery, blob)
    before = delivery.dump_slice(data)
    report = delivery.report(data, shadow=inputs)
    assert delivery.dump_slice(data) == before
    assert report["runs"][0]["conclusion"] == "failure"
    (row,) = report["shadow"]["runs"]
    (group,) = report["shadow"]["cohorts"]
    windows = NATIVE_WINDOWS in RECEIPT_SLOTS[blob]
    history = HISTORY in RECEIPT_SLOTS[blob]
    seconds = 252 + 60 * windows + 18 * history
    assert row["selected"] == ("docs",) and row["exclusion"] is None
    assert row["actual_minutes"] == pytest.approx(seconds / 60)
    assert row["projected_minutes"] == pytest.approx((seconds - 85 - 10 * windows) / 60)
    assert row["actual_first_failure_s"] == (15 if windows else 19 if history else 20)
    # The docs failure moves from 50 to 25 s; parallel jobs cannot shorten that interval.
    assert row["projected_first_failure_s"] == (19 if history else 25)
    assert row["misses"] == {"quick": 2 + windows}
    assert row["failures"]["docs"] == 1 and row["failures"].get("fixed", 0) == history
    assert group["misses"] == row["misses"] and group["matches"] == 0
    assert group["compared"] == 1 and group["starts"] == 1
    assert group["projected_first_failure_s"]["median"] == row["projected_first_failure_s"]
    text = delivery.markdown(report)
    assert text.index("### Phases") < text.index("### Shadow") < text.index("### Runs")
    assert "quick" in text and "docs" in text and "103" in text


def test_shadow_would_miss_and_full_fallback_are_distinct(delivery):
    from ci_impact import classify

    data, inputs = shadow_fixture(delivery, UBUNTU)
    evidence = inputs[103, 1]
    evidence["spans"][10300][-1]["failures"] = 0
    report = delivery.report(data, shadow=inputs)
    (row,) = report["shadow"]["runs"]
    assert row["would_miss"] and row["projected_first_failure_s"] is None
    assert row["misses"] == {"quick": 2}
    assert "would miss" in delivery.markdown(report)
    evidence["selection"] = classify([], complete=False)
    full = delivery.report(data, shadow=inputs)["shadow"]
    (row,) = full["runs"]
    assert row["actual_minutes"] == row["projected_minutes"]
    assert row["projected_first_failure_s"] == row["actual_first_failure_s"] == 20
    assert not row["misses"] and not row["would_miss"]
    assert full["cohorts"][0]["matches"] == 1


@pytest.mark.parametrize(
    "reason",
    [
        "absent-producer",
        "missing-selection",
        "missing-span",
        "overlap",
        "unknown-outcome",
        "cancelled",
        "missing-history",
    ],
)
def test_shadow_unknowns_retain_history_but_do_not_count_as_matches(delivery, reason):
    data, inputs = shadow_gap(delivery, reason)
    report = delivery.report(data, shadow=inputs)
    (row,) = report["shadow"]["runs"]
    (group,) = report["shadow"]["cohorts"]
    assert report["runs"][0]["id"] == row["run"] == 103
    assert row["exclusion"] == reason and row["projected_minutes"] is None
    assert row["projected_first_failure_s"] is None and row["would_miss"] is None
    assert group["starts"] == 1 and group["matches"] == group["compared"] == 0
    assert group["actual_minutes"] is group["projected_minutes"] is None
    assert group["excluded"] == {reason: 1}
    if reason in ("absent-producer", "missing-selection"):
        assert row["selected"] is None
    if reason == "missing-span":
        assert row["misses"] == {"quick": 2}  # Known failure survives an unrelated gap.
    assert reason in delivery.markdown(report)


def test_shadow_excludes_separate_windows_and_non_drafts(delivery):
    data, inputs = shadow_gap(delivery, "diagnostic")
    assert delivery.report(data, shadow=inputs)["shadow"] == {"runs": [], "cohorts": []}
    data, inputs = shadow_fixture(delivery)
    data.runs[103].draft = False
    assert not delivery.report(data, shadow=inputs)["shadow"]["runs"]


@pytest.mark.parametrize("missing", ["sdd", "harness", "dependency-review", "project"])
def test_shadow_requires_all_independent_results_even_with_known_misses(delivery, missing):
    data, inputs = shadow_fixture(delivery)
    run = data.runs[103]
    if missing == "sdd":
        run.sdd_completed_at = run.sdd_conclusion = None
    else:
        job = next(j for j in run.attempts[1].jobs.values() if j.name == missing)
        job.conclusion = "skipped"
    # Even a previously computed latency cannot stand in for the actual signal.
    assert run.required_s is not None
    shadow = delivery.report(data, shadow=inputs)["shadow"]
    row = shadow["runs"][0]
    assert row["exclusion"] and row["projected_minutes"] is None
    assert row["misses"] == {"quick": 2}
    assert shadow["cohorts"][0]["compared"] == 0


def test_shadow_ignores_only_the_inapplicable_dispatch_history_job(delivery):
    data, inputs = shadow_fixture(delivery)
    run = data.runs[103]
    job = delivery._job(
        dict(
            id=9999,
            name="Repository package history",
            conclusion="skipped",
            created_at=run.created_at,
            started_at=run.created_at,
            completed_at=run.created_at,
        ),
        run.created_at,
        delivery.FOUNDATION,
        REPO,
    )
    run.attempts[1].jobs[job.id] = job
    row = delivery.report(data, shadow=inputs)["shadow"]["runs"][0]
    assert row["exclusion"] is None
    assert row["projected_minutes"] == pytest.approx(185 / 60)
    assert row["actual_first_failure_s"] == 19
    assert delivery.load_slice(delivery.dump_slice(data), repository=REPO, cutoff=END) == data
    job.name = "unknown"
    assert delivery.report(data, shadow=inputs)["shadow"]["runs"][0]["exclusion"]


def test_unmatched_integration_failure_stays_visible_without_false_savings(delivery):
    data, inputs = shadow_fixture(delivery, UBUNTU)
    job = data.runs[103].attempts[1].jobs[10303]
    job.conclusion = "failure"
    # The measured journey portion passed, but another integration check failed.
    row = delivery.report(data, shadow=inputs)["shadow"]["runs"][0]
    assert row["failures"]["unmatched"] == 1 and row["misses"] == {"quick": 2}
    assert row["projected_minutes"] is None and row["would_miss"] is None
    assert row["exclusion"] == "unknown-outcome"


def test_shadow_preserves_separate_integration_failure_and_skipped_audit(delivery):
    data, inputs = shadow_fixture(delivery, UBUNTU)
    spans = inputs[103, 1]["spans"][10300]
    spans[-1]["failures"] = 0
    spans.append(dict(bucket="integration", start_ms=41000, end_ms=44000, failures=1))
    row = delivery.report(data, shadow=inputs)["shadow"]["runs"][0]
    assert row["failures"] == {"quick": 2, "integration": 1}
    assert row["misses"] == {"quick": 2} and not row["would_miss"]
    assert row["projected_first_failure_s"] == 29
    data.runs[103].attempts[1].jobs[10300].steps.append(
        delivery.Step("audit", 1, None, None, "skipped", None, "unavailable")
    )
    row = delivery.report(data, shadow=inputs)["shadow"]["runs"][0]
    assert row["projected_minutes"] is None and row["misses"] == {"quick": 2}


def test_shadow_keeps_known_misses_when_a_sibling_span_is_unmatched(delivery):
    data, inputs = shadow_fixture(delivery, UBUNTU)
    parts = inputs[103, 1]["spans"][10300]
    parts.append(dict(bucket="not-a-known-fixture", start_ms=45000, end_ms=46000, failures=3))
    row = delivery.report(data, shadow=inputs)["shadow"]["runs"][0]
    assert row["exclusion"] and row["projected_minutes"] is None
    assert row["misses"] == {"quick": 2}
    assert row["failures"] == {"quick": 2, "docs": 1, "unmatched": 3}
    assert "not-a-known-fixture" not in json.dumps(row)


def test_shadow_aggregates_only_eligible_runs_in_matching_inventories(delivery):
    data, inputs = shadow_fixture(delivery)
    for run_id, blob in [(104, COMBINED), (105, ORIGINAL), (106, COMBINED)]:
        other, supplied = shadow_fixture(delivery, blob, run_id=run_id)
        data.runs.update(other.runs)
        if run_id == 106:
            supplied[run_id, 1]["tested"] = "9" * 40
        inputs.update(supplied)
    comparison = delivery.report(data, shadow=inputs)["shadow"]
    assert len(comparison["cohorts"]) == 2
    group = next(c for c in comparison["cohorts"] if c["workflow"] == COMBINED)
    assert (group["starts"], group["compared"], group["matches"]) == (3, 2, 0)
    assert group["misses"] == {"quick": 4}
    assert group["actual_minutes"] == pytest.approx(540 / 60)
    assert group["projected_minutes"] == pytest.approx(370 / 60)
    assert group["excluded"] == {"identity": 1}
    assert len(delivery.report(data, run_id=104, shadow=inputs)["shadow"]["runs"]) == 1


def test_shadow_success_is_not_a_zero_second_failure_and_gaps_are_not_parity(delivery):
    data, inputs = shadow_fixture(delivery)
    run = data.runs[103]
    attempt = run.attempts[1]
    run.conclusion = attempt.conclusion = "success"
    for job in attempt.jobs.values():
        job.conclusion = "success"
        for step in job.steps:
            step.outcome = "success"
        for span in inputs[103, 1]["spans"][job.id]:
            span["failures"] = 0
    shadow = delivery.report(data, shadow=inputs)["shadow"]
    assert shadow["cohorts"][0]["matches"] == 1
    assert shadow["runs"][0]["actual_first_failure_s"] is None
    assert shadow["runs"][0]["projected_first_failure_s"] is None
    data.gaps.append("run:103")
    shadow = delivery.report(data, shadow=inputs)["shadow"]
    assert shadow["runs"][0]["exclusion"] == "incomplete"
    assert shadow["cohorts"][0]["compared"] == 0
    assert shadow["cohorts"][0]["projected_minutes"] is None


def test_shadow_retry_needs_separate_evidence_and_unique_executions(delivery):
    data, inputs = shadow_fixture(delivery)
    run = data.runs[103]
    retry = deepcopy(run.attempts[1])
    retry.number = 2
    run.attempts[2] = retry
    assert delivery.report(data, shadow=inputs)["shadow"]["runs"][0]["exclusion"]
    inputs[103, 2] = deepcopy(inputs[103, 1])
    assert delivery.report(data, shadow=inputs)["shadow"]["runs"][0]["exclusion"] == "identity"
    for job in retry.jobs.values():
        job.id += 10
    retry.jobs = {job.id: job for job in retry.jobs.values()}
    inputs[103, 2]["spans"] = {key + 10: spans for key, spans in inputs[103, 2]["spans"].items()}
    shadow = delivery.report(data, shadow=inputs)["shadow"]
    assert shadow["cohorts"][0]["compared"] == 1
    assert shadow["runs"][0]["actual_minutes"] == pytest.approx(540 / 60)
    assert shadow["runs"][0]["projected_minutes"] == pytest.approx(370 / 60)
    assert shadow["runs"][0]["misses"] == {"quick": 4}


def test_shadow_rejects_untrusted_or_inconsistent_observations(delivery):
    from ci_impact import Selection

    data, inputs = shadow_fixture(delivery)
    for field, value in (
        ("selection", Selection("impact-v1", ("docs",), "private")),
        ("selection", Selection("impact-v1", ("quick",), "docs")),
        ("selection", None),
        ("spans", {}),
    ):
        invalid = deepcopy(inputs)
        invalid[103, 1][field] = value
        result = delivery.report(data, shadow=invalid)
        assert result["shadow"]["runs"][0]["exclusion"]
        assert "private" not in json.dumps(result)
    for field, value in (("bucket", "docs"), ("failures", True), ("end_ms", 19000)):
        invalid = deepcopy(inputs)
        invalid[103, 1]["spans"][10305][0][field] = value
        row = delivery.report(data, shadow=invalid)["shadow"]["runs"][0]
        assert row["exclusion"] and row["projected_minutes"] is None


class History:
    """Paginated REST responses; every read consumes one unit of shared quota."""

    def __init__(self):
        self.runs = response("runs")["workflow_runs"]
        self.jobs = response("jobs_by_attempt")
        self.details = response("run_details")
        self.checks = response("checks_by_head")
        self.calls = []
        self.remaining = 1000
        self.saturated = False
        self.workflows = response("workflow_by_commit")

    def __call__(self, path, params):
        self.calls.append(path)
        self.remaining -= 1
        if path in (
            "actions/workflows/ci.yml/runs",
            "actions/workflows/windows-validation.yml/runs",
        ):
            start, end = params["created"].split("..")
            rows = [
                r
                for r in self.runs
                if start <= r["created_at"] <= end
                and r["path"] == f".github/workflows/{path.split('/')[2]}"
            ]
            page = params["page"]
            assert params["per_page"] == 100
            if self.saturated and start == START and end.startswith("2026-12-20"):
                return {"total_count": 1000, "workflow_runs": rows[:100]}, self.remaining
            return {
                "total_count": len(rows),
                "workflow_runs": rows[(page - 1) * 100 : page * 100],
            }, self.remaining
        if path.endswith("/jobs"):
            _, _, run, _, attempt, _ = path.split("/")
            return self.jobs[f"{run}/{attempt}"], self.remaining
        if path.startswith("actions/runs/"):
            return self.details[path.removeprefix("actions/runs/")], self.remaining
        if path.endswith("/annotations"):
            return response("annotations_by_check").get(path.split("/")[1], []), self.remaining
        if path.endswith("/check-runs"):
            return self.checks.get(
                path.split("/")[1], {"total_count": 0, "check_runs": []}
            ), self.remaining
        assert path in (
            "contents/.github/workflows/ci.yml",
            "contents/.github/workflows/windows-validation.yml",
        )
        return self.workflows[params["ref"]], self.remaining


def collect(delivery, history, **kwargs):
    return delivery.collect(
        delivery.Reader(REPO, history, **kwargs.pop("limits", {})), START, END, cutoff=END, **kwargs
    )


@pytest.mark.parametrize("oversized", ["response", "row"])
def test_oversized_offline_input_leaves_gap_without_caching(delivery, oversized):
    history = History()
    raw = history.runs[3]
    history.runs = [raw]
    blob = history.workflows[raw["head_sha"]]
    row = history.jobs["102/1"]["jobs"][0]
    if oversized == "response":
        field = "a" * (delivery.MAX_RESPONSE // 2)
        blob.update(padding=field, extra=field)
    else:
        row["padding"] = "a" * delivery.MAX_RESPONSE
    reader = delivery.Reader(REPO, history)

    partial = delivery.collect(reader, START, END, cutoff=END)
    assert partial.gaps == ["run:102"] and delivery.report(partial)["incomplete"]
    assert 102 in partial.unfinished
    assert not reader.cache
    if oversized == "row":
        assert not partial.runs[102].attempts[1].jobs
        del row["padding"]
    else:
        del blob["padding"], blob["extra"]
    recovered = delivery.collect(reader, START, END, cutoff=END)
    assert not recovered.gaps and recovered.runs[102].required_s == 120


def test_offline_response_limit_counts_escaped_json_bytes(delivery, monkeypatch):
    payload = {"\u00e9": ["\U0001f600\n", True, None, -1.5]}
    size = len(json.dumps(payload, separators=(",", ":")).encode())
    reader = delivery.Reader(REPO, lambda *_: (payload, 1000))
    monkeypatch.setattr(delivery, "MAX_RESPONSE", size)
    assert reader.get("fixture") == payload
    monkeypatch.setattr(delivery, "MAX_RESPONSE", size - 1)
    with pytest.raises(delivery.Incomplete):
        reader.get("fixture")


@pytest.mark.parametrize("event", ["pull_request", "push", "merge_group", "workflow_dispatch"])
@pytest.mark.parametrize(
    ("blob", "expected"),
    [
        (ORIGINAL, ("native:ubuntu-24.04", "native:windows-2022", "images", "terraform", "e2e")),
        (UBUNTU, CORE),
        (COMBINED, CORE + ("history",)),
        (STREAMLINED, CORE + ("history",)),
        ("b" * 40, None),  # Windows plus history exists only in supplied fixture inventories.
    ],
)
def test_landed_inventories_require_the_tested_blob(delivery, event, blob, expected):
    raw = dict(History().runs[3], workflow_id=398048547, event=event)
    run = delivery.normalize_run(raw, {}, repository=ALLEGRO, workflow_sha=blob, tested="4" * 40)
    assert run.required == expected
    assert set(run.attempts[1].missing) == set(expected or ())
    if event in ("pull_request", "workflow_dispatch"):
        assert (
            delivery.normalize_run(raw, {}, repository=ALLEGRO, workflow_sha=blob).required is None
        )


@pytest.mark.parametrize(
    "change",
    [
        {"workflow_id": 457635107},
        {"event": "schedule"},
        {"path": ".github/workflows/windows-validation.yml"},
        {"repository": {"full_name": "other/repo"}},
    ],
)
def test_landed_blob_does_not_override_wrong_identity(delivery, change):
    raw = dict(History().runs[3], workflow_id=398048547)
    with pytest.raises(ValueError, match="identity"):
        delivery.normalize_run(raw | change, {}, repository=ALLEGRO, workflow_sha=COMBINED)
    assert delivery.normalize_run(raw, {}, repository=REPO, workflow_sha=COMBINED).required is None


def test_streamlined_ready_runs_retain_history_without_pooling_old_setup(delivery):
    data = delivery.Slice(ALLEGRO, START, END, END)
    for raw, blob in zip(History().runs[1:3], (COMBINED, STREAMLINED), strict=True):
        run = delivery.normalize_run(
            dict(raw, workflow_id=398048547), {}, repository=ALLEGRO, tested="4" * 40
        )
        run.action, run.draft = "ready_for_review", False
        delivery._inventory(run, blob, None)
        assert run.required == CORE + ("history",)
        data.runs[run.id] = run
    assert {c["workflow"] for c in delivery.report(data)["cohorts"]} == {COMBINED, STREAMLINED}


def test_history_membership_survives_retry_and_rejects_substitution(delivery):
    history = History()
    raw = dict(history.runs[-1], workflow_id=398048547)
    earlier = dict(history.details["101/attempts/1"], workflow_id=398048547)
    first = history.jobs["101/1"]["jobs"]
    retry = history.jobs["101/2"]["jobs"]
    job = dict(first[0], id=999, name="Candidate package history")
    job["steps"] = [
        dict(first[0]["steps"][0], name="Check introduced commits and the full candidate")
    ]
    options = dict(repository=ALLEGRO, workflow_sha=COMBINED, earlier=[earlier])
    run = delivery.normalize_run(raw, {1: [*first, job], 2: [*retry, job]}, **options)
    assert run.required == CORE + ("history",)
    assert run.attempts[1].jobs[999].steps[0].id == "history"
    assert not run.attempts[1].missing
    assert "history" in run.attempts[2].missing and 999 not in run.attempts[2].jobs
    for other in (
        "Repository package history",
        "Candidate history",
        "Windows validation (windows-2022)",
    ):
        job["name"] = other
        run = delivery.normalize_run(raw, {1: [*first, job], 2: retry}, **options)
        assert "history" in run.attempts[1].missing


@pytest.mark.parametrize("event", ["schedule", "workflow_dispatch"])
def test_landed_windows_source_is_diagnostic_only(delivery, event):
    history = History()
    path = ".github/workflows/windows-validation.yml"
    run = dict(history.runs[3], workflow_id=457635107, event=event, path=path)
    history.runs = [run]
    history.workflows[run["head_sha"]] = {"path": path, "sha": WINDOWS}
    job = dict(history.jobs["102/1"]["jobs"][1], name="Windows validation (windows-2022)")
    history.jobs["102/1"] = {"total_count": 1, "jobs": [job]}

    def replay_windows():
        reader = delivery.Reader(ALLEGRO, history, workflow="windows-validation.yml")
        return delivery.collect(reader, START, END, cutoff=END)

    data = replay_windows()
    assert not data.gaps
    observed = data.runs[102]
    assert observed.workflow_sha == WINDOWS and observed.required is None
    assert observed.exclusion == "diagnostic" and observed.required_s is None
    assert observed.event_class == ("manual" if event == "workflow_dispatch" else "scheduled")
    history.workflows[run["head_sha"]]["sha"] = "9" * 40
    unknown = replay_windows().runs[102]
    assert unknown.required is None and unknown.candidate_reason == "unavailable"
    assert unknown.attempts[1].jobs[job["id"]].execution_s == 60
    run["workflow_id"] = 398048547
    assert replay_windows().gaps == ["run:102"]


def test_reviewed_inventory_cannot_be_replaced_by_a_slice_or_foreign_blob(delivery):
    history = History()
    run = dict(history.runs[3], workflow_id=398048547)
    history.runs = [run]
    blob = history.workflows[run["head_sha"]]
    blob["sha"] = COMBINED
    data = delivery.collect(delivery.Reader(ALLEGRO, history), START, END, cutoff=END)
    assert data.runs[102].attempts[1].missing == {"history": "not-started"}
    assert delivery.report(data)["cohorts"][0]["covered"] == 0
    content = json.loads(delivery.dump_slice(data))
    content["runs"]["102"]["required"].remove("history")
    with pytest.raises(ValueError, match="Invalid reporting slice"):
        delivery.load_slice(json.dumps(content).encode(), repository=ALLEGRO, cutoff=END)
    blob["path"] = ".github/workflows/windows-validation.yml"
    rejected = delivery.collect(delivery.Reader(ALLEGRO, history), START, END, cutoff=END)
    assert rejected.gaps == ["run:102"] and rejected.runs[102].required is None


def test_independent_results_and_first_failure(delivery):
    data = collect(delivery, History())
    assert not data.gaps
    runs = data.runs
    assert set(runs) == set(range(101, 106))
    assert runs[103].draft and not runs[104].draft
    assert runs[103].required_s == runs[103].project_s == 120
    assert runs[104].project_s == 120 and runs[104].required_s == 180
    assert runs[102].required_s == 120  # main has no SDD check
    assert runs[101].first_failure_s == 2390 and runs[101].failure_source == "step"
    assert runs[105].required_s is None and runs[105].exclusion == "cancelled"


def test_narrow_window_never_borrows_the_next_same_head_event(delivery):
    history = History()
    page = history.checks["3" * 40]
    page["check_runs"].pop()  # Only the later ready event has an independent result.
    page["total_count"] = 1
    data = delivery.collect(
        delivery.Reader(REPO, history), START, "2026-12-16T12:05:00Z", cutoff=END
    )
    run = data.runs[103]
    assert 104 not in data.runs and run.project_s == 120
    assert run.required_s is None and run.exclusion == "sdd"


def test_final_attempt_cannot_borrow_old_project_or_other_required_results(delivery):
    history = History()
    run = collect(delivery, history).runs[101]
    assert run.project_s == 2790 and run.required_s is None and run.exclusion == "harness"
    history.jobs["101/2"]["jobs"].pop()
    history.jobs["101/2"]["total_count"] -= 1
    run = collect(delivery, history).runs[101]
    assert run.project_s is run.required_s is None and run.exclusion == "project"
    assert run.first_failure_s == 2390


def test_check_id_is_not_a_job_id_and_stale_sdd_attempt_is_not_current(delivery):
    history = History()
    check = history.checks["3" * 40]["check_runs"][0]
    check["id"] = 99999
    assert collect(delivery, history).runs[104].required_s == 180
    assert "run_attempt" not in check
    job = history.jobs["503/1"]["jobs"][0]
    history.details["503"]["run_attempt"] = 2
    history.jobs["503/2"] = {"total_count": 1, "jobs": [dict(job, id=5032, run_attempt=2)]}
    assert collect(delivery, history).runs[104].required_s is None
    check["details_url"] = check["details_url"].replace("5031", "5032")
    assert collect(delivery, history).runs[104].required_s == 180
    history.jobs["503/2"]["jobs"] = [job]  # A job retained from attempt 1 is still current.
    check["details_url"] = check["details_url"].replace("5032", "5031")
    assert collect(delivery, history).runs[104].required_s == 180


@pytest.mark.parametrize("retry", ["running", "failure", "active", "mismatch", "unclocked"])
def test_post_cutoff_sdd_retry_keeps_the_attempt_current_at_cutoff(delivery, retry):
    history = History()
    before = collect(delivery, history)
    assert (before.runs[104].sdd_conclusion, before.runs[104].required_s) == ("success", 180)
    original = history.details["503"]
    settled = retry != "running"
    history.details["503/attempts/1"] = dict(original)
    history.details["503"] = dict(
        original,
        run_attempt=2,
        status="completed" if settled else "in_progress",
        conclusion="failure" if settled else None,
        # A retry already running at cutoff was current then, even if it ends later.
        run_started_at="2026-12-20T23:00:00Z" if retry == "active" else "2026-12-22T00:00:00Z",
        updated_at="2026-12-22T00:05:00Z",
    )
    job = history.jobs["503/1"]["jobs"][0]
    history.jobs["503/2"] = {"total_count": 1, "jobs": [dict(job, id=5032, run_attempt=2)]}
    page = history.checks["3" * 40]
    first = page["check_runs"][0]
    page["check_runs"].insert(
        0,
        dict(
            first,
            id=5032,
            details_url=first["details_url"].replace("5031", "5032"),
            status="completed" if settled else "in_progress",
            conclusion="failure" if settled else None,
            started_at="2026-12-22T00:00:00Z",
            completed_at="2026-12-22T00:05:00Z" if settled else None,
        ),
    )
    page["total_count"] += 1
    if retry == "active":
        after = collect(delivery, history)
        assert after.runs[104].sdd_conclusion is None and after.runs[104].required_s is None
        assert after.runs[104].exclusion == "sdd" and not after.gaps
        return
    if retry in ("mismatch", "unclocked"):
        if retry == "mismatch":
            history.details["503/attempts/1"]["head_sha"] = "4" * 40
        else:
            history.details["503/attempts/1"]["updated_at"] = None
        after = collect(delivery, history)
        assert after.runs[104].required_s is None and after.runs[104].exclusion == "sdd"
        assert "run:104" in after.gaps and 104 in after.pending_signals
        return
    history.calls.clear()
    assert collect(delivery, history) == before
    assert "actions/runs/503/attempts/1" in history.calls
    assert "actions/runs/503/attempts/2/jobs" not in history.calls


def test_repeated_check_identity_with_conflicting_results_is_not_evidence(delivery):
    history = History()
    page = history.checks["3" * 40]
    page["check_runs"].append(dict(page["check_runs"][0], conclusion="failure"))
    page["total_count"] += 1
    page["check_runs"].reverse()
    assert collect(delivery, history).runs[104].required_s is None


def test_cache_cannot_reassign_a_run_to_another_pr(delivery):
    history = History()
    prior = collect(delivery, history)
    history.runs[1]["pull_requests"][0]["number"] = 8
    run = collect(delivery, history, previous=[prior]).runs[104]
    assert run.pr == 8 and run.required_s is None


def test_dispatch_joins_head_jobs_and_resolved_merge_history_without_swapping_them(delivery):
    raw = dict(History().runs[2], event="workflow_dispatch", pull_requests=[])
    jobs = History().jobs["103/1"]["jobs"]
    native, history = jobs[0], jobs[7]
    history["check_run_url"] = native["check_run_url"].replace("3011", "3018")
    annotations = {}
    for job, name, tested in ((native, "native", raw["head_sha"]), (history, "history", "4" * 40)):
        payload = dict(
            run=103,
            attempt=1,
            job=name,
            os="ubuntu-24.04",
            head=raw["head_sha"],
            tested=tested,
            event="workflow_dispatch",
            action="workflow_dispatch",
            cache="unknown",
            phases=[],
        )
        annotations[job["id"]] = [
            dict(title="delivery-v1", annotation_level="notice", message=json.dumps(payload))
        ]
    run = delivery.normalize_run(raw, {1: jobs}, repository=REPO, annotations=annotations)
    assert run.tested == "4" * 40 and run.candidate_reason is None
    assert run.attempts[1].jobs[3011].checkout == raw["head_sha"]
    assert run.attempts[1].jobs[3018].checkout == run.tested
    for key, wrong in ((3011, "4" * 40), (3018, raw["head_sha"])):
        bad = deepcopy(annotations)
        notice = bad[key][0]
        notice["message"] = json.dumps(json.loads(notice["message"]) | {"tested": wrong})
        run = delivery.normalize_run(
            raw, {1: jobs}, repository=REPO, annotations=bad, tested="4" * 40
        )
        assert run.attempts[1].jobs[key].observation_reason == "invalid"


@pytest.mark.parametrize(
    "defect", ["old", "other-pr", "workflow", "app", "duplicate", "skipped", "pending"]
)
def test_stale_or_ambiguous_sdd_never_falls_back_to_project(delivery, defect):
    history = History()
    checks = history.checks["3" * 40]["check_runs"]
    if defect == "old":
        history.details["503"]["created_at"] = "2026-12-16T11:59:00Z"
    if defect == "other-pr":
        history.details["503"]["pull_requests"] = [{"number": 9}]
    if defect == "workflow":
        history.details["503"]["path"] = "untrusted"
    if defect == "app":
        checks[0]["app"]["slug"] = "other"
    if defect == "duplicate":
        checks.append(
            dict(checks[0], id=5041, details_url=checks[0]["details_url"].replace("5031", "5041"))
        )
        history.checks["3" * 40]["total_count"] += 1
        jobs = history.jobs["503/1"]["jobs"]
        jobs.append(dict(jobs[0], id=5041))
    if defect in ("skipped", "pending"):
        checks[0]["conclusion"] = None if defect == "pending" else defect
    run = collect(delivery, history).runs[104]
    assert run.required_s is None and run.project_s == 120 and run.exclusion


def burst(count):
    history = History()
    main = history.runs[3]
    history.runs = []
    for n in range(1000, 1000 + count):
        history.runs.append(dict(main, id=n))
        page = deepcopy(history.jobs["102/1"])
        for i, job in enumerate(page["jobs"]):
            job.update(run_id=n, id=n * 10 + i)
            if i < 2:
                job["check_run_url"] = f"https://api.github.com/repos/{REPO}/check-runs/{job['id']}"
        history.jobs[f"{n}/1"] = page
    return history


def test_split_quota_week_overlap_recovery_and_late_retry(delivery):
    history = burst(416)
    history.saturated = True
    history.remaining -= 250
    partial = collect(delivery, history)
    assert len(partial.runs) == 416 and partial.gaps and history.remaining >= 50
    assert partial.cursor and partial.unfinished
    assert all(r.created_at and r.conclusion == "success" for r in partial.runs.values())
    original = history.runs[0].copy()
    history.details["1000/attempts/1"] = original
    history.runs[0].update(run_attempt=2, updated_at="2026-12-17T12:00:00Z")
    history.jobs["1000/2"] = {
        "total_count": 1,
        "jobs": [
            dict(
                history.jobs["1000/1"]["jobs"][-1],
                run_attempt=2,
                id=90000,
                started_at="2026-12-17T11:59:00Z",
                completed_at="2026-12-17T12:00:00Z",
            )
        ],
    }
    history.remaining = 1000
    saved = delivery.dump_slice(partial)
    restored = delivery.load_slice(saved, repository=REPO, cutoff=END)
    recovered = collect(delivery, history, previous=[restored, restored])
    assert not recovered.gaps and len(recovered.runs) == 416
    assert recovered.runs[1000].retries == 1 and history.remaining >= 50
    history.remaining = 5000
    reference = collect(delivery, history, limits={"limit": 3000})
    assert 5000 - history.remaining > 1000
    assert delivery.report(recovered) == delivery.report(reference)


def test_partial_read_is_explicit_and_resumable(delivery):
    history = History()
    partial = collect(delivery, history, limits={"limit": 2})
    assert len(history.calls) == 2 and partial.gaps
    assert "incomplete" in delivery.markdown(delivery.report(partial)).lower()
    assert not collect(delivery, history, previous=[partial]).gaps


@pytest.mark.parametrize("advance", [False, True])
def test_quota_passes_progress_past_unresolved_independent_checks(delivery, advance):
    history = burst(10)
    for raw in history.runs:
        raw.update(
            event="pull_request", pull_requests=[{"number": 7}], head_sha=f"{raw['id']:040x}"
        )
    prior = []
    for hour in range(8):
        history.calls.clear()
        cutoff = f"2026-12-21T0{hour}:00:00Z" if advance else END
        data = delivery.collect(
            delivery.Reader(REPO, history, limit=12), START, END, cutoff=cutoff, previous=prior
        )
        assert len(history.calls) <= 12
        prior = [delivery.load_slice(delivery.dump_slice(data), repository=REPO, cutoff=cutoff)]
        if not data.gaps:
            break
    assert not data.gaps and data.cursor is None
    assert len(data.runs) == len(data.unfinished) == 10
    reference = delivery.collect(delivery.Reader(REPO, history), START, END, cutoff=cutoff)
    assert delivery.report(data) == delivery.report(reference)


def test_post_cutoff_retry_preserves_frozen_observations(delivery):
    history = History()
    original = collect(delivery, history)
    raw = history.runs[3]
    history.details["102/attempts/1"] = raw.copy()
    raw.update(
        run_attempt=2,
        conclusion="failure",
        run_started_at="2026-12-21T00:00:01Z",
        updated_at="2026-12-22T00:00:00Z",
    )
    for prior in ([original], []):
        history.calls.clear()
        frozen = collect(delivery, history, previous=prior)
        assert frozen == original
        assert ("actions/runs/102/attempts/1" in history.calls) == (not prior)
        assert "actions/runs/102/attempts/2/jobs" not in history.calls
    history.jobs["102/2"] = {"total_count": 0, "jobs": []}
    later = delivery.collect(
        delivery.Reader(REPO, history),
        START,
        END,
        cutoff="2026-12-23T00:00:00Z",
        previous=[original],
    )
    assert later.runs[102].retries == 1 and later.runs[102].conclusion == "failure"
    assert original.runs[102].retries == 0


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("started", ["2026-12-20T23:59:59Z", END, None])
def test_retry_not_proven_to_start_after_cutoff_is_unfinished(delivery, cached, started):
    history = History()
    original = collect(delivery, history)
    assert original.runs[102].conclusion == "success" and original.runs[102].required_s
    raw = history.runs[3]
    history.details["102/attempts/1"] = raw.copy()
    raw.update(
        run_attempt=2,
        conclusion="failure",
        run_started_at=started,
        updated_at="2026-12-21T00:01:00Z",
    )
    if cached:
        saved = delivery.dump_slice(original)
        original = delivery.load_slice(saved, repository=REPO, cutoff=END)
    history.calls.clear()

    data = collect(delivery, history, previous=[original] if cached else [])
    run = data.runs[102]
    assert 102 in data.unfinished and "run:102" in data.gaps
    assert run.conclusion is None and run.required_s is None and run.exclusion == "unfinished"
    assert not any(path.startswith("actions/runs/102/") for path in history.calls)
    assert delivery.load_slice(delivery.dump_slice(data), repository=REPO, cutoff=END) == data


def test_frozen_slice_does_not_skip_an_intervening_retry_spanning_cutoff(delivery):
    history = History()
    original = collect(delivery, history)
    raw = history.runs[3]
    history.details["102/attempts/1"] = raw.copy()
    history.details["102/attempts/2"] = dict(
        raw, run_attempt=2, run_started_at=END, updated_at="2026-12-21T00:01:00Z"
    )
    raw.update(
        run_attempt=3, run_started_at="2026-12-21T00:02:00Z", updated_at="2026-12-21T00:03:00Z"
    )
    history.calls.clear()

    data = collect(delivery, history, previous=[original])
    assert 102 in data.unfinished and data.runs[102].required_s is None
    assert [path for path in history.calls if path.startswith("actions/runs/102/")] == [
        "actions/runs/102/attempts/2"
    ]


@pytest.mark.parametrize(("run_id", "minutes"), [(102, 5.08), (101, 64.27)])
def test_cached_retry_spanning_cutoff_keeps_verified_earlier_attempts(delivery, run_id, minutes):
    history = History()
    original = collect(delivery, history)
    before = original.runs[run_id]
    raw = next(r for r in history.runs if r["id"] == run_id)
    history.details[f"{run_id}/attempts/{raw['run_attempt']}"] = raw.copy()
    raw.update(
        run_attempt=raw["run_attempt"] + 1,
        conclusion="failure",
        run_started_at="2026-12-20T23:59:59Z",
        updated_at="2026-12-21T00:01:00Z",
    )
    cached = delivery.load_slice(delivery.dump_slice(original), repository=REPO, cutoff=END)

    def demand(data):
        report = delivery.report(data)["demand"]
        return sum(group["total_minutes"] for group in report.values())

    history.calls.clear()
    data = collect(delivery, history, previous=[cached])
    run = data.runs[run_id]
    assert run_id in data.unfinished and f"run:{run_id}" in data.gaps
    assert run.conclusion is None and run.required_s is None and run.exclusion == "unfinished"
    assert run.attempts == before.attempts
    assert (run.first_failure_s, run.failure_source) == (
        before.first_failure_s,
        before.failure_source,
    )
    assert delivery._cost([run])["minutes"] == {"unfinished": pytest.approx(minutes, abs=0.005)}
    assert demand(data) == pytest.approx(demand(original))
    assert not any(path.startswith(f"actions/runs/{run_id}/") for path in history.calls)
    restored = delivery.load_slice(delivery.dump_slice(data), repository=REPO, cutoff=END)
    assert restored == data

    for prior in ([restored], [cached, restored]):
        history.calls.clear()
        assert collect(delivery, history, previous=prior).runs[run_id] == run
        assert not any(path.startswith(f"actions/runs/{run_id}/") for path in history.calls)

    history.jobs[f"{run_id}/{raw['run_attempt']}"] = {"total_count": 0, "jobs": []}
    later = delivery.collect(
        delivery.Reader(REPO, history),
        START,
        END,
        cutoff="2026-12-23T00:00:00Z",
        previous=[restored],
    )
    assert later.runs[run_id].conclusion == "failure"
    assert len(later.runs[run_id].attempts) == raw["run_attempt"]


def test_interrupted_detail_reads_keep_the_discovered_run(delivery):
    class Failing(History):
        def __call__(self, path, params):
            if path == "actions/runs/102/attempts/1/jobs":
                raise OSError("private")
            return super().__call__(path, params)

    data = collect(delivery, Failing())
    run = data.runs[102]
    assert "run:102" in data.gaps and 102 in data.unfinished
    assert (run.event, run.created_at, run.conclusion) == (
        "push",
        "2026-12-16T10:00:00Z",
        "success",
    )
    assert run.attempts[1].reason == "unavailable" and run.required_s is None
    report = delivery.report(data)
    assert report["incomplete"] and sum(c["starts"] for c in report["cohorts"]) == 5


@pytest.mark.parametrize("stop", ["error", "undated", "unhashable", "quota"])
def test_failed_discovery_page_keeps_completed_pages_without_widening_sdd(delivery, stop):
    history = burst(150)
    later, earlier = History().runs[1:3]  # Runs 104 and 103 share event and head.
    history.runs.insert(0, earlier)
    history.runs.insert(120, later)  # The next occurrence is on the second page.
    page = history.checks["3" * 40]
    page["check_runs"] = [c for c in page["check_runs"] if c["id"] != 5021]
    page["total_count"] = 1
    broken = [True]

    def fetch(path, params):
        if broken[0] and path.endswith("/runs") and params["page"] == 2:
            if stop in ("error", "quota"):
                raise OSError("private")
            data, remaining = history(path, params)
            rows = [dict(row) for row in data["workflow_runs"]]
            if stop == "undated":
                del rows[-1]["created_at"]
            else:
                rows[-1]["head_sha"] = []
            return dict(data, workflow_runs=rows), remaining
        return history(path, params)

    limits = {"limit": 1} if stop == "quota" else {}
    partial = delivery.collect(delivery.Reader(REPO, fetch, **limits), START, END, cutoff=END)
    assert f"{START}..{END}" in partial.gaps and len(partial.runs) == 100
    assert 104 not in partial.runs
    assert all(r.created_at and r.conclusion == "success" for r in partial.runs.values())
    run = partial.runs[103]
    assert run.sdd_completed_at is None and run.required_s is None
    assert 103 in partial.unfinished and delivery.report(partial)["incomplete"]
    if stop == "quota":
        assert partial.cursor and "run:1000" in partial.gaps
    else:
        assert 103 in partial.pending_signals and partial.runs[1000].required_s is not None
    broken[0] = False
    history.remaining = 5000
    restored = delivery.load_slice(delivery.dump_slice(partial), repository=REPO, cutoff=END)
    recovered = delivery.collect(
        delivery.Reader(REPO, fetch), START, END, cutoff=END, previous=[restored]
    )
    assert not recovered.gaps and len(recovered.runs) == 152
    reference = delivery.collect(delivery.Reader(REPO, fetch), START, END, cutoff=END)
    assert reference.runs[103].required_s is None and reference.runs[104].required_s == 180
    assert delivery.report(recovered) == delivery.report(reference)


def test_capped_discovery_keeps_its_first_page_when_quota_stops_the_split(delivery):
    history = burst(150)
    history.saturated = True
    partial = collect(delivery, history, limits={"limit": 1})
    assert history.calls == ["actions/workflows/ci.yml/runs"]
    assert f"{START}..{END}" in partial.gaps and len(partial.runs) == 100
    assert all(r.created_at and r.conclusion == "success" for r in partial.runs.values())


def test_partial_discovery_resume_does_not_reuse_an_unbounded_sdd_join(delivery):
    history = burst(150)
    later, earlier = History().runs[1:3]
    history.runs.insert(0, earlier)
    page = history.checks["3" * 40]
    page["check_runs"] = [c for c in page["check_runs"] if c["id"] != 5021]
    page["total_count"] = 1
    prior = collect(delivery, history)
    assert prior.runs[103].required_s is not None  # Borrowed while run 104 was unseen.
    prior.cursor, prior.gaps, prior.unfinished = 1149, ["run:1149"], [1149]
    history.runs.insert(120, later)  # The bounding occurrence is now on a failed page.

    def fetch(path, params):
        if path.endswith("/runs") and params["page"] == 2:
            raise OSError("private")
        return history(path, params)

    resumed = delivery.collect(
        delivery.Reader(REPO, fetch), START, END, cutoff=END, previous=[prior]
    )
    run = resumed.runs[103]
    assert run.sdd_completed_at is None and run.required_s is None
    assert 103 in resumed.pending_signals and 103 in resumed.unfinished


def test_first_attempt_spanning_the_cutoff_keeps_only_its_creation(delivery):
    history = History()
    history.runs[3].update(conclusion="failure", updated_at="2026-12-21T00:30:00Z")
    data = collect(delivery, history)
    run = data.runs[102]
    assert "run:102" in data.gaps and (run.created_at, run.conclusion) == (
        "2026-12-16T10:00:00Z",
        None,
    )
    assert run.exclusion == "unfinished" and run.attempts[1].updated_at is None
    assert not run.attempts[1].jobs and "actions/runs/102/attempts/1/jobs" not in history.calls
    saved = delivery.dump_slice(data)
    assert "2026-12-21T00:30" not in saved.decode()
    assert delivery.load_slice(saved, repository=REPO, cutoff=END) == data


def test_post_cutoff_retry_does_not_leak_earlier_attempt_job_clocks(delivery):
    history = History()
    raw = history.runs[3]
    history.details["102/attempts/1"] = raw.copy()
    raw.update(
        run_attempt=2,
        run_started_at="2026-12-21T00:00:01Z",
        updated_at="2026-12-22T00:00:00Z",
    )
    history.jobs["102/1"]["jobs"][-1]["completed_at"] = "2026-12-22T00:00:00Z"
    frozen = collect(delivery, history)
    assert "run:102" in frozen.gaps
    assert "actions/runs/102/attempts/1/jobs" in history.calls
    assert "2026-12-22" not in delivery.dump_slice(frozen).decode()


def test_gap_resume_does_not_mask_a_new_same_head_occurrence(delivery):
    history = History()
    history.checks["3" * 40]["check_runs"].pop()
    history.checks["3" * 40]["total_count"] = 1
    ready = history.runs.pop(1)
    prior = collect(delivery, history)
    assert prior.runs[103].required_s == 780
    prior.cursor = 105
    prior.gaps = ["run:105"]
    prior.unfinished = [105]
    history.runs.append(ready)
    resumed = collect(delivery, history, previous=[prior])
    assert resumed.runs[103].required_s is None and resumed.runs[104].required_s == 180


@pytest.fixture
def reporting_metadata():
    source = dict(
        id=44,
        repository={"full_name": REPO},
        event="schedule",
        head_branch="main",
        path=".github/workflows/ci-delivery.yml",
        status="completed",
        conclusion="success",
    )
    artifact = dict(created_at=END, expired=False, size_in_bytes=1, workflow_run={"id": 44})
    return artifact, source


@pytest.mark.parametrize("field", ["artifact", "source", "workflow_run", "repository"])
@pytest.mark.parametrize("shape", ["missing", "null", "array"])
def test_malformed_reporting_metadata_is_rejected(delivery, reporting_metadata, field, shape):
    artifact, source = reporting_metadata
    invalid = {"missing": {}, "null": None, "array": []}[shape]
    if field == "artifact":
        artifact = invalid
    elif field == "source":
        source = invalid
    else:
        parent = artifact if field == "workflow_run" else source
        if shape == "missing":
            del parent[field]
        else:
            parent[field] = invalid

    assert delivery.trusted_artifact(artifact, source, REPO, END) is False
    with pytest.raises(ValueError, match="^Rejected reporting archive$"):
        delivery.read_artifact(b"", artifact, source, REPO, END)


def test_bad_deflate_stream_has_a_fixed_archive_error(delivery, reporting_metadata):
    data = collect(delivery, History())
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("delivery.json", delivery.dump_slice(data))
    content = stream.getvalue()
    artifact, source = reporting_metadata
    artifact["size_in_bytes"] = len(content)
    assert delivery.read_artifact(content, artifact, source, REPO, END) == data
    broken = bytearray(content)
    broken[30 + len("delivery.json")] |= 6  # Reserved DEFLATE block type.
    with pytest.raises(ValueError, match="^Invalid reporting archive$"):
        delivery.read_artifact(bytes(broken), artifact, source, REPO, END)


def test_quota_recovery_matches_on_demand_across_landed_digests(delivery, capsys):
    history = burst(12)
    for i, run in enumerate(history.runs):
        blob = (ORIGINAL, UBUNTU, COMBINED, "9" * 40)[i % 4]
        run.update(workflow_id=398048547, head_sha=f"{i + 1:040x}")
        history.workflows[run["head_sha"]] = {"path": run["path"], "sha": blob}
        page = history.jobs[f"{run['id']}/1"]
        if blob == UBUNTU:
            page["jobs"].pop(1)
            page["total_count"] -= 1
        elif blob == COMBINED:
            page["jobs"][1]["name"] = "Candidate package history"

    history.remaining = 60
    partial = delivery.collect(delivery.Reader(ALLEGRO, history), START, END, cutoff=END)
    assert partial.gaps and partial.unfinished and history.remaining == 50
    saved = delivery.load_slice(delivery.dump_slice(partial), repository=ALLEGRO, cutoff=END)
    history.remaining = 1000
    weekly = delivery.collect(
        delivery.Reader(ALLEGRO, history), START, END, cutoff=END, previous=[saved, saved]
    )
    assert not weekly.gaps and not weekly.unfinished
    summary = delivery.report(weekly)
    assert {c["workflow"]: c["covered"] for c in summary["cohorts"]} == {
        ORIGINAL: 3,
        UBUNTU: 3,
        COMBINED: 3,
        "9" * 40: 0,
    }
    assert all(c["starts"] == 3 and c["provisional"] for c in summary["cohorts"])
    assert (
        delivery.main(
            ["--from", START, "--until", END, "--format", "json"],
            reader=delivery.Reader(ALLEGRO, history),
            cutoff=END,
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == json.loads(json.dumps(summary))


def test_cached_signals_are_refreshed_independently(delivery):
    history = History()
    prior = collect(delivery, history)
    history.checks["3" * 40]["check_runs"][0]["conclusion"] = "cancelled"
    assert collect(delivery, history, previous=[prior]).runs[104].required_s is None
    assert prior.runs[104].required_s == 180


def test_interrupted_refresh_never_reuses_a_stale_required_time(delivery):
    history = History()
    prior = collect(delivery, history)
    data = collect(delivery, history, limits={"limit": 1}, previous=[prior])
    assert data.gaps and data.runs[104].required_s is None
    assert data.runs[104].project_s == 120 and data.runs[104].exclusion == "sdd"


def test_same_second_occurrences_cannot_borrow_a_single_signal(delivery):
    history = History()
    history.runs[1]["created_at"] = history.runs[2]["created_at"]
    checks = history.checks["3" * 40]
    checks["check_runs"].pop(0)
    checks["total_count"] -= 1
    runs = collect(delivery, history).runs
    assert runs[103].required_s is runs[104].required_s is None


def test_duplicate_project_check_is_not_a_latency_sample(delivery):
    history = History()
    page = history.jobs["102/1"]
    project = next(j for j in page["jobs"] if j["name"] == "Project checks")
    page["jobs"].append(dict(project, id=9999))
    page["total_count"] += 1
    run = collect(delivery, history).runs[102]
    assert run.project_s is run.required_s is None and run.exclusion == "project"


def test_slice_rejects_untrusted_expired_or_malformed_records(delivery):
    data = collect(delivery, History())
    saved = delivery.dump_slice(data)
    assert b"check_run_url" not in saved and b"https:" not in saved
    assert delivery.load_slice(saved, repository=REPO, cutoff=END) == data
    for bad in (
        b"{}",
        saved + b"x",
        b"[" * 10000,
        saved.replace(b'"success"', b'"private"'),
        saved.replace(b'"native"', b'"private"'),
    ):
        with pytest.raises(ValueError):
            delivery.load_slice(bad, repository=REPO, cutoff=END)
    for repo, cutoff in [("other/repo", END), (REPO, START), (REPO, "2027-01-05T00:00:00Z")]:
        with pytest.raises(ValueError):
            delivery.load_slice(saved, repository=repo, cutoff=cutoff)


def test_slice_rejects_duplicate_phases_and_post_cutoff_clocks(delivery):
    data = collect(delivery, History())
    assert data.runs[103].attempts[1].jobs[3011].phases
    later = "2026-12-28T00:00:00Z"

    def mutated(change):
        values = json.loads(delivery.dump_slice(data))
        change(values["runs"]["103"])
        return json.dumps(values).encode()

    def duplicate(run):
        phases = run["attempts"]["1"]["jobs"]["3011"]["phases"]
        phases.append(dict(phases[0]))

    def future_job(run):
        run["attempts"]["1"]["jobs"]["3011"]["completed_at"] = "2026-12-21T00:00:01Z"

    def future_sdd(run):
        run["sdd_completed_at"] = "2026-12-21T00:00:01Z"

    assert delivery.load_slice(mutated(lambda run: None), repository=REPO, cutoff=later) == data
    for change in (duplicate, future_job, future_sdd):
        with pytest.raises(ValueError):
            delivery.load_slice(mutated(change), repository=REPO, cutoff=later)


def test_slice_rejects_duplicate_step_identity(delivery):
    data = collect(delivery, History())
    values = json.loads(delivery.dump_slice(data))
    steps = values["runs"]["101"]["attempts"]["1"]["jobs"]["1011"]["steps"]
    prepare = next(step for step in steps if step["id"] == "prepare")
    steps.append(dict(prepare))

    with pytest.raises(ValueError):
        delivery.load_slice(json.dumps(values).encode(), repository=REPO, cutoff=END)


def test_slice_durations_must_match_their_own_clocks(delivery):
    data = collect(delivery, History())
    job = data.runs[101].attempts[1].jobs[1011]
    assert job.execution_s and job.steps and job.steps[0].elapsed_ms == 60_000

    def mutated(change):
        values = json.loads(delivery.dump_slice(data))
        change(values["runs"]["101"]["attempts"]["1"]["jobs"]["1011"])
        return json.dumps(values).encode()

    def execution(row):
        row["execution_s"] = 3600

    def queue(row):
        row["queue_s"] = (row["queue_s"] or 0) + 600

    def unavailable(row):
        row["execution_s"] = None

    def step(row):
        row["steps"][0]["elapsed_ms"] += 3_600_000

    def hidden_step(row):
        row["steps"][0]["elapsed_ms"], row["steps"][0]["reason"] = None, "invalid"

    def escaping_step(row):
        row["steps"][0]["started_at"] = row["created_at"]

    restored = delivery.load_slice(mutated(lambda row: None), repository=REPO, cutoff=END)
    assert restored == data
    for change in (execution, queue, unavailable, step, hidden_step, escaping_step):
        with pytest.raises(ValueError):
            delivery.load_slice(mutated(change), repository=REPO, cutoff=END)


def test_slice_run_signals_must_match_a_fresh_reduction(delivery):
    data = collect(delivery, History())
    unavailable = deepcopy(data.runs[103])
    unavailable.sdd_completed_at = unavailable.sdd_conclusion = None
    delivery._signals(unavailable)
    assert (unavailable.exclusion, unavailable.required_s) == ("sdd", None)
    data.runs[103] = unavailable
    assert (data.runs[101].failure_source, data.runs[105].exclusion) == ("step", "cancelled")

    def mutated(key, **values):
        content = json.loads(delivery.dump_slice(data))
        content["runs"][key].update(values)
        return json.dumps(content).encode()

    restored = delivery.load_slice(mutated("102"), repository=REPO, cutoff=END)
    assert restored == data and restored.runs[103].exclusion == "sdd"
    for key, values in (
        ("102", {"project_s": 720.0}),
        ("102", {"required_s": 60.0}),
        ("102", {"exclusion": "project"}),
        ("102", {"first_failure_s": 30.0, "failure_source": "job"}),
        ("101", {"first_failure_s": 2990.0}),
        ("101", {"failure_source": "job"}),
        ("101", {"exclusion": None, "required_s": 2790.0}),
        ("103", {"exclusion": None, "required_s": 120.0}),
        ("105", {"exclusion": None}),
    ):
        with pytest.raises(ValueError):
            delivery.load_slice(mutated(key, **values), repository=REPO, cutoff=END)


@pytest.mark.parametrize(
    ("provider", "outcome", "latency"),
    [
        ("success", "success", 120),
        ("failure", "failure", 120),
        ("timed_out", "timed_out", 120),
        ("neutral", "neutral", None),
        ("stale", "stale", None),
        ("unrecognized", "unknown", None),
    ],
)
def test_run_conclusion_controls_signals_not_demand_or_first_failure(
    delivery, provider, outcome, latency
):
    history = History()
    raw = history.runs[3]
    history.runs = [raw]
    raw["conclusion"] = provider
    history.jobs["102/1"]["jobs"][0]["conclusion"] = "failure"
    data = collect(delivery, history)
    saved = delivery.dump_slice(data)
    restored = delivery.load_slice(saved, repository=REPO, cutoff=END)
    for snapshot in (data, restored):
        assert not snapshot.gaps
        run = snapshot.runs[102]
        assert run.conclusion == outcome
        assert (run.project_s, run.required_s) == (latency, latency)
        assert (run.first_failure_s, run.failure_source) == (70, "job")
        report = delivery.report(snapshot)
        assert report["demand"]["main"]["total_minutes"] > 0
        cohort = report["cohorts"][0]
        assert cohort["outcomes"] == {outcome: 1}
        assert (
            cohort["project_s"]["observations"]
            == cohort["required_s"]["observations"]
            == (int(latency is not None))
        )
        assert cohort["first_failure_s"]["observations"] == 1
    if latency is None:
        values = json.loads(saved)
        values["runs"]["102"].update(exclusion=None, project_s=120, required_s=120)
        with pytest.raises(ValueError, match="Invalid reporting slice"):
            delivery.load_slice(json.dumps(values).encode(), repository=REPO, cutoff=END)


def test_phase_longer_than_its_job_is_rejected_without_losing_provider_facts(delivery):
    history = History()
    notices = response("annotations_by_check")
    notice = json.loads(notices["3011"][0]["message"])
    notice["phases"][0]["elapsed_ms"] = 3_600_000
    notices["3011"][0]["message"] = json.dumps(notice)

    def read(path, params):
        if path == "check-runs/3011/annotations":
            history.remaining -= 1
            return notices["3011"], history.remaining
        return history(path, params)

    job = collect(delivery, read).runs[103].attempts[1].jobs[3011]
    assert (job.observation_reason, job.phases, job.cache) == ("invalid", [], "unknown")
    assert (job.execution_s, job.conclusion) == (60, "success")
    values = json.loads(delivery.dump_slice(collect(delivery, History())))
    values["runs"]["103"]["attempts"]["1"]["jobs"]["3011"]["phases"][0]["elapsed_ms"] = 61_001
    with pytest.raises(ValueError):
        delivery.load_slice(json.dumps(values).encode(), repository=REPO, cutoff=END)


def test_inventory_and_cohorts_are_revision_event_and_platform_specific(delivery):
    history = History()
    historical = collect(delivery, history, inventories={("a" * 40, "push"): delivery.BASELINE})
    assert "native:windows-2022" in historical.runs[102].required
    history.jobs["102/1"]["jobs"].pop(1)
    history.jobs["102/1"]["total_count"] -= 1
    ubuntu = tuple(leg for leg in delivery.BASELINE if "windows" not in leg)
    history.workflows["1" * 40] = {"sha": "c" * 40}
    current = collect(delivery, history, inventories={("c" * 40, "push"): ubuntu})
    assert current.runs[102].required == ubuntu and not current.runs[102].attempts[1].missing
    assert current.runs[101].required is None
    report = delivery.report(historical)
    assert {row["event"] for row in report["cohorts"]} >= {"pr-draft", "pr-ready", "main", "queue"}
    native = [row for row in report["jobs"] if row["job"] == "native" and row["event"] == "main"]
    assert {row["os"] for row in native} == {"windows-2022", "ubuntu-24.04"}
    assert all(row["execution_s"]["median"] == 60 for row in native)
    assert any(
        row["id"] == "audit" and row["duration_s"]["median"] == 20 for row in report["phases"]
    )


def test_demand_denominators_thresholds_cancellation_and_before_after(delivery):
    assert delivery.distribution(range(1, 31), 30)["median"] == 15.5
    assert delivery.distribution(range(1, 31), 30)["p95"] == 29
    assert delivery.distribution([1] * 50, 29)["provisional"]
    history = burst(30)
    inventory = {("a" * 40, "push"): delivery.BASELINE}
    data = collect(delivery, history, inventories=inventory)
    (cohort,) = delivery.report(data)["cohorts"]
    assert cohort["required_s"]["runs"] == 30 and not cohort["required_s"]["provisional"]
    history.runs[-1]["conclusion"] = "cancelled"
    data = collect(delivery, history, inventories=inventory)
    (cohort,) = delivery.report(data)["cohorts"]
    assert cohort["required_s"]["runs"] == 29 and cohort["required_s"]["provisional"]
    assert cohort["cancelled_share"] == pytest.approx(1 / 30)
    assert cohort["minutes"]["cancelled"] == pytest.approx(305 / 60)
    adoption = (datetime.fromisoformat(START) + timedelta(days=3)).astimezone(UTC).isoformat()
    periods = delivery.report(
        collect(delivery, History()), boundary=adoption.replace("+00:00", "Z")
    )["periods"]
    assert [p["starts"] for p in periods] == [5, 0]
    assert periods[0]["starts_per_day"] == pytest.approx(5 / 3)


def test_diagnostic_windows_runs_are_never_routine_evidence(delivery, capsys):
    history = History()
    for i, event in enumerate(("schedule", "workflow_dispatch"), 106):
        history.runs.append(
            dict(
                history.runs[3],
                id=i,
                event=event,
                workflow_id=35,
                path=".github/workflows/windows-validation.yml",
            )
        )
        windows = dict(
            history.jobs["102/1"]["jobs"][1],
            id=i * 10,
            run_id=i,
            name="Windows validation (windows-2022)",
        )
        history.jobs[f"{i}/1"] = {"jobs": [windows], "total_count": 1}
    data = collect(delivery, history)
    report = delivery.report(data)
    assert report["demand"]["main"]["starts"] == 1
    assert report["demand"]["pr"]["starts"] == 3
    assert not {106, 107}.intersection(data.runs)
    reader = delivery.Reader(REPO, history, workflow="windows-validation.yml")
    assert (
        delivery.main(
            ["--from", START, "--until", END, "--windows", "--format", "json"],
            reader=reader,
            cutoff=END,
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert set(report["demand"]) == {"scheduled", "manual"}
    assert "contents/.github/workflows/windows-validation.yml" in history.calls
    for event in ("scheduled", "manual"):
        (row,) = [j for j in report["jobs"] if j["event"] == event]
        assert row["os"] == "windows-2022" and row["execution_s"]["provisional"]
    assert all(r["exclusion"] == "diagnostic" and r["required"] is None for r in report["runs"])


def test_direct_command_refuses_before_credentials_or_network(delivery, monkeypatch, capsys):
    import http.client
    import os

    def forbidden(*args, **kwargs):
        pytest.fail("offline reader attempted provider access")

    monkeypatch.setattr(http.client.HTTPSConnection, "connect", forbidden)
    monkeypatch.setattr(delivery, "HTTPSConnection", forbidden, raising=False)
    original = os.environ.get

    def lookup(key, *args):
        if key in {"GH_TOKEN", "GITHUB_TOKEN"}:
            forbidden()
        return original(key, *args)

    monkeypatch.setattr(os.environ, "get", lookup)
    with pytest.raises(SystemExit) as error:
        delivery.main(["--from", START, "--until", END], cutoff=END)
    assert error.value.code == 2
    assert "offline source required" in capsys.readouterr().err
    with pytest.raises(TypeError):
        delivery.Reader(REPO)


def test_cli_window_json_markdown_and_failure_codes(delivery, capsys):
    args = ["--from", START, "--until", END, "--run", "104"]
    assert (
        delivery.main(
            args + ["--format", "json"], reader=delivery.Reader(REPO, History()), cutoff=END
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert [r["id"] for r in report["runs"]] == [104]
    assert report["cutoff"] == END and report["schema"] == 1
    assert delivery.main(args, reader=delivery.Reader(REPO, History()), cutoff=END) == 0
    text = capsys.readouterr().out
    assert text.index("Queue") < text.index("Phases") and "104" in text and "provisional" in text
    assert delivery.main(args, reader=delivery.Reader(REPO, History(), limit=1), cutoff=END) == 1
    with pytest.raises(SystemExit) as error:
        delivery.main(["--from", START, "--until", "2026-12-23T00:00:00Z"])
    assert error.value.code == 2
