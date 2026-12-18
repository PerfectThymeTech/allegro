"""Exercise the full-run recorder against isolated pytest sessions without real hosts."""

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_playwright_cleanup_does_not_own_profile_directory(pytestconfig):
    from tests.profile_recorder import CHECKPOINT

    output = Path(pytestconfig.getoption("--output")).resolve()
    if pytestconfig.pluginmanager.get_plugin("management-profile"):
        assert not CHECKPOINT.is_relative_to(output)
    else:
        assert "--output=" not in pytestconfig.inicfg["addopts"]


@pytest.fixture
def session(tmp_path, monkeypatch):
    from tests import profile_recorder

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    path = tmp_path / "profile.json"
    run = {
        "run_id": "42",
        "attempt": 1,
        "platform": "ubuntu",
        "kind": "unknown",
        "outcome": "incomplete",
        "suite_seconds": None,
        "phases": [{"name": "export", "outcome": "passed", "seconds": 2}],
        "modules": [],
    }
    profile_recorder.profile.write_checkpoint(path, run)
    recorder = profile_recorder.Recorder(path, run)
    tests = tmp_path / "tests" / "contract"
    tests.mkdir(parents=True)

    def execute(source, *plugins):
        (tests / "test_host.py").write_text(source, encoding="utf-8")
        monkeypatch.delitem(sys.modules, "test_host", raising=False)
        monkeypatch.syspath_prepend(str(tests))
        try:
            result = pytest.main(["-q", "--tb=short"], plugins=[recorder, *plugins])
        finally:
            sys.modules.pop("test_host", None)
        return result, json.loads(path.read_text(encoding="utf-8"))

    return SimpleNamespace(execute=execute, recorder=recorder, path=path, api=profile_recorder)


def test_final_collection_and_actual_fixture_start_only_once(session):
    class Host:
        @pytest.fixture(scope="session")
        def browser(self):
            return object()

        @pytest.fixture
        def editor_host_factory(self):
            return session.recorder.host_phase

        def pytest_collection_modifyitems(self, items):
            items.reverse()

    result, run = session.execute(
        """
def test_second(browser): pass
def test_first(browser, editor_host_factory):
    editor_host_factory("compile", 2, "passed")
    editor_host_factory("compile", 3, "passed")
""",
        Host(),
    )
    assert result == 0 and run["outcome"] == "passed"
    (module,) = run["modules"]
    assert [t["id"].split("::")[-1] for t in module["tests"]] == ["test_first", "test_second"]
    assert [p["name"] for p in module["phases"]] == ["browser_startup", "compile", "compile"]
    assert module["seconds"] == pytest.approx(sum(t["seconds"] for t in module["tests"]))
    assert module["seconds"] < 5


def test_phase_errors_and_suppressed_calls_are_not_retried(session):
    result, run = session.execute(
        """
import pytest
@pytest.fixture
def broken(): raise RuntimeError("private setup")
@pytest.fixture
def teardown():
    yield
    raise RuntimeError("private cleanup")
def test_setup(broken): pass
def test_call(teardown): assert False
def test_skip(): pytest.skip("private reason")
"""
    )
    assert result == pytest.ExitCode.TESTS_FAILED and run["outcome"] == "failed"
    assert [[p["outcome"] for p in t["phases"]] for t in run["modules"][0]["tests"]] == [
        ["error", "not_run", "passed"],
        ["passed", "failed", "error"],
        ["passed", "skipped", "passed"],
    ]
    assert "private" not in session.path.read_text()


@pytest.mark.parametrize("during_collection", [True, False])
def test_keyboard_interrupt_preserves_incomplete_checkpoint(session, during_collection):
    source = (
        "raise KeyboardInterrupt"
        if during_collection
        else ("def test_stop(): raise KeyboardInterrupt\ndef test_later(): pass")
    )
    result, run = session.execute(source)
    assert result == pytest.ExitCode.INTERRUPTED
    assert run["outcome"] == "incomplete"
    if not during_collection:
        stopped, later = run["modules"][0]["tests"]
        assert stopped["phases"][0]["outcome"] == "passed"
        assert stopped["phases"][1]["outcome"] == "incomplete"
        assert later["outcome"] == "not_run" and later["seconds"] is None
    else:
        assert run["modules"] == []


