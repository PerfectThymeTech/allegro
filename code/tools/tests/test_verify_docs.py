"""Full-corpus Markdown checks and stable Mermaid source locations."""

import base64
import hashlib
import json
import os
import sys
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def verify_docs(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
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
    diagrams = verify_docs.validate_documents(paths, tmp_path).diagrams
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
        "![image](../image.png) [self](#first) [external](https://example.org)\n",
        encoding="utf-8",
    )
    (tmp_path / "image.png").touch()
    (docs / "second file.md").write_text("# Second\n\n## Again\n\n## Again\n", encoding="utf-8")

    corpus = verify_docs.validate_documents(verify_docs.discover_documents(tmp_path), tmp_path)
    assert not corpus.diagrams
    assert corpus.documents[Path("docs/first.md")].references == {
        Path("docs/second file.md"): {"again", "again-1"},
        Path("image.png"): set(),
        Path("docs/first.md"): {"first"},
    }
    target = corpus.documents[Path("docs/second file.md")]
    assert target.title == "Second"
    assert target.fragments == {"second", "again", "again-1"}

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


def test_empty_diagram_reports_safe_relative_location(verify_docs, tmp_path, capsys):
    path = tmp_path / "empty.md"
    path.write_text("# Title\n\n```mermaid\nflowchart LR\n```\n\n```mermaid\n\n```\n")
    with pytest.raises(ValueError, match="empty_mermaid_diagram: empty.md:7"):
        verify_docs.validate_documents([path], tmp_path)
    assert events(capsys) == [
        {
            "event": "diagram_render_failed",
            "document": "empty.md",
            "line": 7,
            "diagram_index": 1,
            "category": "empty_mermaid_diagram",
        }
    ]


def test_missing_corpus_fails_before_renderer_preparation(verify_docs, tmp_path, monkeypatch):
    monkeypatch.setattr(verify_docs, "ROOT", tmp_path)
    monkeypatch.setattr(verify_docs, "renderer_launcher", lambda: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="root_documentation_required"):
        verify_docs.main()
    (tmp_path / "docs").mkdir()
    with pytest.raises(RuntimeError, match="no_architecture_diagrams_found"):
        verify_docs.main()


def events(capsys):
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.fixture
def benchmark_runs():
    runs = []
    for system in ("win32", "linux"):
        for state in ("cold", "warm"):
            for i in range(20):
                for path in ("existing", "candidate"):
                    candidate = path == "candidate"
                    slot = i % 2 + 1
                    runs.append(
                        {
                            "revision": "a" * 40,
                            "run": str(100 + i // 2),
                            "attempt": "1",
                            "slot": slot,
                            "order": slot if not candidate else 3 - slot,
                            "system": system,
                            "arch": "x64",
                            "node": "24.22.3",
                            "cli": "12.0.0",
                            "browser": "1.2.3.4",
                            "state": state,
                            "path": path,
                            "scope": "full",
                            "result": "documentation_verified",
                            "documents": 2,
                            "diagrams": 1,
                            "locations": [
                                {"document": "b" * 64, "line": 2, "index": 0, "svg": "passed"}
                            ],
                            "phases_ms": {
                                "preparation": 10,
                                "documents": 1,
                                "rendering": 40,
                                "launcher": 5,
                                "browser_startup": 10,
                                "render": 20,
                                "svg": 1,
                                "total": 100 + i - (0.0001 if candidate else 0),
                            },
                            "peak_bytes": 4096,
                            "sample_ms": 100,
                            "cache_bytes": 123,
                            "restore": (
                                {"outcome": "miss", "ms": 1, "bytes": 0}
                                if state == "cold"
                                else {"outcome": "hit", "ms": 2, "bytes": 123}
                            )
                            if candidate
                            else None,
                            "save": {"outcome": "saved", "ms": 1, "bytes": 123}
                            if candidate and state == "cold"
                            else None,
                        }
                    )
    return runs


def test_benchmark_unrounded_independent_distributions(verify_docs, benchmark_runs):
    # Change which pair has the slowest candidate; don't take percentiles of paired deltas.
    candidates = benchmark_runs[1:40:2]
    for i, run in enumerate(candidates):
        run["phases_ms"]["total"] = 118 - i
    candidates[0]["phases_ms"]["total"] = 500
    report = verify_docs.benchmark_comparison(benchmark_runs[::-1])
    assert report["win32"]["qualified"] and report["linux"]["qualified"]
    cold = report["win32"]["cold"]
    assert cold["pairs"] == 20 and cold["hypothesis"] == "below"
    assert cold["existing"]["total"] == {"median": 109.5, "p95": 118}
    assert cold["candidate"]["total"] == {"median": 108.5, "p95": 117}
    assert cold["savings"]["total"] == {"median": 1, "p95": 1}
    assert cold["existing"]["browser_startup"] == {"median": 10, "p95": 10}
    assert report["linux"]["warm"]["savings"]["total"]["median"] == pytest.approx(0.0001)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("browser", "2.0.0.0"),
        ("arch", "arm64"),
        ("node", "24.22.4"),
        ("cli", "12.0.1"),
        ("revision", "c" * 40),
        ("run", "999"),
        ("attempt", "2"),
        ("slot", 2),
        ("order", 1),
        ("scope", "limited"),
        ("documents", 3),
        ("diagrams", 2),
        ("result", "failed"),
        ("locations", [{"document": "b" * 64, "line": 4, "index": 0, "svg": "passed"}]),
        ("locations", [{"document": "b" * 64, "line": 2, "index": 0, "svg": "failed"}]),
    ],
)
def test_benchmark_incomparable_warm_pair_disqualifies_only_windows(
    verify_docs, benchmark_runs, field, bad
):
    benchmark_runs[41][field] = bad
    report = verify_docs.benchmark_comparison(benchmark_runs)
    assert not report["win32"]["qualified"]
    assert report["linux"]["qualified"]


