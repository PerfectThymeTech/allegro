"""Untrusted delivery notices and best-effort local timing."""

import json
import os
import subprocess
import sys
import unittest
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

FIXTURES = Path(__file__).parent / "fixtures/ci_delivery"


def response(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def observe(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    import ci_observe

    return ci_observe


@pytest.fixture
def notice():
    return response("annotations_by_check")["3011"][0]


def test_round_trip_uses_only_single_line_allowlisted_fields(observe, notice):
    payload = json.loads(notice["message"])
    encoded = observe.encode(payload)
    assert len(encoded.encode()) <= observe.MAX_BYTES and "\n" not in encoded
    assert observe.decode([{"title": "unrelated"}, dict(notice, message=encoded)]) == payload
    assert observe.decode([]) is None
    assert observe.decode([notice, notice]) is None
    assert observe.decode([dict(notice, title="delivery-v2")]) is None
    assert observe.decode([dict(notice, annotation_level="warning")]) is None


def test_summary_and_notice_keep_probe_separate_and_cache_unknown(observe, notice):
    payload = json.loads(notice["message"])
    proof = dict(baseline_exit=0, broken_exit=1, restored_exit=0, fixture_cleaned=True)
    recorder = observe.Recorder()
    with recorder.phase("probe") as counts:
        counts.update(observe.probe_counts(proof))
    payload["phases"].extend(recorder.phases)
    payload["cache"] = observe.cache_state(None)
    summary = observe.summary(payload)
    assert "cache: unknown" in summary
    assert "test #1 | success | 30000 | 12/0/1" in summary
    assert "probe #1 | success" in summary and "2/1/0" in summary
    assert "expected failure" in summary
    assert observe.decode([dict(notice, message=observe.encode(payload))]) == payload
    for invalid in (dict(broken_exit=0), dict(restored_exit=False), dict(fixture_cleaned=False)):
        assert observe.probe_counts(proof | invalid) == {}
    for change in ({"cache": "secret"}, {"profile": "private"}, {"phases": [{"id": "raw"}]}):
        with pytest.raises(ValueError, match="^Invalid delivery notice$"):
            observe.summary(payload | change)


def test_unittest_harness_counts_do_not_disclose_tests_or_double_count(observe, notice):
    class Harness(unittest.TestCase):
        def test_ok(self):
            pass

        def test_skipped(self):
            self.skipTest("private reason")

        def test_failed(self):
            for i in range(2):
                with self.subTest(i=i):
                    self.fail("private assertion")

        def test_error(self):
            raise ValueError("private error")

    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(Harness).run(result)
    assert not result.wasSuccessful()
    counts = observe.harness_counts(result)
    assert counts == {"passed": 1, "failed": 2, "skipped": 1}
    payload = json.loads(notice["message"])
    phase = dict(id="harness", ordinal=1, elapsed_ms=130, outcome="failure", **counts)
    payload.update(job="harness", os="ubuntu-latest", phases=[phase])
    summary = observe.summary(payload)
    assert "harness #1 | failure | 130 | 1/2/1" in summary
    assert "private" not in summary + observe.encode(payload)
    result.stop()
    assert observe.harness_counts(result) == {}


def test_incomplete_phase_never_implies_zero_tests(observe, notice):
    payload = json.loads(notice["message"])
    payload["phases"] = [dict(id="tools", ordinal=1, elapsed_ms=14, outcome="cancelled")]
    assert "tools #1 | cancelled | 14 | unavailable" in observe.summary(payload)
    assert observe.cache_state([]) == "unknown"


@pytest.mark.parametrize(
    "message",
    [
        None,
        [],
        "{",
        "[]",
        "null",
        "{" * 1000,
        " " * 65536,
        '{"run":103,',
        '{"phases":[],',
        '{"extra":"private",',
    ],
)
def test_rejects_malformed_or_duplicate_fields(observe, notice, message):
    if isinstance(message, str) and message.endswith(","):
        message += notice["message"][1:]
    assert observe.decode([dict(notice, message=message)]) is None


def test_rejects_wire_only_violations(observe, notice):
    text = notice["message"]
    for message in (
        " " * observe.MAX_BYTES + text,
        text + "\n",
        text.replace("30000", "NaN"),
        text.replace("30000", "Infinity"),
        text.replace('"passed":12', '"passed":0,"passed":12'),
    ):
        assert observe.decode([dict(notice, message=message)]) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("run", 0),
        ("attempt", True),
        ("job", "../private"),
        ("os", "private"),
        ("event", "private"),
        ("action", "ready_for_review"),
        ("draft", 1),
        ("tested", "xyz"),
        ("tested", "3" * 40),
        ("head", "g" * 40),
        ("base", "1" * 39),
        ("cache", "hit\n"),
        ("cache", []),
        ("phases", {}),
        ("shadow", {"path": "private"}),
        ("phases.unknown", "private"),
        ("phases.id", "private"),
        ("phases.outcome", "private"),
        ("phases.ordinal", 0),
        ("phases.elapsed_ms", -1),
        ("phases.elapsed_ms", 1.0),
        ("phases.failed", True),
        ("phases.skipped", -1),
        ("phases.passed", 10**30),
    ],
)
def test_rejects_untrusted_values_on_both_sides(observe, notice, field, value, capsys):
    payload = json.loads(notice["message"])
    if field.startswith("phases."):
        payload["phases"][0][field.split(".")[1]] = value
    else:
        payload[field] = value
    assert observe.decode([dict(notice, message=json.dumps(payload))]) is None
    assert not observe.emit(payload, write=print)
    assert capsys.readouterr() == ("", "")


