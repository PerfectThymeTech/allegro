"""Synthetic management profiles for contract tests, never benchmark evidence."""

import json
import os
import re
import runpy
import subprocess
import sys
from contextlib import contextmanager
from copy import deepcopy
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import pytest


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock():
    return FakeClock()


def _phase(name, seconds, outcome="passed"):
    return {"name": name, "seconds": seconds, "outcome": outcome}


def _profile(clock, platform, kind, *, interrupted=False):
    def measure(name, seconds):
        start = clock()
        clock.advance(seconds)
        return _phase(name, clock() - start)

    export = measure("export", 8)
    start = clock()
    host = [
        measure("compile", 4 if platform == "windows" else 2),
        measure("readiness", 1),
        measure("browser_startup", 1),
    ]
    setup = _phase("setup", clock() - start)
    if interrupted:
        call = _phase("call", None, "incomplete")
        teardown = _phase("teardown", None, "not_run")
    else:
        call = measure("call", 2)
        cleanup_start = clock()
        host.append(measure("cleanup", 1))
        teardown = _phase("teardown", clock() - cleanup_start)

    module = "code/management/tests/browser/test_synthetic.py"
    elapsed = clock() - start
    outcome = "incomplete" if interrupted else "passed"
    test = {
        "id": f"{module}::test_open",
        "seconds": None if interrupted else elapsed,
        "outcome": outcome,
        "phases": [setup, call, teardown],
    }
    return {
        "run_id": "1" if kind == "warm" else "2",
        "attempt": 1,
        "platform": platform,
        "kind": kind,
        "outcome": outcome,
        "suite_seconds": elapsed,
        "phases": [export],
        "modules": [{"module": module, "seconds": elapsed, "tests": [test], "phases": host}],
    }


@pytest.fixture(params=["warm", "cold"])
def kind(request):
    return request.param


@pytest.fixture
def paired_runs(clock, kind):
    return _profile(clock, "windows", kind), _profile(clock, "ubuntu", kind)


@pytest.fixture(params=["windows", "ubuntu"])
def interrupted_run(request, clock, kind):
    return _profile(clock, request.param, kind, interrupted=True)


def test_paired_runs_count_nested_work_once_and_exclude_export(paired_runs, kind):
    windows, ubuntu = paired_runs
    assert windows["kind"] == ubuntu["kind"] == kind
    assert windows["run_id"] == ubuntu["run_id"]
    assert windows["attempt"] == ubuntu["attempt"]
    assert windows["modules"][0]["tests"][0]["id"] == ubuntu["modules"][0]["tests"][0]["id"]
    for run, expected in ((windows, 9), (ubuntu, 7)):
        module = run["modules"][0]
        test = module["tests"][0]
        assert run["phases"] == [_phase("export", 8)]
        assert run["suite_seconds"] == module["seconds"] == test["seconds"] == expected
        assert sum(phase["seconds"] for phase in test["phases"]) == expected
        setup, _, teardown = test["phases"]
        assert sum(phase["seconds"] for phase in module["phases"]) == (
            setup["seconds"] + teardown["seconds"]
        )


def test_interruption_preserves_completed_setup_only(interrupted_run):
    module = interrupted_run["modules"][0]
    setup_seconds = 6 if interrupted_run["platform"] == "windows" else 4
    assert interrupted_run["outcome"] == "incomplete"
    assert module["tests"][0]["phases"] == [
        _phase("setup", setup_seconds),
        _phase("call", None, "incomplete"),
        _phase("teardown", None, "not_run"),
    ]
    assert [phase["name"] for phase in module["phases"]] == [
        "compile",
        "readiness",
        "browser_startup",
    ]


@pytest.fixture
def profile(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import management_profile

    return management_profile


@pytest.fixture
def run(clock):
    return _profile(clock, "windows", "warm")


@pytest.mark.parametrize(
    ("dependency", "frontend", "expected"),
    [
        (True, True, "warm"),
        (False, False, "cold"),
        (True, False, "mixed-dependency-only"),
        (False, True, "mixed-frontend-only"),
        (None, True, "unknown"),
        (False, None, "unknown"),
        ("false", True, "unknown"),
        (1, 0, "unknown"),
    ],
)
def test_only_verified_cache_signals_count(profile, dependency, frontend, expected):
    assert profile.run_kind(dependency, frontend) == expected


def test_checkpoints_round_trip_without_losing_repeated_spans(
    profile, paired_runs, interrupted_run, tmp_path
):
    path = tmp_path / "results" / "profile.json"
    for run in (interrupted_run, *paired_runs):
        run["modules"][0]["phases"].append(_phase("compile", 0))
        profile.write_checkpoint(path, run)
        assert profile.read_profile(path) == run
        assert list(path.parent.iterdir()) == [path]


def test_failed_and_unstarted_work_is_representable(profile, run):
    run.update(
        outcome="failed", suite_seconds=None, modules=[], phases=[_phase("export", 2, "error")]
    )
    profile.validate(run)
    run.update(outcome="incomplete", phases=[_phase("export", None, "incomplete")])
    profile.validate(run)


def test_failed_setup_does_not_invent_a_call(profile, run):
    run["outcome"] = "failed"
    module = run["modules"][0]
    module["phases"][1]["outcome"] = "timeout"
    test = module["tests"][0]
    test["outcome"] = "error"
    test["phases"][0]["outcome"] = "error"
    test["phases"][1] = _phase("call", None, "not_run")
    test["phases"][2]["outcome"] = "error"
    profile.validate(run)


def test_collection_checkpoint_keeps_untouched_slots_distinct_from_zero(profile, run):
    run.update(outcome="incomplete", suite_seconds=None)
    module = run["modules"][0]
    module.update(seconds=None, phases=[])
    test = module["tests"][0]
    test.update(seconds=None, outcome="not_run")
    for phase in test["phases"]:
        phase.update(seconds=None, outcome="not_run")
    profile.validate(run)
    test["phases"][0]["seconds"] = 0
    with pytest.raises(profile.ProfileError):
        profile.validate(run)


@pytest.mark.parametrize("level", ["run", "module", "test", "phase"])
@pytest.mark.parametrize("bad", [-1, True, "0", None, float("inf"), float("nan"), 10**400])
def test_every_elapsed_time_requires_a_finite_nonnegative_number(profile, run, level, bad):
    module = run["modules"][0]
    test = module["tests"][0]
    record = {"run": run, "module": module, "test": test, "phase": test["phases"][0]}[level]
    record["suite_seconds" if level == "run" else "seconds"] = bad
    with pytest.raises(profile.ProfileError):
        profile.validate(run)


@pytest.mark.parametrize("mutation", ["extra", "missing"])
def test_schema_is_closed_at_every_level(profile, run, mutation, tmp_path, capsys):
    module = run["modules"][0]
    test = module["tests"][0]
    for record in (run, module, test, *run["phases"], *module["phases"], *test["phases"]):
        original = record.copy()
        if mutation == "extra":
            record["fixture"] = "private sample"
        else:
            record.pop(next(iter(record)))
        with pytest.raises(profile.ProfileError, match="^invalid_profile$"):
            profile.write_checkpoint(tmp_path / "profile.json", run)
        record.clear()
        record.update(original)
    assert not list(tmp_path.iterdir())
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("location", "value"),
    [
        (("run_id",), "job|[link](https://example.invalid)"),
        (("attempt",), True),
        (("attempt",), 0),
        (("platform",), "windows\n## injected"),
        (("kind",), "mixed"),
        (("outcome",), "skipped"),
        (("modules",), {}),
        (("modules",), []),
        (("phases",), []),
        (("phases", 0, "name"), "cleanup"),
        (("phases", 0, "outcome"), "error"),
        (("modules", 0, "module"), "../test_private.py"),
        (("modules", 0, "tests"), []),
        (("modules", 0, "phases", 0, "name"), "export"),
        (("modules", 0, "phases", 0, "outcome"), "timeout"),
        (("modules", 0, "tests", 0, "id"), "code/management/tests/unit/test_other.py::test_x"),
        (("modules", 0, "tests", 0, "outcome"), "failed"),
        (("modules", 0, "tests", 0, "outcome"), ["passed"]),
        (("modules", 0, "tests", 0, "phases", 1, "name"), "setup"),
        (("modules", 0, "tests", 0, "phases", 1, "outcome"), "not_run"),
        (("modules", 0, "tests", 0, "phases", 1, "outcome"), "skipped"),
    ],
)
def test_reject_malformed_or_misplaced_fields(profile, run, location, value):
    record = run
    for key in location[:-1]:
        record = record[key]
    record[location[-1]] = value
    with pytest.raises(profile.ProfileError):
        profile.validate(run)