@pytest.mark.parametrize("missing", ["leg", "pair", "phase", "state", "duplicate", "invalid"])
def test_benchmark_never_pools_or_discards_missing_evidence(verify_docs, benchmark_runs, missing):
    if missing == "leg":
        del benchmark_runs[1]
    elif missing == "pair":
        del benchmark_runs[:2]
    elif missing == "state":
        del benchmark_runs[:40]
    elif missing == "duplicate":
        benchmark_runs[2:4] = benchmark_runs[:2]
    elif missing == "phase":
        del benchmark_runs[1]["phases_ms"]["browser_startup"]
    else:
        benchmark_runs[1]["phases_ms"]["total"] = float("nan")
    report = verify_docs.benchmark_comparison(benchmark_runs)
    assert not report["win32"]["qualified"]
    assert report["linux"]["qualified"]


@pytest.mark.parametrize(("index", "value"), [(18, 118), (18, 118.5), (9, 109.0001)])
def test_benchmark_cold_tie_or_regression_blocks_only_one_platform(
    verify_docs, benchmark_runs, index, value
):
    benchmark_runs[2 * index + 1]["phases_ms"]["total"] = value
    report = verify_docs.benchmark_comparison(benchmark_runs)
    assert not report["win32"]["qualified"]
    assert report["linux"]["qualified"]


def test_benchmark_rejects_different_revision_sets(verify_docs, benchmark_runs):
    assert not verify_docs.benchmark_comparison(benchmark_runs[:80])["win32"]["qualified"]
    for run in benchmark_runs:
        if run["system"] == "linux":
            run["revision"] = "d" * 40
    report = verify_docs.benchmark_comparison(benchmark_runs)
    assert not any(system["qualified"] for system in report.values())


@pytest.mark.parametrize(
    ("index", "key", "value"),
    [
        (1, "restore", None),
        (1, "restore", {"outcome": "hit", "bytes": 123, "ms": 1}),
        (1, "save", {"outcome": "saved", "bytes": 123}),
        (1, "save", {"outcome": "failed", "bytes": 123, "ms": 1}),
        (41, "restore", {"outcome": "hit", "bytes": 0, "ms": 1}),
        (41, "restore", {"outcome": "miss", "bytes": 0, "ms": 1}),
        (41, "save", {"outcome": "saved", "bytes": 123, "ms": 1}),
        (0, "peak_bytes", 0),
        (0, "sample_ms", None),
        (1, "cache_bytes", -1),
    ],
)
def test_benchmark_requires_observed_transfers_and_costs(
    verify_docs, benchmark_runs, index, key, value
):
    benchmark_runs[index][key] = value
    assert not verify_docs.benchmark_comparison(benchmark_runs)["win32"]["qualified"]