def test_rejects_partial_counts_duplicate_invocations_and_unbounded_lists(observe, notice):
    payload = json.loads(notice["message"])
    phase = payload["phases"][0]
    for phases in (
        [phase, phase],
        [{k: v for k, v in phase.items() if k != "failed"}],
        [dict(phase, ordinal=i + 1) for i in range(observe.MAX_PHASES + 1)],
    ):
        assert not observe.emit(dict(payload, phases=phases), write=print)


def test_monotonic_phase_counts_and_failed_command_are_preserved(observe, notice):
    clock = iter([100, 4000100, 5000100, 6000100])
    recorder = observe.Recorder(clock=lambda: next(clock))
    with recorder.phase("test") as counts:
        counts.update(passed=3, failed=0, skipped=1)
    with pytest.raises(SystemExit) as error, recorder.phase("test"):
        raise SystemExit(7)
    assert error.value.code == 7
    assert recorder.phases == [
        {
            "id": "test",
            "ordinal": 1,
            "elapsed_ms": 4,
            "outcome": "success",
            "passed": 3,
            "failed": 0,
            "skipped": 1,
        },
        {"id": "test", "ordinal": 2, "elapsed_ms": 1, "outcome": "failure"},
    ]
    written = []
    payload = dict(json.loads(notice["message"]), phases=recorder.phases)
    assert observe.emit(payload, write=written.append)
    assert written == ["::notice title=delivery-v1::" + observe.encode(payload)]


@pytest.mark.parametrize(("code", "outcome"), [(0, "success"), (None, "success"), (3, "failure")])
def test_system_exit_outcome_follows_its_exit_code(observe, code, outcome):
    recorder = observe.Recorder(clock=iter([0, 1_000_000]).__next__)
    with pytest.raises(SystemExit) as error, recorder.phase("test"):
        raise SystemExit(code)
    assert error.value.code == code
    assert [p["outcome"] for p in recorder.phases] == [outcome]


def test_clock_and_write_failures_do_not_change_work_or_leak_input(observe, notice, capsys):
    def broken(*args):
        raise OSError("private")

    recorder = observe.Recorder(clock=broken)
    with recorder.phase("test") as counts:
        counts.update(passed=1)
    with pytest.raises(RuntimeError, match="original"), recorder.phase("test"):
        raise RuntimeError("original")
    assert recorder.phases == []
    assert not observe.emit(json.loads(notice["message"]), write=broken)
    assert capsys.readouterr() == ("", "")