def test_duplicate_keys_and_records_are_not_collapsed(profile, run, tmp_path):
    path = tmp_path / "profile.json"
    text = json.dumps(run)
    for key in ("attempt", "seconds"):
        path.write_text(text.replace(f'"{key}":', f'"{key}": 1, "{key}":', 1), encoding="utf-8")
        with pytest.raises(profile.ProfileError):
            profile.read_profile(path)
    for records in (run["modules"], run["phases"], run["modules"][0]["tests"]):
        records.append(records[0])
        with pytest.raises(profile.ProfileError):
            profile.validate(run)
        records.pop()


def test_malformed_and_mismatched_checkpoints_fail_closed(profile, run, tmp_path):
    path = tmp_path / "profile.json"
    for data in (b'{"private":', b"\xff", b"null", b"[]"):
        path.write_bytes(data)
        with pytest.raises(profile.ProfileError, match="^invalid_profile$"):
            profile.read_profile(path)
    profile.write_checkpoint(path, run)
    assert profile.read_profile(path, expected=("1", 1, "windows")) == run
    for key in (("2", 1, "windows"), ("1", 2, "windows"), ("1", 1, "ubuntu")):
        with pytest.raises(profile.ProfileError, match="^profile_mismatch$"):
            profile.read_profile(path, expected=key)


@pytest.mark.parametrize(
    "node",
    [
        "/tmp/tests/test_private.py::test_x",
        r"C:\private\tests\test_private.py::test_x",
        "tests/../test_private.py::test_x",
        "tests/unit/test_x.py::test_x|`hidden`",
        "tests/unit/test_x.py::test_x\n<!-- hidden -->",
        "tests/unit/test_x.py::test_x[unclosed",
    ],
)
def test_unsafe_node_ids_are_never_echoed(profile, node):
    with pytest.raises(profile.ProfileError, match="^invalid_profile$"):
        profile.safe_test_id(node)


def test_parameters_are_opaque_stable_and_distinct(profile, run, tmp_path, capsys):
    module = run["modules"][0]
    test = module["tests"][0]
    base = "tests/browser/test_synthetic.py::TestPage::test_open"
    canonical = module["module"] + "::TestPage::test_open"
    assert profile.safe_test_id(base) == canonical
    payload = (
        "[caller sample|`fixture` <img> https://example.invalid:49151 "
        "/tmp/private.pem -----BEGIN CERTIFICATE----- sample-token sample-credentials]"
    )
    safe = profile.safe_test_id(base + payload)
    assert re.fullmatch(re.escape(canonical) + r"#[0-9a-f]{64}", safe)
    assert safe == profile.safe_test_id(base.replace("/", "\\") + payload)
    assert safe != profile.safe_test_id(base + "[other]")
    assert safe.split("#")[1] != profile.safe_test_id(base + "_other" + payload).split("#")[1]
    path = tmp_path / "profile.json"
    test["id"] = safe
    profile.write_checkpoint(path, run)
    assert json.loads(path.read_text(encoding="utf-8")) == run
    test["id"] = canonical + payload
    with pytest.raises(profile.ProfileError, match="^invalid_profile$"):
        profile.write_checkpoint(path, run)
    assert profile.read_profile(path)["modules"][0]["tests"][0]["id"] == safe
    assert capsys.readouterr() == ("", "")


def test_failed_replace_preserves_last_checkpoint(profile, interrupted_run, tmp_path, monkeypatch):
    path = tmp_path / "profile.json"
    profile.write_checkpoint(path, interrupted_run)

    def fail_replace(source, target):
        assert source.parent == target.parent == tmp_path
        assert source != target == path
        assert profile.read_profile(source)["suite_seconds"] == 10
        raise OSError("private path")

    monkeypatch.setattr(Path, "replace", fail_replace)
    interrupted_run["suite_seconds"] = 10
    with pytest.raises(profile.ProfileError, match="^profile_write_failed$"):
        profile.write_checkpoint(path, interrupted_run)
    assert profile.read_profile(path)["suite_seconds"] != 10
    assert list(tmp_path.iterdir()) == [path]