def test_benchmark_reports_costs_and_hypothesis_per_state(verify_docs, benchmark_runs):
    for run in benchmark_runs:
        if run["path"] == "existing":
            run["phases_ms"]["total"] += 160_000
    report = verify_docs.benchmark_comparison(benchmark_runs)
    assert report["win32"]["warm"]["hypothesis"] == "within"
    assert report["linux"]["cold"]["hypothesis"] == "above"
    stats = report["linux"]["cold"]["candidate"]
    assert stats["restore"] == stats["save"] == {"median": 1, "p95": 1}
    assert stats["runner_minutes"] == pytest.approx(20 * 109.4999 / 60_000)
    assert stats["peak_bytes"] == 4096 and stats["cache_bytes"] == 20 * 123


def test_benchmark_rejects_corrupt_warm_downloads_without_fetching(verify_docs, candidate):
    with verify_docs.candidate_renderer(candidate.downloads) as cold:
        key = cold.key
    next(candidate.downloads.iterdir()).write_bytes(b"bad")
    with pytest.raises(verify_docs.RendererError, match="benchmark_restore_invalid"):
        with verify_docs.candidate_renderer(candidate.downloads, key, require_hit=True):
            pytest.fail("unverified warm install")
    assert candidate.installs == [False]


@pytest.fixture
def benchmark_job(verify_docs, renderer, monkeypatch):
    renderer.env.update(
        GITHUB_JOB="benchmark-mermaid",
        GITHUB_ACTIONS="true",
        GITHUB_SHA="a" * 40,
        GITHUB_RUN_ATTEMPT="2",
        MERMAID_SLOT="1",
        MERMAID_KEY="benchmark-mermaid-123-2-1-test",
        MERMAID_SAVE="success",
        PRIVATE_VALUE="private-token",
    )
    monkeypatch.setattr(
        verify_docs, "node_runtime", lambda values: ("node", "linux", "x64", "24.22.3")
    )
    return renderer