def test_failed_final_clock_and_invalid_counts_are_discarded(observe):
    times = iter([1, 2, 3])
    recorder = observe.Recorder(clock=lambda: next(times))
    with recorder.phase("test") as counts:
        counts.update(passed=2, failed=0, skipped=-1)
    with pytest.raises(RuntimeError, match="original"), recorder.phase("test"):
        raise RuntimeError("original")
    assert recorder.phases == []


def test_oversized_encoding_and_incompatible_phase_do_not_emit(observe, notice):
    payload = json.loads(notice["message"])
    phase = payload["phases"][0]
    payload["phases"] = [
        dict(phase, ordinal=i + 1, passed=10**9, skipped=10**9, failed=10**9, outcome="failure")
        for i in range(observe.MAX_PHASES)
    ]
    with pytest.raises(ValueError, match="Oversized"):
        observe.encode(payload)
    assert not observe.emit(dict(payload, phases=[dict(phase, id="terraform")]), write=print)


def joined(number, annotations, **options):
    import ci_delivery

    raw = next(r for r in response("runs")["workflow_runs"] if r["id"] == number)
    jobs = options.pop("jobs", response("jobs_by_attempt")[f"{number}/1"]["jobs"])
    return ci_delivery.normalize_run(
        raw, {1: jobs}, repository="example/fixture", annotations=annotations, **options
    )


def test_check_bound_identity_separates_draft_ready_and_nested_steps(observe):
    annotations = {int(k): v for k, v in response("annotations_by_check").items()}
    draft, ready = (joined(n, annotations) for n in (103, 104))
    assert draft.tested == ready.tested == "4" * 40
    assert draft.head == ready.head == "3" * 40
    assert draft.draft is True and draft.action == "opened" and draft.event_class == "pr-draft"
    assert ready.draft is False and ready.event_class == "pr-ready"
    assert ready.action == "ready_for_review" and ready.candidate_reason is None
    assert draft.attempts[1].jobs[3011].cache == "hit"
    assert draft.attempts[1].jobs[3012].cache == "unknown"
    ubuntu = joined(101, annotations).attempts[1].jobs[1011]
    assert ubuntu.steps[1].elapsed_ms == 900000
    assert ubuntu.phases[0]["passed"] == 12 and ubuntu.execution_s == 1036
    assert ubuntu.cache == "miss" and ubuntu.observation_reason is None


@pytest.mark.parametrize(
    "change",
    [
        {"run": 104},
        {"attempt": 2},
        {"os": "windows-2022"},
        {"job": "images"},
        {"head": "9" * 40},
        {"base": "8" * 40},
        {"tested": "7" * 40},
        {"event": "merge_group", "action": "checks_requested"},
    ],
)
def test_reject_mismatches_without_dropping_provider_facts(observe, notice, change):
    notice["message"] = json.dumps(json.loads(notice["message"]) | change)
    run = joined(103, {3011: [notice]}, tested="4" * 40)
    job = run.attempts[1].jobs[3011]
    assert job.observation_reason == "invalid" and job.phases == []
    assert job.cache == "unknown" and job.execution_s == 60 and job.conclusion == "success"
    assert run.draft is None and run.tested == "4" * 40


def test_wrong_check_id_and_duplicate_notices_cannot_supply_candidate(observe, notice):
    for annotations in ({3012: [notice]}, {3011: [notice, notice]}):
        run = joined(103, annotations)
        assert run.tested is None and run.draft is None
        assert run.attempts[1].jobs[3011].phases == []


