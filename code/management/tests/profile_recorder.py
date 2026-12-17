"""Record only the designated full management pytest invocation into its export checkpoint."""

import importlib.util
import os
import re
import sys
from functools import partial
from pathlib import Path
from time import monotonic

import pytest

CODE = Path(__file__).resolve().parents[2]
CHECKPOINT = CODE / "management/test-results/management-profile-v1.json"
SPEC = importlib.util.spec_from_file_location(
    "management_profile", CODE / "tools/scripts/management_profile.py"
)
assert SPEC is not None and SPEC.loader is not None
profile = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(profile)


def activate(config):
    key = os.environ.pop("ALLEGRO_MANAGEMENT_PROFILE", "")
    if not re.fullmatch(r"local-[0-9a-f]{32}:1:local", key):
        return None
    if tuple(config.invocation_params.args) != (
        "-q",
        "--tb=short",
        "--output=test-results/playwright",
    ):
        return None
    # Options can also arrive through PYTEST_ADDOPTS, so check the parsed values too.
    excluded = (
        "collectonly",
        "keyword",
        "markexpr",
        "deselect",
        "ignore",
        "ignore_glob",
        "override_ini",
        "inifilename",
    )
    if config.args != ["tests"] or any(config.getoption(name) for name in excluded):
        return None
    try:
        run_id, attempt, platform = key.split(":")
        run = profile.read_profile(CHECKPOINT, expected=(run_id, int(attempt), platform))
    except ValueError:
        print("profile_activation_failed", file=sys.stderr)
        return None
    if run["modules"] or run["outcome"] != "incomplete" or run["phases"][0]["outcome"] != "passed":
        return None
    recorder = Recorder(CHECKPOINT, run)
    config.pluginmanager.register(recorder, "management-profile")
    return recorder


class Recorder:
    def __init__(self, path, run):
        self.path = path
        self.run = run
        self.started = monotonic()
        self.records = {}
        self.broken = False

    def checkpoint(self):
        if self.broken:
            return
        self.last_write = monotonic()
        self.run["suite_seconds"] = self.last_write - self.started
        try:
            profile.write_checkpoint(self.path, self.run)
        except profile.ProfileError:
            self.broken = True
            print("profile_checkpoint_failed", file=sys.stderr)

    def pytest_collection_finish(self, session):
        modules = {}
        for item in session.items:
            try:
                identifier = profile.safe_test_id(item.nodeid)
            except profile.ProfileError:
                self.broken = True
                print("profile_invalid_collection", file=sys.stderr)
                return
            path = identifier.partition("::")[0]
            module = modules.setdefault(
                path, {"module": path, "seconds": None, "tests": [], "phases": []}
            )
            test = {
                "id": identifier,
                "seconds": None,
                "outcome": "not_run",
                "phases": [
                    {"name": name, "seconds": None, "outcome": "not_run"}
                    for name in ("setup", "call", "teardown")
                ],
            }
            module["tests"].append(test)
            self.records[item.nodeid] = module, test
        self.run["modules"] = list(modules.values())
        self.checkpoint()

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item):
        if self.broken:
            return (yield)
        self.module, self.test = self.records[item.nodeid]
        self.test["outcome"] = "incomplete"
        self.test["phases"][0]["outcome"] = "incomplete"
        start = monotonic()
        try:
            return (yield)
        finally:
            elapsed = monotonic() - start
            self.test["seconds"] = elapsed
            self.module["seconds"] = (self.module["seconds"] or 0) + elapsed
            outcomes = {phase["outcome"] for phase in self.test["phases"]}
            self.test["outcome"] = next(
                (s for s in ("incomplete", "error", "failed", "skipped") if s in outcomes),
                "passed" if outcomes == {"passed"} else "incomplete",
            )
            # Avoid serializing the full inventory after every fast unit test.
            if self.test["outcome"] != "passed" or monotonic() - self.last_write >= 5:
                self.checkpoint()

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        if not self.broken:
            self.test["phases"][1]["outcome"] = "incomplete"

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_teardown(self, item):
        if not self.broken:
            self.test["phases"][2]["outcome"] = "incomplete"

    def pytest_runtest_logreport(self, report):
        if self.broken:
            return
        phase = next(p for p in self.test["phases"] if p["name"] == report.when)
        outcome = report.outcome
        if report.failed and report.when != "call":
            outcome = "error"
        elif hasattr(report, "wasxfail"):
            outcome = "skipped" if report.skipped else "failed"
        phase.update(seconds=report.duration, outcome=outcome)

    @property
    def host_phase(self):
        """Bind ownership at host creation, even when cleanup runs under a later module."""
        if self.broken:
            return None
        return partial(self.record_span, self.module["phases"])

    def record_span(self, phases, name, seconds, outcome):
        if self.broken:
            return
        if phases and phases[-1]["outcome"] == "incomplete" and phases[-1]["name"] == name:
            phases[-1].update(seconds=seconds, outcome=outcome)
        else:
            phases.append({"name": name, "seconds": seconds, "outcome": outcome})
        self.checkpoint()

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(self, fixturedef):
        if self.broken or fixturedef.argname != "browser":
            return (yield)
        record = self.host_phase
        record("browser_startup", None, "incomplete")
        start = monotonic()
        try:
            browser = yield
        except BaseException:
            record("browser_startup", monotonic() - start, "error")
            raise
        record("browser_startup", monotonic() - start, "passed")
        return browser

    def pytest_sessionfinish(self, session, exitstatus):
        if exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.TESTS_FAILED):
            passed = (
                not exitstatus
                and self.records
                and all(test["outcome"] == "passed" for _, test in self.records.values())
                and all(p["outcome"] == "passed" for m in self.run["modules"] for p in m["phases"])
            )
            self.run["outcome"] = "passed" if passed else "failed"
        self.checkpoint()