@pytest.fixture
def native_cli(profile, tmp_path, monkeypatch):
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", "--template="], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".local/\ntest-results/\n")
    lock = tmp_path / "code/management/reflex.lock/bun.lock"
    lock.parent.mkdir(parents=True)
    lock.write_bytes(b"reviewed")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv(
        "GITHUB_WORKFLOW_REF", "owner/repo/.github/workflows/windows-validation.yml@refs/heads/main"
    )
    monkeypatch.setenv("GITHUB_WORKFLOW", "Windows validation")
    monkeypatch.setenv("GITHUB_JOB", "windows")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("RUNNER_OS", "Windows")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    path = tmp_path / "code/management/test-results/management-profile-v1.json"

    def invoke(command):
        monkeypatch.setattr(sys, "argv", ["ci.py", command])
        ci.main()

    return ci, invoke, path


@pytest.fixture
def native(native_cli, profile, monkeypatch):
    ci, invoke, path = native_cli
    commands = []

    def execute(*args):
        commands.append(args)

    @contextmanager
    def owned(command, *, cwd, env):
        commands.append(tuple(command[1:]))
        assert cwd.is_relative_to(ci.ROOT / "code/.local")
        assert Path(command[0]) == ci.project_python("management")
        assert Path(env["REFLEX_WEB_WORKDIR"]) == cwd / ".web"
        assert "CALLER_EDITOR_TEST_FIXTURE" not in env
        assert (cwd / "reflex.lock/bun.lock").read_bytes() == b"reviewed"
        child = cwd / "test-results" / path.name
        if "pytest" in command:
            assert "-p no:cacheprovider -p pytest_summary" in env["PYTEST_ADDOPTS"]
        if "--output=test-results/playwright" in command:
            assert "pytest" in command
            current = profile.read_profile(child)
            assert env["ALLEGRO_MANAGEMENT_PROFILE"] == current["run_id"] + ":1:local"
            assert current["run_id"].startswith("local-") and current["platform"] == "local"
            assert current["phases"][0]["outcome"] == "passed"
            assert current["modules"] == [] and current["outcome"] == "incomplete"
            current.update(
                modules=_profile(FakeClock(), "windows", "warm")["modules"],
                suite_seconds=9,
                outcome="passed",
            )
            profile.write_checkpoint(child, current)
        else:
            assert "ALLEGRO_MANAGEMENT_PROFILE" not in env
            assert not child.exists()
        yield SimpleNamespace(wait=lambda **kwargs: 0), ci.ChildOutput()

    monkeypatch.setattr(ci, "run", execute)
    monkeypatch.setattr(ci, "owned_process", owned)
    return ci, invoke, path, commands


@pytest.mark.parametrize(
    ("platform", "event"),
    [
        ("windows", "schedule"),
        ("windows", "workflow_dispatch"),
        ("ubuntu", "pull_request"),
        ("ubuntu", "merge_group"),
        ("ubuntu", "push"),
        ("ubuntu", "workflow_dispatch"),
    ],
)
def test_validation_profile_preserves_v1_and_unsplit_commands(
    native, profile, monkeypatch, platform, event
):
    ci, invoke, path, commands = native
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    if platform == "ubuntu":
        monkeypatch.setenv("GITHUB_WORKFLOW", "Foundation CI")
        monkeypatch.setenv(
            "GITHUB_WORKFLOW_REF", "owner/repo/.github/workflows/ci.yml@refs/heads/main"
        )
        monkeypatch.setenv("GITHUB_JOB", "native")
        monkeypatch.setenv("RUNNER_OS", "Linux")
    elif event == "workflow_dispatch":
        monkeypatch.setenv(
            "GITHUB_WORKFLOW_REF",
            "owner/repo/.github/workflows/windows-validation.yml@refs/heads/topic",
        )
    monkeypatch.delenv("ALLEGRO_DEPENDENCY_CACHE_HIT", raising=False)
    monkeypatch.delenv("ALLEGRO_FRONTEND_CACHE_HIT", raising=False)
    assert ci._profile_key("test") == ("42", 2, platform)
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", "42:2:" + platform)
    stale = _profile(FakeClock(), platform, "unknown")
    stale.update(run_id="42", attempt=2)
    profile.write_checkpoint(path, stale)
    before = path.read_bytes()
    invoke("frontend")
    invoke("test")
    assert path.read_bytes() == before
    assert profile.read_profile(path, expected=("42", 2, platform)) == stale
    assert not path.with_suffix(".md").exists() and not (ci.ROOT / "summary").exists()
    _assert_unsplit_commands(commands)


@pytest.mark.parametrize(
    "changes",
    [
        {"GITHUB_ACTIONS": "false"},
        {"GITHUB_EVENT_NAME": "pull_request"},
        {"GITHUB_EVENT_NAME": "push"},
        {"GITHUB_EVENT_NAME": "merge_group"},
        {"GITHUB_EVENT_NAME": ""},
        {"GITHUB_JOB": "native"},
        {"GITHUB_JOB": "images"},
        {"RUNNER_OS": "Linux"},
        {"RUNNER_OS": "macOS"},
        {"GITHUB_WORKFLOW_REF": "owner/repo/.github/workflows/other.yml@refs/heads/main"},
        {"GITHUB_WORKFLOW_REF": "a/b/.github/workflows/windows-validation.yml@refs/heads/main"},
        {"GITHUB_WORKFLOW_REF": ""},
        {"GITHUB_WORKFLOW": "Foundation CI"},
        {"GITHUB_JOB": "native", "RUNNER_OS": "Linux", "GITHUB_EVENT_NAME": "workflow_dispatch"},
        {
            "GITHUB_WORKFLOW": "Foundation CI",
            "GITHUB_WORKFLOW_REF": "owner/repo/.github/workflows/ci.yml@refs/heads/main",
            "GITHUB_JOB": "native",
            "RUNNER_OS": "Linux",
        },
        {
            "GITHUB_WORKFLOW": "Foundation CI",
            "GITHUB_WORKFLOW_REF": "owner/repo/.github/workflows/ci.yml@refs/heads/main",
            "GITHUB_JOB": "native",
            "GITHUB_EVENT_NAME": "pull_request",
        },
    ],
)
def test_unrelated_validation_never_touches_evidence(native, monkeypatch, changes):
    ci, invoke, path, commands = native
    for key, value in changes.items():
        monkeypatch.setenv(key, value)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"untouched")
    assert ci._profile_key("frontend") is None
    invoke("frontend")
    invoke("test")
    _assert_unsplit_commands(commands)
    assert path.read_bytes() == b"untouched"


