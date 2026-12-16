"""Synthetic management profiles for contract tests, never benchmark evidence."""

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
