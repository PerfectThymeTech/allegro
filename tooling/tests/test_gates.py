import hashlib
import importlib.util
import itertools
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import chdir, redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from textwrap import dedent
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
GATES_PATH = ROOT / "tooling/speckit/extensions/agentic/scripts/python/gates.py"
SDD_GATES_PATH = ROOT / "tooling/ci/sdd_gates.py"
PINS_PATH = ROOT / "tooling/ci/check_action_pins.py"
OUTCOME_PATH = ROOT / "tooling/ci/assess_outcome.py"
AUTHOR_GATE_PATH = ROOT / "tooling/ci/author_gate.py"
TRIAGE_SWEEP_PATH = ROOT / "tooling/ci/triage_sweep.py"
NOTIFY_PATH = ROOT / "tooling/ci/notify.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_gate_extension(checkout, source):
    target = checkout / source.relative_to(ROOT)
    shutil.copytree(source, target)
    return target / "scripts/python/gates.py"


gates = load("gates", GATES_PATH)
sdd_gates = load("sdd_gates", SDD_GATES_PATH)
pins = load("check_action_pins", PINS_PATH)
outcome = load("assess_outcome", OUTCOME_PATH)
author_gate = load("author_gate", AUTHOR_GATE_PATH)
triage_sweep = load("triage_sweep", TRIAGE_SWEEP_PATH)
notify = load("notify", NOTIFY_PATH)
decisions = load("test_triage_decisions", ROOT / "tooling/tests/test_triage_decisions.py")

PASSED = [
    "clarify=passed", "plan=done", "tasks=done", "analyze=passed",
    "approval=approved", "approved_by=@octocat", "implement=done",
    "converge=converged", "awaiting=none",
]


def standard_design(directory):
    impact = {key: {"value": "no", "fact": f"No change to {key} in the reporting tool"}
              for key in gates.IMPACTS}
    scope = {"repair": False, "expected": "Report the count", "source": None, "impact": impact}
    (directory / "spec.md").write_text(f"# Count\n```sdd-scope\n{json.dumps(scope)}\n```\n")
    decision = gates.classify_scope(directory)
    inputs = {key: decision[key] for key in ("track", "reason", "required")}
    (directory / "plan.md").write_text("Rationale: Use Python to reuse existing counting code.\n"
                                       "Checks: Run unittest.\nEvidence: " + json.dumps(inputs) + "\n")
    for name in ("research", "data-model", "quickstart"):
        (directory / f"{name}.md").write_text("Count unique items in the report.\n")


CONSTITUTION = ".specify/memory/constitution.md"


def write_constitution(root):
    """The project constitution, a final-pass input that lives outside the feature directory."""
    path = Path(root) / CONSTITUTION
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Constitution\n\n### I. Tests first\n", encoding="utf-8")
    return path


def commit_design(directory):
    commit = ("-c", "user.name=Fixture", "-c", "user.email=t@example.com",
              "commit", "--no-gpg-sign", "-qm", "Approve design")
    write_constitution(directory.parent.parent)
    for args in (("init", "-q"), ("add", "specs", CONSTITUTION), commit):
        subprocess.run(["git", *args], cwd=directory.parent.parent, check=True, capture_output=True)


def assess_request(directory, ordinal=None):
    """convergence.py's assess request for an eligible full pass over the fixture's committed code."""
    directory = Path(directory).resolve()
    root = directory.parent.parent

    def git(*args):
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

    constitution = root / CONSTITUTION
    data, _ = gates._read(gates._ledger(directory))
    tasks = [match[2] for line in (directory / "tasks.md").read_text(encoding="utf-8").splitlines()
             if (match := gates.TASK_RE.match(line))]
    spec = (directory / "spec.md").read_text(encoding="utf-8")
    digest = {name: hashlib.sha256((directory / f"{name}.md").read_bytes()).hexdigest()
              for name in ("spec", "plan", "tasks")}
    digest["constitution"] = hashlib.sha256(constitution.read_bytes()).hexdigest()
    head, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    snapshot = {"feature": directory.name, "approval": gates._approvals(directory, data)[-1]["revision"],
                "head": head, "base": head, "tree": tree,
                "inputs": {**digest, "implementation": tree, "tests": tree, "config": tree}}
    sources = {"requirements": sorted(set(re.findall(r"\*\*(FR-\d+)\*\*", spec))) or ["FR-001"],
               "acceptance": ["US1/AC1"], "success": sorted(set(re.findall(r"\*\*(SC-\d+)\*\*", spec))),
               "plan": ["plan:design"], "tasks": tasks, "constitution": ["constitution:I"], "tests": ["test:unit"]}
    keys = [key for values in sources.values() for key in values]
    inventory = {key: {"inputs": ["spec.md"], "dependents": [],
                       "checks": ["unit tests"] if key.startswith("test:") else []} for key in keys}
    ordinal = int(data.get("converge_passes", "0")) + 1 if ordinal is None else ordinal
    selection = {"operation": "select", "purpose": "final", "snapshot": snapshot, "sources": sources,
                 "inventory": inventory, "checks": ["unit tests"]}
    local = {"environment": "local", "run": None, "attempt": None}
    result = {**local, "ordinal": ordinal, "snapshot": snapshot, "scope": "full", "outcome": "success",
              "reference": "python3 -m unittest"}
    return {"operation": "assess", "selection": selection, "ordinal": ordinal, "current": snapshot,
            "checked": keys, "open_tasks": [], "gaps": [], "matches": [], "applicable": {"unit tests": local},
            "results": {"unit tests": result}}


def proof_entry(directory, changes, request=None, kind="full"):
    request = assess_request(directory) if request is None else request
    return "final-reassessment " + json.dumps({"type": kind, "changes": changes, "request": request})


def final_proof(directory):
    args = ("--feature-dir", str(directory))
    run("set", *args, "implement=done", "converge=in-progress")
    run("log", *args, proof_entry(directory, "Checked the implemented count and tests."))
    run("set", *args, "converge=converged", "converge_passes=1")


def run(*argv):
    out = StringIO()
    with redirect_stdout(out):
        code = gates.main(list(argv))
    return code, out.getvalue()


def write_breadcrumbs(runtime_dir, worker, rounds, barrier):
    with patch.object(gates, "RUNTIME_DIR", runtime_dir):
        for step in range(rounds):
            barrier.wait(timeout=15)
            gates._hook_breadcrumb(1_000_000, f"worker-{worker}-{step}", "none", {}, "none")


class GatesLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.enterContext(chdir(self.tmp.name))
        subprocess.run(["git", "init", "-q"], check=True, capture_output=True)
        gate_script = copy_gate_extension(Path(self.tmp.name), ROOT / "tooling/speckit/extensions/agentic")
        self.enterContext(patch.object(gates, "__file__", str(gate_script)))
        subprocess.run(["git", "config", "user.name", "Fixture"], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "fixture@example.com"], check=True, capture_output=True)
        subprocess.run(["git", "add", "tooling/speckit/extensions/agentic"], check=True, capture_output=True)
        subprocess.run(["git", "commit", "-qm", "Fixture checkout"], check=True, capture_output=True)
        self.dir = Path(self.tmp.name) / "specs" / "042-photo-albums"
        self.dir.mkdir(parents=True)
        (self.dir / "spec.md").write_text("# Spec\n", encoding="utf-8")
        # Keep the budget's session-start copies and hook log out of the checkout and the real temp directory.
        for patcher in (patch.object(gates, "RUNTIME_DIR", Path(self.tmp.name) / ".runtime"),
                        patch.object(gates.tempfile, "gettempdir", return_value=self.tmp.name)):
            patcher.start()
            self.addCleanup(patcher.stop)
        run("init", "--feature-dir", str(self.dir))

    def tearDown(self):
        self.tmp.cleanup()

    def phase(self):
        return json.loads(run("phase", "--feature-dir", str(self.dir))[1])

    def test_init_derives_issue_from_directory_name(self):
        self.assertEqual(run("get", "--feature-dir", str(self.dir), "issue")[1].strip(), "42")

    def test_set_rejects_unknown_gate_values(self):
        with self.assertRaises(SystemExit):
            run("set", "--feature-dir", str(self.dir), "clarify=done")

    def test_phase_follows_gate_order_and_reports_needs_input(self):
        self.assertEqual(self.phase()["phase"], "clarify")
        run("set", "--feature-dir", str(self.dir), "clarify=passed", "plan=done", "awaiting=human")
        phase = self.phase()
        self.assertEqual((phase["phase"], phase["needs_input"]), ("plan", True))
        run("set", "--feature-dir", str(self.dir), "tasks=done", "analyze=passed")
        self.assertEqual(self.phase()["label"], "sdd:approval")

    def test_merge_check_requires_every_gate_and_clean_artifacts(self):
        standard_design(self.dir)
        (self.dir / "tasks.md").write_text("- [x] T001 done\n- [ ] T002 open\n", encoding="utf-8")
        run("set", "--feature-dir", str(self.dir), *PASSED)
        self.assertIn("approval history", run("check", "--feature-dir", str(self.dir))[1])
        commit_design(self.dir)
        code, output = run("check", "--feature-dir", str(self.dir), "--require", "merge")
        self.assertEqual(code, 1)
        self.assertIn("T002", output)

        (self.dir / "tasks.md").write_text("- [x] T001 done\n- [x] T002 open\n", encoding="utf-8")
        (self.dir / "questions.md").write_text("---\nstatus: open\n---\n## Q1: x\n", encoding="utf-8")
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 1)

        (self.dir / "questions.md").write_text("---\nstatus: answered\n---\n## Q1: x\n", encoding="utf-8")
        final_proof(self.dir)
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 0)
        self.assertEqual(run("get", "--feature-dir", str(self.dir), "approved_by")[1].strip(), "octocat")

    def write_tasks(self, open_in_phase_two=13):
        lines = ["# Tasks", "", "## Format: `[ID] [P?] [Story] Description`", "", "## Phase 1: Setup", "",
                 "- [X] T001 Create the project", "- [x] T002 [P] Configure linting", "", "## Phase 2: User Story 1", ""]
        lines += [f"- [ ] T{n:03d} [US1] Task {n}" for n in range(3, 3 + open_in_phase_two)]
        lines += ["", "## Phase 3: Polish", "", f"- [ ] T{3 + open_in_phase_two:03d} Update the docs", ""]
        (self.dir / "tasks.md").write_text("\n".join(lines), encoding="utf-8")

    def test_installed_gates_have_no_checkpoint_selector(self):
        installed = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"
        self.assertEqual(installed.read_bytes(), GATES_PATH.read_bytes())
        for feature in ("176-batch-sdd-pushes", "042-photo-albums"):
            directory = self.dir.with_name(feature)
            directory.mkdir(exist_ok=True)
            (directory / "plan.md").write_text("Execution: checkpoints\n", encoding="utf-8")
            (directory / "tasks.md").write_text("## First\n- [ ] T014 one\n## Second\n- [ ] T015 two\n")
            env = {**os.environ, "SDD_EXECUTION": "checkpoints", "SDD_SESSION_START": str(int(time.time())),
                   "COPILOT_AGENT_TIMEOUT_MIN": "59"}
            for path in (installed, GATES_PATH):
                with self.subTest(feature=feature, path=path):
                    def invoke(command, *args):
                        return subprocess.run([sys.executable, str(path), command, "--feature-dir", str(directory),
                                               "--format", "json", *args], env=env, capture_output=True, text=True)
                    self.assertEqual(json.loads(invoke("progress").stdout)["scope"], ["T014"])
                    self.assertEqual(invoke("budget").returncode, 0)
                    self.assertIn("unrecognized arguments", invoke("budget", "--event", "resume").stderr)

    def test_progress_names_one_phase_of_at_most_ten_tasks_as_the_session_scope(self):
        self.write_tasks()
        progress = json.loads(run("progress", "--feature-dir", str(self.dir), "--format", "json")[1])
        self.assertEqual((progress["done"], progress["total"], progress["next"], progress["phase"], progress["phase_open"]),
                         (2, 16, "T003", "Phase 2: User Story 1", 13))
        self.assertEqual(progress["scope"], [f"T{n:03d}" for n in range(3, 13)], "a long phase is cut into ranges")
        self.assertIn("session scope: T003–T012 (10 of 13 open task(s) in this phase)",
                      run("progress", "--feature-dir", str(self.dir))[1])
        # A short phase is taken whole, and never more than that phase.
        self.write_tasks(open_in_phase_two=4)
        self.assertEqual(gates.task_progress(self.dir)["scope"], ["T003", "T004", "T005", "T006"])
        (self.dir / "tasks.md").write_text("## Phase 1\n- [X] T001 a\n", encoding="utf-8")
        self.assertIn("1/1 done; none open", run("progress", "--feature-dir", str(self.dir))[1])
        (self.dir / "tasks.md").unlink()
        self.assertEqual(run("progress", "--feature-dir", str(self.dir))[1].strip(), "tasks.md is missing")

    def test_budget_counts_down_from_the_recorded_session_start(self):
        start = 1_000_000
        budget = gates.session_budget({"SDD_SESSION_START": str(start), "COPILOT_AGENT_TIMEOUT_MIN": "59"}, start + 40 * 60)
        self.assertEqual((budget["minutes_left"], budget["stop"]), (19, False))
        budget = gates.session_budget({"SDD_SESSION_START": str(start), "COPILOT_AGENT_TIMEOUT_MIN": "59"}, start + 48 * 60)
        self.assertEqual((budget["minutes_left"], budget["stop"]), (11, True), "under the 12-minute reserve")
        # Copilot's limit wins; without it (or with a bad value), the 59-minute maximum.
        self.assertEqual(gates.session_budget({"SDD_SESSION_START": str(start), "COPILOT_AGENT_TIMEOUT_MIN": "15"},
                                              start + 60)["minutes_left"], 14)
        for limit in ("", "soon", "0"):
            self.assertEqual(gates.session_budget({"SDD_SESSION_START": str(start), "COPILOT_AGENT_TIMEOUT_MIN": limit},
                                                  start)["minutes_total"], 59)
        self.assertEqual(gates.session_budget({"SDD_SESSION_START": str(start)}, start + 99 * 60)["minutes_left"], 0)
        # Outside a cloud agent session on GitHub Actions there's no time limit.
        for environ in ({}, {"SDD_SESSION_START": "yesterday"}):
            self.assertFalse(gates.session_budget(environ, start)["stop"])

    def test_budget_exits_non_zero_under_the_reserve(self):
        with patch.object(gates.time, "time", return_value=1_000_000 + 50 * 60):
            for environ, code, text in (({}, 0, "no session time limit"),
                                        ({"SDD_SESSION_START": "1000000"}, 1, "stop: 9 of 59 minutes left"),
                                        ({"SDD_SESSION_START": "1000000", "COPILOT_AGENT_TIMEOUT_MIN": "70"}, 0,
                                         "continue: 20 of 70 minutes left (reserve 12)")):
                with self.subTest(environ=environ), patch.dict(os.environ, environ, clear=True):
                    self.assertEqual(run("budget", "--feature-dir", str(self.dir))[0], code)
                    self.assertIn(text, run("budget")[1])
            with patch.dict(os.environ, {"SDD_SESSION_START": "1000000"}, clear=True):
                self.assertEqual(run("budget", "--reserve", "5")[0], 0)

    def test_the_setup_steps_record_the_start_the_budget_reads(self):
        setup = (ROOT / ".github/workflows/copilot-setup-steps.yml").read_text(encoding="utf-8")
        self.assertIn(f'echo "{gates.SESSION_START_ENV}=$(date -u +%s)" >> "$GITHUB_ENV"', setup)
        # Copies for hooks that don't inherit GITHUB_ENV, where session_start() reads them, never committed.
        copy = f".specify/extensions/agentic/.runtime/{gates.SESSION_START_FILE}"
        self.assertIn(f'echo "${gates.SESSION_START_ENV}" | tee {copy} > /tmp/{gates.SESSION_START_TMP_FILE}', setup)
        for path in (copy, f".specify/extensions/agentic/.runtime/{gates.HOOK_LOG_FILE}",
                     f"tooling/speckit/extensions/agentic/.runtime/{gates.HOOK_LOG_FILE}"):
            with self.subTest(path=path):
                self.assertEqual(subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode, 0)

    def test_budget_falls_back_to_the_setup_steps_copies_of_the_session_start(self):
        checkout_copy = gates.RUNTIME_DIR / gates.SESSION_START_FILE
        tmp_copy = Path(self.tmp.name) / gates.SESSION_START_TMP_FILE
        self.assertEqual(gates.session_start({}), ("", "none"))
        tmp_copy.write_text("1000000\n", encoding="utf-8")
        self.assertEqual(gates.session_start({}), ("1000000", "tmp"))
        checkout_copy.parent.mkdir(parents=True)
        checkout_copy.write_text("1000060\n", encoding="utf-8")
        self.assertEqual(gates.session_start({"SDD_SESSION_START": "yesterday"}), ("1000060", "file"))
        self.assertEqual(gates.session_start({"SDD_SESSION_START": "1000120"}), ("1000120", "env"))
        with patch.object(gates.time, "time", return_value=1_000_060 + 50 * 60), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(run("budget"), (1, "stop: 9 of 59 minutes left, under the 12-minute reserve. Pause cleanly "
                                                "now: merge the default branch, log the pause, push, and refresh the "
                                                "status block.\n"))
        checkout_copy.write_text("soon\n", encoding="utf-8")
        tmp_copy.unlink()
        self.assertEqual(gates.session_start({}), ("", "none"))

    def hook(self, minutes_in, tool="bash", environ=None, stdin=None):
        """Runs `budget --format hook` as the post_tool_use hook would, `minutes_in` minutes into a session."""
        environ = {"SDD_SESSION_START": "1000000"} if environ is None else environ
        payload = json.dumps({"toolName": tool}) if stdin is None else stdin
        with patch.object(gates.time, "time", return_value=1_000_000 + minutes_in * 60), \
                patch.dict(os.environ, environ, clear=True), \
                patch.object(gates.sys, "stdin", StringIO(payload)):
            code, out = run("budget", "--format", "hook")
        self.assertEqual(code, 0, "the hook never fails")
        return json.loads(out)["additionalContext"] if out.strip() else ""

    def test_budget_hook_speaks_only_under_the_reserve_or_after_a_push(self):
        # No time limit outside a cloud agent session on GitHub Actions: silent, whatever the tool.
        for environ in ({}, {"SDD_SESSION_START": "yesterday"}):
            self.assertEqual(self.hook(55, "report_progress", environ), "")
        # Time remains: silent, except the minutes left after each push.
        self.assertEqual(self.hook(40, "bash"), "")
        self.assertEqual(self.hook(40, "report_progress"), "Session time budget: 19 of 59 minutes left (reserve 12).")
        self.assertEqual(self.hook(40, stdin=json.dumps({"tool_name": "report_progress"})),
                         "Session time budget: 19 of 59 minutes left (reserve 12).")
        # The cloud agent may namespace the push tool.
        self.assertEqual(self.hook(40, "engine-tools-report_progress"),
                         "Session time budget: 19 of 59 minutes left (reserve 12).")
        # Under the reserve: the stop notice after any tool, once per minute left.
        notice = self.hook(50, "view")
        self.assertTrue(notice.startswith("⏱️ Session time budget: 9 of 59 minutes left, under the 12-minute reserve"))
        self.assertIn("Don't start another task, round, or pass. Pause cleanly now", notice)
        self.assertEqual(self.hook(50, "report_progress"), "", "already said at 9 minutes left")
        self.assertIn("8 of 59 minutes left", self.hook(51, "bash"))
        # A missing or broken payload doesn't break the hook.
        for stdin in ("", "not json", "[1, 2]"):
            self.assertIn("7 of 59 minutes left", self.hook(52, stdin=stdin))
            (Path(self.tmp.name) / "sdd-budget-1000000").unlink()

    def test_budget_hook_throttles_each_agent_separately(self):
        worker = "worker/branch"
        worker_payload = json.dumps({"toolName": "view", "agentId": worker})
        root_payload = json.dumps({"toolName": "task"})

        self.assertIn("9 of 59 minutes left", self.hook(50, stdin=worker_payload))
        self.assertIn("9 of 59 minutes left", self.hook(50, stdin=root_payload))
        self.assertIn("9 of 59 minutes left", self.hook(50, stdin='{"agentId": "root"}'))
        self.assertEqual(self.hook(50, stdin=json.dumps({"agent_id": worker})), "")
        self.assertEqual(self.hook(50, stdin=root_payload), "")
        self.assertEqual(self.hook(50, stdin='{"agentId": ["invalid"]}'), "")
        self.assertIn("8 of 59 minutes left", self.hook(51, stdin=worker_payload))
        self.assertIn("8 of 59 minutes left", self.hook(51, stdin=root_payload))

    def test_budget_hook_leaves_one_breadcrumb_per_run_without_payload_content(self):
        log = gates.RUNTIME_DIR / gates.HOOK_LOG_FILE
        self.hook(40, stdin=json.dumps({"toolName": "engine-tools-report_progress", "toolArgs": {"body": "SECRET"},
                                        "toolResult": {"textResultForLlm": "SECRET"}}))
        self.hook(50, "bash\n2026-12-13T00:00:00Z tool=forged")
        self.hook(55, "view", environ={})
        self.hook(56, stdin="not json")
        cwd = os.getcwd()
        self.assertEqual([re.sub(r"^\S+Z ", "", line) for line in log.read_text(encoding="utf-8").splitlines()], [
            f"tool=engine-tools-report_progress cwd={cwd} start=env left=19 said=note",
            f"tool=bash?2026-12-13T00:00:00Z?tool?forged cwd={cwd} start=env left=9 said=stop",
            f"tool=view cwd={cwd} start=none left=- said=none",
            f"tool=- cwd={cwd} start=env left=3 said=stop",
        ])
        # Only the last lines are kept.
        log.write_text("old\n" * gates.HOOK_LOG_MAX_LINES, encoding="utf-8")
        self.hook(40, "bash")
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual((len(lines), lines[-2]), (gates.HOOK_LOG_MAX_LINES, "old"))
        self.assertIn("tool=bash", lines[-1])

    def test_concurrent_budget_hooks_keep_every_recent_breadcrumb(self):
        log = gates.RUNTIME_DIR / gates.HOOK_LOG_FILE
        log.parent.mkdir()
        old = [f"old-{index}" for index in range(gates.HOOK_LOG_MAX_LINES)]
        log.write_text("\n".join(old) + "\n", encoding="utf-8")
        workers, rounds = 6, 8
        ctx = multiprocessing.get_context("spawn")
        barrier = ctx.Barrier(workers)
        processes = []
        try:
            for worker in range(workers):
                process = ctx.Process(target=write_breadcrumbs, args=(log.parent, worker, rounds, barrier))
                process.start()
                processes.append(process)
            for process in processes:
                process.join(timeout=60)
                self.assertEqual(process.exitcode, 0)
        finally:
            for process in processes:
                if process.is_alive():
                    process.kill()
                    process.join()

        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), gates.HOOK_LOG_MAX_LINES)
        self.assertEqual(lines[:-workers * rounds], old[workers * rounds:])
        self.assertCountEqual(
            [re.search(r" tool=(\S+)", line).group(1) for line in lines[-workers * rounds:]],
            [f"worker-{worker}-{step}" for worker in range(workers) for step in range(rounds)],
        )

    def test_the_post_tool_use_event_runs_the_budget_hook_through_the_dispatcher(self):
        # The agentic extension declares the event; Spec Kit's generated dispatcher (.specify/events.py, which
        # .github/hooks/speckit.json calls) resolves its command and runs the command's script.
        manifest = (ROOT / "tooling/speckit/extensions/agentic/extension.yml").read_text(encoding="utf-8")
        events = manifest.split("\nevents:\n", 1)[1].split("\n\n", 1)[0]
        command = re.search(r"\n  post_tool_use:\n    command: (\S+)\n    timeout: (\d+)\n", events + "\n")
        self.assertIsNotNone(command, events)
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp, "project")
            shutil.copytree(ROOT / "tooling/speckit/extensions/agentic", project / ".specify/extensions/agentic",
                            ignore=shutil.ignore_patterns(".runtime"))
            shutil.copy(ROOT / ".specify/events.py", project / ".specify/events.py")
            (project / ".specify/init-options.json").write_text('{"script": "sh"}', encoding="utf-8")
            env = {key: value for key, value in os.environ.items() if not key.startswith(("SDD_", "COPILOT_"))}
            env.update(TMPDIR=tmp, TMP=tmp, TEMP=tmp)
            runtime = project / ".specify/extensions/agentic/.runtime"

            def dispatch(environ):
                result = subprocess.run([sys.executable, str(project / ".specify/events.py"), command.group(1),
                                         "post_tool_use", command.group(2)], input='{"toolName": "bash"}',
                                        capture_output=True, text=True, encoding="utf-8", env=environ, cwd=project,
                                        check=True)
                return json.loads(result.stdout)["additionalContext"]

            self.assertIn("under the 12-minute reserve",
                          dispatch({**env, "SDD_SESSION_START": str(int(time.time()) - 50 * 60)}))
            # A hook without the GITHUB_ENV variable reads the setup steps' copy in the checkout.
            (runtime / "session-start").write_text(f"{int(time.time()) - 52 * 60}\n", encoding="utf-8")
            self.assertIn("under the 12-minute reserve", dispatch(env))
            breadcrumbs = (runtime / "budget-hook.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual([re.search(r"start=(\w+)", line).group(1) for line in breadcrumbs], ["env", "file"])

    def test_plan_requires_more_than_structural_labels_or_table_headers(self):
        standard_design(self.dir)
        (self.dir / "research.md").write_text("# Options\n- **Decision**:\n- Rationale:\n")
        table = "| Field | Type |\n| :--- | ---: |\n"
        (self.dir / "data-model.md").write_text(table)
        args = ("check", "--feature-dir", str(self.dir), "--through", "plan")
        code, output = run(*args)
        self.assertEqual(code, 1, output)
        for item in ("research", "data model"):
            self.assertIn(f"missing evidence: {item}", output)
        (self.dir / "research.md").write_text("Decision: Keep IDs local.\nRationale: Avoid cross-batch state.")
        (self.dir / "data-model.md").write_text(table + "| count | integer |\n")
        self.assertEqual(run(*args)[0], 0)

    def test_task_line_may_end_in_a_colon_but_needs_text(self):
        standard_design(self.dir)
        args = ("check", "--feature-dir", str(self.dir), "--through", "tasks")
        for text, passes in ((" Add `a.py` with these cases:", True), (" [P] [US1] **Add these cases:**", True),
                             ("", False), (":", False), (" [P] [US1]:", False), (" TODO:", False)):
            with self.subTest(text=text):
                (self.dir / "tasks.md").write_text(f"- [ ] T001{text}\n  - empty input\n- [ ] T002 Count\n")
                code, output = run(*args)
                self.assertEqual(code, 0 if passes else 1, output)
                self.assertEqual("missing evidence: tasks" in output, not passes, output)

    def test_feature_evidence_outside_the_invoking_checkout_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="outside-feature-", dir=ROOT.parent) as tmp:
            feature = Path(tmp) / "specs/042-outside"
            feature.mkdir(parents=True)
            (feature / "gates.md").write_text("---\nfeature: 042-outside\nissue: 42\n---\n")
            impact = {key: {"value": "no", "fact": f"No {key} change"}
                      for key in gates.IMPACTS}
            scope = {"repair": False, "expected": "External evidence", "source": None, "impact": impact}
            impact["intentChanged"] = {"value": "yes", "fact": "External scope"}
            (feature / "spec.md").write_text(
                f"# Outside\n```sdd-scope\n{json.dumps(scope)}\n```\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                gates._read(feature / "gates.md")
            with self.assertRaises(ValueError):
                gates._scope_record(feature)
            scripts = (GATES_PATH, ROOT / ".specify/extensions/agentic/scripts/python/gates.py")
            for script in scripts:
                for command in ("get", "status"):
                    with self.subTest(script=script, command=command):
                        result = subprocess.run(
                            [sys.executable, str(script), command, "--feature-dir", str(feature)],
                            cwd=self.tmp.name, capture_output=True, text=True,
                        )
                        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_invalid_metadata_reapproval_without_correction_stays_blocked(self):
        standard_design(self.dir)
        (self.dir / "tasks.md").write_text("- [ ] T001 Count once.\n")
        (self.dir / "plan.md").write_text("Evidence: {}\n")
        feature = ("--feature-dir", str(self.dir))
        run("set", *feature, *PASSED[:-3])
        commit_design(self.dir)
        run("set", *feature, "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
            "approval=pending", "approved_by=")
        commit_design(self.dir)
        run("set", *feature, *PASSED[:-3])
        commit_design(self.dir)
        code, output = run("check", *feature)
        self.assertEqual(code, 1)
        self.assertIn("invalid Evidence:", output)
        self.assertIn("clarify=pending", output)

    def test_converge_limit_survives_pauses_until_the_human_answers(self):
        feature = ("--feature-dir", str(self.dir))
        ledger = self.dir / "gates.md"
        # Ledgers created before the safety valve was persisted may have only the lifetime total.
        ledger.write_text(ledger.read_text(encoding="utf-8").replace("converge_gap_passes: 0\n", ""), encoding="utf-8")
        self.assertEqual(run("converge-limit", *feature), (0, "0/5 nonconverging passes\n"))
        run("set", *feature, "converge_passes=8")
        self.assertEqual(run("converge-limit", *feature)[0], 0, "the lifetime total is not the limit")

        for count in range(1, 6):
            run("set", *feature, f"converge_passes={8 + count}", f"converge_gap_passes={count}")
            self.assertEqual(run("converge-limit", *feature), (int(count == 5), f"{count}/5 nonconverging passes\n"))
            if count < 5:
                run("log", *feature, f"paused in converge after pass {8 + count}: session time budget")
                run("log", *feature, "resumed: converge")

        run("set", *feature, "awaiting=human")
        self.assertEqual(run("converge-limit", *feature)[0], 1)
        run("set", *feature, "converge_gap_passes=0", "awaiting=agent")
        self.assertEqual(run("converge-limit", *feature)[0], 0)
        self.assertEqual(run("get", *feature, "converge_passes")[1].strip(), "13")
        with self.assertRaisesRegex(SystemExit, "must be a non-negative integer"):
            run("set", *feature, "converge_gap_passes=-1")

    def test_status_shows_task_progress_and_a_pause_until_the_next_session_logs(self):
        self.write_tasks(open_in_phase_two=4)
        run("set", "--feature-dir", str(self.dir), "implement=in-progress", "awaiting=agent")
        run("log", "--feature-dir", str(self.dir), "paused after T002: Phase 1: Setup done")
        status = run("status", "--feature-dir", str(self.dir))[1]
        self.assertIn("| Implement | 🔄 in-progress | 2/7 tasks; next T003 |", status)
        self.assertIn("⏸️ **Paused** after T002: Phase 1: Setup done. To continue, comment `@copilot continue`", status)
        payload = json.loads(run("status", "--feature-dir", str(self.dir), "--format", "json")[1])
        self.assertEqual((payload["tasks_done"], payload["tasks_total"], payload["paused"]),
                         (2, 7, "paused after T002: Phase 1: Setup done"))
        # Waiting on a person isn't a pause, and the next session's log entry ends it.
        run("set", "--feature-dir", str(self.dir), "awaiting=human")
        self.assertNotIn("Paused", run("status", "--feature-dir", str(self.dir))[1])
        run("set", "--feature-dir", str(self.dir), "awaiting=agent")
        run("log", "--feature-dir", str(self.dir), "resumed: T003")
        self.assertNotIn("Paused", run("status", "--feature-dir", str(self.dir))[1])

    def test_first_handoff_and_subsequent_final_snapshot_checks(self):
        standard_design(self.dir)
        (self.dir / "tasks.md").write_text("- [x] T001 Count\n")
        args = ("--feature-dir", str(self.dir))
        run("set", *args, *PASSED[:-3], "implement=in-progress")
        commit_design(self.dir)
        self.assertEqual(run("check", *args, "--through", "implementation")[0], 0)
        run("set", *args, "implement=done")
        self.assertEqual(run("check", *args)[0], 0)
        run("set", *args, "converge=in-progress")
        run("log", *args, 'reassessment {"changes":"Initial comparison"}')
        self.assertEqual(run("check", *args)[0], 0)
        self.assertIn("missing evidence: current scope", run("check", *args, "--through", "completion")[1])
        with self.assertRaises(SystemExit):
            run("log", *args, proof_entry(self.dir, "Checked one item", kind="focused"))
        run("log", *args, proof_entry(self.dir, "Rechecked all inputs"))
        self.assertEqual(run("check", *args, "--through", "completion")[0], 0)
        run("set", *args, "converge=converged", "converge_passes=1")
        self.assertEqual(run("check", *args, "--require", "merge")[0], 0)
        (self.dir.parent.parent / "change.py").write_text("changed = True\n")
        self.assertEqual(run("check", *args, "--require", "merge")[0], 0, "a review fix needs no new pass")
        run("set", *args, "converge=in-progress")
        self.assertEqual(run("check", *args, "--through", "tasks")[0], 0)
        self.assertIn("current scope", run("check", *args, "--through", "completion")[1])
        self.assertIn("current scope", run("check", *args, "--require", "merge")[1])

    def test_merge_check_rejects_unresolved_clarification_markers(self):
        (self.dir / "tasks.md").write_text("- [x] T001 done\n", encoding="utf-8")
        (self.dir / "spec.md").write_text("FR-001 [NEEDS CLARIFICATION: auth?]\n", encoding="utf-8")
        run("set", "--feature-dir", str(self.dir), *PASSED)
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 1)


class DiagramDecisionTest(unittest.TestCase):
    """Only one human `Diagram decision: not required` line waives an interaction diagram (Q12)."""

    def test_decision_parsing_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            subprocess.run(["git", "init", "-q"], check=True)
            gates._checkout_root.cache_clear()
            feature = Path(tmp).resolve() / "specs/002-focus"
            feature.mkdir(parents=True)
            spec = feature / "spec.md"
            for text, waived in (("Diagram decision: not required\n", True),
                                 ("diagram decision:  Not Required.\n", True),
                                 ("Diagram decision: required\n", False),
                                 ("", False),
                                 ("Diagram decision: not required\nDiagram decision: required\n", False),
                                 ("Diagram decision: later\n", False),
                                 ("<!-- Diagram decision: not required -->\n", False)):
                with self.subTest(text=text):
                    spec.write_text("# Focus\n" + text, encoding="utf-8")
                    self.assertEqual(gates._diagram_waived(feature), waived)
            spec.unlink()
            self.assertFalse(gates._diagram_waived(feature))

    def test_guidance_names_the_same_decision(self):
        sources = ("REVIEW.md", ".github/workflows/sdd-spec-review.md", "docs/process.md",
                   "tooling/speckit/presets/agentic-sdd/commands/speckit.clarify.wrap.md",
                   "tooling/speckit/presets/agentic-sdd/commands/speckit.plan.wrap.md",
                   "tooling/speckit/presets/agentic-sdd/commands/speckit.tasks.wrap.md")
        for name in sources:
            with self.subTest(source=name):
                text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
                self.assertIn("Diagram decision:", text)
                self.assertIn("not required", text)


class SddGatesTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        subprocess.run(["git", "init", "-q"], check=True, capture_output=True)
        gate_script = copy_gate_extension(Path(directory), ROOT / ".specify/extensions/agentic")
        target = gate_script.parent
        self.feature = Path("specs/007-login")
        self.feature.mkdir(parents=True)
        (self.feature / "spec.md").write_text("# Spec\n", encoding="utf-8")
        subprocess.run([sys.executable, str(target / "gates.py"), "init", "--feature-dir", str(self.feature)],
                       check=True, capture_output=True)

    def test_current_authority_cannot_be_a_symlink_or_escape_the_checkout(self):
        paths = ["specs/007-login/spec.md"]
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("gates.md", "spec.md"):
            with self.subTest(name=name):
                path = self.feature / name
                target = outside / name
                path.rename(target)
                path.symlink_to(target)
                try:
                    self.assertFalse(sdd_gates.evaluate(paths, draft=True, exempt=False)["ok"])
                    self.assertIn("regular", " ".join(sdd_gates.approval_drift(self.feature.as_posix())))
                finally:
                    path.unlink()
                    target.rename(path)
        self.assertTrue(sdd_gates.evaluate(paths, draft=True, exempt=False)["ok"])
        self.feature.rename(outside / "login")
        self.feature.symlink_to(outside / "login", target_is_directory=True)
        self.assertFalse(sdd_gates.evaluate(paths, draft=True, exempt=False)["ok"])

    def test_behavior_change_without_spec_fails_unless_exempt(self):
        self.assertFalse(sdd_gates.evaluate(["src/app.py"], draft=False, exempt=False)["ok"])
        self.assertTrue(sdd_gates.evaluate(["src/app.py"], draft=False, exempt=True)["ok"])
        self.assertTrue(sdd_gates.evaluate(["docs/process.md", ".github/x.yml"], draft=False, exempt=False)["ok"])

    def test_waiting_round_changes_with_each_question_round(self):
        paths = ["specs/007-login/spec.md"]
        set_ledger = lambda *kv: subprocess.run(
            [sys.executable, ".specify/extensions/agentic/scripts/python/gates.py", "set",
             "--feature-dir", str(self.feature), *kv], check=True, capture_output=True)
        self.assertEqual(sdd_gates.evaluate(paths, draft=True, exempt=False)["waiting_round"], "")
        set_ledger("awaiting=human", "clarify=in-progress", "clarify_rounds=1")
        (self.feature / "questions.md").write_text("---\ngate: clarify\nround: 2\nstatus: open\n---\n", encoding="utf-8")
        with patch.object(sdd_gates, "run_gates", wraps=sdd_gates.run_gates) as calls:
            first = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertEqual(sum(call.args[0] == "get" for call in calls.call_args_list), 1)
        self.assertTrue(first["awaiting_human"])
        self.assertEqual(first["waiting_round"], "sdd:clarify|1|0|pending||clarify|2")
        self.assertEqual(first["issue"], "7")
        set_ledger("clarify_rounds=2")
        (self.feature / "questions.md").write_text("---\ngate: clarify\nround: 3\nstatus: open\n---\n", encoding="utf-8")
        self.assertNotEqual(sdd_gates.evaluate(paths, draft=True, exempt=False)["waiting_round"], first["waiting_round"])

    def test_draft_needs_valid_ledger_but_ready_needs_all_gates(self):
        paths = ["src/app.py", "specs/007-login/spec.md"]
        draft = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertTrue(draft["ok"])
        self.assertEqual((draft["label"], draft["issue"]), ("sdd:clarify", "7"))
        self.assertFalse(sdd_gates.evaluate(paths, draft=False, exempt=False)["ok"])

    def test_unreadable_gate_metadata_cannot_confirm_issue_ownership(self):
        read = sdd_gates.run_gates

        def without_metadata(command, *args, **kwargs):
            return (1, "unavailable") if command == "get" else read(command, *args, **kwargs)

        with patch.object(sdd_gates, "run_gates", side_effect=without_metadata):
            result = sdd_gates.evaluate(["specs/007-login/spec.md"], draft=True, exempt=False)
        self.assertFalse(result["ok"])
        self.assertEqual(result["issue"], "")
        self.assertIn("Cannot read gate metadata", "\n".join(result["messages"]))

    def test_one_pull_request_owns_one_feature(self):
        other = Path("specs/008-other")
        other.mkdir()
        (other / "spec.md").write_text("# Spec\n", encoding="utf-8")
        result = sdd_gates.evaluate(["specs/007-login/spec.md", "specs/008-other/spec.md"], draft=True, exempt=False)
        self.assertFalse(result["ok"])

    def test_merge_queue_checks_the_pull_requests_own_files(self):
        # The queued commit also contains specs/008-other from an entry ahead.
        Path("specs/008-other").mkdir()
        Path("pr-files.txt").write_text("src/app.py\nspecs/007-login/spec.md\n\n", encoding="utf-8")
        env = {"GITHUB_EVENT_NAME": "pull_request", "BASE_SHA": "no-such-base", "HEAD_SHA": "no-such-head",
               "IS_DRAFT": "true", "EXEMPT": "false",
               "PR_BODY": "Closes #7", "CHANGED_FILES": "pr-files.txt", "GITHUB_OUTPUT": "out.txt"}
        with patch.dict(os.environ, env), redirect_stdout(StringIO()):
            self.assertEqual(sdd_gates.main(), 0)
        self.assertIn("label=sdd:clarify", Path("out.txt").read_text(encoding="utf-8"))

    def test_queue_requires_verified_membership_and_exact_combined_tree(self):
        def git(*args):
            return subprocess.check_output(["git", *args], text=True).strip()

        def commit(message):
            git("add", "-A")
            git("commit", "-qm", message)
            return git("rev-parse", "HEAD")

        git("init", "-q")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.com")
        git("config", "commit.gpgsign", "false")
        Path("old").write_text("original\n")
        base = commit("base")
        git("mv", "old", "new")
        first = commit("rename")
        git("checkout", "-q", "--detach", base)
        Path("other").write_text("second\n")
        second = commit("independent")
        git("mv", "old", "new")
        group = commit("combined")

        def entry(number, head, combined):
            return {"position": number, "headCommit": {"oid": combined}, "pullRequest": {
                "number": number, "headRefOid": head, "baseRefName": "main"}}

        one, two = entry(1, first, first), entry(2, second, group)
        def verify(entries):
            return sdd_gates.queue_members(entries, base, group, "main", 2, second)

        self.assertCountEqual(verify([one, two])[first], ["old", "new"])
        for entries in ([], [two], [one], [one, one, two], [one, entry(2, first, group)],
                        [one, entry(2, second, first)], [one, dict(two, position=3)]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                verify(entries)
        with self.assertRaises(ValueError):
            sdd_gates.queue_members([one, two], first, group, "main", 2, second)
        Path("unknown").write_text("not in either member\n")
        bad = commit("unexpected combined change")
        with self.assertRaises(ValueError):
            sdd_gates.queue_members([one, entry(2, second, bad)], base, bad, "main", 2, second)

    def test_queue_accepts_clean_merges_onto_a_base_that_moved(self):
        def git(*args):
            return subprocess.check_output(["git", *args], text=True).strip()

        def commit(parent, **lines):
            git("checkout", "-q", "--detach", parent)
            text = Path("shared").read_text() if Path("shared").exists() else "a\nb\nc\nd\ne\nf\ng\n"
            for old, new in lines.items():
                text = text.replace(f"{old}\n", f"{new}\n")
            Path("shared").write_text(text)
            git("add", "-A")
            git("commit", "-qm", "change")
            return git("rev-parse", "HEAD")

        def verify(base, group, *entries, branch="main"):
            git("checkout", "-q", "--detach", group)
            queue = [{"position": i, "headCommit": {"oid": combined}, "pullRequest": {
                "number": i, "headRefOid": head, "baseRefName": "main"}} for i, (head, combined) in enumerate(entries, 1)]
            return sdd_gates.queue_members(queue, base, group, branch, len(entries), entries[-1][0])

        git("init", "-q")
        for name, value in (("user.name", "Fixture"), ("user.email", "fixture@example.com"),
                            ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            git("config", name, value)
        git("commit", "-q", "--allow-empty", "-m", "root")
        fork = commit("HEAD")
        base = commit(fork, a="main")
        one, two = commit(fork, d="one"), commit(fork, g="two")
        first = commit(base, d="one")
        second = commit(first, g="two")

        # All three changed the same file. GitHub's base for a later entry is the entry ahead of it.
        self.assertEqual(verify(base, first, (one, first)), {one: ["shared"]})
        for event_base in (base, first):
            self.assertEqual(verify(event_base, second, (one, first), (two, second)),
                             {one: ["shared"], two: ["shared"]})
        with self.assertRaisesRegex(ValueError, "membership"):
            verify(base, first, (one, first), branch="release")
        extra = commit(first, b="nobody")
        with self.assertRaisesRegex(ValueError, "combined tree"):
            verify(base, extra, (one, extra))
        conflict = commit(fork, a="other")
        with self.assertRaisesRegex(ValueError, "merge cleanly"):
            verify(base, first, (conflict, first))

    def test_earlier_exemption_only_skips_its_own_ledger_after_attribution(self):
        env = {"GITHUB_EVENT_NAME": "merge_group", "HEAD_SHA": "c" * 40, "BASE_SHA": "b" * 40,
               "QUEUE_ENTRIES": "entries.json", "QUEUE_PR": "2", "QUEUE_BASE_REF": "main",
               "APPROVAL_HISTORY": "a" * 40, "EXEMPT": "false", "IS_DRAFT": "false"}
        for labels, expected in ((["sdd:exempt"], 0), ([], 1)):
            earlier = {"headRefOid": "d" * 40, "labels": {"nodes": [{"name": name} for name in labels]}}
            Path("entries.json").write_text(json.dumps([{"pullRequest": earlier}]))
            members = {"d" * 40: ["specs/007-login/spec.md"], "a" * 40: ["docs/new.md"]}
            with patch.dict(os.environ, env, clear=True), redirect_stdout(StringIO()), \
                    patch.object(sdd_gates, "queue_members", return_value=members) as verify:
                self.assertEqual(sdd_gates.main(), expected)
                verify.assert_called_once()

    def test_existing_feature_must_be_closed_by_the_pull_request(self):
        paths = ["src/app.py", "specs/007-login/spec.md"]
        self.assertEqual(sdd_gates.closing_issues("Fixes #7\n\nAlso closes: #12"), {7, 12})
        unrelated = sdd_gates.evaluate(paths, draft=True, exempt=False, closes={9},
                                       existed_before=lambda d: True)
        self.assertFalse(unrelated["ok"])
        self.assertTrue(sdd_gates.evaluate(paths, draft=True, exempt=False, closes={7},
                                           existed_before=lambda d: True)["ok"])
        self.assertTrue(sdd_gates.evaluate(paths, draft=True, exempt=False, closes=set(),
                                           existed_before=lambda d: False)["ok"])

    def test_ready_pull_requests_need_resolved_review_threads(self):
        docs_only = ["docs/process.md"]
        self.assertTrue(sdd_gates.evaluate(docs_only, draft=True, exempt=True, unresolved=2)["ok"])
        blocked = sdd_gates.evaluate(docs_only, draft=False, exempt=True, unresolved=2, escalated=1)
        self.assertFalse(blocked["ok"])
        self.assertTrue(blocked["needs_input"])
        self.assertNotIn("already resolved", blocked["messages"][0])
        self.assertIn("1 of them already resolved on GitHub, but without a decision", sdd_gates.evaluate(
            docs_only, draft=False, exempt=True, unresolved=2, escalated=1, resolved=1)["messages"][0])
        self.assertFalse(sdd_gates.evaluate(docs_only, draft=False, exempt=True, triage_running=True)["ok"])
        self.assertTrue(sdd_gates.evaluate(docs_only, draft=False, exempt=True)["ok"])

    def test_ready_pull_requests_need_a_covering_review_until_two_completed(self):
        def git(*args):
            return subprocess.run(["git", "-c", "core.autocrlf=false", *args], check=True, capture_output=True,
                                  text=True, encoding="utf-8").stdout.strip()

        def commit(name):
            git("add", "-A")
            git("commit", "-q", "-m", name)
            return git("rev-parse", "HEAD")

        def ledger(*args):
            subprocess.run([sys.executable, ".specify/extensions/agentic/scripts/python/gates.py", args[0],
                            "--feature-dir", str(self.feature), *args[1:]], check=True, capture_output=True)

        git("init", "-q", "-b", "main")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        Path(".gitignore").write_text("/.gitignore\n/out/\n/specs/\n__pycache__/\n", encoding="utf-8")
        write_constitution(".")
        base = commit("base")
        git("update-ref", "refs/remotes/origin/main", base)
        Path(".gitignore").write_text("/.gitignore\n/out/\n__pycache__/\n", encoding="utf-8")
        standard_design(self.feature)
        (self.feature / "tasks.md").write_text("- [x] T001 Count\n", encoding="utf-8")
        ledger("set", *PASSED)
        commit("approved design")
        Path("src").mkdir()
        Path("src/app.py").write_text("one\n", encoding="utf-8")
        commit("implementation")
        final_proof(self.feature)
        reviewed = commit("feature")
        Path("out").mkdir()
        reviews, events = Path("out/reviews.jsonl"), Path("out/events.jsonl")
        env = {"GITHUB_EVENT_NAME": "pull_request", "BASE_SHA": base, "BASE_REF": "main", "IS_DRAFT": "false", "EXEMPT": "false",
               "PR_BODY": "Closes #7", "UNRESOLVED_THREADS": "0", "TRIAGE_RUNNING": "false", "COPILOT_REVIEWS": str(reviews),
               "PR_EVENTS": str(events),
               "GITHUB_STEP_SUMMARY": "", "GITHUB_OUTPUT": "", "CHANGED_FILES": "", "APPROVAL_HISTORY": ""}

        def check(head, *problems, says="", **changes):
            values = {k: v for k, v in {**env, "HEAD_SHA": head, **changes}.items() if v is not None}
            with patch.dict(os.environ, values), redirect_stdout(StringIO()) as out:
                for name in changes.keys() - values.keys():
                    os.environ.pop(name, None)
                code = sdd_gates.main()
            for problem in problems:
                self.assertIn(problem, out.getvalue())
            self.assertEqual(code, 1 if problems else 0, out.getvalue())
            if says:
                self.assertIn(says, out.getvalue())
            elif not problems:
                self.assertNotIn("Copilot", out.getvalue())

        def save(path, *rows):
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

        def event(name, at):
            return {"event": name, "created_at": f"2026-12-20T{at}:00Z"}

        def review(login="copilot-pull-request-reviewer[bot]", at="2026-12-20T10:00:00Z", **changes):
            return {"user": {"login": login, "type": "Bot"}, "state": "COMMENTED", "body": "", "commit_id": reviewed,
                    "submitted_at": at, **changes}

        required = "Copilot code review required: "
        next_step = (". Re-request a review from Copilot unless one is already running; this check refreshes when it "
                     "finishes.")
        outdated = "Update the branch from the default branch."
        ready = event("ready_for_review", "08:00")
        save(events, ready)
        missing = f"{required}no completed Copilot review{next_step}"
        check(reviewed, outdated)
        check(reviewed, outdated, COPILOT_REVIEWS=None)
        check(reviewed, outdated, BASE_REF=None)
        reviews.write_text("", encoding="utf-8")
        check(reviewed, missing)
        reviews.write_text("[]\n", encoding="utf-8")
        check(reviewed, outdated)
        reviews.write_text("".join(json.dumps(r) + "\n" for r in (
            review("github-actions[bot]", "2026-12-20T09:00:00Z"), review())), encoding="utf-8")
        check(reviewed)
        reviews.write_text("".join(json.dumps(r) + "\n" for r in (
            review(), review(at="2026-12-20T11:00:00Z", state="CHANGES_REQUESTED"))), encoding="utf-8")
        check(reviewed, f"{required}a Copilot review requests changes; it blocks until Copilot approves or a person "
                        f"dismisses it{next_step}")
        reviews.write_text("".join(json.dumps(r) + "\n" for r in (
            review(), review(at="2026-12-20T11:00:00Z", state="CHANGES_REQUESTED"),
            review(at="2026-12-20T12:00:00Z", state="APPROVED"))), encoding="utf-8")
        check(reviewed)

        ledger("log", "round 1 answered")
        bookkeeping = commit("ledger")
        check(bookkeeping)
        check(bookkeeping, "1 review thread(s) still open or undecided", UNRESOLVED_THREADS="1")
        check(bookkeeping, "Review triage is in progress", TRIAGE_RUNNING="true")

        Path("src/app.py").write_text("two\n", encoding="utf-8")
        late = commit("late edit")
        save(reviews, review())
        stale = f"{required}the last completed review covers `{reviewed[:7]}`, and "
        stale += "`specs/007-login/gates.md`, `src/app.py` changed since"
        check(late, stale, next_step)
        second = review(at="2026-12-20T11:00:00Z")
        save(reviews, review(), second)
        check(late, says="No further Copilot code review is required: 2 completed since the pull request became ready. "
                         f"Before merging, check what no review saw: {stale.removeprefix(required)}")
        save(reviews, review(), second, review(at="2026-12-20T12:00:00Z", state="CHANGES_REQUESTED"))
        check(late, f"{required}a Copilot review requests changes")
        save(reviews, review(), second)
        check(late, outdated, PR_EVENTS=None)
        save(events)
        check(late, stale, next_step)
        # Opened as ready: GitHub records neither a ready nor a draft event.
        save(events, event("review_requested", "09:00"))
        check(late, says="No further Copilot code review is required")
        events.write_text("[]\n", encoding="utf-8")
        check(late, outdated)
        draft = event("convert_to_draft", "10:30")
        for cycle in ((ready, draft), (ready, draft, event("ready_for_review", "10:45"))):
            save(events, *cycle)
            check(late, stale, next_step)
        save(events, ready)
        save(reviews, review())
        check(late, IS_DRAFT="true")
        check(late, EXEMPT="true")
        Path("out/files.txt").write_text("docs/process.md\n", encoding="utf-8")
        check(late, CHANGED_FILES="out/files.txt")

        # The queue's commit also holds the entries ahead of this pull request: only its own head counts.
        git("switch", "-q", "--detach", base)
        Path("ahead.py").write_text("ahead\n", encoding="utf-8")
        ahead = commit("an entry ahead")
        for own, problems in ((bookkeeping, ()), (late, (stale,))):
            git("switch", "-q", "--detach", ahead)
            git("merge", "-q", "--squash", own)
            queued = commit("queued")
            Path("out/entries.json").write_text(json.dumps([
                {"position": number, "headCommit": {"oid": combined}, "pullRequest": {
                    "number": number, "headRefOid": member, "baseRefName": "main"}}
                for number, (member, combined) in enumerate(((ahead, ahead), (own, queued)), 1)]), encoding="utf-8")
            check(queued, *problems, QUEUE_ENTRIES="out/entries.json", QUEUE_BASE_REF="main", QUEUE_PR="2",
                  APPROVAL_HISTORY=own)

    def test_assessments_need_no_code_review(self):
        paths = [f"{self.make_assessment()}/decision.md"]
        result = sdd_gates.evaluate(paths, draft=False, exempt=False, references={42},
                                    review=lambda: self.fail("read the reviews of an assessment"))
        self.assertFalse(result["ok"], "its own ledger still counts")

    def test_the_workflow_loads_every_review_and_event_for_the_coverage_check(self):
        workflow = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        load_step, rest = workflow.split("        id: pr\n", 1)[1].split("      - name: Count review threads\n", 1)
        self.assertIn('gh api --paginate "repos/${GITHUB_REPOSITORY}/pulls/${pr}/reviews?per_page=100" --jq \'.[]\'',
                      load_step)
        self.assertIn('> "${RUNNER_TEMP}/reviews.jsonl"', load_step)
        self.assertIn('gh api --paginate "repos/${GITHUB_REPOSITORY}/issues/${pr}/events?per_page=100" --jq \'.[]\'',
                      load_step)
        self.assertIn('> "${RUNNER_TEMP}/events.jsonl"', load_step)
        evaluate = rest.split("        id: eval\n", 1)[1].split("      - name:", 1)[0]
        self.assertIn('COPILOT_REVIEWS="${RUNNER_TEMP}/reviews.jsonl"', evaluate)
        self.assertIn('BASE_REF="$(jq -r .base.ref "${pr}")"', evaluate)
        self.assertIn('PR_EVENTS="${RUNNER_TEMP}/events.jsonl"', evaluate)
        self.assertRegex(evaluate, r"export .*\bBASE_REF\b.*\bCOPILOT_REVIEWS PR_EVENTS\b")

    def make_assessment(self, name="042-offline-sync"):
        target = Path(".specify/extensions/agentic/scripts/python/gates.py")
        directory = Path(".specify/assessments", name)
        subprocess.run([sys.executable, str(target), "init", "--feature-dir", str(directory), "--kind", "assess"],
                       check=True, capture_output=True)
        return directory.as_posix()

    def test_assessment_pull_requests_hold_evidence_for_one_assessment(self):
        a = self.make_assessment()
        draft = sdd_gates.evaluate([f"{a}/intake.md", f"{a}/gates.md"], draft=True, exempt=False,
                                   references={42})
        self.assertTrue(draft["ok"])
        self.assertEqual((draft["label"], draft["issue"]), ("assess:running", "42"))
        self.assertIn("assess:approval", draft["phase_labels"])
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md"], draft=False, exempt=False)["ok"])
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md", "src/app.py"], draft=True, exempt=False)["ok"])
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md", "tooling/ci/helper.py"],
                                            draft=True, exempt=False, references={42})["ok"])
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md", ".github/workflows/other.yml"],
                                            draft=True, exempt=False, references={42})["ok"])
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md", "specs/007-login/spec.md"], draft=True, exempt=False)["ok"])
        b = self.make_assessment("043-other")
        self.assertFalse(sdd_gates.evaluate([f"{a}/intake.md", f"{b}/intake.md"], draft=True, exempt=False)["ok"])

    def test_every_assessment_must_be_referenced(self):
        a = self.make_assessment()
        self.assertEqual(sdd_gates.referenced_issues("Refs #42 and part of #3"), {42, 3})
        paths = [f"{a}/decision.md"]
        self.assertFalse(sdd_gates.evaluate(paths, draft=True, exempt=False, closes=set(), references=set(),
                                            existed_before=lambda d: False)["ok"])
        self.assertTrue(sdd_gates.evaluate(paths, draft=True, exempt=False, closes=set(), references={42},
                                           existed_before=lambda d: False)["ok"])
        self.assertFalse(sdd_gates.evaluate(paths, draft=True, exempt=False, closes=set(), references={9},
                                            existed_before=lambda d: True)["ok"])
        self.assertTrue(sdd_gates.evaluate(paths, draft=True, exempt=False, closes=set(), references={42},
                                           existed_before=lambda d: True)["ok"])

    def test_waiting_round_uses_assessment_fields_and_defaults(self):
        directory = self.make_assessment()
        Path(directory, "gates.md").write_text(
            "---\nkind: assess\nissue: 42\nawaiting: human\nverdict: go\n---\n", encoding="utf-8")
        result = sdd_gates.evaluate([f"{directory}/decision.md"], draft=True, exempt=False, references={42})
        self.assertEqual(result["issue"], "42")
        self.assertEqual(result["waiting_round"], "assess:running|0||pending|go||")


class GateScriptsSourceTest(unittest.TestCase):
    """SDD gates runs tooling/ci from the default branch, so harness fixes reach open pull requests at once."""

    WORKFLOW = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")

    def test_every_gate_script_runs_from_the_picked_directory(self):
        calls = re.findall(r"python3 (\S+)", self.WORKFLOW)
        self.assertTrue(calls)
        for call in calls:
            with self.subTest(call=call):
                self.assertTrue(call.startswith('"${HARNESS}/'), call)
        self.assertEqual(self.WORKFLOW.count("HARNESS: ${{ steps.harness.outputs.dir }}"), 4)

    def pick(self, event="pull_request", change_ci=False, has_base=True, from_merge=True):
        """Runs the step in a temporary repository: main changed gate.py after the feature branched; the
        feature optionally changed other.py in tooling/ci. GITHUB_SHA is their merge commit (a pull request
        event) or the feature's head (`from_merge=False`, a dispatched run)."""
        bash, git = shutil.which("bash"), shutil.which("git")
        if not bash or not git:
            self.skipTest("bash or git isn't installed")
        script = self.WORKFLOW.split("      - name: Pick the gate scripts\n", 1)[1].split("        run: |\n", 1)[1]
        script = "\n".join(line[10:] for line in script.split("\n\n      - name:", 1)[0].splitlines())
        with tempfile.TemporaryDirectory() as tmp:
            def git_(*args):
                return subprocess.run([git, *args], cwd=tmp, check=True, capture_output=True, text=True).stdout.strip()
            git_("init", "-q", "-b", "main")
            git_("config", "user.email", "t@example.com")
            git_("config", "user.name", "t")
            Path(tmp, "tooling/ci").mkdir(parents=True)
            Path(tmp, "tooling/ci/gate.py").write_text("old\n")
            Path(tmp, "tooling/ci/other.py").write_text("old\n")
            git_("add", "-A")
            git_("commit", "-q", "-m", "base")
            git_("switch", "-q", "-c", "feature")
            Path(tmp, "specs").mkdir()
            Path(tmp, "specs/spec.md").write_text("spec\n")
            if change_ci:
                Path(tmp, "tooling/ci/other.py").write_text("feature\n")
            git_("add", "-A")
            git_("commit", "-q", "-m", "feature")
            head = git_("rev-parse", "HEAD")
            git_("switch", "-q", "main")
            Path(tmp, "tooling/ci/gate.py").write_text("main\n")
            git_("commit", "-q", "-am", "harness fix")
            git_("switch", "-q", "-c", "merge", head)
            git_("merge", "-q", "--no-edit", "main")
            merge = git_("rev-parse", "HEAD")
            if has_base:
                git_("update-ref", "refs/remotes/origin/main", "main")
            git_("switch", "-q", "--detach", head)
            git_("branch", "-q", "-D", "merge")
            Path(tmp, "step.sh").write_text(script, encoding="utf-8")
            Path(tmp, "runner").mkdir()
            # Relative paths: Git Bash's tar on Windows reads `C:` as a remote host.
            env = {**os.environ, "DEFAULT_BRANCH": "main", "GITHUB_EVENT_NAME": event, "GH_TOKEN": "x",
                   "GITHUB_SHA": merge if from_merge else head, "GITHUB_SERVER_URL": "https://invalid.example",
                   "RUNNER_TEMP": "runner", "GITHUB_OUTPUT": "out.txt"}
            result = subprocess.run([bash, "step.sh"], cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            outputs = dict(line.split("=", 1) for line in Path(tmp, "out.txt").read_text().splitlines())
            picked = outputs["dir"]
            expected = head if picked == "tooling/ci" else merge if change_ci else git_("rev-parse", "main")
            self.assertEqual(outputs["sha"], expected)
            self.assertIn("HARNESS_SHA: ${{ steps.harness.outputs.sha }}", self.WORKFLOW)
            directory = Path(picked) if Path(picked).is_absolute() else Path(tmp, picked)
            contents = tuple(Path(directory, name).read_text().strip() for name in ("gate.py", "other.py"))
            return picked, contents, result.stdout

    def test_uses_the_default_branch_scripts_unless_the_pull_request_changes_them(self):
        picked, contents, _ = self.pick()
        self.assertTrue(picked.endswith("harness/tooling/ci"), picked)
        self.assertEqual(contents, ("main", "old"))
        # A pull request that changes tooling/ci: the merge commit's scripts, which match the workflow (#89).
        picked, contents, out = self.pick(change_ci=True)
        self.assertTrue(picked.endswith("harness/tooling/ci"), picked)
        self.assertEqual(contents, ("main", "feature"))
        self.assertIn("from the merge commit", out)
        # Dispatched on the head branch, the workflow comes from the head, and so do the scripts.
        self.assertEqual(self.pick(change_ci=True, from_merge=False)[:2], ("tooling/ci", ("old", "feature")))
        self.assertEqual(self.pick(event="merge_group")[:2], ("tooling/ci", ("old", "old")))
        picked, contents, out = self.pick(has_base=False)
        self.assertEqual((picked, contents), ("tooling/ci", ("old", "old")))
        self.assertIn("::warning::", out)


class AssessLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.enterContext(chdir(self.tmp.name))
        subprocess.run(["git", "init", "-q"], check=True, capture_output=True)
        gate_script = copy_gate_extension(Path(self.tmp.name), ROOT / "tooling/speckit/extensions/agentic")
        self.enterContext(patch.object(gates, "__file__", str(gate_script)))
        self.dir = Path(self.tmp.name) / ".specify" / "assessments" / "042-offline-sync"
        run("init", "--feature-dir", str(self.dir), "--kind", "assess")

    def tearDown(self):
        self.tmp.cleanup()

    def set(self, *pairs):
        return run("set", "--feature-dir", str(self.dir), *pairs)

    def phase(self):
        return json.loads(run("phase", "--feature-dir", str(self.dir))[1])

    def decide(self, verdict):
        (self.dir / "decision.md").write_text(f"# Decision: Offline\n\n- **Verdict**: {verdict}\n", encoding="utf-8")

    def test_phases_follow_stages_verdict_and_approval(self):
        self.assertEqual((self.phase()["kind"], self.phase()["label"]), ("assess", "assess:running"))
        self.set("intake=done", "research=done", "define=done", "shape=skipped", "decide=done",
                 "verdict=needs-clarification", "awaiting=human")
        self.assertEqual((self.phase()["label"], self.phase()["needs_input"]), ("assess:clarify", True))
        self.set("verdict=kill", "awaiting=agent")
        self.assertEqual(self.phase()["label"], "assess:approval")
        self.set("approval=approved", "approved_by=@octocat")
        self.assertEqual(self.phase()["label"], "assess:review")
        with self.assertRaises(SystemExit):
            self.set("clarify=passed")

    def test_merge_check_needs_matching_decision_and_full_evidence_for_go(self):
        self.set("intake=done", "research=done", "define=done", "shape=skipped", "decide=done",
                 "verdict=go", "approval=approved", "approved_by=octocat", "awaiting=none")
        self.decide("kill")
        code, output = run("check", "--feature-dir", str(self.dir), "--require", "merge")
        self.assertEqual(code, 1)
        self.assertIn("shape", output)
        self.assertIn("decision.md says `kill`", output)
        self.set("shape=done")
        self.decide("go")
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 0)


class AssessOutcomeWorkflowTest(unittest.TestCase):
    """.github/workflows/assess-outcome.yml (#78)."""

    WORKFLOW = (ROOT / ".github/workflows/assess-outcome.yml").read_text(encoding="utf-8")

    def test_a_forks_pull_request_stops_with_the_re_run_instead_of_writing(self):
        on = self.WORKFLOW.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertIn("  pull_request:\n", on)
        self.assertNotIn("pull_request_target", on)
        steps = self.WORKFLOW.split("    steps:\n", 1)[1]
        first = steps.split("\n      - name: ", 2)[0]
        self.assertIn("- name: Stop for a pull request from a fork", first)
        self.assertIn("github.event.pull_request.head.repo.full_name != github.repository", first)
        self.assertIn("gh workflow run assess-outcome.yml -f pr=${PR}", first)
        self.assertIn("exit 1", first)


class AssessOutcomeTest(unittest.TestCase):
    DECISION = """# Decision: Offline sync

- **Slug**: 042-offline-sync
- **Verdict**: go

## Verdict & Rationale

Strong demand from field teams.

## If go — Handoff to `/speckit-specify`

- **Problem**: Field teams lose work without connectivity.
- **Chosen approach**: Option A — local queue with background sync
- **In scope / out of scope**: In: forms. Out: attachments.
- **Success metrics**: 95% of offline edits sync within 5 minutes.
- **Expected visuals**: A sync badge on each form shows queued, syncing, or synced.
- **Carried-forward open questions**: Conflict policy?
"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "042-offline-sync"
        self.dir.mkdir()
        (self.dir / "decision.md").write_text(self.DECISION, encoding="utf-8")
        (self.dir / "problem.md").write_text(
            "# Problem Definition: Offline\n\n## Affected Users & Stakeholders\n\n- **Users**: field technicians\n",
            encoding="utf-8")
        self.ledger = {"issue": "42", "verdict": "go", "approval": "approved", "approved_by": "octocat"}

    def tearDown(self):
        self.tmp.cleanup()

    def test_go_opens_a_prefilled_feature_issue_once(self):
        actions = outcome.plan(self.dir, self.ledger, 50, "o/r", existing_handoff=None)
        create = actions[0]
        self.assertEqual((create["type"], create["title"]), ("create_issue", "[Feature]: Offline sync"))
        self.assertEqual(create["labels"], ["sdd:feature", "sdd:triage"])
        for expected in ("<!-- assess-handoff:42 -->", "### Problem and desired outcome",
                         "Field teams lose work", "field technicians", "95% of offline edits",
                         "Option A", "Conflict policy?",
                         "### Expected visuals or UX (optional)\n\nA sync badge on each form"):
            self.assertIn(expected, create["body"])
        self.assertEqual(actions[-1], {"type": "close", "issue": 42, "reason": "completed"})
        again = outcome.plan(self.dir, self.ledger, 50, "o/r", existing_handoff=77)
        self.assertNotIn("create_issue", [a["type"] for a in again])

    def test_kill_and_park_close_as_not_planned(self):
        for verdict, label in (("kill", "assess:kill"), ("needs-clarification", "assess:parked")):
            actions = outcome.plan(self.dir, {**self.ledger, "verdict": verdict}, 50, "o/r", None)
            self.assertNotIn("create_issue", [a["type"] for a in actions])
            self.assertIn(label, next(a for a in actions if a["type"] == "labels")["add"])
            self.assertEqual(actions[-1]["reason"], "not_planned")

    def test_unaccepted_verdict_applies_nothing(self):
        actions = outcome.plan(self.dir, {**self.ledger, "approval": "pending"}, 50, "o/r", None)
        self.assertEqual([a["type"] for a in actions], ["comment", "error"])
        self.assertEqual(outcome.assessment_dirs([".specify/assessments/042-x/gates.md", "README.md"]),
                         [".specify/assessments/042-x"])

    def test_find_handoff_searches_all_paginated_issue_results(self):
        pages = [[{"number": 2, "body": "another feature"}],
                 [{"number": 77, "body": "handoff <!-- assess-handoff:42 -->"}]]
        result = subprocess.CompletedProcess([], 0, json.dumps(pages), "")
        with patch.object(outcome.subprocess, "run", return_value=result) as run_gh:
            self.assertEqual(outcome.find_handoff("owner/repo", 42), 77)
        args = run_gh.call_args.args[0]
        self.assertEqual(args[:3], ["gh", "api", "--paginate"])
        self.assertIn("--slurp", args)


class ActionPinsTest(unittest.TestCase):
    SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"

    def refs(self, text):
        return [ref for _, ref, _ in pins.problems_in(text)]

    def test_tags_and_branches_are_rejected(self):
        text = "steps:\n  - uses: actions/checkout@v7\n  - uses: owner/repo/sub@main\n"
        self.assertEqual(self.refs(text), ["actions/checkout@v7", "owner/repo/sub@main"])

    def test_sha_needs_a_version_comment(self):
        self.assertEqual(self.refs(f"- uses: actions/checkout@{self.SHA}\n"), [f"actions/checkout@{self.SHA}"])
        self.assertEqual(self.refs(f"- uses: actions/checkout@{self.SHA} # v7.0.1\n"), [])

    def test_local_actions_and_docker_digests_are_allowed(self):
        digest = "a" * 64
        text = f"- uses: ./.github/actions/x\n- uses: docker://alpine@sha256:{digest}\n- uses: docker://alpine:3\n"
        self.assertEqual(self.refs(text), ["docker://alpine:3"])

    def test_quoted_keys_are_checked_and_flow_mappings_fail_closed(self):
        # Ported from PerfectThymeTech/allegro@187965b (#79).
        self.assertEqual(self.refs('- "uses": actions/checkout@main\n'), ["actions/checkout@main"])
        self.assertEqual(self.refs(f"- 'uses': actions/checkout@{self.SHA} # v7.0.1\n"), [])
        flow = "- {uses: actions/checkout@main}\n"
        self.assertEqual(self.refs(flow), [flow.strip()])
        self.assertEqual(self.refs(f"- {{uses: actions/checkout@{self.SHA}}} # v7.0.1\n"),
                         [f"- {{uses: actions/checkout@{self.SHA}}} # v7.0.1"])
        self.assertEqual(self.refs("  # uses: actions/checkout@main\n"), [])

    def test_quotes_after_plain_scalar_punctuation_do_not_hide_flow_keys(self):
        for name in ("release-'candidate", 'release-"candidate', 'ready? "candidate', "release:'candidate"):
            with self.subTest(name=name):
                step = f"- {{name: {name}, uses: owner/example@{self.SHA}}} # v1.0.0"
                self.assertEqual(self.refs(step), [step])

    def test_escaped_uses_keys_require_a_literal_block_key(self):
        for key in (r'"us\x65s"', r'"us\u0065s"', r'"us\U00000065s"', r'"\x75\u0073\U00000065s"'):
            with self.subTest(key=key):
                block = f"- {key}: owner/example@{self.SHA} # v1.0.0"
                flow = f"- {{{key}: owner/example@{self.SHA}}} # v1.0.0"
                self.assertEqual(self.refs(block), [block])
                self.assertEqual(self.refs(flow), [flow])
        self.assertEqual(self.refs(r'- name: "Text with us\u0065s: in it"'), [])
        self.assertEqual(self.refs(r'- with: {"us\\u0065s": literal}'), [])
        self.assertEqual(self.refs(r'- with: {"Text with us\u0065s: in it": literal}'), [])

    def test_uses_text_in_scripts_and_comments_isnt_a_key(self):
        # Copilot review on #90: the fail-closed fallback must not flag `uses:` that isn't a mapping key.
        script = "- run: |\n    echo 'uses: is a workflow key'\n    uses: not a key either\n"
        self.assertEqual(self.refs(script), [])
        self.assertEqual(self.refs("- run: echo ok # uses: example\n"), [])
        self.assertEqual(self.refs("- run: >-\n    see {uses: x}\n"), [])
        # After the script ends, keys are checked again, also right after a blank line.
        after = "- run: |\n    echo hi\n\n- uses: actions/checkout@main\n- {uses: actions/checkout@main}\n"
        self.assertEqual(self.refs(after), ["actions/checkout@main", "- {uses: actions/checkout@main}"])
        # A sibling key of the script's step ends the script; a bare `- |` item's text is indented past its dash.
        self.assertEqual(self.refs("- run: |\n    echo\n  uses: actions/checkout@main\n"), ["actions/checkout@main"])
        self.assertEqual(self.refs("args:\n  - |\n    uses: text\n  - uses: actions/checkout@main\n"),
                         ["actions/checkout@main"])
        # Copilot review on #90: flow sequences, escaped quotes, and quoted text.
        self.assertEqual(self.refs("steps: [uses: actions/checkout@main]\n"), ["steps: [uses: actions/checkout@main]"])
        escaped = '- {name: "a \\" # b", uses: actions/checkout@main}\n'
        self.assertEqual(self.refs(escaped), [escaped.strip()])
        doubled = "- {name: 'it''s # here', uses: actions/checkout@main}\n"
        self.assertEqual(self.refs(doubled), [doubled.strip()])
        self.assertEqual(self.refs('- {"name": "Check uses: pinning", "run": "echo ok"}\n'), [])
        self.assertEqual(self.refs('- {"uses": actions/checkout@main}\n'), ['- {"uses": actions/checkout@main}'])
        # An apostrophe in plain text isn't a quote (Copilot review on #90).
        plain = "- {name: Don't skip pins, uses: actions/checkout@main}\n"
        self.assertEqual(self.refs(plain), [plain.strip()])
        self.assertEqual(self.refs("- name: Don't use: old pins\n  run: echo ok\n"), [])
        # Quoted text inside a plain value isn't a key either (Copilot review on #90).
        self.assertEqual(self.refs("- run: echo '{\"uses\":\"example\"}'\n"), [])
        self.assertEqual(self.refs("- run: curl -d {'uses':x} example\n"), [])
        # A key's colon is followed by whitespace (or a flow indicator); `a:|` isn't a block scalar header.
        self.assertEqual(self.refs("- run: echo uses:x\n"), [])
        self.assertEqual(self.refs("- name: a:|\n  uses: actions/checkout@main\n"), ["actions/checkout@main"])
        self.assertEqual(self.refs("- {uses: actions/checkout@main}\n"), ["- {uses: actions/checkout@main}"])
        # After a quoted key, the value may follow the colon directly (Copilot review on #90).
        compact = '- {"uses":"actions/checkout@main"}\n'
        self.assertEqual(self.refs(compact), [compact.strip()])
        escaped = '- {"\\x75ses":"actions/checkout@main"}\n'
        self.assertEqual(self.refs(escaped), [escaped.strip()])
        # A `#` inside quotes isn't a comment.
        self.assertEqual(self.refs("- {name: 'a # b', uses: actions/checkout@main}\n"),
                         ["- {name: 'a # b', uses: actions/checkout@main}"])

    def test_anchors_and_tags_do_not_hide_flow_keys(self):
        # #112: an anchor or tag before a flow mapping put the scanner into plain-scalar mode.
        for step in ('- &checkout {"uses": "actions/checkout@main"}', "- !!map {'uses': actions/checkout@main}",
                     '- &a !!map {"uses":"actions/checkout@main"}', 'steps: &s [{"uses": "actions/checkout@main"}]',
                     '- !<tag:yaml.org,2002:map> {"uses":"actions/checkout@main"}'):
            with self.subTest(step=step):
                self.assertEqual(self.refs(step + "\n"), [step])
        # A property doesn't make quoted text in a value a key, and an anchored block key is still checked.
        self.assertEqual(self.refs('- name: &n "Check uses: pinning"\n'), [])
        self.assertEqual(self.refs("- &step uses: actions/checkout@main\n"), ["- &step uses: actions/checkout@main"])

    def test_verbatim_tags_preserve_quoted_scalar_boundaries(self):
        for line in ('name: !<tag:yaml.org,2002:str> "Check uses: pinning"',
                     'names: [!<tag:yaml.org,2002:str> "Check uses: pinning", "Build"]'):
            with self.subTest(line=line):
                self.assertEqual(self.refs(line), [])


class AuthorGateTest(unittest.TestCase):
    def event(self, association, login="someone", number=7):
        return {"issue": {"number": number, "author_association": association, "user": {"login": login}}}

    def test_owners_members_and_collaborators_pass_without_side_effects(self):
        for association in ("OWNER", "MEMBER", "COLLABORATOR"):
            allowed, _, commands = author_gate.plan(self.event(association), "sdd:ready")
            self.assertTrue(allowed, association)
            self.assertEqual(commands, [])

    def test_outsiders_lose_the_label_and_get_a_refile_note(self):
        for association in ("NONE", "FIRST_TIMER", "FIRST_TIME_CONTRIBUTOR", "CONTRIBUTOR", "MANNEQUIN", None):
            allowed, reason, commands = author_gate.plan(self.event(association, "stranger"), "assess:ready")
            self.assertFalse(allowed, association)
            self.assertIn("@stranger", reason)
            self.assertEqual(commands[0], ["issue", "edit", "7", "--repo", "{repo}", "--remove-label", "assess:ready"])
            self.assertEqual(commands[1][:5], ["issue", "comment", "7", "--repo", "{repo}"])
            self.assertIn("your own words", commands[1][-1])
            self.assertIn("`assess:ready`", commands[1][-1])

    def test_issues_opened_by_repository_workflows_pass(self):
        allowed, _, commands = author_gate.plan(self.event("NONE", "github-actions[bot]"), "sdd:ready")
        self.assertTrue(allowed)
        self.assertEqual(commands, [])

    def test_main_reports_the_decision_as_a_step_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            event_path, output_path = Path(tmp, "event.json"), Path(tmp, "output")
            event_path.write_text(json.dumps(self.event("CONTRIBUTOR")), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(event_path), "GITHUB_OUTPUT": str(output_path),
                   "GITHUB_REPOSITORY": "octo/repo", "LABEL": "sdd:ready", "DRY_RUN": "1"}
            out = StringIO()
            with patch.dict(os.environ, env), patch.object(author_gate.subprocess, "run") as gh, redirect_stdout(out):
                self.assertEqual(author_gate.main(), 0)
            gh.assert_not_called()
            self.assertEqual(output_path.read_text(encoding="utf-8"), "allowed=false\n")
            self.assertIn("DRY RUN: gh issue edit 7 --repo octo/repo --remove-label sdd:ready", out.getvalue())

    def comment(self, login, association):
        return {"user": {"login": login}, "author_association": association}

    def test_comments_from_outsiders_block_and_unlock_what_the_gate_locked(self):
        comments = [self.comment("maintainer", "OWNER"), self.comment("stranger", "NONE"),
                    self.comment("stranger", "NONE"), self.comment("drive-by", "CONTRIBUTOR")]
        allowed, reason, commands = author_gate.plan_comments(7, "sdd:ready", comments, locked_here=True)
        self.assertFalse(allowed)
        self.assertIn("@drive-by, @stranger", reason)
        self.assertEqual(commands[0], ["issue", "edit", "7", "--repo", "{repo}", "--remove-label", "sdd:ready"])
        self.assertIn("@drive-by, @stranger", commands[1][-1])
        self.assertEqual(commands[2], ["api", "-X", "DELETE", "repos/{repo}/issues/7/lock", "--silent"])
        _, _, commands = author_gate.plan_comments(7, "sdd:ready", comments, locked_here=False)
        self.assertEqual(len(commands), 2)

    def test_comments_from_maintainers_and_automation_pass(self):
        comments = [self.comment("maintainer", "MEMBER"), self.comment("github-actions[bot]", "NONE"),
                    self.comment("Copilot", "NONE"), self.comment("copilot-swe-agent", "NONE")]
        allowed, _, commands = author_gate.plan_comments(7, "sdd:ready", comments, locked_here=True)
        self.assertTrue(allowed)
        self.assertEqual(commands, [])

    def test_main_locks_before_reading_the_comments(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            event_path, output_path = Path(tmp, "event.json"), Path(tmp, "output")
            event_path.write_text(json.dumps(self.event("OWNER")), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(event_path), "GITHUB_OUTPUT": str(output_path),
                   "GITHUB_REPOSITORY": "octo/repo", "LABEL": "sdd:ready", "DRY_RUN": "1"}

            def fetch(repo, number):
                calls.append("fetch")
                return [self.comment("stranger", "NONE")]

            out = StringIO()
            with patch.dict(os.environ, env), patch.object(author_gate, "fetch_comments", side_effect=fetch), \
                    redirect_stdout(out):
                self.assertEqual(author_gate.main(), 0)
            lines = out.getvalue().splitlines()
            lock = lines.index("DRY RUN: gh api -X PUT repos/octo/repo/issues/7/lock --silent")
            self.assertEqual(calls, ["fetch"])
            self.assertIn("DRY RUN: gh api -X DELETE repos/octo/repo/issues/7/lock --silent", lines[lock + 1:])
            self.assertEqual(output_path.read_text(encoding="utf-8"), "allowed=false\n")


class TriageSweepTest(unittest.TestCase):
    HEAD = "a" * 40
    REVIEW_AT = "2026-12-05T21:29:06Z"
    COPILOT = {"login": "Copilot", "type": "Bot"}

    def pr(self, **extra):
        repo = {"full_name": "octo/repo"}
        pr = {"number": 14, "state": "open", "draft": False, "labels": [], "assignees": [],
              "user": {"login": "maintainer", "type": "User"},
              "head": {"repo": repo, "sha": self.HEAD, "ref": "feature/x"}, "base": {"repo": repo}}
        pr.update(extra)
        return pr

    def timeline(self, *extra):
        return [
            {"event": "review_requested", "created_at": "2026-12-05T21:27:00Z",
             "actor": {"login": "requester", "type": "User"}, "requested_reviewer": self.COPILOT},
            {"event": "reviewed", "submitted_at": self.REVIEW_AT, "user": self.COPILOT, "state": "commented"},
            *extra,
        ]

    IDS = itertools.count(1001)
    PR_URL = "https://github.com/octo/repo/pull/14"

    @classmethod
    def thread(cls, author="copilot-pull-request-reviewer", resolved=False, *replies):
        root = {"databaseId": (rid := next(cls.IDS)), "url": f"{cls.PR_URL}#discussion_r{rid}",
                "createdAt": "2026-12-05T21:28:00Z", "body": "Off by one.",
                "author": {"login": author, "__typename": "Bot"}}
        return {"id": f"PRRT_{rid}", "isResolved": resolved,
                "comments": [root, *(r(rid) if callable(r) else r for r in replies)]}

    def plan(self, pr=None, timeline=None, threads=None, runs=(), writers=("requester", "maintainer")):
        threads = [self.thread()] if threads is None else threads
        return triage_sweep.plan(pr or self.pr(), self.timeline() if timeline is None else timeline,
                                 lambda: threads, lambda: list(runs), lambda login: login in writers)

    @staticmethod
    def waits_for_triage(thread, writers=("requester", "maintainer")):
        """Whether a person's decision in the thread still waits for triage to carry it out."""
        return triage_sweep.finding_state(thread, lambda login: login in writers).state == "follow"

    FOOTER = ("<!-- gh-aw-agentic-workflow: SDD review triage, engine: copilot, id: 1, "
              "workflow_id: sdd-review-triage, run: https://example.test/run -->")
    # A round took the lock at 21:45 and escalated the Copilot thread at 21:50.
    LOCK = {"event": "labeled", "created_at": "2026-12-05T21:45:00Z", "label": {"name": "sdd:review-triage"}}

    @classmethod
    def reply(cls, at, body, login="maintainer", kind="User", rid=0):
        rid = rid or next(cls.IDS)
        return {"databaseId": rid, "url": f"{cls.PR_URL}#discussion_r{rid}", "createdAt": at, "body": body,
                "author": {"login": login, "__typename": kind}, "lastEditedAt": None, "isMinimized": False}

    def triaged(self, at, body="Escalated."):
        return self.reply(at, f"{body}\n\n{self.FOOTER}", "github-actions", "Bot")

    EVIDENCE = "\nEvidence: passed at `bbbbbbbbbbbb`: regression."

    def linked(self, at, decision, body="Applied in fix(ci): handled." + EVIDENCE):
        """A triage reply that links the decision it acted on, or no decision for None."""
        lines = triage_sweep.triage_decisions
        return lambda root: self.triaged(at, body + "\n" + (lines.recheck_line(root, decision["url"]) if decision
                                                            else lines.none_line(root)))

    def escalated(self, *replies, resolved=False):
        return self.thread("copilot-pull-request-reviewer", resolved, self.triaged("2026-12-05T21:50:00Z"), *replies)

    def test_dispatches_for_the_copilot_review_requester(self):
        action, _, actor = self.plan()
        self.assertEqual((action, actor), ("dispatch", "requester"))
        command = triage_sweep.dispatch_command("octo/repo", "main", 14, "abc123", actor)
        context = json.loads(command[-1].split("=", 1)[1])
        self.assertEqual(command[:3], ["workflow", "run", "sdd-review-triage.lock.yml"])
        self.assertEqual(context, {"item_type": "pull_request", "item_number": "14", "repo": "octo/repo",
                                   "pr_head_sha": "abc123", "trigger_label": "sdd:re-triage", "actor": "requester"})

    def test_only_unhandled_copilot_threads_count(self):
        footer = ("> Generated by [SDD review triage](https://example.test/run)\n\n<!-- gh-aw-agentic-workflow: SDD review "
                  "triage, engine: copilot, id: 1, workflow_id: sdd-review-triage, run: https://example.test/run -->")
        at = "2026-12-05T21:50:00Z"
        triaged = self.reply(at, f"Applied.\n\n{footer}", "github-actions", "Bot")
        spoofed = self.reply(at, footer, "someone")
        other_app = self.reply(at, f"Applied.\n\n{footer}", "some-app", "Bot")
        other = self.reply(at, footer.replace("sdd-review-triage,", "sdd-review-triage-v2,"), "github-actions", "Bot")
        self.assertEqual(self.plan(threads=[self.thread("copilot-pull-request-reviewer", False, triaged),
                                            self.thread("copilot-pull-request-reviewer", True),
                                            self.thread("a-person")])[0], "skip")
        for reply in (spoofed, other_app, other):
            self.assertEqual(self.plan(threads=[self.thread("copilot-pull-request-reviewer", False, reply)])[0], "dispatch")
        quoted_in_code = dict(other, body=f"```\n{footer}\n```\n\n{other['body']}")
        self.assertEqual(self.plan(threads=[self.thread("copilot-pull-request-reviewer", False, quoted_in_code)])[0],
                         "dispatch")
        quoting = self.thread()
        quoting["comments"][0]["body"] = f"This drops the footer:\n{footer}"
        self.assertEqual(self.plan(threads=[quoting])[0], "dispatch")

    def test_skips_when_a_round_already_started_or_was_dispatched(self):
        lock = {"event": "labeled", "created_at": "2026-12-05T21:40:00Z", "label": {"name": "sdd:review-triage"}}
        self.assertEqual(self.plan(timeline=self.timeline(lock))[0], "skip")
        old_lock = dict(lock, created_at="2026-12-05T20:00:00Z")
        self.assertEqual(self.plan(timeline=self.timeline(old_lock))[0], "dispatch")
        run = {"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T22:23:00Z", "status": "queued"}
        self.assertEqual(self.plan(runs=[run])[0], "skip")
        other = [dict(run, display_title="SDD review triage: PR #140"), dict(run, created_at="2026-12-05T21:00:00Z")]
        self.assertEqual(self.plan(runs=other)[0], "dispatch")

    def test_retries_failed_dispatches_three_times(self):
        failed = {"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T22:23:00Z",
                  "status": "completed", "conclusion": "failure"}
        self.assertEqual(self.plan(runs=[failed, dict(failed, conclusion="cancelled")])[0], "dispatch")
        action, reason, _ = self.plan(runs=[failed] * 3)
        self.assertEqual(action, "skip")
        self.assertIn("failed 3 times", reason)
        self.assertEqual(self.plan(runs=[dict(failed, conclusion="success")])[0], "skip")

    def test_precheck_skips_drafts_forks_and_busy_pull_requests(self):
        fork = self.pr(head={"repo": {"full_name": "stranger/repo"}, "sha": "abc123"})
        for pr in (self.pr(draft=True), fork, self.pr(labels=[{"name": "sdd:re-triage"}]),
                   self.pr(labels=[{"name": "sdd:review-triage"}])):
            self.assertEqual(self.plan(pr=pr)[0], "skip")
        self.assertEqual(self.plan(timeline=self.timeline()[:1])[1], "no Copilot code review")

    def test_falls_back_to_a_writer_then_asks_once(self):
        assigned = self.pr(user={"login": "Copilot", "type": "Bot"}, assignees=[{"login": "owner", "type": "User"}])
        self.assertEqual(self.plan(pr=assigned, writers=("owner",))[2], "owner")
        self.assertEqual(self.plan(pr=assigned, writers=())[0], "ask")
        asked = {"event": "commented", "created_at": "2026-12-05T22:23:00Z", "body": triage_sweep.ask_comment(1)}
        self.assertEqual(self.plan(pr=assigned, timeline=self.timeline(asked), writers=())[0], "skip")

    def test_a_triage_reply_waits_until_a_triage_reply_follows_it(self):
        decision = self.reply("2026-12-05T22:00:00Z", "triage: apply")
        self.assertFalse(self.waits_for_triage(self.escalated()))
        self.assertTrue(self.waits_for_triage(self.escalated(decision)))
        # Also without a Copilot review, and for a question.
        self.assertTrue(self.waits_for_triage(self.thread("a-person", False, self.triaged(
            "2026-12-05T21:50:00Z"), self.reply("2026-12-05T22:00:00Z", "  Triage: explain the cost"))))
        # A decision posted while the round ran still counts when the reply says it acted on none (Q4). Without a
        # link nothing shows whether the round read it: a person decides again (FR-008).
        during = self.reply("2026-12-05T21:47:00Z", "triage: reject No.")
        for answer, expected in ((self.linked("2026-12-05T21:50:00Z", None, "Escalated."), True),
                                 (self.triaged("2026-12-05T21:50:00Z"), False)):
            self.assertEqual(self.waits_for_triage(self.thread(
                "copilot-pull-request-reviewer", False, during, answer)), expected)
        # Resolving doesn't carry out a reject: only a linked reply does (FR-011).
        self.assertTrue(self.waits_for_triage(self.escalated(
            dict(decision, body="triage: reject Not reachable."), resolved=True)))
        carried_out = [self.escalated(decision, self.linked("2026-12-05T22:10:00Z", decision)),
                       self.escalated(decision, self.triaged("2026-12-05T22:10:00Z", "Applied."))]
        not_counted = [self.escalated(dict(decision, body="Looks fine; triage: apply")),
                       self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply", "a-reader")),
                       self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply", "some-app", "Bot"))]
        for thread in carried_out + not_counted:
            self.assertFalse(self.waits_for_triage(thread))

    def test_a_decision_in_a_resolved_thread_waits_until_triage_carries_it_out(self):
        # #109: the escalated thread was resolved (by Copilot or a person), then a maintainer decided it.
        decides = lambda login: login == "maintainer"
        later = "2026-12-05T22:00:00Z"

        def resolved(*replies):
            return self.resolved_escalation(*replies)

        for body, escalated in (("triage: apply", []), ("triage: use a constant instead", []),
                                ("triage: reject Not reachable.", []), ("triage: explain why", ["T1"])):
            with self.subTest(body=body):
                thread = resolved(self.reply(later, body))
                self.assertEqual(triage_sweep.review_thread_counts([thread], decides), (1, escalated))
                self.assertTrue(self.waits_for_triage(thread))
        # Only a reply that links the decision, with the evidence its action requires, records that it was carried
        # out. An apply linked without a verified fix stays pending with the same decision for triage to carry out
        # (US1 scenario 4); anything else less waits on a person and isn't carried out again.
        apply, reject = self.reply(later, "triage: apply"), self.reply(later, "triage: reject Not reachable.")
        done = "2026-12-05T22:10:00Z"
        for decision, answer, counts, waits in (
            (apply, self.linked(done, apply), (0, []), False),
            (reject, self.linked(done, reject, "Not applied: not reachable."), (0, []), False),
            (apply, self.linked(done, apply, "Applied in fix(ci): x."), (1, []), True),
            (apply, self.triaged(done, "Applied in fix(ci): x." + self.EVIDENCE), (1, ["T1"]), False),
            (reject, self.linked(done, reject), (1, ["T1"]), False),
        ):
            with self.subTest(decision=decision["body"], counts=counts):
                thread = resolved(decision, answer)
                self.assertEqual(triage_sweep.review_thread_counts([thread], decides), counts)
                self.assertEqual(self.waits_for_triage(thread), waits)

    def test_later_reply_wins_when_resolved_thread_decisions_share_a_timestamp(self):
        decides = lambda login: login == "maintainer"
        at = "2026-12-05T22:00:00Z"
        reject = self.reply(at, "triage: reject Not reachable.")
        apply = self.reply(at, "triage: apply")

        for first, last in ((reject, apply), (apply, reject)):
            with self.subTest(last=last["body"]):
                thread = self.resolved_escalation(first, last)
                self.assertEqual(triage_sweep.finding_state(thread, decides).decision.url, last["url"])
                self.assertEqual(triage_sweep.review_thread_counts([thread], decides), (1, []))
                self.assertTrue(self.waits_for_triage(thread))

    def test_an_answered_explain_question_isnt_pending_again(self):
        question = self.reply("2026-12-05T21:47:00Z", "triage: explain why", rid=77)
        answer = self.triaged("2026-12-05T21:50:00Z", f"💬 **Explained** ([question]({question['url']})): because.")
        self.assertFalse(self.waits_for_triage(self.thread(
            "copilot-pull-request-reviewer", False, question, answer)))
        other = dict(answer, body=answer["body"].replace("discussion_r77", "discussion_r770"))
        self.assertTrue(self.waits_for_triage(self.thread(
            "copilot-pull-request-reviewer", False, question, other)))
        # An older answer without a link can't be tied to the question: a person asks again (FR-008).
        unlinked = self.thread("copilot-pull-request-reviewer", False, question,
                               dict(answer, body="Answer: because.\n\n" + self.FOOTER))
        self.assertFalse(self.waits_for_triage(unlinked))
        self.assertEqual(triage_sweep.review_thread_counts([unlinked], lambda _: True), (1, [unlinked["id"]]))
        # The newest reply wins: a decision after the answered question is pending.
        decision = self.reply("2026-12-05T21:55:00Z", "triage: apply")
        self.assertTrue(self.waits_for_triage(self.thread(
            "copilot-pull-request-reviewer", False, question, answer, decision)))

    def test_handoff_covers_the_linked_decision_even_when_it_arrived_during_the_lock(self):
        source = self.reply("2026-12-05T21:46:00Z", "triage: apply", rid=77)
        source["url"] = "https://github.com/octo/repo/pull/14#discussion_r77"
        body = f"🙋 **Escalated:** blocked\n\nHandoff E11: [decision]({source['url']}) on `feature` at `{'a' * 40}`"
        handoff = dict(self.triaged("2026-12-05T21:50:00Z", body), databaseId=101)
        thread = dict(self.thread("copilot-pull-request-reviewer", True, source, handoff), id="T")
        thread["comments"][0]["databaseId"] = 11
        for _ in range(3):
            self.assertIsNone(triage_sweep.finding_state(thread, lambda _: True).decision)
            self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True), (1, ["T"]))
            self.assertFalse(self.waits_for_triage(thread))
        again = self.reply("2026-12-05T22:00:00Z", "triage: apply", rid=78)
        again["url"] = "https://github.com/octo/repo/pull/14#discussion_r78"
        thread["comments"].append(again)
        self.assertTrue(self.waits_for_triage(thread))
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True), (1, []))
        thread["comments"].append(self.triaged("2026-12-05T22:02:00Z", "Applied in something, no verification."))
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True), (1, ["T"]))
        thread["comments"].append(self.triaged("2026-12-05T22:03:00Z", "Applied in fix.\nEvidence: passed at `bbbbbbbbbbbb`: regression."
                                               f"\nDecision E11: [decision]({again['url']})"))
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True), (0, []))

    def escalation(self, at="2026-12-05T21:50:00Z"):
        return self.triaged(at, "🙋 **Escalated:** needs a person.")

    def resolved_escalation(self, *replies, by="Copilot"):
        thread = self.thread("copilot-pull-request-reviewer", True, self.escalation(), *replies)
        return dict(thread, id="T1", resolvedBy={"login": by})

    def test_finds_escalations_resolved_without_a_decision(self):
        decides = lambda login: login == "maintainer"
        later = "2026-12-05T22:00:00Z"
        undecided = [
            self.resolved_escalation(),
            self.resolved_escalation(self.reply(later, "triage: explain why")),
            self.resolved_escalation(self.reply(later, "triage: apply", "a-reader")),
            self.resolved_escalation(self.reply(later, "triage: apply", "some-app", "Bot")),
            self.resolved_escalation(self.reply(later, "Looks fine to me")),
            # A decision before the latest escalation doesn't decide it.
            dict(self.thread("copilot-pull-request-reviewer", True, self.escalation("2026-12-05T21:40:00Z"),
                             self.reply("2026-12-05T21:45:00Z", "triage: apply"), self.escalation()),
                 id="T1", resolvedBy={"login": "maintainer"}),
        ]
        for thread in undecided:
            with self.subTest(thread=thread["comments"][-1]["body"][:30]):
                self.assertEqual(triage_sweep.undecided_resolutions([thread], decides), [thread])
        decided = [
            self.resolved_escalation(self.reply(later, "triage: apply"), by="github-actions"),
            self.resolved_escalation(self.reply(later, "triage: reject Not reachable."), by="maintainer"),
            dict(self.resolved_escalation(), isResolved=False),
            # Applied or rejected by triage on its own (no escalation), or never answered by triage.
            dict(self.thread("copilot-pull-request-reviewer", True, self.triaged("2026-12-05T21:50:00Z", "Applied.")),
                 id="T2", resolvedBy={"login": "github-actions"}),
            dict(self.thread("copilot-pull-request-reviewer", True), id="T3", resolvedBy={"login": "Copilot"}),
            # A reviewer's own comment that quotes an escalation isn't one.
            dict(self.thread("copilot-pull-request-reviewer", True), id="T4", resolvedBy={"login": "Copilot"},
                 comments=[self.escalation()]),
        ]
        for thread in decided:
            with self.subTest(thread=thread.get("id")):
                self.assertEqual(triage_sweep.undecided_resolutions([thread], decides), [])

    def test_newest_eligible_reply_controls_whether_to_reopen(self):
        decides = lambda login: login == "maintainer"
        apply = self.reply("2026-12-05T22:00:00Z", "triage: apply")
        explain = self.reply("2026-12-05T22:01:00Z", "triage: explain why", rid=77)
        answer = self.triaged("2026-12-05T22:02:00Z",
                              f"💬 **Explained** ([question]({self.PR_URL}#discussion_r77)): Details.")
        later_apply = self.reply("2026-12-05T22:03:00Z", "triage: apply")
        reader_question = self.reply("2026-12-05T22:01:00Z", "triage: explain why", "a-reader")

        for label, replies, reopen in (
            ("newer question", (apply, explain), True),
            ("answered newer question", (apply, explain, answer), True),
            ("newer decision", (apply, explain, answer, later_apply), False),
            ("question from a non-writer", (apply, reader_question), False),
        ):
            with self.subTest(label=label):
                thread = self.resolved_escalation(*replies)
                self.assertEqual(triage_sweep.undecided_resolutions([thread], decides), [thread] if reopen else [])

    def run_reopen(self, argv, threads, env=None, labels=(), fail=None, timeline=None,
                   gates_pages=None, live_head=HEAD, failed_read=None, dispatched=None,
                   triage_runs=(), live_changes=None, recent=()):
        calls = []
        runs_api = f"repos/octo/repo/actions/workflows/sdd-gates.yml/runs?head_sha={self.HEAD}&per_page=100"
        pr_api = "repos/octo/repo/pulls/14"
        if gates_pages is None:
            gates_pages = [{"workflow_runs": []}]
        responses = {
            ("api", pr_api): json.dumps(self.pr(body="Closes #3", labels=[{"name": name} for name in labels])),
            ("api", pr_api, "--jq", ".head.sha"): live_head + "\n",
            ("api", "--paginate", "--slurp", runs_api): json.dumps(gates_pages),
            ("api", "repos/octo/repo", "--jq", ".default_branch"): "main\n",
            ("api", "repos/octo/repo/collaborators/maintainer/permission"): '{"permission":"admin"}',
            **{("api", f"repos/octo/repo/actions/runs/{run['id']}"): json.dumps(run)
               for page in gates_pages for run in page.get("workflow_runs", [])},
        }

        pr_reads = 0

        def gh_text(args, **kwargs):
            nonlocal pr_reads
            if args == ["api", pr_api]:
                pr_reads += 1
                if pr_reads > 1 and live_changes is not None:
                    return json.dumps(self.pr(**live_changes))
            if failed_read and args[-1] == {"head": ".head.sha", "runs": runs_api}[failed_read]:
                raise subprocess.CalledProcessError(1, args, stderr=f"HTTP 502: {failed_read} read failed")
            return responses[tuple(args)]

        def run_gh(args, dry):
            if fail and fail in args:
                raise subprocess.CalledProcessError(1, args, stderr=f"HTTP 502: {fail} failed")
            calls.append(args)

        environ = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", **(env or {})}
        clock = [0.0]

        def listing(pages):
            page = pages.pop(0) if len(pages) > 1 else pages[0]
            if isinstance(page, Exception):
                raise page
            return page
        with patch.object(triage_sweep.os, "environ", environ), patch.object(triage_sweep.sys, "argv", ["x", *argv]), \
                redirect_stdout(StringIO()) as out, \
                patch.object(triage_sweep, "gh_text", side_effect=gh_text), \
                patch.object(triage_sweep, "_review_head", return_value=self.HEAD), \
                patch.object(triage_sweep, "fetch_threads", return_value=threads), \
                patch.object(triage_sweep, "fetch_timeline",
                             return_value=self.timeline() if timeline is None else timeline), \
                patch.object(triage_sweep, "fetch_triage_runs", return_value=list(triage_runs)), \
                patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=list(recent)), \
                patch.object(triage_sweep, "fetch_dispatched_triage_runs",
                             side_effect=AssertionError("unexpected run listing") if dispatched is None
                             else lambda repo, since: listing(dispatched)), \
                patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(triage_sweep.time, "sleep", side_effect=lambda s: clock.__setitem__(0, clock[0] + s)), \
                patch.object(triage_sweep, "run_gh", side_effect=run_gh):
            self.assertEqual(triage_sweep.main(), 0)
        self.waited = clock[0]
        return calls, out.getvalue()

    def test_rechecks_live_target_and_active_triage_before_dispatch_or_notice(self):
        timeline = self.timeline()
        timeline[0]["actor"]["login"] = "maintainer"
        head = self.pr()["head"]
        busy = {"display_title": "SDD review triage: PR #14", "status": "queued"}
        for blocked, expected in (("", "workflow"), ("maintainer", "pr")):
            def publish(**kwargs):
                return self.run_reopen([], [self.thread()], {"BLOCKED_USERS": blocked},
                                       timeline=timeline, dispatched=[[]], **kwargs)

            calls, _ = publish()
            self.assertEqual([c[0] for c in calls], [expected])
            for change in ({"head": dict(head, sha="def456")}, {"head": dict(head, ref="renamed")},
                           {"head": dict(head, repo={"full_name": "fork/repo"})}, {"state": "closed"},
                           {"draft": True}, {"labels": [{"name": "sdd:review-triage"}]}):
                with self.subTest(blocked=blocked, change=change):
                    calls, out = publish(live_changes=change)
                    self.assertEqual(calls, [])
                    self.assertIn("PR #14: skip:", out)
                    self.assertEqual(self.waited, 0)
            self.assertEqual(publish(recent=[busy])[0], [])
            self.assertEqual(len(publish(recent=[dict(busy, display_title="PR #15")])[0]), 1)

    def test_dispatch_appearing_in_the_final_snapshot_prevents_a_second_start(self):
        requested = dict(self.timeline()[0], actor={"login": "maintainer", "type": "User"})
        run = {"id": 7, "display_title": "SDD review triage: PR #14", "status": "queued",
               "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        for listed in (run, dict(run, status="completed", conclusion="success")):
            with self.subTest(status=listed["status"]):
                calls, out = self.run_reopen([], [self.thread()], timeline=[requested, self.timeline()[1]],
                                             dispatched=[[listed]])
                self.assertEqual(calls, [])
                self.assertIn("PR #14: skip:", out)
                self.assertEqual(self.waited, 0)

    def test_a_dispatch_holds_the_slot_until_the_triage_run_is_listed(self):
        # Two sweep jobs for #99 started triage 9 seconds apart: the second didn't list the first's run yet.
        requested = dict(self.timeline()[0], actor={"login": "maintainer", "type": "User"})
        timeline = [requested, self.timeline()[1]]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        listed = {"id": 2, "display_title": "SDD review triage: PR #14", "created_at": now}
        calls, out = self.run_reopen([], [self.thread()], timeline=timeline, dispatched=[[], [], [], [listed]])
        self.assertEqual([c[:3] for c in calls], [["workflow", "run", "sdd-review-triage.lock.yml"]])
        self.assertEqual(self.waited, 10)
        self.assertNotIn("::warning::", out)
        # The run never shows: give up after 30 seconds with a warning instead of failing the sweep.
        calls, out = self.run_reopen([], [self.thread()], timeline=timeline, dispatched=[[]])
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.waited, 30)
        self.assertIn("::warning::PR #14: the dispatched triage run wasn't listed within 30 seconds", out)

    def test_a_retry_does_not_release_the_slot_for_a_recent_failed_run(self):
        requested = dict(self.timeline()[0], actor={"login": "maintainer", "type": "User"})
        timeline = [requested, self.timeline()[1]]
        now = datetime(2026, 12, 9, 15, 40, 31, tzinfo=timezone.utc)
        failed = {"id": 1, "display_title": "SDD review triage: PR #14", "created_at": "2026-12-09T15:40:26Z",
                  "status": "completed", "conclusion": "startup_failure"}
        retry = dict(failed, id=2, created_at="2026-12-09T15:40:33Z", status="queued", conclusion=None)
        with patch.object(triage_sweep, "datetime", wraps=datetime) as clock:
            clock.now.return_value = now
            calls, out = self.run_reopen([], [self.thread()], timeline=timeline, triage_runs=[failed],
                                         dispatched=[[failed], [failed], [failed, retry]])
        self.assertEqual([c[:3] for c in calls], [["workflow", "run", "sdd-review-triage.lock.yml"]])
        self.assertEqual(self.waited, 5)
        self.assertNotIn("::warning::", out)
        # A failed snapshot still dispatches; the hold then counts any run listed since the dispatch.
        broken = subprocess.CalledProcessError(1, ["gh"], stderr="HTTP 502")
        fresh = dict(retry, created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        calls, out = self.run_reopen([], [self.thread()], timeline=timeline, dispatched=[broken, [], [fresh]])
        self.assertEqual([c[:3] for c in calls], [["workflow", "run", "sdd-review-triage.lock.yml"]])
        self.assertIn("::warning::PR #14: couldn't list triage runs before dispatching: HTTP 502", out)
        self.assertNotIn("wasn't listed", out)

    def test_only_a_new_run_for_the_pull_request_counts_as_dispatched(self):
        since = "2026-12-09T15:40:21Z"
        other = {"id": 3, "display_title": "SDD review triage: PR #15", "created_at": "2026-12-09T15:40:31Z"}
        older = {"id": 1, "display_title": "SDD review triage: PR #14", "created_at": "2026-12-09T15:30:00Z"}
        new = {"id": 2, "display_title": "SDD review triage: PR #14", "created_at": "2026-12-09T15:40:31Z"}

        def failed():
            raise subprocess.CalledProcessError(1, ["gh"], stderr="HTTP 502")

        polls = iter([lambda: [other, older], failed, lambda: [older, new]])
        with patch.object(triage_sweep.time, "monotonic", return_value=0):
            sleeps = []
            self.assertTrue(triage_sweep.wait_until_dispatched(lambda: next(polls)(), 14, since, set(), sleeps.append))
        self.assertEqual(sleeps, [5, 5])

    def test_waiting_and_dispatched_runs_never_start_another_wait(self):
        workflow = (ROOT / ".github/workflows/sdd-triage-sweep.yml").read_text(encoding="utf-8")
        self.assertIn("      START_WAITER: ${{ github.event_name == 'workflow_run' }}\n", workflow)

    def test_sweep_defers_gates_refresh_if_any_page_has_an_active_run(self):
        failed = {"event": "pull_request", "status": "completed", "conclusion": "failure", "id": 1}
        for event, status in (("pull_request", "in_progress"), ("pull_request_review", "queued"),
                              ("workflow_dispatch", "queued")):
            with self.subTest(event=event, status=status):
                active = {"event": event, "status": status, "id": 2}
                calls, out = self.run_reopen([], [self.resolved_escalation()], gates_pages=[
                    {"workflow_runs": [failed]}, {"workflow_runs": [active]},
                ])
                self.assertEqual(calls, [])
                self.assertIn("an SDD gates run is already going", out)

    def test_sweep_prefers_rerunning_the_oldest_failed_or_cancelled_pr_run(self):
        def run(run_id, event, conclusion, timestamp):
            return {"id": run_id, "event": event, "status": "completed", "conclusion": conclusion,
                    "created_at": f"2026-12-05T20:{timestamp}:00Z", "run_started_at": f"2026-12-05T20:{timestamp}:00Z"}

        for conclusion, event in (("failure", "pull_request"), ("cancelled", "pull_request_review")):
            with self.subTest(conclusion=conclusion, event=event):
                pages = [{"workflow_runs": [run(4, "pull_request", "failure", "10"),
                                           run(3, "workflow_dispatch", "cancelled", "01"),
                                           run(2, event, conclusion, "05"),
                                           run(1, "pull_request_review", "success", "00")]}]
                threads = [self.resolved_escalation()]
                self.assertEqual(self.run_reopen([], threads, gates_pages=pages)[0],
                                 [["run", "rerun", "2", "--repo", "octo/repo"]])
                # A failed rerun is deferred, not replaced with a dispatch.
                calls, out = self.run_reopen([], threads, gates_pages=pages, fail="rerun")
                self.assertEqual(calls, [])
                self.assertIn("::warning::PR #14: couldn't rerun SDD gates", out)

    def test_a_stopped_continuation_dispatches_gates_when_only_ineligible_completed_runs_exist(self):
        pages = [{"workflow_runs": [
            {"event": "workflow_dispatch", "status": "completed", "conclusion": "failure", "id": 1},
            {"event": "pull_request", "status": "completed", "conclusion": "success", "id": 2},
            {"event": "pull_request", "status": "completed", "conclusion": "failure", "id": 3,
             "pull_requests": [{"number": 15}]},
        ]}]
        with patch.object(triage_sweep, "gh_pages", return_value=pages), \
                patch.object(triage_sweep, "gh_text", return_value=self.HEAD), \
                patch.object(triage_sweep, "run_gh") as write, redirect_stdout(StringIO()):
            triage_sweep.refresh_gates("octo/repo", self.pr(), False)
        write.assert_called_once_with(["workflow", "run", "sdd-gates.yml", "--repo", "octo/repo", "--ref", "feature/x",
                                       "-f", "pr=14"], False)

    def test_sweep_requires_a_confirmed_live_head_and_a_successful_run_listing(self):
        threads = [self.resolved_escalation()]
        for pages in ([{"workflow_runs": []}], [{"workflow_runs": [
            {"event": "pull_request", "status": "completed", "conclusion": "cancelled", "id": 1,
             "run_started_at": "2026-12-05T20:00:00Z"},
        ]}]):
            for head, failed_read in (("def456", None), ("", None), ("abc123", "head"), ("abc123", "runs")):
                with self.subTest(pages=pages, head=head, failed_read=failed_read):
                    calls, out = self.run_reopen([], threads, gates_pages=pages, live_head=head,
                                                 failed_read=failed_read)
                    self.assertEqual(calls, [])
                    self.assertIn("PR #14: skip:", out)
        for pages in ([], [{}]):
            with self.subTest(pages=pages):
                calls, out = self.run_reopen([], threads, gates_pages=pages)
                self.assertEqual(calls, [])
                self.assertIn("::warning::PR #14:", out)

    def test_a_decision_before_the_escalation_counts_only_when_the_escalation_says_it_used_none(self):
        early = self.reply("2026-12-05T21:47:00Z", "triage: apply")
        decides = lambda login: login == "maintainer"
        at = "2026-12-05T21:50:00Z"
        for escalation, waiting in ((self.linked(at, None, "🙋 **Escalated:** needs a person."), False),
                                    (self.linked(at, early, "🙋 **Escalated:** needs a person."), True),
                                    # A legacy escalation doesn't say whether the round read the decision (FR-008).
                                    (self.escalation(), True)):
            with self.subTest(waiting=waiting):
                thread = dict(self.thread("copilot-pull-request-reviewer", True, early, escalation), id="T5",
                              resolvedBy={"login": "github-actions"})
                self.assertEqual(triage_sweep.undecided_resolutions([thread], decides), [thread] if waiting else [])
                self.assertEqual(triage_sweep.review_thread_counts([dict(thread, isResolved=False)], decides),
                                 (1, ["T5"] if waiting else []))

    def test_gates_count_flags_escalations_resolved_without_a_decision(self):
        decides = lambda login: login == "maintainer"
        undecided = self.resolved_escalation()
        reject = self.reply("2026-12-05T22:00:00Z", "triage: reject No.")
        decided = dict(self.resolved_escalation(reject), id="T2")
        open_escalation = dict(self.thread("copilot-pull-request-reviewer", False, self.escalation()), id="T3")
        # T2 waits on triage's linked reply (FR-011), T4 has it.
        rejected = dict(self.resolved_escalation(reject, self.linked("2026-12-05T22:05:00Z", reject, "Not applied: no.")),
                        id="T4")
        self.assertEqual(triage_sweep.review_thread_counts([undecided, decided, open_escalation, rejected], decides),
                         (3, ["T1", "T3"]))

    def test_counts_escalations_that_wait_on_a_person(self):
        decides = lambda login: login == "maintainer"
        later, answer = "2026-12-05T22:00:00Z", "2026-12-05T22:05:00Z"

        def open_thread(tid, *replies):
            return dict(self.thread("copilot-pull-request-reviewer", False, *replies), id=tid)

        threads = [
            open_thread("A", self.escalation()),
            # A plain reply used to hide the escalation from SDD gates (#89).
            open_thread("B", self.escalation(), self.reply(later, "Looks fine to me")),
            open_thread("C", self.escalation(), self.reply(later, "triage: explain why", rid=77),
                        self.triaged(answer, f"💬 **Explained** ([question]({self.PR_URL}#discussion_r77)): because.")),
            open_thread("D", self.escalation(), self.reply(later, "triage: apply", "a-reader")),
            # Waiting on triage, not on a person: a decision since the escalation.
            open_thread("E", self.escalation(), self.reply(later, "triage: apply")),
            open_thread("F", self.escalation(), self.reply(later, "triage: apply"),
                        self.reply(answer, "triage: explain the cost")),
            open_thread("G", self.triaged(later, "Applied.")),
            open_thread("H"),
            dict(self.resolved_escalation(), id="I"),
        ]
        # I: resolved without a decision, so it's flagged: unresolved and escalated.
        self.assertEqual(triage_sweep.review_thread_counts(threads, decides), (9, ["A", "B", "C", "D", "F", "I"]))

    def test_reopened_escalation_waits_for_a_decision_after_a_new_question(self):
        decides = lambda login: login == "maintainer"
        apply = self.reply("2026-12-05T22:00:00Z", "triage: apply")
        applied = self.linked("2026-12-05T22:01:00Z", apply)
        question = self.reply("2026-12-05T22:02:00Z", "triage: explain why", rid=77)
        answer = self.triaged("2026-12-05T22:03:00Z",
                              f"💬 **Explained** ([question]({self.PR_URL}#discussion_r77)): Details.")
        decision = self.reply("2026-12-05T22:04:00Z", "triage: reject superseded")
        reader_question = self.reply(question["createdAt"], "triage: explain why", "a-reader")

        for label, replies, waiting in (
            ("no new question", (), False),
            ("question from a non-writer", (reader_question,), False),
            ("new question", (question,), True),
            ("answered question", (question, answer), True),
            ("newer decision", (question, answer, decision), False),
        ):
            with self.subTest(label=label):
                thread = self.resolved_escalation(apply, applied, *replies)
                self.assertEqual(triage_sweep.undecided_resolutions([thread], decides), [thread] if waiting else [])
                self.assertEqual(triage_sweep.review_thread_counts([dict(thread, isResolved=False)], decides),
                                 (1, [thread["id"]] if waiting else []))

        # An older reply that links no decision proves nothing (FR-008).
        legacy = self.resolved_escalation(apply, self.triaged("2026-12-05T22:01:00Z", "Applied in fix(ci): handled."))
        self.assertEqual(triage_sweep.undecided_resolutions([legacy], decides), [legacy])
        never_escalated = dict(self.thread("copilot-pull-request-reviewer", False, applied, question), id="T2")
        self.assertEqual(triage_sweep.review_thread_counts([never_escalated], decides), (1, []))

    def test_gates_count_mode_writes_its_outputs(self):
        threads = [dict(self.thread("copilot-pull-request-reviewer", False, self.escalation()), id="T9"),
                   dict(self.thread(), id="T8")]
        calls, out = self.run_reopen(["--count-review-threads"], threads, live_head="a" * 40)
        self.assertEqual(calls, [])
        self.assertIn("unresolved=2\nescalated=1\nescalated_ids=T9\nescalated_resolved=0\n", out)
        threads[0]["isResolved"] = True
        self.assertIn("escalated_ids=T9\nescalated_resolved=1\n",
                      self.run_reopen(["--count-review-threads"], threads, live_head="a" * 40)[1])

    def test_writer_requires_a_single_canonical_pr_before_any_lookup(self):
        for value in ("", "#", " ", "0", "00", "-1", "1e2", "012", "#14", "14 ", "14,15", "14\n15", "１４"):
            with self.subTest(value=value), patch.dict(os.environ, {"GITHUB_REPOSITORY": "octo/repo", "PR": value},
                                                       clear=True), redirect_stdout(StringIO()) as out, \
                    patch.object(sys, "argv", ["triage_sweep.py"]), \
                    patch.object(triage_sweep, "gh_text", side_effect=AssertionError("unexpected discovery")):
                self.assertEqual(triage_sweep.main(), 1)
                self.assertIn("::error::", out.getvalue())

    def test_sweep_fails_without_a_dispatch_when_the_history_is_incomplete(self):
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "octo/repo", "PR": "14"}, clear=True), \
                patch.object(sys, "argv", ["sweep"]), patch.object(triage_sweep, "fetch_pr", return_value=self.pr()), \
                patch.object(triage_sweep, "verified_review_history",
                             side_effect=triage_sweep.HistoryIncomplete("PR head changed")), \
                patch.object(triage_sweep, "run_gh") as run, redirect_stdout(StringIO()) as out:
            self.assertEqual(triage_sweep.main(), 1)
            run.assert_not_called()
            self.assertIn("PR #14: Review history incomplete", out.getvalue())

    def test_event_without_untriaged_threads_never_loads_triage_runs_or_dispatches(self):
        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14"}
        responses = {
            ("api", "repos/octo/repo/pulls/14"): json.dumps(self.pr()),
            ("api", "--paginate", "--slurp", "repos/octo/repo/issues/14/timeline?per_page=100"):
                json.dumps([self.timeline()]),
            ("api", "repos/octo/repo/pulls/14", "--jq", ".head.sha"): self.HEAD,
            ("api", "--paginate", "--slurp", "repos/octo/repo/actions/workflows/sdd-gates.yml/runs"
             f"?head_sha={self.HEAD}&per_page=100"): json.dumps([{"workflow_runs": []}]),
        }
        with patch.object(triage_sweep.os, "environ", env), redirect_stdout(StringIO()) as out, \
                patch.object(triage_sweep, "fetch_triage_runs", side_effect=AssertionError("unexpected run lookup")), \
                patch.object(triage_sweep, "run_gh", side_effect=AssertionError("unexpected write")), \
                patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: responses[tuple(args)]) as gh, \
                patch.object(triage_sweep, "fetch_threads", return_value=[self.thread("a-person")]) as threads:
            self.assertEqual(triage_sweep.main(), 0)
        self.assertEqual([tuple(call.args[0]) for call in gh.call_args_list], list(responses))
        threads.assert_called_once_with("octo/repo", 14, head=self.HEAD)
        self.assertIn("PR #14: skip: no Copilot thread waits for triage", out.getvalue())

    def test_waits_for_the_requested_copilot_review(self):
        requested = {"event": "review_requested", "created_at": "2026-12-05T21:40:00Z",
                     "actor": {"login": "requester", "type": "User"}, "requested_reviewer": self.COPILOT}
        person = dict(requested, created_at="2026-12-05T21:45:00Z", requested_reviewer={"login": "a-person"})
        landed = {"event": "reviewed", "submitted_at": "2026-12-05T21:42:00Z", "user": self.COPILOT}
        self.assertTrue(triage_sweep.review_landed(self.timeline()))
        self.assertFalse(triage_sweep.review_landed(self.timeline(requested, person)), "an earlier review doesn't count")
        self.assertFalse(triage_sweep.review_landed(self.timeline()[1:]), "no request seen yet")
        self.assertTrue(triage_sweep.review_landed(self.timeline(requested, person, landed)), "only Copilot's request counts")
        polls = iter([self.timeline(requested), self.timeline(requested), self.timeline(requested, landed)])
        with patch.object(triage_sweep.time, "monotonic", return_value=0), \
                patch.object(triage_sweep.time, "sleep") as sleep:
            self.assertTrue(triage_sweep.wait_for_review(lambda remaining: next(polls), sleep))
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [20, 20])

    def test_wait_counts_only_a_review_after_the_run_was_created(self):
        # A stale first poll shows only the previous request (21:27) and its review (21:29:06).
        new_request = {"event": "review_requested", "created_at": "2026-12-05T21:50:02Z",
                       "requested_reviewer": self.COPILOT}
        new_review = {"event": "reviewed", "submitted_at": "2026-12-05T21:53:00Z", "user": self.COPILOT}
        created = "2026-12-05T21:50:05Z"
        self.assertTrue(triage_sweep.review_landed(self.timeline()))
        self.assertFalse(triage_sweep.review_landed(self.timeline(), created))
        self.assertFalse(triage_sweep.review_landed(self.timeline(new_request), created))
        self.assertTrue(triage_sweep.review_landed(self.timeline(new_request, new_review), created))
        # Close together: a request at 21:49:40 reviewed at 21:49:55, before this run, doesn't count.
        close = [{"event": "review_requested", "created_at": "2026-12-05T21:49:40Z", "requested_reviewer": self.COPILOT},
                 {"event": "reviewed", "submitted_at": "2026-12-05T21:49:55Z", "user": self.COPILOT}]
        self.assertFalse(triage_sweep.review_landed(self.timeline(*close), created))
        # Run created long after its request: the review still lands after the run.
        self.assertTrue(triage_sweep.review_landed(self.timeline(new_request, new_review), "2026-12-05T21:51:30Z"))
        polls = iter([self.timeline(), self.timeline(new_request), self.timeline(new_request, new_review)])
        with patch.object(triage_sweep.time, "monotonic", return_value=0), \
                patch.object(triage_sweep.time, "sleep") as sleep:
            self.assertTrue(triage_sweep.wait_for_review(lambda remaining: next(polls), sleep, not_before=created))
        self.assertEqual(sleep.call_count, 2)
        with patch.object(triage_sweep, "gh_text", return_value=f"{created}\n") as gh:
            self.assertEqual(triage_sweep.run_created("octo/repo", "99"), created)
        gh.assert_called_once_with(["api", "repos/octo/repo/actions/runs/99", "--jq", ".created_at"], timeout=None)
        self.assertEqual(triage_sweep.run_created("octo/repo", ""), "")

    def test_wait_deadline_includes_timeline_reads_and_caps_the_last_sleep(self):
        now = 100
        budgets, sleeps = [], []

        def load(remaining):
            nonlocal now
            budgets.append(remaining)
            now += 6
            return []

        def sleep(seconds):
            nonlocal now
            sleeps.append(seconds)
            now += seconds

        with patch.object(triage_sweep.time, "monotonic", side_effect=lambda: now):
            self.assertFalse(triage_sweep.wait_for_review(load, sleep, timeout=55, interval=20))
        self.assertEqual(budgets, [55, 35, 15])
        self.assertEqual(sleeps, [14, 14, 9])
        self.assertEqual(now, 155)

    def test_review_wait_stops_for_a_closed_or_draft_pr_without_using_the_publication_lock(self):
        for pr in (self.pr(state="closed"), self.pr(draft=True)):
            with self.subTest(pr=pr):
                result = triage_sweep.wait_for_review(lambda remaining: [], self.fail, load_pr=lambda remaining: pr)
                self.assertIsNone(result)

    def test_review_wait_rechecks_eligibility_after_a_transition_not_every_poll(self):
        clock = [0]
        reads = []

        def live(remaining):
            reads.append(remaining)
            return self.pr(draft=clock[0] >= 40)

        with patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]):
            result = triage_sweep.wait_for_review(
                lambda remaining: [] if clock[0] < 40 else [{"event": "converted_to_draft"}],
                lambda s: clock.__setitem__(0, clock[0] + s), timeout=60, load_pr=live)
        self.assertIsNone(result)
        self.assertEqual(reads, [60, 20])

    def test_the_wait_charges_all_reads_to_its_deadline(self):
        clock = [0]
        calls = []

        def read(args, *, timeout):
            calls.append((args, timeout))
            clock[0] += 2
            return {"repos/octo/repo/actions/runs/99": "2026-12-05T21:28:00Z",
                    "repos/octo/repo/issues/14/timeline?per_page=100": json.dumps([self.timeline()]),
                    "repos/octo/repo/pulls/14": json.dumps(self.pr())}[
                        next(arg for arg in args if arg.startswith("repos/"))]

        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "GITHUB_RUN_ID": "99",
               "WAIT_SECONDS": "900"}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--wait-review"]), \
                patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(triage_sweep.time, "sleep", side_effect=AssertionError("unnecessary sleep")), \
                patch.object(triage_sweep, "gh_text", side_effect=read), redirect_stdout(StringIO()) as out:
            self.assertEqual(triage_sweep.main(), 0)
            self.assertIn("landed=true", out.getvalue())
            self.assertEqual([timeout for _, timeout in calls], [600, 598])

    def test_wait_review_reports_whether_the_review_landed_and_writes_nothing(self):
        budgets = []

        def run(args, *, timeout, **kwargs):
            self.assertEqual(args, ["gh", "api", "--paginate", "--slurp", "repos/octo/repo/issues/14/timeline?per_page=100"])
            budgets.append(timeout)
            if len(budgets) == 1:
                return subprocess.CompletedProcess(args, 0, stdout=json.dumps([self.timeline()]))
            raise subprocess.TimeoutExpired(args, timeout)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp, "out")
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "GITHUB_OUTPUT": str(output), "WAIT_SECONDS": "40"}
            with patch.object(triage_sweep.os, "environ", env), redirect_stdout(StringIO()) as out, \
                    patch.object(sys, "argv", ["triage_sweep.py", "--wait-review"]), \
                    patch.object(triage_sweep.time, "monotonic", return_value=100), \
                    patch.object(triage_sweep.time, "sleep", side_effect=AssertionError("unexpected sleep")), \
                    patch.object(triage_sweep, "run_gh", side_effect=AssertionError("unexpected write")), \
                    patch.object(triage_sweep.subprocess, "run", side_effect=run):
                self.assertEqual(triage_sweep.main(), 0)
                self.assertEqual(triage_sweep.main(), 0)
            self.assertEqual(output.read_text(encoding="utf-8"), "landed=true\nlanded=false\n")
            self.assertEqual(budgets, [40, 40])
            self.assertIn("didn't land within 40 seconds", out.getvalue())
            env.pop("PR")
            with patch.object(triage_sweep.os, "environ", env), redirect_stdout(StringIO()), \
                    patch.object(sys, "argv", ["triage_sweep.py", "--wait-review"]):
                self.assertEqual(triage_sweep.main(), 1)


COPILOT = {"login": "copilot-pull-request-reviewer[bot]", "type": "Bot"}
ERROR_BODY = "Copilot encountered an error and was unable to review this pull request. You can try again."


def copilot_review(at, state="commented", body="", user=COPILOT):
    return {"event": "reviewed", "id": at, "submitted_at": f"2026-12-20T{at}Z", "state": state, "body": body,
            "user": user}


def gates_run(number, started, conclusion="failure", **changes):
    return {"id": number, "status": "completed", "event": "pull_request", "conclusion": conclusion,
            "head_sha": decisions.HEAD, "created_at": f"2026-12-20T{started}Z",
            "run_started_at": f"2026-12-20T{started}Z", **changes}


class GatesRefreshTest(unittest.TestCase):
    """A Copilot review starts no gates run, so the sweep reruns the one its result made stale."""
    PR = {**decisions.PR, "user": {"login": "owner", "type": "User"}}

    def sweep(self, timeline, runs, live=decisions.HEAD, latest=(), draft=False):
        """One sweep against a fake GitHub that only serves reads; returns its writes. `latest` holds runs that
        moved on while the list still shows their earlier attempt."""
        writes = []
        latest = {run["id"]: run for run in (*runs, *latest)}

        def text(args, **kwargs):
            if args[2:] == ["--jq", ".head.sha"]:
                return live
            self.assertRegex(args[1], rf"^repos/{decisions.REPO}/actions/runs/\d+$")
            return json.dumps(latest[int(args[1].rpartition("/")[2])])

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": decisions.REPO, "PR": "14"}), \
                patch.object(sys, "argv", ["triage_sweep.py"]), redirect_stdout(StringIO()), \
                patch.object(triage_sweep, "fetch_pr", return_value=dict(self.PR, draft=draft)), \
                patch.object(triage_sweep, "fetch_timeline", return_value=timeline), \
                patch.object(triage_sweep, "gh_pages", return_value=[{"workflow_runs": runs}]), \
                patch.object(triage_sweep, "gh_text", side_effect=text), \
                patch.object(triage_sweep, "fetch_threads", return_value=[]), \
                patch.object(triage_sweep, "_review_head", return_value=decisions.HEAD), \
                patch.object(triage_sweep, "fetch_triage_runs", return_value=[]), \
                patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(triage_sweep, "dispatch_command", side_effect=AssertionError("no triage is due")), \
                patch.object(triage_sweep, "run_gh", side_effect=lambda args, dry_run: writes.append(args)):
            self.assertEqual(triage_sweep.main(), 0)
        return writes

    def test_a_review_without_findings_refreshes_each_blocking_gates_run_once(self):
        def gates(number, created, conclusion="failure", **changes):
            return {"id": number, "status": "completed", "event": "pull_request", "conclusion": conclusion,
                    "created_at": f"2026-12-20T{created}Z", "run_started_at": f"2026-12-20T{created}Z", **changes}

        def review(at):
            return {"event": "reviewed", "id": at, "submitted_at": f"2026-12-20T{at}Z", "state": "commented",
                    "user": {"login": "copilot-pull-request-reviewer[bot]", "type": "Bot"}}

        def sweep(runs, timeline, now, result="success", live=decisions.HEAD, **changes):
            """The runs one sweep reran; each gets `result` and a newer start, like a second attempt."""
            started = []

            def run_gh(args, dry_run):
                self.assertEqual(args[:2], ["run", "rerun"], "nothing is dispatched")
                run, = [run for run in runs if str(run["id"]) == args[2]]
                run.update(run_started_at=f"2026-12-20T{now}Z", conclusion=result)
                started.append(run["id"])

            def gh_text(args):
                if args[-1].startswith(f"repos/{decisions.REPO}/actions/runs/"):
                    return json.dumps(next(run for run in runs if args[-1].endswith(f"/{run['id']}")))
                return live

            pr = {**self.PR, **changes}
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": decisions.REPO, "PR": "14"}), \
                    patch.object(sys, "argv", ["triage_sweep.py"]), redirect_stdout(None), \
                    patch.object(triage_sweep, "fetch_pr", return_value=pr), \
                    patch.object(triage_sweep, "fetch_timeline", return_value=timeline), \
                    patch.object(triage_sweep, "fetch_threads", return_value=[]), \
                    patch.object(triage_sweep, "fetch_triage_runs", return_value=[]), \
                    patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=[]), \
                    patch.object(triage_sweep, "gh_pages", return_value=[{"workflow_runs": runs}]), \
                    patch.object(triage_sweep, "_review_head", return_value=decisions.HEAD), \
                    patch.object(triage_sweep, "gh_text", side_effect=gh_text), \
                    patch.object(triage_sweep, "run_gh", side_effect=run_gh):
                self.assertEqual(triage_sweep.main(), 0)
            return started

        first = [review("10:00:00")]
        runs = [gates(3, "09:03:00"), gates(1, "09:01:00"), gates(2, "09:02:00", "cancelled"),
                gates(4, "09:04:00", "success"), gates(5, "09:00:00", event="workflow_dispatch")]
        self.assertEqual(sweep(runs, [], "10:01:00"), [], "no review yet")
        swept = [sweep(runs, first, f"10:0{minute}:00", result)
                 for minute, result in enumerate(("success", "failure", "cancelled", "success"), 1)]
        self.assertEqual(swept, [[1], [2], [3], []], "oldest first, and a repeated failure waits for a new review")
        newer = [*first, review("11:00:00")]
        self.assertEqual([sweep(runs, newer, f"11:0{minute}:00") for minute in (1, 2, 3)], [[2], [3], []])

        failed = gates(1, "09:01:00")
        for label, others, changes in (
            ("draft", [], {"draft": True}),
            ("gates still run", [gates(2, "10:00:01", None, status="in_progress")], {}),
            ("moved head", [], {"live": "b" * 40}),
        ):
            with self.subTest(label=label):
                self.assertEqual(sweep([dict(failed), *others], first, "10:01:00", **changes), [])
        for label, runs in (("held", [gates(1, "09:01:00", "action_required")]),
                            ("passed", [gates(1, "09:01:00", "success")]), ("none", [])):
            with self.subTest(label=label):
                self.assertEqual(sweep(runs, first, "10:01:00"), [])

    def test_a_removed_copilot_request_is_not_pending_until_requested_again(self):
        def change(kind, at, reviewer=COPILOT):
            return {"event": kind, "created_at": f"2026-12-20T{at}Z", "requested_reviewer": reviewer,
                    "actor": {"login": "owner", "type": "User"}}

        def request(at, reviewer=COPILOT):
            return change("review_requested", at, reviewer)

        def removed(at, reviewer=COPILOT):
            return change("review_request_removed", at, reviewer)

        person = {"login": "owner", "type": "User"}
        for label, timeline, pending in (
            ("requested", [request("10:00:00")], "10:00:00"),
            ("removed", [request("10:00:00"), removed("10:01:00")], ""),
            ("removed in the same second", [request("10:00:00"), removed("10:00:00")], ""),
            ("requested again", [request("10:00:00"), removed("10:01:00"), request("10:02:00")], "10:02:00"),
            ("requested again in the same second", [request("10:00:00"), removed("10:01:00"), request("10:01:00")],
             "10:01:00"),
            ("a person's request removed", [request("10:00:00"), removed("10:01:00", person)], "10:00:00"),
            ("reviewed after the new request",
             [request("10:00:00"), removed("10:01:00"), request("10:02:00"), copilot_review("10:03:00")], ""),
        ):
            with self.subTest(label=label):
                self.assertEqual(triage_sweep.review_pending(timeline), pending and f"2026-12-20T{pending}Z")

    def test_only_a_completed_copilot_review_refreshes_gates(self):
        rerun = [["run", "rerun", "1", "--repo", decisions.REPO]]
        clean = copilot_review("10:00:00")
        for label, timeline, expected in (
            ("clean", [clean], rerun),
            ("approved", [copilot_review("10:00:00", "approved")], rerun),
            ("uppercase", [copilot_review("10:00:00", "COMMENTED")], rerun),
            ("error only", [copilot_review("10:00:00", body=ERROR_BODY)], []),
            ("error after a heading", [copilot_review("10:00:00", body=f"## Review\n\n> {ERROR_BODY}")], []),
            ("dismissed", [copilot_review("10:00:00", "dismissed")], []),
            ("changes requested", [copilot_review("10:00:00", "changes_requested")], rerun),
            ("a person's review", [copilot_review("10:00:00", user={"login": "owner", "type": "User"})], []),
            ("an error doesn't erase an earlier review", [clean, copilot_review("10:30:00", body=ERROR_BODY)], rerun),
        ):
            with self.subTest(label=label):
                runs = [gates_run(1, "09:01:00")]
                self.assertEqual(self.sweep(timeline, runs), expected)
        later = [gates_run(1, "10:10:00")]
        self.assertEqual(self.sweep([clean, copilot_review("10:30:00", body=ERROR_BODY)], later), [],
                         "only the completed review's time selects runs")

    def test_overlapping_wake_ups_rerun_a_gates_run_once_per_review(self):
        failed = gates_run(7, "09:01:00")
        review = [copilot_review("10:00:00")]
        rerun = [["run", "rerun", "7", "--repo", decisions.REPO]]
        going = dict(failed, status="in_progress", conclusion=None, run_started_at="2026-12-20T10:01:00Z")
        failed_again = dict(failed, run_started_at="2026-12-20T10:01:00Z")
        self.assertEqual(self.sweep(review, [failed]), rerun, "the first wake-up")
        for label, listed, latest in (("visible attempt", going, ()), ("visible failure", failed_again, ()),
                                      ("stale list, attempt going", failed, [going]),
                                      ("stale list, attempt failed again", failed, [failed_again])):
            with self.subTest(label):
                self.assertEqual(self.sweep(review, [listed], latest=latest), [])
        later = [*review, copilot_review("10:30:00")]
        self.assertEqual(self.sweep(later, [failed_again]), rerun, "a later review")

    def test_an_outstanding_change_request_reruns_the_newest_stale_run_once(self):
        changes = copilot_review("10:00:00", "changes_requested")
        clean = copilot_review("09:30:00")
        copilot = {"event": "pull_request_review", "actor": COPILOT}
        def gates(number, created, conclusion="success", **changes_):
            return gates_run(number, created, conclusion=conclusion, **changes_)

        stale = [gates(2, "09:40:00"), gates(1, "09:00:00"), gates(3, "09:20:00", "failure")]
        after = {"run_started_at": "2026-12-20T10:05:00Z"}
        for label, timeline, runs, expected in (
            ("passed", [clean, changes], stale, 2),
            ("failed", [clean, changes], [gates(1, "09:00:00"), gates(2, "09:40:00", "failure")], 2),
            ("cancelled", [clean, changes], [gates(1, "09:00:00"), gates(2, "09:40:00", "cancelled")], 2),
            ("no completed review", [changes], stale, 2),
            ("rerun already", [clean, changes], [gates(2, "09:40:00", "failure", **after), *stale[1:]], None),
            ("a later comment", [clean, changes, copilot_review("10:30:00")],
             [gates(2, "09:40:00", "failure", **after), *stale[1:]], None),
            ("a later error", [clean, changes, copilot_review("10:30:00", body=ERROR_BODY)],
             [gates(2, "09:40:00", "failure", **after), *stale[1:]], None),
            ("a newer run", [clean, changes], [*stale, gates(4, "10:01:00", "failure")], None),
            ("an active run", [clean, changes], [*stale, gates(4, "10:01:00", None, status="queued")], None),
            ("Copilot's failed review run is newer", [clean, changes],
             [*stale, gates(4, "10:00:03", "failure", **copilot)], 2),
            ("Copilot's held review run is newer", [clean, changes],
             [*stale, gates(4, "10:00:03", "action_required", **copilot)], 2),
            ("a run of Copilot's push is newer", [clean, changes],
             [*stale, gates(4, "10:00:03", "failure", actor=COPILOT)], None),
            ("only a dispatched run", [clean, changes], [gates(4, "09:50:00", event="workflow_dispatch")], None),
            ("superseded by an approval", [clean, changes, copilot_review("10:30:00", "approved")],
             [gates(2, "09:40:00")], None),
        ):
            with self.subTest(label):
                self.assertEqual(self.sweep(timeline, runs),
                                 [["run", "rerun", str(expected), "--repo", decisions.REPO]] if expected else [])
        with self.subTest("moved head"):
            self.assertEqual(self.sweep([changes], stale, live="e" * 40), [])
        with self.subTest("stale list"):
            self.assertEqual(self.sweep([changes], stale,
                                        latest=[gates(2, "09:40:00", "failure", **after)]), [])
        with self.subTest("draft"):
            self.assertEqual(self.sweep([changes], stale, draft=True), [])

    def test_a_dismissal_that_changes_the_decision_refreshes_gates_once(self):
        def dismissal(at, review, was):
            return {"event": "review_dismissed", "created_at": f"2026-12-20T{at}Z",
                    "actor": {"login": "owner", "type": "User"},
                    "dismissed_review": {"review_id": review["id"], "state": was}}

        dismissed = copilot_review("10:00:00", "dismissed")
        person = copilot_review("10:00:00", "dismissed", user={"login": "owner", "type": "User"})
        changes, approval = copilot_review("10:00:00", "changes_requested"), copilot_review("10:30:00", "dismissed")
        def gates(started, conclusion):
            return [gates_run(1, "09:01:00", conclusion=conclusion,
                              run_started_at=f"2026-12-20T{started}Z")]

        for label, timeline, runs, expected in (
            ("change request dismissed", [dismissed, dismissal("11:00:00", dismissed, "changes_requested")],
             gates("10:05:00", "failure"), True),
            ("rerun already", [dismissed, dismissal("11:00:00", dismissed, "changes_requested")],
             gates("11:05:00", "failure"), False),
            ("passed since", [dismissed, dismissal("11:00:00", dismissed, "changes_requested")],
             gates("10:05:00", "success"), False),
            ("a comment dismissed", [dismissed, dismissal("11:00:00", dismissed, "commented")],
             gates("10:05:00", "failure"), False),
            ("a person's change request dismissed", [person, dismissal("11:00:00", person, "changes_requested")],
             gates("10:05:00", "failure"), False),
            ("the superseding approval dismissed", [changes, approval, dismissal("11:00:00", approval, "approved")],
             gates("10:35:00", "success"), True),
            ("rerun after that", [changes, approval, dismissal("11:00:00", approval, "approved")],
             gates("11:05:00", "failure"), False),
        ):
            with self.subTest(label):
                self.assertEqual(self.sweep(timeline, runs),
                                 [["run", "rerun", "1", "--repo", decisions.REPO]] if expected else [])


class AgentModelTest(unittest.TestCase):
    """The cloud agent's model and effort: each intake assigns its custom agent with the profile's model."""

    @staticmethod
    def profile_model(agent):
        profile = (ROOT / f".github/agents/{agent}.agent.md").read_text(encoding="utf-8")
        return re.search(r"\A---\n(?:.*\n)*?model:\s*(\S+)\n", profile).group(1)

    @staticmethod
    def models_table_cell(row):
        """The Model cell of a row in the "Models per agent" table of docs/setup.md."""
        docs = (ROOT / "docs/setup.md").read_text(encoding="utf-8")
        section = docs.split("\n## Models per agent\n", 1)[1].split("\n## ", 1)[0]
        cells = [line.split(" | ") for line in section.splitlines() if line.startswith(f"| {row} | ")]
        assert len(cells) == 1, f"one row {row!r} in Models per agent"
        return cells[0][2]

    def test_one_developer_model_named_everywhere(self):
        # Contract C1 and C4 (specs/143-astra-dev-opus-reviews/contracts/model-settings.md); NotifyTest checks
        # that notify.py's messages name the same model.
        model = self.profile_model("sdd-developer")
        self.assertEqual(self.profile_model("idea-assessor"), model)
        for row in ("`sdd-developer`", "`idea-assessor`"):
            with self.subTest(row=row):
                self.assertTrue(self.models_table_cell(row).startswith(f"`{model}`, "))

    def test_intakes_assign_the_profile_model_at_high_effort(self):
        for agent, intake in (("sdd-developer", "sdd-intake"), ("idea-assessor", "assess-intake")):
            with self.subTest(agent=agent):
                model = self.profile_model(agent)
                source = (ROOT / f".github/workflows/{intake}.md").read_text(encoding="utf-8")
                block = source.split("  assign-to-agent:\n", 1)[1].split("\n---\n", 1)[0]
                fields = dict(re.findall(r"^    ([\w-]+):\s*(\S.*)$", block, re.M))
                self.assertEqual((fields["custom-agent"], fields["model"], fields["reasoning-effort"]),
                                 (agent, model, "high"))
                lock = (ROOT / f".github/workflows/{intake}.lock.yml").read_text(encoding="utf-8")
                for key in ("GH_AW_SAFE_OUTPUTS_CONFIG", "GH_AW_SAFE_OUTPUTS_HANDLER_CONFIG"):
                    with self.subTest(config=key):
                        configs = re.findall(rf'^ +{key}: (".*")$', lock, re.M)
                        self.assertEqual(len(configs), 1)
                        # The lock stores a JSON object inside a quoted YAML scalar.
                        assignment = json.loads(json.loads(configs[0]))["assign_to_agent"]
                        self.assertEqual(
                            (assignment.get("custom-agent"), assignment.get("model"),
                             assignment.get("reasoning-effort")),
                            (agent, model, "high"),
                        )


class ModelDocsTest(unittest.TestCase):
    """Contract C4: the "Models per agent" table in docs/setup.md names each workflow's current model."""

    @staticmethod
    def engine_model(workflow):
        frontmatter = (ROOT / f".github/workflows/{workflow}.md").read_text(encoding="utf-8").split("\n---\n", 1)[0]
        return re.search(r"\nengine:\n  id: copilot\n(?:  .*\n)*?  model: (\S+)\n", frontmatter).group(1)

    def test_the_table_names_each_workflows_model_and_effort(self):
        triage = (ROOT / ".github/workflows/sdd-review-triage.md").read_text(encoding="utf-8")
        tiers = dict(re.findall(r'"(strong|cheap)": "([^"]+)"', triage.split("TIERS = ", 1)[1].split("\n", 1)[0]))
        self.assertEqual(self.engine_model("assess-intake"), self.engine_model("sdd-intake"))
        cell = AgentModelTest.models_table_cell
        for row, model in (("SDD spec-conformance review (`spec-reviewer`)", self.engine_model("sdd-spec-review")),
                           ("SDD intake, Assess intake", self.engine_model("sdd-intake")),
                           ("SDD daily dashboard", self.engine_model("sdd-dashboard"))):
            with self.subTest(row=row):
                self.assertTrue(cell(row).startswith(f"`{model}`"))
        triage_cell = cell("SDD review triage (`review-triager`)")
        self.assertIn(f"**strong** `{tiers['strong']}`", triage_cell)
        self.assertIn(f"**cheap** `{tiers['cheap']}`", triage_cell)

    def test_compiled_agent_and_threat_detection_use_the_engine_model(self):
        # gh-aw writes engine.model into the agent and detection jobs; an override in either would bypass the table.
        # Review triage routes per round and pins detection to the strong tier (TriageWorkflowTest).
        for workflow in ("sdd-spec-review", "sdd-intake", "assess-intake", "sdd-dashboard"):
            with self.subTest(workflow=workflow):
                lock = (ROOT / f".github/workflows/{workflow}.lock.yml").read_text(encoding="utf-8")
                jobs = dict(re.findall(r"(?ms)^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:\n|\Z)", lock.split("\njobs:\n", 1)[1]))
                for job in ("agent", "detection"):
                    self.assertEqual(re.findall(r"COPILOT_MODEL: (\S+)", jobs[job]), [self.engine_model(workflow)],
                                     job)


class SpecReviewGuardTest(unittest.TestCase):
    """The readiness fallback requests Copilot only if nothing else has (#271)."""

    STEP = "    - name: Keep the Copilot request only when it is the first\n"
    OTHER = [{"type": "submit_pull_request_review", "body": "$(id) `x` \u2705", "event": "COMMENT"},
             {"type": "add_labels", "labels": ["sdd:spec-conformant"]},
             {"type": "remove_labels", "labels": ["sdd:re-review"]}]
    REQUEST = {"type": "add_reviewer", "reviewers": ["copilot"]}

    def guard(self, items, *, requested=(), reviews=(), fail="", raw=None):
        """Run the workflow's own script; return the kept output, its log and the `gh` calls."""
        bash, jq = shutil.which("bash"), shutil.which("jq")
        if not bash or not jq:
            self.skipTest("bash or jq isn't installed")
        source = (ROOT / ".github/workflows/sdd-spec-review.md").read_text(encoding="utf-8")
        step = source.split(self.STEP, 1)[1].split("\n  create-pull-request-review-comment:", 1)[0]
        script = dedent(step.split("      run: |\n", 1)[1])
        self.assertNotIn("${{", script)
        fake = r'''#!/usr/bin/env bash
echo "$*" >> gh.log
case "$2 $3" in
  "repos/octo/repo/pulls/14 --jq") name=pull ;;
  "--paginate repos/octo/repo/pulls/14/reviews?per_page=100") name=reviews ;;
  *) echo "unexpected gh call: $*" >&2; exit 1 ;;
esac
jq -r "${!#}" "$name.json"
if [ "$FAIL" = "$name" ]; then echo "HTTP 502" >&2; exit 1; fi
'''
        output = raw if raw is not None else json.dumps({"items": items, "errors": []})
        users = [[{"user": {"login": login}, "state": state} for login, state in page] for page in reviews]
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (("gh", fake), ("step.sh", script), ("output.json", output),
                               ("pull.json", json.dumps({"requested_reviewers": [{"login": r} for r in requested]})),
                               ("reviews.json", "\n".join(map(json.dumps, users)))):
                Path(tmp, name).write_bytes(text.encode("utf-8"))
            env = dict(os.environ, PATH=os.pathsep.join([tmp, os.path.dirname(jq), os.environ.get("PATH", "")]),
                       GH_AW_AGENT_OUTPUT="output.json", RUNNER_TEMP=".", GITHUB_REPOSITORY="octo/repo", PR="14", FAIL=fail)
            result = subprocess.run([bash, "-c", "chmod +x gh && bash step.sh"], cwd=tmp, env=env, capture_output=True,
                                    text=True, encoding="utf-8", timeout=30, stdin=subprocess.DEVNULL)
            self.assertEqual(result.returncode, 0, result.stderr)
            log = Path(tmp, "gh.log")
            calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            return Path(tmp, "output.json").read_text(encoding="utf-8"), result.stdout, calls

    def test_the_request_stays_only_without_a_copilot_request_or_review(self):
        items = [self.OTHER[0], self.REQUEST, *self.OTHER[1:]]
        person = [("octocat", "APPROVED")]
        copilot = "copilot-pull-request-reviewer[bot]"
        cases = {
            "absent": ({}, True),
            "only people": (dict(requested=["octocat"], reviews=[person]), True),
            "another bot": (dict(requested=["copilot-swe-agent"], reviews=[[("github-actions[bot]", "COMMENTED")]]), True),
            "pending": (dict(requested=["octocat", "Copilot"]), False),
            "completed": (dict(reviews=[[(copilot, "COMMENTED")]]), False),
            "completed, second page": (dict(reviews=[person, [(copilot, "COMMENTED")]]), False),
            "failed or dismissed": (dict(reviews=[[(copilot, "DISMISSED")]]), False),
        }
        for name, (state, kept) in cases.items():
            with self.subTest(state=name):
                output, log, calls = self.guard(items, **state)
                self.assertEqual(json.loads(output), {"items": items if kept else self.OTHER, "errors": []})
                self.assertEqual("::notice::" in log, not kept)
                self.assertNotIn("::warning::", log)
                self.assertEqual(len(calls), 2)

    def test_every_copilot_login_counts(self):
        for login in triage_sweep.COPILOT_REVIEWERS:
            with self.subTest(login=login):
                self.assertEqual(json.loads(self.guard([self.REQUEST], requested=[login])[0])["items"], [])

    def test_a_failed_read_drops_the_request_with_a_warning(self):
        for fail in ("pull", "reviews"):
            with self.subTest(fail=fail):
                output, log, _ = self.guard([*self.OTHER, self.REQUEST], fail=fail)
                self.assertEqual(json.loads(output)["items"], self.OTHER)
                self.assertIn("::warning::", log)

    def test_without_a_request_nothing_is_read_or_changed(self):
        same = json.dumps({"items": self.OTHER}, indent=1)
        for raw in (same, '{"items": []}', "", "not JSON"):
            with self.subTest(raw=raw):
                self.assertEqual(self.guard(None, raw=raw, requested=["Copilot"]), (raw, "", []))

    def test_the_guard_runs_after_detection_and_before_the_writes_with_the_same_permissions(self):
        lock = (ROOT / ".github/workflows/sdd-spec-review.lock.yml").read_text(encoding="utf-8")
        job = lock.split("\n  safe_outputs:\n", 1)[1]
        self.assertIn("needs.detection.result == 'success'", job.split("runs-on:", 1)[0])
        permissions = job.split("    permissions:\n", 1)[1].split("    timeout-minutes:", 1)[0]
        self.assertEqual(re.findall(r"^ +([\w-]+: \w+)", permissions, re.M), ["issues: write", "pull-requests: write"])
        before, after = job.split("- name: Keep the Copilot request only when it is the first\n", 1)
        self.assertIn("id: setup-agent-output-env", before)
        self.assertNotIn("- name: Process Safe Outputs", before)
        step = after.split("- name: Process Safe Outputs", 1)[0]
        self.assertIn("GH_AW_AGENT_OUTPUT: ${{ steps.setup-agent-output-env.outputs.GH_AW_AGENT_OUTPUT }}", step)
        self.assertNotRegex(step, r"(?m)^        if:")


class SpecReviewThreadTest(unittest.TestCase):
    """A spec review that requests changes always leaves a review thread for SDD gates and triage (#175)."""

    PULL = "repos/octo/repo/pulls/14"
    URL = "https://github.com/octo/repo/pull/14"
    # Abridged from the review that passed SDD gates with two MAJOR findings (PerfectThymeTech/allegro#196).
    BODY = ("## Spec-conformance review: Image tags (#102)\n\n**Verdict:** {verdict}\n\n| FR-001 | a.py:1 | t.py:2 | \u2705 |\n\n"
            "### Findings\n\n1. **MAJOR**: A failed `$(read)` \"loses\" the digest (`a.py:119`).\n2. **MAJOR**: No deadline.\n\n"
            "### Next step\n\nAnswer escalated threads with `triage: apply` or `triage: reject <reason>`.\n\n"
            "<!-- gh-aw-agentic-workflow: SDD spec-conformance review, engine: copilot, id: {run}, workflow_id: "
            "sdd-spec-review, run: https://github.com/octo/repo/actions/runs/{run} -->\n")
    CHANGES = "\u274c Changes requested"

    def review(self, verdict=CHANGES, run=77, login="github-actions[bot]", rid=5, change=("", "")):
        body = self.BODY.format(verdict=verdict, run=run).replace(*change)
        return {"id": rid, "user": {"login": login}, "state": "COMMENTED", "body": body,
                "html_url": f"{self.URL}#pullrequestreview-{rid}"}

    def start_triage(self, *pages, inline=(), threads=(), fail=""):
        """Run every step of the start_triage job; return its exit code, the posted comments and the `gh` calls."""
        bash, jq = shutil.which("bash"), shutil.which("jq")
        if not bash or not jq:
            self.skipTest("bash or jq isn't installed")
        source = (ROOT / ".github/workflows/sdd-spec-review.md").read_text(encoding="utf-8")
        job = source.split("\n  start_triage:\n", 1)[1].split("\n---\n", 1)[0]
        scripts = [dedent(step.split("        run: |\n", 1)[1]) for step in job.split("\n      - name: ")[1:]]
        self.assertNotIn("${{", "".join(scripts))
        fake = r'''#!/usr/bin/env bash
echo "$*" >> gh.log
if [ -n "$FAIL" ] && [[ "$*" == *"$FAIL"* ]]; then echo "HTTP 502" >&2; exit 1; fi
filter=.
if [ "${*: -2:1}" = "--jq" ]; then filter="${!#}"; fi
case "$*" in
  "api --paginate repos/octo/repo/pulls/14/reviews?per_page=100"*) jq -c "$filter" reviews.json ;;
  "api repos/octo/repo/pulls/14/reviews/5/comments"*) jq -r "$filter" inline.json ;;
  "api graphql --paginate "*) jq -r "$filter" threads.json ;;
  "api --method POST repos/octo/repo/pulls/14/comments --input -"*) jq -c . >> posted.json ;;
  "pr view 14 --repo octo/repo --json "*) jq -r "$filter" pull.json ;;
  "workflow run sdd-review-triage.lock.yml "*) ;;
  *) echo "unexpected gh call: $*" >&2; exit 1 ;;
esac
'''
        pull = {"headRefOid": "a" * 40, "files": [{"path": "code/a file.py"}, {"path": "b.py"}]}
        nodes = [{"isResolved": resolved, "comments": {"nodes": [{"databaseId": n}]}} for n, resolved in threads]
        found = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": nodes}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            files = {"gh": fake, "threads.json": json.dumps(found), "reviews.json": "\n".join(map(json.dumps, pages)), "inline.json": json.dumps(list(inline)),
                     "pull.json": json.dumps(pull), "posted.json": "", "gh.log": "",
                     **{f"step{i}.sh": script for i, script in enumerate(scripts)}}
            for name, text in files.items():
                Path(tmp, name).write_bytes(text.encode("utf-8"))
            env = dict(os.environ, PATH=os.pathsep.join([tmp, os.path.dirname(jq), os.environ.get("PATH", "")]),
                       GITHUB_REPOSITORY="octo/repo", GITHUB_RUN_ID="77", PR="14", DEFAULT_BRANCH="main",
                       EVENT_ACTOR="owner", AW_CONTEXT="", FAIL=fail)
            result = subprocess.run([bash, "-c", "chmod +x gh && for step in step?.sh; do bash $step || exit; done"], cwd=tmp,
                                    env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
                                    stdin=subprocess.DEVNULL)
            read = lambda name: Path(tmp, name).read_text(encoding="utf-8").splitlines()
            return result, [json.loads(line) for line in read("posted.json")], read("gh.log")

    def test_changes_requested_without_inline_comments_block_until_a_decision_is_carried_out(self):
        result, posted, calls = self.start_triage([self.review("\u2705 Conforms", run=76, rid=4)], [self.review()])
        self.assertEqual(result.returncode, 0, result.stderr)
        t, owner = TriageSweepTest(), lambda login: login == "maintainer"
        threads = []
        for body in (c["body"] for c in posted):
            threads.append(t.thread("github-actions"))
            threads[-1]["comments"][0]["body"] = body
        self.assertEqual(triage_sweep.review_thread_counts(threads, owner), (1, []))
        self.assertTrue(sdd_gates.review_problems(False, 1, 0, False))
        self.assertTrue(t.waits_for_triage(threads[0]))
        self.assertIn("workflow run", calls[-1])  # triage starts after the thread exists

        self.assertEqual({k: v for k, v in posted[0].items() if k != "body"},
                         {"commit_id": "a" * 40, "path": "code/a file.py", "subject_type": "file"})
        body = posted[0]["body"]
        self.assertIn(f"{self.URL}#pullrequestreview-5", body)
        self.assertIn("\n\n1. **MAJOR**: A failed `$(read)` \"loses\" the digest (`a.py:119`).\n2. **MAJOR**: No deadline.",
                      body)
        self.assertNotIn("### Next step", body)
        self.assertNotIn("workflow_id:", body)

        for command, outcome in (("triage: apply", "Applied in fix: handled." + t.EVIDENCE),
                                 ("triage: reject out of scope", "Not applied: out of scope")):
            with self.subTest(command):
                root, *_ = threads[0]["comments"]
                decision = t.reply("2026-12-05T22:00:00Z", command)
                decided = dict(threads[0], comments=[root, decision])
                self.assertTrue(t.waits_for_triage(decided))
                receipt = t.linked("2026-12-05T22:10:00Z", decision, outcome)(root["databaseId"])
                done = dict(decided, comments=[root, decision, receipt], isResolved=True)
                self.assertEqual(triage_sweep.review_thread_counts([done], owner), (0, []))

    def test_no_thread_without_a_new_uncovered_request_for_changes(self):
        for name, reviews, inline in (
            ("conforms", [self.review("\u2705 Conforms")], ()),
            ("notes", [self.review("\u26a0\ufe0f Conforms with notes\n\nThe earlier verdict was Changes requested.")], ()),
            ("inline comments", [self.review()], [{"id": 9}]),
            ("an earlier run's review", [self.review(run=770)], ()),
            ("someone else's review", [self.review(login="octocat")], ()),
            ("no review", [], ()),
        ):
            with self.subTest(name):
                result, posted, calls = self.start_triage(reviews, inline=inline)
                self.assertEqual((result.returncode, posted), (0, []), result.stderr)
                self.assertIn("workflow run", calls[-1])

    def test_the_thread_leaves_out_findings_that_link_an_open_thread(self):
        first, second = "A failed `$(read)`", "No deadline"
        one = (second, f"[No deadline]({self.URL}#discussion_r902)")
        both = (self.BODY.split("1. ")[1].split("### Next")[0],
                f"**MAJOR**: Tracked in {self.URL}#discussion_r901.\n2. **MAJOR**: [No deadline]({self.URL}#discussion_r902).\n\n")
        prose = (self.BODY.split("### Findings\n\n")[1].split("### Next")[0], "The ledger is stale.\n\n")
        for name, change, threads, expected in (
            ("all open", both, [(901, False), (902, False)], None),
            ("one resolved", both, [(901, False), (902, True)], (False, True)),
            ("one linked", one, [(901, False), (902, False)], (True, False)),
            ("bare ID", (second, "No deadline, unlike r901"), [(901, False)], (True, True)),
            ("longer ID", (second, f"[No deadline]({self.URL}#discussion_r9010)"), [(901, False)], (True, True)),
            ("unrelated open thread", ("", ""), [(901, False)], (True, True)),
            ("no numbered findings", prose, [(901, False)], (False, False)),
        ):
            with self.subTest(name):
                result, posted, _ = self.start_triage([self.review(change=change)], threads=threads)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([(first in c["body"], second in c["body"]) for c in posted], [expected] if expected else [])

    def test_a_failed_call_fails_the_job(self):
        for fail in ("/reviews?", "/reviews/5/comments", "graphql", "headRefOid,files", "--method POST"):
            with self.subTest(fail):
                result, _, calls = self.start_triage([self.review()], fail=fail)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse([call for call in calls if call.startswith("workflow run")])


class TriageWorkflowTest(unittest.TestCase):
    """The deterministic steps inline in .github/workflows/sdd-review-triage.md."""

    WORKFLOW = (ROOT / ".github/workflows/sdd-review-triage.md").read_text(encoding="utf-8")
    FOOTER = "\n\n<!-- gh-aw-agentic-workflow: SDD review triage, engine: copilot, id: 1, workflow_id: sdd-review-triage, run: x -->"
    COPILOT = {"__typename": "Bot", "login": "copilot-pull-request-reviewer"}
    TRIAGE = {"__typename": "Bot", "login": "github-actions"}
    OWNER = {"__typename": "User", "login": "owner"}
    STRANGER = {"__typename": "User", "login": "stranger"}

    @classmethod
    def block(cls, start, end, indent):
        body = cls.WORKFLOW.split(start, 1)[1].split(end, 1)[0]
        return "\n".join(line[indent:] for line in body.splitlines())

    def comment(self, n, author, at, body):
        return {"databaseId": n, "url": f"https://github.com/octo/repo/pull/14#discussion_r{n}",
                "createdAt": at, "body": body, "lastEditedAt": None, "isMinimized": False,
                "authorAssociation": "OWNER" if author is self.OWNER else "NONE", "author": author}

    def thread(self, tid, *comments):
        # The A/B/C routing fixtures number comments locally within each thread.
        if len(tid) == 1 and tid.isalpha() and tid != "A":
            comments = [dict(c, databaseId=(n := ord(tid) * 100 + c["databaseId"]),
                             url=f"https://github.com/octo/repo/pull/14#discussion_r{n}") for c in comments]
        return {"id": tid, "isResolved": False, "isOutdated": False, "path": "a.py", "line": 1, "originalLine": 1,
                "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": list(comments)}}

    def escalated(self, tid, *replies):
        return self.thread(tid, self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."),
                           self.comment(2, self.TRIAGE, "2026-12-08T01:05:00Z", "🙋 **Escalated:** pick one." + self.FOOTER),
                           *replies)

    def evidence(self, runs, jobs, logs):
        script = self.block("      - name: Capture checks before the lock changes SDD gates\n",
                            "\n          PY\n", 10).split("python3 -I - <<'PY'\n", 1)[1]

        def gh(args, **kwargs):
            if args[1:3] == ["run", "view"]:
                value = logs.get(int(args[args.index("--job") + 1]))
                if value is None:
                    raise subprocess.CalledProcessError(1, args)
                return subprocess.CompletedProcess(args, 0, stdout=value)
            path = args[2]
            if path.endswith("/pulls/14"):
                data = {"head": {"sha": "a" * 40, "ref": "branch"}}
            elif "/workflows/" in path:
                self.assertIn("head_sha=" + "a" * 40, path)
                name = path.split("/workflows/")[1].split("/")[0]
                if name not in runs:
                    raise subprocess.CalledProcessError(1, args)
                data = {"workflow_runs": runs[name]}
            else:
                data = {"jobs": jobs[path.split("/runs/")[1].split("/jobs")[0]]}
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps(data))

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "outputs")
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "GITHUB_OUTPUT": str(out),
                   "GITHUB_SERVER_URL": "https://github.com"}
            with patch.dict(os.environ, env), patch("subprocess.run", side_effect=gh), redirect_stdout(StringIO()):
                exec(compile(script, "evidence", "exec"), {"__name__": "__main__"})
            return json.loads(out.read_text(encoding="utf-8").strip().removeprefix("evidence="))

    def test_evidence_distinguishes_merge_checkout_from_head_and_later_dependency(self):
        head, merge = "a" * 40, "b" * 40
        run = {"head_sha": head, "head_repository": {"full_name": "octo/repo"}, "head_branch": "branch",
               "event": "pull_request", "id": 71, "run_attempt": 2, "status": "completed",
               "path": ".github/workflows/ci.yml", "run_started_at": "2026-12-14T19:01:01Z"}
        runs = {"ci.yml": [dict(run, id=70, run_started_at="2026-12-14T19:00:00Z"), run],
                "sdd-gates.yml": [dict(run, id=72, path=".github/workflows/sdd-gates.yml")]}
        harness = {"id": 10, "name": "Harness checks", "status": "completed", "conclusion": "success",
                   "head_sha": head, "run_attempt": 2, "run_id": 71}
        jobs = {"71/attempts/2": [harness, dict(harness, id=11, name="Project checks")],
                "72/attempts/2": [dict(harness, id=12, name="SDD gates", run_id=72, conclusion="failure")]}

        def checkout(ref, sha, repo="octo/repo"):
            lines = ["##[group]Run actions/checkout@" + "c" * 40, f"Syncing repository: {repo}",
                     "[command]/usr/bin/git checkout --progress --force " + ref,
                     "[command]/usr/bin/git log -1 --format=%H", sha]
            return "".join(f"job\tUNKNOWN STEP\t2026-12-14T19:01:29.1000000Z {line}\n" for line in lines)

        logs = {10: checkout("refs/remotes/pull/14/merge", merge) + checkout(head, head, "other/repo"),
                11: checkout("refs/remotes/pull/99/merge", merge), 12: checkout(head, head)}
        evidence = self.evidence(runs, jobs, logs)
        self.assertEqual(evidence["head"], head)
        self.assertEqual(evidence["branch"], "branch")
        checks = evidence["checks"]
        self.assertEqual([(c["name"], c["result"], c["checkout"], c["tested"]) for c in checks],
                         [("Harness checks", "success", "merge", merge), ("Project checks", "success", "unknown", ""),
                          ("SDD gates", "failure", "head", head)])
        self.assertEqual(checks[0]["url"], "https://github.com/octo/repo/actions/runs/71/job/10")
        self.assertEqual(checks[0]["attempt"], 2)
        self.assertNotIn("Syncing repository", json.dumps(evidence))
        self.assertEqual(self.snapshot([self.escalated("A")], evidence=evidence)["evidence"], evidence)
        jobs["71/attempts/2"].append(dict(harness, id=13))
        ambiguous = self.evidence(runs, jobs, {})["checks"]
        self.assertEqual(ambiguous[0]["result"], "unavailable")
        self.assertEqual((ambiguous[2]["result"], ambiguous[2]["checkout"]), ("failure", "unknown"))

    def test_evidence_never_falls_back_to_an_earlier_green_attempt(self):
        run = {"id": 71, "head_sha": "a" * 40, "head_branch": "branch", "event": "pull_request",
               "head_repository": {"full_name": "octo/repo"}, "path": ".github/workflows/ci.yml",
               "run_attempt": 3, "status": "queued"}
        runs = {"ci.yml": [dict(run, run_attempt=2, status="completed"), run]}
        checks = self.evidence(runs, {"71/attempts/3": []}, {})["checks"]
        self.assertEqual([c["result"] for c in checks], ["pending", "pending", "unavailable"])
        runs["ci.yml"] = [dict(run, status="completed")]
        job = {"name": "Harness checks", "id": 10, "run_id": 71, "run_attempt": 3,
               "status": "completed", "conclusion": "success", "head_sha": "b" * 40}
        checks = self.evidence(runs, {"71/attempts/3": [job]}, {})["checks"]
        self.assertEqual([c["result"] for c in checks], ["stale", "unavailable", "unavailable"])
        runs["ci.yml"] = [dict(run, head_branch="another"), dict(run, pull_requests=[{"number": 15}])]
        self.assertEqual({c["result"] for c in self.evidence(runs, {}, {})["checks"]}, {"unavailable"})

    def test_newer_execution_of_an_older_run_takes_precedence_over_green(self):
        passed = {"id": 71, "head_sha": "a" * 40, "head_branch": "branch", "event": "pull_request",
                  "head_repository": {"full_name": "octo/repo"}, "path": ".github/workflows/ci.yml",
                  "run_attempt": 1, "status": "completed", "run_started_at": "2026-12-14T19:01:00Z"}
        retry = dict(passed, id=70, run_attempt=2, run_started_at="2026-12-14T19:02:00Z")
        job = {"name": "Harness checks", "id": 10, "run_id": 71, "run_attempt": 1, "status": "completed",
               "conclusion": "success", "head_sha": "a" * 40}
        jobs = {"71/attempts/1": [job], "70/attempts/2": []}
        for started in (None, passed["run_started_at"]):
            rows = self.evidence({"ci.yml": [passed, dict(retry, run_started_at=started)]}, jobs, {})
            self.assertEqual(rows["checks"][0]["result"], "unavailable")
        rows = self.evidence({"ci.yml": [passed, dict(retry, status="queued")]}, jobs, {})
        self.assertEqual(rows["checks"][0]["result"], "pending")
        jobs["70/attempts/2"] = [dict(job, id=11, run_id=70, run_attempt=2, conclusion="failure")]
        row = self.evidence({"ci.yml": [retry, passed]}, jobs, {})["checks"][0]
        self.assertEqual((row["result"], row["attempt"]), ("failure", 2))
        self.assertTrue(row["url"].endswith("/runs/70/job/11"))

    def test_a_round_skips_its_agent_only_when_no_thread_needs_action(self):
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        for workflow in (self.WORKFLOW, lock):
            jobs = {job: re.split(r"\n  [\w-]+:\n", workflow.split(f"\n  {job}:\n", 1)[1], 1)[0]
                    for job in ("lock", "activation", "agent", "finish")}
            # Nothing before the snapshot's own result may skip a step and leave the round green.
            self.assertEqual(re.findall(r"^ {8}if: (.*)$", jobs["lock"], re.M),
                             ["steps.snapshot.outputs.run_agent == 'true'"])
            self.assertNotIn("continue-on-error", jobs["lock"])
            self.assertRegex(jobs["lock"], r'run_agent: "?\$\{\{ steps\.snapshot\.outputs\.run_agent \}\}"?\n')
            for job in ("activation", "agent"):
                self.assertIn("needs.lock.outputs.run_agent == 'true'", jobs[job])
            self.assertIn("if: always() && needs.lock.result != 'skipped'\n", jobs["finish"])
        calls = self.finish(current_head=None, safe_outputs="skipped")
        self.assertEqual(calls[0], "pr edit 14 --repo octo/repo --remove-label sdd:review-triage")
        self.assertIn("run rerun 111 --repo octo/repo", calls)

    @staticmethod
    def workflow_history(locks, labels, events):
        if labels is None:
            labels = [{"id": f"L{i}", "createdAt": t, "label": {"name": "sdd:review-triage"}}
                      for i, t in enumerate(locks)]
        if events is None:
            events = [{"id": i, "event": "labeled", "created_at": e["createdAt"], "label": e["label"]}
                      for i, e in enumerate(labels, 1)]
        return labels, events

    def snapshot(self, threads, locks=("2026-12-08T01:00:00Z",), rounds=0, evidence=None,
                 *, unrelated=None, labels=None, events=None, comment_pages=None, permission="admin", change_head=False,
                 revision="b" * 40):
        """Runs the thread snapshot step against fake `gh` responses and returns threads.json. The step's
        outputs (GITHUB_OUTPUT) are in self.outputs."""
        labels, events = self.workflow_history(locks, labels, events)
        # The lock job always captures the PR head first.
        evidence = {"head": "a" * 40, "branch": "branch"} if evidence is None else evidence
        head = (evidence or {}).get("head", "a" * 40)
        self.snapshot_reads = []

        def gh(args, **kwargs):
            query = next((a[6:] for a in args if a.startswith("query=")), "")
            fields = dict(a.split("=", 1) for a in args if "=" in a)
            if args[:3] == ["gh", "api", "repos/octo/repo/pulls/14"]:
                return subprocess.CompletedProcess(args, 0, stdout=head, stderr="")
            elif args[:3] == ["gh", "api", "repos/octo/repo/collaborators/owner/permission"]:
                data = {"permission": permission}
            elif args[:2] == ["gh", "api"] and "/collaborators/" in args[2]:
                data = {"permission": "read"}
            elif args[-1] == "repos/octo/repo/issues/14/timeline?per_page=100":
                self.assertEqual(args[2:4], ["--paginate", "--slurp"])
                self.snapshot_reads.append("rest")
                data = [events[i:i + 100] for i in range(0, len(events), 100)] or [[]]
            elif "id" in fields:
                data = {"data": {"node": {"comments": comment_pages[fields["id"]][fields["after"]]}}}
            elif "LABELED_EVENT" in query:
                start = int(fields.get("after", 0))
                self.snapshot_reads.append(start)
                page = {"nodes": labels[-100:] if "last: 100" in query else labels[start:start + 100],
                        "pageInfo": {"hasNextPage": start + 100 < len(labels), "endCursor": str(start + 100)}}
                data = {"data": {"repository": {"pullRequest": {"headRefOid": head, "timelineItems": page}}}}
            elif "reviewThreads" in query:
                data = {"data": {"repository": {"pullRequest": {"headRefOid": head, "reviewThreads": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": threads}}}}}
            else:
                summary = {"body": "### Review triage: round 1" + self.FOOTER, "author": self.TRIAGE}
                live = "c" * 40 if change_head else head
                data = {"data": {"repository": {"pullRequest": {"headRefOid": live, "comments": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [summary] * rounds + ([unrelated] if unrelated else [])}}}}}
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps(data), stderr="")

        script = self.block("      - name: Write the review threads for the agent\n",
                            "\n          PY\n", 10).split("python3 -I - <<'PY'\n", 1)[1]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "threads.json")
            outputs = Path(tmp, "outputs")
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "THREADS_JSON": str(out), "GITHUB_OUTPUT": str(outputs),
                   "GITHUB_STEP_SUMMARY": str(Path(tmp, "summary")),
                   "TRUSTED_USERS": "Copilot copilot-pull-request-reviewer github-actions", "BLOCKED_USERS": "",
                   "EVIDENCE": json.dumps(evidence), "HARNESS_SHA": revision,
                   "HARNESS_DIR": str(TRIAGE_SWEEP_PATH.parent)}
            self.snapshot_log = StringIO()
            with patch.dict(os.environ, env), patch("subprocess.run", side_effect=gh), redirect_stdout(self.snapshot_log):
                try:
                    exec(compile(script, "snapshot", "exec"), {"__name__": "__main__"})
                except SystemExit:
                    self.assertFalse(outputs.exists() or out.exists())
                    raise
            self.outputs = dict(line.split("=", 1) for line in outputs.read_text(encoding="utf-8").splitlines())
            return json.loads(out.read_text(encoding="utf-8"))

    def test_reply_budget_reserves_the_oldest_human_requests_before_other_findings(self):
        evidence = {"head": "a" * 40, "branch": "feature"}
        finding = self.thread("new", self.comment(99, self.COPILOT, "2026-12-08T00:01:00Z", "Finding"))
        threads = [finding]
        for i in reversed(range(1, 32)):
            cmd = self.comment(100 + i, self.OWNER, f"2026-12-08T01:10:{i:02d}Z", "triage: apply")
            t = self.escalated(f"T{i}", cmd)
            t["comments"]["nodes"][0]["databaseId"] = i
            t["comments"]["nodes"][0]["url"] = f"https://github.com/octo/repo/pull/14#discussion_r{i}"
            t["comments"]["nodes"][1]["databaseId"] = 200 + i
            t["isResolved"] = i == 1
            threads.append(t)
        data = self.snapshot(threads, evidence=evidence)
        guards = json.loads(self.outputs["inline_guards"])
        self.assertEqual({g["root"] for g in guards}, set(range(1, 31)))
        self.assertEqual(data["overflow"], [31, 99])
        self.assertEqual(len(data["unresolved_threads"]) + len(data["resolved_threads"]), 30)
        items = []
        for guard in guards:
            output = f"reply-{guard['root']}"
            items.append({"type": "reply_to_pull_request_review_comment", "comment_id": guard["root"],
                          "body": "Applied in fix.\nEvidence: passed at `aaaaaaaaaaaa`: regression.\n"
                                  + triage_sweep.triage_decisions.recheck_line(guard["root"], guard["source"]),
                          "output_id": output})
            if not guard["resolved"]:
                items.append({"type": "resolve_pull_request_review_thread", "thread_id": guard["thread"],
                              "depends-on": output})
        triage_sweep.triage_decisions.check_inline_outputs(guards, items)
        self.assertIn("sdd:re-triage", self.outputs["route"])
        self.assertIn("E31", self.outputs["route"])
        data = self.snapshot(threads[:3], evidence=evidence)
        self.assertFalse(data["overflow"])
        self.assertEqual(len(data["unresolved_threads"]), 3)
        self.assertEqual({g["root"]: g["action"] for g in json.loads(self.outputs["inline_guards"])},
                         {99: "review", 31: "apply", 30: "apply"})

    def test_handoff_snapshot_reuses_the_receipt_until_a_new_explicit_decision(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        head = "a" * 40
        evidence = {"head": head, "branch": "feature/x", "checks": []}
        command = dict(self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"), url=url + "3")
        t = self.escalated("PRRT_A", command)
        row = self.snapshot([t], evidence=evidence)["unresolved_threads"][0]
        line = f"Handoff E1: [decision]({url}3) on `feature/x` at `{head}`"
        self.assertEqual(row["handoff_line"], line)
        self.assertEqual(json.loads(self.outputs["inline_guards"])[0]["source"], command["url"])
        self.assertEqual(json.loads(self.outputs["inline_guards"])[0]["action"], "apply")
        instructions = dict(command, body="triage: resolve without a change")
        self.snapshot([self.escalated("PRRT_A", instructions)], evidence=evidence)
        self.assertEqual(json.loads(self.outputs["inline_guards"])[0]["action"], "instructions")
        handoff = dict(self.comment(4, self.TRIAGE, "2026-12-08T01:15:00Z",
                                    "🙋 **Escalated:** missing dependency\n\n" + line + self.FOOTER), url=url + "4")
        t["comments"]["nodes"].append(handoff)
        review = {"pull_request": {"number": 14}, "review": {"state": "commented"}}
        self.assertEqual(self.precheck("pull_request_review", review, [t], ["2026-12-08T01:00:00Z"])["needs_triage"],
                         "false")
        for sha in (head, head, "b" * 40):
            data = self.snapshot([t], evidence=dict(evidence, head=sha))
            self.assertEqual(self.outputs["run_agent"], "false")
            self.assertEqual(data["unresolved_threads"][0]["handoff"]["url"], url + "4")
            self.assertFalse(any(c["pending_decision"] for c in data["unresolved_threads"][0]["comments"]))
        t["isResolved"] = True
        update = self.comment(6, self.TRIAGE, "2026-12-08T01:25:00Z", "Update." + self.FOOTER)
        updated = dict(self.escalated("A", command, handoff, update), isResolved=True)
        locks = ["2026-12-08T01:20:00Z"]
        self.assertEqual(self.precheck("pull_request_review", review, [updated], locks)["needs_triage"], "false")
        self.snapshot([updated], locks)
        self.assertEqual(self.outputs["run_agent"], "false")
        t["comments"]["nodes"].append(dict(command, databaseId=5, url=url + "5", createdAt="2026-12-08T01:20:00Z"))
        data = self.snapshot([t], evidence=dict(evidence, head="b" * 40))
        guard = json.loads(self.outputs["inline_guards"])[0]
        self.assertEqual((guard["previous"], guard["source"], guard["resolved"]), (line, url + "5", True))
        self.assertEqual(data["resolved_threads"][0]["handoff_line"],
                         line.replace(url + "3", url + "5").replace(head, "b" * 40))
        self.assertEqual(data["resolved_threads"][0]["decision_line"], f"Decision E1: [decision]({url}5)")
        self.assertEqual(self.precheck("pull_request_review", review, [t], ["2026-12-08T01:00:00Z"])["needs_triage"],
                         "true")

    def test_isolated_decision_scripts_have_all_local_imports(self):
        bundles = re.findall(r"for file in (triage_sweep\.py [^;]+); do", self.WORKFLOW)
        self.assertEqual(len(bundles), 3, "the pre-check, snapshot and publication use isolated helpers")
        for files in bundles:
            with self.subTest(files=files), tempfile.TemporaryDirectory() as tmp:
                for filename in files.split():
                    shutil.copyfile(ROOT / "tooling/ci" / filename, Path(tmp, filename))
                result = subprocess.run([sys.executable, "-I", "-c",
                                         "import sys; sys.path.insert(0, sys.argv[1]); import triage_sweep", tmp],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_handoff_validation_runs_after_detection_before_safe_output_writes(self):
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        job = lock.split("\n  safe_outputs:\n", 1)[1]
        before, after = job.split("- name: Verify live decisions and handoffs before publication", 1)
        self.assertIn("id: setup-agent-output-env", before)
        guard, writes = after.split("- name: Process Safe Outputs", 1)
        self.assertIn("GH_AW_AGENT_OUTPUT: ${{ steps.setup-agent-output-env.outputs.GH_AW_AGENT_OUTPUT }}", guard)
        self.assertIn("--verify-decisions", guard)
        self.assertNotIn("continue-on-error: true", guard)
        self.assertNotIn("if: always()", writes.split("uses:", 1)[0])

    def test_only_a_verified_receipt_for_this_handoff_recheck_prevents_replay(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        msg = dict(self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"), url=url + "3")
        handoff = self.comment(4, self.TRIAGE, "2026-12-08T01:15:00Z",
                               f"🙋 **Escalated:** blocked\nHandoff E1: [decision]({url}3) on `x` at `{'a' * 40}`" + self.FOOTER)
        again = dict(msg, databaseId=5, url=url + "5", createdAt="2026-12-08T01:21:00Z")
        proof = f"Applied in fix.\nDecision E1: [decision]({url}5)\nEvidence: passed at `bbbbbbbbbbbb`: regression."
        done = self.comment(6, self.TRIAGE, "2026-12-08T01:25:00Z", proof + self.FOOTER)
        locks = ["2026-12-08T01:00:00Z", "2026-12-08T01:20:00Z"]
        for result, pending, state in [
                (done, False, ("handled", "")),
                # A reply linked to another decision answers nothing; one without evidence proves nothing, so the
                # same apply decision stays pending for triage (US1 scenario 4).
                (dict(done, body=done["body"].replace(url + "5", url + "3")), True, ("follow", "")),
                (dict(done, body=done["body"].replace("Evidence:", "Skipped:")), True, ("follow", "")),
                (dict(done, author=self.STRANGER), True, ("follow", "")),
                (dict(done, isMinimized=True), True, ("follow", ""))]:
            with self.subTest(result=result):
                t = dict(self.escalated("A", msg, handoff, again, result), isResolved=True)
                raw = dict(t, comments=t["comments"]["nodes"])
                self.assertEqual(triage_sweep.finding_state(raw, lambda _: True)[1:3], state)
                self.assertEqual(triage_sweep.review_thread_counts([raw], lambda _: True),
                                 (int(pending), ["A"] if state[0] == "human" else []))
                # The pre-check starts triage only for follow-through.
                self.assertEqual(self.precheck("pull_request_review", {"pull_request": {"number": 14}}, [t], locks)
                                 ["needs_triage"], str(state[0] == "follow").lower())
                self.snapshot([t], locks=locks, evidence={"head": "b" * 40, "branch": "x"})
                self.assertEqual(self.outputs["run_agent"], str(state[0] == "follow").lower())

    def test_untrusted_or_edited_handoff_never_suppresses_a_decision(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r3"
        command = dict(self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"), url=url)
        body = f"🙋 **Escalated:** blocked\n\nHandoff E1: [decision]({url}) on `branch` at `{'a' * 40}`"
        receipt = self.comment(4, self.TRIAGE, "2026-12-08T01:15:00Z", body + self.FOOTER)
        # An untrusted receipt doesn't count; an edited, foreign or doubled one asks a person again. None hands off.
        for bad, state in [(dict(receipt, author=self.STRANGER), ("follow", "")),
                           (dict(receipt, lastEditedAt="2026-12-08T01:16:00Z"), ("human", "stale")),
                           (dict(receipt, isMinimized=True), ("follow", "")),
                           (dict(receipt, body=body.replace("E1:", "E2:") + self.FOOTER), ("human", "conflict")),
                           (dict(receipt, body=body + "\n" + body + self.FOOTER), ("human", "escalated"))]:
            t = self.escalated("PRRT_A", command, bad)
            self.assertEqual(triage_sweep.finding_state(dict(t, comments=t["comments"]["nodes"]), lambda _: True)[1:3],
                             state)
            pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, [t],
                                ["2026-12-08T01:00:00Z"])
            self.assertEqual(pre["needs_triage"], str(state[0] == "follow").lower())
            row = self.snapshot([t], evidence={"head": "a" * 40, "branch": "branch"})["unresolved_threads"][0]
            # The snapshot agrees with the shared rule: only follow-through carries the decision out.
            self.assertEqual(row["decision"], "apply" if state[0] == "follow" else None)
            self.assertIsNone(row["handoff"])

    def test_snapshot_marks_explain_requests_and_explain_only_runs(self):
        explain = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain what does option B cost?")
        data = self.snapshot([self.escalated("A", explain)])
        thread = data["unresolved_threads"][0]
        self.assertTrue(thread["needs_action"] and thread["explain_only"] and data["explain_only"])
        self.assertEqual([c["explain_request"] for c in thread["comments"]], [False, False, True])
        self.assertEqual([c["pending_decision"] for c in thread["comments"]], [False, False, True])
        # A decision after the question wins, and a stranger's question isn't pending.
        decided = self.escalated("B", explain, self.comment(4, self.OWNER, "2026-12-08T01:12:00Z", "triage: apply"))
        stranger = self.escalated("C", self.comment(3, self.STRANGER, "2026-12-08T01:10:00Z", "triage: explain why?"))
        data = self.snapshot([self.escalated("A", explain), decided, stranger])
        flags = {t["thread_id"]: (t["needs_action"], t["explain_only"]) for t in data["unresolved_threads"]}
        self.assertEqual(flags, {"A": (True, True), "B": (True, False), "C": (False, False)})
        self.assertFalse(data["explain_only"], "a run with a decision is a round")

    def test_snapshot_ignores_unrelated_issue_comment_quoting_triage_footer(self):
        quote = {"author": None, "body": "Quoted marker:" + self.FOOTER}
        data = self.snapshot([self.escalated("A")], rounds=1, unrelated=quote)
        self.assertEqual(data["completed_rounds"], 1)
        self.assertEqual(self.outputs["run_agent"], "false")

    def test_snapshot_names_each_decision_and_the_round_limit(self):
        replies = {"A": "triage: apply", "B": "triage: reject Not reachable.", "C": "triage: use a constant instead",
                   "D": "triage: explain why?"}
        threads = [self.escalated(t, self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", body)) for t, body in replies.items()]
        threads.append(self.escalated("E"))
        data = self.snapshot(threads, rounds=2)
        self.assertEqual((data["completed_rounds"], data["round_limit_reached"]), (2, True))
        decisions = {t["thread_id"]: (t["needs_action"], t["decision"]) for t in data["unresolved_threads"]}
        self.assertEqual(decisions, {"A": (True, "apply"), "B": (True, "reject"), "C": (True, "instructions"),
                                     "D": (True, "explain"), "E": (False, None)})
        self.assertFalse(self.snapshot(threads, rounds=1)["round_limit_reached"])

    def test_snapshot_counts_decisions_before_triage_replies_and_in_resolved_threads(self):
        copilot = self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug.")
        # #112: a decision posted before triage's first reply in the thread, at round 0 and at the round limit.
        early = self.thread("A", copilot, self.comment(3, self.OWNER, "2026-12-08T00:55:00Z", "triage: reject Not reachable."))
        for rounds in (0, 2):
            with self.subTest(rounds=rounds):
                data = self.snapshot([early, self.thread("B", copilot)], rounds=rounds)
                flags = {t["thread_id"]: (t["needs_action"], t["decision"]) for t in data["unresolved_threads"]}
                self.assertEqual(flags, {"A": (True, "reject"), "B": (True, None)})
                self.assertEqual([c["pending_decision"] for c in data["unresolved_threads"][0]["comments"]], [False, True])
        # #109: a resolved thread is listed while a decision waits for triage. A reject gets its reply but is
        # never resolved again (P283b Q7).
        apply = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply")
        applied = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "Applied in fix: x." + self.FOOTER)

        def resolved(tid, *replies):
            return dict(self.escalated(tid, *replies), isResolved=True)

        data = self.snapshot([resolved("A", apply), resolved("B", dict(apply, body="triage: reject No.")), resolved("C"),
                              resolved("D", apply, applied)], locks=("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z"))
        self.assertEqual(data["unresolved_threads"], [])
        self.assertEqual([(t["thread_id"], t["needs_action"], t["decision"]) for t in data["resolved_threads"]],
                         [("A", True, "apply"), ("B", True, "reject")])
        self.assertFalse(data["explain_only"])

    def copilot(self, tid, path="docs/guide.md", body="`recieve` is misspelled; use `receive`.", *replies):
        """An untriaged Copilot code review thread."""
        return dict(self.thread(tid, self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", body), *replies), path=path)

    def test_snapshot_routes_a_few_short_copilot_threads_to_the_cheap_tier(self):
        # A suggestion block may be long; only the prose around it counts toward the comment length.
        suggestion = "Off by one.\n\n```suggestion\n" + "    total = 1\n" * 200 + "```"
        threads = [self.copilot("A"), self.copilot("B", "src/app.py", "This counts tokens twice, as `utils.py` does."),
                   self.copilot("C", "tests/test_app.py", suggestion)]
        self.snapshot(threads, rounds=0)
        self.assertEqual((self.outputs["run_agent"], self.outputs["tier"]), ("true", "cheap"))
        self.assertEqual(self.outputs["route"],
                         f"Model tier: **cheap** (`{self.outputs['model']}`): 3 short Copilot code review threads "
                         "without replies, nothing security-relevant, round 1.")

    def test_snapshot_keeps_the_strong_tier_for_decisions_late_rounds_security_and_larger_rounds(self):
        decided = self.escalated("D", self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"))
        asked = self.escalated("Q", self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain why?"))
        cases = [
            ("a person's `triage:` reply waits (1 thread)", [self.copilot("A"), decided], 0),
            ("a person's `triage:` reply waits (1 thread)", [asked], 0),
            ("a later round (1 round completed)", [self.copilot("A")], 1),
            ("not a Copilot code review thread (1 thread)",
             [self.thread("P", self.comment(1, self.OWNER, "2026-12-08T00:50:00Z", "Rename this."))], 0),
            ("not a Copilot code review thread (1 thread)",
             [self.thread("S", self.comment(1, self.STRANGER, "2026-12-08T00:50:00Z", "Rename this."))], 0),
            ("has replies (1 thread)",
             [self.copilot("A", "docs/guide.md", "Typo.", self.comment(2, self.OWNER, "2026-12-08T00:55:00Z", "Agreed."))], 0),
            ("long comment (1 thread)", [self.copilot("A", "docs/guide.md", "x" * 1001)], 0),
            ("4 threads (the cheap tier takes at most 3)", [self.copilot(t) for t in "ABCD"], 0),
        ]
        cases += [("security-relevant path or topic (1 thread)", [self.copilot("A", path, body)], 0) for path, body in (
            (".github/workflows/ci.yml", "Typo."), ("tooling/ci/triage_sweep.py", "Typo."), ("src/auth/session.py", "Typo."),
            ("package-lock.json", "Typo."), ("docs/guide.md", "Fix the same claim in `tooling/repo/setup-repo.sh:128`."),
            ("src/app.py", "This logs the API secret."), ("src/db.py", "This allows SQL injection."),
            ("src/app.py", "Use the same check as `src/auth/session.py`."), ("src/app.py", "Reuse src/crypto/keys.py here."),
            ("src/app.py", "Reuse `auth.py` here."), ("src/app.py", "Reuse crypto.ts here."))]
        manifests = ("Pipfile", "Pipfile.lock", "setup.py", "npm-shrinkwrap.json", "bun.lock", "bun.lockb", "composer.json",
                     "composer.lock")
        cases += [("security-relevant path or topic (1 thread)", [self.copilot("A", path, "Typo.")], 0) for path in manifests]
        cases += [("security-relevant path or topic (1 thread)", [self.copilot("A", "src/app.py", f"Pin it in `{name}`.")], 0)
                  for name in manifests]
        for why, threads, rounds in cases:
            with self.subTest(why=why, paths=[t["path"] for t in threads]):
                self.snapshot(threads, rounds=rounds)
                self.assertEqual((self.outputs["run_agent"], self.outputs["tier"]), ("true", "strong"))
                self.assertIn(why, self.outputs["route"])
                self.assertTrue(self.outputs["route"].startswith(f"Model tier: **strong** (`{self.outputs['model']}`): "))

    def test_snapshot_starts_the_agent_exactly_when_a_decision_or_an_untriaged_thread_waits(self):
        # The check that skips the agent is the shared rule (finding_state): the same answer for any lock history.
        copilot = self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug.")
        apply = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply")
        explain = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain the risk")
        answer = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "💬 **Explained** ([question](u#discussion_r3)): ..." + self.FOOTER)
        fixtures = {
            "untriaged": self.thread("A", copilot),
            "resolved untriaged": dict(self.thread("A", copilot), isResolved=True),
            "escalated, waiting": self.escalated("A"),
            "escalated, decided": self.escalated("A", apply),
            "decided before triage's first reply": self.thread("A", copilot, dict(apply, createdAt="2026-12-08T00:55:00Z")),
            "question answered": self.escalated("A", explain, answer),
            "resolved, apply": dict(self.escalated("A", apply), isResolved=True),
            "resolved, reject": dict(self.escalated("A", dict(apply, body="triage: reject No.")), isResolved=True),
            "a stranger's decision": self.escalated("A", self.comment(3, self.STRANGER, "2026-12-08T01:10:00Z", "triage: apply")),
        }
        waits = {"untriaged", "escalated, decided", "decided before triage's first reply", "resolved, apply",
                 "resolved, reject"}
        for name, thread in fixtures.items():
            comments = thread["comments"]["nodes"]
            state = triage_sweep.finding_state(dict(thread, comments=comments), lambda login: login == "owner")
            self.assertEqual(state.state == "follow", name in waits, name)
            for locks in ([], ["2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z"]):
                with self.subTest(name, locks=len(locks)):
                    self.snapshot([thread], locks=locks)
                    self.assertEqual(self.outputs["run_agent"], str(name in waits).lower())

    def test_snapshot_writes_the_shared_rule_and_its_decision_line_for_every_finding(self):
        # SC-001: per finding, the snapshot's state, decision and link line are the shared rule's, at any lock history.
        url = "https://github.com/octo/repo/pull/14#discussion_r"

        def finding(tid, base, *replies, resolved=False):
            nodes = [self.comment(base, self.COPILOT, "2026-12-08T00:50:00Z", "Bug.")]
            for offset, (author, minute, body) in enumerate(replies, 1):
                nodes.append(self.comment(base + offset, author, f"2026-12-08T01:{minute:02d}:00Z",
                                          body + (self.FOOTER if author is self.TRIAGE else "")))
            return dict(self.thread(tid, *nodes), isResolved=resolved)

        escalation = (self.TRIAGE, 5, "🙋 **Escalated:** pick one.")
        threads = [
            finding("T10", 10),
            finding("T20", 20, escalation),
            finding("T30", 30, escalation, (self.OWNER, 10, "triage: apply")),
            finding("T40", 40, escalation, (self.OWNER, 10, "triage: apply"),
                    (self.TRIAGE, 20, f"Applied in fix.\nDecision E40: [decision]({url}42)\n"
                                      "Evidence: passed at `bbbbbbbbbbbb`: regression.")),
            finding("T50", 50, escalation, (self.OWNER, 10, "triage: apply"), (self.TRIAGE, 20, "Applied in fix.")),
            finding("T60", 60, escalation, (self.STRANGER, 10, "triage: apply")),
            finding("T70", 70, escalation, (self.OWNER, 10, "triage: explain the risk")),
            finding("T80", 80, escalation, (self.OWNER, 10, "triage: reject Not reachable."), resolved=True),
        ]
        expected = {}
        for t in threads:
            state = triage_sweep.finding_state(dict(t, comments=t["comments"]["nodes"]), lambda login: login == "owner")
            decision = state.decision if state.state == "follow" else None
            root = t["comments"]["nodes"][0]["databaseId"]
            line = (decisions.choices.recheck_line(root, decision.url) if decision
                    else decisions.choices.none_line(root))
            expected[t["id"]] = (state.state == "follow", decision.action if decision else None, line)
        self.assertEqual({key: flags[:2] for key, flags in expected.items()},
                         {"T10": (True, None), "T20": (False, None), "T30": (True, "apply"), "T40": (False, None),
                          "T50": (False, None), "T60": (False, None), "T70": (True, "explain"), "T80": (True, "reject")})
        for locks in ([], ["2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z"]):
            with self.subTest(locks=len(locks)):
                data = self.snapshot(threads, locks=locks)
                rows = {t["thread_id"]: (t["needs_action"], t["decision"], t["decision_line"])
                        for t in data["unresolved_threads"] + data["resolved_threads"]}
                self.assertEqual(rows, expected)
                self.assertEqual(self.outputs["run_agent"], "true")

    def test_snapshot_guards_every_acting_thread_with_its_finding_and_decision_revision(self):
        # One validated observation: every acting thread, standalone or not, gets a guard that binds its root and
        # decision as the agent saw them, and publication rechecks that binding against the live thread.
        url = "https://github.com/octo/repo/pull/14#discussion_r"

        def finding(tid, base, *replies, resolved=False):
            nodes = [self.comment(base, self.COPILOT, "2026-12-08T00:50:00Z", "Bug.")]
            for offset, (author, minute, body) in enumerate(replies, 1):
                nodes.append(self.comment(base + offset, author, f"2026-12-08T01:{minute:02d}:00Z",
                                          body + (self.FOOTER if author is self.TRIAGE else "")))
            return dict(self.thread(tid, *nodes), isResolved=resolved)

        escalation = (self.TRIAGE, 5, "🙋 **Escalated:** pick one.")
        edited = "2026-12-08T01:12:00Z"
        fixtures = {
            "T10": (finding("T10", 10), "review", ""),
            "T30": (finding("T30", 30, escalation, (self.OWNER, 10, "triage: apply")), "apply", f"{url}32"),
            "T70": (finding("T70", 70, escalation, (self.OWNER, 10, "triage: explain the risk")), "explain", f"{url}72"),
            "T80": (finding("T80", 80, escalation, (self.OWNER, 10, "triage: reject Not reachable."), resolved=True),
                    "reject", f"{url}82"),
        }
        # Decided, then edited before the snapshot: the guard records that wording instead of refusing it.
        fixtures["T70"][0]["comments"]["nodes"][2]["lastEditedAt"] = edited
        locked = {"state": "open", "draft": False, "labels": [{"name": triage_sweep.LOCK_LABEL}],
                  "head": {"sha": "a" * 40, "ref": "branch", "repo": {"full_name": "octo/repo"}}}

        def publish(guards, live):
            env = {"GITHUB_REPOSITORY": "octo/repo", "GITHUB_RUN_ATTEMPT": "1", "INLINE_GUARDS": json.dumps(guards),
                   "GH_AW_AGENT_OUTPUT": "detected.json"}
            with patch.dict(os.environ, env), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                    patch.object(triage_sweep, "fetch_pr", return_value=locked), \
                    patch.object(triage_sweep, "fetch_timeline", return_value=[]), \
                    patch.object(triage_sweep, "fetch_threads", return_value=live), \
                    patch.object(triage_sweep, "_review_head", return_value="a" * 40), \
                    patch.object(triage_sweep, "permission_checker", return_value=lambda login: login == "owner"), \
                    patch.object(Path, "read_text", return_value=json.dumps({"items": []})), \
                    patch.object(triage_sweep.triage_decisions, "check_inline_outputs"), \
                    redirect_stdout(StringIO()):
                triage_sweep.validate_live_decisions("octo/repo", 14, lambda login: login == "owner")

        rounds = [[tid] for tid in fixtures] + [list(fixtures)]
        for ids in rounds:
            with self.subTest(round=ids):
                originals = {tid: json.loads(json.dumps(fixtures[tid][0])) for tid in ids}
                self.snapshot([json.loads(json.dumps(t)) for t in originals.values()])
                guards = json.loads(self.outputs["inline_guards"])
                self.assertEqual({g["thread"]: (g["action"], g["source"], g["edited"]) for g in guards},
                                 {tid: fixtures[tid][1:] + (edited if tid == "T70" else "",) for tid in ids})
                for g in guards:
                    root = originals[g["thread"]]["comments"]["nodes"][0]
                    self.assertEqual((g["root"], g["revision"], g["head"], g["branch"]),
                                     (root["databaseId"], triage_sweep.root_revision(root), "a" * 40, "branch"))

                def live(**changes):
                    copy = [dict(t, comments=t["comments"]["nodes"]) for t in json.loads(json.dumps(list(originals.values())))]
                    copy[0]["comments"][0].update(changes)
                    return copy

                publish(guards, live())
                for changes in ({"lastEditedAt": "2026-12-08T01:30:00Z"}, {"body": "Bug. Also rename it."}):
                    with self.assertRaisesRegex(ValueError, "review thread changed"):
                        publish(guards, live(**changes))

    def test_t007_matrix_is_identical_at_every_entry_point_without_lock_history(self):
        d = decisions
        # A PR comment is no decision: a reply that cites one, as grouped rounds did, still waits on a person.
        cited = f"Decision E111: apply by `owner` ([source]({d.PR_URL}#issuecomment-401))"
        matrix = [
            d.finding(1, d.escalate(2, 2), d.decide(3, "triage: apply", 3),
                      d.outcome(4, f"{d.FIX}\n{d.linked(1, 3)}", 5), resolved=True),
            d.finding(11, d.escalate(12, 2), d.decide(13, "triage: reject -- not needed", 4), resolved=True),
            d.finding(21, d.escalate(22, 2)),
            d.finding(31, d.escalate(32, 2), d.decide(33, "triage: apply", 3), d.outcome(34, d.FIX, 5)),
            d.finding(41, d.escalate(42, 2), d.decide(43, "triage: apply", 3),
                      d.decide(44, "triage: apply", 4, edited=6), d.outcome(45, f"{d.FIX}\n{d.linked(41, 43)}", 5)),
            d.finding(51, d.escalate(52, 2), d.decide(53, "triage: apply", 3), edited=4),
            d.finding(61, d.escalate(62, 2), d.decide(63, "triage: apply", 3, edited=6),
                      d.outcome(64, f"{d.FIX}\n{d.linked(61, 63)}", 5)),
            d.finding(71, d.escalate(72, 2), d.decide(73, "triage: apply", 3, login="stranger")),
            d.finding(81, d.escalate(82, 2), d.decide(83, "triage: apply", 3),
                      d.outcome(84, f"{d.FIX}\n{d.linked(81, 83)}", 4),
                      d.escalate(85, 5, "\n" + d.choices.none_line(81))),
            d.finding(91, d.escalate(92, 2), d.decide(93, "triage: apply", 3),
                      d.outcome(94, f"Applied in fix.\n{d.linked(91, 93)}", 5)),
            d.finding(101, d.escalate(102, 2), d.decide(103, "triage: apply", 3),
                      d.outcome(104, f"{d.FIX}\n{d.linked(101, 103).replace('/pull/14', '/pull/15')}", 5)),
            d.finding(111, d.escalate(112, 2), d.outcome(114, f"{d.FIX}\n{cited}", 5), resolved=True),
        ]
        owner = lambda login: login == "owner"
        inline = {"PRRT_11": (11, 13, "reject", ""), "PRRT_41": (41, 44, "apply", d.at(6)),
                  "PRRT_91": (91, 93, "apply", "")}
        human = {"PRRT_21", "PRRT_31", "PRRT_51", "PRRT_61", "PRRT_71", "PRRT_81", "PRRT_101", "PRRT_111"}
        handled = {"PRRT_1"}
        expected = ({(tid, "handled", None, None) for tid in handled}
                    | {(tid, "human", None, None) for tid in human}
                    | {(tid, "follow", f"{d.PR_URL}#discussion_r{cid}", action)
                       for tid, (_, cid, action, _) in inline.items()})

        def nodes():
            return [dict(t, line=1, originalLine=1, comments={"pageInfo": {"hasNextPage": False, "endCursor": None},
                                                               "nodes": t["comments"]}) for t in json.loads(json.dumps(matrix))]

        def states(threads):
            return {(t["id"], s.state, s.decision.url if s.decision else None, s.decision.action if s.decision else None)
                    for t in threads for s in [triage_sweep.finding_state(t, owner)]}

        def reply(root, body):
            return {"type": "reply_to_pull_request_review_comment", "comment_id": root, "body": body,
                    "output_id": f"reply-{root}"}

        replies = [reply(11, "Not applied: not needed.\n" + d.linked(11, 13)),
                   *[reply(root, f"Applied in fix.\nEvidence: passed at `{'a' * 12}`: regression.\n"
                                 + d.linked(root, cid)) for root, cid in ((41, 44), (91, 93))]]
        items = [*replies, *[{"type": "resolve_pull_request_review_thread", "thread_id": f"PRRT_{root}",
                             "depends-on": f"reply-{root}"} for root in (41, 91)]]
        locks = [f"2026-12-15T{i // 3600 % 24:02d}:{i // 60 % 60:02d}:{i % 60:02d}Z" for i in range(1000)]
        histories = {"none": [], "1,000": locks, "missing": locks[1::2], "reordered": locks[::-1]}
        locked = {"state": "open", "draft": False, "labels": [{"name": triage_sweep.LOCK_LABEL}],
                  "head": {"sha": "a" * 40, "ref": "branch", "repo": {"full_name": "octo/repo"}}}
        for name, history in histories.items():
            labels = [{"id": f"L{i}", "createdAt": t, "label": {"name": "sdd:review-triage"}} for i, t in enumerate(history)]
            events = [{"id": i, "event": "labeled", "created_at": t, "label": {"name": "sdd:review-triage"}}
                      for i, t in enumerate(history, 1)]
            with self.subTest(history=name):
                pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, nodes(),
                                    labels=labels, events=events)
                self.assertCountEqual(pre["pending"], [[tid, row[1]] for tid, row in inline.items()])
                self.assertEqual((pre["needs_triage"], pre["reads"]), ("true", ["rest"]))
                data = self.snapshot(nodes(), labels=labels, events=events)
                self.assertEqual(self.snapshot_reads, ["rest"])
                rows = {t["thread_id"]: (t["reply_to_comment_id"], t["decision"], t["decision_line"])
                        for t in data["unresolved_threads"] + data["resolved_threads"] if t["needs_action"]}
                self.assertEqual(rows, {tid: (root, action, d.linked(root, cid))
                                        for tid, (root, cid, action, _) in inline.items()})
                guards = json.loads(self.outputs["inline_guards"])
                self.assertEqual({g["thread"]: (g["root"], g["source"], g["action"], g["edited"]) for g in guards},
                                 {tid: (root, f"{d.PR_URL}#discussion_r{cid}", action, edit)
                                  for tid, (root, cid, action, edit) in inline.items()})
                live = json.loads(json.dumps(matrix))
                env = {"GITHUB_REPOSITORY": "octo/repo", "GITHUB_RUN_ATTEMPT": "1",
                       "GH_AW_AGENT_OUTPUT": "detected.json", "INLINE_GUARDS": self.outputs["inline_guards"]}
                with patch.dict(os.environ, env), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                        patch.object(triage_sweep, "fetch_pr", return_value=locked), \
                        patch.object(triage_sweep, "fetch_timeline", return_value=events), \
                        patch.object(triage_sweep, "fetch_threads", return_value=live), \
                        patch.object(triage_sweep, "_review_head", return_value="a" * 40), \
                        patch.object(triage_sweep, "_pr_nodes", side_effect=AssertionError("no lock history")), \
                        redirect_stdout(StringIO()):
                    _, read = triage_sweep.verified_review_history("octo/repo", 14, owner, head="a" * 40)
                    self.assertEqual(states(read), expected)
                    self.assertEqual(triage_sweep.review_thread_counts(read, owner), (len(matrix) - len(handled), sorted(human)))
                    self.assertEqual({t["id"]: int(c.url.partition("#discussion_r")[2]) for t in read
                                      if (c := triage_sweep.finding_state(t, owner).decision)},
                                     {tid: row[1] for tid, row in inline.items()})
                    def publish(outputs):
                        with patch.object(Path, "read_text", return_value=json.dumps({"items": outputs})):
                            triage_sweep.validate_live_decisions("octo/repo", 14, owner)

                    publish(items)
                    for outputs, reason in (
                            (items[1:], "E11 needs one reply"),
                            ([reply(11, "Not applied: not needed.\n" + d.linked(11, 14)), *items[1:]],
                             "E11 must carry the supplied link line"),
                            ([*items, reply(21, "Not applied: nobody decided.")],
                             "Reply is outside the locked review batch")):
                        with self.assertRaisesRegex(ValueError, reason):
                            publish(outputs)
                    changed = next(t for t in live if t["id"] == "PRRT_41")["comments"][3]
                    with patch.dict(changed, lastEditedAt=d.at(7)), self.assertRaisesRegex(ValueError, "decision changed"):
                        publish(items)
                    next(t for t in live if t["id"] == "PRRT_11")["comments"].append(d.outcome(15, replies[0]["body"], 7))
                    with self.assertRaisesRegex(ValueError, "E11 already carried out its decision"):
                        publish(items)

    def test_snapshot_explain_flags_stay_false_without_a_decision(self):
        # Control for an untriaged finding: no decision means no pending or explain flag, and nothing dereferences one.
        data = self.snapshot([self.thread("A", self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."))])
        row = data["unresolved_threads"][0]
        self.assertEqual((row["decision"], row["explain_only"]), (None, False))
        self.assertEqual([(c["pending_decision"], c["explain_request"]) for c in row["comments"]], [(False, False)])
        self.assertEqual([g["action"] for g in json.loads(self.outputs["inline_guards"])], ["review"])

    def test_an_incomplete_snapshot_writes_nothing_and_releases_the_lock(self):
        # SC-003: an incomplete read never reports a clean result. The helper checks that no threads.json and no
        # outputs exist, so the agent can't start; the release job still runs when the lock job fails.
        apply = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply")
        anonymous = dict(self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "Applied." + self.FOOTER), author=None)
        for name, threads, options in [
                ("permission unavailable", [self.escalated("A", apply)], {"permission": None}),
                ("PR head changed", [self.escalated("A", apply)], {"change_head": True}),
                ("missing triage reply author", [self.escalated("A", apply, anonymous)], {}),
                ("invalid review comment", [self.escalated("A", dict(apply, url=""))], {}),
                ("repeated thread", [self.escalated("A"), self.escalated("A")], {})]:
            with self.subTest(name), self.assertRaisesRegex(SystemExit, "Review history incomplete"):
                self.snapshot(threads, **options)
        self.assertIn("if: needs.lock.outputs.run_agent == 'true'", self.WORKFLOW)
        job = self.WORKFLOW.split("      - name: Release the lock and rerun checks\n", 1)[0].rsplit("\n    needs:", 1)[1]
        self.assertIn("\n    if: always() && needs.lock.result != 'skipped'\n", job)

    def name_tier(self, comments, result="success", route="Model tier: **cheap** (`m`): why.", attempt="1",
                  evidence=None, pushed="", current="a" * 40):
        """Runs the finish job's tier step with a fake `gh`; returns the PATCH payloads it sent."""
        step = self.WORKFLOW.split("      - name: Name the model tier in the round summary\n", 1)[1]
        script = "\n".join(line[10:] for line in step.split("python3 -I - <<'PY'\n", 1)[1].split("\n          PY\n", 1)[0].splitlines())
        patches = []

        def gh(args, input=None, **kwargs):
            if args[2] == "repos/octo/repo/pulls/14":
                return subprocess.CompletedProcess(args, 0, stdout=current + "\n")
            if "PATCH" in args:
                patches.append((args[args.index("PATCH") + 1], json.loads(input)["body"]))
                return subprocess.CompletedProcess(args, 0, stdout="{}", stderr="")
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps([comments]), stderr="")

        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "GITHUB_RUN_ID": "77", "GITHUB_RUN_ATTEMPT": attempt,
               "ROUTE": route, "SAFE_OUTPUTS_RESULT": result, "PUSHED_SHA": pushed,
               "EVIDENCE": json.dumps(evidence) if evidence else ""}
        with patch.dict(os.environ, env), patch("subprocess.run", side_effect=gh), redirect_stdout(StringIO()):
            try:
                exec(compile(script, "name_tier", "exec"), {"__name__": "__main__"})
            except SystemExit:
                pass
        return patches

    def test_summary_keeps_checks_with_the_starting_revision(self):
        footer = self.FOOTER.replace("run: x", "run: https://g/o/r/actions/runs/77")
        footer += '\n<!-- gh-aw-execution: {"run_attempt":"1","publishing_job":{}} -->'
        local = "Local verification: 11 failures with trusted base files restored; two unexplained."
        summary = {"id": 5, "user": {"login": "github-actions[bot]"},
                   "body": "### Review triage: round 9\n\n" + local + footer}
        head, merge = "a" * 40, "b" * 40
        harness = {"name": "Harness checks", "url": "https://g/job/1", "checkout": "merge",
                   "tested": merge, "result": "success", "attempt": 2}
        evidence = {"head": head, "checks": [
            harness, dict(harness, name="Project checks", url="https://g/job/2", checkout="unknown", tested=""),
            dict(harness, name="SDD gates", url="https://g/job/3", checkout="head", tested=head, result="failure")]}
        body = self.name_tier([summary], evidence=evidence, pushed="c" * 40)[0][1]
        self.assertIn(local, body)
        self.assertIn("Starting head `aaaaaaa`", body)
        self.assertIn("[Harness checks](https://g/job/1): success", body)
        self.assertIn("merge `bbbbbbb`", body)
        self.assertIn("[Project checks](https://g/job/2): success", body)
        self.assertIn("checkout unknown", body)
        self.assertIn("[SDD gates](https://g/job/3): failure", body)
        self.assertIn("head `aaaaaaa`", body)
        self.assertIn("pre-fix", body)
        self.assertIn("`ccccccc` is unverified", body)
        self.assertTrue(body.endswith(footer))
        self.assertEqual(self.name_tier([dict(summary, body=body)], evidence=evidence), [])
        unchanged = self.name_tier([summary], evidence=evidence)[0][1]
        self.assertNotIn("pre-fix", unchanged)
        self.assertIn("stale", self.name_tier([summary], evidence=evidence, current="d" * 40)[0][1])
        missing = {"head": head, "checks": [dict(harness, url="", tested="", checkout="unknown",
                                                  result="unavailable", attempt=None)]}
        self.assertIn("Harness checks: unavailable", self.name_tier([summary], evidence=missing)[0][1])

    def test_finish_names_the_tier_in_this_runs_round_summary(self):
        footer = ("\n\n> Generated by [SDD review triage](u) · ~9 AIC\n\n" + self.FOOTER.strip().replace("run: x", "run: https://g/o/r/actions/runs/77")
                  + '\n\n<!-- gh-aw-execution: {"version":1,"run_id":"77","run_attempt":"1","publishing_job":{"key":"safe_outputs"}} -->')
        summary = {"id": 5, "user": {"login": "github-actions[bot]"}, "body": "### Review triage: round 1\n\n| a |" + footer}
        older = dict(summary, id=4, body=summary["body"].replace("/runs/77", "/runs/70"))
        patches = self.name_tier([older, summary])
        self.assertEqual([p[0] for p in patches], ["repos/octo/repo/issues/comments/5"])
        self.assertEqual(patches[0][1], "### Review triage: round 1\n\n| a |\n\n"
                         "**Remote checks:** starting evidence unavailable.\n\nModel tier: **cheap** (`m`): why.\n" + footer[1:])
        # Already named, another account's comment, a failed or unrouted round, or no summary (explain only): no edit.
        named = dict(summary, body=patches[0][1])
        self.assertEqual(self.name_tier([named]), [])
        self.assertEqual(self.name_tier([dict(summary, user={"login": "mallory"})]), [])
        self.assertEqual(self.name_tier([summary], result="failure"), [])
        self.assertEqual(self.name_tier([summary], route=""), [])
        self.assertEqual(self.name_tier([older]), [])
        # A rerun of all jobs keeps the run ID: an attempt that posted no summary (only explain answers) leaves the
        # earlier attempt's summary alone; its own summary gets the line.
        self.assertEqual(self.name_tier([summary], route="Model tier: **strong** (`s`): why.", attempt="2"), [])
        rerun = dict(summary, id=6, body=summary["body"].replace('"run_attempt":"1"', '"run_attempt":"2"'))
        self.assertEqual([p[0] for p in self.name_tier([named, rerun], attempt="2")], ["repos/octo/repo/issues/comments/6"])

    # The Copilot CLI's rendering of denied tool calls in the agent log (agent-stdio.log), as on
    # PerfectThymeTech/copilot-north-star run 49027438518 (#131).
    DENIED_LOG = """\
 / Search "isolat|non-production" in *.md (docs/11-continuous-evalua… 33 lines found

 ✗ Shell  Permission denied because no interactive user response was available. Retry in an interact
   set -o pipefail; curl -q -fsSL --max-time 12
   'https://learn.microsoft.com/en-us/co
   grep -Ei 'experiences|inferenc' | head -25
   Approval check
     └ ✗ Denied, no one to approve URL
       (https://learn.microsoft.com/en-us/copil...l
   Permission denied because no interactive user response was available. Retry in an interactive
   session so the user can approve it, or try an alternative that does not require this permission.

 ✗ Shell  Permission denied because no interactive user response was available. Retry in an interact
   git merge-base --is-ancestor origin/main HEAD && printf 'ok\\n'; pwsh -NoProfile -Command @'
     └ ✗ Denied, no one to approve shell command (npm)
   Approval check
     └ ✗ Denied, no one to approve shell command (make)
   '@; pwsh -File tools/validate-docs.ps1
   Approval check
     └ ✗ Denied, no one to approve shell command (pwsh)
   Permission denied because no interactive user response was available.

 ✗ Shell  Permission denied because no interactive user response was available. Retry in an interact
   curl -fsSL https://docs.example.org/a
   Approval check
     └ ✗ Denied, no one to approve URL (8;id=md-1;https://docs.example.org/a)
     └ ✗ Denied, no one to approve URL (https://truncated.examp...le.com/x)

 $ python3 -m unittest
   ✗ Shell  Permission denied because no interactive user response was available.
   Approval check
     └ ✗ Denied, no one to approve shell command (evil)
     └ ✗ Denied, no one to approve shell command (rm -rf /)
"""

    def denials(self, log, events=None):
        """Runs the agent job's denial scan (post-steps) on an agent log and optional session events."""
        script = self.block("\n      python3 -I - <<'PY'\n", "\n      PY\n", 6)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "agent-stdio.log").write_text(log, encoding="utf-8")
            if events is not None:
                Path(tmp, "s1").mkdir()
                Path(tmp, "s1", "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
            out = Path(tmp, "denials", "denials.json")
            env = {"AGENT_LOG": str(Path(tmp, "agent-stdio.log")), "SESSION_EVENTS": str(Path(tmp, "*", "events.jsonl")),
                   "DENIALS_JSON": str(out), "GITHUB_STEP_SUMMARY": str(Path(tmp, "summary"))}
            with patch.dict(os.environ, env), redirect_stdout(StringIO()):
                exec(compile(script, "denials", "exec"), {"__name__": "__main__"})
            return json.loads(out.read_text(encoding="utf-8"))

    def test_the_agent_job_finds_denied_commands_and_urls_in_the_cli_log(self):
        denied = {"type": "tool.execution_complete", "data": {"success": False, "error": {"code": "denied"}}}
        found = {"commands": ["pwsh"], "hosts": ["docs.example.org", "learn.microsoft.com"]}
        # Only the CLI's own blocks count: indented output can't fake one, and the command's own text (here a
        # here-string with denial-shaped lines) comes before the last "Approval check", so it doesn't count either.
        # An invalid name or a host the CLI truncated is skipped, and a URL may sit on the denial's line or the next.
        self.assertEqual(self.denials(self.DENIED_LOG), found)
        self.assertEqual(self.denials(self.DENIED_LOG, events=[denied]), found)
        # Readable events without a structured denial: the log's blocks don't count.
        ran = {"type": "tool.execution_complete", "data": {"success": True}}
        self.assertEqual(self.denials(self.DENIED_LOG, events=[ran]), {"commands": [], "hosts": []})
        self.assertEqual(self.denials(" $ git status\n   clean\n"), {"commands": [], "hosts": []})
        # #148: built-ins and file utilities sort before most check names, and the notifier sets them aside,
        # so they can't push a real check like npm out of the scan.
        header = " ✗ Shell  Permission denied because no interactive user response was available.\n   x\n   Approval check\n"
        names = ["awk", "cat", "cd", "cp", "find", "grep", "head", "ls", "mkdir", "mv", "rm", "sed", "npm"]
        log = header + "".join(f"     └ ✗ Denied, no one to approve shell command ({n})\n" for n in names)
        self.assertEqual(self.denials(log)["commands"], sorted(names))

    def test_the_denied_job_reads_the_scan_only_after_threat_detection(self):
        frontmatter = self.WORKFLOW.split("\n---\n", 1)[0]
        post = frontmatter.split("\npost-steps:\n", 1)[1].split("\nsafe-outputs:\n", 1)[0]
        self.assertIn("    id: denials\n    if: always()\n", post)
        self.assertIn("      name: triage-denials\n", post)
        jobs = frontmatter.split("\njobs:\n", 1)[1]
        denied = jobs.split("  denied:\n", 1)[1].split("\n  finish:\n", 1)[0]
        self.assertIn("    needs: [agent]\n", denied)
        self.assertIn("    if: always() && needs.agent.result != 'skipped'\n", denied)
        # #148: with pull-requests: read, GitHub refused the comment (HTTP 403), also through the issues endpoint.
        self.assertIn("    permissions:\n      contents: read\n      issues: write\n      pull-requests: write\n", denied)
        self.assertIn('run: python3 tooling/ci/notify.py denied --number "${PR}" --file '
                      '"${RUNNER_TEMP}/triage-denials/denials.json"', denied)
        # gh-aw adds the detection gate: the scan comes from the agent's log.
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        job = lock.split("\n  denied:\n", 1)[1].split("\n    runs-on:", 1)[0]
        self.assertIn("- detection", job)
        self.assertIn("needs.detection.outputs.detection_success == 'true'", job)
        self.assertRegex(lock.split("\n  denied:\n", 1)[1].split("\n    steps:", 1)[0], r"\n      pull-requests: write\b")
        # The finish job (status-only, it runs whatever detection found) doesn't read the agent's artifacts.
        self.assertNotIn("triage-denials", jobs.split("\n  finish:\n", 1)[1])

    def test_the_round_runs_on_the_routed_model_and_threat_detection_stays_strong(self):
        frontmatter = self.WORKFLOW.split("\n---\n", 1)[0]
        tiers = dict(re.findall(r'"(strong|cheap)": "([^"]+)"', frontmatter.split("TIERS = ", 1)[1].split("\n", 1)[0]))
        # The fallback (no routing output) is the strong tier, and the cheap tier is the same model at medium effort.
        self.assertIn(f"  model: ${{{{ needs.lock.outputs.model || '{tiers['strong']}' }}}}\n", frontmatter)
        self.assertEqual(tiers["strong"].replace("?effort=high", "?effort=medium"), tiers["cheap"])
        # Contract C2 and C3 (specs/143-astra-dev-opus-reviews/contracts/model-settings.md): the spec review and the
        # reviewer profiles use the strong tier's model, and no reviewer shares the developer's model family.
        self.assertEqual(ModelDocsTest.engine_model("sdd-spec-review"), tiers["strong"])
        strong_id = tiers["strong"].split("?", 1)[0]
        for agent in ("spec-reviewer", "review-triager"):
            with self.subTest(agent=agent):
                self.assertEqual(AgentModelTest.profile_model(agent), strong_id)
        family = lambda model: model.split("-", 1)[0]
        developer = family(AgentModelTest.profile_model("sdd-developer"))
        for model in (*tiers.values(), AgentModelTest.profile_model("spec-reviewer")):
            with self.subTest(model=model):
                self.assertNotEqual(family(model), developer)
        self.assertIn(f"  threat-detection:\n    engine:\n      id: copilot\n      model: {tiers['strong']}\n", frontmatter)
        # The lock job routes before gh-aw's activation, which reads engine.model; nothing runs without work.
        jobs = frontmatter.split("\njobs:\n", 1)[1]
        self.assertIn("  lock:\n", jobs)
        self.assertIn("    needs: [pre_activation]\n", jobs.split("  lock:\n", 1)[1].split("    runs-on:", 1)[0])
        for job in ("activation", "agent"):
            self.assertIn(f"  {job}:\n    needs: [lock]\n    if: needs.lock.outputs.run_agent == 'true'\n", jobs)
        # Re-running only the failed jobs would reuse an earlier attempt's snapshot and tier: the agent refuses.
        self.assertIn("      SNAPSHOT_ATTEMPT: ${{ needs.lock.outputs.attempt }}\n", frontmatter)
        self.assertIn('if [ "${SNAPSHOT_ATTEMPT}" != "${GITHUB_RUN_ATTEMPT}" ]; then', frontmatter)
        self.assertIn("      attempt: ${{ github.run_attempt }}\n", jobs.split("  lock:\n", 1)[1].split("    steps:", 1)[0])
        self.assertIn("  safe_outputs:\n    needs: [lock]\n    if: needs.lock.outputs.attempt == github.run_attempt && "
                      "(!needs.lock.outputs.inline_guards || needs.agent.result == 'success')\n", jobs)
        partial = jobs.split("      - name: Fail a partial rerun visibly\n", 1)[1]
        self.assertIn('if [ -n "${SNAPSHOT_ATTEMPT}" ] && [ "${SNAPSHOT_ATTEMPT}" != "${GITHUB_RUN_ATTEMPT}" ]; then', partial)
        # A failed snapshot (or cancelled lock job) still releases the lock label.
        self.assertIn("    if: always() && needs.lock.result != 'skipped'\n", jobs.split("  finish:\n", 1)[1])
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        self.assertIn(f"COPILOT_MODEL: ${{{{ needs.lock.outputs.model || '{tiers['strong']}' }}}}\n", lock)
        self.assertIn(f"COPILOT_MODEL: {tiers['strong']}\n", lock)
    def finish(self, current_head, failed_run=True, pushed=False, agent_token="true", pr_runs="0", safe_outputs="success"):
        """Runs the finish job's step with a fake `gh`; returns the `gh` calls it made."""
        bash, jq = shutil.which("bash"), shutil.which("jq")
        if not bash or not jq:
            self.skipTest("bash or jq isn't installed")
        script = self.block("      - name: Release the lock and rerun checks\n        run: |\n",
                            "\n      - name: Name the model tier in the round summary", 10)
        self.assertNotIn("${{", script)
        old = "a" * 40
        fake = r'''#!/usr/bin/env bash
echo "$*" >> "$GH_LOG"
case "$*" in
  "pr edit"*|"run rerun"*|"workflow run"*) ;;
  "pr view 14 --repo octo/repo --json state,headRefName,headRefOid,labels")
    echo '{"state":"OPEN","headRefName":"feature","headRefOid":"'"$OLD_HEAD"'","labels":[]}' ;;
  "pr view 14 --repo octo/repo --json headRefOid --jq .headRefOid")
    [ "$CURRENT_HEAD" = fail ] && exit 1
    [ "$CURRENT_HEAD" = none ] && { echo; exit 0; }
    echo "$CURRENT_HEAD" ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&event=pull_request&status=action_required "*) ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&event=pull_request&per_page=100 "*) echo "$PR_RUNS" ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&per_page=100")
    if [ "$FAILED_RUN" = 1 ]; then
      echo '{"workflow_runs":[{"id":111,"name":"SDD gates","event":"pull_request","status":"completed","conclusion":"failure","created_at":"2026-12-08T01:00:00Z"}]}'
    else
      echo '{"workflow_runs":[]}'
    fi ;;
  *) echo "unexpected gh call: $*" >&2; exit 1 ;;
esac
'''
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp, "bin")
            bin_dir.mkdir()
            Path(bin_dir, "gh").write_bytes(fake.encode("utf-8"))
            Path(bin_dir, "sleep").write_bytes(b"#!/usr/bin/env bash\n")
            Path(tmp, "step.sh").write_bytes(script.encode("utf-8"))
            log = Path(tmp, "gh.log")
            env = dict(os.environ, PATH=os.pathsep.join([str(bin_dir), os.path.dirname(jq), os.environ.get("PATH", "")]),
                       GH_LOG=str(log), OLD_HEAD=old, CURRENT_HEAD=current_head or old, PR="14",
                       FAILED_RUN="1" if failed_run else "0",
                       GITHUB_REPOSITORY="octo/repo", PUSHED_SHA=old if pushed else "", SAFE_OUTPUTS_RESULT=safe_outputs,
                       RUN_URL="u", AGENT_TOKEN_SET=agent_token, PR_RUNS=pr_runs,
                       DEFAULT_BRANCH="main", EVENT_ACTOR="owner", AW_CONTEXT="")
            subprocess.run([bash, "-c", f'chmod +x bin/gh bin/sleep && bash step.sh'], cwd=tmp, env=env, check=True,
                           capture_output=True, text=True, encoding="utf-8")
            return log.read_text(encoding="utf-8").splitlines()

    def test_history_failure_preserves_cleanup_without_retriage_advice(self):
        for head in (None, "b" * 40):
            with self.subTest(head=head):
                calls = "\n".join(self.finish(current_head=head, safe_outputs="failure"))
                self.assertEqual(calls.count("--remove-label sdd:review-triage"), 1)
                self.assertNotIn("sdd:re-triage", calls)
        self.assertIn("if: always() && needs.lock.result != 'skipped'", self.WORKFLOW)

    def test_finish_reruns_failed_gates_but_stops_when_the_head_moves(self):
        calls = self.finish(current_head=None)
        self.assertIn("run rerun 111 --repo octo/repo", calls)
        self.assertFalse(any(c.startswith("workflow run sdd-gates") for c in calls), "a rerun replaces the dispatch")
        # A push moved the head during the loop, or the head can't be read: rerunning the old head's run
        # would cancel the new head's (#52).
        for head in ("b" * 40, "fail", "none"):
            calls = self.finish(current_head=head)
            self.assertFalse(any(c.startswith(("run rerun", "workflow run")) for c in calls), (head, calls))
        # Nothing to rerun: dispatch only when the head is confirmed.
        self.assertIn("workflow run sdd-gates.yml --repo octo/repo --ref feature -f pr=14",
                      self.finish(current_head=None, failed_run=False))
        for head in ("b" * 40, "fail"):
            calls = self.finish(current_head=head, failed_run=False)
            self.assertFalse(any(c.startswith("workflow run") for c in calls), (head, calls))
        # Triage's push starts CI like a person's push; a dispatched CI run wouldn't count in the merge box.
        self.assertFalse(any("ci.yml" in c for c in self.finish(current_head=None, failed_run=False)))
        self.assertFalse(any("ci.yml" in c for c in self.finish(current_head=None, failed_run=False, pushed=True)))

    def test_finish_dispatches_ci_when_a_github_token_push_started_no_runs(self):
        # #112: without GH_AW_AGENT_TOKEN, a GITHUB_TOKEN push in a private repository starts no runs at all.
        ci = "workflow run ci.yml --repo octo/repo --ref feature"
        calls = self.finish(current_head=None, failed_run=False, pushed=True, agent_token="false")
        self.assertIn(ci, calls)
        self.assertIn("workflow run sdd-gates.yml --repo octo/repo --ref feature -f pr=14", calls)
        # Its runs started (held runs in a public repository), the head moved, or nothing was pushed: no dispatch.
        for kwargs in ({"pr_runs": "2"}, {"current_head": "b" * 40}, {"pushed": False}):
            with self.subTest(**kwargs):
                args = {"current_head": None, "failed_run": False, "pushed": True, "agent_token": "false", **kwargs}
                self.assertNotIn(ci, self.finish(**args))

    def test_triage_pushes_as_the_maintainer_and_asks_about_held_runs(self):
        frontmatter = self.WORKFLOW.split("\n---\n", 1)[0]
        push = frontmatter.split("  push-to-pull-request-branch:\n", 1)[1].split("\n  reply-to-", 1)[0]
        self.assertIn("    github-token: ${{ secrets.GH_AW_AGENT_TOKEN || secrets.GITHUB_TOKEN }}\n", push)
        # Replies, resolutions, labels, and comments stay github-actions[bot]'s (how triage output is recognized).
        self.assertIn("safe-outputs:\n", frontmatter)
        # The token itself goes only to the push; the finish job learns only whether it's set.
        self.assertEqual(frontmatter.count("secrets.GH_AW_AGENT_TOKEN"), 2)
        self.assertEqual(frontmatter.count("${{ secrets.GH_AW_AGENT_TOKEN != '' }}"), 1)
        self.assertIn("  github-token: ${{ secrets.GITHUB_TOKEN }}\n  push-to-pull-request-branch:", frontmatter)
        nets = frontmatter.split("      # Safety nets that need a person", 1)[1]
        held, diverted = nets.split("      - name: Ask a person to approve held checks\n", 1)[1].split(
            "      - name: Tell people about fixes diverted to a review pull request\n", 1)
        self.assertIn("if: always() && steps.notifier.outcome == 'success' && env.PUSHED_SHA != ''", held)
        self.assertIn('run: python3 tooling/ci/notify.py held --number "${PR}" --sha "${PUSHED_SHA}" '
                      '--agent-token "${AGENT_TOKEN_SET}"', held)
        self.assertIn("      AGENT_TOKEN_SET: ${{ secrets.GH_AW_AGENT_TOKEN != '' }}\n", frontmatter)
        # A round that pushed nothing may have had its patch diverted to a review pull request.
        self.assertIn("if: always() && steps.notifier.outcome == 'success' && env.PUSHED_SHA == ''", diverted)
        self.assertIn('run: python3 tooling/ci/notify.py diverted --number "${PR}"', diverted)

    def test_a_round_that_pushed_requests_one_review_and_never_fails_for_it(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash isn't installed")
        finish = self.block("  finish:\n", "\n  request_review:\n", 0)
        self.assertNotIn("code_review.py", finish)
        self.assertNotIn("fetch-depth", finish, "only the requester needs full history")
        job = self.block("  request_review:\n", "\n---\n", 0)
        for line in ("needs: [lock, safe_outputs]",
                     "if: always() && needs.lock.result != 'skipped' && needs.safe_outputs.outputs.push_commit_sha != ''",
                     "group: sdd-code-review-pr-${{ github.event.pull_request.number || inputs.item_number }}",
                     "cancel-in-progress: false", "queue: max", "fetch-depth: 0", "persist-credentials: false",
                     "PUSHED_SHA: ${{ needs.safe_outputs.outputs.push_commit_sha }}",
                     "EVIDENCE: ${{ needs.lock.outputs.evidence }}"):
            self.assertIn(line, job)
        permissions = job.split("    permissions:\n", 1)[1].split("    env:\n", 1)[0]
        self.assertEqual(permissions.split(), ["#", "Only", "to", "dispatch", "the", "triage", "sweep.",
                                               "actions:", "write", "contents:", "read", "issues:", "read",
                                               "pull-requests:", "write"])
        self.assertNotIn("sparse-checkout", job)
        script = job.split("      - name: Request one Copilot review of this round's push\n", 1)[1]
        script = script.split("        run: |\n", 1)[1]
        self.assertNotIn("${{", script)
        python = shutil.which("python3") or sys.executable
        for evidence, before in (('{"head": "abc", "branch": "f", "checks": []}', "abc"), ("", ""), ("{}", "")):
            for code in (0, 1):
                with self.subTest(evidence=evidence, code=code):
                    fake = (f'python3() {{ if [ "$1" = -c ]; then "{python}" "$@"; return; fi\n'
                            f'  printf "call:"; printf " [%s]" "$@"; echo; return {code}; }}\nset -eo pipefail\n')
                    result = subprocess.run([bash], input=(fake + dedent(script)).encode("utf-8"),
                                            env=dict(os.environ, PR="14", PUSHED_SHA="def", EVIDENCE=evidence),
                                            capture_output=True)
                    out = result.stdout.decode("utf-8")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("call: [tooling/ci/code_review.py] [request] [--number] [14] "
                                  f"[--before] [{before}] [--after] [def]", out.splitlines())
                    self.assertEqual("::warning::" in out, bool(code))
        # The GITHUB_TOKEN's request starts no run, so only a request that was made starts the wait for its review.
        for outcome, dispatched in (("requested", True), ("already_covered", False), ("pending", False), ("", False)):
            with self.subTest(outcome=outcome):
                fake = (f'python3() {{ if [ "$1" != -c ]; then echo "{outcome}"; fi; }}\n'
                        'gh() { printf "gh:"; printf " [%s]" "$@"; echo; }\nset -eo pipefail\n')
                result = subprocess.run([bash], input=(fake + dedent(script)).encode("utf-8"),
                                        env=dict(os.environ, PR="14", PUSHED_SHA="def", EVIDENCE="{}",
                                                 GITHUB_REPOSITORY="octo/repo", DEFAULT_BRANCH="main"),
                                        capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([line for line in result.stdout.decode("utf-8").splitlines() if line.startswith("gh:")],
                                 ["gh: [workflow] [run] [sdd-triage-sweep.yml] [--repo] [octo/repo] [--ref] [main] "
                                  "[-f] [pr=14] [-f] [wait=true]"] if dispatched else [])

    def test_the_review_requester_queues_and_never_writes_contents(self):
        lock = (ROOT / ".github" / "workflows" / "sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        compiled = lock.split("\n  request_review:\n", 1)[1].split("\n  safe_outputs:\n", 1)[0]
        self.assertIn("group: sdd-code-review-pr-${{ github.event.pull_request.number || inputs.item_number }}",
                      compiled)
        self.assertIn("queue: max", compiled)
        self.assertNotIn("contents: write", compiled)

    def test_the_write_enabled_review_requester_runs_only_default_branch_code(self):
        # The job can write, so it may not execute the pull request's copy of the requester.
        lock = (ROOT / ".github" / "workflows" / "sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        compiled = lock.split("\n  request_review:\n", 1)[1].split("\n  safe_outputs:\n", 1)[0]
        checkout, run = compiled.split("- name: Check out the requester\n", 1)[1].split("\n      - name: ", 1)
        self.assertIn("ref: ${{ github.event.repository.default_branch }}", checkout)
        self.assertIn("fetch-depth: 0", checkout)
        self.assertIn("persist-credentials: false", checkout)
        self.assertEqual(compiled.count("uses: actions/checkout@"), 1)
        self.assertIn("python3 tooling/ci/code_review.py request", run)

    def test_an_answered_explain_request_gets_no_second_answer(self):
        locks = ("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z")
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        explain = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain the risk of option A")
        answer = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", f"💬 **Explained** ([question]({url}3)): ..." + self.FOOTER)
        # The explain run took the lock at 01:15, after the question.
        data = self.snapshot([self.escalated("A", explain, answer)], locks=locks)
        thread = data["unresolved_threads"][0]
        self.assertEqual((thread["needs_action"], thread["explain_only"], data["explain_only"]), (False, False, False))
        # A question that arrived after that lock (01:16) but was answered (linked) by the same run.
        late = self.comment(3, self.OWNER, "2026-12-08T01:16:00Z", "triage: explain the risk of option A")
        data = self.snapshot([self.escalated("A", late, answer)], locks=locks)
        self.assertFalse(data["unresolved_threads"][0]["needs_action"])
        # Another question asked after the answering run's snapshot stays pending, alone.
        other = self.comment(5, self.OWNER, "2026-12-08T01:18:00Z", "triage: explain and option B?")
        data = self.snapshot([self.escalated("A", late, other, answer)], locks=locks)
        thread = data["unresolved_threads"][0]
        self.assertTrue(thread["explain_only"] and data["explain_only"])
        self.assertEqual([c["explain_request"] for c in thread["comments"]], [False, False, False, True, False])
        answer30 = dict(answer, body=f"💬 **Explained** ([question]({url}30)): ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", late, answer30)], locks=locks)
        self.assertTrue(data["unresolved_threads"][0]["needs_action"], "r30 doesn't answer r3")
        unlinked = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "💬 **Explained:** ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", late, unlinked)], locks=locks)
        # An unlinked answer can't be tied to the question: a person asks again (legacy, P283a Q2).
        self.assertFalse(data["unresolved_threads"][0]["needs_action"])
        # The newest reply wins: an answered question doesn't revive the older decision it superseded.
        apply = self.comment(6, self.OWNER, "2026-12-08T01:16:00Z", "triage: apply")
        asked = self.comment(7, self.OWNER, "2026-12-08T01:18:00Z", "triage: explain first, what does it break?")
        answered = self.comment(8, self.TRIAGE, "2026-12-08T01:20:00Z", f"💬 **Explained** ([question]({url}7)): ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", apply, asked, answered)], locks=locks)
        thread = data["unresolved_threads"][0]
        self.assertFalse(thread["needs_action"])
        self.assertFalse(any(c["pending_decision"] for c in thread["comments"]))

    def trace_history_script(self, script, probes):
        for original, instrumented in probes.items():
            self.assertEqual(script.count(original), 1, original)
            script = script.replace(original, instrumented)
        return script

    def precheck(self, event, payload, threads=(), locks=(), *, labels=None, comment_pages=None, events=None,
                 permission="admin", change_head=False, revision="b" * 40, pr_state=None):
        """Runs `triage_sweep.py --precheck`, the step's only rule, against fake `gh` responses. Returns its
        `needs_triage` output (absent when the read stopped), the step's log, any error and the API reads."""
        labels, events = self.workflow_history(locks, labels, events)
        out = {"reads": [], "info": [], "pending": []}
        head_reads = 0
        shared_rule = triage_sweep.finding_state

        def finding_state(thread, decides):
            state = shared_rule(thread, decides)
            if state.state == "follow":
                decision = next((c["databaseId"] for c in thread["comments"]
                                 if state.decision and c.get("url") == state.decision.url), None)
                if [thread["id"], decision] not in out["pending"]:
                    out["pending"].append([thread["id"], decision])
            return state

        def gh_text(args, **kwargs):
            nonlocal head_reads
            if args[:2] == ["api", "repos/octo/repo/pulls/14"]:
                head_reads += 1
                sha = ("c" if change_head and head_reads > 1 else "a") * 40
                if "--jq" in args:
                    return sha
                return json.dumps(dict({"state": "open", "draft": False, "number": 14,
                                        "head": {"sha": sha, "repo": {"full_name": "octo/repo"}},
                                        "base": {"repo": {"full_name": "octo/repo"}}}, **(pr_state or {})))
            if args[:2] == ["api", "repos/octo/repo/collaborators/owner/permission"]:
                return json.dumps({"permission": permission})
            if args[0] == "api" and "/collaborators/" in args[1]:
                return json.dumps({"permission": "read"})
            if args[:2] == ["api", "--paginate"] and args[-1] == "repos/octo/repo/issues/14/timeline?per_page=100":
                out["reads"].append("rest")
                return json.dumps([events[i:i + 100] for i in range(0, len(events), 100)] or [[]])
            if args[:2] == ["api", "repos/octo/repo"] and "--jq" in args:
                return "main"
            self.assertEqual(args[:2], ["api", "graphql"], args)
            fields = dict(arg.split("=", 1) for arg in args if "=" in arg)
            if "id" in fields:
                return json.dumps({"data": {"node": {"comments": comment_pages[fields["id"]][fields["after"]]}}})
            pr = {"headRefOid": "a" * 40, "state": "OPEN", "isDraft": False, "isCrossRepository": False}
            if "reviewThreads" in fields["query"]:
                pr["reviewThreads"] = {"nodes": list(threads), "pageInfo": {"hasNextPage": False, "endCursor": None}}
            if "timelineItems" in fields["query"]:
                start = int(fields.get("after") or 0)
                out["reads"].append(start)
                pr["timelineItems"] = {"nodes": labels[start:start + 100],
                                       "pageInfo": {"hasNextPage": start + 100 < len(labels),
                                                    "endCursor": str(start + 100)}}
            return json.dumps({"data": {"repository": {"pullRequest": pr}}})

        with tempfile.TemporaryDirectory() as tmp:
            event_path = Path(tmp, "event.json")
            event_path.write_text(json.dumps(payload), encoding="utf-8")
            output = Path(tmp, "output")
            number = (payload.get("pull_request") or {}).get("number") or (payload.get("inputs") or {}).get("item_number")
            env = {"GITHUB_REPOSITORY": "octo/repo", "GITHUB_EVENT_NAME": event, "GITHUB_EVENT_PATH": str(event_path),
                   "GITHUB_OUTPUT": str(output), "PR": str(number or ""), "HARNESS_SHA": revision,
                   "BLOCKED_USERS": "", "HANDOFF": ""}
            stdout = StringIO()
            with patch.dict(os.environ, env), patch.object(sys, "argv", ["triage_sweep.py", "--precheck"]), \
                    patch.object(triage_sweep, "gh_text", side_effect=gh_text), \
                    patch.object(triage_sweep, "finding_state", side_effect=finding_state), \
                    patch.object(triage_sweep, "run_gh", side_effect=AssertionError("the pre-check writes nothing")), \
                    redirect_stdout(stdout):
                code = triage_sweep.main()
            for line in stdout.getvalue().splitlines():
                if line.startswith("::error::"):
                    out["error"] = line.removeprefix("::error::")
                elif not line.startswith("needs_triage="):
                    out["info"].append(line)
            for line in output.read_text(encoding="utf-8").splitlines() if output.exists() else ():
                key, value = line.split("=", 1)
                out[key] = value
        out["code"] = code
        return out

    def long_review_history(self, *, linked=False):
        """35 resolved threads whose replies predate link lines, or with `linked`, whose replies prove their decision."""
        start = datetime(2026, 12, 8, tzinfo=timezone.utc)

        def at(second):
            return (start + timedelta(seconds=second)).strftime("%Y-%m-%dT%H:%M:%SZ")

        starts = {*range(24, 577, 24), 615, 655, 702, 721}
        events = [{"id": i, "created_at": at(i), "event": "labeled", "label": {"name": "sdd:review-triage"}}
                  if i in starts else {"id": i, "created_at": at(i), "event": "subscribed"}
                  for i in range(1, 742)]
        threads = []
        for i, lock in enumerate([24] * 30 + [615, 615, 655, 702, 721], 1):
            proof = (f"\nDecision E{10 * i}: [decision](https://github.com/octo/repo/pull/14#discussion_r{10 * i + 1})"
                     "\nEvidence: passed at `bbbbbbbbbbbb`: regression." if linked else "")
            thread = self.thread(f"T{i}", self.comment(10 * i, self.COPILOT, at(1), "Bug."),
                                 self.comment(10 * i + 1, self.OWNER, at(lock - 1), "triage: apply"),
                                 self.comment(10 * i + 2, self.TRIAGE, at(lock + 1), "Applied in fix." + proof + self.FOOTER))
            threads.append(dict(thread, isResolved=True))

        # The last decision and its acknowledgment require another comment page in both readers.
        comments = threads[-1]["comments"]
        more = {"T35": {"next": dict(comments, nodes=comments["nodes"][1:])}}
        threads[-1]["comments"] = {"nodes": comments["nodes"][:1],
                                   "pageInfo": {"hasNextPage": True, "endCursor": "next"}}
        return events, threads, more

    # A legacy reply can't be tied to a decision, whatever the round starts say (contract step 5, Q4).
    LEGACY = sorted(f"T{i}" for i in range(1, 36))

    def counts(self, unresolved, escalated=()):
        return f"unresolved={unresolved}\nescalated={len(escalated)}\nescalated_ids={','.join(escalated)}\n"

    @staticmethod
    def label_events(events):
        return [{"id": f"L{e['id']}", "createdAt": e["created_at"], "label": e["label"]}
                for e in events if e["event"] == "labeled"]

    def history_api(self, events, threads, more, labels, *, reads=None, change_head=False, partial=False,
                    permission="admin", timeline_pages=None, label_page_size=100, partial_labels=False):
        head_reads = 0

        def gh_text(args, **kwargs):
            nonlocal head_reads
            if args == ["api", "--paginate", "--slurp", "repos/octo/repo/issues/14/timeline?per_page=100"]:
                if timeline_pages is not None:
                    return json.dumps(timeline_pages)
                return json.dumps([events[i:i + 100] for i in range(0, len(events), 100)] or [[]])
            if args == ["api", "repos/octo/repo/collaborators/owner/permission"]:
                return json.dumps({"permission": permission})
            if args == ["api", "repos/octo/repo/collaborators/former/permission"]:
                raise subprocess.CalledProcessError(1, args)
            if args[:2] == ["api", "repos/octo/repo/pulls/14"]:
                head_reads += 1
                sha = ("b" if change_head and head_reads > 1 else "a") * 40
                return sha if "--jq" in args else json.dumps({"head": {"sha": sha}})
            if args == ["api", "repos/octo/repo", "--jq", ".default_branch"]:
                return "main"
            self.assertEqual(args[:2], ["api", "graphql"])
            fields = dict(arg.split("=", 1) for arg in args if "=" in arg)
            if "id" in fields:
                page = more[fields["id"]][fields["after"]]
                return json.dumps({"data": {"node": {"comments": page}}})
            pr = {"headRefOid": "a" * 40}
            if "reviewThreads" in fields["query"]:
                pr["reviewThreads"] = {"nodes": threads, "pageInfo": {"hasNextPage": False, "endCursor": None}}
            if "timelineItems" in fields["query"]:
                self.assertIn("LABELED_EVENT", fields["query"])
                after = fields.get("after")
                if reads is not None:
                    reads.append(after)
                if isinstance(labels, Exception):
                    raise labels
                start = int(after or 0)
                end = start + label_page_size
                pr["timelineItems"] = {"nodes": labels[start:end],
                                       "pageInfo": {"hasNextPage": end < len(labels), "endCursor": str(end)}}
            response = {"data": {"repository": {"pullRequest": pr}}}
            if partial or (partial_labels and "timelineItems" in pr and fields.get("after")):
                response["errors"] = [{"message": "private detail"}]
            return json.dumps(response)
        return patch.object(triage_sweep, "gh_text", side_effect=gh_text)

    def test_late_lock_events_never_change_the_shared_states(self):
        events, threads, more = self.long_review_history()
        for end in (600, 614, 615, 655, 700, 702, 721, 741):
            with self.subTest(events=end):
                self.check_review_readers(events[:end], threads, more)

        later = self.comment(353, self.OWNER, "2026-12-08T00:12:22Z", "triage: apply")
        more["T35"]["next"]["nodes"].append(later)
        self.check_review_readers(events, threads, more, follow=[["T35", 353]])
        status, output = self.count_history(events, threads, more, self.label_events(events))
        self.assertEqual(status, 0, output)
        self.assertIn(self.counts(35, [t for t in self.LEGACY if t != "T35"]), output)

        # Linked replies leave only the later decision.
        _, threads, more = self.long_review_history(linked=True)
        more["T35"]["next"]["nodes"].append(later)
        status, output = self.count_history(events, threads, more, self.label_events(events))
        self.assertEqual(status, 0, output)
        self.assertIn(self.counts(1), output)

    def check_review_readers(self, events, threads, more, *, follow=()):
        """`follow`: the shared rule's pending findings, which no reader derives from lock events (SC-002)."""
        labels = self.label_events(events)
        with self.history_api(events, threads, more, labels):
            timeline = triage_sweep.fetch_timeline("octo/repo", 14)
            self.assertEqual(timeline, events)
            fetched = triage_sweep.fetch_threads("octo/repo", 14)
            self.assertEqual(len(fetched), 35)
            decides = triage_sweep.permission_checker("octo/repo")
            self.assertEqual([[t["id"], int(d.url.partition("#discussion_r")[2])] for t in fetched
                              if (d := triage_sweep.finding_state(t, decides).decision)],
                             list(follow))
            self.assertEqual(triage_sweep.review_thread_counts(fetched, decides),
                             (35, [t for t in self.LEGACY if t not in dict(follow)]))
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads,
                            labels=labels, comment_pages=more, events=events)
        # The pre-check uses the shared rule: the same pending findings, whatever the lock history (SC-001).
        self.assertEqual(pre["pending"], [list(f) for f in follow])
        self.assertEqual(pre["needs_triage"], str(bool(follow)).lower())
        self.assertEqual(pre["reads"], ["rest"], "no lock history is read to attribute a decision")
        data = self.snapshot(threads, labels=labels, comment_pages=more, events=events)
        self.assertEqual(self.outputs["run_agent"], str(bool(follow)).lower())
        self.assertCountEqual([[t["thread_id"], c["comment_id"]] for t in data["resolved_threads"]
                               for c in t["comments"] if c["pending_decision"]], [list(f) for f in follow])
        self.assertEqual(self.snapshot_reads, ["rest"])

    def test_no_reader_keeps_round_start_inference(self):
        """T007 (#283): the round-start lookup and its label-history reads are gone, not optional."""
        for path in ("tooling/ci/triage_sweep.py", ".github/workflows/sdd-review-triage.md",
                     ".github/workflows/sdd-review-triage.lock.yml"):
            text = (ROOT / path).read_text(encoding="utf-8")
            for symbol in ("labelsQuery", "locks_q", "round_start", "LABELS_QUERY", "decisive_boundaries",
                           "_round_decision", "_round_escalation", "lock_times"):
                with self.subTest(path=path, symbol=symbol):
                    # round_started_since stays: it only dedupes dispatch and attributes no decision.
                    self.assertNotRegex(text, rf"\b{symbol}\b")

    def test_workflow_history_reads_no_labels_at_100_and_101_label_events(self):
        events, threads, more = self.long_review_history()
        nodes = threads[0]["comments"]["nodes"]
        nodes[1]["createdAt"], nodes[2]["createdAt"] = events[24]["created_at"], events[25]["created_at"]
        for event in events[24:]:
            if event["event"] != "labeled":
                event.update(event="labeled", label={"name": "other"})
                count = len(self.label_events(events))
                if count in (100, 101):
                    with self.subTest(labels=count):
                        self.check_review_readers(events, threads, more)
                if count == 101:
                    break

    def test_workflow_history_ignores_disagreeing_lock_histories(self):
        events, threads, more = self.long_review_history()
        for labels, timeline in [(self.label_events(events[:600]), events), (self.label_events(events), events[:600])]:
            kwargs = dict(labels=labels, events=timeline, comment_pages=more)
            pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads, **kwargs)
            self.assertNotIn("error", pre)
            self.assertEqual((pre["needs_triage"], pre["pending"], pre["reads"]), ("false", [], ["rest"]))
            self.snapshot(threads, **kwargs)
            self.assertEqual((self.outputs["run_agent"], self.snapshot_reads), ("false", ["rest"]))

    def test_workflow_history_rejects_repeated_thread(self):
        _, threads, _ = self.long_review_history()
        repeated = [threads[0], threads[0]]
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, repeated)
        self.assertIn("Review history incomplete", pre["error"])
        with self.assertRaisesRegex(SystemExit, "Review history incomplete"):
            self.snapshot(repeated)

    def test_workflow_history_rejects_overlapping_comment_pages(self):
        events, threads, more = self.long_review_history()
        threads[-1]["comments"]["nodes"].append(more["T35"]["next"]["nodes"][0])
        kwargs = dict(labels=self.label_events(events), events=events, comment_pages=more)
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads, **kwargs)
        self.assertIn("Review history incomplete", pre["error"])
        with self.assertRaisesRegex(SystemExit, "Review history incomplete"):
            self.snapshot(threads, **kwargs)

    def test_workflow_history_skips_confirmation_for_invariant_and_human_only_work(self):
        events, threads, _ = self.long_review_history()
        human, reject, explained, later = threads[:4]
        human["comments"]["nodes"].pop(1)
        human["comments"]["nodes"][-1]["body"] = "🙋 **Escalated:** choose." + self.FOOTER
        reject["comments"]["nodes"][1]["body"] = "triage: reject"
        explained["comments"]["nodes"][1]["body"] = "triage: explain why?"
        explained["comments"]["nodes"][2]["body"] = "Explained: discussion_r31" + self.FOOTER
        later["comments"]["nodes"].append(self.comment(43, self.OWNER, events[25]["created_at"], "triage: apply"))
        for count, expected in [(3, "false"), (4, "true")]:
            pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads[:count])
            self.snapshot(threads[:count])
            self.assertEqual((pre["needs_triage"], self.outputs["run_agent"]), (expected, expected))
            self.assertEqual(pre["reads"], ["rest"], "the pre-check reads no label history")
            self.assertEqual(self.snapshot_reads, pre["reads"], "the snapshot makes the pre-check's read")

    def count_history(self, events, threads, more, labels, *, revision="b" * 40, **options):
        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "HARNESS_SHA": revision, "GITHUB_SHA": "d" * 40}
        with self.history_api(events, threads, more, labels, **options), patch.dict(os.environ, env, clear=True), \
                patch.object(sys, "argv", ["sweep", "--count-review-threads"]), \
                redirect_stdout(StringIO()) as out:
            status = triage_sweep.main()
        return status, out.getvalue()

    def history_reports(self, events, threads, more, labels, *, failure=False, needs=None, **options):
        status, output = self.count_history(events, threads, more, labels, **options)
        args = dict(events=events, labels=labels, comment_pages=more, **options)
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads, **args)
        self.assertEqual(status, int(failure), output)
        if failure:
            self.assertNotRegex(output, r"(?m)^(unresolved|escalated|escalated_ids)=")
            self.assertNotIn("needs_triage", pre)
            with self.assertRaisesRegex(SystemExit, "Review history incomplete") as caught:
                self.snapshot(threads, **args)
            for message in (output, pre["error"], str(caught.exception)):
                self.assertIn("stable PR head", message)
                self.assertNotRegex(message, "re-triage|private detail|::notice")
        else:
            self.snapshot(threads, **args)
            self.assertEqual(pre["needs_triage"], needs or self.outputs["run_agent"])
        reports = []
        for reader, log in [("gates", output), ("precheck", "\n".join(pre["info"])),
                            ("snapshot", self.snapshot_log.getvalue())]:
            self.assertNotRegex(log, r"private detail|::notice|triage: apply|discussion_r|owner")
            lines = [line for line in log.splitlines() if line.startswith("Review history: ")]
            self.assertEqual(len(lines), 1, log)
            report = json.loads(lines[0].removeprefix("Review history: "))
            self.assertEqual(report["reader"], reader)
            self.assertEqual(report["head"], "a" * 40)
            self.assertEqual(report["coverage"], "incomplete" if failure else "complete")
            for key in ("started", "finished"):
                self.assertTrue(report[key].endswith("Z"))
            self.assertLessEqual(datetime.fromisoformat(report["started"]), datetime.fromisoformat(report["finished"]))
            reports.append(report)
        return reports

    def test_history_diagnostics_ignore_missing_or_disagreeing_lock_histories(self):
        events, threads, more = self.long_review_history()
        labels = self.label_events(events)
        shifted = [*labels[:-1], dict(labels[-1], createdAt=events[-1]["created_at"])]
        for end, independent, problem in [(600, labels[:24], ""), (600, labels, "round starts disagree"),
                                          (700, labels, "round starts disagree"), (741, shifted, "round starts disagree"),
                                          (741, [], "missing round start"), (741, labels, "")]:
            with self.subTest(end=end, labels=len(independent), problem=problem):
                # The old round-start problems no longer exist: no reader reads label history (T007).
                # Legacy replies can't be tied to their decisions (Q4): the pre-check waits on people at every end.
                reports = self.history_reports(events[:end], threads, more, independent, needs="false")
                for report in reports:
                    self.assertEqual(report["revision"], "b" * 40)
                    self.assertEqual(report["reason"], "")
                    self.assertEqual(report["timeline"], {"pages": (end + 99) // 100, "events": end})
                    self.assertEqual(report["labels"], "removed")

    def test_history_diagnostics_distinguish_denial_unknown_and_skipped_reads(self):
        events, threads, _ = self.long_review_history()
        labels = self.label_events(events)
        for role in ("read", "none", "triage", None, "private detail\n::notice::x"):
            denied = role in ("read", "none", "triage")
            with self.subTest(role=role):
                reports = self.history_reports(events, threads[:1], {}, labels, failure=not denied,
                                               permission=role, revision="private detail\n::notice::x")
                for report in reports:
                    self.assertEqual(report["revision"], "unknown")
                    self.assertEqual(report["reason"], "" if denied else "permission unavailable")
                    # Every reader, the snapshot included, makes the same shared read (SC-001).
                    self.assertEqual(report["labels"], "removed")

    def test_history_diagnostics_reject_changed_head_and_broken_pages(self):
        events, threads, more = self.long_review_history()
        labels = self.label_events(events)
        for report in self.history_reports(events, threads, more, labels, change_head=True, failure=True):
            self.assertEqual(report["reason"], "PR head changed")
        more["T35"]["next"]["pageInfo"]["endCursor"] = "next"
        for report in self.history_reports(events, threads, more, labels, failure=True):
            self.assertTrue(report["reason"])
        # A broken label page can't stop a reader: none reads label history.
        for report in self.history_reports(events, threads[:1], {}, [None], needs="false"):
            self.assertEqual(report["labels"], "removed")

    def test_history_diagnostics_reject_repeated_timeline_entries(self):
        events, threads, _ = self.long_review_history()
        labels = self.label_events(events)
        events.insert(100, events[99])
        for report in self.history_reports(events, threads[:1], {}, labels, failure=True):
            self.assertEqual(report["reason"], "repeated timeline event")

    def test_history_diagnostics_reject_missing_lock_and_comment_fields(self):
        events, threads, _ = self.long_review_history()
        labels = self.label_events(events)
        with patch.dict(events[23], id=None):
            self.history_reports(events, threads[:1], {}, labels, failure=True)
        thread = dict(threads[0], isResolved=False)
        thread["comments"]["nodes"][1].pop("url")
        self.history_reports(events, [thread], {}, labels, failure=True)

    def test_history_requires_attribution_for_a_possible_escalation(self):
        _, threads, _ = self.long_review_history()
        thread = threads[0]
        thread["comments"]["nodes"].pop(1)
        reply = thread["comments"]["nodes"][-1]
        reply["body"] = "🙋 **Escalated:** choose." + self.FOOTER
        for author, count in ((self.TRIAGE, 1), (self.OWNER, 0), (self.COPILOT, 0)):
            reply["author"] = author
            self.history_reports([], [thread], {}, [])
            self.assertEqual(self.outputs["run_agent"], "false")
            self.assertIn(f"escalated={count}", self.count_history([], [thread], {}, [])[1])
        for author in (None, {"__typename": "Bot"}, {"login": "github-actions"}):
            reply["author"] = author
            for report in self.history_reports([], [thread], {}, [], failure=True):
                self.assertEqual(report["reason"], "missing triage reply author")

    def test_history_rejects_normalized_invalid_dates_but_accepts_equivalent_offsets(self):
        _, threads, _ = self.long_review_history()
        labels, events = self.workflow_history(["2026-03-02T00:00:24Z"], None, None)
        for c in threads[0]["comments"]["nodes"]:
            c["createdAt"] = c["createdAt"].replace("12-08", "03-02")
        # No label time is read any more; the review comments' times are validated the same way.
        root = threads[0]["comments"]["nodes"][0]
        self.assertEqual(root["createdAt"], "2026-03-02T00:00:01Z")
        root["createdAt"] = "2026-03-01T19:00:01-05:00"
        self.history_reports(events, threads[:1], {}, labels)
        self.assertEqual(self.outputs["run_agent"], "false")
        for invalid in ("2026-02-30T00:00:01Z", "2026-03-01T24:00:01Z", "2026-03-02T00:00:01.000Z"):
            root["createdAt"] = invalid
            self.history_reports(events, threads[:1], {}, labels, failure=True)

    def test_history_diagnostics_check_open_decisions_before_reporting_complete(self):
        events, threads, _ = self.long_review_history()
        thread = dict(threads[0], isResolved=False)
        thread["comments"]["nodes"].pop()
        for report in self.history_reports(events, [thread], {}, self.label_events(events),
                                           permission=None, failure=True):
            self.assertEqual(report["reason"], "permission unavailable")

    def test_open_escalation_checks_eligibility_even_after_a_later_update(self):
        events, threads, _ = self.long_review_history()
        thread = dict(threads[0], isResolved=False)
        comments = thread["comments"]["nodes"]
        comments.pop(1)
        comments[-1]["body"] = "🙋 **Escalated:** choose." + self.FOOTER
        comments.extend([self.comment(13, self.OWNER, events[29]["created_at"], "triage: apply"),
                         self.comment(14, self.TRIAGE, events[48]["created_at"], "")])
        args = events[:49], [thread], {}, self.label_events(events[:49])
        # A linked outcome answers the escalation only through a decision that counts. An unlinked one asks again.
        proof = ("Applied in fix.\nDecision E10: [decision](https://github.com/octo/repo/pull/14#discussion_r13)\n"
                 "Evidence: passed at `bbbbbbbbbbbb`: regression.")
        for permission, body, escalated in (("write", proof, []), ("read", proof, ["T1"]), ("write", "Updated.", ["T1"])):
            comments[-1]["body"] = body + self.FOOTER
            with self.subTest(permission=permission, body=body):
                gates, pre, snap = self.history_reports(*args, permission=permission)
                self.assertEqual((gates["labels"], pre["labels"], snap["labels"]), ("removed",) * 3)
                self.assertEqual(self.outputs["run_agent"], "false")
                self.assertIn(self.counts(1, escalated), self.count_history(*args, permission=permission)[1])
        for report in self.history_reports(*args, permission=None, failure=True):
            self.assertEqual(report["reason"], "permission unavailable")

    def test_history_rechecks_each_stage_before_acting(self):
        events, threads, _ = self.long_review_history()
        # T1's instruction arrived inside the round. T2 is an independent open blocker.
        shifted_time = events[23]["created_at"]
        events = [dict(events[23], created_at=events[21]["created_at"]), events[47]]
        labels = self.label_events(events)
        threads = threads[:2]
        # Its reply says so: `none` leaves T1's instruction to follow (contract step 5).
        threads[0]["comments"]["nodes"][2]["body"] = "Applied in fix.\nDecision E10: none" + self.FOOTER
        threads[1]["isResolved"] = False
        threads[1]["comments"]["nodes"].pop(1)
        evidence = {"head": decisions.HEAD, "branch": "feature", "checks": []}
        self.snapshot(threads, events=events, labels=labels, evidence=evidence)
        guards = self.outputs["inline_guards"]
        self.assertEqual([(g["thread"], g["source"]) for g in json.loads(guards)],
                         [("T1", threads[0]["comments"]["nodes"][1]["url"])])
        self.assertEqual(self.snapshot_reads, ["rest"])
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads,
                            events=events, labels=labels)
        self.assertEqual((pre["pending"], pre["reads"]), ([["T1", 11]], self.snapshot_reads))
        reads = []
        status, output = self.count_history(events, threads, {}, labels, reads=reads)
        self.assertEqual((status, reads), (0, []), "no reader reads label history")
        self.assertIn("unresolved=2\nescalated=0\n", output)

        # Reuse the good snapshot, never its verdict. Each guard must read the live history again.
        locked = dict(decisions.PR, labels=[{"name": triage_sweep.LOCK_LABEL}])
        answer = {"type": "reply_to_pull_request_review_comment", "comment_id": 10,
                  "body": decisions.blocked(root=10, decision="discussion_r11")}
        shifted = [dict(labels[0], createdAt=shifted_time), labels[1]]
        for reason, timeline, additions in [
            ("", events, labels),
            ("PR head changed", events, labels),
            # Reordered, missing or disagreeing lock events no longer stop a reader: none attributes by them.
            ("", events[::-1], labels),
            ("", events, labels[::-1]),
            ("repeated timeline event", events + events[-1:], labels),
            ("", events[1:], labels),
            ("", events, labels[1:]),
            ("", events, shifted),
        ]:
            moved = reason == "PR head changed"
            if reason:
                with self.subTest(reason=reason, stage="gates, precheck, snapshot"):
                    for report in self.history_reports(timeline, threads, {}, additions, failure=True, change_head=moved):
                        self.assertEqual(report["reason"], reason)
            for mode in ("sweep", "--verify-decisions"):
                sweeping = mode == "sweep"
                env = {"GITHUB_REPOSITORY": decisions.REPO, "PR": "14", "DRY_RUN": "true",
                       "GITHUB_RUN_ATTEMPT": "1", "INLINE_GUARDS": guards,
                       "GH_AW_AGENT_OUTPUT": "detected.json"}
                reads = []
                with self.subTest(reason=reason, mode=mode), \
                        self.history_api(timeline, threads, {}, additions, reads=reads) as api, \
                        patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", *([] if sweeping else [mode])]), \
                        patch.object(triage_sweep, "fetch_pr", return_value=decisions.PR if sweeping else locked), \
                        patch.object(triage_sweep, "_review_head", return_value="b" * 40 if moved else decisions.HEAD), \
                        patch.object(triage_sweep, "plan", wraps=triage_sweep.plan) as plan, \
                        patch.object(triage_sweep, "run_gh") as run, patch.object(Path, "write_text") as write, \
                        patch.object(Path, "read_text", return_value=json.dumps({"items": [answer]})) as read, \
                        redirect_stdout(StringIO()) as out:
                    self.assertEqual(triage_sweep.main(), int(bool(reason)), out.getvalue())
                    log = out.getvalue()
                    self.assertNotRegex(log, r"discussion_r|triage: apply|owner|private detail")
                    report = json.loads(log.split("Review history: ")[1].splitlines()[0])
                    self.assertEqual(report["reader"], {"sweep": "sweep", "--verify-decisions": "publish"}[mode])
                    self.assertEqual(report["reason"], reason)
                    self.assertEqual(report["coverage"], "incomplete" if reason else "complete")
                    run.assert_not_called()
                    write.assert_not_called()
                    if reason:
                        self.assertIn("Review history incomplete", log)
                        self.assertNotRegex(log, "skip:|re-triage")
                        plan.assert_not_called()
                        read.assert_not_called()
                    else:
                        self.assertEqual(reads, [])
                        self.assertEqual(sum("--paginate" in call.args[0] for call in api.call_args_list), 1)
                        if sweeping:
                            plan.assert_called_once()
                            self.assertIn("PR #14: skip:", log)
                        else:
                            read.assert_called_once()

    def test_sweep_verifies_history_before_dispatch_or_no_work(self):
        events, threads, more = self.long_review_history(linked=True)
        repo = {"full_name": "octo/repo"}
        pr = {"number": 14, "state": "open", "labels": [], "base": {"repo": repo},
              "head": {"repo": repo, "ref": "feature", "sha": "a" * 40}}
        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "DRY_RUN": "true"}
        # A truncated lock history no longer stops the sweep; a moved head still does.
        for end, live, expected in [(741, "a", 0), (600, "a", 0), (741, "b", 1)]:
            reads = []
            api = self.history_api(events[:end], threads, more, self.label_events(events), reads=reads)
            with self.subTest(end=end, live=live), api, patch.dict(os.environ, env, clear=True), \
                    patch.object(sys, "argv", ["sweep"]), \
                    patch.object(triage_sweep, "fetch_pr", return_value=pr), \
                    patch.object(triage_sweep, "_review_head", return_value=live * 40), \
                    patch.object(triage_sweep, "run_gh") as run, redirect_stdout(StringIO()) as out, \
                    patch.object(triage_sweep, "plan", wraps=triage_sweep.plan) as plan:
                self.assertEqual(triage_sweep.main(), expected, out.getvalue())
                self.assertEqual(reads, [], "no lock history is read to attribute a decision")
                run.assert_not_called()
                if expected:
                    plan.assert_not_called()
                    self.assertIn("Review history incomplete", out.getvalue())
                    self.assertNotIn("re-triage", out.getvalue())
                else:
                    self.assertIn("PR #14: skip:", out.getvalue())

    def test_unverifiable_evidence_stops_both_readers_with_a_recovery_step(self):
        """SC-003: no count, dispatch, write or "no work" from an incomplete read."""
        def history():
            return self.thread("T1", self.comment(10, self.COPILOT, "2026-12-08T00:00:01Z", "Bug."),
                               self.comment(11, self.OWNER, "2026-12-08T00:00:02Z", "triage: apply"))

        missing_page, decision, trust = history(), history(), history()
        missing_page["comments"]["pageInfo"] = {"hasNextPage": True, "endCursor": None}
        decision["comments"]["nodes"][1]["author"] = None
        access = history()
        access["comments"]["nodes"][1]["author"] = {"login": "former", "__typename": "User"}
        trust["comments"]["nodes"].append(
            self.comment(12, None, "2026-12-08T00:00:03Z", "Applied in fix." + self.FOOTER))
        repo = {"full_name": "octo/repo"}
        pr = {"number": 14, "state": "open", "labels": [], "base": {"repo": repo},
              "head": {"repo": repo, "ref": "feature", "sha": "a" * 40}}
        for mode in (["--count-review-threads"], []):
            for name, thread, ok in [("complete", history(), True), ("thread page", missing_page, False),
                                     ("decision author", decision, False), ("decision access", access, False),
                                     ("reply trust", trust, False)]:
                env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "DRY_RUN": "false"}
                with self.subTest(mode=mode, name=name), self.history_api([], [thread], {}, []), \
                        patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", *mode]), \
                        patch.object(triage_sweep, "fetch_pr", return_value=pr), \
                        patch.object(triage_sweep, "plan", return_value=("skip", "no work", "")) as plan, \
                        patch.object(triage_sweep, "refresh_gates") as refresh, \
                        patch.object(triage_sweep, "run_gh") as run, redirect_stdout(StringIO()) as out:
                    self.assertEqual(triage_sweep.main(), int(not ok), out.getvalue())
                    log = out.getvalue()
                    run.assert_not_called()
                    refresh.assert_not_called()
                    self.assertEqual(plan.called, ok and not mode)
                    if ok:
                        self.assertIn("unresolved=1" if mode else "skip: no work", log)
                        continue
                    self.assertIn("::error::", log)
                    self.assertIn("Check timeline, review and permission access and refresh the check", log)
                    self.assertNotRegex(log, r"(?m)^(unresolved|escalated|escalated_ids)=|no work|skip:")

    def test_gates_count_the_same_findings_whatever_the_lock_history(self):
        events, threads, more = self.long_review_history()
        labels = self.label_events(events)
        _, proven, proven_more = self.long_review_history(linked=True)
        later = dict(labels[-1], id="later", createdAt=events[-1]["created_at"])
        histories = [(events, labels), (events[:600], labels), (events[:600], self.label_events(events[:600])),
                     (events, [*labels, later]), (events, [*labels[:-1], later]), (events, []), ([], labels)]
        for replies, pages, expected in [(threads, more, self.counts(35, self.LEGACY)),
                                         (proven, proven_more, self.counts(0))]:
            for timeline, independent in histories:
                reads = []
                with self.subTest(events=len(timeline), labels=len(independent), linked=replies is proven):
                    status, output = self.count_history(timeline, replies, pages, independent, reads=reads)
                    self.assertEqual(status, 0, output)
                    self.assertIn(expected, output)
                    self.assertEqual(reads, [], "zero lock-history requests")

    # Offline snapshots of the separate Q7 sign-off and the reviewed reconstruction.
    # The pre-sign-off fixture's pending fields are not an approval.
    Q7_185 = {
        "decision": "https://github.com/PerfectThymeTech/agentic-engineering/pull/247#issuecomment-7897130444",
        "report": "369a115d6e85735115550582617a3181c94ec8d5d4b28738cbf27a6e8ad3ee04",
        "version": "185-replay-v1",
        "digest": "d323106e281ca5a28ffdb02110defb2980f32fb6dd68170eb1b92259528c4756",
        "head": "e4da6d6a27fd785ac900f8a6c038a26613ab2869",
    }
    REVIEW_185 = {"id": Q7_185["report"], "independent": True, "traced": True}

    def replay_185_bytes(self):
        # Git stores LF; the approved UTF-8 bytes include the final CRLF.
        return (ROOT / "tooling/tests/fixtures/185-replay-v1.json").read_bytes().replace(b"\n", b"\r\n")

    def checked_replay_185(self, raw, approval, review, *, permission="write"):
        if approval != self.Q7_185 or not review or review.get("id") != approval["report"]:
            raise ValueError("missing or stale approval")
        if review.get("independent") is not True or review.get("traced") is not True:
            raise ValueError("unverified reconstruction")
        data = json.loads(raw)
        replay, reference = data["original_replay"], data["reference"]
        if (data["version"] != approval["version"] or data["repository"] != "PerfectThymeTech/agentic-engineering"
                or data["pull_request"] != 185 or data["incident_head"] != approval["head"]):
            raise ValueError("wrong incident or version")
        # Neither seven-page hosted summary captured individual selections.
        summaries = [(o["stage"], o["timeline_pages_events_starts"], o["individual_start_and_boundary_mappings"])
                     for o in data["hosted_observations"]]
        if (summaries != [("sweep", [7, 649, 12], None), ("gate_rerun", [7, 650, 12], None)]
                or replay["reader"] != approval["head"]
                or replay["observed_utc"] != ["2026-12-18T10:28:01Z", "2026-12-18T10:28:12Z"]):
            raise ValueError("conflated observations")
        ids = [f"L{i:02}" for i in range(1, 20)]
        if ([row[0] for row in reference["starts"]] != ids
                or replay["graphql_labels"]["starts"] != ids or replay["rest_timeline"]["starts"] != ids[:12]):
            raise ValueError("invalid ordered starts")
        for i, (_, order, _, actor, action, label) in enumerate(reference["starts"], 1):
            if (order, actor, action, label) != (i, "A01", "labeled", triage_sweep.LOCK_LABEL):
                raise ValueError("substituted start")
        links = [(t, e, d, r, (left, right, control))
                 for t, e, _, d, _, r, _, left, right, control in reference["boundaries"]]
        if links != [(f"T{i:02}", f"E{i:02}", f"D{i:02}", f"R{i:02}",
                      ("L04", "L04", "L04") if i <= 2 else ("L12", "L19", "L19")) for i in range(1, 8)]:
            raise ValueError("invalid reply boundaries")
        # Pin all remaining fields too, including offsets, ties, reader revisions and observation intervals.
        if hashlib.sha256(raw).hexdigest() != approval["digest"]:
            raise ValueError("unapproved input digest")
        # A02 maps to the mock owner. The approved replay assumes eligibility, not historical access.
        with self.history_api([], [], {}, [], permission=permission), patch.dict(os.environ, {"BLOCKED_USERS": ""}):
            if not triage_sweep.decision_checker("octo/repo")(self.OWNER["login"]):
                raise ValueError("changed instruction eligibility")
        return data

    def test_offline_replay_185_rejects_unverified_evidence_before_replay(self):
        raw = self.replay_185_bytes()
        approval, review = self.Q7_185, self.REVIEW_185
        for reason, signoff, report in [
            ("missing or stale approval", None, review),
            ("missing or stale approval", dict(approval, report="0" * 64), review),
            ("missing or stale approval", approval, dict(review, id="0" * 64)),
            ("unverified reconstruction", approval, dict(review, independent=False)),
            ("unverified reconstruction", approval, dict(review, traced=None)),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                self.checked_replay_185(raw, signoff, report)
        with self.assertRaisesRegex(ValueError, "changed instruction eligibility"):
            self.checked_replay_185(raw, approval, review, permission="read")

        for field, reason in [("starts", "invalid ordered starts"), ("boundaries", "invalid reply boundaries")]:
            for duplicate in (False, True):
                with self.subTest(field=field, duplicate=duplicate), self.assertRaisesRegex(ValueError, reason):
                    candidate = json.loads(raw)
                    rows = candidate["reference"][field]
                    if duplicate:
                        rows[-1] = rows[0]
                    else:
                        rows.pop()
                    self.checked_replay_185(json.dumps(candidate).encode(), approval, review)

        for old, new, reason in [
            (b"185-replay-v1", b"185-replay-v2", "wrong incident or version"),
            (approval["head"].encode(), b"a" * 40, "wrong incident or version"),
            (b'"pull_request": 185', b'"pull_request": 14', "wrong incident or version"),
            (b'"gate_rerun"', b'"sweep"', "conflated observations"),
            (b'"A01"', b'"A02"', "substituted start"),
            (b"2106", b"2107", "unapproved input digest"),
        ]:
            with self.subTest(reason=reason, old=old), self.assertRaisesRegex(ValueError, reason):
                self.checked_replay_185(raw.replace(old, new, 1), approval, review)

    def replay_185_histories(self):
        data = self.checked_replay_185(self.replay_185_bytes(), self.Q7_185, self.REVIEW_185)
        replay, reference = data["original_replay"], data["reference"]

        origin = datetime(2000, 1, 1, tzinfo=timezone.utc)

        def at(offset):
            return (origin + timedelta(seconds=offset)).strftime("%Y-%m-%dT%H:%M:%SZ")

        starts = {event: {"id": event, "created_at": at(offset), "actor": {"id": actor},
                          "event": action, "label": {"name": label}}
                  for event, _, offset, actor, action, label in reference["starts"]}
        rest, graphql = replay["rest_timeline"], replay["graphql_labels"]
        self.assertEqual([k for k in graphql["starts"] if k not in rest["starts"]],
                         ["L13", "L14", "L15", "L16", "L17", "L18", "L19"])
        # Unrelated entries model page sizes only, not historical event positions.
        padding = [{"id": i, "event": "subscribed"} for i in range(rest["events"] - len(rest["starts"]))]
        omitted = padding + [starts[k] for k in rest["starts"]]
        complete = padding + list(starts.values())
        labels = [{"id": f"other{i}", "createdAt": at(0), "label": {"name": "other"}}
                  for i in range(graphql["events"] - len(graphql["starts"]))]
        labels.extend({"id": k, "createdAt": starts[k]["created_at"], "label": starts[k]["label"],
                       "actor": starts[k]["actor"]}
                      for k in graphql["starts"])

        threads, aliases, expected, control = [], {}, {}, {}
        for i, row in enumerate(reference["boundaries"], 1):
            tid, esc, esc_s, instruction, instruction_s, reply, reply_s, left, right, restored = row
            thread = self.thread(
                tid, self.comment(10 * i, self.COPILOT, at(0), "Bug."),
                self.comment(10 * i + 1, self.TRIAGE, at(esc_s), f"🙋 **Escalated:** {esc}" + self.FOOTER),
                self.comment(10 * i + 2, self.OWNER, at(instruction_s), f"triage: apply {instruction}"),
                self.comment(10 * i + 3, self.TRIAGE, at(reply_s), reply + self.FOOTER))
            threads.append(dict(thread, isResolved=True))
            key = (tid, instruction, reply)
            aliases[10 * i + 2] = instruction
            aliases[10 * i + 3] = reply
            expected[key] = (left, right)
            control[key] = (restored, restored)
        self.assertEqual(len(expected), 7)
        self.assertEqual(expected["T03", "D03", "R03"], ("L12", "L19"))
        return starts, omitted, complete, labels, threads, aliases, expected, control

    def probe_185(self):
        # Already-acknowledged incident instructions are not pending. Add one synthetic live
        # instruction so a reader that drops all decisions does not pass the complete control.
        instruction = dict(self.comment(82, self.OWNER, "2000-01-02T00:00:00Z", "triage: apply"),
                           url="https://github.com/octo/repo/pull/14#discussion_r82")
        return dict(self.thread("Probe", self.comment(81, self.COPILOT, "2000-01-01T00:00:00Z", "Bug."),
                                instruction), isResolved=True)

    def states_185(self, events, labels, threads, **options):
        """Every reader's per-finding answer for one visible history, plus the lock-history reads."""
        reads = []
        status, output = self.count_history(events, threads, {}, labels, reads=reads, **options)
        self.assertEqual(status, 0, output)
        report = json.loads(output.split("Review history: ")[1].splitlines()[0])
        self.assertEqual(report["labels"], "removed")
        counts = re.findall(r"(?m)^(?:unresolved|escalated|escalated_ids)=.*$", output)
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads,
                            events=events, labels=labels)
        self.assertNotIn("error", pre)
        snap = self.snapshot(threads, events=events, labels=labels)
        snapshot_pending = sorted((t["thread_id"], c["comment_id"])
                                  for t in snap["resolved_threads"] + snap["unresolved_threads"]
                                  for c in t["comments"] if c["pending_decision"])
        with self.history_api(events, threads, {}, labels, permission="write"), \
                patch.dict(os.environ, {"BLOCKED_USERS": ""}):
            decides = triage_sweep.decision_checker("octo/repo")
            head = triage_sweep._review_head("octo/repo", 14)
            fetched = triage_sweep.fetch_threads("octo/repo", 14, head=head)
            states = sorted((thread["id"], *triage_sweep.finding_state(thread, decides)[1:3]) for thread in fetched)
        return (counts, pre["needs_triage"], sorted(map(tuple, pre["pending"])), self.outputs["run_agent"],
                snapshot_pending, states), reads + pre["reads"][1:] + self.snapshot_reads[1:]

    def test_offline_replay_185_gives_the_same_finding_states_with_12_or_19_visible_starts(self):
        """#185 saw 12 lock starts in one feed and 19 in the other. No reader reads either feed now (#283)."""
        starts, omitted, complete, labels, threads, aliases, expected, control = self.replay_185_histories()
        self.assertEqual(sum(1 for e in omitted if e.get("label")), 12)
        self.assertEqual(sum(1 for e in complete if e.get("label")), 19)
        replies = [*threads, self.probe_185()]
        baseline, reads = self.states_185(complete, labels, replies)
        self.assertEqual(reads, [])
        counts, needs, pending, run_agent, snapshot_pending, states = baseline
        # The incident's replies carry no link line, so each finding asks a person; the probe still waits on triage.
        self.assertEqual(states, [("Probe", "follow", ""), *[(t["id"], "human", "legacy") for t in threads]])
        self.assertEqual((needs, pending, run_agent, snapshot_pending),
                         ("true", [("Probe", 82)], "true", [("Probe", 82)]))
        for size in (100, 92):
            for label_size in (100, 60):
                for events in (complete, omitted, omitted[:-2]):
                    pages = [events[i:i + size] for i in range(0, len(events), size)]
                    with self.subTest(rest=size, graphql=label_size, events=len(events)):
                        result, reads = self.states_185(events, labels, replies, timeline_pages=pages,
                                                        label_page_size=label_size)
                        self.assertEqual((result, reads), (baseline, []))
        for source, events, field in [("timeline", complete, "created_at"), ("labels", labels, "createdAt")]:
            index = next(i for i, event in enumerate(events) if event["id"] == "L02")
            start = events[index]
            for case, replacement in [("omitted", []), ("event", [dict(start, id="other-start")]),
                                      ("actor", [dict(start, actor={"id": "A02"})]),
                                      ("unknown actor", [dict(start, actor=None)]),
                                      ("time", [dict(start, **{field: "2000-01-01T00:35:07Z"})])]:
                with self.subTest(source=source, case=case):
                    changed = events[:index] + replacement + events[index + 1:]
                    result, reads = (self.states_185(changed, labels, replies) if source == "timeline"
                                     else self.states_185(complete, changed, replies))
                    self.assertEqual((result, reads), (baseline, []))

    def test_offline_replay_185_rejects_broken_pages_on_complete_control(self):
        _, _, complete, labels, threads, *_ = self.replay_185_histories()
        pages = [complete[i:i + 100] for i in range(0, len(complete), 100)]
        for reason, options in [
            ("missing timeline page", {"timeline_pages": [*pages[:-1], [], pages[-1]]}),
            ("repeated timeline event", {"timeline_pages": [*pages, pages[-1]]}),
        ]:
            with self.subTest(reason=reason):
                status, output = self.count_history(complete, threads, {}, labels, **options)
                self.assertNotEqual(status, 0, output)
                self.assertIn(f"Review history incomplete: {reason}", output)
                self.assertNotRegex(output, r"private detail|unresolved=|escalated=")
        # Broken label pages are never requested, so they cannot stop or change a reader.
        for additions, options in [(labels, {"label_page_size": 60, "partial_labels": True}),
                                   (labels[:60] + labels[48:], {"label_page_size": 12})]:
            reads = []
            status, output = self.count_history(complete, threads, {}, additions, reads=reads, **options)
            self.assertEqual((status, reads), (0, []), output)

    def test_count_skips_independent_history_for_invariant_results(self):
        events, threads, _ = self.long_review_history()
        open_thread, later, reject, answered, no_reply, human = threads[:6]
        open_thread["isResolved"] = False
        later["comments"]["nodes"].append(self.comment(23, self.OWNER, "2026-12-08T00:01:00Z", "triage: apply"))
        reject["comments"]["nodes"][1]["body"] = "triage: reject"
        answered["comments"]["nodes"][1]["body"] = "triage: explain why?"
        answered["comments"]["nodes"][2]["body"] = "Explained: discussion_r41" + self.FOOTER
        no_reply["comments"]["nodes"].pop()
        human["comments"]["nodes"].pop(1)
        human["comments"]["nodes"][-1]["body"] = "🙋 **Escalated:** choose." + self.FOOTER
        reads = []
        status, output = self.count_history(events, threads[:6], {}, [], reads=reads)
        self.assertEqual(status, 0, output)
        # T2 and T5 have a decision to follow. T1, T3 and T4 have an unlinked reply, so they ask a person again.
        self.assertIn(self.counts(6, ["T1", "T3", "T4", "T6"]), output)
        self.assertEqual(reads, [])

    def test_count_checks_escalation_start_even_when_the_latest_reply_is_later(self):
        events, threads, _ = self.long_review_history()
        comments = threads[0]["comments"]["nodes"]
        comments[2]["body"] = "🙋 **Escalated:** choose." + self.FOOTER
        comments.append(self.comment(13, self.TRIAGE, "2026-12-08T00:00:49Z", "Update." + self.FOOTER))
        labels = self.label_events(events)
        status, output = self.count_history(events, threads[:1], {}, labels)
        self.assertEqual(status, 0, output)
        self.assertIn("escalated_ids=T1\n", output)
        # A missing lock event leaves the escalation exactly as it was: it waits on a person in every reader.
        status, output = self.count_history(events, threads[:1], {}, labels[1:])
        self.assertEqual(status, 0, output)
        self.assertIn("escalated_ids=T1\n", output)
        pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, threads[:1],
                            labels=labels[1:], events=events)
        self.assertEqual((pre["needs_triage"], pre["pending"]), ("false", []))
        self.snapshot(threads[:1], labels=labels[1:], events=events)
        self.assertEqual(self.outputs["run_agent"], "false")

    def test_count_rejects_missing_or_unstable_decisive_evidence(self):
        events, threads, more = self.long_review_history()
        labels = self.label_events(events)
        failure = subprocess.CalledProcessError(1, ["gh"], stderr="private detail")
        # Lock-history problems ("no start", "unavailable", overlapping or reordered labels) no longer apply:
        # no reader reads label history. The review data itself must still be complete and stable.
        for case, timeline, independent, options in [
                ("head changed", events, labels, {"change_head": True}),
                ("partial response", events, labels, {"partial": True}),
                ("repeated page", events + events, labels, {})]:
            with self.subTest(case=case):
                status, output = self.count_history(timeline, threads, more, independent, **options)
                self.assertNotEqual(status, 0, output)
                self.assertIn("Review history incomplete", output)
                self.assertIn("stable", output)
                self.assertNotRegex(output, r"private detail|re-triage|unresolved=|escalated=")
        for timeline, independent in [([], []), ([], labels), (events, failure), (events, [labels[0], *labels]),
                                      (events, labels[::-1])]:
            status, output = self.count_history(timeline, threads, more, independent)
            self.assertEqual(status, 0, output)
            self.assertIn(self.counts(35, self.LEGACY), output)

    def test_count_rejects_broken_comment_pages(self):
        events, threads, more = self.long_review_history()
        page = more["T35"]["next"]
        for case in ("reversed", "duplicate", "missing cursor", "repeated cursor", "terminal repeat"):
            with self.subTest(case=case):
                broken = dict(page)
                if case == "reversed":
                    broken["nodes"] = page["nodes"][::-1]
                elif case == "duplicate":
                    broken["nodes"] = page["nodes"] * 2
                else:
                    broken["pageInfo"] = {"hasNextPage": case != "terminal repeat",
                                          "endCursor": None if case == "missing cursor" else "next"}
                status, output = self.count_history(events, threads, {"T35": {"next": broken}}, self.label_events(events))
                self.assertNotEqual(status, 0, output)
                self.assertIn("Review history incomplete", output)
                self.assertNotIn("unresolved=", output)

    def test_count_rejects_invalid_thread_and_decision_identities(self):
        events, threads, more = self.long_review_history()
        decision = more["T35"]["next"]["nodes"][0]
        for node, change in [(decision, {"author": None}), (decision, {"databaseId": None}),
                             (threads[0], {"id": "T2"}), (threads[0], {"id": "T1\ninvalid"})]:
            with self.subTest(change=change), patch.dict(node, change):
                status, output = self.count_history(events, threads, more, self.label_events(events))
                self.assertNotEqual(status, 0, output)
                self.assertIn("Review history incomplete", output)
                self.assertNotIn("unresolved=", output)

    def test_count_uses_full_comment_ids_and_only_the_winning_writer(self):
        events, threads, _ = self.long_review_history()
        comments = threads[0]["comments"]["nodes"]
        comments[1]["author"] = dict(self.OWNER, login="former")
        comments.append(self.comment(4936937201, self.OWNER, "2026-12-08T00:01:00Z", "triage: apply"))
        comments[-1]["databaseId"] = "4936937201"
        reads = []
        status, output = self.count_history(events, threads[:1], {}, [], reads=reads)
        self.assertEqual(status, 0, output)
        self.assertIn("unresolved=1\n", output)
        self.assertEqual(reads, [])
        for query in (triage_sweep.THREADS_QUERY, triage_sweep.COMMENTS_QUERY):
            self.assertIn("fullDatabaseId", query)
        with self.history_api(events, threads[:1], {}, []):
            fetched = triage_sweep.fetch_threads("octo/repo", 14)
            self.assertEqual(fetched[0]["comments"][-1]["databaseId"], 4936937201)

    def test_precheck_routes_a_triage_reply_by_its_review_event(self):
        # A reply in a thread submits a review made of only that reply; that review event is the one run.
        explain = self.comment(9, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain option B")
        thread = self.thread("A", self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."),
                             self.comment(2, self.TRIAGE, "2026-12-08T01:05:00Z", "Escalated." + self.FOOTER),
                             explain)
        review = {"pull_request": {"number": 14}, "review": {"id": 7, "state": "commented", "user": {"type": "User"}}}
        out = self.precheck("pull_request_review", review, threads=[thread])
        self.assertEqual(out["needs_triage"], "true")
        # An approval can carry `triage:` replies too; it starts triage only for a pending decision.
        approved = {"pull_request": {"number": 14}, "review": {"id": 8, "state": "approved", "user": {"type": "User"}}}
        self.assertEqual(self.precheck("pull_request_review", approved, threads=[thread])["needs_triage"], "true")
        untriaged = self.thread("B", self.comment(3, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."))
        self.assertEqual(self.precheck("pull_request_review", approved, threads=[untriaged])["needs_triage"], "false")
        self.assertEqual(self.precheck("pull_request_review", review, threads=[untriaged])["needs_triage"], "true")
        # Answered (linked) by the run that took the lock at 01:05, though asked after it: no second run.
        answer = self.comment(10, self.TRIAGE, "2026-12-08T01:20:00Z",
                              "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER)
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], dict(explain, databaseId=9), answer]
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")
        answer["body"] = "💬 **Explained:** ..." + self.FOOTER
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        # A legacy answer can't be tied to the question: it waits on a fresh decision, not on triage (Q2, Q4).
        self.assertEqual(out["needs_triage"], "false")
        # An older `triage: apply` superseded by the answered question stays superseded.
        apply = self.comment(8, self.OWNER, "2026-12-08T01:08:00Z", "triage: apply")
        answer["body"] = "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], apply, dict(explain, databaseId=9), answer]
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")

    def test_precheck_stops_visibly_and_skips_drafts_and_forks(self):
        # SC-003: an incomplete read never reports a clean pre-check; the step fails and starts nothing.
        review = {"pull_request": {"number": 14}, "review": {"id": 7, "state": "commented", "user": {"type": "User"}}}
        thread = self.thread("A", self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."))
        out = self.precheck("pull_request_review", review, threads=[thread], change_head=True)
        self.assertEqual(out["code"], 1)
        self.assertNotIn("needs_triage", out)
        self.assertIn("stable PR head", out["error"])
        for state, reason in [({"draft": True}, "draft"), ({"state": "closed"}, "closed"),
                              ({"head": {"sha": "a" * 40, "repo": {"full_name": "fork/repo"}}}, "fork")]:
            with self.subTest(reason):
                out = self.precheck("pull_request_review", review, threads=[thread], pr_state=state)
                self.assertEqual((out["code"], out["needs_triage"], out["reads"]), (0, "false", []))
                self.assertIn(reason, "\n".join(out["info"]))

    def test_precheck_step_runs_the_trusted_shared_rule(self):
        source = (ROOT / ".github/workflows/sdd-review-triage.md").read_text(encoding="utf-8")
        step = source.split("    - name: Find review threads that need triage\n", 1)[1].split("    - name:", 1)[0]
        self.assertNotIn("github-script", step)
        self.assertIn("set -euo pipefail", step)
        self.assertIn("contents/tooling/ci/$file?ref=$ref", step)
        self.assertIn('python3 -I "$trusted/triage_sweep.py" --precheck', step)
        self.assertNotRegex(step, r"timelineItems|LabeledEvent|sdd:review-triage")
        imports = set(re.findall(r"^(?:from|import) (\w+)", (ROOT / "tooling/ci/triage_sweep.py").read_text(encoding="utf-8"),
                                 re.M))
        local = {p.stem for p in (ROOT / "tooling/ci").glob("*.py")} & imports
        self.assertLessEqual({f"{name}.py" for name in local | {"triage_sweep"}},
                             set(re.search(r"for file in ([^;]+);", step).group(1).split()))

    def test_a_pasted_bulk_command_is_not_an_inline_instruction(self):
        for command, kind in (("apply E11 E22 @0123456789ab", None),
                              ("reject E11 @0123456789ab -- not applicable", None),
                              ("apply E11 E22 @0123456789a", None),
                              ("apply E11 @not-a-code", None),
                              ("apply E11-E22 @0123456789ab", None),
                              ("apply E11,E22 @0123456789ab", None),
                              ("apply E11, E22", None),
                              ("apply all @0123456789ab", None),
                              ("apply * @0123456789ab", None),
                              ("apply E11 E22", None),
                              ("apply E11 @0123456789ab\ntriage: explain why?", "explain"),
                              ("reject E2E coverage is out of scope", "reject"),
                              ("apply E2 variant from the spec", "apply")):
            with self.subTest(command=command):
                reply = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: " + command)
                t = self.escalated("A", reply)
                expected = str(kind is not None).lower()
                pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}}, [t])
                self.assertEqual(pre["needs_triage"], expected)
                self.assertEqual(self.snapshot([t])["unresolved_threads"][0]["decision"], kind)
                self.assertEqual(self.outputs["run_agent"], expected)
                thread = dict(t, comments=t["comments"]["nodes"])
                decision = triage_sweep.finding_state(thread, lambda _: True).decision
                self.assertEqual(decision and decision.url, reply["url"] if kind else None)
                self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True)[1],
                                 ["A"] if kind in (None, "explain") else [])
                if kind == "explain":
                    self.assertTrue(self.snapshot([t])["explain_only"])
                    answer = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z",
                                          "💬 **Explained** ([question](u#discussion_r3)): why" + self.FOOTER)
                    answered = self.escalated("A", reply, answer)
                    pre = self.precheck("pull_request_review", {"pull_request": {"number": 14}},
                                        [answered], ["2026-12-08T01:00:00Z"])
                    self.assertEqual(pre["needs_triage"], "false")

    def test_precheck_counts_decisions_before_triage_replies_and_in_resolved_threads(self):
        review = {"pull_request": {"number": 14}, "review": {"id": 7, "state": "commented", "user": {"type": "User"}}}
        approved = {"pull_request": {"number": 14}, "review": {"id": 8, "state": "approved", "user": {"type": "User"}}}
        copilot = {"body": "Bug.", "createdAt": "2026-12-08T00:50:00Z", "author": {"__typename": "Bot", "login": "copilot"}}
        escalation = {"body": "🙋 **Escalated:** pick one." + self.FOOTER, "createdAt": "2026-12-08T01:05:00Z",
                      "author": {"__typename": "Bot", "login": "github-actions"}, "lastEditedAt": None,
                      "isMinimized": False}
        applied = dict(escalation, body="Applied in fix: x." + self.FOOTER, createdAt="2026-12-08T01:20:00Z")

        def thread(resolved, *replies, tid="A"):
            comments = [dict(c, databaseId=i, url=f"https://github.com/octo/repo/pull/14#discussion_r{i}")
                        for i, c in enumerate([copilot, *replies], 1)]
            return dict(self.thread(tid, *comments), isResolved=resolved)

        def reply(body, at="2026-12-08T01:10:00Z"):
            return {"body": body, "createdAt": at, "author": {"__typename": "User", "login": "owner"}}

        def needs(payload, *threads, locks=("2026-12-08T01:00:00Z",)):
            return self.precheck("pull_request_review", payload, threads=list(threads), locks=list(locks))["needs_triage"]

        # #112: an approval starts triage only for a decision, also one posted before triage's first reply.
        self.assertEqual(needs(approved, thread(False, reply("triage: reject No.", "2026-12-08T00:55:00Z"))), "true")
        # #109: a resolved thread waits for triage while a decision has no triage reply after it. A reject in a
        # resolved thread still needs its `Not applied` reply (P283b Q7, Q10).
        self.assertEqual(needs(approved, thread(True, escalation, reply("triage: apply"))), "true")
        self.assertEqual(needs(review, thread(True, escalation, reply("triage: reject No."))), "true")
        self.assertEqual(needs(review, thread(True, escalation, reply("triage: apply"), applied),
                               locks=("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z")), "false")
        self.assertEqual(needs(review, thread(True), thread(True, escalation, tid="B")), "false")

class NotifyTest(unittest.TestCase):
    BOT = {"login": "github-actions[bot]"}

    def comment(self, at, user=None, **marker):
        kind = marker.pop("kind", "waiting:sdd:needs-input")
        return {"user": user or self.BOT, "created_at": at, "body": f"🔔 @a\n\n{notify.marker(kind, **marker)}"}

    def waiting_post(self, threads, ids="PRRT_11,PRRT_22", *, permission="write", recipients=True):
        """Capture a due post and replay its marker. A repeat must not even fetch the threads."""
        env = {"GITHUB_REPOSITORY": decisions.REPO, "GITHUB_SERVER_URL": "https://github.com",
               "SDD_MAINTAINERS": "bob alice" if recipients else "github-actions", "BLOCKED_USERS": ""}
        args = ["waiting", "--number", "14", "--label", "sdd:needs-input", "--phase", "sdd:clarify",
                "--awaiting-human", "--round", "round1", "--requester", "alice" if recipients else "",
                "--threads", ids, "--escalated", "4"]
        sweep = decisions.sweep
        comments = []
        with patch.dict(os.environ, env), redirect_stdout(StringIO()), \
                patch.object(notify, "gh_list", side_effect=[[], comments, [], comments]), \
                patch.object(notify, "post") as post, patch.object(time, "sleep", side_effect=AssertionError), \
                patch.object(sweep, "fetch_threads", side_effect=[threads]) as fetch, \
                patch.object(sweep, "fetch_pr", return_value=decisions.PR), \
                patch.object(sweep, "gh_text", return_value=json.dumps({"permission": permission})), \
                patch.object(sweep, "run_gh", side_effect=AssertionError("unexpected sweep write")):
            self.assertEqual(notify.main(args), 0)
            if not ids or not recipients:
                fetch.assert_not_called()
            if not recipients:
                post.assert_not_called()
                return
            post.assert_called_once()
            repo, number, body = post.call_args.args
            self.assertEqual((repo, number), (decisions.REPO, "14"))
            self.assertTrue(body.startswith("🔔 @alice @bob:"))
            self.assertIn("The clarify questions", body)
            self.assertTrue(body.endswith(notify.marker("waiting:sdd:needs-input", round="round1", threads=ids)))
            comments.append({"user": self.BOT, "created_at": decisions.at(12), "body": body})
            self.assertEqual(notify.main(args), 0)
            post.assert_called_once()
            return body

    def test_waiting_posts_current_and_mixed_choices_only_when_due(self):
        threads = [decisions.thread(i) for i in (11, 22, 33)]
        body = self.waiting_post(threads, "PRRT_11,PRRT_22,PRRT_33")
        self.assertEqual(body.count("reviewer · undecided"), 3)
        self.assertIn("reply in each thread with `triage: apply`", body)
        self.waiting_post(threads, recipients=False)

        owner = {"__typename": "User", "login": "owner"}
        threads[1]["comments"] += [
            dict(decisions.reply(77, "triage: apply", 4, owner), url=decisions.PR_URL + "#discussion_r77"),
            decisions.reply(302, decisions.blocked(root=22) + decisions.FOOTER, 6)]
        threads[0]["comments"].append(
            dict(decisions.reply(78, "triage: apply", 5, owner), url=decisions.PR_URL + "#discussion_r78"))
        body = self.waiting_post(threads)
        self.assertIn("2 escalated review threads.", body)
        self.assertIn("#discussion_r11) · reviewer · awaiting triage · **No reply needed**", body)
        self.assertIn("#discussion_r22) · reviewer · blocked fix · reply `triage: apply` after the fix lands", body)
        self.assertNotIn("E33", body)

    def test_waiting_keeps_verified_links_when_a_permission_read_fails(self):
        threads = [decisions.thread(i) for i in (11, 22)]
        owner = {"__typename": "User", "login": "owner"}
        threads[0]["comments"].append(
            dict(decisions.reply(77, "triage: apply", 4, owner), url=decisions.PR_URL + "#discussion_r77"))
        body = self.waiting_post(threads, permission=None)
        for root in (11, 22):
            self.assertIn(f"#discussion_r{root}) · reviewer · check current status", body)
        self.assertIn("`triage: explain <question>`", body)

    def test_waiting_count_only_unreadable_and_oversized_threads_keep_inline_help(self):
        many = [decisions.thread(i) for i in range(1, 901)]
        for ids, threads, count in (("", [], 4), ("PRRT_11", subprocess.TimeoutExpired("gh", 1), 1),
                                    (",".join(t["id"] for t in many), many, len(many))):
            with self.subTest(count=count):
                body = self.waiting_post(threads, ids)
                self.assertLessEqual(len(body.encode()), 65536)
                self.assertIn(f"{count} escalated review thread", body)
                self.assertIn("escalated conversations", body)
                self.assertIn("`triage: reject <reason>`", body)
                self.assertNotIn("#discussion_r", body)

    def test_waiting_only_review_reads_are_optional(self):
        args = ["waiting", "--number", "14", "--label", "sdd:needs-input", "--requester", "alice",
                "--threads", "PRRT_11"]
        failure = subprocess.CalledProcessError(1, ["gh"])
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": decisions.REPO}), redirect_stdout(StringIO()), \
                patch.object(notify, "gh_list", side_effect=[failure, [], []]), \
                patch.object(decisions.sweep, "fetch_threads", side_effect=failure) as fetch, \
                patch.object(notify, "post", side_effect=failure) as post:
            with self.assertRaises(subprocess.CalledProcessError):
                notify.main(args)
            fetch.assert_not_called()
            post.assert_not_called()
            with self.assertRaises(subprocess.CalledProcessError):
                notify.main(args)
            post.assert_called_once()
            self.assertIn("`triage: apply`", post.call_args.args[2])

    def test_waiting_bounds_enrichment_reads_by_one_deadline_and_still_posts(self):
        args = ["waiting", "--number", "14", "--label", "sdd:needs-input", "--requester", "alice",
                "--threads", "PRRT_11"]
        sweep = decisions.sweep
        for seconds in (60, 0):
            timeouts = []

            def stall(cmd, **kwargs):
                timeouts.append(kwargs.get("timeout"))
                raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout") or 0)

            with self.subTest(seconds=seconds), patch.dict(os.environ, {"GITHUB_REPOSITORY": decisions.REPO}), \
                    redirect_stdout(StringIO()), patch.object(notify, "ENRICH_SECONDS", seconds), \
                    patch.object(notify, "gh_list", side_effect=[[], []]), \
                    patch.object(subprocess, "run", side_effect=stall), patch.object(notify, "post") as post:
                self.assertEqual(notify.main(args), 0)
                post.assert_called_once()
                self.assertIn("`triage: apply`", post.call_args.args[2])
                self.assertNotIn("#discussion_r", post.call_args.args[2])
                self.assertEqual(len(timeouts), 1 if seconds else 0)
                self.assertTrue(all(0 < t <= seconds for t in timeouts))
                self.assertIsNone(sweep.remaining_read_time())

    def test_maintainers_from_the_variable_or_codeowners(self):
        self.assertEqual(notify.maintainers("@alice, bob  org/team bob github-actions[bot]", ""), ["alice", "bob"])
        codeowners = "# owners\n/.github/ @alice @org/team\n/tooling/ @Alice dev@example.com @carol # x\n"
        self.assertEqual(notify.maintainers("", codeowners), ["alice", "carol"])
        self.assertEqual(notify.unique_people(["Copilot", "", "dave", "Dave"]), ["dave"])

    def test_notifies_once_per_question_round_and_per_new_escalation(self):
        kind = "waiting:sdd:needs-input"
        cleared = {"event": "unlabeled", "label": {"name": "sdd:needs-input"}, "created_at": "2026-12-07T10:00:00Z"}
        since = notify.latest([cleared], notify.label_removed("sdd:needs-input"))
        posted = [self.comment("2026-12-07T09:00:00Z", round="sdd:clarify|1"),
                  self.comment("2026-12-07T11:00:00Z", round="sdd:clarify|2", threads="T1,T2")]
        prior = notify.earlier(posted, kind, since)
        self.assertEqual(prior, [{"round": "sdd:clarify|2", "threads": "T1,T2"}])
        self.assertFalse(notify.something_new(prior, True, "sdd:clarify|2", ["T1"]))
        self.assertTrue(notify.something_new(prior, True, "sdd:clarify|3", []), "a new question round")
        self.assertTrue(notify.something_new(prior, False, "", ["T1", "T3"]), "a newly escalated thread")
        self.assertTrue(notify.something_new([], False, "", []))
        # Keys compare the way markers store them (quotes and spaces dropped).
        stored = notify.earlier([self.comment("2026-12-07T11:00:00Z", round='sdd:clarify|"2"')], kind, "")
        self.assertFalse(notify.something_new(stored, True, 'sdd:clarify|"2"', []))
        # Markers from anyone else, and before the label was cleared, don't count.
        forged = self.comment("2026-12-07T12:00:00Z", user={"login": "someone"}, round="sdd:clarify|3")
        self.assertEqual(notify.earlier([forged, posted[0]], kind, since), [])
        # An intake round also starts when the ready label is added again.
        again = {"event": "labeled", "label": {"name": "sdd:ready"}, "created_at": "2026-12-07T12:00:00Z"}
        self.assertEqual(notify.latest([again], notify.label_removed("sdd:needs-info", "sdd:ready")), again["created_at"])

    def test_decision_notification_uses_the_actual_presentation(self):
        for phase in ("sdd:specify", "sdd:clarify", "sdd:plan", "sdd:analyze"):
            with self.subTest(phase=phase):
                reason, = notify.waiting_reasons(phase, True, 0, False)
                self.assertIn("presentation ID", reason)
                self.assertIn("status block", reason)
                self.assertNotIn("`@copilot Q1:", reason)

    def test_reasons_say_how_to_answer(self):
        self.assertEqual(notify.waiting_reasons("sdd:implement", False, 0, False), [])
        approval = " ".join(notify.waiting_reasons("sdd:approval", True, 2, False, "https://h/o/r/blob/HEAD/"))
        self.assertIn("`@copilot approve`", approval)
        self.assertIn("(https://h/o/r/blob/HEAD/docs/process.md#6-analyze-loop-and-approval-human)", approval)
        self.assertIn("2 escalated review thread(s)", approval)
        # The approval hint names the implementing agent's model, at high effort: its display name, lowercased
        # with dashes, is the profile's model ID.
        profile = (ROOT / ".github/agents/sdd-developer.agent.md").read_text(encoding="utf-8")
        model = re.search(r"\A---\n(?:.*\n)*?model:\s*(\S+)\n", profile).group(1)
        hint = re.search(r"choose (.+?) and High in the comment box's model picker", approval)
        self.assertIsNotNone(hint)
        self.assertEqual(hint.group(1).lower().replace(" ", "-"), model)
        self.assertNotIn("model picker", " ".join(notify.waiting_reasons("sdd:clarify", True, 0, False)))

    def test_manual_intake_assignment_asks_for_the_agent_model_and_effort(self):
        for agent in ("sdd-developer", "idea-assessor"):
            with self.subTest(agent=agent):
                profile = (ROOT / f".github/agents/{agent}.agent.md").read_text(encoding="utf-8")
                model = re.search(r"\A---\n(?:.*\n)*?model:\s*(\S+)\n", profile).group(1)
                reasons = notify.waiting_reasons("", False, 0, False, "https://h/o/r/blob/HEAD/", agent)
                self.assertEqual(len(reasons), 1)
                ask = re.fullmatch(
                    rf"Ready: assign Copilot from the issue \(\*\*Assign\*\* → \*\*Copilot\*\*\) with the `{agent}` "
                    r"agent, (.+?), and High \(\[how\]\(https://h/o/r/blob/HEAD/docs/setup\.md#intake-assignment\)\)",
                    reasons[0])
                self.assertIsNotNone(ask)
                # The model's display name, lowercased with dashes, is the profile's model ID.
                self.assertEqual(ask.group(1).lower().replace(" ", "-"), model)
        self.assertEqual(notify.waiting_reasons("", False, 0, False), [])

    def test_intakes_hand_assignment_to_a_person_when_manual(self):
        for intake, ready, phase, agent in (("sdd-intake", "sdd:ready", "sdd:specify", "sdd-developer"),
                                            ("assess-intake", "assess:ready", "assess:running", "idea-assessor")):
            with self.subTest(intake=intake):
                source = (ROOT / f".github/workflows/{intake}.md").read_text(encoding="utf-8")
                block = source.split("  assign-to-agent:\n", 1)[1].split("\n---\n", 1)[0]
                self.assertIn("    staged: ${{ vars.SDD_INTAKE_ASSIGN == 'manual' }}\n", block)
                # One normalized value (Actions compares case-insensitively) for the prompt, `staged`, and the
                # notify job's case-sensitive shell check.
                normalized = "SDD_INTAKE_ASSIGN: ${{ vars.SDD_INTAKE_ASSIGN == 'manual' && 'manual' || 'auto' }}\n"
                self.assertIn(f"\n  {normalized}", source)
                self.assertIn(f"\n      {normalized}", source)
                self.assertNotIn("${{ vars.SDD_INTAKE_ASSIGN }}", source)
                self.assertIn(
                    f"""elif [ "${{SDD_INTAKE_ASSIGN}}" = manual ] && grep -qx '{phase}' <<<"${{labels}}"; then\n"""
                    f"""            python3 tooling/ci/notify.py waiting --number "${{ISSUE}}" --label {ready} \\\n"""
                    f"""              --round-label {ready} --requester "${{REQUESTER}}" --assign {agent}\n""", source)
                prompt = source.split("\n---\n", 1)[1]
                branches = prompt.split("{{#if env.SDD_INTAKE_ASSIGN == 'manual'}}", 1)[1].split("{{/if}}", 1)[0]
                manual, auto = branches.split("{{#else}}")
                self.assertIn("don't call `assign_to_agent`", manual)
                self.assertIn("Assign Copilot to the issue with `assign_to_agent`", auto)
                lock = (ROOT / f".github/workflows/{intake}.lock.yml").read_text(encoding="utf-8")
                self.assertIn(r'\"staged\":\"${{ vars.SDD_INTAKE_ASSIGN == ' + "'manual'" + r' }}\"', lock)
        self.assertIn("assessment", notify.waiting_reasons("assess:approval", True, 0, False)[0])
        body = notify.waiting_body(["alice", "bob"], ["x"], "sdd:needs-input", "sdd:approval| |x", ["T1"])
        self.assertTrue(body.startswith("🔔 @alice @bob:"))
        self.assertIn("<!-- sdd-notify:waiting:sdd:needs-input round=sdd:approval||x threads=T1 -->", body)
        many = [f"user{i}" for i in range(15)]
        self.assertTrue(all(f"@{p} " in notify.ready_body(many) or f"@{p}:" in notify.ready_body(many) for p in many))

    def test_requester_falls_back_when_the_issue_is_unreadable(self):
        def gh(*args, **kwargs):
            if args[:2] == ("api", "repos/o/r/issues/999"):
                raise subprocess.CalledProcessError(1, args)
            return json.dumps({"user": {"login": "issue-author"}})

        with patch.object(notify, "gh", side_effect=gh), redirect_stdout(StringIO()):
            ns = lambda issue: type("A", (), {"issue": issue, "requester": "pr-author"})()
            self.assertEqual(notify.requester_of("o/r", ns("999")), "pr-author")
            self.assertEqual(notify.requester_of("o/r", ns("7")), "issue-author")
            self.assertEqual(notify.requester_of("o/r", ns("")), "pr-author")

    def test_ready_requests_reviews_and_mentions_once_per_ready_round(self):
        made = []

        def run(team="alice bob", ref="copilot/x", draft=False, events=(), reviews=(), comments=()):
            made.clear()
            pr = {"draft": draft, "state": "open", "user": {"login": "alice"}, "head": {"ref": ref},
                  "created_at": "2026-12-07T08:00:00Z"}
            lists = {"/events": events, "/reviews": reviews, "/comments": comments}

            def gh(*args, **kwargs):
                made.append(args)
                return json.dumps(pr if args[:2] == ("api", "repos/o/r/pulls/7") else {"user": {"login": "carol"}})

            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team}), \
                    patch.object(notify, "gh", side_effect=gh), \
                    patch.object(notify, "gh_list", side_effect=lambda path: list(next(
                        v for k, v in lists.items() if k in path))), \
                    redirect_stdout(StringIO()):
                notify.main(["ready", "--number", "7", "--requester", "alice", "--issue", "3"])
            return [c for c in made if c[:2] == ("pr", "edit")], [c for c in made if c[:3] == ("api", "--method", "POST")]

        requested, posted = run()
        self.assertEqual(requested, [("pr", "edit", "7", "--repo", "o/r", "--add-reviewer", "bob")])
        self.assertEqual(len(posted), 1)
        # Already asked since it became ready: no second request; already mentioned: no second comment.
        asked = {"event": "review_requested", "requested_reviewer": {"login": "bob"}, "created_at": "2026-12-07T09:00:00Z"}
        mentioned = self.comment("2026-12-07T09:00:00Z", kind="ready")
        self.assertEqual(run(events=[asked], comments=[mentioned]), ([], []))
        # Back to draft and ready again: a new round.
        ready = {"event": "ready_for_review", "created_at": "2026-12-07T10:00:00Z"}
        requested, posted = run(events=[asked, ready], comments=[mentioned])
        self.assertEqual((len(requested), len(posted)), (1, 1))
        # A sole maintainer who is also the author (Copilot works with their token) gets the mention.
        self.assertEqual([len(x) for x in run(team="alice")], [0, 1])
        # People's own pull requests and drafts get no comment.
        self.assertEqual(run(team="alice", ref="feature"), ([], []))
        self.assertEqual(run(draft=True), ([], []))


if __name__ == "__main__":
    unittest.main()