@pytest.mark.parametrize("dependency,frontend", list(product(("true", "false", None), repeat=2)))
def test_local_profile_matches_markdown(
    profile, native, monkeypatch, tmp_path, dependency, frontend
):
    _, invoke, path, commands = native
    for name, signal in (("DEPENDENCY", dependency), ("FRONTEND", frontend)):
        key = f"ALLEGRO_{name}_CACHE_HIT"
        if signal is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, signal)
    monkeypatch.delenv("GITHUB_ACTIONS")
    monkeypatch.delenv("CI", raising=False)
    invoke("profile")
    run = profile.read_profile(path)
    signals = {"true": True, "false": False, None: None}
    assert run["kind"] == profile.run_kind(signals[dependency], signals[frontend])
    assert run["outcome"] == "passed" and run["suite_seconds"] != 9
    assert len(run["phases"]) == 1
    markdown = path.with_suffix(".md").read_text(encoding="utf-8")
    assert markdown == profile.render(run) and not (tmp_path / "summary").exists()
    assert run["kind"] in markdown.splitlines()[0] and "local" in markdown.splitlines()[0]
    _assert_unsplit_commands(commands, recorded=True)
    assert not list((tmp_path / "code/.local").iterdir())
    assert (tmp_path / "code/management/reflex.lock/bun.lock").read_bytes() == b"reviewed"


def _assert_unsplit_commands(commands, *, recorded=False):
    lock = ("uv", "lock", "--check", "--offline", "--project", "code/management")
    init = ("-m", "reflex", "init", "--no-agents")
    pytest_args = ("python", "-m", "pytest", "-q", "--tb=short")
    assert commands == [
        lock,
        init,
        ("-m", "reflex", "export", "--frontend-only", "--no-zip"),
        ("-m", "playwright", "install", "chromium"),
        ("uv", "run", "--directory", "code/backend", "--locked", *pytest_args),
        lock,
        init,
        pytest_args[1:] + (("--output=test-results/playwright",) if recorded else ()),
        ("uv", "run", "--directory", "code/evaluation", "--locked", *pytest_args),
    ]


def test_product_build_never_selects_editor_fixture(native, monkeypatch):
    ci, invoke, _, _ = native
    original = ci.owned_process
    builds = []

    def execute(command, *, env, cwd):
        if "reflex" in command:
            assert "APP_MODULE_IMPORT" not in env and "CALLER_EDITOR_TEST_FIXTURE" not in env
            assert "ALLEGRO_MANAGEMENT_PROFILE" not in env
            assert Path(env["REFLEX_WEB_WORKDIR"]) == cwd / ".web"
            builds.append(command[command.index("reflex") + 1])
        return original(command, env=env, cwd=cwd)

    monkeypatch.setattr(ci, "owned_process", execute)
    invoke("frontend")
    assert builds == ["init", "export"]


@pytest.fixture
def local(native, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("CI", raising=False)
    return native


def test_local_command_replaces_stale_run_and_quick_leaves_it_alone(local, profile, run):
    _, invoke, path, commands = local
    profile.write_checkpoint(path, run)
    invoke("profile")
    recorded = profile.read_profile(path)
    assert recorded["run_id"].startswith("local-")
    _assert_unsplit_commands(commands, recorded=True)
    invoke("quick")
    assert profile.read_profile(path) == recorded
    assert commands[-2] == ("-m", "pytest", "-q", "-m", "quick")
    assert commands[-1] == (
        "uv",
        "run",
        "--directory",
        "code/evaluation",
        "--locked",
        "python",
        *commands[-2],
    )


def test_local_rejects_another_attempt_before_use(local, monkeypatch, profile):
    ci, invoke, path, _ = local
    original = ci.owned_process

    @contextmanager
    def wrong_attempt(command, **options):
        with original(command, **options) as result:
            yield result
        if "pytest" in command:
            child = options["cwd"] / "test-results" / path.name
            run = profile.read_profile(child)
            run["attempt"] += 1
            profile.write_checkpoint(child, run)

    monkeypatch.setattr(ci, "owned_process", wrong_attempt)
    with pytest.raises(profile.ProfileError, match="profile_mismatch"):
        invoke("profile")
    assert profile.read_profile(path)["outcome"] != "passed"


def test_other_frontend_jobs_leave_management_evidence_alone(native, monkeypatch):
    _, invoke, path, commands = native
    monkeypatch.setenv("GITHUB_JOB", "images")
    invoke("frontend")
    assert len(commands) == 4 and not path.exists()


def test_no_reuse_of_completed_invocation(local, profile):
    _, invoke, path, _ = local
    invoke("profile")
    first = profile.read_profile(path)
    invoke("profile")
    assert profile.read_profile(path)["run_id"] != first["run_id"]


@pytest.mark.parametrize("flag", ["CI", "GITHUB_ACTIONS"])
def test_profile_is_not_a_ci_command(local, profile, monkeypatch, flag):
    _, invoke, path, commands = local
    monkeypatch.setenv(flag, "true")
    with pytest.raises(profile.ProfileError, match="profile_local_only"):
        invoke("profile")
    assert not path.exists() and not commands


@pytest.mark.parametrize("value", ["", "invalid", "local-" + "a" * 32 + ":1:local"])
def test_default_commands_ignore_inherited_profile_key(local, monkeypatch, value):
    _, invoke, path, commands = local
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", value)
    invoke("frontend")
    invoke("test")
    _assert_unsplit_commands(commands)
    assert not path.exists()


@pytest.mark.parametrize("timeout", [False, True])
def test_missing_recorder_or_timeout_keeps_partial_run(local, profile, monkeypatch, timeout):
    ci, invoke, path, _ = local

    @contextmanager
    def execute(command, **kwargs):
        if timeout and "pytest" in command:
            raise subprocess.TimeoutExpired(command, 1800)
        yield SimpleNamespace(wait=lambda **kwargs: 0), ci.ChildOutput()

    monkeypatch.setattr(ci, "owned_process", execute)
    with pytest.raises(subprocess.TimeoutExpired if timeout else profile.ProfileError):
        invoke("profile")
    partial = profile.read_profile(path)
    assert partial["outcome"] == "incomplete" and partial["suite_seconds"] is not None
    assert path.with_suffix(".md").read_text(encoding="utf-8") == profile.render(partial)


def test_export_psutil_timeout_is_recorded_as_timeout(local, profile, monkeypatch):
    import psutil

    ci, invoke, path, _ = local

    @contextmanager
    def execute(command, **kwargs):
        if "export" in command:
            raise psutil.TimeoutExpired(1800)
        yield SimpleNamespace(wait=lambda **kwargs: 0), ci.ChildOutput()

    monkeypatch.setattr(ci, "owned_process", execute)
    with pytest.raises(psutil.TimeoutExpired):
        invoke("profile")
    assert profile.read_profile(path)["phases"][0]["outcome"] == "timeout"


def test_profile_key_is_child_scoped(profile, monkeypatch, tmp_path):
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", "stale")
    keys = []

    def execute(args, *, env, check, cwd, timeout):
        assert check and cwd == tmp_path and timeout == 1800
        keys.append(env.get("ALLEGRO_MANAGEMENT_PROFILE"))

    monkeypatch.setattr(subprocess, "run", execute)
    ci.run("code/management", "pytest")
    ci.run("code/backend", "pytest")
    ci.run("code/management", "pytest", "-m", "quick")
    assert keys == [None, None, None]


@pytest.mark.parametrize("command", ["test", "frontend"])
def test_default_cli_keeps_child_failure_unchanged(profile, command, monkeypatch):
    import ci

    def fail(args, **kwargs):
        raise subprocess.CalledProcessError(7, args)

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(sys, "argv", ["ci.py", command])
    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError) as caught:
        runpy.run_path(ci.__file__, run_name="__main__")
    assert caught.value.returncode == 7


