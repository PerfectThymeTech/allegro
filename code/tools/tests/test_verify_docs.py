"""Full-corpus Markdown checks and stable Mermaid source locations."""

import base64
import hashlib
import json
import sys
from pathlib import Path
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