@pytest.mark.parametrize("duplicate_check", [True, False])
def test_conflicting_check_or_candidate_identity_rejects_both(observe, notice, duplicate_check):
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    url = jobs[0]["check_run_url"]
    jobs[1]["check_run_url"] = url if duplicate_check else url.replace("3011", "3012")
    other = dict(json.loads(notice["message"]), os="windows-2022", tested="9" * 40)
    annotations = {3011: [notice], 3012: [dict(notice, message=json.dumps(other))]}
    run = joined(103, annotations, jobs=jobs)
    assert run.tested is None and run.draft is None
    for job_id in (3011, 3012):
        job = run.attempts[1].jobs[job_id]
        assert job.observation_reason == "invalid" and job.cache == "unknown"
        assert job.execution_s == 60


def test_check_id_is_not_the_job_id_and_foreign_urls_are_ignored(observe, notice):
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    jobs[0]["check_run_url"] = "https://api.github.com/repos/example/fixture/check-runs/600"
    assert joined(103, {600: [notice]}, jobs=jobs).draft is True
    jobs[0]["check_run_url"] = "https://api.github.com/repos/other/fixture/check-runs/600"
    assert joined(103, {600: [notice]}, jobs=jobs).draft is None


def test_pytest_outcomes_count_each_item_once_including_setup_and_teardown(observe):
    counts = observe.TestCounts()
    for item, stage, result in [
        ("one", "setup", "passed"),
        ("one", "call", "passed"),
        ("one", "teardown", "failed"),
        ("two", "setup", "skipped"),
        ("two", "teardown", "passed"),
        ("three", "call", "passed"),
        ("four", "setup", "failed"),
    ]:
        counts.pytest_runtest_logreport(SimpleNamespace(nodeid=item, when=stage, outcome=result))
    assert counts.totals() == {"passed": 1, "failed": 2, "skipped": 1}


def test_inherited_directory_does_not_enable_observation(observe, tmp_path, monkeypatch):
    import ci

    monkeypatch.setenv("CI_DELIVERY_DIR", str(tmp_path))
    monkeypatch.delenv("CI_DELIVERY_COUNTS", raising=False)
    expected = ci.environment()
    seen = []
    monkeypatch.setattr(ci.subprocess, "run", lambda *args, **kw: seen.append(kw["env"]))
    ci.run("uv", "run", "--directory", "code/backend", "pytest")
    assert not list(tmp_path.iterdir())
    assert len(seen) == 1
    if seen[0] != expected:
        pytest.fail("delivery changed child environment", pytrace=False)


def test_existing_pytest_invocation_records_only_counts(observe, tmp_path):
    phase = "tools"
    script = """
import json, pytest, sys
from ci_observe import TestCounts
counts = TestCounts()
result = pytest.main(sys.argv[2:], plugins=[counts])
with open(sys.argv[1], 'x', encoding='ascii') as sink:
    json.dump(counts.totals(), sink)
sys.exit(result)
"""
    with observe.observe_counts(phase, tmp_path) as sink:
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                script,
                str(sink),
                "-q",
                "-p",
                "no:cacheprovider",
                str(Path(__file__).with_name("test_run_pester.py")),
                "-k",
                "test_a_missing_powershell_fails_without_claiming_success",
            ],
            env=os.environ | {"PYTHONPATH": str(Path(observe.__file__).parent)},
            capture_output=True,
            timeout=30,
        )
    assert result.returncode == 0, result.stderr
    assert not sink.exists()
    (row,) = observe.read_phases(tmp_path)
    assert row["id"] == phase and row["outcome"] == "success"
    assert row["passed"] == 1 and row["skipped"] == row["failed"] == 0
    assert "test_run_pester" not in json.dumps(row)