def test_profile_cli_propagates_child_exit_status(profile, monkeypatch):
    import ci

    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(7, "child")

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(sys, "argv", ["ci.py", "profile"])
    monkeypatch.setattr(profile, "publish", fail)
    with pytest.raises(SystemExit) as caught:
        runpy.run_path(ci.__file__, run_name="__main__")
    assert caught.value.code == 7


@pytest.mark.parametrize("failed", ["export", "pytest"])
def test_child_failure_survives_reporting(local, profile, failed, monkeypatch, tmp_path):
    ci, invoke, path, _ = local

    @contextmanager
    def execute(command, **kwargs):
        output = ci.ChildOutput()
        output.feed(b"private child")
        yield SimpleNamespace(wait=lambda **kwargs: 7 if failed in command else 0), output

    monkeypatch.setattr(ci, "owned_process", execute)
    with pytest.raises(SystemExit if failed == "pytest" else RuntimeError) as caught:
        invoke("profile")
    assert "private child" not in str(caught.value)
    assert "unclassified" in str(caught.value)
    run = profile.read_profile(path)
    assert run["outcome"] != "passed"
    assert run["phases"][0]["outcome"] == ("failed" if failed == "export" else "passed")
    assert not (tmp_path / "summary").exists()
    summary = path.with_suffix(".md").read_text(encoding="utf-8")
    assert summary == profile.render(run) and "private child" not in summary


@pytest.mark.parametrize("primary", [False, True])
def test_checkpoint_failure_never_hides_child_error(local, profile, monkeypatch, primary):
    ci, invoke, _, _ = local
    writes = []
    execute_child = ci.owned_process

    @contextmanager
    def execute(command, **kwargs):
        with execute_child(command, **kwargs) as result:
            yield result
        if "pytest" in command:

            def fail(*args):
                writes.append(True)
                raise profile.ProfileError("profile_write_failed")

            monkeypatch.setattr(profile, "write_checkpoint", fail)
            if primary:
                raise subprocess.CalledProcessError(4, command)

    monkeypatch.setattr(ci, "owned_process", execute)
    with pytest.raises(subprocess.CalledProcessError if primary else profile.ProfileError):
        invoke("profile")
    assert writes


@pytest.mark.parametrize("suffix", [".json", ".md"])
def test_profile_preserves_concurrent_output_edits(local, profile, monkeypatch, suffix):
    ci, invoke, path, _ = local
    original = ci.owned_process
    edited = path.with_suffix(suffix)

    @contextmanager
    def edit(command, **options):
        with original(command, **options) as result:
            if "pytest" in command:
                edited.write_bytes(b"contributor edit")
            yield result

    monkeypatch.setattr(ci, "owned_process", edit)
    with pytest.raises(profile.ProfileError, match="profile_output_conflict"):
        invoke("profile")
    assert edited.read_bytes() == b"contributor edit"


def test_profile_rejects_unvalidated_workspace_output(local, profile, monkeypatch, capsys):
    ci, invoke, path, _ = local
    original = ci.owned_process

    @contextmanager
    def contaminate(command, **options):
        with original(command, **options) as result:
            yield result
        if "pytest" in command:
            child = options["cwd"] / "test-results" / path.name
            child.write_text('{"private-field":"private-value"}', encoding="utf-8")

    monkeypatch.setattr(ci, "owned_process", contaminate)
    with pytest.raises(profile.ProfileError, match="invalid_profile"):
        invoke("profile")
    assert profile.read_profile(path)["outcome"] == "incomplete"
    for output in (path, path.with_suffix(".md")):
        assert "private-value" not in output.read_text(encoding="utf-8")
    assert "private-value" not in capsys.readouterr().err


def test_render_orders_ties_limits_tests_and_keeps_export_separate(profile, run):
    module = run["modules"][0]
    other = deepcopy(module)
    other["module"] = module["module"].replace("synthetic", "alpha")
    other["tests"][0]["id"] = other["module"] + "::test_a"
    run["modules"].append(other)
    text = profile.render(run)
    assert "export" in text.lower() and "8.000" in text
    assert text.index(other["module"]) < text.index(module["module"])
    assert text.index("::test_a") < text.index("::test_open")
    assert text.count("::test_") == 2
    row = next(line for line in text.splitlines() if module["module"] in line)
    assert "9.000" in row and "6.000" in row and "4.000" in row
    for n in range(12):
        test = deepcopy(module["tests"][0])
        test["id"] += f"_{n:02}"
        module["tests"].append(test)
    module["seconds"] = 117
    text = profile.render(run)
    assert text.index(module["module"]) < text.index(other["module"])
    assert text.count("::test_") == 10 and "test_open_08" not in text