@pytest.mark.parametrize("slot", [1, 2])
def test_benchmark_measures_transfers_once_and_only_publishes_evidence(
    verify_docs, benchmark_job, slot, monkeypatch, tmp_path, capsys
):
    env = benchmark_job.env
    env.update(MERMAID_SLOT=str(slot), MERMAID_KEY=f"benchmark-mermaid-123-2-{slot}-test")
    now = 1_000_000_000
    monkeypatch.setattr(verify_docs.time, "monotonic_ns", lambda: now)
    original = verify_docs.prepare

    def prepare(values, output):
        cache = Path(values["NPM_CONFIG_CACHE"])
        assert not (cache / "_npx").exists()
        seed = cache / "_cacache/blob"
        if seed.exists():
            assert values["NPM_CONFIG_OFFLINE"] == "true"
            assert seed.read_bytes() == b"baseline"
        else:
            assert "NPM_CONFIG_OFFLINE" not in values
            seed.parent.mkdir(parents=True)
            seed.write_bytes(b"baseline")
        original(values, output)

    @contextmanager
    def direct(downloads, matched, *, prefix, require_hit):
        assert prefix == f"benchmark-mermaid-123-2-{slot}-"
        if require_hit:
            assert matched == env["MERMAID_KEY"] and (downloads / "blob").read_bytes() == b"blob"
        else:
            assert matched is None and not downloads.exists()
            downloads.mkdir()
            (downloads / "blob").write_bytes(b"blob")
        yield verify_docs.Candidate(
            ["node", "cli.js", "--offline", "--yes=false"], prefix + "test", require_hit
        )

    monkeypatch.setattr(verify_docs, "prepare", prepare)
    monkeypatch.setattr(verify_docs, "candidate_renderer", direct)
    for state in ("cold", "warm"):
        if slot == 1:
            verify_docs.main(["--benchmark", f"existing-{state}"])
        verify_docs.main(["--benchmark", f"start-{state}"])
        env["MERMAID_RESTORE"] = "miss" if state == "cold" else "hit"
        now += 2_500_000
        if state == "warm":
            (tmp_path / "saved").rename(tmp_path / "mermaid-downloads")
        verify_docs.main(["--benchmark", f"candidate-{state}"])
        if state == "cold":
            now += 4_000_000
            verify_docs.main(["--benchmark", "finish-save"])
            (tmp_path / "mermaid-downloads").rename(tmp_path / "saved")
        if slot == 2:
            verify_docs.main(["--benchmark", f"existing-{state}"])
    verify_docs.main(["--benchmark", "report"])
    evidence = tmp_path / "mermaid-evidence.json"
    raw = evidence.read_text()
    for private in ("private-token", "https:", "docs/one.md", "flowchart", "cli.js", str(tmp_path)):
        assert private not in raw
    runs = json.loads(raw)
    assert len(runs) == 4
    for run in runs:
        assert run["scope"] == "full" and run["documents"] == 1 and run["diagrams"] == 2
        assert [item["line"] for item in run["locations"]] == [3, 7]
        assert run["peak_bytes"] > 0 and run["sample_ms"] == 100
        if run["path"] == "existing":
            assert run["restore"] is run["save"] is None and run["order"] == slot
        else:
            assert run["order"] == 3 - slot
            assert run["poll_ms"] == verify_docs.POLL_MS
            assert run["restore"]["ms"] == 2.5
            if run["state"] == "cold":
                assert run["save"] == {"outcome": "saved", "ms": 4, "bytes": 4}
                assert run["phases_ms"]["total"] == 6.5
            else:
                assert run["save"] is None and run["phases_ms"]["total"] == 2.5
    capsys.readouterr()
    verify_docs.main(["--compare", str(evidence)])
    summary = json.loads(capsys.readouterr().out)["linux"]
    assert summary["cold"]["pairs"] == summary["warm"]["pairs"] == 1
    assert not summary["qualified"]


@pytest.mark.parametrize("failure", ["no_clock", "unexpected_hit", "renderer"])
def test_benchmark_incomplete_job_retains_fixed_failure_without_raw_diagnostics(
    verify_docs, benchmark_job, tmp_path, failure, monkeypatch
):
    def fail(*args):
        raise ValueError("private-token")

    monkeypatch.setattr(verify_docs, "benchmark_leg", fail)
    if failure != "no_clock":
        verify_docs.main(["--benchmark", "start-cold"])
    benchmark_job.env["MERMAID_RESTORE"] = "hit" if failure == "unexpected_hit" else "miss"
    with pytest.raises(verify_docs.RendererError, match="benchmark_"):
        verify_docs.main(["--benchmark", "candidate-cold"])
    with pytest.raises(verify_docs.RendererError, match="benchmark_incomplete"):
        verify_docs.main(["--benchmark", "report"])
    raw = (tmp_path / "mermaid-evidence.json").read_text()
    assert "private-token" not in raw
    assert sorted(run["result"] for run in json.loads(raw)) == ["failed"] + ["incomplete"] * 3


def test_benchmark_failed_save_retains_clock_and_cannot_count(
    verify_docs, benchmark_job, benchmark_runs, tmp_path
):
    env = benchmark_job.env
    env["MERMAID_SAVE"] = "failure"
    leg = benchmark_runs[1]
    leg.update(system="linux", run="123", attempt="2", slot=1, save=None)
    state = {"legs": {"candidate-cold": leg}, "start-cold": 1_000_000, "start-save": 4_000_000}
    (tmp_path / "mermaid-measurements.json").write_text(json.dumps(state))
    verify_docs.benchmark("finish-save", env, 7_000_000)
    with pytest.raises(verify_docs.RendererError, match="benchmark_incomplete"):
        verify_docs.main(["--benchmark", "report"])
    failed = json.loads((tmp_path / "mermaid-evidence.json").read_text())[0]
    assert failed["save"] == {"ms": 3, "bytes": 123, "outcome": "failed"}
    assert failed["phases_ms"]["total"] == 6


