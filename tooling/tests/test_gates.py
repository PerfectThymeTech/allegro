import hashlib
import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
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
status_block = load("status_block", ROOT / "tooling/ci/status_block.py")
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
    path.write_text("# Constitution\n\n### I. Tests first\n", encoding="utf-8", newline="\n")
    return path


def commit_design(directory):
    commit = ("-c", "user.name=Fixture", "-c", "user.email=t@example.com",
              "commit", "--no-gpg-sign", "-qm", "Approve design")
    write_constitution(directory.parent.parent)
    for args in (("init", "-q"), ("add", "specs", CONSTITUTION), commit):
        subprocess.run(["git", *args], cwd=directory.parent.parent, check=True, capture_output=True)


def assess_request(directory, ordinal=None):
    """convergence.py's request for an eligible pass over the fixture's committed code, with every field that ledgers
    from before #528 and #535 have."""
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


class GatesLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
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
        with (self.dir / "spec.md").open("a", encoding="utf-8") as spec:
            spec.write("FR-001 [NEEDS CLARIFICATION: auth?]\n")
        code, output = run("check", "--feature-dir", str(self.dir), "--require", "merge")
        self.assertEqual(code, 1)
        self.assertIn("NEEDS CLARIFICATION", output)

    def test_each_unfinished_gate_or_open_question_blocks_the_merge(self):
        (self.dir / "tasks.md").write_text("- [x] T001 done\n", encoding="utf-8")
        (self.dir / "decision.md").write_text("- **Verdict**: go\n", encoding="utf-8")
        feature = dict(pair.split("=") for pair in PASSED)
        assessment = {"kind": "assess", "intake": "done", "research": "done", "define": "done", "shape": "done",
                      "decide": "done", "verdict": "go", "approval": "approved", "awaiting": "none"}
        questions = self.dir / "questions.md"
        for ledger, gate_names in ((feature, ("clarify", "plan", "tasks", "analyze", "approval", "implement", "converge")),
                                   (assessment, ("intake", "research", "define", "shape", "decide", "approval"))):
            self.assertEqual(gates.merge_problems(self.dir, ledger), [])
            for name in gate_names:
                with self.subTest(name):
                    problem, = gates.merge_problems(self.dir, dict(ledger, **{name: "pending"}))
                    self.assertIn(f"`{name}` is `pending`", problem)
            problem, = gates.merge_problems(self.dir, dict(ledger, awaiting="human"))
            self.assertIn("awaiting human", problem)
            questions.write_text("---\nstatus: open\n---\n## Q1: x\n", encoding="utf-8")
            problem, = gates.merge_problems(self.dir, ledger)
            self.assertIn("open questions", problem)
            questions.unlink()
        (self.dir / "decision.md").unlink()
        self.assertIn("decision.md is missing", gates.merge_problems(self.dir, assessment)[0])

    def write_tasks(self, open_in_phase_two=13):
        lines = ["# Tasks", "", "## Format: `[ID] [P?] [Story] Description`", "", "## Phase 1: Setup", "",
                 "- [X] T001 Create the project", "- [x] T002 [P] Configure linting", "", "## Phase 2: User Story 1", ""]
        lines += [f"- [ ] T{n:03d} [US1] Task {n}" for n in range(3, 3 + open_in_phase_two)]
        lines += ["", "## Phase 3: Polish", "", f"- [ ] T{3 + open_in_phase_two:03d} Update the docs", ""]
        (self.dir / "tasks.md").write_text("\n".join(lines), encoding="utf-8")

    def test_progress_names_the_next_task_and_its_phase_without_a_limit(self):
        self.write_tasks()
        progress = json.loads(run("progress", "--feature-dir", str(self.dir), "--format", "json")[1])
        self.assertEqual((progress["done"], progress["total"], progress["next"], progress["phase"], progress["phase_open"]),
                         (2, 16, "T003", "Phase 2: User Story 1", 13))
        self.assertEqual(run("progress", "--feature-dir", str(self.dir))[1],
                         'tasks: 2/16 done\nnext: T003 in "Phase 2: User Story 1" (13 open task(s) in this phase)\n')
        (self.dir / "tasks.md").write_text("## Phase 1\n- [X] T001 a\n", encoding="utf-8")
        self.assertIn("1/1 done; none open", run("progress", "--feature-dir", str(self.dir))[1])
        (self.dir / "tasks.md").unlink()
        self.assertEqual(run("progress", "--feature-dir", str(self.dir))[1].strip(), "tasks.md is missing")

    def test_budget_stops_the_session_under_its_reserve(self):
        def budget(minutes, **environ):
            left = gates.session_budget(environ, 1_000_000 + minutes * 60)
            return left.get("minutes_left"), left.get("minutes_total"), left["stop"]

        started = {"SDD_SESSION_START": "1000000"}
        # Copilot's limit wins; without it (or with a bad value), the 59-minute maximum.
        for limit, minutes, expected in (("59", 47, (12, 59, False)), ("59", 48, (11, 59, True)), ("15", 1, (14, 15, False)),
                                         ("", 0, (59, 59, False)), ("soon", 0, (59, 59, False)), ("0", 99, (0, 59, True))):
            with self.subTest(limit=limit, minutes=minutes):
                self.assertEqual(budget(minutes, **started, COPILOT_AGENT_TIMEOUT_MIN=limit), expected)
        # Outside a cloud agent session on GitHub Actions there's no time limit.
        for environ in ({}, {"SDD_SESSION_START": "yesterday"}):
            self.assertFalse(budget(0, **environ)[2])
        with patch.object(gates.time, "time", return_value=1_000_000 + 50 * 60):
            for environ, args, code, text in (({}, (), 0, "no session time limit"),
                                              (started, (), 1, "stop: 9 of 59 minutes left"),
                                              (started, ("--reserve", "5"), 0, "continue: 9 of 59 minutes left (reserve 5)")):
                with self.subTest(environ=environ, args=args), patch.dict(os.environ, environ, clear=True):
                    self.assertEqual(run("budget", "--feature-dir", str(self.dir), *args)[0], code)
                    self.assertIn(text, run("budget", *args)[1])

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
                                                "now: log the pause, push once, and refresh the "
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

    def test_installed_gates_script_matches_source(self):
        installed = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"
        self.assertTrue(installed.read_bytes() == GATES_PATH.read_bytes(),
                        "installed gates.py differs from its source; run Spec Kit sync")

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
            for command in ("get", "status"):
                with self.subTest(command=command):
                    result = subprocess.run([sys.executable, str(GATES_PATH), command, "--feature-dir", str(feature)],
                                            cwd=self.tmp.name, capture_output=True, text=True)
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
        # The ledger can wait on a person without any open question. Only the label shows that.
        (self.feature / "questions.md").write_text("---\ngate: clarify\nround: 3\nstatus: answered\n---\n", encoding="utf-8")
        nothing = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertEqual((nothing["awaiting_human"], nothing["waiting_round"], nothing["needs_input"]), (False, "", True))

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

    def test_queue_checks_accept_only_the_exact_combination_of_their_members(self):
        def git(*args):
            return subprocess.check_output(["git", *args], text=True).strip()

        def commit(parent, move=False, **lines):
            git("checkout", "-q", "--detach", parent)
            text = Path("shared").read_text() if Path("shared").exists() else "a\nb\nc\nd\ne\nf\ng\n"
            for old, new in lines.items():
                text = text.replace(f"{old}\n", f"{new}\n")
            Path("shared").write_text(text)
            if move:
                git("mv", "old", "new")
            git("add", "-A")
            git("commit", "-qm", "change")
            return git("rev-parse", "HEAD")

        def entry(position, head, combined):
            return {"position": position, "headCommit": {"oid": combined}, "pullRequest": {
                "number": position, "headRefOid": head, "baseRefName": "main"}}

        def verify(base, group, *entries, branch="main", number=None, head=None):
            git("checkout", "-q", "--detach", group)
            queue = [item if isinstance(item, dict) else entry(i, *item) for i, item in enumerate(entries, 1)]
            members = sdd_gates.queue_members(queue, base, group, branch, number or len(entries), head or entries[-1][0])
            return {member: sorted(files) for member, files in members.items()}

        for name, value in (("user.name", "Fixture"), ("user.email", "fixture@example.com"),
                            ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            git("config", name, value)
        Path("old").write_text("moved\n")
        git("add", "old")
        git("commit", "-q", "-m", "root")
        fork = commit("HEAD")
        base = commit(fork, a="main")
        one, two = commit(fork, d="one"), commit(fork, move=True, g="two")
        first = commit(base, d="one")
        second = commit(first, move=True, g="two")

        # All three changed the same file. GitHub's base for a later entry is the entry ahead of it.
        self.assertEqual(verify(base, first, (one, first)), {one: ["shared"]})
        self.assertEqual(verify(first, second, (one, first), (two, second)),
                         {one: ["shared"], two: ["new", "old", "shared"]})
        # The entry ahead has merged since, so the base left the queue.
        self.assertEqual(verify(first, second, (two, second)), {two: ["new", "old", "shared"]})
        # Two earlier entries touch the same place: the first one no longer merges on top of both (allegro#430).
        gap = commit(base, e="")
        near, below, last = commit(gap, d="d\nnear"), commit(gap, f="below\n\nf"), commit(gap, g="last")
        queued = commit(commit(gap, b="main"), d="d\nnear")
        behind = commit(queued, f="below\n\nf")
        group = commit(behind, g="last")
        self.assertEqual(verify(behind, group, (near, queued), (below, behind), (last, group)),
                         dict.fromkeys((near, below, last), ["shared"]))
        ahead, own = entry(1, one, first), entry(2, two, second)
        for name, entries in (("no entries", []), ("an entry ahead is missing", [own]), ("own entry is missing", [ahead]),
                              ("repeated entry", [ahead, ahead, own]), ("another head", [ahead, entry(2, one, second)]),
                              ("another commit", [ahead, entry(2, two, first)]), ("gap", [ahead, {**own, "position": 3}])):
            with self.subTest(name), self.assertRaises(ValueError):
                verify(first, second, *entries, number=2, head=two)
        with self.assertRaisesRegex(ValueError, "membership"):
            verify(base, first, (one, first), branch="release")
        with self.assertRaisesRegex(ValueError, "unverified merge-group base"):
            verify(two, first, (one, first))
        extra = commit(first, b="nobody")
        with self.assertRaisesRegex(ValueError, "combined tree"):
            verify(base, extra, (one, extra))
        conflict = commit(fork, a="other")
        with self.assertRaisesRegex(ValueError, "merge cleanly"):
            verify(base, first, (conflict, first))

    def test_the_queue_counts_the_same_changes_as_the_pull_requests_own_run(self):
        """#397: the branch still has a squash-merged feature, and the group's commit hides a change that the base has, too."""
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", *args], check=True,
                                  capture_output=True, text=True).stdout.strip()

        def commit(text, *directories):
            Path("shared.py").write_text(text, encoding="utf-8")
            git("add", "--", "shared.py", *directories)
            git("commit", "-q", "-m", "x")
            return git("rev-parse", "HEAD")

        fork = commit("a\n1\n2\n3\nb\n")
        shutil.copytree(self.feature, "specs/005-other")
        commit("a\n1\n2\n3\nb\n", "specs/005-other")
        own = commit("A\n1\n2\n3\nb\n", "specs/007-login")
        git("checkout", "-q", fork)
        git("checkout", own, "--", "specs/005-other")
        base = commit("A\n1\n2\n3\nB\n", "specs/005-other")
        group = git("commit-tree", git("merge-tree", "--write-tree", base, own), "-p", base, "-m", "x")
        self.assertEqual(git("diff", "--name-only", base, group, "--", "shared.py"), "")
        env = {"GITHUB_EVENT_NAME": "merge_group", "HEAD_SHA": group, "BASE_SHA": base, "APPROVAL_HISTORY": own,
               "QUEUE_ENTRIES": "entries.json", "QUEUE_PR": "14", "QUEUE_BASE_REF": "main"}
        Path("entries.json").write_text("[]", encoding="utf-8")
        member = sdd_gates._changed(fork, own)
        with patch.dict(os.environ, env), patch.object(sdd_gates, "queue_members", return_value={own: member}), \
                patch.object(sdd_gates, "evaluate", side_effect=InterruptedError) as evaluate, \
                self.assertRaises(InterruptedError):
            sdd_gates.main()
        self.assertEqual(evaluate.call_args.args[0],
                         ["shared.py", *(p for p in member if p.startswith("specs/007-login/"))])

    def test_earlier_exemption_only_skips_its_own_ledger_after_attribution(self):
        env = {"GITHUB_EVENT_NAME": "merge_group", "HEAD_SHA": "c" * 40, "BASE_SHA": "b" * 40,
               "QUEUE_ENTRIES": "entries.json", "QUEUE_PR": "2", "QUEUE_BASE_REF": "main",
               "APPROVAL_HISTORY": "a" * 40, "EXEMPT": "false", "IS_DRAFT": "false"}
        for labels, expected in ((["sdd:exempt"], 0), ([], 1)):
            earlier = {"headRefOid": "d" * 40, "labels": {"nodes": [{"name": name} for name in labels]}}
            Path("entries.json").write_text(json.dumps([{"pullRequest": earlier}]))
            members = {"d" * 40: ["specs/007-login/spec.md"], "a" * 40: ["docs/new.md"]}
            with patch.dict(os.environ, env, clear=True), redirect_stdout(StringIO()), \
                    patch.object(sdd_gates, "still_different", side_effect=lambda paths, *_: paths), \
                    patch.object(sdd_gates, "queue_members", return_value=members) as verify:
                self.assertEqual(sdd_gates.main(), expected)
                verify.assert_called_once()

    def test_a_commit_that_is_on_the_base_branch_by_now_is_not_part_of_the_pull_request(self):
        """GitHub's stored base predates a commit that the branch merged before it landed (#364)."""
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", *args], check=True,
                                  capture_output=True, text=True).stdout.strip()

        def commit(*paths):
            git("add", "--", *paths)
            git("commit", "-q", "-m", "x")
            return git("rev-parse", "HEAD")

        def check(tip, **changes):
            git("update-ref", *(["refs/remotes/origin/main", tip] if tip else ["-d", "refs/remotes/origin/main"]))
            env = {**os.environ, "GITHUB_EVENT_NAME": "workflow_dispatch", "BASE_SHA": stored, "BASE_REF": "main",
                   "HEAD_SHA": head, "IS_DRAFT": "true", **changes}
            env = {k: v for k, v in env.items() if v and k not in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "APPROVAL_HISTORY")}
            with patch.dict(os.environ, env, clear=True), redirect_stdout(StringIO()) as out:
                return sdd_gates.main(), out.getvalue(), os.environ["BASE_SHA"]

        stored = commit(".specify")
        shutil.copytree(self.feature, "specs/005-landed")
        landed = commit("specs/005-landed")
        head = commit("specs/007-login")
        two = "exactly one feature directory; found specs/005-landed, specs/007-login"
        code, out, _ = check(stored)
        self.assertEqual((code, two in out), (1, True), out)
        self.assertEqual(check(landed)[0::2], (0, landed), "gates.py reads the same base")
        code, out, _ = check("")
        self.assertEqual((code, "::error::Can't read the current commit of `main`" in out), (1, True), out)
        self.assertIn(two, check(landed, BASE_REF="")[1], "an older workflow copy names no branch")
        Path("entries.json").write_text("[]", encoding="utf-8")
        with patch.object(sdd_gates, "queue_members", side_effect=ValueError("stop")) as queue, \
                redirect_stderr(StringIO()):
            check(landed, GITHUB_EVENT_NAME="merge_group", QUEUE_ENTRIES="entries.json", QUEUE_BASE_REF="main", QUEUE_PR="7")
        self.assertEqual(queue.call_args.args[1], stored, "the merge queue keeps its own base")

        # The status block counts the same files, also in a clone that is behind GitHub.
        for tip, base in ((landed, landed), (stored, stored)):
            git("update-ref", "refs/remotes/origin/main", tip)
            self.assertEqual(status_block.current_base({"ref": "main", "sha": stored}), base)
        self.assertEqual(status_block.current_base({"ref": "main", "sha": landed}), landed)

    def test_a_feature_can_build_on_another_open_pull_request(self):
        """#397: the other feature's unchanged directory is a note in a draft and blocks a ready pull request."""
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", *args], check=True,
                                  capture_output=True, text=True).stdout.strip()

        def commit(*paths):
            git("add", "--", *paths)
            git("commit", "-q", "-m", "x")
            return git("rev-parse", "HEAD")

        def check(tip, *expected, ok, base=None, listed=True, **changes):
            git("update-ref", "refs/remotes/origin/main", base or main)
            head = git("rev-parse", "HEAD")
            pulls = [{"number": 14, "body": "Closes #7", "head": {"sha": head}},
                     {"number": 12, "body": "Closes #5", "head": {"sha": tip}}]
            env = {**os.environ, "GITHUB_EVENT_NAME": "workflow_dispatch", "BASE_SHA": main, "BASE_REF": "main",
                   "HEAD_SHA": head, "IS_DRAFT": "true", "PR_BODY": "Closes #7", "QUEUE_PR": "14",
                   "GITHUB_REPOSITORY": "o/r", **changes}
            env = {k: v for k, v in env.items() if k not in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "APPROVAL_HISTORY")}
            with patch.dict(os.environ, env, clear=True), redirect_stdout(StringIO()) as out, \
                    patch.object(sdd_gates.auto_continue, "gh_pages", return_value=[pulls],
                                 side_effect=None if listed else OSError("offline")):
                self.assertEqual(sdd_gates.main(), int(not ok), out.getvalue())
                paths = sdd_gates.changed_files(base or main, head)
                shown = status_block.builds_on(paths, "7", "o/r", "14", base or main, head)
            self.assertEqual(shown, [12] if "Merge #12 first" in out.getvalue() else [], "the status block says the same")
            for text in expected:
                self.assertIn(text, out.getvalue())
            return out.getvalue()

        first, two = "Merge #12 first", "exactly one feature directory; found specs/005-other, specs/007-login"
        main = commit(".specify")
        shutil.copytree(self.feature, "specs/005-other")
        Path("src").mkdir()
        inherited = Path("src/other.py")
        inherited.write_text("value = 1\n", encoding="utf-8")
        built_on = commit("specs/005-other", str(inherited))
        check(built_on, first, ok=True)  # Before the session wrote its own spec.
        Path("src/login.py").write_text("value = 2\n", encoding="utf-8")
        commit("src/login.py")
        check(built_on, first, "Behavior changes without a feature spec: `src/login.py`.", ok=False)
        inherited.write_text("value = 3\n", encoding="utf-8")
        commit(str(inherited))
        check(built_on, first, "Behavior changes without a feature spec: `src/login.py`, `src/other.py`.", ok=False)
        commit("specs/007-login")
        self.assertIn("specs/007-login", check(built_on, first, ok=True))
        check(built_on, first, ok=False, IS_DRAFT="false")
        check("e" * 40, "Can't tell whether `specs/005-other`", ok=True)
        check(built_on, "Can't tell whether `specs/005-other`", ok=False, listed=False, IS_DRAFT="false")
        check(main, two, ok=False)  # The other branch doesn't have this directory.

        squashed = git("commit-tree", f"{built_on}^{{tree}}", "-p", main, "-m", "x")
        self.assertNotIn("specs/005-other", check(main, base=squashed, ok=True))

        Path("specs/005-other/plan.md").write_text("Changed here", encoding="utf-8")
        commit("specs/005-other")
        check(built_on, two, ok=False)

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
        next_step = (". One is requested automatically once every finding is closed and Copilot isn't working. If that "
                     "doesn't happen, re-request a review from Copilot; this check refreshes when it finishes.")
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
        save(reviews, review("github-actions[bot]", "2026-12-20T09:00:00Z"), review())
        check(reviewed)
        save(reviews, review(), review(at="2026-12-20T11:00:00Z", state="CHANGES_REQUESTED"))
        check(reviewed, f"{required}a Copilot review requests changes; it blocks until Copilot approves or a person "
                        f"dismisses it{next_step}")
        save(reviews, review(), review(at="2026-12-20T11:00:00Z", state="CHANGES_REQUESTED"),
            review(at="2026-12-20T12:00:00Z", state="APPROVED"))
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
        footer = ("**Verdict:** Changes requested\n<!-- gh-aw-agentic-workflow: SDD spec-conformance review, "
                  "workflow_id: sdd-spec-review, run: u -->")
        spec = [review("github-actions[bot]", f"2026-12-20T09:0{n}:00Z", body=footer) for n in range(2)]
        save(reviews, *spec, review(commit_id=late))
        check(late, says="Both automatic spec-conformance reviews are used, and code changed since")
        save(reviews, spec[0], review(commit_id=late))
        check(late)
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
                  APPROVAL_HISTORY=own, BASE_SHA=ahead)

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

    def test_assessment_pull_requests_hold_evidence_for_one_referenced_assessment(self):
        a, b = self.make_assessment(), self.make_assessment("043-other")
        self.assertEqual(sdd_gates.referenced_issues("Refs #42 and part of #3"), {42, 3})
        draft = sdd_gates.evaluate([f"{a}/intake.md", f"{a}/gates.md"], draft=True, exempt=False, references={42})
        self.assertEqual((draft["ok"], draft["label"], draft["issue"]), (True, "assess:running", "42"))
        self.assertIn("assess:approval", draft["phase_labels"])
        for files, changes, ok in (([], {}, True), ([], {"existed_before": lambda d: True}, True),
                                   ([], {"draft": False}, False),
                                   ([], {"references": set()}, False),
                                   ([], {"references": {9}, "existed_before": lambda d: True}, False),
                                   (["src/app.py"], {}, False), (["tooling/ci/helper.py"], {}, False),
                                   ([".github/workflows/other.yml"], {}, False), (["specs/007-login/spec.md"], {}, False),
                                   ([f"{b}/intake.md"], {"references": {42, 43}}, False)):
            with self.subTest(files=files, changes=changes):
                options = {"draft": True, "exempt": False, "closes": set(), "references": {42},
                           "existed_before": lambda d: False, **changes}
                self.assertEqual(sdd_gates.evaluate([f"{a}/intake.md", *files], **options)["ok"], ok)

    def test_waiting_round_uses_assessment_fields_and_defaults(self):
        directory = self.make_assessment()
        Path(directory, "gates.md").write_text(
            "---\nkind: assess\nissue: 42\nawaiting: human\nverdict: go\n---\n", encoding="utf-8")
        result = sdd_gates.evaluate([f"{directory}/decision.md"], draft=True, exempt=False, references={42})
        self.assertEqual(result["issue"], "42")
        self.assertEqual((result["awaiting_human"], result["waiting_round"]), (False, ""), "nothing to answer")
        Path(directory, "questions.md").write_text("---\nstatus: open\n---\n", encoding="utf-8")
        result = sdd_gates.evaluate([f"{directory}/decision.md"], draft=True, exempt=False, references={42})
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
        self.assertEqual(self.WORKFLOW.count("HARNESS: ${{ steps.harness.outputs.dir }}"), 6)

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
        self.addCleanup(self.tmp.cleanup)
        self.enterContext(chdir(self.tmp.name))
        subprocess.run(["git", "init", "-q"], check=True, capture_output=True)
        gate_script = copy_gate_extension(Path(self.tmp.name), ROOT / "tooling/speckit/extensions/agentic")
        self.enterContext(patch.object(gates, "__file__", str(gate_script)))
        self.dir = Path(self.tmp.name) / ".specify" / "assessments" / "042-offline-sync"
        run("init", "--feature-dir", str(self.dir), "--kind", "assess")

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
    """Every `uses:` needs a full commit SHA with a version comment; what can't be read safely is rejected."""

    PIN = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"

    def refs(self, text):
        return [ref for _, ref, _ in pins.problems_in(text)]

    def test_block_keys_need_a_sha_and_a_version_comment(self):
        main = "actions/checkout@main"
        for text, expected in [
                ("steps:\n  - uses: actions/checkout@v7\n  - uses: owner/repo/sub@main\n",
                 ["actions/checkout@v7", "owner/repo/sub@main"]),
                (f"- uses: {self.PIN}\n", [self.PIN]),
                (f"- uses: {self.PIN} # v7.0.1\n", []),
                (f"- uses: ./.github/actions/x\n- uses: docker://alpine@sha256:{'a' * 64}\n- uses: docker://alpine:3\n",
                 ["docker://alpine:3"]),
                (f'- "uses": {main}\n', [main]),
                (f"- 'uses': {self.PIN} # v7.0.1\n", []),
                # A key after a script, or beside it, is checked again.
                (f"- run: |\n    echo hi\n\n- uses: {main}\n- {{uses: {main}}}\n", [main, f"- {{uses: {main}}}"]),
                (f"- run: |\n    echo\n  uses: {main}\n", [main]),
                (f"args:\n  - |\n    uses: text\n  - uses: {main}\n", [main]),
                (f"- name: a:|\n  uses: {main}\n", [main])]:
            with self.subTest(text=text):
                self.assertEqual(self.refs(text), expected)

    def test_other_ways_to_write_the_key_fail_closed(self):
        main = "actions/checkout@main"
        lines = [f"- {{uses: {main}}}", f"- {{uses: {self.PIN}}} # v7.0.1", f"steps: [uses: {main}]", f'- {{"uses": {main}}}',
                 f'- {{"uses":"{main}"}}', f'- {{"\\x75ses":"{main}"}}', f"- &step uses: {main}",
                 # Quotes, comments and apostrophes in front of the key don't hide it.
                 f"- {{name: 'a # b', uses: {main}}}", f'- {{name: "a \\" # b", uses: {main}}}',
                 f"- {{name: 'it''s # here', uses: {main}}}", f"- {{name: Don't skip pins, uses: {main}}}",
                 # Neither do anchors and tags (#112).
                 f'- &checkout {{"uses": "{main}"}}', f"- !!map {{'uses': {main}}}", f'- &a !!map {{"uses":"{main}"}}',
                 f'steps: &s [{{"uses": "{main}"}}]', f'- !<tag:yaml.org,2002:map> {{"uses":"{main}"}}']
        lines += [f"- {{name: {name}, uses: {self.PIN}}} # v1.0.0"
                  for name in ("release-'candidate", 'release-"candidate', 'ready? "candidate', "release:'candidate")]
        for key in (r'"us\x65s"', r'"us\u0065s"', r'"us\U00000065s"', r'"\x75\u0073\U00000065s"'):
            lines += [f"- {key}: {self.PIN} # v1.0.0", f"- {{{key}: {self.PIN}}} # v1.0.0"]
        for line in lines:
            with self.subTest(line=line):
                self.assertEqual(self.refs(line + "\n"), [line])

    def test_text_that_mentions_the_key_is_not_a_key(self):
        for text in ("  # uses: actions/checkout@main", "- run: |\n    echo 'uses: is a key'\n    uses: not a key either",
                     "- run: echo ok # uses: example", "- run: >-\n    see {uses: x}", "- run: echo uses:x",
                     '- {"name": "Check uses: pinning", "run": "echo ok"}', "- name: Don't use: old pins\n  run: echo ok",
                     "- run: echo '{\"uses\":\"example\"}'", "- run: curl -d {'uses':x} example",
                     r'- name: "Text with us\u0065s: in it"', r'- with: {"us\\u0065s": literal}',
                     r'- with: {"Text with us\u0065s: in it": literal}', '- name: &n "Check uses: pinning"',
                     'name: !<tag:yaml.org,2002:str> "Check uses: pinning"',
                     'names: [!<tag:yaml.org,2002:str> "Check uses: pinning", "Build"]'):
            with self.subTest(text=text):
                self.assertEqual(self.refs(text + "\n"), [])