def test_render_validates_first_and_distinguishes_missing_from_zero(profile, interrupted_run):
    module = interrupted_run["modules"][0]
    module["phases"][0]["seconds"] = 0
    text = profile.render(interrupted_run)
    assert "incomplete" in text.splitlines()[0]
    row = next(line for line in text.splitlines() if module["module"] in line)
    assert "0.000" in row and "—" in row
    module["tests"][0]["id"] += "[private payload]"
    with pytest.raises(profile.ProfileError, match="^invalid_profile$"):
        profile.render(interrupted_run)


def _observation(directory, platform, number, *, kind="warm", variant="baseline", seconds=None):
    windows = platform == "windows"
    run = _profile(FakeClock(), platform, kind)
    run["run_id"] = str(number)
    if seconds is not None:
        run["suite_seconds"] = seconds
    name = f"profile-{number}.json"
    (directory / name).write_text(json.dumps(run), encoding="utf-8")
    job = "windows" if windows else "native"
    return {
        "repository": "owner/repo",
        "workflow": "windows-validation.yml" if windows else "ci.yml",
        "event": "schedule" if windows else "pull_request",
        "job": job,
        "run_id": str(number),
        "attempt": 1,
        "revision": "a" * 40,
        "workload": "full-suite-v1",
        "tier": "full",
        "image": "windows-2022" if windows else "ubuntu-24.04",
        "platform": platform,
        "variant": variant,
        "kind": kind,
        "outcome": "passed",
        "suite_seconds": run["suite_seconds"],
        "created_at": "2026-12-16T10:00:00Z",
        "completed_at": "2026-12-16T10:40:00Z",
        "checks_completed_at": None if windows else "2026-12-16T10:39:00Z",
        "jobs": [
            {
                "job_id": job,
                "runner": platform,
                "created_at": "2026-12-16T10:01:00Z",
                "started_at": "2026-12-16T10:03:00Z",
                "completed_at": "2026-12-16T10:38:00Z",
                "billed_minutes": 35,
                "unit_rate": 2 if windows else 1,
            }
        ],
        "profile": name,
        "new_flake": False,
    }


@pytest.fixture
def observations(tmp_path):
    return [_observation(tmp_path, "windows", 101), _observation(tmp_path, "ubuntu", 202)]


def _offline(profile, tmp_path, rows, command="compare"):
    path = tmp_path / "observations.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return profile.main([command, str(path)])


def test_compare_binds_separate_runs_to_checkout(profile, observations, tmp_path, capsys):
    observations[1]["event"] = "push"
    assert _offline(profile, tmp_path, observations) == 0
    assert "parity" in capsys.readouterr().out
    path = tmp_path / "observations.json"
    result = subprocess.run(
        [sys.executable, profile.__file__, "compare", str(path)],
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0 and b"parity" in result.stdout


@pytest.mark.parametrize(
    "change",
    [
        {"repository": "owner/other"},
        {"revision": "b" * 40},
        {"revision": "a" * 7},
        {"revision": "0" * 40},
        {"workload": "other"},
        {"variant": "optimized"},
        {"tier": "quick"},
        {"platform": "ubuntu"},
        {"attempt": 2},
        {"attempt": True},
        {"run_id": "202"},
        {"kind": "cold"},
        {"suite_seconds": 8},
        {"outcome": "failed"},
        {"workflow": "ci.yml"},
        {"event": "pull_request"},
        {"job": "native"},
        {"profile": "../private-value.json"},
        {"profile": "NUL.json"},
        {"profile": "C:\\private-value.json"},
        {"profile": "https://private-value.invalid"},
        {"extra": "private-value"},
    ],
)
def test_compare_rejects_unbound_evidence(profile, observations, tmp_path, capsys, change):
    observations[0].update(change)
    assert _offline(profile, tmp_path, observations) != 0
    error = capsys.readouterr().err
    assert error and "private-value" not in error and str(tmp_path) not in error


@pytest.mark.parametrize("count", [0, 1, 3])
def test_compare_requires_unambiguous_pair(profile, observations, tmp_path, count):
    rows = [*observations, _observation(tmp_path, "ubuntu", 303)]
    assert _offline(profile, tmp_path, rows[:count]) != 0


@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize(
    "failure",
    [
        "missing",
        "empty",
        "duplicate",
        "renamed",
        "phase",
        "setup",
        "startup",
        "timeout",
        "teardown",
        "call",
        "skipped",
        "interrupted",
    ],
)
def test_compare_inventory_and_failures(profile, observations, tmp_path, capsys, side, failure):
    row = observations[side]
    path = tmp_path / row["profile"]
    run = json.loads(path.read_text(encoding="utf-8"))
    module = run["modules"][0]
    test = module["tests"][0]
    original = test["id"]
    if failure == "missing":
        path.unlink()
    elif failure == "empty":
        run["modules"].clear()
    elif failure == "duplicate":
        module["tests"].append(test)
    elif failure == "renamed":
        test["id"] += "_new"
    elif failure == "phase":
        test["phases"].pop()
    elif failure == "interrupted":
        row["outcome"] = run["outcome"] = "incomplete"
    else:
        row["outcome"] = run["outcome"] = "failed"
        if failure in ("startup", "timeout"):
            module["phases"][1]["outcome"] = "timeout" if failure == "timeout" else "error"
        else:
            phase = "call" if failure == "skipped" else failure
            outcome = "skipped" if failure == "skipped" else "failed"
            test["outcome"] = outcome
            next(p for p in test["phases"] if p["name"] == phase)["outcome"] = outcome
    if failure != "missing":
        path.write_text(json.dumps(run), encoding="utf-8")
    assert _offline(profile, tmp_path, observations) != 0
    error = capsys.readouterr().err
    if failure in ("renamed", "setup", "teardown", "call", "skipped"):
        assert original in error
    if failure == "renamed":
        assert test["id"] in error


def test_compare_never_echoes_unvalidated_ids(profile, observations, tmp_path, capsys):
    path = tmp_path / observations[0]["profile"]
    path.write_text(path.read_text().replace("test_open", "test_open[private-value]"))
    assert _offline(profile, tmp_path, observations) != 0
    assert "private-value" not in capsys.readouterr().err


def test_compare_rejects_links_and_duplicate_keys(profile, observations, tmp_path, monkeypatch):
    path = tmp_path / observations[0]["profile"]
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == path)
    assert _offline(profile, tmp_path, observations) != 0
    monkeypatch.undo()
    source = tmp_path / "observations.json"
    text = json.dumps(observations).replace('"tier":', '"tier": "quick", "tier":', 1)
    source.write_text(text, encoding="utf-8")
    assert profile.main(["compare", str(source)]) != 0