@pytest.fixture
def candidate(verify_docs, tmp_path, monkeypatch):
    tool = tmp_path / "mermaid"
    tool.mkdir()
    cli = "@mermaid-js/mermaid-cli"
    manifest = {"name": "allegro-mermaid", "version": "1.0.0", "dependencies": {cli: "12.0.0"}}
    (tool / "package.json").write_text(json.dumps({**manifest, "private": True}))
    payload = b"test package"
    digest = hashlib.sha512(payload).digest()
    package = {
        "version": "12.0.0",
        "resolved": f"https://registry.npmjs.org/{cli}/-/mermaid-cli-12.0.0.tgz",
        "integrity": "sha512-" + base64.b64encode(digest).decode(),
    }
    lock = tool / "package-lock.json"
    lock.write_text(
        json.dumps(
            {"lockfileVersion": 3, "packages": {"": manifest, f"node_modules/{cli}": package}}
        )
    )
    state = SimpleNamespace(
        downloads=tmp_path / "downloads",
        lock=lock,
        runtime=("win32", "x64", "24.22.3"),
        node=r"C:\Program Files\nodejs\node.exe",
        version="12.0.0",
        installs=[],
        payload=payload,
        registry="https://mirror.example.invalid/npm/",
        fetch_error=False,
    )
    monkeypatch.setattr(verify_docs, "MERMAID", tool)
    monkeypatch.setattr(verify_docs, "node_runtime", lambda values: (state.node, *state.runtime))
    monkeypatch.setattr(verify_docs, "renderer_launcher", lambda tool: ["node", f"{tool}-cli.js"])
    monkeypatch.setattr(verify_docs, "environment", lambda: {"NPM_CONFIG_REGISTRY": state.registry})

    def execute(arguments, values, log, *, cwd, timeout):
        assert 0 < timeout <= 300
        entry = cwd / "node_modules" / cli / "src/cli.js"
        if "ci" in arguments:
            assert not entry.exists() and cwd != tool
            assert {"--ignore-scripts", "--no-audit", "--no-fund"} <= set(arguments)
            assert values["PUPPETEER_SKIP_DOWNLOAD"] == "true"
            assert state.registry + cli in (cwd / "package-lock.json").read_text()
            cache = Path(values["NPM_CONFIG_CACHE"]) / "_cacache/content-v2/sha512"
            name = digest.hex()
            blob = cache / name[:2] / name[2:4] / name[4:]
            offline = "--offline" in arguments
            state.installs.append(offline)
            if offline:
                assert blob.read_bytes() == payload
            else:
                assert not blob.exists()
                if state.fetch_error:
                    raise verify_docs.RendererError("diagram_renderer_failed:package_fetch_failed")
                blob.parent.mkdir(parents=True)
                blob.write_bytes(state.payload)
                (cache.parent / "metadata").write_text("must not be saved")
            entry.parent.mkdir(parents=True)
            entry.write_text("fixture")
        else:
            assert arguments == [state.node, str(entry), "--version"]
            log.write_text(state.version + "\n")

    monkeypatch.setattr(verify_docs, "run_renderer", execute)
    return state


def test_candidate_cold_then_verified_offline_in_a_fresh_workspace(verify_docs, candidate):
    with verify_docs.candidate_renderer(candidate.downloads) as cold:
        assert not cold.hit
        assert cold.command[0] == candidate.node
        entry = Path(cold.command[1])
        assert entry.is_file() and not entry.is_relative_to(candidate.downloads)
        assert hashlib.sha256(candidate.lock.read_bytes()).hexdigest() in cold.key
    assert not entry.exists()
    files = [p for p in candidate.downloads.rglob("*") if p.is_file()]
    assert [p.read_bytes() for p in files] == [candidate.payload]
    candidate.registry = "https://unreachable.example.invalid/"
    with verify_docs.candidate_renderer(candidate.downloads, cold.key) as warm:
        assert warm.hit and warm.command != cold.command and warm.key == cold.key
    assert candidate.installs == [False, True]
    assert "example.invalid" not in candidate.lock.read_text()