class AuthorGateTest(unittest.TestCase):
    def event(self, association, login="someone", number=7):
        return {"issue": {"number": number, "author_association": association, "user": {"login": login}}}

    def comment(self, login, association):
        return {"user": {"login": login}, "author_association": association}

    def test_only_maintainers_and_automation_may_have_written_the_issue_and_its_comments(self):
        for login, association, allowed in (("someone", "OWNER", True), ("someone", "MEMBER", True),
                                            ("someone", "COLLABORATOR", True), ("github-actions[bot]", "NONE", True),
                                            *(("stranger", name, False) for name in ("NONE", "FIRST_TIMER", "CONTRIBUTOR",
                                              "FIRST_TIME_CONTRIBUTOR", "MANNEQUIN", None))):
            comments = [self.comment("maintainer", "OWNER"), self.comment(login, association)]
            for source, result in (("issue", author_gate.plan(self.event(association, login), "sdd:ready")),
                                   ("comments", author_gate.plan_comments(7, "sdd:ready", comments, locked_here=True))):
                with self.subTest(source=source, login=login, association=association):
                    verdict, reason, commands = result
                    self.assertEqual(verdict, allowed)
                    if allowed:
                        self.assertEqual(commands, [])
                    else:
                        self.assertIn("@stranger", reason)
                        self.assertEqual(commands[0], ["issue", "edit", "7", "--repo", "{repo}", "--remove-label", "sdd:ready"])
                        self.assertEqual(commands[1][:5], ["issue", "comment", "7", "--repo", "{repo}"])
        agents = [self.comment("Copilot", "NONE"), self.comment("copilot-swe-agent", "NONE")]
        self.assertEqual(author_gate.plan_comments(7, "sdd:ready", agents, locked_here=True)[::2], (True, []))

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

    def test_a_refusal_names_every_outsider_and_unlocks_only_what_the_gate_locked(self):
        comments = [self.comment("stranger", "NONE"), self.comment("stranger", "NONE"), self.comment("drive-by", "CONTRIBUTOR")]
        _, _, commands = author_gate.plan_comments(7, "sdd:ready", comments, locked_here=True)
        self.assertIn("@drive-by, @stranger", commands[1][-1])
        self.assertEqual(commands[2], ["api", "-X", "DELETE", "repos/{repo}/issues/7/lock", "--silent"])
        self.assertEqual(len(author_gate.plan_comments(7, "sdd:ready", comments, locked_here=False)[2]), 2)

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

    def restart(self, pulls, left=()):
        """Run the gate for issue 7. Returns its output and its gh calls, each with the token it used."""
        calls = []

        def gh(args, env=None, **kwargs):
            calls.append((" ".join(args[1:]), (env or os.environ)["GH_TOKEN"]))
            answer = pulls if args[1:3] == ["pr", "list"] else {"assignees": [{"login": login} for login in left]}
            return subprocess.CompletedProcess(args, 0, json.dumps(answer), "")

        with tempfile.TemporaryDirectory() as tmp:
            event_path, output_path = Path(tmp, "event.json"), Path(tmp, "output")
            event_path.write_text(json.dumps(self.event("OWNER")), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(event_path), "GITHUB_OUTPUT": str(output_path), "GITHUB_REPOSITORY": "octo/repo",
                   "LABEL": "sdd:ready", "DRY_RUN": "", "GH_TOKEN": "workflow", "ASSIGN_TOKEN": "owner"}
            with patch.dict(os.environ, env), patch.object(author_gate, "fetch_comments", return_value=[]), \
                    patch.object(author_gate.subprocess, "run", side_effect=gh), redirect_stdout(StringIO()):
                self.assertEqual(author_gate.main(), 0)
            return output_path.read_text(encoding="utf-8"), calls

    def pull(self, branch="copilot/count", body="", closes=("octo/repo", 7), fork=False):
        return {"url": "https://github.com/octo/repo/pull/9", "headRefName": branch, "body": body, "isCrossRepository": fork,
                "closingIssuesReferences": [{"url": "https://github.com/{}/issues/{}".format(*closes)}] if closes else []}

    def test_copilot_is_taken_off_the_issue_so_that_a_new_assignment_starts_a_session(self):
        """#507: assigning Copilot again changed nothing, and the intake still announced a start."""
        for pulls in ([], [self.pull(fork=True)], [self.pull(branch="someone/count")], [self.pull(closes=("octo/other", 7))],
                      [self.pull(closes=("octo/repo", 17))], [self.pull(body="Refs #70", closes=None)]):
            with self.subTest(pulls=pulls):
                output, calls = self.restart(pulls, left=["someone"])
                self.assertEqual(output, "allowed=true\n")
                self.assertEqual(calls[-1], ("api -X DELETE repos/octo/repo/issues/7/assignees -f "
                                             "assignees[]=copilot-swe-agent[bot]", "owner"))
        with self.assertRaisesRegex(SystemExit, "still assigned"):
            self.restart([], left=["someone", "Copilot"])

    def test_an_open_pull_request_of_copilot_is_linked_instead_of_a_new_start(self):
        for pull in (self.pull(), self.pull(body="Refs #7\r\n\r\nAn assessment.", closes=None)):
            with self.subTest(pull=pull):
                output, calls = self.restart([pull])
                self.assertEqual(output, "allowed=false\n")
                self.assertIn(("issue edit 7 --repo octo/repo --remove-label sdd:ready", "workflow"), calls)
                self.assertIn(pull["url"], calls[-1][0])
                self.assertFalse([call for call, _ in calls if "/assignees" in call])

    @unittest.skipIf(os.name == "nt", "runs the workflow's Bash step")
    def test_the_intakes_announce_a_start_only_after_a_real_assignment(self):
        for intake, running in (("sdd-intake", "sdd:specify"), ("assess-intake", "assess:running")):
            source = (ROOT / f".github/workflows/{intake}.md").read_text(encoding="utf-8")
            step = source.split("      - name: Say what happens next\n        run: |\n", 1)[1].split("\nsafe-outputs:", 1)[0]
            for assigned in ("issue:7:copilot", ""):
                with self.subTest(intake=intake, assigned=assigned), tempfile.TemporaryDirectory() as tmp:
                    gh = Path(tmp, "gh")
                    gh.write_text(f'#!/bin/bash\n[ "$2" = view ] && echo {running} || cat > "{tmp}/comment"\n', encoding="utf-8")
                    gh.chmod(0o755)
                    subprocess.run(["bash", "-c", textwrap.dedent(step)], check=True, timeout=60, stdout=subprocess.DEVNULL, env={
                        **os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "ISSUE": "7", "ASSIGNED": assigned,
                        "GITHUB_REPOSITORY": "octo/repo", "REQUESTER": "someone", "SDD_INTAKE_ASSIGN": "auto"})
                    comment = Path(tmp, "comment")
                    self.assertEqual(comment.exists(), bool(assigned))
                    if assigned:
                        self.assertTrue(comment.read_text(encoding="utf-8").startswith("Copilot is starting"))