def _update_profile(directory, row, **changes):
    path = directory / row["profile"]
    run = json.loads(path.read_text(encoding="utf-8"))
    run.update(changes)
    path.write_text(json.dumps(run), encoding="utf-8")
    row.update(changes)


def _cohorts(directory, count=10):
    rows = []
    for variant in ("baseline", "optimized"):
        for _ in range(count):
            revision = f"{len(rows) + 1:040x}"
            for platform in ("windows", "ubuntu"):
                seconds = 85 if platform == "windows" and variant == "optimized" else 100
                row = _observation(
                    directory, platform, len(rows) + 1, variant=variant, seconds=seconds
                )
                row["revision"] = revision
                rows.append(row)
    return rows


def _report(profile, tmp_path, rows, capsys, *, incomplete=False):
    rc = _offline(profile, tmp_path, rows, "benchmark")
    captured = capsys.readouterr()
    assert (rc != 0) == incomplete, captured
    result = json.loads(captured.out)
    assert result["complete"] is not incomplete
    return result


def _group(report, platform, variant="optimized"):
    return next(
        row
        for row in report["cohorts"]
        if row["platform"] == platform and row["variant"] == variant
    )


def test_benchmark_separate_clocks_rates_and_boundaries(profile, tmp_path, capsys):
    rows = _cohorts(tmp_path)
    for row in rows:
        if row["platform"] == "ubuntu":
            row["jobs"].append(dict(row["jobs"][0], job_id="images", billed_minutes=2))
    report = _report(profile, tmp_path, rows, capsys)
    windows, ubuntu = (_group(report, platform) for platform in ("windows", "ubuntu"))
    assert windows["count"] == ubuntu["count"] == 10
    assert windows["job_seconds"] == {"median": 2100, "p95": 2100}
    assert windows["queue_seconds"]["median"] == 120
    assert windows["elapsed_seconds"]["median"] == 2400
    assert ubuntu["elapsed_seconds"]["median"] == 2340
    assert windows["runner_minutes"] == {"windows": 350}
    assert windows["cost_per_run"] == 70 and ubuntu["cost_per_run"] == 37
    assert windows["target_met"] and ubuntu["target_met"]
    assert not windows["above_35_minutes"]
    assert windows["aspirational_minutes"] == 20 and ubuntu["aspirational_minutes"] == 10
    assert report["counts"]["cold"] == 0 and report["decision"] == "retain_unsplit"
    for row in rows[20:]:
        if row["platform"] == "windows":
            row["jobs"][0]["completed_at"] = "2026-12-16T10:38:01Z"
            _update_profile(tmp_path, row, suite_seconds=85.01)
        else:
            _update_profile(tmp_path, row, suite_seconds=100.01)
    report = _report(profile, tmp_path, rows, capsys)
    assert _group(report, "windows")["above_35_minutes"]
    assert not _group(report, "windows")["target_met"]
    assert not _group(report, "ubuntu")["target_met"]


def test_benchmark_nearest_rank_and_even_median(profile, tmp_path, capsys):
    rows = _cohorts(tmp_path, 20)
    for i, row in enumerate(rows[40::2]):
        _update_profile(tmp_path, row, suite_seconds=60 + i)
    report = _report(profile, tmp_path, rows[::-1], capsys)
    assert _group(report, "windows")["suite_seconds"] == {"median": 69.5, "p95": 78}


@pytest.mark.parametrize(
    "gap", ["manual", "former", "main", "image", "workload", "rerun", "unknown"]
)
def test_benchmark_no_borrowing_across_cohorts(profile, tmp_path, capsys, gap):
    rows = _cohorts(tmp_path)
    row = rows[-2]
    if gap == "manual":
        row["event"] = "workflow_dispatch"
    elif gap == "former":
        row.update(
            workflow="ci.yml",
            job="native",
            event="pull_request",
            checks_completed_at="2026-12-16T10:39:00Z",
        )
        row["jobs"][0]["job_id"] = "native"
    elif gap == "main":
        rows[-1]["event"] = "push"
    elif gap == "image":
        row["image"] = "another-image"
    elif gap == "workload":
        row["workload"] = rows[-1]["workload"] = "another-workload"
    elif gap == "rerun":
        _update_profile(tmp_path, row, attempt=2)
    else:
        _update_profile(tmp_path, row, kind="unknown")
    report = _report(profile, tmp_path, rows, capsys, incomplete=True)
    platform = "ubuntu" if gap == "main" else "windows"
    assert (
        max(
            c["count"]
            for c in report["cohorts"]
            if c["variant"] == "optimized" and c["platform"] == platform
        )
        == 9
    )
    assert all("target_met" not in c for c in report["cohorts"] if c["count"] < 10)


def test_benchmark_mixed_patterns_and_unknown_parity(profile, tmp_path, capsys):
    rows = _cohorts(tmp_path)
    for i, row in enumerate(rows[20::2]):
        kind = "mixed-frontend-only" if i < 6 else "mixed-dependency-only"
        _update_profile(tmp_path, row, kind=kind)
    report = _report(profile, tmp_path, rows, capsys, incomplete=True)
    assert sorted(c["count"] for c in report["cohorts"] if c["kind"].startswith("mixed")) == [4, 6]
    unknown = _observation(tmp_path, "ubuntu", 400, kind="unknown")
    report = _report(profile, tmp_path, [*rows, unknown], capsys, incomplete=True)
    assert report["counts"]["unknown"] == 1
    path = tmp_path / unknown["profile"]
    path.write_text(path.read_text().replace("test_open", "test_different"))
    assert _offline(profile, tmp_path, [*rows, unknown], "benchmark") != 0
    assert "test_different" in capsys.readouterr().err