@pytest.mark.parametrize(
    "reason",
    ["unavailable", "partial", "corrupt", "extra", "link", "platform", "arch", "node", "lock"],
)
def test_candidate_cache_miss_is_one_clean_cold_install(verify_docs, candidate, reason):
    with verify_docs.candidate_renderer(candidate.downloads) as cold:
        key = cold.key
    blob = next(p for p in candidate.downloads.rglob("*") if p.is_file())
    if reason == "unavailable":
        key = None
    elif reason == "partial":
        blob.unlink()
    elif reason == "corrupt":
        blob.write_bytes(b"corrupt")
    elif reason == "extra":
        (candidate.downloads / "metadata").write_text("unexpected")
    elif reason == "link":
        (candidate.downloads.parent / "external").hardlink_to(blob)
    elif reason == "lock":
        candidate.lock.write_text(candidate.lock.read_text() + "\n")
    else:
        runtime = list(candidate.runtime)
        runtime[["platform", "arch", "node"].index(reason)] = "different"
        candidate.runtime = tuple(runtime)
    with verify_docs.candidate_renderer(candidate.downloads, key) as other:
        assert not other.hit
        if reason in {"platform", "arch", "node", "lock"}:
            assert cold.key != other.key
    assert candidate.installs == [False, False]
    assert not (candidate.downloads / "metadata").exists()


def test_candidate_fetch_failure_does_not_fall_back(verify_docs, candidate):
    candidate.fetch_error = True
    with pytest.raises(verify_docs.RendererError, match="package_fetch_failed"):
        with verify_docs.candidate_renderer(candidate.downloads):
            pytest.fail("unexpected fallback")
    assert candidate.installs == [False]
    assert not candidate.downloads.exists()


def test_candidate_renders_every_diagram_directly(verify_docs, candidate, monkeypatch, tmp_path):
    with verify_docs.candidate_renderer(candidate.downloads) as prepared:
        calls = []

        def execute(arguments, values, log, observation):
            assert arguments[:2] == prepared.command
            assert arguments[2] == "-i"
            calls.append(observation.location.index)
            Path(arguments[arguments.index("-o") + 1]).write_text(
                '<svg viewBox="0 0 1 1"><g/><g/><g/><g/></svg>'
            )

        monkeypatch.setattr(verify_docs, "run_renderer", execute)
        monkeypatch.setattr(verify_docs, "renderer_launcher", lambda: pytest.fail("npx called"))
        diagrams = [
            verify_docs.Diagram(verify_docs.DiagramLocation(Path("docs/a.md"), line, i), "graph")
            for i, line in enumerate([2, 7])
        ]
        verify_docs.render(
            verify_docs.Corpus({}, diagrams),
            {},
            tmp_path,
            verify_docs.Timings(1),
            "browser",
            prepared,
        )
        assert calls == [0, 1]


@pytest.mark.parametrize("change", ["payload", "version"])
def test_candidate_bad_fresh_bytes_or_cli_are_fatal(verify_docs, candidate, change):
    if change == "payload":
        candidate.payload = b"wrong bytes"
    else:
        candidate.version = "12.0.1"
    with pytest.raises(RuntimeError, match="mermaid_(integrity|cli_version)_invalid"):
        with verify_docs.candidate_renderer(candidate.downloads):
            pytest.fail("unverified renderer returned")
    assert candidate.installs == [False]
    assert not candidate.downloads.exists()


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
                if "NPM_CONFIG_CACHE" in env:
                    install = Path(env["NPM_CONFIG_CACHE"]) / "_npx/abc"
                    state.entry = install / "node_modules/@mermaid-js/mermaid-cli/src/cli.js"
                    state.entry.parent.mkdir(parents=True)
                    state.entry.touch()
                    shim = install / "node_modules/.bin/mmdc"
                    shim.parent.mkdir()
                    if sys.platform == "win32":
                        state.shim = shim.with_suffix(".cmd")
                        state.shim.touch()
                    else:
                        state.shim = shim
                        state.shim.symlink_to(state.entry)
                    state.lock = install / "package-lock.json"
                    state.lock.write_text("{}")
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
    monkeypatch.setattr(verify_docs, "stop", lambda processes: setattr(state, "running", False))
    return state