def test_full_invocations_are_unchanged_and_observation_survives_failure(
    observe, tmp_path, monkeypatch
):
    import ci

    monkeypatch.delenv("CI_DELIVERY_COUNTS", raising=False)
    monkeypatch.setattr(ci, "management_workspace", lambda: nullcontext(tmp_path))
    calls = []

    def run(command, *, cwd, env, check, timeout):
        assert check and timeout == 1800
        assert "CI_DELIVERY_COUNTS" not in env
        if "pytest" in command:
            phase = "backend" if "code/backend" in command else "journey"
            with observe.local_phase(phase, tmp_path):
                calls.append(command)
        else:
            calls.append(command)

    @contextmanager
    def spawn(command, *, cwd, env):
        assert cwd == tmp_path / "code/management"
        tests = "pytest" in command
        assert "CI_DELIVERY_COUNTS" not in env
        if tests:
            assert "-p no:cacheprovider -p pytest_summary" in env["PYTEST_ADDOPTS"]
            assert "ci_observe" not in env.get("PYTEST_PLUGINS", "").split(",")
        calls.append(command)
        yield SimpleNamespace(wait=lambda timeout: 7 if tests else 0), ci.ChildOutput()

    management = ci.management

    def observed_management(*commands, snapshot=None):
        assert snapshot is None
        with observe.local_phase("management", tmp_path):
            management(*commands, snapshot=snapshot)

    monkeypatch.setattr(ci, "management", observed_management)
    monkeypatch.setattr(ci.subprocess, "run", run)
    monkeypatch.setattr(ci, "owned_process", spawn)
    monkeypatch.setattr(sys, "argv", ["ci.py", "test"])
    with pytest.raises(SystemExit, match="^management_pytest_failed:unclassified$"):
        ci.main()
    monkeypatch.setattr(sys, "argv", ["ci.py", "e2e"])
    ci.main()
    backend, journey = [
        (
            "uv",
            "run",
            "--directory",
            f"code/{p}",
            "--locked",
            "python",
            "-m",
            "pytest",
            "-q",
            "--tb=short",
        )
        for p in ("backend", "e2e")
    ]
    python = str(ci.project_python("management"))
    assert calls == [
        backend,
        ("uv", "lock", "--check", "--offline", "--project", "code/management"),
        [python, "-m", "reflex", "init", "--no-agents"],
        [python, "-m", "pytest", "-q", "--tb=short"],
        journey,
    ]
    assert [(p["id"], p["outcome"]) for p in observe.read_phases(tmp_path)] == [
        ("backend", "success"),
        ("management", "failure"),
        ("journey", "success"),
    ]


def test_disabled_or_broken_recording_preserves_pytest_exit(observe, tmp_path):
    with observe.observe_counts("management", None) as sink:
        assert sink is None
    path = tmp_path / "file"
    path.touch()
    with (
        pytest.raises(subprocess.CalledProcessError) as exc,
        observe.observe_counts("management", path) as sink,
    ):
        assert sink is None
        raise subprocess.CalledProcessError(5, ["pytest"])
    assert exc.value.returncode == 5 and path.read_bytes() == b""


@pytest.mark.parametrize(
    "content",
    [
        b'{"passed":1,"failed":0}',
        b'{"passed":1,"failed":0,"skipped":false}',
        b'{"passed":1,"failed":0,"skipped":0,"passed":2}',
        b'{"passed":1,"failed":0,"skipped":0,"profile":"private"}',
        b" " * 257,
    ],
)
def test_invalid_child_totals_are_removed_without_hiding_interruption(observe, tmp_path, content):
    with pytest.raises(KeyboardInterrupt), observe.observe_counts("tools", tmp_path) as sink:
        sink.write_bytes(content)
        raise KeyboardInterrupt
    assert not sink.exists()
    (row,) = observe.read_phases(tmp_path)
    assert row["outcome"] == "failure" and not observe.COUNTERS.intersection(row)


@pytest.mark.parametrize("os_name", ["ubuntu-24.04", "windows-2022"])
def test_producer_missing_vs_interrupted_and_cache_evidence(observe, os_name):
    assert observe.cache_state("true") == "hit"
    assert observe.cache_state("false") == "miss"
    assert observe.cache_state("") == "unknown"
    assert observe.cache_state(None) == "unknown"
    assert observe.cache_state(None, enabled=False) == "not-applicable"
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    job = next(j for j in jobs if os_name in j["name"])
    job["steps"] = [{"name": "Summarize delivery", "conclusion": "success"}]
    completed = joined(103, {}, jobs=jobs).attempts[1].jobs[job["id"]]
    assert completed.observation_reason == "missing"
    job.update(completed_at=None, conclusion="cancelled")
    job["steps"] = []
    interrupted = joined(103, {}, jobs=jobs).attempts[1].jobs[job["id"]]
    assert interrupted.observation_reason == "interrupted"