@pytest.mark.parametrize("evidence", ["missing", "unmatched", "ambiguous", "failed", "cancelled"])
def test_benchmark_reports_gaps_without_claims(profile, tmp_path, capsys, evidence):
    rows = _cohorts(tmp_path, 1)
    if evidence == "unmatched":
        rows[-1]["revision"] = "b" * 40
    elif evidence == "ambiguous":
        extra = _observation(tmp_path, "ubuntu", 500, variant="optimized")
        extra.update(event="push", revision=rows[-1]["revision"])
        rows.append(extra)
    elif evidence == "missing":
        (tmp_path / rows[0]["profile"]).unlink()
    elif evidence == "failed":
        _update_profile(tmp_path, rows[0], outcome="failed")
    else:
        _update_profile(tmp_path, rows[0], outcome="incomplete")
        rows[0]["outcome"] = "cancelled"
    report = _report(profile, tmp_path, rows, capsys, incomplete=True)
    assert report["counts"][evidence] == 1
    assert report["decision"] == "incomplete"
    assert not any("target_met" in c for c in report["cohorts"])


def test_benchmark_missing_observation_cannot_hide_other_drift(profile, tmp_path, capsys):
    rows = _cohorts(tmp_path, 1)
    (tmp_path / rows[0]["profile"]).unlink()
    path = tmp_path / rows[-1]["profile"]
    path.write_text(path.read_text().replace("test_open", "test_extra"))
    assert _offline(profile, tmp_path, rows, "benchmark") == 1
    captured = capsys.readouterr()
    assert "test_extra" in captured.err
    counts = json.loads(captured.out)["counts"]
    assert counts["missing"] == 1 and counts["parity_differences"] == 2


def test_benchmark_rejects_conflicting_billing_for_one_run(profile, tmp_path, observations, capsys):
    windows, ubuntu = observations
    windows.update(
        workflow="ci.yml",
        job="native",
        event="pull_request",
        checks_completed_at=ubuntu["checks_completed_at"],
    )
    _update_profile(tmp_path, windows, run_id=ubuntu["run_id"])
    assert _offline(profile, tmp_path, observations, "benchmark") == 1
    assert "invalid_profile" in capsys.readouterr().err


def test_benchmark_cli_reports_insufficient_evidence(profile, tmp_path, observations):
    path = tmp_path / "observations.json"
    path.write_text(json.dumps(observations), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, profile.__file__, "benchmark", str(path)],
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 1 and not result.stderr
    report = json.loads(result.stdout)
    assert report["decision"] == "incomplete"
    assert [c["count"] for c in report["cohorts"]] == [1, 1]


@pytest.mark.parametrize(
    "problem",
    [
        "duplicate",
        "billing",
        "negative",
        "rate",
        "timestamp",
        "order",
        "tier",
        "historical",
        "unsafe",
        "nonfinite",
        "endpoint",
        "mismatch",
    ],
)
def test_benchmark_rejects_invalid_inputs(profile, tmp_path, observations, capsys, problem):
    row = observations[0]
    job = row["jobs"][0]
    if problem == "duplicate":
        observations.append(row)
    elif problem == "billing":
        row["jobs"].append(deepcopy(job))
    elif problem == "negative":
        job["billed_minutes"] = -1
    elif problem == "rate":
        job["unit_rate"] = None
    elif problem == "timestamp":
        job["created_at"] = "private-value"
    elif problem == "order":
        job["started_at"] = row["completed_at"]
    elif problem == "tier":
        row["tier"] = "quick"
    elif problem == "historical":
        observations.append({"median": 100, "count": 38})
    elif problem == "unsafe":
        row["profile"] = "../private-value.json"
    elif problem == "nonfinite":
        job["unit_rate"] = float("inf")
    elif problem == "endpoint":
        row["checks_completed_at"] = row["completed_at"]
    else:
        row["suite_seconds"] += 1
    assert _offline(profile, tmp_path, observations, "benchmark") == 1
    captured = capsys.readouterr()
    assert captured.err
    assert "private-value" not in captured.err + captured.out
    assert "Traceback" not in captured.err


def test_benchmark_nightly_cannot_prove_pr_latency(profile, tmp_path, capsys):
    rows = _cohorts(tmp_path)
    for i in range(10):
        pair = [
            _observation(tmp_path, p, 501 + 2 * i + n, variant="pilot")
            for n, p in enumerate(("windows", "ubuntu"))
        ]
        for row in pair:
            row["revision"] = f"{i + 501:040x}"
            row["jobs"][0]["completed_at"] = "2026-12-16T10:33:00Z"
        pair[1]["event"] = "push"
        pair[0]["completed_at"] = "2026-12-16T10:37:00Z"
        pair[0]["jobs"][0]["billed_minutes"] = 38.5
        rows.extend(pair)
    report = _report(profile, tmp_path, rows, capsys)
    pilot = _group(report, "windows", "pilot")
    assert pilot["within_cost_limit"] and pilot["no_new_flakes"]
    assert pilot["pr_latency"] == "not_applicable"
    assert report["decision"] == "retain_unsplit"
    for row in rows[40::2]:
        row["jobs"][0]["billed_minutes"] = 39
        row["new_flake"] = True
    report = _report(profile, tmp_path, rows, capsys)
    pilot = _group(report, "windows", "pilot")
    assert not pilot["within_cost_limit"] and not pilot["no_new_flakes"]
    assert report["decision"] == "retain_unsplit"


@pytest.mark.parametrize(
    ("elapsed", "outlier", "expected"),
    [
        ("10:36:00", "10:39:00", True),
        ("10:36:01", "10:39:00", False),
        ("10:36:00", "10:39:01", False),
    ],
)
def test_benchmark_pr_latency_requires_both_thresholds(
    profile, tmp_path, capsys, elapsed, outlier, expected
):
    rows = _cohorts(tmp_path)
    for i in range(10):
        row = _observation(tmp_path, "ubuntu", 501 + i, variant="pilot")
        row["revision"] = f"{501 + i:040x}"
        row["jobs"][0]["completed_at"] = "2026-12-16T10:35:00Z"
        row["checks_completed_at"] = f"2026-12-16T{outlier if i == 9 else elapsed}Z"
        rows.append(row)
    report = _report(profile, tmp_path, rows, capsys)
    assert _group(report, "ubuntu", "pilot")["pr_latency"] == expected
    assert report["decision"] == "retain_unsplit"