@pytest.mark.parametrize("split", [False, True])
def test_full_timing_and_single_preparation(verify_docs, renderer, split, capsys):
    if split:
        verify_docs.main(["--prepare"])
        prepared = events(capsys)
        assert renderer.calls == ["prepare"]
        assert not any("result" in event for event in prepared)
        assert [e["phase"] for e in prepared if "phase" in e] == ["preparation"]
        verify_docs.main(["--verify-prepared"])
    else:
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
        ["documents"] + ([] if split else ["preparation"]) + phases * 2 + ["rendering", "total"]
    )
    assert all(e["outcome"] == "passed" and e["elapsed_ms"] >= 0 for e in timings)
    assert len({e["run"] for e in timings}) == 1
    if split:
        assert timings[0]["run"] == prepared[-1]["run"]
        assert timings[-1]["elapsed_ms"] >= prepared[-1]["elapsed_ms"]
    starts = [e for e in timings if e["phase"] == "browser_startup"]
    assert [(e["diagram_index"], e["line"]) for e in starts] == [(0, 3), (1, 7)]
    assert all(e["poll_ms"] > 0 and e["document"] == "docs/one.md" for e in starts)
    assert "private-endpoint" not in str(records)
    if split:
        with pytest.raises(RuntimeError, match="renderer_handoff"):
            verify_docs.main(["--verify-prepared"])


def test_broken_document_consumes_handoff_and_reports_failure(verify_docs, renderer, capsys):
    verify_docs.main(["--prepare"])
    run = events(capsys)[-1]["run"]
    (verify_docs.ROOT / "docs/broken.md").write_text("# Title\n[link](missing.md)")
    with pytest.raises(ValueError, match="invalid_local_document_link"):
        verify_docs.main(["--verify-prepared"])
    failed = events(capsys)
    assert [e["phase"] for e in failed] == ["documents", "total"]
    assert all(e["outcome"] == "failed" and e["run"] == run for e in failed)
    assert not renderer.entry.exists() and renderer.calls == ["prepare"]


@pytest.mark.parametrize("change", ["missing", "job", "entry", "lock", "shim"])
def test_split_handoff_fails_closed(verify_docs, renderer, change, capsys):
    if change != "missing":
        verify_docs.main(["--prepare"])
        if change == "job":
            renderer.env["GITHUB_RUN_ID"] = "124"
        else:
            if change == "shim":
                renderer.shim.unlink()
            getattr(renderer, change).write_text("changed")
    with pytest.raises(RuntimeError, match="renderer_handoff"):
        verify_docs.main(["--verify-prepared"])
    assert renderer.calls == ([] if change == "missing" else ["prepare"])
    assert not any("result" in event for event in events(capsys))


@pytest.mark.parametrize("missing", ["ready", "owned"])
def test_missing_readiness_is_not_a_zero_duration_success(verify_docs, renderer, capsys, missing):
    setattr(renderer, missing, False)
    verify_docs.main()
    records = events(capsys)
    assert records[-1]["result"] == "documentation_verified"
    for phase in ("browser_startup", "render"):
        observations = [e for e in records if e.get("phase") == phase]
        assert len(observations) == 2
        assert all(e["outcome"] == "unavailable" and e["elapsed_ms"] is None for e in observations)


def test_failed_render_reports_interrupted_totals_without_summary(verify_docs, renderer, capsys):
    renderer.fail = True
    with pytest.raises(RuntimeError, match="diagram_syntax_invalid"):
        verify_docs.main()
    records = events(capsys)
    assert not renderer.running and renderer.calls == ["prepare", "render"]
    assert "private-source" not in str(records)
    assert not any("result" in event for event in records)
    failure = next(e for e in records if e.get("phase") == "render")
    assert failure["category"] == "diagram_renderer_failed:diagram_syntax_invalid"
    assert [e["phase"] for e in records if e.get("outcome") == "failed"] == [
        "render",
        "rendering",
        "total",
    ]