def test_checkpoint_failure_cannot_replace_primary_error(session, monkeypatch, capsys):
    def fail(*args):
        raise session.api.profile.ProfileError("profile_write_failed")

    monkeypatch.setattr(session.api.profile, "write_checkpoint", fail)
    result, _ = session.execute("def test_primary(): assert False, 'original failure'")
    assert result == pytest.ExitCode.TESTS_FAILED
    assert "original failure" in capsys.readouterr().out


@pytest.mark.parametrize("extra", [["-m", "quick"], ["--collect-only"], ["tests/contract"]])
def test_partial_invocations_do_not_activate_recorder(session, extra, monkeypatch):
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", f"local-{'a' * 32}:1:local")
    config = SimpleNamespace(
        invocation_params=SimpleNamespace(
            args=("-q", "--tb=short", "--output=test-results/playwright", *extra)
        )
    )
    assert session.api.activate(config) is None


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("ignore", ["tests/browser"]),
        ("ignore_glob", ["tests/browser"]),
        ("override_ini", ["python_files=test_health.py"]),
        ("inifilename", "subset.ini"),
    ],
)
def test_environment_supplied_collection_options_do_not_activate_recorder(
    session, option, value, monkeypatch
):
    run_id = "local-" + "a" * 32
    session.recorder.run.update(run_id=run_id, platform="local")
    session.recorder.checkpoint()
    monkeypatch.setattr(session.api, "CHECKPOINT", session.path)
    registered = []

    def config(selected):
        monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", f"{run_id}:1:local")
        return SimpleNamespace(
            invocation_params=SimpleNamespace(
                args=("-q", "--tb=short", "--output=test-results/playwright")
            ),
            args=["tests"],
            getoption=lambda name: value if name == selected else None,
            pluginmanager=SimpleNamespace(register=lambda *args: registered.append(args)),
        )

    assert session.api.activate(config(option)) is None
    assert registered == []
    # The same fresh export activates once the environment-supplied option is absent.
    assert session.api.activate(config(None)) is not None
    assert len(registered) == 1


def test_full_run_requires_a_fresh_matching_export(session, monkeypatch):
    run_id = "local-" + "a" * 32
    session.recorder.run.update(run_id=run_id, platform="local")
    session.recorder.checkpoint()
    monkeypatch.setattr(session.api, "CHECKPOINT", session.path)
    before = session.path.read_bytes()
    config = SimpleNamespace(
        invocation_params=SimpleNamespace(args=("-q", "--tb=short")),
        args=["tests"],
        getoption=lambda name: None,
        pluginmanager=SimpleNamespace(register=lambda *_: pytest.fail("stale profile activated")),
    )
    for key in (None, "invalid", "42:1:ubuntu", f"{run_id}:1:local"):
        if key is None:
            monkeypatch.delenv("ALLEGRO_MANAGEMENT_PROFILE", raising=False)
        else:
            monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", key)
        assert session.api.activate(config) is None
        assert session.path.read_bytes() == before
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", f"{run_id}:1:local")
    (session.path.parent / "pytest.ini").write_text("[pytest]\ntestpaths = tests\n")
    (session.path.parent / "tests/test_full.py").write_text("def test_full(): pass\n")

    class Activate:
        def pytest_addoption(self, parser):
            parser.addoption("--output")

        def pytest_configure(self, config):
            assert session.api.activate(config) is not None
            assert "ALLEGRO_MANAGEMENT_PROFILE" not in os.environ

    args = ["-q", "--tb=short", "--output=test-results/playwright"]
    monkeypatch.delitem(sys.modules, "test_full", raising=False)
    monkeypatch.syspath_prepend(str(session.path.parent / "tests"))
    try:
        assert pytest.main(args, plugins=[Activate()]) == 0
    finally:
        sys.modules.pop("test_full", None)
    run = session.api.profile.read_profile(session.path)
    assert run["outcome"] == "passed"
    monkeypatch.setenv("ALLEGRO_MANAGEMENT_PROFILE", f"{run_id}:1:local")
    config = SimpleNamespace(
        invocation_params=SimpleNamespace(args=tuple(args)),
        args=["tests"],
        getoption=lambda name: None,
    )
    assert session.api.activate(config) is None
