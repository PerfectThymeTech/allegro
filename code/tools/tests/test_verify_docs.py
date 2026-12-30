"""Full-corpus Markdown checks and stable Mermaid source locations."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def verify_docs(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.delenv("MERMAID_DIAGNOSTICS", raising=False)
    import verify_docs

    return verify_docs


def test_discovery_keeps_duplicate_diagrams_at_each_original_fence(verify_docs, tmp_path):
    fence = "```mermaid\nflowchart LR\n A --> B\n```\n"
    for name in ("specs/b/spec.md", "docs/a.md", "code/contracts/c.md", "README.md", "other.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Title\n", encoding="utf-8")
    (tmp_path / "docs/a.md").write_text(
        "# A\n\n" + fence + "\n## Again\n\n" + fence, encoding="utf-8"
    )
    (tmp_path / "specs/b/spec.md").write_text("# B\n\nText\n\n" + fence, encoding="utf-8")

    paths = verify_docs.discover_documents(tmp_path)
    assert paths == sorted(
        tmp_path / name
        for name in ("README.md", "docs/a.md", "specs/b/spec.md", "code/contracts/c.md")
    )
    diagrams = verify_docs.validate_documents(paths, tmp_path)
    assert [item.source for item in diagrams] == ["flowchart LR\n A --> B\n"] * 3
    assert [(d.location.path, d.location.line, d.location.index) for d in diagrams] == [
        (Path("docs/a.md"), 3, 0),
        (Path("docs/a.md"), 10, 1),
        (Path("specs/b/spec.md"), 5, 2),
    ]


def test_references_include_decoded_links_images_and_duplicate_fragments(verify_docs, tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    first = docs / "first.md"
    first.write_text(
        "# First\n\n[one](second%20file.md#again) [two](second%20file.md#again-1)\n"
        "![image](../image.png) [self](#first) [external](https://example.org) [folder](.)\n",
        encoding="utf-8",
    )
    (tmp_path / "image.png").touch()
    (docs / "second file.md").write_text("# Second\n\n## Again\n\n## Again\n", encoding="utf-8")

    assert verify_docs.validate_documents(verify_docs.discover_documents(tmp_path), tmp_path) == []

    (docs / "second file.md").write_text("# Second\n\n## Again\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"invalid_local_document_fragment: .*first\.md"):
        verify_docs.validate_documents(verify_docs.discover_documents(tmp_path), tmp_path)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("## No title", "document_requires_one_title"),
        ("# First\n\n# Second", "document_requires_one_title"),
        ("# Title\n\n[link](missing.md)", "invalid_local_document_link"),
        ("# Title\n\n![image](missing.png)", "invalid_local_document_link"),
        ("# Title\n\n[folder](missing/)", "invalid_local_document_link"),
        ("# Title\n\n![folder](.)", "invalid_local_document_link"),
        ("# Title\n\n[missing](#title-1)", "invalid_local_document_fragment"),
        ("# Title\n\n```mermaid\n  \n```", "empty_mermaid_diagram"),
    ],
)
def test_invalid_document_fails_even_after_a_valid_diagram(verify_docs, tmp_path, text, category):
    first = tmp_path / "first.md"
    first.write_text("# First\n\n```mermaid\nflowchart LR\n A --> B\n```\n", encoding="utf-8")
    broken = tmp_path / "broken.md"
    broken.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=category) as error:
        verify_docs.validate_documents([first, broken], tmp_path)
    assert "broken.md" in str(error.value)
    if category == "empty_mermaid_diagram":
        assert str(error.value).endswith("broken.md:3")


@pytest.mark.parametrize(
    ("document", "link", "category"),
    [
        ("specs/1/spec.md", "../../docs/gone.md", None),
        ("specs/1/spec.md", "../../docs/guide.md#gone", None),
        ("specs/1/spec.md", "../2/gone.md", "invalid_local_document_link"),
        ("specs/1/spec.md", "#gone", "invalid_local_document_fragment"),
        ("specs/1/spec.md", "../../../gone.md", "invalid_local_document_link"),
        ("docs/first.md", "gone.md", "invalid_local_document_link"),
        ("docs/first.md", "guide.md#gone", "invalid_local_document_fragment"),
        ("docs/first.md", "../specs/gone.md", "invalid_local_document_link"),
    ],
)
def test_only_a_spec_can_keep_a_link_to_something_gone_outside_the_specs(
    verify_docs, tmp_path, capsys, document, link, category
):
    path = tmp_path / document
    path.parent.mkdir(parents=True)
    path.write_text(f"# Title\n\n[link]({link})\n", encoding="utf-8")
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs/guide.md").write_text("# Guide\n", encoding="utf-8")
    if category:
        with pytest.raises(ValueError, match=category):
            verify_docs.validate_documents([path], tmp_path)
        assert events(capsys) == []
        return

    assert verify_docs.validate_documents([path], tmp_path) == []
    assert events(capsys) == [{"event": "spec_link_gone", "document": document, "link": link}]


def test_empty_diagram_reports_safe_relative_location(verify_docs, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    monkeypatch.setattr(verify_docs, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    path = tmp_path / "docs/empty.md"
    path.write_text("# Title\n\n```mermaid\nflowchart LR\n```\n\n```mermaid\n\n```\n")
    with pytest.raises(ValueError, match="empty_mermaid_diagram: docs/empty.md:7"):
        verify_docs.main()
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "document": "docs/empty.md",
        "line": 7,
        "diagram_index": 1,
        "category": "empty_mermaid_diagram",
    }


def test_missing_corpus_fails_before_renderer_preparation(
    verify_docs, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    monkeypatch.setattr(verify_docs, "ROOT", tmp_path)
    monkeypatch.setattr(verify_docs, "renderer_launcher", lambda: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="root_documentation_required"):
        verify_docs.main()
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "category": "root_documentation_required",
    }
    (tmp_path / "docs").mkdir()
    with pytest.raises(RuntimeError, match="no_architecture_diagrams_found"):
        verify_docs.main()
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "category": "no_architecture_diagrams_found",
    }


def events(capsys):
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def only_failure(capsys):
    records = events(capsys)
    assert not any("result" in event for event in records)
    (failure,) = [event for event in records if event["event"] == "documentation_failed"]
    assert records[-1] == failure
    return failure


@pytest.fixture
def renderer(verify_docs, tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "one.md").write_text("# One\n" + "\n```mermaid\nflowchart LR\n```\n" * 2)
    browser = tmp_path / "browser"
    browser.touch()
    state = SimpleNamespace(
        env={
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_RUN_ID": "123",
            "NPM_CONFIG_REGISTRY": "https://registry.example.invalid/",
        },
        calls=[],
        profiles=[],
        ready=True,
        owned=True,
        fail=False,
        running=False,
    )
    monkeypatch.setattr(verify_docs, "ROOT", tmp_path)
    monkeypatch.setattr(verify_docs, "environment", lambda: state.env.copy())
    monkeypatch.setattr(verify_docs, "renderer_launcher", lambda: ["npx"])
    monkeypatch.setattr(verify_docs, "renderer_browser", lambda path, env: (path, "1.2.3.4"))
    monkeypatch.setattr(
        verify_docs.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout=str(browser))
    )

    class Process:
        def __init__(self, args, *, env, stdout, **kwargs):
            assert not state.running
            state.running = True
            if args[-1] == "--version":
                state.calls.append("prepare")
                stdout.write("12.0.0\n")
                return
            state.calls.append("render")
            assert "--offline" in args and "--yes=false" in args
            config = json.loads(Path(args[args.index("-p") + 1]).read_text(encoding="utf-8"))
            self.profile = Path(config["userDataDir"])
            assert not any(profile.exists() for profile in state.profiles)
            state.profiles.append(self.profile)
            if state.ready:
                (self.profile / "DevToolsActivePort").write_text("1234\n/private-endpoint")
            self.output = Path(args[args.index("-o") + 1])
            self.log = stdout
            self.polls = 0

        def poll(self):
            self.polls += 1
            return None if self.polls == 1 else self.wait(0)

        def children(self, recursive):
            assert recursive
            if not state.owned:
                return []
            return [
                SimpleNamespace(cmdline=lambda: [str(browser), f"--user-data-dir={self.profile}"])
            ]

        def wait(self, timeout):
            assert 0 <= timeout <= 300
            if hasattr(self, "output"):
                if state.fail:
                    self.log.write("parse error on line 1: private-source")
                    return 1
                self.output.write_text('<svg viewBox="0 0 1 1"><g/><g/><g/><g/></svg>')
            return 0

    monkeypatch.setattr(verify_docs.psutil, "Popen", Process)
    monkeypatch.setattr(verify_docs, "WindowsJob", lambda: None)
    monkeypatch.setattr(verify_docs, "stop", lambda processes: setattr(state, "running", False))
    return state


@pytest.mark.parametrize("setting", [None, "", "0", "true", "1 "])
def test_diagnostics_preserve_the_ordinary_full_run(
    verify_docs, renderer, tmp_path, capsys, monkeypatch, setting
):
    if setting is not None:
        monkeypatch.setenv("MERMAID_DIAGNOSTICS", setting)
    renderer.env.update(MERMAID_SLOT="1", MERMAID_KEY="old", MERMAID_RESTORE="hit")
    (tmp_path / "allegro-mermaid").mkdir()
    for name in (
        "mermaid-evidence.json",
        "mermaid-measurements.json",
        "allegro-mermaid/renderer.json",
    ):
        (tmp_path / name).write_text("not a valid input")
    verify_docs.main()
    assert renderer.calls == ["prepare", "render", "render"]
    records = events(capsys)
    assert [r.get("event") for r in records[:-1]] == [
        "diagram_renderer_prepare_started",
        "diagram_renderer_prepared",
        "diagram_render_started",
        "diagram_render_passed",
        "diagram_render_started",
        "diagram_render_passed",
    ]
    assert records[-1]["result"] == "documentation_verified"
    assert records[-1]["rendered_mermaid_diagrams"] == 2
    assert [r["diagram_index"] for r in records if "diagram_index" in r] == [0, 0, 1, 1]

    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    renderer.calls.clear()
    verify_docs.main()
    observed = events(capsys)
    assert [r for r in observed if r.get("event") != "documentation_timing"] == records
    assert len(observed) == len(records) + 12
    assert renderer.calls == ["prepare", "render", "render"]
    assert len(set(renderer.profiles)) == 4
    assert not renderer.running and not any(p.exists() for p in renderer.profiles)


@pytest.mark.parametrize(
    "options",
    [["--prepare"], ["--verify-prepared"], ["--benchmark", "report"], ["--compare", "old.json"]],
)
def test_removed_options_cannot_run_partial_or_comparison_paths(
    verify_docs, renderer, options, capsys
):
    with pytest.raises(SystemExit) as error:
        verify_docs.main(options)
    assert error.value.code != 0
    assert not renderer.calls and not events(capsys)


def test_full_timing_and_single_preparation(verify_docs, renderer, capsys, monkeypatch):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    verify_docs.main()
    records = events(capsys)
    assert renderer.calls == ["prepare", "render", "render"]
    assert len(set(renderer.profiles)) == 2 and not renderer.running
    assert all(not profile.exists() for profile in renderer.profiles)
    assert records[-1] == {
        "result": "documentation_verified",
        "documents": 1,
        "rendered_mermaid_diagrams": 2,
        "browser_version": "1.2.3.4",
    }
    timings = [e for e in records if e.get("event") == "documentation_timing"]
    phases = ["launcher", "browser_startup", "render", "svg"]
    assert [e["phase"] for e in timings] == (
        ["documents", "preparation"] + phases * 2 + ["rendering", "total"]
    )
    assert all(e["outcome"] == "passed" and e["elapsed_ms"] >= 0 for e in timings)
    assert len({e["run"] for e in timings}) == 1
    starts = [e for e in timings if e["phase"] == "browser_startup"]
    assert [(e["diagram_index"], e["line"]) for e in starts] == [(0, 3), (1, 7)]
    assert all(e["poll_ms"] > 0 and e["document"] == "docs/one.md" for e in starts)
    assert "private-endpoint" not in str(records)


def test_observed_boundaries_use_monotonic_intervals_not_probe_or_cleanup_time(
    verify_docs, tmp_path, capsys, monkeypatch
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    now = 0
    monkeypatch.setattr(verify_docs.time, "monotonic_ns", lambda: now)
    timings = verify_docs.Timings(now)
    location = verify_docs.DiagramLocation(Path("docs/one.md"), 3, 0)
    observation = verify_docs.BrowserObservation(timings, location, tmp_path)
    with timings.phase("total"), timings.phase("rendering"):
        with observation.measure():
            observation.launched = now  # A valid clock sample, not a missing boundary.
            observation.ready = 5_000_000
            observation.finished = 17_000_000
            now = 20_000_000
    assert [(e["phase"], e["elapsed_ms"]) for e in events(capsys)] == [
        ("launcher", 0),
        ("browser_startup", 5),
        ("render", 12),
        ("rendering", 20),
        ("total", 20),
    ]


@pytest.mark.parametrize("missing", ["ready", "owned"])
def test_missing_readiness_is_not_a_zero_duration_success(
    verify_docs, renderer, capsys, missing, monkeypatch
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    setattr(renderer, missing, False)
    verify_docs.main()
    records = events(capsys)
    assert records[-1]["result"] == "documentation_verified"
    assert renderer.calls == ["prepare", "render", "render"]
    assert len([e for e in records if "phase" in e]) == 12
    for e in records:
        if e.get("phase") in {"total", "rendering", "svg"}:
            assert e["outcome"] == "passed" and e["elapsed_ms"] >= 0
    for phase in ("browser_startup", "render"):
        observations = [e for e in records if e.get("phase") == phase]
        assert len(observations) == 2
        assert all(e["outcome"] == "unavailable" and e["elapsed_ms"] is None for e in observations)


@pytest.mark.parametrize("missing", ["owned", "ready"])
def test_interruption_omits_unreached_phases(verify_docs, renderer, capsys, monkeypatch, missing):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    renderer.fail = True
    setattr(renderer, missing, False)
    with pytest.raises(verify_docs.RendererError, match="diagram_syntax_invalid"):
        verify_docs.main()
    records = events(capsys)
    timings = [e for e in records if e.get("event") == "documentation_timing"]
    entered = ["documents", "preparation", "launcher"]
    if missing == "ready":
        entered.append("browser_startup")
    assert [e["phase"] for e in timings] == [*entered, "rendering", "total"]
    assert all(e["outcome"] == "failed" and e["elapsed_ms"] >= 0 for e in timings[-3:])
    assert renderer.calls == ["prepare", "render"] and not renderer.running
    assert not any("result" in e for e in records)


def test_failed_render_reports_interrupted_totals_without_summary(
    verify_docs, renderer, capsys, monkeypatch
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    renderer.fail = True
    with pytest.raises(RuntimeError, match="diagram_syntax_invalid"):
        verify_docs.main()
    records = events(capsys)
    assert not renderer.running and renderer.calls == ["prepare", "render"]
    assert "private-source" not in str(records)
    assert not any("result" in event for event in records)
    assert records[-1] == {
        "event": "documentation_failed",
        "document": "docs/one.md",
        "line": 3,
        "diagram_index": 0,
        "category": "diagram_renderer_failed:diagram_syntax_invalid",
    }
    failure = next(e for e in records if e.get("phase") == "render")
    assert failure["category"] == "diagram_renderer_failed:diagram_syntax_invalid"
    assert [e["phase"] for e in records if e.get("outcome") == "failed"] == [
        "render",
        "rendering",
        "total",
    ]


@pytest.mark.parametrize(
    "text,category",
    [
        ("# Two\n[broken](absent.md)", "invalid_local_document_link"),
        ("# Two\n![broken](missing.png)", "invalid_local_document_link"),
        ("# Two\n[broken](one.md#absent)", "invalid_local_document_fragment"),
        ("# Two\n# Three", "document_requires_one_title"),
        ("# Two\n[bad](%00)", "invalid_local_document_link"),
    ],
)
def test_invalid_document_stops_before_any_render(
    verify_docs, renderer, tmp_path, text, category, capsys, monkeypatch
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    referring = tmp_path / "docs/two.md"
    referring.write_text(text)
    with pytest.raises(ValueError, match=category) as failure:
        verify_docs.main()
    assert "two.md" in str(failure.value)
    assert not renderer.calls
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "document": "docs/two.md",
        "category": category,
    }


@pytest.mark.parametrize("diagnostics", [False, True])
def test_preparation_failure_never_prints_child_arguments(
    verify_docs, renderer, monkeypatch, capsys, diagnostics
):
    if diagnostics:
        monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")

    def fail(*args, **kwargs):
        raise verify_docs.subprocess.CalledProcessError(1, ["private-probe-argument"])

    monkeypatch.setattr(verify_docs.subprocess, "run", fail)
    if not diagnostics:
        with pytest.raises(verify_docs.subprocess.CalledProcessError):
            verify_docs.main()
        assert events(capsys) == []
    else:
        assert verify_docs.cli([]) == 1
        output = capsys.readouterr()
        assert not output.err and "private-probe-argument" not in output.out
        records = [json.loads(line) for line in output.out.splitlines()]
        assert records[-1] == {"event": "documentation_failed", "category": "preparation_failed"}
        assert not any("result" in record for record in records)
    assert not renderer.calls


def test_cancelled_preparation_returns_nonzero_without_a_diagram(
    verify_docs, renderer, monkeypatch, capsys
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")

    def interrupt(values):
        raise KeyboardInterrupt

    monkeypatch.setattr(verify_docs, "prepared_browser", interrupt)
    assert verify_docs.cli([]) == 130
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "category": "validation_cancelled",
    }
    assert not renderer.calls


@pytest.mark.parametrize("cancel", [False, True])
def test_locked_profile_does_not_replace_the_primary_failure(
    verify_docs, renderer, monkeypatch, capsys, cancel
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    cleanup = verify_docs.tempfile.TemporaryDirectory.cleanup
    attempted = []

    def locked(directory):
        attempted.append(directory)
        raise PermissionError("private-profile-path")

    def stop(processes):
        renderer.running = False
        if renderer.profiles:
            raise RuntimeError("private-process-detail")

    def interrupted(self, process, timeout):
        if cancel:
            raise KeyboardInterrupt
        raise verify_docs.subprocess.TimeoutExpired("private-command", timeout)

    monkeypatch.setattr(verify_docs.tempfile.TemporaryDirectory, "cleanup", locked)
    monkeypatch.setattr(verify_docs, "stop", stop)
    monkeypatch.setattr(verify_docs.BrowserObservation, "wait", interrupted)
    try:
        code = verify_docs.cli([])
    finally:
        if attempted:
            cleanup(attempted[0])
    assert code == (130 if cancel else 1)
    assert renderer.calls == ["prepare", "render"]
    assert len({entry.name for entry in attempted}) == 1
    output = capsys.readouterr()
    assert not output.err and "private-" not in output.out
    records = [json.loads(line) for line in output.out.splitlines()]
    assert not any("result" in r for r in records)
    (failure,) = [r for r in records if r["event"] == "documentation_failed"]
    assert failure == {
        "event": "documentation_failed",
        "category": "diagram_renderer_cancelled"
        if cancel
        else "diagram_renderer_timeout:launcher_or_package",
        "cleanup_failures": ["renderer_process_cleanup_failed", "renderer_profile_cleanup_failed"],
        "document": "docs/one.md",
        "line": 3,
        "diagram_index": 0,
    }


def test_transient_profile_lock_is_released_without_another_render(
    verify_docs, renderer, monkeypatch, capsys
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    cleanup = verify_docs.tempfile.TemporaryDirectory.cleanup
    locked_once = []

    def release_late(directory):
        if not locked_once:
            locked_once.append(directory)
            raise PermissionError("private-profile-path")
        cleanup(directory)

    monkeypatch.setattr(verify_docs.tempfile.TemporaryDirectory, "cleanup", release_late)
    try:
        code = verify_docs.cli([])
        assert code == 0 and events(capsys)[-1]["result"] == "documentation_verified"
        assert renderer.calls == ["prepare", "render", "render"]
        assert all(not profile.parent.exists() for profile in renderer.profiles)
    finally:
        if locked_once:
            cleanup(locked_once[0])


def test_cleanup_failure_alone_fails_without_publishing_private_details(
    verify_docs, renderer, monkeypatch, capsys
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")

    def stop(processes):
        renderer.running = False
        if renderer.profiles:
            raise PermissionError("private-process-path")

    monkeypatch.setattr(verify_docs, "stop", stop)
    assert verify_docs.cli([]) == 1
    assert renderer.calls == ["prepare", "render"]
    assert not renderer.profiles[0].parent.exists()
    assert only_failure(capsys) == {
        "event": "documentation_failed",
        "category": "renderer_process_cleanup_failed",
        "document": "docs/one.md",
        "line": 3,
        "diagram_index": 0,
    }


def test_default_failed_render_keeps_the_renderer_log(verify_docs, renderer, tmp_path):
    renderer.fail = True
    with pytest.raises(verify_docs.RendererError, match="diagram_syntax_invalid"):
        verify_docs.main()
    log = tmp_path / "code/tools/test-results/diagrams/renderer-0.log"
    assert "parse error on line 1" in log.read_text(encoding="utf-8")
    assert not renderer.running and not renderer.profiles[0].parent.exists()


@pytest.mark.parametrize(
    "svg",
    [
        None,
        "<svg",
        '<notsvg viewBox="0 0 1 1"><g/><g/><g/><g/></notsvg>',
        '<svg xmlns="urn:other" viewBox="0 0 1 1"><g/><g/><g/><g/></svg>',
        '<svg viewBox="0 0 0 1"><g/><g/><g/><g/></svg>',
        '<svg viewBox="0 0 1 -1"><g/><g/><g/><g/></svg>',
        '<svg viewBox="0 0 NaN 1"><g/><g/><g/><g/></svg>',
        '<svg viewBox="0 0 1 inf"><g/><g/><g/><g/></svg>',
        '<svg viewBox="bad 0 1 1"><g/><g/><g/><g/></svg>',
        '<svg viewBox="0 0 1 1"><g/><g/><g/></svg>',
    ],
)
def test_missing_or_invalid_svg_cannot_reuse_a_previous_result(
    verify_docs, renderer, tmp_path, monkeypatch, capsys, svg
):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    output = tmp_path / "code/tools/test-results/diagrams"
    output.mkdir(parents=True)
    valid = '<svg viewBox="0 0 1 1"><g/><g/><g/><g/></svg>'
    (output / "one-0.svg").write_text(valid)

    def execute(arguments, values, log, observation=None):
        if arguments[-1] == "--version":
            log.write_text("12.0.0\n")
            return
        rendered = Path(arguments[arguments.index("-o") + 1])
        assert not rendered.exists()
        if svg is not None:
            rendered.write_text(svg)

    monkeypatch.setattr(verify_docs, "run_renderer", execute)
    with pytest.raises(verify_docs.RendererError, match="rendered_diagram_empty_or_invalid"):
        verify_docs.main()
    records = events(capsys)
    assert records[-1] == {
        "event": "documentation_failed",
        "document": "docs/one.md",
        "line": 3,
        "diagram_index": 0,
        "category": "rendered_diagram_empty_or_invalid",
    }
    assert not any(r["event"] == "diagram_render_passed" for r in records)
    assert not (output / "one-0.svg").exists()


@pytest.mark.parametrize("diagnostics", [False, True])
def test_render_is_offline_in_a_fresh_sandbox(
    verify_docs, renderer, tmp_path, monkeypatch, diagnostics
):
    if diagnostics:
        monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    diagrams = verify_docs.validate_documents([tmp_path / "docs/one.md"], tmp_path)
    profiles = []

    def execute(arguments, values, log, observation):
        assert values["NPM_CONFIG_OFFLINE"] == "true"
        config = json.loads(Path(arguments[arguments.index("-p") + 1]).read_text(encoding="utf-8"))
        assert config["executablePath"] == "browser"
        assert "--no-sandbox" not in config["args"]
        assert "--disable-setuid-sandbox" not in config["args"]
        assert "--proxy-bypass-list=<-loopback>" in config["args"]
        assert "--host-resolver-rules=MAP * ~NOTFOUND" in config["args"]
        assert any(arg.startswith("--proxy-server=") for arg in config["args"])
        profile = Path(config["userDataDir"])
        assert profile.is_dir() and not any(p.exists() for p in profiles)
        if diagnostics:
            assert observation.profile == profile
        else:
            assert observation is None
        profiles.append(profile)
        Path(arguments[arguments.index("-o") + 1]).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 0 1 1"><g/><g/><g/><g/></svg>'
        )

    monkeypatch.setattr(verify_docs, "run_renderer", execute)
    verify_docs.render(diagrams, renderer.env, tmp_path, verify_docs.Timings(1), "browser")
    assert len(set(profiles)) == 2 and not any(p.exists() for p in profiles)


@pytest.mark.skipif(
    os.environ.get("GITHUB_JOB") not in ("native", "windows")
    and os.environ.get("CALLER_MERMAID_TESTS") != "1",
    reason="native CI or CALLER_MERMAID_TESTS=1 with a prepared sandboxed browser",
)
def test_real_isolated_mermaid_syntax_and_offline_image(verify_docs, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_error(404)

    values = verify_docs.environment()
    if values.get("GITHUB_ACTIONS") == "true":
        # Native tools tests precede Playwright's browser install; use the same CI Chrome.
        browser, _ = verify_docs.renderer_browser("", values)
    else:
        browser, _ = verify_docs.prepared_browser(values)
    verify_docs.prepare(values, tmp_path)
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/image.png"
            cases = [
                ("A --> B", None),
                ("A --> ]", "diagram_renderer_failed:diagram_syntax_invalid"),
                (
                    f'A@{{ img: "{url}", label: "image", w: 50, h: 50 }} --> B',
                    "diagram_network_blocked",
                ),
            ]
            for source, category in cases:
                path = tmp_path / "example.md"
                path.write_text(f"# Title\n\n```mermaid\nflowchart LR\n{source}\n```\n")
                diagrams = verify_docs.validate_documents([path], tmp_path)
                args = diagrams, values, tmp_path, verify_docs.Timings(1), browser
                if category:
                    with pytest.raises(verify_docs.RendererError, match=category):
                        verify_docs.render(*args)
                    failure = next(e for e in events(capsys) if e.get("outcome") == "failed")
                    assert failure["document"] == "example.md" and failure["line"] == 3
                    assert failure["category"] == category
                else:
                    verify_docs.render(*args)
                    assert events(capsys)[-1]["event"] == "diagram_render_passed"
        finally:
            server.shutdown()
            thread.join()
    assert not requests