class TriageSweepTest(unittest.TestCase):
    HEAD = "a" * 40
    REVIEW_AT = "2026-12-05T21:29:06Z"
    COPILOT = {"login": "Copilot", "type": "Bot"}

    def pr(self, **extra):
        repo = {"full_name": "octo/repo"}
        pr = {"number": 14, "state": "open", "draft": False, "labels": [], "assignees": [],
              "created_at": "2026-12-05T16:00:00Z",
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

    def plan(self, pr=None, timeline=None, threads=None, runs=(), writers=("requester", "maintainer"), reviews=()):
        threads = [self.thread()] if threads is None else threads
        return triage_sweep.plan(pr or self.pr(), self.timeline() if timeline is None else timeline,
                                 lambda: threads, lambda: list(runs), lambda login: login in writers,
                                 lambda: list(reviews))

    @staticmethod
    def waits_for_triage(thread, writers=("requester", "maintainer")):
        """Whether a person's decision in the thread still waits for triage to carry it out."""
        return triage_sweep.finding_state(thread, lambda login: login in writers).state == "follow"

    FOOTER = ("<!-- gh-aw-agentic-workflow: SDD review triage, engine: copilot, id: 1, "
              "workflow_id: sdd-review-triage, run: https://example.test/run -->")
    # A round took the lock at 21:45 and escalated the Copilot thread at 21:50.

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

    def test_waits_only_for_a_spec_review_that_still_starts_a_round(self):
        review = {"event": "pull_request", "status": "in_progress", "created_at": "2026-12-05T21:27:00Z",
                  "actor": {"login": "maintainer", "type": "User"}}
        bot = {"login": "github-actions[bot]", "type": "Bot"}
        round_ = {"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T21:28:30Z", "status": "completed"}
        for why, reviews, runs, action in (
                ("running", [review], [], "wait"),
                ("queued, started by the sweep", [dict(review, status="queued", event="workflow_dispatch", actor=bot)], [], "wait"),
                ("an earlier round", [review], [dict(round_, created_at="2026-12-05T21:20:00Z")], "wait"),
                ("ended", [dict(review, status="completed")], [], "dispatch"),
                ("its round started before Copilot's review", [review], [round_], "dispatch"),
                ("refused: no write access", [dict(review, actor={"login": "reader", "type": "User"})], [], "dispatch"),
                ("refused: started by an app", [dict(review, actor=bot)], [], "dispatch")):
            with self.subTest(why):
                self.assertEqual(self.plan(runs=runs, reviews=reviews)[0], action)

    def test_the_sweep_waits_for_an_old_queued_spec_review_of_this_pull_request(self):
        requested = dict(self.timeline()[0], actor={"login": "maintainer", "type": "User"})
        for suffix, status, started in (("PR #14", "queued", 0), ("PR #14", "completed", 1),
                                         ("other label", "queued", 1), ("PR #15", "queued", 1)):
            with self.subTest(suffix=suffix, status=status), patch.object(triage_sweep, "datetime", wraps=datetime) as clock:
                clock.now.return_value = datetime(2026, 12, 5, 21, 35, tzinfo=timezone.utc)
                run = {"display_title": f"SDD spec-conformance review: {suffix}", "event": "pull_request",
                       "status": status, "head_branch": "feature/x", "created_at": "2026-12-05T17:00:00Z",
                       "actor": {"login": "maintainer", "type": "User"}}
                calls, out = self.run_reopen([], [self.thread()], timeline=[requested, self.timeline()[1]],
                                             dispatched=[[]], reviews=[run])
                self.assertEqual(len(calls), started)
                self.assertEqual("PR #14: wait: 1 Copilot thread(s) wait for the running spec-conformance review" in out,
                                 not started)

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

    def escalation(self, at="2026-12-05T21:50:00Z"):
        return self.triaged(at, "🙋 **Escalated:** needs a person.")

    def resolved_escalation(self, *replies, by="Copilot"):
        thread = self.thread("copilot-pull-request-reviewer", True, self.escalation(), *replies)
        return dict(thread, id="T1", resolvedBy={"login": by})

    def run_reopen(self, argv, threads, env=None, labels=(), fail=None, timeline=None,
                   gates_pages=None, live_head=HEAD, failed_read=None, dispatched=None,
                   triage_runs=(), live_changes=None, recent=(), reviews=()):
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

        def gh_pages(path):
            if "/sdd-spec-review.lock.yml/runs?" in path:
                since = path.split("created=%3E%3D", 1)[1].split("&", 1)[0]
                return [{"workflow_runs": [run for run in reviews if run["created_at"] >= since]}]
            if "/sdd-review-triage.lock.yml/runs?" in path:
                return [{"workflow_runs": list(triage_runs)}]
            return json.loads(gh_text(["api", "--paginate", "--slurp", path]))

        with patch.object(triage_sweep.os, "environ", environ), patch.object(triage_sweep.sys, "argv", ["x", *argv]), \
                redirect_stdout(StringIO()) as out, \
                patch.object(triage_sweep, "gh_text", side_effect=gh_text), \
                patch.object(triage_sweep, "_review_head", return_value=self.HEAD), \
                patch.object(triage_sweep, "fetch_threads", return_value=threads), \
                patch.object(triage_sweep, "fetch_timeline",
                             return_value=self.timeline() if timeline is None else timeline), \
                patch.object(triage_sweep, "fetch_triage_runs", return_value=list(triage_runs)), \
                patch.object(triage_sweep, "gh_pages", side_effect=gh_pages), \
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

    def test_a_left_over_lock_is_removed_and_its_red_gates_rerun_once(self):
        locked = {"labels": ["sdd:review-triage"], "timeline": self.timeline()[:1]}
        remove = ["api", "-X", "DELETE", "repos/octo/repo/issues/14/labels/sdd:review-triage", "--silent"]
        rerun = ["run", "rerun", "7", "--repo", "octo/repo"]

        def gates(started):
            return [{"workflow_runs": [{"id": 7, "event": "pull_request", "status": "completed", "conclusion": "failure",
                                        "created_at": "2026-12-05T22:00:00Z", "run_started_at": started}]}]

        judged_locked = gates("2026-12-05T22:00:00Z")
        ended = {"id": 5, "display_title": "SDD review triage: PR #14", "status": "completed", "conclusion": "cancelled",
                 "event": "workflow_dispatch", "created_at": "2026-12-05T21:40:00Z"}
        # Another round of this pull request still runs or waits; one of another pull request doesn't count.
        for status in ("queued", "in_progress", "pending"):
            calls, _ = self.run_reopen([], [], gates_pages=judged_locked, triage_runs=[ended, dict(ended, status=status)], **locked)
            self.assertEqual(calls, [], status)
        other = dict(ended, status="in_progress", display_title="SDD review triage: PR #15")
        calls, _ = self.run_reopen([], [], gates_pages=judged_locked, triage_runs=[ended, other], **locked)
        self.assertEqual(calls, [remove, rerun])
        # Later sweeps see the removal in the timeline: they repeat a run from before it, but not the rerun.
        removed = [*self.timeline()[:1], {"event": "unlabeled", "created_at": "2026-12-05T22:10:00Z",
                                          "label": {"name": "sdd:review-triage"}}]
        self.assertEqual(self.run_reopen([], [], gates_pages=judged_locked, timeline=removed)[0], [rerun])
        self.assertEqual(self.run_reopen([], [], gates_pages=gates("2026-12-05T22:10:05Z"), timeline=removed)[0], [])
        # A failed removal keeps the pull request locked for this sweep.
        calls, out = self.run_reopen([], [self.thread()], gates_pages=judged_locked, triage_runs=[ended], fail="DELETE", **locked)
        self.assertEqual(calls, [])
        self.assertIn("::warning::PR #14: couldn't check or remove a left-over `sdd:review-triage`: HTTP 502", out)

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

    def test_sweep_prefers_rerunning_a_failed_or_cancelled_pr_run(self):
        def run(run_id, event, conclusion, timestamp):
            return {"id": run_id, "event": event, "status": "completed", "conclusion": conclusion,
                    "created_at": f"2026-12-05T20:{timestamp}:00Z", "run_started_at": f"2026-12-05T20:{timestamp}:00Z"}

        for conclusion, event in (("failure", "pull_request"), ("cancelled", "pull_request_review")):
            with self.subTest(conclusion=conclusion, event=event):
                pages = [{"workflow_runs": [run(3, "workflow_dispatch", "cancelled", "10"),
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

    def test_gates_count_mode_writes_its_outputs(self):
        threads = [dict(self.thread("copilot-pull-request-reviewer", False, self.escalation()), id="T9"),
                   dict(self.thread(), id="T8")]
        calls, out = self.run_reopen(["--count-review-threads"], threads, live_head="a" * 40)
        self.assertEqual(calls, [])
        self.assertIn("untriaged=1\n", out)
        self.assertIn("unresolved=2\nescalated=1\nescalated_ids=T9\n", out)
        threads[0].update(isResolved=True, resolvedBy={"login": "maintainer", "databaseId": 1})
        self.assertIn("unresolved=1\nescalated=0\nescalated_ids=\n",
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

    def test_only_a_review_after_the_request_and_the_run_ends_the_wait(self):
        # A stale first poll shows only the previous request (21:27) and its review (21:29:06).
        def request(at, reviewer=self.COPILOT):
            return {"event": "review_requested", "created_at": f"2026-12-05T21:{at}Z", "requested_reviewer": reviewer}

        def review(at):
            return {"event": "reviewed", "submitted_at": f"2026-12-05T21:{at}Z", "user": self.COPILOT}

        person, created = request("45:00", {"login": "a-person"}), "2026-12-05T21:50:05Z"
        new = self.timeline(request("50:02"), review("53:00"))
        for why, timeline, not_before, landed in (
                ("reviewed", self.timeline(), "", True),
                ("requested again", self.timeline(request("40:00"), person), "", False),
                ("no request seen yet", self.timeline()[1:], "", False),
                ("only Copilot's request counts", self.timeline(request("40:00"), person, review("42:00")), "", True),
                ("reviewed before this run", self.timeline(), created, False),
                ("requested, not reviewed since", self.timeline(request("50:02")), created, False),
                ("requested and reviewed just before this run", self.timeline(request("49:40"), review("49:55")), created, False),
                ("reviewed since", new, created, True),
                ("run created long after its request", new, "2026-12-05T21:51:30Z", True)):
            with self.subTest(why):
                self.assertEqual(triage_sweep.review_landed(timeline, not_before), landed)
        polls = iter([self.timeline(), self.timeline(request("50:02")), new])
        with patch.object(triage_sweep.time, "monotonic", return_value=0), \
                patch.object(triage_sweep.time, "sleep") as sleep:
            self.assertTrue(triage_sweep.wait_for_review(lambda remaining: next(polls), sleep, not_before=created))
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [20, 20])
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

    def test_review_wait_stops_when_the_pull_request_becomes_a_draft_or_closes_without_a_read_every_poll(self):
        for event, change in (("converted_to_draft", {"draft": True}), ("closed", {"state": "closed"})):
            clock, reads = [0], []

            def live(remaining):
                reads.append(remaining)
                return self.pr(**(change if clock[0] >= 40 else {}))

            with self.subTest(event), patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]):
                self.assertIsNone(triage_sweep.wait_for_review(
                    lambda remaining: [] if clock[0] < 40 else [{"event": event}],
                    lambda s: clock.__setitem__(0, clock[0] + s), timeout=60, load_pr=live))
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

    def test_a_review_without_findings_reruns_the_newest_blocking_gates_run_of_each_event_once(self):
        first, newer = copilot_review("10:00:00"), copilot_review("11:00:00")
        others = [gates_run(1, "09:01:00", "success"), gates_run(0, "09:01:00", "failure"),
                  gates_run(6, "09:09:00", event="workflow_dispatch"),
                  gates_run(7, "09:09:00", "failure", event="pull_request_review", actor={"login": "Copilot"})]

        def runs(*rerun):
            """The newest run of each event blocks; `rerun` failed again after the first review, which keeps its
            creation time."""
            return [*others, *(gates_run(n, f"10:0{n}:00" if n in rerun else f"09:0{n}:00", conclusion, event=event,
                                         created_at=f"2026-12-20T09:0{n}:00Z")
                               for n, event, conclusion in ((3, "pull_request_review", "cancelled"), (2, "pull_request", "failure")))]

        for label, timeline, listed, expected, options in (
                ("no review yet", [], runs(), None, {}),
                ("the review run first", [first], runs(), 3, {}),
                ("next sweep", [first], runs(3), 2, {}),
                ("a repeated failure waits for a new review", [first], runs(2, 3), None, {}),
                ("new review", [first, newer], runs(2, 3), 3, {}),
                ("draft", [first], runs(), None, {"draft": True}),
                ("moved head", [first], runs(), None, {"live": "b" * 40}),
                ("gates still run", [first], [*runs(), gates_run(8, "10:00:01", None, status="in_progress")], None, {}),
                ("held", [first], [gates_run(1, "09:01:00", "action_required")], None, {}),
                ("nothing blocks", [first], others, None, {}),
                ("no runs", [first], [], None, {})):
            with self.subTest(label):
                self.assertEqual(self.sweep(timeline, listed, **options),
                                 [["run", "rerun", str(expected), "--repo", decisions.REPO]] if expected else [])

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


class DashboardScheduleTest(unittest.TestCase):
    def test_lists_only_current_schedules_whose_last_run_failed(self):
        """#499: allegro's nightly check failed for 12 nights, and nobody heard of it."""
        for tool in ("bash", "jq"):
            if not shutil.which(tool):
                self.assertNotEqual(os.environ.get("GITHUB_ACTIONS"), "true", f"{tool} is required in CI")
                self.skipTest(f"{tool} is not installed")
        source = (ROOT / ".github/workflows/sdd-dashboard.md").read_text(encoding="utf-8")
        step = source.split("  - name: Find scheduled workflows whose last run failed\n", 1)[1].split("\nsafe-outputs:", 1)[0]
        script = textwrap.dedent(step.split("    run: |\n", 1)[1])
        good, failed, cancelled = "success", "failure", "cancelled"
        cases = {"red.yml": [failed, cancelled, failed, good, failed], "cut.yaml": [cancelled], "green.yml": [good, failed],
                 "full.yml": [failed] * 100, "new.yml": [], "off.yml": [failed], "removed.yml": [failed], "unreadable.yml": None}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            for name, runs in cases.items():
                cron = "    # - cron: '0 3 * * *'\n" if name == "removed.yml" else "    - cron: '0 3 * * *'\n"
                (root / ".github/workflows" / name).write_text("on:\n  schedule:\n" + cron, encoding="utf-8")
                if runs is None:
                    continue
                (root / name).write_text(json.dumps({"state": "disabled_manually" if name == "off.yml" else "active"}))
                (root / f"{name}-runs").write_text(json.dumps({"workflow_runs": [
                    {"name": name.split(".")[0], "html_url": f"https://run/{day}", "conclusion": conclusion,
                     "created_at": f"2026-12-{max(29 - day, 1):02}T03:00:00Z"} for day, conclusion in enumerate(runs)]}))
            (root / "gh").write_text('#!/bin/bash\npath="${2%%\\?*}"\npath="${path#repos/octo/repo/actions/workflows/}"\n'
                                     f'cat "{root.as_posix()}/${{path//\\//-}}"\n', encoding="utf-8", newline="\n")
            (root / "gh").chmod(0o755)
            script = script.replace("/tmp/gh-aw", f"{root.as_posix()}/out")
            result = subprocess.run(["bash", "-c", script], cwd=root, capture_output=True, text=True, timeout=60, env={
                **os.environ, "PATH": f"{root}{os.pathsep}{os.environ['PATH']}", "GITHUB_REPOSITORY": "octo/repo",
                "DEFAULT_BRANCH": "main"})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted((root / "out/scheduled.txt").read_text(encoding="utf-8").splitlines()), [
                "- [cut](https://run/0): cancelled, no good run since 2026-12-29",
                "- [full](https://run/0): failed, no good run since at least 2026-12-01",
                "- [red](https://run/0): failed, no good run since 2026-12-27",
                "- `unreadable.yml`: its runs couldn't be read"])


class SpecReviewThreadTest(unittest.TestCase):
    """A spec review that requests changes always leaves a review thread for SDD gates and triage (#175)."""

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

    def start_triage(self, *pages, inline=(), threads=(), fail="", state="OPEN", report=None):
        """Run the steps of the start_triage job, or with `report` (its environment) only the last one; return the
        exit code, the posted comments and the `gh` calls."""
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
  "api --paginate repos/octo/repo/pulls/14/comments?per_page=100"*) jq -r "$filter" comments.json ;;
  "api --method POST repos/octo/repo/pulls/14/comments --input -"*) jq -c . >> posted.json ;;
  "pr view 14 --repo octo/repo --json "*) jq -r "$filter" pull.json ;;
  "workflow run sdd-review-triage.lock.yml "*|"pr comment 14 "*) ;;
  *) echo "unexpected gh call: $*" >&2; exit 1 ;;