def test_optional_profile_does_not_duplicate_counts_or_elapsed_time(observe, tmp_path):
    with observe.local_phase("management", tmp_path) as counts:
        counts.update(passed=5, failed=0, skipped=0)
    original = observe.read_phases(tmp_path)
    assert len(original) == 1 and original[0]["passed"] == 5
    (tmp_path / "management-profile-v1.json").write_text(json.dumps(original))
    assert observe.read_phases(tmp_path) == original


def test_tools_phase_cleanup_preserves_original_error_and_ordinal(observe, tmp_path):
    with observe.local_phase("build", tmp_path):
        pass
    with pytest.raises(RuntimeError, match="original"), observe.local_phase("build", tmp_path):
        raise RuntimeError("original")
    assert [(p["ordinal"], p["outcome"]) for p in observe.read_phases(tmp_path)] == [
        (1, "success"),
        (2, "failure"),
    ]


def test_pester_counts_do_not_replace_process_status(observe, tmp_path, monkeypatch):
    import run_pester

    monkeypatch.setattr(run_pester.shutil, "which", lambda _: "pwsh")

    def run(command, *, cwd, check, timeout):
        assert not check and timeout == 900 and "$c.Run.Exit = $true" in command[-1]
        assert command[-1].count("Invoke-Pester") == 1
        sink.write_text('{"passed":8,"failed":1,"skipped":2}')
        return SimpleNamespace(returncode=7)

    monkeypatch.setattr(run_pester.subprocess, "run", run)
    with pytest.raises(SystemExit) as exc, observe.observe_counts("pester", tmp_path) as sink:
        raise SystemExit(run_pester.main(tmp_path))
    assert exc.value.code == 7
    (row,) = observe.read_phases(tmp_path)
    assert (row["id"], row["passed"], row["failed"], row["skipped"], row["outcome"]) == (
        "pester",
        8,
        1,
        2,
        "failure",
    )
    assert not list(tmp_path.glob("counts-*"))


def test_terraform_keeps_validated_test_total_separate_from_scan_failure(
    observe, tmp_path, monkeypatch
):
    import verify_terraform as tf

    monkeypatch.setattr(tf, "require_toolchain", lambda: Path("terraform"))
    monkeypatch.setattr(tf, "environment_findings", lambda: [])
    summary = dict(status="pass", passed=2, failed=0, skipped=0, errored=0)
    output = json.dumps(dict(type="test_summary", test_summary=summary))
    monkeypatch.setattr(tf, "execute", lambda *a, **kw: SimpleNamespace(stdout=output))

    temporary = tf.tempfile.TemporaryDirectory
    native_test_count = tf.native_test_count
    totals = []

    def count(text):
        total = native_test_count(text)
        totals.append(total)
        return total

    @contextmanager
    def workspace(**kwargs):
        with observe.local_phase("terraform", tmp_path) as counts, temporary(**kwargs) as directory:
            yield directory
            counts.update(passed=sum(totals), failed=0, skipped=0)

    def fail():
        with observe.local_phase("scan", tmp_path):
            raise RuntimeError("scan failed")

    monkeypatch.setattr(tf, "native_test_count", count)
    monkeypatch.setattr(tf.tempfile, "TemporaryDirectory", workspace)
    monkeypatch.setattr(tf, "scan_configuration", fail)
    with pytest.raises(RuntimeError, match="scan failed"):
        tf.check()
    tests, scan = observe.read_phases(tmp_path)
    assert tests["passed"] == 2 * (len(tf.ROOTS) + len(tf.modules()))
    assert tests["failed"] == tests["skipped"] == 0
    assert scan["id"] == "scan" and scan["outcome"] == "failure" and "passed" not in scan
