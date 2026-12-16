"""Synthetic management profiles for contract tests, never benchmark evidence."""

import json
import re
from pathlib import Path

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