esac
'''
        pull = {"state": state, "headRefOid": "a" * 40, "files": [{"path": "code/a file.py"}, {"path": "b.py"}]}
        nodes = [{"isResolved": resolved, "comments": {"nodes": [{"databaseId": root}]}}
                 for root, *_, resolved in threads]
        comments = [{"id": root} for root, *_ in threads]
        comments += [{"id": n, "in_reply_to_id": root} for root, *replies, _ in threads for n in replies]
        found = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": nodes}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            files = {"gh": fake, "sleep": "#!/usr/bin/env bash\n", "threads.json": json.dumps(found), "comments.json": json.dumps(comments), "reviews.json": "\n".join(map(json.dumps, pages)), "inline.json": json.dumps(list(inline)),
                     "pull.json": json.dumps(pull), "posted.json": "", "gh.log": "",
                     **{f"step{i}.sh": script for i, script in enumerate(scripts)}}
            for name, text in files.items():
                Path(tmp, name).write_bytes(text.encode("utf-8"))
            env = dict(os.environ, PATH=os.pathsep.join([tmp, os.path.dirname(jq), os.environ.get("PATH", "")]),
                       GITHUB_REPOSITORY="octo/repo", GITHUB_RUN_ID="77", PR="14", DEFAULT_BRANCH="main",
                       EVENT_ACTOR="owner", AW_CONTEXT="", FAIL=fail, GITHUB_SERVER_URL="https://github.com",
                       AI_LIMIT="5000", RUN_URL="u", **(report or {}))
            # Triage also starts after a failed first step.
            steps = "bash step2.sh" if report else "bash step0.sh; first=$?; bash step1.sh && exit $first"
            result = subprocess.run([bash, "-c", f"chmod +x gh sleep; {steps}"], cwd=tmp,
                                    env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
                                    stdin=subprocess.DEVNULL)
            read = lambda name: Path(tmp, name).read_text(encoding="utf-8").splitlines()
            return result, [json.loads(line) for line in read("posted.json")], read("gh.log")

    def test_on_request_only_the_label_starts_triage(self):
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        # The condition has to be the pre-check job's own, or every event still takes a runner. gh-aw puts it there
        # only while it reads no output of that job.
        job = lock.split("\n  pre_activation:\n", 1)[1].split("\n    runs-on:", 1)[0]
        self.assertIn("github.event_name != 'pull_request_review' || vars.SDD_TRIAGE != 'on-request'", job)
        # A skipped run in the pull request's own group would replace a requested round that waits there.
        self.assertRegex(lock, r"\n  group: sdd-review-triage-.*vars\.SDD_TRIAGE == 'on-request' && format\('-\{0\}', github\.run_id\)")
        spec = (ROOT / ".github/workflows/sdd-spec-review.lock.yml").read_text(encoding="utf-8")
        self.assertRegex(spec, r"- name: Start the SDD review triage\n +if: always\(\) && vars\.SDD_TRIAGE != 'on-request'\n")
        sweep = TriageSweepTest()
        for value, action, text in (("On-Request", "skip", "1 open: fix them, resolve the threads and reply `triage: fixed <commit>`, or add `sdd:re-triage`"),
                                    ("sometimes", "dispatch", "1 waiting for triage: the SDD review triage handles them")):
            with self.subTest(value), patch.dict(os.environ, {"SDD_TRIAGE": value}):
                self.assertEqual(sweep.plan()[0], action)
                self.assertIn(text, sdd_gates.review_problems(False, 1, 0, False)[0], "an open finding still blocks")

    def test_review_workflows_do_not_filter_stacked_pull_requests(self):
        workflows = ROOT / ".github/workflows"
        for workflow in ("sdd-review-triage", "sdd-spec-review"):
            with self.subTest(workflow=workflow, file="source"):
                source = (workflows / f"{workflow}.md").read_text(encoding="utf-8")
                pull_request = source.split("\n  pull_request:\n", 1)[1].split("\n  workflow_dispatch:", 1)[0]
                self.assertRegex(pull_request, r"(?m)^    max-stack: -1$")
            with self.subTest(workflow=workflow, file="lock"):
                lock = (workflows / f"{workflow}.lock.yml").read_text(encoding="utf-8")
                self.assertIsNone(re.search(r"\bgithub\.event\.pull_request\.stack\b", lock),
                                  "compiled workflow gates reviews on stack position")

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
            ("later replies linked", both, [(900, 901, False), (800, 801, 902, False)], None),
            ("later reply in a resolved thread", one, [(900, 901, False), (800, 902, True)], (True, True)),
            ("bare ID", (second, "No deadline, unlike r901"), [(901, False)], (True, True)),
            ("longer ID", (second, f"[No deadline]({self.URL}#discussion_r9010)"), [(901, False)], (True, True)),
            ("unrelated open thread", ("", ""), [(901, False)], (True, True)),
            ("no numbered findings", prose, [(901, False)], (False, False)),
        ):
            with self.subTest(name):
                result, posted, _ = self.start_triage([self.review(change=change)], threads=threads)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([(first in c["body"], second in c["body"]) for c in posted], [expected] if expected else [])

    def test_a_failed_call_fails_the_job_but_triage_still_starts(self):
        for fail in ("/reviews?", "/reviews/5/comments", "graphql", "headRefOid,files", "--method POST"):
            with self.subTest(fail):
                result, _, calls = self.start_triage([self.review()], fail=fail)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len([call for call in calls if call.startswith("workflow run")]), 1)
        result, _, calls = self.start_triage([self.review()], fail="workflow run")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len([call for call in calls if call.startswith("workflow run")]), 3, "retried twice")

    def test_a_run_that_leaves_no_review_says_so_because_no_issue_does(self):
        ours, earlier = self.review(), dict(self.review(run=76, rid=4), commit_id="a" * 40)
        for why, reviews, result, limited, state, expected in (
                ("the agent failed", [earlier], "skipped", "false", "OPEN", "Check the failed step, then add the `sdd:re-review`"),
                ("the daily limit", [], "skipped", "true", "OPEN", "daily limit of 5000 AI credits"),
                ("an incomplete result", [], "success", "false", "OPEN", "Check the failed step"),
                ("someone else quotes this run", [self.review(login="octocat")], "failure", "false", "OPEN", "Check the failed step"),
                ("reviewed", [ours], "success", "false", "OPEN", None),
                ("reviewed, then a later step failed", [ours], "failure", "false", "OPEN", None),
                ("this commit was already reviewed", [earlier], "success", "false", "OPEN", None),
                ("merged meanwhile", [], "failure", "false", "MERGED", None)):
            with self.subTest(why):
                run, _, calls = self.start_triage(reviews, state=state, report={"SAFE_OUTPUTS_RESULT": result, "LIMITED": limited})
                self.assertEqual(run.returncode, 0, run.stderr)
                comments = [c for c in calls if c.startswith("pr comment 14")]
                self.assertEqual(len(comments), 1 if expected else 0)
                if expected:
                    self.assertIn("ended without a review ([run](u))", comments[0])
                    self.assertIn(expected, comments[0])

    def test_triage_also_starts_after_a_failed_or_cancelled_review(self):
        # The sweep leaves Copilot's findings to this job. gh-aw would add that threat detection succeeded.
        lock = (ROOT / ".github/workflows/sdd-spec-review.lock.yml").read_text(encoding="utf-8")
        job = lock.split("\n  start_triage:\n", 1)[1].split("\n    runs-on:", 1)[0]
        self.assertIn("\n    if: always() && (needs.activation.result != 'skipped' || failure() || cancelled())", job)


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

    def evidence(self, runs, jobs):
        script = self.block("      - name: Capture checks before the lock changes SDD gates\n",
                            "\n          PY\n", 10).split("python3 -I - <<'PY'\n", 1)[1]

        def gh(args, **kwargs):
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

    def test_a_check_of_the_pull_request_for_its_head_is_evidence(self):
        head = "a" * 40
        run = {"head_sha": head, "head_repository": {"full_name": "octo/repo"}, "head_branch": "branch",
               "event": "pull_request", "id": 71, "run_attempt": 2, "status": "completed",
               "path": ".github/workflows/ci.yml", "run_started_at": "2026-12-14T19:01:01Z"}
        runs = {"ci.yml": [dict(run, id=70, run_started_at="2026-12-14T19:00:00Z"), run],
                "sdd-gates.yml": [dict(run, id=72, path=".github/workflows/sdd-gates.yml")]}
        harness = {"id": 10, "name": "Harness checks", "status": "completed", "conclusion": "success",
                   "head_sha": head, "run_attempt": 2, "run_id": 71}
        jobs = {"71/attempts/2": [harness, dict(harness, id=11, name="Project checks")],
                "72/attempts/2": [dict(harness, id=12, name="SDD gates", run_id=72, conclusion="failure")]}
        evidence = self.evidence(runs, jobs)
        url = "https://github.com/octo/repo/actions/runs"
        self.assertEqual(evidence, {"head": head, "branch": "branch", "checks": [
            {"name": "Harness checks", "result": "success", "url": f"{url}/71/job/10", "attempt": 2},
            {"name": "Project checks", "result": "success", "url": f"{url}/71/job/11", "attempt": 2},
            {"name": "SDD gates", "result": "failure", "url": f"{url}/72/job/12", "attempt": 2}]})
        self.assertEqual(self.snapshot([self.escalated("A")], evidence=evidence)["evidence"], evidence)
        # CI skips both checks when only specs/ changed since the last green commit; a cancelled run skips them too.
        for job in (harness, jobs["71/attempts/2"][1], jobs["72/attempts/2"][0]):
            job["conclusion"] = "skipped"
        for conclusion, result in (("success", "skipped"), ("cancelled", "unavailable")):
            for listing in runs.values():
                listing[-1]["conclusion"] = conclusion
            self.assertEqual([c["result"] for c in self.evidence(runs, jobs)["checks"]], [result, result, "unavailable"])
        jobs["71/attempts/2"].append(dict(harness, id=13))
        self.assertEqual(self.evidence(runs, jobs)["checks"][0]["result"], "unavailable")

    def test_evidence_never_falls_back_to_an_earlier_green_attempt(self):
        run = {"id": 71, "head_sha": "a" * 40, "head_branch": "branch", "event": "pull_request",
               "head_repository": {"full_name": "octo/repo"}, "path": ".github/workflows/ci.yml",
               "run_attempt": 3, "status": "queued"}
        runs = {"ci.yml": [dict(run, run_attempt=2, status="completed"), run]}
        checks = self.evidence(runs, {"71/attempts/3": []})["checks"]
        self.assertEqual([c["result"] for c in checks], ["pending", "pending", "unavailable"])
        runs["ci.yml"] = [dict(run, status="completed")]
        job = {"name": "Harness checks", "id": 10, "run_id": 71, "run_attempt": 3,
               "status": "completed", "conclusion": "success", "head_sha": "b" * 40}
        checks = self.evidence(runs, {"71/attempts/3": [job]})["checks"]
        self.assertEqual([c["result"] for c in checks], ["stale", "unavailable", "unavailable"])
        runs["ci.yml"] = [dict(run, head_branch="another"), dict(run, pull_requests=[{"number": 15}])]
        self.assertEqual({c["result"] for c in self.evidence(runs, {})["checks"]}, {"unavailable"})

    def test_newer_execution_of_an_older_run_takes_precedence_over_green(self):
        passed = {"id": 71, "head_sha": "a" * 40, "head_branch": "branch", "event": "pull_request",
                  "head_repository": {"full_name": "octo/repo"}, "path": ".github/workflows/ci.yml",
                  "run_attempt": 1, "status": "completed", "run_started_at": "2026-12-14T19:01:00Z"}
        retry = dict(passed, id=70, run_attempt=2, run_started_at="2026-12-14T19:02:00Z")
        job = {"name": "Harness checks", "id": 10, "run_id": 71, "run_attempt": 1, "status": "completed",
               "conclusion": "success", "head_sha": "a" * 40}
        jobs = {"71/attempts/1": [job], "70/attempts/2": []}
        for started in (None, passed["run_started_at"]):
            rows = self.evidence({"ci.yml": [passed, dict(retry, run_started_at=started)]}, jobs)
            self.assertEqual(rows["checks"][0]["result"], "unavailable")
        rows = self.evidence({"ci.yml": [passed, dict(retry, status="queued")]}, jobs)
        self.assertEqual(rows["checks"][0]["result"], "pending")
        jobs["70/attempts/2"] = [dict(job, id=11, run_id=70, run_attempt=2, conclusion="failure")]
        row = self.evidence({"ci.yml": [retry, passed]}, jobs)["checks"][0]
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

    def github(self, threads, *, pages=None, timeline=({"id": 1, "event": "subscribed"},), permission="admin",
               moved=False, partial=False, pr=None, head="a" * 40):
        """A fake `gh` for PR #14, shared by every reader of its review threads; any write fails the test. `moved`
        changes the head after the threads were read; `pages` holds later comment pages by thread and cursor."""
        live = {"number": 14, "state": "open", "draft": False, "labels": [],
                "head": {"sha": head, "ref": "branch", "repo": {"full_name": "octo/repo"}},
                "base": {"repo": {"full_name": "octo/repo"}}, **(pr or {})}
        threads_read = []
        whole = {"hasNextPage": False, "endCursor": None}

        def run(args, **kwargs):
            fields = dict(a.split("=", 1) for a in args if "=" in a)
            path = next((a for a in args if a.startswith("repos/octo/repo/")), "")
            if args[0] == "git":
                return subprocess.CompletedProcess(args, 0, stdout="b" * 40, stderr="")
            if path == "repos/octo/repo/pulls/14":
                sha = "c" * 40 if moved and threads_read else live["head"]["sha"]
                text = sha if "--jq" in args else json.dumps(dict(live, head=dict(live["head"], sha=sha)))
                return subprocess.CompletedProcess(args, 0, stdout=text, stderr="")
            if "/collaborators/" in path:
                login = path.split("/")[-2]
                if login == "former":
                    raise subprocess.CalledProcessError(1, args)
                data = {"permission": permission if login == "owner" else "read"}
            elif path.startswith("repos/octo/repo/issues/14/timeline"):
                data = [] if timeline is None else [list(timeline)]
            elif "id" in fields:
                data = {"data": {"node": {"comments": pages[fields["id"]][fields["after"]]}}}
            elif "reviewThreads" in fields.get("query", ""):
                threads_read.append(True)
                data = {"data": {"repository": {"pullRequest": {
                    "headRefOid": head, "reviewThreads": {"nodes": list(threads), "pageInfo": whole}}}}}
            else:
                raise AssertionError(f"unexpected call: {args}")
            if partial and "graphql" in args:
                data["errors"] = [{"message": "private detail"}]
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps(data), stderr="")
        return patch("subprocess.run", side_effect=run)

    READERS = {"gates": ["--count-review-threads"], "precheck": ["--precheck"], "sweep": [], "publish": ["--verify-decisions"]}

    def read(self, reader, threads, *, env=None, **github):
        """Runs one entry point of triage_sweep.py on the fake GitHub; returns its exit code and log."""
        if reader == "publish":
            github.setdefault("pr", {"labels": [{"name": triage_sweep.LOCK_LABEL}]})
        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "HARNESS_SHA": "b" * 40, "INLINE_GUARDS": json.dumps([{"head": "a" * 40, "branch": "branch"}]), **(env or {})}
        with self.github(threads, **github), patch.dict(os.environ, env, clear=True), \
                patch.object(sys, "argv", ["triage_sweep.py", *self.READERS[reader]]), redirect_stdout(StringIO()) as out:
            code = triage_sweep.main()
        return code, out.getvalue()

    def precheck(self, threads, review="commented", **github):
        """The pre-check's answer to a submitted review, "true" or "false"."""
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp, "event.json")
            event.write_text(json.dumps({"review": {"state": review}}), encoding="utf-8")
            code, log = self.read("precheck", threads, env={"GITHUB_EVENT_NAME": "pull_request_review",
                                                            "GITHUB_EVENT_PATH": str(event)}, **github)
        self.assertEqual(code, 0, log)
        return re.search(r"^needs_triage=(.*)$", log, re.M)[1]

    def rounds(self, *steps):
        """A PR timeline of steps, a minute apart: a commit by its committer, or a round (the list of its commits)."""
        clock, events = itertools.count(), [{"id": 1, "event": "subscribed"}]

        def add(event, **fields):
            at = f"2026-12-07T{(n := next(clock)) // 60:02d}:{n % 60:02d}:00Z"
            events.append({"event": event, "id": 100 + n, "created_at": at, **fields})

        lock = {"label": {"name": triage_sweep.LOCK_LABEL}}
        for step in steps:
            if isinstance(step, list):
                add("labeled", **lock)
            for committer in (step if isinstance(step, list) else [step]):
                add("committed")
                events[-1]["committer"] = {"name": committer, "date": events[-1].pop("created_at")}
            if isinstance(step, list):
                add("unlabeled", **lock)
        return events

    def snapshot(self, threads, rounds=0, evidence=None, *, revision="b" * 40, **github):
        """Runs the thread snapshot step and returns threads.json; its outputs are in self.outputs."""
        # The lock job always captures the PR head first.
        evidence = evidence or {"head": "a" * 40, "branch": "branch"}
        github.setdefault("timeline", self.rounds(*[[]] * rounds))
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
            with patch.dict(os.environ, env), redirect_stdout(self.snapshot_log), \
                    self.github(threads, head=evidence["head"], **github):
                try:
                    exec(compile(script, "snapshot", "exec"), {"__name__": "__main__"})
                except SystemExit:
                    self.assertFalse(outputs.exists() or out.exists(), "a failed read must not start the agent")
                    raise
            self.outputs = dict(line.split("=", 1) for line in outputs.read_text(encoding="utf-8").splitlines())
            return json.loads(out.read_text(encoding="utf-8"))

    def test_every_reader_stops_on_an_incomplete_review_history(self):
        """No count, dispatch, write or "no work" from an incomplete, changed or unverifiable read."""
        def history():
            threads = [self.thread(f"T{i}", self.comment(10 * i, self.COPILOT, "2026-12-08T00:00:01Z", "Bug."),
                                   self.comment(10 * i + 1, self.OWNER, "2026-12-08T00:00:02Z", "triage: apply"),
                                   self.comment(10 * i + 2, self.TRIAGE, "2026-12-08T00:00:03Z", "Applied in fix." + self.FOOTER))
                       for i in (1, 2)]
            nodes, info = threads[1]["comments"]["nodes"], threads[1]["comments"]["pageInfo"]
            threads[1]["comments"] = {"nodes": nodes[:1], "pageInfo": {"hasNextPage": True, "endCursor": "next"}}
            return threads, {"nodes": nodes[1:], "pageInfo": info}

        def comment(index, **change):
            return lambda threads, later: threads[0]["comments"]["nodes"][index].update(change)

        def page(**change):
            return lambda threads, later: later["pageInfo"].update(change)

        event = {"id": 1, "event": "subscribed"}
        cases = [
            ("PR head changed", None, {"moved": True}),
            ("partial review history response", None, {"partial": True}),
            ("missing timeline page", None, {"timeline": None}),
            ("repeated timeline event", None, {"timeline": [event, event]}),
            ("invalid label history", None, {"timeline": [{"event": "labeled"}]}),
            ("invalid review thread", lambda threads, _: threads[0].update(id="T2"), {}),
            ("invalid review comment", comment(1, url=""), {}),
            ("invalid review comment", comment(1, databaseId=None), {}),
            ("invalid review comment", lambda threads, later: later.update(nodes=threads[1]["comments"]["nodes"]), {}),
            ("review thread outside this pull request",
             comment(0, url="https://github.com/octo/repo/pull/15#discussion_r10"), {}),
            ("review thread outside this pull request", comment(0, url="https://github.com/octo/repo/pull/14#issuecomment-10"), {}),
            ("review history out of order", comment(1, createdAt="2026-12-08T00:00:00Z"), {}),
            ("invalid review history time", comment(0, createdAt="2026-12-08T00:00:01.5Z"), {}),
            ("review data unavailable or invalid", comment(0, createdAt="2026-02-30T00:00:01Z"), {}),
            ("review history cursor did not advance", page(hasNextPage=True), {}),
            ("repeated review history cursor", page(hasNextPage=True, endCursor="next"), {}),
            ("missing review history page", lambda _, later: later.update(nodes=[]), {}),
            ("missing triage reply author", comment(2, author=None), {}),
            ("missing triage reply author", comment(2, author={"login": "github-actions"}), {}),
            ("permission unavailable", None, {"permission": None}),
            ("permission unavailable", None, {"permission": "odd\n::notice::x"}),
            ("permission unavailable", comment(1, author={"__typename": "User", "login": "former"}), {}),
        ]
        for reason, change, options in cases:
            for reader in (*self.READERS, "snapshot"):
                threads, later = history()
                if change:
                    change(threads, later)
                options = dict(options, pages={"T2": {"next": later}})
                with self.subTest(reason, reader=reader, options=str(options)[:80]):
                    if reader == "snapshot":
                        with self.assertRaises(SystemExit) as stopped:
                            self.snapshot(threads, **options)
                        log = f"{self.snapshot_log.getvalue()}\n{stopped.exception}"
                    else:
                        code, log = self.read(reader, threads, **options)
                        self.assertEqual(code, 1, log)
                    self.assertIn(f"Review history incomplete: {reason}", log)
                    self.assertIn("refresh the check on a stable PR head", log)
                    self.assertNotRegex(log, r"(?m)^(unresolved|escalated|needs_triage)|no work|skip:|private|::notice"
                                             r"|triage: apply|discussion_r|owner")
                    report, = [json.loads(line.split(": ", 1)[1]) for line in log.splitlines()
                               if line.startswith("Review history: ")]
                    self.assertEqual((report["reader"], report["reason"], report["coverage"]), (reader, reason, "incomplete"))

        # Controls: the same history is complete, also for a denied writer and a root time with an offset.
        for change, options in [(None, {}), (None, {"permission": "read"}), (None, {"permission": "triage"}),
                                (comment(0, createdAt="2026-12-07T19:00:01-05:00"), {})]:
            for reader in ("gates", "precheck", "snapshot"):
                threads, later = history()
                if change:
                    change(threads, later)
                options = dict(options, pages={"T2": {"next": later}})
                with self.subTest("complete", reader=reader):
                    if reader == "snapshot":
                        self.snapshot(threads, revision="private\n::notice::x", **options)
                        log = self.snapshot_log.getvalue()
                    else:
                        code, log = self.read(reader, threads, **options)
                        self.assertEqual(code, 0, log)
                    self.assertNotRegex(log, "private|::notice")
                    report = json.loads(re.search("^Review history: (.*)$", log, re.M)[1])
                    self.assertEqual((report["coverage"], report["reason"], report["head"], report["timeline"]),
                                     ("complete", "", "a" * 40, {"pages": 1, "events": 1}))
                    self.assertEqual(report["revision"], "unknown" if reader == "snapshot" else "b" * 40)

    def test_every_reader_agrees_on_what_a_thread_waits_for(self):
        """The pre-check, the snapshot and SDD gates act on the shared rule (FindingStateTest covers the rule itself)."""
        link = "https://github.com/octo/repo/pull/14#discussion_r"
        escalation = (self.TRIAGE, "🙋 **Escalated:** pick one.")
        apply, explain = (self.OWNER, "triage: apply"), (self.OWNER, "triage: explain why?")
        proof = "Evidence: passed at `bbbbbbbbbbbb`: regression."
        done = (self.TRIAGE, f"Applied in fix.\nDecision E1: [decision]({link}3)\n{proof}")
        answered = (self.TRIAGE, f"💬 **Explained** ([question]({link}3)): because")
        blocked = f"🙋 **Escalated:** blocked\nHandoff E1: [decision]({link}3) on `branch` at `{'a' * 40}`"

        def says(text):
            return [escalation, (self.OWNER, "triage: " + text)]

        # Name, resolved on GitHub, replies -> (state, the decision triage carries out, a person must decide).
        rows = [
            ("untriaged", False, [], ("follow", None, False)),
            ("resolved untriaged", True, [], ("handled", None, False)),
            ("escalated", False, [escalation], ("human", None, True)),
            ("apply", False, [escalation, apply], ("follow", "apply", False)),
            ("reject", False, says("reject Not reachable."), ("follow", "reject", False)),
            ("instructions", False, says("use a constant instead"), ("follow", "instructions", False)),
            ("question", False, [escalation, explain], ("follow", "explain", True)),
            ("decided before triage's first reply", False, [apply], ("follow", "apply", False)),
            ("resolved by hand, apply", True, [escalation, apply], ("follow", "apply", False)),
            ("resolved by hand, reject", True, says("reject No."), ("handled", None, False)),
            ("carried out", True, [escalation, apply, done], ("handled", None, False)),
            ("carried out without evidence", False, [escalation, apply, (self.TRIAGE, done[1].replace(proof, ""))],
             ("follow", "apply", False)),
            ("unlinked outcome", False, [escalation, apply, (self.TRIAGE, f"Applied in fix.\n{proof}")], ("human", None, True)),
            ("a stranger's outcome", False, [escalation, apply, (self.STRANGER, done[1])], ("follow", "apply", False)),
            ("a stranger's decision", False, [escalation, (self.STRANGER, "triage: apply")], ("human", None, True)),
            ("question answered", False, [escalation, explain, answered], ("human", None, True)),
            ("only the first question answered", False, [escalation, explain, answered, explain], ("follow", "explain", True)),
            ("question, then a decision", False, [escalation, explain, apply], ("follow", "apply", False)),
            ("handed back, blocked", False, [escalation, apply, (self.TRIAGE, blocked)], ("human", None, True)),
            ("a stranger's handoff", False, [escalation, apply, (self.STRANGER, blocked)], ("follow", "apply", False)),
            ("handoff for another finding", False, [escalation, apply, (self.TRIAGE, blocked.replace("E1:", "E2:"))],
             ("human", None, True)),
            # A pasted command for several findings decides nothing in one thread.
            ("bulk apply", False, says("apply E11 E22 @0123456789ab"), ("human", None, True)),
            ("bulk apply, list", False, says("apply E11, E22"), ("human", None, True)),
            ("bulk apply, all", False, says("apply all @0123456789ab"), ("human", None, True)),
            ("bulk reject", False, says("reject E11 @0123456789ab -- not applicable"), ("human", None, True)),
            ("bulk apply, then a question", False, says("apply E11 @0123456789ab\ntriage: explain why?"), ("follow", "explain", True)),
            ("words that look like an ID", False, says("reject E2E coverage is out of scope"), ("follow", "reject", False)),
        ]
        for name, resolved, replies, (state, action, person) in rows:
            comments = [self.comment(1, self.COPILOT, "2026-12-08T01:00:00Z", "Bug.")]
            for n, (author, body) in enumerate(replies, 2):
                comments.append(self.comment(n, author, f"2026-12-08T01:{n:02d}:00Z",
                                             body + (self.FOOTER if author is self.TRIAGE else "")))
            threads = [dict(self.thread("A", *comments), isResolved=resolved)]
            waits = state == "follow"
            with self.subTest(name):
                self.assertEqual(self.precheck(threads), str(waits).lower())
                code, log = self.read("gates", threads)
                self.assertEqual(code, 0, log)
                self.assertIn(f"unresolved={int(state != 'handled' or not resolved)}\n", log)
                self.assertIn(f"escalated={int(person)}\nescalated_ids={'A' if person else ''}\n", log)
                data = self.snapshot(threads)
                self.assertEqual(self.outputs["run_agent"], str(waits).lower())
                self.assertEqual(data["explain_only"], action == "explain")
                listed = data["resolved_threads"] if resolved else data["unresolved_threads"]
                self.assertEqual(len(listed), int(waits or not resolved))
                for row in listed:
                    self.assertEqual((row["needs_action"], row["decision"], row["explain_only"]),
                                     (waits, action, action == "explain"))
                    pending = [c for c in row["comments"] if c["pending_decision"]]
                    self.assertEqual(len(pending), int(action is not None))
                    self.assertEqual([c for c in row["comments"] if c["explain_request"]], pending * (action == "explain"))
                    source = next((c["url"] for c in reversed(comments) if c["author"] is self.OWNER), "")
                    self.assertEqual(row["decision_line"], decisions.choices.recheck_line(1, source) if action
                                     else decisions.choices.none_line(1))
                    self.assertEqual(bool(row["handoff"]), name == "handed back, blocked")

    def test_only_fix_rounds_in_a_row_count_towards_the_limit(self):
        """#336: rounds that pushed nothing don't count, and a person's decision or another push starts again."""
        fix, idle, person, sync = ["GitHub"], [], "Mona", "github-actions[bot]"
        for name, steps, limited in [
                ("nothing pushed", [idle] * 5, False),
                ("two fix rounds", [fix, fix], True),
                ("two fix rounds between others", [idle, fix, idle, fix, idle], True),
                ("several commits in one round", [["GitHub"] * 3], False),
                ("a push that GitHub didn't sign", [fix, ["github-actions[bot]"]], True),
                ("another push in between", [fix, person, fix], False),
                ("another push after both", [fix, fix, person], False),
                ("a session's push through GitHub", [fix, fix, "GitHub"], False),
                ("a person commits during a round", [fix, [person], fix], False),
                ("a sync that a fix started", [fix, sync, fix, sync], True)]:
            with self.subTest(name):
                data = self.snapshot([self.escalated("A")], timeline=self.rounds(*steps))
                self.assertEqual(data["round_limit_reached"], limited)
                self.assertEqual(data["completed_rounds"], sum(isinstance(step, list) for step in steps))
        for name, author, body, limited in [
                ("decision", self.OWNER, "triage: reject No.", False), ("question", self.OWNER, "triage: explain why?", True),
                ("a stranger's decision", self.STRANGER, "triage: apply", True), ("comment", self.OWNER, "Looks fine.", True)]:
            with self.subTest(name):
                reply = self.comment(3, author, "2026-12-08T01:10:00Z", body)
                data = self.snapshot([self.escalated("A", reply)], timeline=self.rounds(fix, fix))
                self.assertEqual(data["round_limit_reached"], limited)
        # A decision before the fixes doesn't start again.
        early = self.thread("A", self.comment(1, self.COPILOT, "2026-12-06T00:00:00Z", "Bug."),
                            self.comment(2, self.OWNER, "2026-12-06T00:01:00Z", "triage: apply"))
        self.assertTrue(self.snapshot([early], timeline=self.rounds(fix, fix))["round_limit_reached"])

    def test_a_decision_makes_a_run_a_round(self):
        asked, decided = [self.escalated(tid, self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", body))
                          for tid, body in (("A", "triage: explain why?"), ("B", "triage: apply"))]
        self.assertFalse(self.snapshot([asked, decided])["explain_only"])
        self.assertTrue(self.snapshot([asked])["explain_only"])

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
        self.assertEqual(self.outputs["overflow"], "2")
        self.assertIn("E31", self.outputs["route"])
        data = self.snapshot(threads[:3], evidence=evidence)
        self.assertFalse(data["overflow"])
        self.assertEqual(self.outputs["overflow"], "0")
        self.assertEqual(len(data["unresolved_threads"]), 3)
        self.assertEqual({g["root"]: g["action"] for g in json.loads(self.outputs["inline_guards"])},
                         {99: "review", 31: "apply", 30: "apply"})

    def test_handoff_snapshot_reuses_the_receipt_until_a_new_explicit_decision(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        head = "a" * 40
        evidence = {"head": head, "branch": "feature/x", "checks": []}
        command = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply")
        t = self.escalated("PRRT_A", command)
        line = f"Handoff E1: [decision]({url}3) on `feature/x` at `{head}`"
        self.assertEqual(self.snapshot([t], evidence=evidence)["unresolved_threads"][0]["handoff_line"], line)
        t["comments"]["nodes"].append(self.comment(4, self.TRIAGE, "2026-12-08T01:15:00Z",
                                                   "🙋 **Escalated:** missing dependency\n\n" + line + self.FOOTER))
        for sha in (head, "b" * 40):
            data = self.snapshot([t], evidence=dict(evidence, head=sha))
            self.assertEqual(self.outputs["run_agent"], "false")
            self.assertEqual(data["unresolved_threads"][0]["handoff"]["url"], url + "4")
        t["isResolved"] = True
        t["comments"]["nodes"].append(self.comment(5, self.OWNER, "2026-12-08T01:20:00Z", "triage: apply"))
        data = self.snapshot([t], evidence=dict(evidence, head="b" * 40))
        guard = json.loads(self.outputs["inline_guards"])[0]
        self.assertEqual((guard["previous"], guard["source"], guard["resolved"]), (line, url + "5", True))
        self.assertEqual(data["resolved_threads"][0]["handoff_line"],
                         line.replace(url + "3", url + "5").replace(head, "b" * 40))
        self.assertEqual(self.precheck([t]), "true")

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
            ("package-lock.json", "Typo."), ("setup.py", "Typo."), ("src/app.py", "Pin it in `composer.lock`."),
            ("docs/guide.md", "Fix the same claim in `tooling/repo/setup-repo.sh:128`."),
            ("src/app.py", "This logs the API secret."), ("src/app.py", "Reuse crypto.ts here."))]
        for why, threads, rounds in cases:
            with self.subTest(why=why, paths=[t["path"] for t in threads]):
                self.snapshot(threads, rounds=rounds)
                self.assertEqual((self.outputs["run_agent"], self.outputs["tier"]), ("true", "strong"))
                self.assertIn(why, self.outputs["route"])
                self.assertTrue(self.outputs["route"].startswith(f"Model tier: **strong** (`{self.outputs['model']}`): "))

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
            "T80": (finding("T80", 80, escalation, (self.OWNER, 10, "triage: rename it"), resolved=True),
                    "instructions", f"{url}82"),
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
                    patch.object(Path, "write_text"), \
                    patch.object(triage_sweep.triage_decisions, "check_inline_outputs") as check, \
                    redirect_stdout(StringIO()):
                triage_sweep.validate_live_decisions("octo/repo", 14, lambda login: login == "owner")
            return check.call_args.args[0]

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

                def live(reply=None, **changes):
                    copy = [dict(t, comments=t["comments"]["nodes"]) for t in json.loads(json.dumps(list(originals.values())))]
                    copy[0]["comments"][0].update(changes)
                    copy[0]["comments"] += [reply] if reply else []
                    return copy

                self.assertEqual(publish(guards, live()), guards)
                plain = self.comment(999, self.OWNER, "2026-12-08T01:30:00Z", "This also affects the other caller.")
                for changes in ({"lastEditedAt": "2026-12-08T01:30:00Z"}, {"body": "Bug. Also rename it."}, {"reply": plain}):
                    self.assertEqual(publish(guards, live(**changes)), [g for g in guards if g["thread"] != ids[0]])

    def test_publication_accepts_only_the_outcomes_the_snapshot_asked_for(self):
        d = decisions
        # A PR comment is no decision: a reply that cites one, as grouped rounds did, still waits on a person.
        cited = f"Decision E111: apply by `owner` ([source]({d.PR_URL}#issuecomment-401))"
        matrix = [
            d.finding(1, d.escalate(2, 2), d.decide(3, "triage: apply", 3),
                      d.outcome(4, f"{d.FIX}\n{d.linked(1, 3)}", 5), resolved=True),
            d.finding(11, d.escalate(12, 2), d.decide(13, "triage: rename it if needed", 4), resolved=True),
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
        inline = {"PRRT_11": (11, 13, "instructions", ""), "PRRT_41": (41, 44, "apply", d.at(6)),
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
        locked = {"state": "open", "draft": False, "labels": [{"name": triage_sweep.LOCK_LABEL}],
                  "head": {"sha": "a" * 40, "ref": "branch", "repo": {"full_name": "octo/repo"}}}
        self.assertEqual(self.precheck(nodes()), "true")
        data = self.snapshot(nodes())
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
                patch.object(triage_sweep, "fetch_timeline", return_value=[]), \
                patch.object(triage_sweep, "fetch_threads", return_value=live), \
                patch.object(triage_sweep, "_review_head", return_value="a" * 40), \
                redirect_stdout(StringIO()):
            _, read = triage_sweep.verified_review_history("octo/repo", 14, owner, head="a" * 40)
            self.assertEqual(states(read), expected)
            self.assertEqual(triage_sweep.review_thread_counts(read, owner), (len(matrix) - len(handled), sorted(human)))
            self.assertEqual({t["id"]: int(c.url.partition("#discussion_r")[2]) for t in read
                              if (c := triage_sweep.finding_state(t, owner).decision)},
                             {tid: row[1] for tid, row in inline.items()})
            def publish(outputs):
                with patch.object(Path, "read_text", return_value=json.dumps({"items": outputs})), \
                        patch.object(Path, "write_text") as write:
                    triage_sweep.validate_live_decisions("octo/repo", 14, owner)
                return [i["comment_id"] for i in json.loads(write.call_args.args[0])["items"] if "comment_id" in i]

            self.assertEqual(publish(items), [11, 41, 91])
            self.assertEqual(publish([*items[:-1], dict(items[-1], thread_id="PRRT_9I")]), [11, 41, 91], "a typo (#477)")
            for outputs, reason in (
                    (items[1:], r"required reply to \[E11\]"),
                    ([reply(11, "Not applied: not needed.\n" + d.linked(11, 14)), *items[1:]],
                     "E11 must carry the supplied link line"),
                    ([*items, reply(21, "Not applied: nobody decided.")],
                     "Reply is outside the locked review batch")):
                with self.assertRaisesRegex(ValueError, reason):
                    publish(outputs)
            changed = next(t for t in live if t["id"] == "PRRT_41")["comments"][3]
            with patch.dict(changed, lastEditedAt=d.at(7)):
                self.assertEqual(publish(items), [11, 91], "its decision was edited meanwhile")
            next(t for t in live if t["id"] == "PRRT_11")["comments"].append(d.outcome(15, replies[0]["body"], 7))
            self.assertEqual(publish(items), [41, 91], "its decision was carried out meanwhile")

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
        head = "a" * 40
        harness = {"name": "Harness checks", "url": "https://g/job/1", "result": "success", "attempt": 2}
        evidence = {"head": head, "checks": [
            harness, dict(harness, name="SDD gates", url="https://g/job/3", result="failure")]}
        body = self.name_tier([summary], evidence=evidence, pushed="c" * 40)[0][1]
        self.assertIn(local, body)
        self.assertIn("Starting head `aaaaaaa`", body)
        self.assertIn("[Harness checks](https://g/job/1): success", body)
        self.assertIn("[SDD gates](https://g/job/3): failure", body)
        self.assertIn("pre-fix", body)
        self.assertIn("`ccccccc` is unverified", body)
        self.assertTrue(body.endswith(footer))
        self.assertEqual(self.name_tier([dict(summary, body=body)], evidence=evidence), [])
        unchanged = self.name_tier([summary], evidence=evidence)[0][1]
        self.assertNotIn("pre-fix", unchanged)
        self.assertIn("stale", self.name_tier([summary], evidence=evidence, current="d" * 40)[0][1])
        missing = {"head": head, "checks": [dict(harness, url="", result="unavailable", attempt=None)]}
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

    def test_no_failure_of_a_review_or_a_round_opens_an_issue(self):
        # gh-aw has several switches for this. The publishing job's own issue isn't covered by `report-issues`.
        for workflow in ("sdd-review-triage", "sdd-spec-review"):
            lock = (ROOT / f".github/workflows/{workflow}.lock.yml").read_text(encoding="utf-8")
            with self.subTest(workflow):
                switches = re.findall(r'(GH_AW_(?:MISSING_TOOL_CREATE_ISSUE|REPORT_INCOMPLETE_CREATE_ISSUE|'
                                      r'FAILURE_REPORT_AS_ISSUE|REPORT_FAILED_JOBS)): "(\w+)"', lock)
                self.assertGreaterEqual(len(switches), 3)
                self.assertEqual({value for _, value in switches}, {"false"})
                self.assertNotIn("create_report_incomplete_issue", lock)

    def test_triage_watchdog_allows_ten_quiet_minutes(self):
        seconds = 10 * 60
        frontmatter = self.WORKFLOW.split("\n---\n", 1)[0]
        engine = re.split(r"\n[\w-]+:", frontmatter.split("\nengine:\n", 1)[1], maxsplit=1)[0]
        self.assertRegex(engine, rf"(?m)^  harness:\n(?: {{4}}[^\n]*\n)* {{4}}watchdog-timeout: {seconds}$")

        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        step = lock.split("\n      - name: Execute GitHub Copilot CLI\n", 1)[1].split("\n      - ", 1)[0]
        self.assertRegex(step, rf"(?m)^ {{10}}GH_AW_HARNESS_WATCHDOG_TIMEOUT_MS: {seconds * 1000}$")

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

    def finish(self, current_head, failed_run=True, pushed=False, agent_token="true", pr_runs="0", safe_outputs="success",
               lock="success", annotations="fail", overflow="0", actor="owner", agent="success", state="OPEN", started="",
               limited="false", told="", gates="", activation="success", detection="success"):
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
  "pr edit"*|"pr comment"*|"run rerun"*|"workflow run"*) ;;
  "api repos/octo/repo/actions/runs/7/attempts/1/jobs?per_page=100 "*)
    echo '{"jobs":[{"id":899,"name":"agent"},{"id":900,"name":"safe_outputs","check_run_url":"https://api.github.com/repos/octo/repo/check-runs/901"}]}' | jq -r "$4" ;;
  "api repos/octo/repo/check-runs/901/annotations?per_page=100")
    [ "$ANNOTATIONS" = fail ] && { echo '{"message":"Not Found"}'; exit 1; }
    printf '%s' "$ANNOTATIONS" ;;
  "api --paginate repos/octo/repo/issues/14/comments?since="*) printf '%s' "$TOLD" | jq -r "$5" ;;
  "pr view 14 --repo octo/repo --json state,headRefName,headRefOid,labels")
    echo '{"state":"'"$STATE"'","headRefName":"feature","headRefOid":"'"$OLD_HEAD"'","labels":[]}' ;;
  "pr view 14 --repo octo/repo --json headRefOid --jq .headRefOid")
    [ "$CURRENT_HEAD" = fail ] && exit 1
    [ "$CURRENT_HEAD" = none ] && { echo; exit 0; }
    echo "$CURRENT_HEAD" ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&event=pull_request&status=action_required "*) ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&event=pull_request&per_page=100 "*) echo "$PR_RUNS" ;;
  "api repos/octo/repo/actions/runs?head_sha=$OLD_HEAD&per_page=100")
    if [ -n "$GATES" ]; then
      echo "$GATES"
    elif [ "$FAILED_RUN" = 1 ]; then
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
                       FAILED_RUN="1" if failed_run else "0", GATES=gates,
                       GITHUB_REPOSITORY="octo/repo", PUSHED_SHA=old if pushed else "", SAFE_OUTPUTS_RESULT=safe_outputs,
                       GITHUB_RUN_ID="7", GITHUB_RUN_ATTEMPT="1", ANNOTATIONS=annotations,
                       LOCK_RESULT=lock, ACTIVATION_RESULT=activation, DETECTION_RESULT=detection, RUN_URL="u", AGENT_TOKEN_SET=agent_token, PR_RUNS=pr_runs,
                       DEFAULT_BRANCH="main", EVENT_ACTOR=actor, AW_CONTEXT="", OVERFLOW=overflow, AGENT_RESULT=agent,
                       STATE=state, EVIDENCE=json.dumps({"head": started}) if started else "", LIMITED=limited,
                       AI_LIMIT="5000", TOLD=told, GITHUB_SERVER_URL="https://github.com")
            subprocess.run([bash, "-c", f'chmod +x bin/gh bin/sleep && bash step.sh'], cwd=tmp, env=env, check=True,
                           capture_output=True, text=True, encoding="utf-8")
            return log.read_text(encoding="utf-8").splitlines()

    def test_finish_comments_on_every_failed_round_because_no_issue_does(self):
        retry = "failed before it published anything ([run](u)). Check the failed step, then add the `sdd:re-triage` label"
        for results, comment in (({}, None), ({"safe_outputs": "failure"}, "couldn't finish this round"),
                                 ({"lock": "failure", "safe_outputs": "skipped"}, "couldn't finish this round"),
                                 ({"activation": "failure", "agent": "skipped", "safe_outputs": "skipped"}, retry),
                                 ({"agent": "failure", "safe_outputs": "skipped"}, retry),
                                 ({"detection": "failure", "safe_outputs": "skipped"}, retry),
                                 ({"agent": "failure"}, None),
                                 ({"agent": "cancelled", "safe_outputs": "cancelled"}, None)):
            with self.subTest(**results):
                comments = [c for c in self.finish(current_head=None, **results) if c.startswith("pr comment 14")]
                self.assertEqual(len(comments), 1 if comment else 0)
                if comment:
                    self.assertIn(comment, comments[0])

    def test_finish_starts_the_next_batch_only_after_a_published_round(self):
        def batches(**options):
            calls = self.finish(current_head=None, **options)
            return [c for c in calls if c.startswith("workflow run sdd-review-triage") or "sdd:re-triage` label" in c]

        started, = batches(overflow="12")
        self.assertTrue(started.startswith("workflow run sdd-review-triage.lock.yml --repo octo/repo --ref main "
                                           "-f item_number=14 -f aw_context={"))
        self.assertEqual(json.loads(started.split("aw_context=")[1]),
                         {"item_type": "pull_request", "item_number": "14", "repo": "octo/repo", "pr_head_sha": "a" * 40,
                          "trigger_label": "sdd:re-triage", "actor": "owner"})
        for options in ({}, {"overflow": ""}, {"overflow": "12", "safe_outputs": "failure"},
                        {"overflow": "12", "agent": "failure"}):
            with self.subTest(options):
                self.assertEqual(batches(**options), [])
        asked, = batches(overflow="12", actor="Copilot")
        self.assertIn("pr comment 14 --repo octo/repo --body Review triage has more threads to answer", asked)

    def test_finish_restarts_a_round_that_a_push_or_reply_overtook(self):
        """#341: without a notice, and never on an unchanged head."""
        continues = json.dumps([{"title": "Review triage continues", "message": "Another round."}])
        moved, same = "b" * 40, "a" * 40
        for why, options, restarts, notices in (
                ("something changed before publication", {"annotations": continues}, 1, 0),
                ("the push failed because the branch moved", {"safe_outputs": "failure", "started": moved}, 1, 0),
                ("the branch moved before the agent started", {"agent": "failure", "safe_outputs": "skipped", "started": moved}, 1, 0),
                ("the branch moved while the snapshot was read",
                 {"lock": "failure", "agent": "skipped", "safe_outputs": "skipped", "started": moved}, 1, 0),
                ("failed on the same head", {"safe_outputs": "failure", "started": same}, 0, 1),
                ("failed after its own push", {"safe_outputs": "failure", "started": moved, "pushed": True}, 0, 1),
                ("published before someone pushed", {"started": moved}, 0, 0),
                ("merged meanwhile", {"safe_outputs": "failure", "started": moved, "state": "MERGED"}, 0, 0)):
            with self.subTest(why):
                calls = self.finish(current_head=None, **options)
                self.assertEqual((sum(c.startswith("workflow run sdd-review-triage") for c in calls),
                                  sum(c.startswith("pr comment") for c in calls)), (restarts, notices))

    def test_finish_says_once_that_the_daily_limit_skipped_the_round(self):
        def notices(told=()):
            calls = self.finish(current_head=None, agent="skipped", safe_outputs="skipped", limited="true", told=json.dumps(told))
            self.assertFalse(any(c.startswith("workflow run sdd-review-triage") for c in calls), "it would be skipped again")
            return [c for c in calls if c.startswith("pr comment")]

        notice, = notices()
        for part in ("daily limit of 5000 AI credits", "gh variable set GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS --body", "`sdd:re-triage`"):
            self.assertIn(part, notice)
        body = notice.split("--body ", 1)[1]
        told = {"id": 5, "user": {"login": "github-actions[bot]"}, "created_at": "2999-01-01T00:00:00Z", "body": body}
        self.assertEqual(notices([told]), [])
        self.assertEqual(len(notices([dict(told, user={"login": "mallory"}), dict(told, created_at="2020-01-01T00:00:00Z")])), 1)

    def test_finish_comment_names_what_stopped_the_round(self):
        other = {"title": None, "message": "Process completed with exit code 1."}
        cause = "The triage agent reported the round as incomplete: `$(touch pwned) \"x\" ; ${PR}`. Settle that."
        for annotations, expected in (
                ([other, {"title": "Review triage stopped", "message": cause}],
                 f"Review triage stopped this round before it published anything ([run](u)). {cause}"),
                ([other], "Review triage couldn't finish this round ([run](u)). Check the failed step"),
                (None, "Review triage couldn't finish this round ([run](u)). Check the failed step")):
            with self.subTest(expected):
                calls = self.finish(current_head=None, safe_outputs="failure",
                                    annotations=json.dumps(annotations) if annotations else "fail")
                comment, = (c for c in calls if c.startswith("pr comment 14"))
                self.assertIn(f"--body {expected}", comment)

    def test_finish_reruns_failed_gates_but_stops_when_the_head_moves(self):
        # A failed publication still releases the lock once and doesn't ask for another round.
        for head in (None, "b" * 40):
            calls = "\n".join(self.finish(current_head=head, safe_outputs="failure"))
            self.assertEqual(calls.count("--remove-label sdd:review-triage"), 1)
            self.assertNotIn("sdd:re-triage", calls)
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

    def test_finish_reruns_only_the_newest_gates_run_of_each_event(self):
        def reruns(*runs):
            listed = [{"id": n, "name": "SDD gates", "event": event, "status": "completed", "conclusion": conclusion,
                       "actor": {"login": actor}, "pull_requests": [{"number": number} for number in (other or [14])]}
                      for n, (event, conclusion, actor, *other) in enumerate(runs, 1)]
            calls = self.finish(current_head=None, gates=json.dumps({"workflow_runs": listed[::-1]}))
            return [int(c.split()[2]) for c in calls if c.startswith("run rerun")]

        pr, review, person = "pull_request", "pull_request_review", "owner"
        # Six replies at once: every run but the last was cancelled.
        self.assertEqual(reruns((pr, "cancelled", person), (pr, "success", person), (review, "cancelled", person),
                                (review, "cancelled", person), (review, "failure", person)), [5])
        # A green run of one event doesn't replace a red one of the other. Runs of Copilot's reviews have no job,
        # unlike those of its pushes.
        self.assertEqual(reruns((pr, "failure", person), (pr, "failure", person), (review, "cancelled", person),
                                (pr, "success", person), *((review, "failure", login) for login in triage_sweep.COPILOT_REVIEWERS)), [3])
        self.assertEqual(reruns((pr, "failure", "Copilot")), [1])
        # One is enough: when it passes, it reruns the other one.
        self.assertEqual(reruns((review, "failure", person), (pr, "cancelled", person)), [2])
        # Another pull request can have the same commit.
        self.assertEqual(reruns((pr, "failure", person), (pr, "cancelled", person, 15)), [1])

    def test_finish_waits_only_for_a_running_gates_run_and_at_most_a_minute(self):
        def finish(*runs):
            listed = [{"id": n, "name": "SDD gates", "event": event, "status": status, "conclusion": conclusion}
                      for n, (event, status, conclusion) in enumerate(runs, 1)]
            calls = self.finish(current_head=None, gates=json.dumps({"workflow_runs": listed}))
            looks = sum("&per_page=100" in c and "event=" not in c for c in calls)
            return looks, [c for c in calls if c.startswith(("run rerun", "workflow run sdd-gates"))]

        pr, review = "pull_request", "pull_request_review"
        # A queued run reads the state after this round, and reruns the other event's red run when it passes.
        self.assertEqual(finish((pr, "queued", None)), (1, []))
        self.assertEqual(finish((pr, "completed", "failure"), (review, "queued", None)), (1, []))
        self.assertEqual(finish((review, "completed", "failure"), (pr, "queued", None)), (1, []))
        self.assertEqual(finish((pr, "completed", "failure"), (review, "in_progress", None)), (7, []))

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

    def test_a_triage_push_gets_its_next_review_from_the_gates_run_after_it(self):
        source = (ROOT / ".github/workflows/sdd-review-triage.md").read_text(encoding="utf-8")
        for requester in ("code_review.py", "sdd-spec-review.lock.yml", "allowed: [sdd:needs-input, sdd:re-review]"):
            self.assertNotIn(requester, source, "one place decides on the next review")
        # Also when the push started no runs, so the round dispatches the gates itself.
        for token in ("true", "false"):
            with self.subTest(token=token):
                calls = self.finish(current_head=None, failed_run=False, pushed=True, agent_token=token)
                self.assertLess(next(i for i, c in enumerate(calls) if "--remove-label sdd:review-triage" in c),
                                calls.index("workflow run sdd-gates.yml --repo octo/repo --ref feature -f pr=14"))
        gates = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        check = gates.split("- name: Check whether the triage sweep has something to do\n", 1)[1].split("        env:\n", 1)[0]
        self.assertEqual(re.findall(r"github\.event_name [!=]= '\w+'", check), ["github.event_name != 'merge_group'"])
        start = gates.split("\n  start:\n", 1)[1]
        self.assertIn("PR: ${{ github.event.pull_request.number || inputs.pr }}\n", start)

    def test_count_uses_full_comment_ids_and_only_the_winning_writer(self):
        """A superseded author's access is never looked up, and comment IDs may exceed 32 bits."""
        former = {"__typename": "User", "login": "former"}
        big = dict(self.comment(4936937201, self.OWNER, "2026-12-08T00:00:03Z", "triage: apply"), databaseId="4936937201")
        thread = self.thread("T1", self.comment(10, self.COPILOT, "2026-12-08T00:00:01Z", "Bug."),
                             self.comment(11, former, "2026-12-08T00:00:02Z", "triage: apply"), big)
        code, log = self.read("gates", [thread])
        self.assertEqual((code, "unresolved=1\n" in log), (0, True), log)
        for query in (triage_sweep.THREADS_QUERY, triage_sweep.COMMENTS_QUERY):
            self.assertIn("fullDatabaseId", query)

    def test_precheck_routes_a_triage_reply_by_its_review_event(self):
        # An approval can carry `triage:` replies; it starts triage only for a pending decision.
        decided = self.escalated("A", self.comment(9, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain option B"))
        untriaged = self.thread("B", self.comment(3, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."))
        answers = [self.precheck([t], review) for t in (decided, untriaged) for review in ("commented", "approved")]
        self.assertEqual(answers, ["true", "true", "true", "false"])

    def test_precheck_skips_drafts_closed_pull_requests_and_forks(self):
        thread = self.thread("A", self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug."))
        for state, reason in [({"draft": True}, "draft"), ({"state": "closed"}, "closed"),
                              ({"head": {"sha": "a" * 40, "repo": {"full_name": "fork/repo"}}}, "fork")]:
            with self.subTest(reason):
                code, log = self.read("precheck", [thread], pr=state)
                self.assertEqual((code, "needs_triage=false\n" in log), (0, True), log)
                self.assertIn(reason, log)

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


class NotifyTest(unittest.TestCase):
    BOT = {"login": "github-actions[bot]"}

    def comment(self, at, user=None, **marker):
        kind = marker.pop("kind", "waiting:sdd:needs-input")
        return {"id": 1, "user": user or self.BOT, "created_at": at,
                "body": f"🔔 @a\n\n{notify.marker(kind, **marker)}"}

    def waiting_post(self, threads, ids="PRRT_11,PRRT_22", *, recipients=True):
        """Capture a due post and replay its marker. A repeat must not even fetch the threads."""
        env = {"GITHUB_REPOSITORY": decisions.REPO, "GITHUB_SERVER_URL": "https://github.com",
               "SDD_MAINTAINERS": "bob alice" if recipients else "github-actions", "BLOCKED_USERS": ""}
        args = ["waiting", "--number", "14", "--label", "sdd:needs-input", "--phase", "sdd:clarify",
                "--awaiting-human", "--round", "round1", "--requester", "alice" if recipients else "",
                "--threads", ids, "--escalated", "4"]
        sweep = decisions.sweep
        comments = []
        with patch.dict(os.environ, env), redirect_stdout(StringIO()), \
                patch.object(notify, "gh_list", side_effect=lambda *a, **k: list(comments)), \
                patch.object(notify, "gh_json", return_value={"number": 14}), \
                patch.object(notify, "answered", return_value=False), \
                patch.object(notify, "post", return_value='HTTP/2.0 201 Created\n\n{"id":5}') as post, patch.object(time, "sleep", side_effect=AssertionError), \
                patch.object(sweep, "fetch_threads", side_effect=[threads]) as fetch, \
                patch.object(sweep, "fetch_pr", return_value=decisions.PR), \
                patch.object(sweep, "gh_text", return_value=json.dumps({"permission": "write"})), \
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
            comments.append({"id": 5, "user": self.BOT, "created_at": decisions.at(12), "body": body})
            self.assertEqual(notify.main(args), 0)
            post.assert_called_once()
            return body

    def test_waiting_names_the_review_that_only_a_person_can_request_once(self):
        comments = []
        args = ["waiting", "--number", "14", "--label", "sdd:needs-input", "--phase", "sdd:review", "--round", "r",
                "--requester", "alice", "--threads", ""]
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "bob",
                                     "REVIEW_STEP": "Add `sdd:re-review` for another review"}), \
                redirect_stdout(StringIO()), patch.object(notify, "gh_list", side_effect=lambda *a, **k: list(comments)), \
                patch.object(notify, "gh_json", return_value={"number": 14}), \
                patch.object(notify, "answered", return_value=False), \
                patch.object(notify, "post", return_value='HTTP/2.0 201 Created\n\n{"id":5}') as post:
            for _ in range(2):
                self.assertEqual(notify.main(args), 0)
                post.assert_called_once()
                body = post.call_args.args[2]
                self.assertTrue(body.startswith("🔔 @alice @bob: this is waiting on you.\n"
                                                "- Add `sdd:re-review` for another review.\n"), body)
                comments[:] = [{"id": 5, "user": self.BOT, "created_at": decisions.at(12), "body": body}]

    def test_waiting_lists_the_threads_once_when_due(self):
        threads = [decisions.thread(i) for i in (11, 22, 33)]
        body = self.waiting_post(threads)
        self.assertEqual(body.count("reviewer · undecided"), 2)
        self.assertIn("reply in each thread with `triage: apply`", body)
        self.assertNotIn("E33", body)
        self.waiting_post(threads, recipients=False)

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
                patch.object(notify, "gh_json", return_value={"number": 14}), \
                patch.object(notify, "answered", return_value=False), \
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
                    patch.object(notify, "gh_list", return_value=[]), \
                    patch.object(notify, "gh_json", return_value={"number": 14}), \
                    patch.object(notify, "answered", return_value=False), \
                    patch.object(subprocess, "run", side_effect=stall), \
                    patch.object(notify, "post", return_value='HTTP/2.0 201 Created\n\n{"id":5}') as post:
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

    def test_hints_name_the_model_of_the_agent_profile_and_high_effort(self):
        base = "https://h/o/r/blob/HEAD/"
        self.assertEqual(notify.waiting_reasons("sdd:implement", False, 0, False), [])
        self.assertEqual(notify.waiting_reasons("", False, 0, False), [])
        approval = " ".join(notify.waiting_reasons("sdd:approval", True, 2, False, base))
        self.assertIn("`@copilot approve`", approval)
        self.assertIn(f"({base}docs/process.md#6-analyze-loop-and-approval-human)", approval)
        self.assertNotIn("model picker", " ".join(notify.waiting_reasons("sdd:clarify", True, 0, False)))
        for agent, text, hint in (
                ("sdd-developer", approval, r"choose (.+?) and High in the comment box's model picker"),
                *((agent, " ".join(notify.waiting_reasons("", False, 0, False, base, agent)), rf"`{agent}` agent, (.+?), and High")
                  for agent in ("sdd-developer", "idea-assessor"))):
            with self.subTest(agent=agent, hint=hint):
                profile = (ROOT / f".github/agents/{agent}.agent.md").read_text(encoding="utf-8")
                model = re.search(r"\A---\n(?:.*\n)*?model:\s*(\S+)\n", profile).group(1)
                # The model's display name, lowercased with dashes, is the profile's model ID.
                self.assertRegex(text, hint)
                self.assertEqual(re.search(hint, text).group(1).lower().replace(" ", "-"), model)

    def test_other_labels_take_no_runner_and_the_workflows_keep_their_checks(self):
        for workflow, label, checks in (
                ("sdd-intake", "sdd:ready", ["needs.pre_activation.outputs.author_allowed == 'true'"]),
                ("assess-intake", "assess:ready", ["needs.pre_activation.outputs.author_allowed == 'true'"]),
                ("sdd-spec-review", "sdd:re-review", ["needs.pre_activation.outputs.same_repo == 'true'",
                                                      "github.event.pull_request.head.repo.id == github.repository_id"])):
            with self.subTest(workflow=workflow):
                lock = (ROOT / f".github/workflows/{workflow}.lock.yml").read_text(encoding="utf-8")
                pre, activation = (lock.split(f"\n  {job}:\n", 1)[1].split("\n    runs-on:", 1)[0]
                                   for job in ("pre_activation", "activation"))
                self.assertIn(f"\n    if: github.event.label == null || github.event.label.name == '{label}'", pre)
                self.assertIn("    needs: pre_activation\n", activation)
                for check in ("needs.pre_activation.outputs.activated == 'true'", *checks):
                    self.assertIn(check, activation)
                self.assertNotIn("always()", activation)

    def test_manual_intakes_only_preview_the_assignment(self):
        for intake in ("sdd-intake", "assess-intake"):
            with self.subTest(intake=intake):
                source = (ROOT / f".github/workflows/{intake}.md").read_text(encoding="utf-8")
                block = source.split("  assign-to-agent:\n", 1)[1].split("\n---\n", 1)[0]
                self.assertIn("    staged: ${{ vars.SDD_INTAKE_ASSIGN == 'manual' }}\n", block)
                lock = (ROOT / f".github/workflows/{intake}.lock.yml").read_text(encoding="utf-8")
                self.assertIn(r'\"staged\":\"${{ vars.SDD_INTAKE_ASSIGN == ' + "'manual'" + r' }}\"', lock)

    def test_comments_mention_everyone_and_carry_their_marker(self):
        body = notify.waiting_body(["alice", "bob"], ["x"], "sdd:needs-input", "sdd:approval| |x", ["T1"])
        self.assertTrue(body.startswith("🔔 @alice @bob:"))
        self.assertIn("<!-- sdd-notify:waiting:sdd:needs-input round=sdd:approval||x threads=T1 -->", body)
        many = [f"user{i}" for i in range(15)]
        self.assertTrue(all(f"@{p} " in notify.done_body(many) or f"@{p}:" in notify.done_body(many) for p in many))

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

    def test_ready_requests_reviews_once_per_ready_round_without_a_comment(self):
        made = []

        def run(team="alice bob", draft=False, events=()):
            made.clear()
            pr = {"number": 7, "mergeable": True, "draft": draft, "state": "open", "user": {"login": "alice"}, "head": {"ref": "copilot/x"},
                  "created_at": "2026-12-07T08:00:00Z"}
            lists = {"/events": events, "/reviews": [], "/comments": []}

            def gh(*args, **kwargs):
                made.append(args)
                return json.dumps(pr)

            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team}), \
                    patch.object(notify, "gh", side_effect=gh), \
                    patch.object(notify, "gh_list", side_effect=lambda path, **kwargs: list(next(
                        v for k, v in lists.items() if k in path))), \
                    redirect_stdout(StringIO()):
                notify.main(["ready", "--number", "7", "--requester", "alice", "--issue", "3"])
            self.assertFalse([c for c in made if "--method" in c])
            return [c for c in made if c[:2] == ("pr", "edit")]

        self.assertEqual(run(), [("pr", "edit", "7", "--repo", "o/r", "--add-reviewer", "bob")])
        asked = {"event": "review_requested", "requested_reviewer": {"login": "bob"}, "created_at": "2026-12-07T09:00:00Z"}
        self.assertEqual(run(events=[asked]), [], "already asked since it became ready")
        ready = {"event": "ready_for_review", "created_at": "2026-12-07T10:00:00Z"}
        self.assertEqual(len(run(events=[asked, ready])), 1, "ready again")
        self.assertEqual(run(team="alice"), [], "GitHub can't request the author")
        self.assertEqual(run(draft=True), [])


if __name__ == "__main__":
    unittest.main()