@pytest.mark.parametrize(
    "reference,category",
    [
        ("absent.md", "invalid_local_document_link"),
        ("one.md#absent", "invalid_local_document_fragment"),
    ],
)
def test_invalid_reference_stops_before_any_render(
    verify_docs, renderer, tmp_path, reference, category
):
    referring = tmp_path / "docs/two.md"
    referring.write_text(f"# Two\n\n[broken]({reference})\n")
    with pytest.raises(ValueError, match=category) as failure:
        verify_docs.main()
    assert "two.md" in str(failure.value)
    assert not renderer.calls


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
    corpus = verify_docs.validate_documents([tmp_path / "docs/one.md"], tmp_path)
    output = tmp_path / "output"
    output.mkdir()
    valid = '<svg viewBox="0 0 1 1"><g/><g/><g/><g/></svg>'
    for name in ("one-0.svg", "diagram-0.svg"):
        (output / name).write_text(valid)

    def execute(arguments, values, log, observation):
        rendered = Path(arguments[arguments.index("-o") + 1])
        assert not rendered.exists()
        if svg is not None:
            rendered.write_text(svg)

    monkeypatch.setattr(verify_docs, "run_renderer", execute)
    with pytest.raises(verify_docs.RendererError, match="rendered_diagram_empty_or_invalid"):
        verify_docs.render(corpus, renderer.env, output, verify_docs.Timings(1), "browser")
    records = events(capsys)
    assert records[-1] == {
        "event": "diagram_render_failed",
        "document": "docs/one.md",
        "line": 3,
        "diagram_index": 0,
        "category": "rendered_diagram_empty_or_invalid",
    }
    assert not any(r["event"] == "diagram_render_passed" for r in records)
    assert not (output / "diagram-0.svg").exists()


@pytest.mark.parametrize("direct", [False, True])
def test_render_is_offline_in_a_fresh_sandbox(verify_docs, renderer, tmp_path, monkeypatch, direct):
    corpus = verify_docs.validate_documents([tmp_path / "docs/one.md"], tmp_path)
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
        assert observation.profile == Path(config["userDataDir"])
        assert observation.profile.is_dir() and not any(p.exists() for p in profiles)
        profiles.append(observation.profile)
        Path(arguments[arguments.index("-o") + 1]).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 0 1 1"><g/><g/><g/><g/></svg>'
        )

    monkeypatch.setattr(verify_docs, "run_renderer", execute)
    candidate = verify_docs.Candidate(["node", "cli.js"], "key", False) if direct else None
    verify_docs.render(corpus, renderer.env, tmp_path, verify_docs.Timings(1), "browser", candidate)
    assert len(set(profiles)) == 2 and not any(p.exists() for p in profiles)


@pytest.mark.skipif(
    os.environ.get("GITHUB_JOB") not in ("native", "windows")
    and os.environ.get("CALLER_MERMAID_TESTS") != "1",
    reason="native CI or CALLER_MERMAID_TESTS=1 with a prepared sandboxed browser",
)
def test_real_isolated_mermaid_syntax_and_offline_image(verify_docs, tmp_path, capsys):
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
    with verify_docs.candidate_renderer(tmp_path / "downloads") as candidate:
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
                    corpus = verify_docs.validate_documents([path], tmp_path)
                    args = corpus, values, tmp_path, verify_docs.Timings(1), browser, candidate
                    if category:
                        with pytest.raises(verify_docs.RendererError, match=category):
                            verify_docs.render(*args)
                        failure = events(capsys)[-1]
                        assert failure["document"] == "example.md" and failure["line"] == 3
                        assert failure["category"] == category
                    else:
                        verify_docs.render(*args)
                        assert events(capsys)[-1]["event"] == "diagram_render_passed"
            finally:
                server.shutdown()
                thread.join()
    assert not requests
