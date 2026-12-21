import importlib.util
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
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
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


gates = load("gates", GATES_PATH)
sdd_gates = load("sdd_gates", SDD_GATES_PATH)
pins = load("check_action_pins", PINS_PATH)
outcome = load("assess_outcome", OUTCOME_PATH)
author_gate = load("author_gate", AUTHOR_GATE_PATH)
triage_sweep = load("triage_sweep", TRIAGE_SWEEP_PATH)
notify = load("notify", NOTIFY_PATH)

PASSED = [
    "clarify=passed", "plan=done", "tasks=done", "analyze=passed",
    "approval=approved", "approved_by=@octocat", "implement=done",
    "converge=converged", "awaiting=none",
]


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
        (self.dir / "tasks.md").write_text("- [x] T001 done\n- [ ] T002 open\n", encoding="utf-8")
        run("set", "--feature-dir", str(self.dir), *PASSED)
        code, output = run("check", "--feature-dir", str(self.dir), "--require", "merge")
        self.assertEqual(code, 1)
        self.assertIn("T002", output)

        (self.dir / "tasks.md").write_text("- [x] T001 done\n- [x] T002 done\n", encoding="utf-8")
        (self.dir / "questions.md").write_text("---\nstatus: open\n---\n## Q1: x\n", encoding="utf-8")
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 1)

        (self.dir / "questions.md").write_text("---\nstatus: answered\n---\n## Q1: x\n", encoding="utf-8")
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 0)
        self.assertEqual(run("get", "--feature-dir", str(self.dir), "approved_by")[1].strip(), "octocat")

    def write_tasks(self, open_in_phase_two=13):
        lines = ["# Tasks", "", "## Format: `[ID] [P?] [Story] Description`", "", "## Phase 1: Setup", "",
                 "- [X] T001 Create the project", "- [x] T002 [P] Configure linting", "", "## Phase 2: User Story 1", ""]
        lines += [f"- [ ] T{n:03d} [US1] Task {n}" for n in range(3, 3 + open_in_phase_two)]
        lines += ["", "## Phase 3: Polish", "", f"- [ ] T{3 + open_in_phase_two:03d} Update the docs", ""]
        (self.dir / "tasks.md").write_text("\n".join(lines), encoding="utf-8")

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

    def test_merge_check_rejects_unresolved_clarification_markers(self):
        (self.dir / "tasks.md").write_text("- [x] T001 done\n", encoding="utf-8")
        (self.dir / "spec.md").write_text("FR-001 [NEEDS CLARIFICATION: auth?]\n", encoding="utf-8")
        run("set", "--feature-dir", str(self.dir), *PASSED)
        self.assertEqual(run("check", "--feature-dir", str(self.dir), "--require", "merge")[0], 1)


class SddGatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        target = Path(".specify/extensions/agentic/scripts/python")
        target.mkdir(parents=True)
        (target / "gates.py").write_bytes(GATES_PATH.read_bytes())
        self.feature = Path("specs/007-login")
        self.feature.mkdir(parents=True)
        (self.feature / "spec.md").write_text("# Spec\n", encoding="utf-8")
        subprocess.run([sys.executable, str(target / "gates.py"), "init", "--feature-dir", str(self.feature)],
                       check=True, capture_output=True)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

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
        first = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertTrue(first["awaiting_human"])
        self.assertTrue(first["waiting_round"].startswith("sdd:clarify|1|"))
        self.assertTrue(first["waiting_round"].endswith("|clarify|2"))
        set_ledger("clarify_rounds=2")
        (self.feature / "questions.md").write_text("---\ngate: clarify\nround: 3\nstatus: open\n---\n", encoding="utf-8")
        self.assertNotEqual(sdd_gates.evaluate(paths, draft=True, exempt=False)["waiting_round"], first["waiting_round"])

    def test_draft_needs_valid_ledger_but_ready_needs_all_gates(self):
        paths = ["src/app.py", "specs/007-login/spec.md"]
        draft = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertTrue(draft["ok"])
        self.assertEqual((draft["label"], draft["issue"]), ("sdd:clarify", "7"))
        self.assertFalse(sdd_gates.evaluate(paths, draft=False, exempt=False)["ok"])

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
        env = {"BASE_SHA": "no-such-base", "HEAD_SHA": "no-such-head", "IS_DRAFT": "true", "EXEMPT": "false",
               "PR_BODY": "Closes #7", "CHANGED_FILES": "pr-files.txt", "GITHUB_OUTPUT": "out.txt"}
        with patch.dict(os.environ, env), redirect_stdout(StringIO()):
            self.assertEqual(sdd_gates.main(), 0)
        self.assertIn("label=sdd:clarify", Path("out.txt").read_text(encoding="utf-8"))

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
            picked = Path(tmp, "out.txt").read_text().strip().removeprefix("dir=")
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
    REVIEW_AT = "2026-12-05T21:29:06Z"
    COPILOT = {"login": "Copilot", "type": "Bot"}

    def pr(self, **extra):
        repo = {"full_name": "octo/repo"}
        pr = {"number": 14, "state": "open", "draft": False, "labels": [], "assignees": [],
              "user": {"login": "maintainer", "type": "User"},
              "head": {"repo": repo, "sha": "abc123", "ref": "feature/x"}, "base": {"repo": repo}}
        pr.update(extra)
        return pr

    def timeline(self, *extra):
        return [
            {"event": "review_requested", "created_at": "2026-12-05T21:27:00Z",
             "actor": {"login": "requester", "type": "User"}, "requested_reviewer": self.COPILOT},
            {"event": "reviewed", "submitted_at": self.REVIEW_AT, "user": self.COPILOT},
            *extra,
        ]

    @staticmethod
    def thread(author="copilot-pull-request-reviewer", resolved=False, *replies):
        comments = [{"body": "Off by one.", "author": {"login": author, "__typename": "Bot"}}, *replies]
        return {"isResolved": resolved, "comments": comments}

    def plan(self, pr=None, timeline=None, threads=None, runs=(), writers=("requester", "maintainer"), recent=()):
        threads = [self.thread()] if threads is None else threads
        return triage_sweep.plan(pr or self.pr(), self.timeline() if timeline is None else timeline,
                                 lambda: threads, lambda: list(runs), lambda login: login in writers,
                                 lambda since: list(recent))

    FOOTER = ("<!-- gh-aw-agentic-workflow: SDD review triage, engine: copilot, id: 1, "
              "workflow_id: sdd-review-triage, run: https://example.test/run -->")
    # A round took the lock at 21:45 and escalated the Copilot thread at 21:50.
    LOCK = {"event": "labeled", "created_at": "2026-12-05T21:45:00Z", "label": {"name": "sdd:review-triage"}}

    @staticmethod
    def reply(at, body, login="maintainer", kind="User", rid=0):
        return {"databaseId": rid, "createdAt": at, "body": body, "author": {"login": login, "__typename": kind}}

    def triaged(self, at, body="Escalated."):
        return self.reply(at, f"{body}\n\n{self.FOOTER}", "github-actions", "Bot")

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
        triaged = {"body": f"Applied.\n\n{footer}", "author": {"login": "github-actions", "__typename": "Bot"}}
        spoofed = {"body": footer, "author": {"login": "someone", "__typename": "User"}}
        other_app = {"body": f"Applied.\n\n{footer}", "author": {"login": "some-app", "__typename": "Bot"}}
        other = {"body": footer.replace("sdd-review-triage,", "sdd-review-triage-v2,"),
                 "author": {"login": "github-actions", "__typename": "Bot"}}
        self.assertEqual(self.plan(threads=[self.thread("copilot-pull-request-reviewer", False, triaged),
                                            self.thread("copilot-pull-request-reviewer", True),
                                            self.thread("a-person")])[0], "skip")
        for reply in (spoofed, other_app, other):
            self.assertEqual(self.plan(threads=[self.thread("copilot-pull-request-reviewer", False, reply)])[0], "dispatch")
        quoted_in_code = {"body": f"```\n{footer}\n```\n\n{other['body']}", "author": {"login": "github-actions", "__typename": "Bot"}}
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

    def test_dispatches_for_a_triage_reply_that_no_triage_reply_followed(self):
        timeline = self.timeline(self.LOCK)
        decision = self.reply("2026-12-05T22:00:00Z", "triage: apply")
        self.assertEqual(self.plan(timeline=timeline, threads=[self.escalated()])[0], "skip")
        action, reason, actor = self.plan(timeline=timeline, threads=[self.escalated(decision)])
        self.assertEqual((action, actor), ("dispatch", "maintainer"))
        self.assertIn("`triage:` reply", reason)
        # Also without a Copilot review, and for a question.
        self.assertEqual(self.plan(timeline=[self.LOCK], threads=[self.thread("a-person", False, self.triaged(
            "2026-12-05T21:50:00Z"), self.reply("2026-12-05T22:00:00Z", "  Triage: explain the cost"))])[0], "dispatch")
        # A reply posted after the round took the lock may not have been read: it still counts.
        self.assertEqual(self.plan(timeline=timeline, threads=[self.thread(
            "copilot-pull-request-reviewer", False, self.reply("2026-12-05T21:47:00Z", "triage: reject No."),
            self.triaged("2026-12-05T21:50:00Z"))])[0], "dispatch")
        handled = self.escalated(decision, self.triaged("2026-12-05T22:10:00Z", "Applied."))
        not_counted = [self.escalated(dict(decision, body="Looks fine; triage: apply")),
                       self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply", "a-reader")),
                       self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply", "some-app", "Bot")),
                       # Resolving already carried out a reject (#109).
                       self.escalated(dict(decision, body="triage: reject Not reachable."), resolved=True)]
        lock = dict(self.LOCK, created_at="2026-12-05T22:05:00Z")
        self.assertEqual(self.plan(timeline=self.timeline(self.LOCK, lock), threads=[handled])[0], "skip")
        for thread in not_counted:
            self.assertEqual(self.plan(timeline=timeline, threads=[thread])[0], "skip")

    def test_a_decision_in_a_resolved_thread_waits_until_triage_carries_it_out(self):
        # #109: the escalated thread was resolved (by Copilot or a person), then a maintainer decided it.
        decides = lambda login: login == "maintainer"
        timeline = self.timeline(self.LOCK)
        locks = [self.LOCK["created_at"]]
        later = "2026-12-05T22:00:00Z"

        def resolved(*replies):
            return self.resolved_escalation(*replies)

        for body, escalated in (("triage: apply", []), ("triage: use a constant instead", []),
                                ("triage: explain why", ["T1"])):
            with self.subTest(body=body):
                thread = resolved(self.reply(later, body))
                self.assertEqual(triage_sweep.review_thread_counts([thread], decides, locks), (1, escalated))
                action, _, actor = self.plan(timeline=timeline, threads=[thread])
                self.assertEqual((action, actor), ("dispatch", "maintainer"))
        # Triage's reply in a later round records that the decision was carried out.
        applied = resolved(self.reply(later, "triage: apply"), self.triaged("2026-12-05T22:10:00Z", "Applied in fix(ci): x."))
        locks.append("2026-12-05T22:05:00Z")
        self.assertEqual(triage_sweep.review_thread_counts([applied], decides, locks), (0, []))
        self.assertEqual(self.plan(timeline=self.timeline(self.LOCK, dict(self.LOCK, created_at=locks[1])),
                                   threads=[applied])[0], "skip")
        rejected = resolved(self.reply(later, "triage: reject Not reachable."))
        self.assertEqual(triage_sweep.review_thread_counts([rejected], decides, locks[:1]), (0, []))

    def test_later_reply_wins_when_resolved_thread_decisions_share_a_timestamp(self):
        decides = lambda login: login == "maintainer"
        timeline = self.timeline(self.LOCK)
        locks = [self.LOCK["created_at"]]
        at = "2026-12-05T22:00:00Z"
        reject = self.reply(at, "triage: reject Not reachable.")
        apply = self.reply(at, "triage: apply")

        for first, last, expected_count, expected_action in (
            (reject, apply, 1, "dispatch"), (apply, reject, 0, "skip"),
        ):
            with self.subTest(last=last["body"]):
                thread = self.resolved_escalation(first, last)
                self.assertEqual(triage_sweep.review_thread_counts([thread], decides, locks), (expected_count, []))
                self.assertEqual(self.plan(timeline=timeline, threads=[thread])[0], expected_action)

    def test_an_answered_explain_question_isnt_pending_again(self):
        timeline = self.timeline(self.LOCK)
        question = self.reply("2026-12-05T21:47:00Z", "triage: explain why", rid=77)
        answer = self.triaged("2026-12-05T21:50:00Z", "Answer to [the question](https://x.test/pull/14#discussion_r77).")
        self.assertEqual(self.plan(timeline=timeline, threads=[self.thread(
            "copilot-pull-request-reviewer", False, question, answer)])[0], "skip")
        unlinked = dict(answer, body=answer["body"].replace("discussion_r77", "discussion_r770"))
        self.assertEqual(self.plan(timeline=timeline, threads=[self.thread(
            "copilot-pull-request-reviewer", False, question, unlinked)])[0], "dispatch")
        # The newest reply wins: a decision after the answered question is pending.
        decision = self.reply("2026-12-05T21:55:00Z", "triage: apply")
        self.assertEqual(self.plan(timeline=timeline, threads=[self.thread(
            "copilot-pull-request-reviewer", False, question, answer, decision)])[0], "dispatch")

    def test_handoff_covers_the_linked_decision_even_when_it_arrived_during_the_lock(self):
        source = self.reply("2026-12-05T21:46:00Z", "triage: apply", rid=77)
        source["url"] = "https://github.com/octo/repo/pull/14#discussion_r77"
        body = f"🙋 **Escalated:** blocked\n\nHandoff E11: [decision]({source['url']}) on `feature` at `{'a' * 40}`"
        handoff = dict(self.triaged("2026-12-05T21:50:00Z", body), databaseId=101)
        thread = dict(self.thread("copilot-pull-request-reviewer", True, source, handoff), id="T")
        thread["comments"][0]["databaseId"] = 11
        locks = [self.LOCK["created_at"]]
        for _ in range(3):
            self.assertIsNone(triage_sweep.awaited_decision(thread, lambda _: True, locks))
            self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True, locks), (1, ["T"]))
            self.assertEqual(self.plan(threads=[thread], timeline=[self.LOCK])[0], "skip")
        again = self.reply("2026-12-05T22:00:00Z", "triage: apply", rid=78)
        again["url"] = "https://github.com/octo/repo/pull/14#discussion_r78"
        thread["comments"].append(again)
        self.assertEqual(self.plan(threads=[thread], timeline=[self.LOCK])[0], "dispatch")
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True, locks), (1, []))
        locks.append("2026-12-05T22:01:00Z")
        thread["comments"].append(self.triaged("2026-12-05T22:02:00Z", "Applied in something, no verification."))
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True, locks), (1, ["T"]))
        thread["comments"].append(self.triaged("2026-12-05T22:03:00Z", "Applied in fix.\nEvidence: passed at `bbbbbbbbbbbb`: regression."
                                               f"\nDecision E11: [decision]({again['url']})"))
        self.assertEqual(triage_sweep.review_thread_counts([thread], lambda _: True, locks), (0, []))

    def test_a_pending_triage_reply_waits_for_running_triage_and_dedupes(self):
        timeline = self.timeline(self.LOCK)
        threads = [self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply"))]
        running = {"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T22:00:04Z", "status": "in_progress"}
        action, reason, _ = self.plan(timeline=timeline, threads=threads, recent=[running])
        self.assertEqual(action, "skip")
        self.assertIn("still going", reason)
        # The reply's own run ended without a round (an older pre-check skipped it), or another pull request's runs.
        for recent in ([dict(running, status="completed", conclusion="success")],
                       [dict(running, display_title="SDD review triage: PR #140")]):
            self.assertEqual(self.plan(timeline=timeline, threads=threads, recent=recent)[0], "dispatch")
        dispatched = dict(running, status="queued")
        action, reason, _ = self.plan(timeline=timeline, threads=threads, runs=[dispatched])
        self.assertEqual((action, reason), ("skip", "triage was already started after the latest `triage:` reply"))
        self.assertEqual(self.plan(timeline=timeline, threads=threads,
                                   runs=[dict(dispatched, created_at="2026-12-05T21:59:00Z")])[0], "dispatch")
        round_lock = dict(self.LOCK, created_at="2026-12-05T22:01:00Z")
        action, reason, _ = self.plan(timeline=self.timeline(self.LOCK, round_lock), threads=threads)
        self.assertEqual(action, "skip")
        self.assertIn("add `sdd:re-triage`", reason)

    def test_pending_reply_run_blocks_dispatch_for_a_newer_copilot_review(self):
        timeline = self.timeline(self.LOCK, {"event": "reviewed", "submitted_at": "2026-12-05T22:01:00Z",
                                             "user": self.COPILOT})
        threads = [self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply")), self.thread()]
        run = {"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T22:00:04Z"}
        for status in ("queued", "in_progress"):
            with self.subTest(status=status):
                action, reason, actor = self.plan(timeline=timeline, threads=threads, recent=[dict(run, status=status)])
                self.assertEqual((action, actor), ("skip", ""))
                self.assertIn("still going", reason)
        completed = dict(run, status="completed", conclusion="success")
        action, _, actor = self.plan(timeline=timeline, threads=threads, recent=[completed])
        self.assertEqual((action, actor), ("dispatch", "maintainer"))

    def test_main_never_acts_for_a_blocked_person(self):
        threads = [self.escalated(self.reply("2026-12-05T22:00:00Z", "triage: apply"))]
        responses = {
            ("api", "repos/octo/repo/pulls/14"): json.dumps(self.pr()),
            ("api", "repos/octo/repo", "--jq", ".default_branch"): "main\n",
            ("api", "repos/octo/repo/collaborators/maintainer/permission"): '{"permission":"admin"}',
        }
        for blocked, dispatched in (("", True), ("someone, Maintainer", False)):
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "BLOCKED_USERS": blocked}
            with self.subTest(blocked=blocked), patch.object(triage_sweep.os, "environ", env), \
                    redirect_stdout(StringIO()), \
                    patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: responses[tuple(args)]), \
                    patch.object(triage_sweep, "fetch_timeline", return_value=self.timeline(self.LOCK)), \
                    patch.object(triage_sweep, "fetch_threads", return_value=threads), \
                    patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=[]) as recent, \
                    patch.object(triage_sweep, "fetch_triage_runs", return_value=[]), \
                    patch.object(triage_sweep, "fetch_dispatched_triage_runs", return_value=[]), \
                    patch.object(triage_sweep, "wait_until_dispatched", return_value=True), \
                    patch.object(triage_sweep, "run_gh") as dispatch:
                self.assertEqual(triage_sweep.main(), 0)
                self.assertEqual(dispatch.called, dispatched)
                if dispatched:
                    dispatch.assert_called_once_with(
                        triage_sweep.dispatch_command("octo/repo", "main", 14, "abc123", "maintainer"), False)
                    recent.assert_any_call("octo/repo", "2026-12-05T22:00:00Z")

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
                              "💬 **Explained** ([question](https://example.test/#discussion_r77)): Details.")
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
                   gates_pages=None, live_head="abc123", failed_read=None, sweep_runs=(), dispatched=None,
                   triage_runs=(), live_changes=None, recent=()):
        calls = []
        runs_api = "repos/octo/repo/actions/workflows/sdd-gates.yml/runs?head_sha=abc123&per_page=100"
        pr_api = "repos/octo/repo/pulls/14"
        if gates_pages is None:
            gates_pages = [{"workflow_runs": []}]
        responses = {
            ("api", pr_api): json.dumps(self.pr(
                body="Closes #3", labels=[{"name": name} for name in labels],
                head={"repo": {"full_name": "octo/repo"}, "sha": "abc123", "ref": "feature/x"})),
            ("api", pr_api, "--jq", ".head.sha"): live_head + "\n",
            ("api", "--paginate", "--slurp", runs_api): json.dumps(gates_pages),
            ("api", "repos/octo/repo", "--jq", ".default_branch"): "main\n",
            ("api", "repos/octo/repo/collaborators/maintainer/permission"): '{"permission":"admin"}',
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
                patch.object(triage_sweep, "fetch_threads", return_value=threads), \
                patch.object(triage_sweep, "refresh_index") as refresh_index, \
                patch.object(triage_sweep, "fetch_timeline",
                             return_value=self.timeline() if timeline is None else timeline), \
                patch.object(triage_sweep, "fetch_timeline_pages",
                             return_value=[self.timeline() if timeline is None else timeline]), \
                patch.object(triage_sweep, "fetch_triage_runs", return_value=list(triage_runs)), \
                patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=list(recent)), \
                patch.object(triage_sweep, "fetch_sweep_runs", return_value=list(sweep_runs)), \
                patch.object(triage_sweep, "fetch_dispatched_triage_runs",
                             side_effect=AssertionError("unexpected run listing") if dispatched is None
                             else lambda repo, since: listing(dispatched)), \
                patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(triage_sweep.time, "sleep", side_effect=lambda s: clock.__setitem__(0, clock[0] + s)), \
                patch.object(triage_sweep, "run_gh", side_effect=run_gh):
            self.assertEqual(triage_sweep.main(), 0)
        self.waited = clock[0]
        self.index_writes = refresh_index.call_count
        return calls, out.getvalue()

    def test_late_competing_run_leaves_the_grouped_response_available_for_the_next_sweep(self):
        response = triage_sweep.triage_decisions.Response(
            401, "maintainer", "2026-12-05T22:00:00Z", "apply", ("E11",), "a" * 12, "")
        competitor = {"id": 7, "display_title": "SDD review triage: PR #14", "status": "queued",
                      "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        threads = [self.resolved_escalation()]
        with patch.object(triage_sweep.triage_decisions.View, "choose", return_value=response), \
                patch.object(triage_sweep, "original_response", return_value=True):
            calls, _ = self.run_reopen([], threads, labels=["sdd:needs-input"], dispatched=[[competitor]])
            self.assertEqual((self.index_writes, calls, self.waited), (0, [], 0))

            listed = dict(competitor, id=8, created_at="2099-01-01T00:00:00Z")
            calls, _ = self.run_reopen([], threads, labels=["sdd:needs-input"], dispatched=[[], [listed]])
            self.assertEqual((self.index_writes, len(calls)), (1, 1))
            self.assertIn("decision_id=401", calls[0])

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

    def copilot_request(self, at):
        return {"event": "review_requested", "created_at": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "actor": {"login": "maintainer", "type": "User"}, "requested_reviewer": self.COPILOT}

    @staticmethod
    def waiting_run(number, at):
        return {"display_title": f"SDD triage sweep: wait for PR #{number}", "created_at": at}

    def test_waiting_runs_are_named_for_the_sweep_and_never_start_another(self):
        workflow = (ROOT / ".github/workflows/sdd-triage-sweep.yml").read_text(encoding="utf-8")
        title = re.search(r"format\('([^']*)', inputs\.pr \|\| github\.event\.pull_request\.number\)", workflow).group(1)
        match = triage_sweep.WAITER_TITLE.search(title.replace("{0}", "14"))
        self.assertEqual(match and match.group(1), "14")
        starters = json.loads(re.search(r"START_WAITER: \$\{\{ contains\(fromJSON\('(\[[^']*\])'\), github\.event_name\)",
                                        workflow).group(1))
        self.assertNotIn("workflow_dispatch", starters)
        self.assertNotIn("pull_request", starters)

    @staticmethod
    def recovery_job():
        workflow = (ROOT / ".github/workflows/sdd-triage-sweep.yml").read_text(encoding="utf-8")
        before, job = workflow.split("\n  recover:\n", 1)
        job, *after = re.split(r"\n  (?=\w[\w-]*:\n)", job, maxsplit=1)
        return job, before + "".join(after)

    def test_recovery_is_a_separate_default_branch_job_after_triage(self):
        job, other_jobs = self.recovery_job()
        self.assertNotIn("SDD_CI_STATE_KEY", other_jobs)
        self.assertNotIn("SDD_CI_VARIABLES_TOKEN", other_jobs)
        self.assertIn("SDD_CI_VARIABLES_TOKEN: ${{ secrets.SDD_CI_VARIABLES_TOKEN }}", job)
        self.assertIn("!inputs.handoff", job)
        self.assertIn("statuses: read", job)
        self.assertNotIn("--recover-ci", other_jobs)
        for guard in ("needs: [resolve, sweep]", "needs.sweep.result == 'success'",
                      "vars.AGENTIC_WORKFLOWS == 'on'", "vars.SDD_AUTO_FIX_CI == 'on'",
                      "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)",
                      "github.event_name != 'pull_request'", "!inputs.wait",
                      "group: sdd-ci-recovery-pr-${{ matrix.pr }}", "cancel-in-progress: false",
                      "name: sdd-ci-recovery", "deployment: false", "persist-credentials: false",
                      "ref: ${{ github.sha }}", "SDD_CI_STATE_KEY: ${{ secrets.SDD_CI_STATE_KEY }}",
                      "python3 tooling/ci/triage_sweep.py --recover-ci"):
            self.assertIn(guard, job)
        self.assertNotIn("contents: write", job)
        self.assertNotIn("SDD_AUTO_CONTINUE", job)

    def test_recovery_uses_discovery_or_a_single_direct_sweep_target(self):
        job, _ = self.recovery_job()
        admission = " ".join(job.split("    if: >-", 1)[1].split("    runs-on:", 1)[0].split())
        self.assertIn("!inputs.wait && !inputs.handoff && !inputs.requested_at", admission)
        self.assertIn("needs.resolve.result == 'success' && needs.resolve.outputs.prs && "
                      "needs.resolve.outputs.prs != '[]'", admission)
        direct = admission.split("needs.resolve.result == 'skipped' && !needs.resolve.outputs.prs && (", 1)[1]
        self.assertIn("github.event_name == 'issue_comment' && github.event.issue.pull_request && "
                      "github.event.issue.state == 'open' && github.event.comment.user.type == 'User' && "
                      "github.event.issue.number > 0", direct)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.pr > 0", direct)
        self.assertCountEqual(re.findall(r"github.event_name == '(\w+)'", direct),
                              ["issue_comment", "workflow_dispatch"])
        matrix = " ".join(job.split("      matrix:", 1)[1].split("    permissions:", 1)[0].split())
        self.assertIn("fromJSON(needs.resolve.outputs.prs || format('[{0}]', "
                      "toJSON(inputs.pr || github.event.issue.number)))", matrix)

    def test_recovery_default_off_never_enters_the_ordinary_sweep(self):
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "octo/repo", "PR": "14"}, clear=True), \
                patch.object(sys, "argv", ["triage_sweep.py", "--recover-ci"]), \
                patch.dict(sys.modules, {"triage_sweep": triage_sweep}), \
                patch.object(subprocess, "run", side_effect=AssertionError("unexpected live command")), \
                redirect_stdout(StringIO()):
            self.assertEqual(triage_sweep.main(), 0)

    def test_a_review_request_without_a_waiting_run_needs_one(self):
        now = datetime(2026, 12, 9, 15, 0, tzinfo=timezone.utc)
        timeline = self.timeline(self.copilot_request(now - timedelta(minutes=5)))
        requested = "2026-12-09T14:55:00Z"

        def needs(tl=timeline, runs=(), at=now):
            return triage_sweep.needs_waiter(tl, 14, lambda since: list(runs), at)

        self.assertEqual(needs(), requested)
        # A waiting run for this pull request since the request covers it; one for another pull request, or
        # one from before the request, doesn't.
        self.assertEqual(needs(runs=[self.waiting_run(14, "2026-12-09T14:55:02Z")]), "")
        delayed = self.waiting_run(14, "2026-12-09T14:59:00Z")
        for hint, expected in (("2026-12-09T14:50:00Z", requested), (requested, ""), ("malformed", requested)):
            with self.subTest(hint=hint):
                run = dict(delayed, display_title=f"{delayed['display_title']} requested {hint}")
                self.assertEqual(needs(runs=[run]), expected)
        self.assertEqual(needs(runs=[self.waiting_run(15, "2026-12-09T14:55:02Z"),
                                     self.waiting_run(14, "2026-12-09T14:50:00Z"),
                                     {"display_title": "Fix the parser", "created_at": "2026-12-09T14:55:02Z"}]),
                         requested)
        # Too fresh for its own review_requested run to show, too old to matter, or already reviewed.
        self.assertEqual(needs(at=now - timedelta(minutes=4, seconds=30)), "")
        self.assertEqual(needs(at=now + timedelta(hours=3)), "")
        reviewed = {"event": "reviewed", "submitted_at": "2026-12-09T14:58:00Z", "user": self.COPILOT}
        self.assertEqual(needs(tl=self.timeline(self.copilot_request(now - timedelta(minutes=5)), reviewed)), "")
        self.assertEqual(needs(tl=self.timeline()), "")

    def test_activity_sweeps_start_one_waiting_run_for_a_request_that_started_none(self):
        # A push resolved a merge conflict: the ruleset requested Copilot's review, but GitHub started no
        # review_requested run while the pull request still counted as conflicted.
        timeline = self.timeline(self.copilot_request(datetime.now(timezone.utc) - timedelta(minutes=3)))
        wait = ["workflow", "run", "sdd-triage-sweep.yml", "--repo", "octo/repo", "--ref", "main",
                "-f", "pr=14", "-f", "wait=true", "-f", f"requested_at={timeline[-1]['created_at']}"]
        calls, out = self.run_reopen([], [], env={"START_WAITER": "true"}, timeline=timeline)
        self.assertEqual(calls, [wait])
        self.assertIn("started a run that waits for the requested Copilot review", out)
        # Waiting and dispatched runs never start one, so a review that never lands can't loop.
        self.assertEqual(self.run_reopen([], [], env={"START_WAITER": "false"}, timeline=timeline)[0], [])
        self.assertEqual(self.run_reopen([], [], timeline=timeline)[0], [])
        # One waiting run per request.
        since = timeline[-1]["created_at"]
        self.assertEqual(self.run_reopen([], [], env={"START_WAITER": "true"}, timeline=timeline,
                                         sweep_runs=[self.waiting_run(14, since)])[0], [])
        calls, out = self.run_reopen([], [], env={"START_WAITER": "true"}, timeline=timeline, fail="workflow")
        self.assertIn("::warning::PR #14: couldn't start a run that waits for Copilot's review", out)

    def test_sweep_reruns_gates_until_needs_input_is_set(self):
        # Copilot resolved the escalation without a decision, and no event ran SDD gates since.
        calls, out = self.run_reopen([], [self.resolved_escalation()])
        self.assertEqual(calls, [["workflow", "run", "sdd-gates.yml", "--repo", "octo/repo", "--ref", "feature/x",
                                  "-f", "pr=14"]])
        self.assertIn("PR #14: skip:", out)
        # Once SDD gates set sdd:needs-input, nothing more; nor for a decided thread.
        self.assertEqual(self.run_reopen([], [self.resolved_escalation()], labels=["sdd:needs-input"])[0], [])
        decided = self.resolved_escalation(self.reply("2026-12-05T22:00:00Z", "triage: reject Not reachable."))
        self.assertEqual(self.run_reopen([], [decided])[0], [])
        # A blocked person's decision doesn't count.
        calls, _ = self.run_reopen([], [decided], {"BLOCKED_USERS": "maintainer"})
        self.assertEqual([c[:2] for c in calls], [["workflow", "run"]])
        # A failed dispatch is retried on the next sweep and doesn't stop the rest of the sweep.
        calls, out = self.run_reopen([], [self.resolved_escalation()], fail="workflow")
        self.assertEqual(calls, [])
        self.assertIn("::warning::PR #14: couldn't rerun SDD gates", out)
        self.assertIn("PR #14: skip:", out)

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
                    "created_at": f"2026-12-05T22:{timestamp}:00Z"}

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

    def test_sweep_dispatches_when_only_ineligible_completed_runs_exist(self):
        pages = [{"workflow_runs": [
            {"event": "workflow_dispatch", "status": "completed", "conclusion": "failure", "id": 1},
            {"event": "pull_request", "status": "completed", "conclusion": "success", "id": 2},
            {"event": "pull_request", "status": "completed", "conclusion": "failure", "id": 3,
             "pull_requests": [{"number": 15}]},
        ]}]
        calls, _ = self.run_reopen([], [self.resolved_escalation()], gates_pages=pages)
        self.assertEqual(calls, [["workflow", "run", "sdd-gates.yml", "--repo", "octo/repo", "--ref", "feature/x",
                                  "-f", "pr=14"]])

    def test_sweep_requires_a_confirmed_live_head_and_a_successful_run_listing(self):
        threads = [self.resolved_escalation()]
        for pages in ([{"workflow_runs": []}], [{"workflow_runs": [
            {"event": "pull_request", "status": "completed", "conclusion": "cancelled", "id": 1},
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

    def test_a_decision_after_the_round_started_counts_even_before_the_escalation(self):
        # The round took its lock at 21:45 and escalated at 21:50; the 21:47 decision may not have been read.
        early = self.reply("2026-12-05T21:47:00Z", "triage: apply")
        thread = dict(self.thread("copilot-pull-request-reviewer", True, early, self.escalation()), id="T5",
                      resolvedBy={"login": "github-actions"})
        decides = lambda login: login == "maintainer"
        self.assertEqual(triage_sweep.undecided_resolutions([thread], decides, ["2026-12-05T21:45:00Z"]), [])
        self.assertEqual(triage_sweep.review_thread_counts([dict(thread, isResolved=False)], decides,
                                                           ["2026-12-05T21:45:00Z"]), (1, []))
        # Before that round started, it was read: it doesn't count.
        self.assertEqual(triage_sweep.undecided_resolutions([thread], decides, ["2026-12-05T21:48:00Z"]), [thread])

    def test_gates_count_flags_escalations_resolved_without_a_decision(self):
        decides = lambda login: login == "maintainer"
        undecided = self.resolved_escalation()
        decided = dict(self.resolved_escalation(self.reply("2026-12-05T22:00:00Z", "triage: reject No.")), id="T2")
        open_escalation = dict(self.thread("copilot-pull-request-reviewer", False, self.escalation()), id="T3")
        self.assertEqual(triage_sweep.review_thread_counts([undecided, decided, open_escalation], decides),
                         (2, ["T1", "T3"]))
    def test_counts_escalations_that_wait_on_a_person(self):
        decides = lambda login: login == "maintainer"
        later, answer = "2026-12-05T22:00:00Z", "2026-12-05T22:05:00Z"

        def open_thread(tid, *replies):
            return dict(self.thread("copilot-pull-request-reviewer", False, *replies), id=tid)

        threads = [
            open_thread("A", self.escalation()),
            # A plain reply used to hide the escalation from SDD gates (#89).
            open_thread("B", self.escalation(), self.reply(later, "Looks fine to me")),
            open_thread("C", self.escalation(), self.reply(later, "triage: explain why"),
                        self.triaged(answer, "💬 **Explained** ([question](u)): because.")),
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
        applied = self.triaged("2026-12-05T22:01:00Z", "Applied in fix(ci): handled.")
        question = self.reply("2026-12-05T22:02:00Z", "triage: explain why", rid=77)
        answer = self.triaged("2026-12-05T22:03:00Z",
                              "💬 **Explained** ([question](https://example.test/#discussion_r77)): Details.")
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

        never_escalated = dict(self.thread("copilot-pull-request-reviewer", False, applied, question), id="T2")
        self.assertEqual(triage_sweep.review_thread_counts([never_escalated], decides), (1, []))

    def test_gates_count_mode_writes_its_outputs(self):
        threads = [dict(self.thread("copilot-pull-request-reviewer", False, self.escalation()), id="T9"),
                   dict(self.thread(), id="T8")]
        calls, out = self.run_reopen(["--count-review-threads"], threads)
        self.assertEqual(calls, [])
        self.assertIn("unresolved=2\nescalated=1\nescalated_ids=T9\n", out)
        self.assertIn("Count evidence: timeline pages 1 (events per page: 2); triage locks 0 (latest: none).", out)
        self.assertIn("Counted T9 (unresolved): root none, pending decision none, last triage reply 0, "
                      "decision cutoff 2026-12-05T21:50:00Z, waiting escalation 0.", out)
        # The evidence names IDs and times only, never comment bodies or logins.
        self.assertNotIn("Off by one", out)
        self.assertNotIn("Escalated:", out)
        self.assertNotIn("github-actions", out)

    def test_count_evidence_never_fails_the_count_on_a_permission_it_alone_needs(self):
        # Counting an unresolved thread without an escalation needs no permission; the evidence reads its decision.
        threads = [dict(self.thread("copilot-pull-request-reviewer", False,
                                    self.reply("2026-12-05T22:00:00Z", "triage: apply", "someone")), id="T6")]

        def unavailable(login):
            raise triage_sweep.PermissionUnavailable(f"Cannot confirm repository permission for @{login}.")
        with patch.object(triage_sweep, "permission_checker", return_value=unavailable):
            calls, out = self.run_reopen(["--count-review-threads"], threads)
        self.assertEqual(calls, [])
        self.assertIn("unresolved=1\nescalated=0\nescalated_ids=\n", out)
        self.assertIn("::warning::Count evidence unavailable: a repository permission could not be confirmed.", out)
        self.assertNotIn("someone", out)

    def test_count_evidence_shows_the_decision_cutoff_and_short_timeline_pages(self):
        # #183: a decision the round after the newest lock carried out stops counting only when that lock is
        # visible. Without it, the evidence points at the cutoff that made the thread count.
        decision = self.reply("2026-12-05T22:00:00Z", "triage: apply", rid=60)
        thread = dict(self.thread("copilot-pull-request-reviewer", True, decision,
                                  dict(self.triaged("2026-12-05T22:10:00Z", "Applied in fix(ci): x."), databaseId=70)),
                      id="T7")
        thread["comments"][0]["databaseId"] = 50
        decides = lambda login: login == "maintainer"
        locks = [self.LOCK["created_at"], "2026-12-05T22:05:00Z"]
        self.assertEqual(triage_sweep.review_thread_counts([thread], decides, locks), (0, []))
        self.assertEqual(triage_sweep.count_diagnostics([thread], decides, locks, [100, 87])[1:], [])
        self.assertEqual(triage_sweep.review_thread_counts([thread], decides, locks[:1]), (1, []))
        lines = triage_sweep.count_diagnostics([thread], decides, locks[:1], [100, 40, 87])
        self.assertEqual(lines, [
            "Count evidence: timeline pages 3 (events per page: 100, 40, 87); triage locks 1 "
            "(latest: 2026-12-05T21:45:00Z).",
            "::warning::A timeline page before the last one is short; lock events may be missing "
            "from the review thread count.",
            "Counted T7 (resolved, decision not carried out): root 50, pending decision 60, last triage reply 70, "
            "decision cutoff 2026-12-05T21:45:00Z, waiting escalation none."])
    def test_selects_the_pull_requests_an_event_concerns(self):
        other = self.pr(number=15, head={"repo": {"full_name": "octo/repo"}, "sha": "def456"})
        closed = self.pr(number=16, state="closed")
        responses = {
            ("api", "repos/octo/repo/pulls/14"): self.pr(),
            ("api", "--paginate", "--slurp", "repos/octo/repo/commits/abc123/pulls?per_page=100"):
                [[self.pr(), other], [closed]],
            ("api", "--paginate", "--slurp", "repos/octo/repo/pulls?state=open&per_page=100"):
                [[self.pr(), other]],
        }
        with patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: json.dumps(responses[tuple(args)])):
            self.assertEqual([p["number"] for p in triage_sweep.select_prs("octo/repo", "14", "")], [14])
            self.assertEqual([p["number"] for p in triage_sweep.select_prs("octo/repo", "", "abc123")], [14])
            self.assertEqual([p["number"] for p in triage_sweep.select_prs("octo/repo", "", "")], [14, 15])
            self.assertEqual([p["number"] for p in triage_sweep.select_prs("octo/repo", "14", "abc123")], [14])

    def test_resolves_every_trigger_to_pr_numbers_and_overlap_dedupes(self):
        sha = "a" * 40
        head = {"repo": {"full_name": "octo/repo"}, "sha": sha}
        fork = self.pr(number=16, head=dict(head, repo={"full_name": "stranger/repo"}))
        responses = {
            ("api", "--paginate", "--slurp", f"repos/octo/repo/commits/{sha}/pulls?per_page=100"):
                [[self.pr(head=head), fork, self.pr(number=17, state="closed", head=head)]],
            ("api", "--paginate", "--slurp", "repos/octo/repo/pulls?state=open&per_page=100"):
                [[self.pr(head=head), self.pr(number=15)]],
        }
        with patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: json.dumps(responses[tuple(args)])):
            self.assertEqual(triage_sweep.resolve_numbers("octo/repo", "14", ""), [14])
            self.assertEqual(triage_sweep.resolve_numbers("octo/repo", "", sha), [14])
            self.assertEqual(triage_sweep.resolve_numbers("octo/repo", "", ""), [14, 15])
        # Overlapping inputs resolve to the same PR job. A later execution skips
        # when the earlier dispatch is visible; delayed visibility may still permit duplicates.
        self.assertEqual(self.plan()[0], "dispatch")
        run = {"display_title": "Running Triage PR #14", "created_at": "2099-01-01T00:00:00Z", "status": "queued",
               "conclusion": None}
        self.assertEqual(self.plan(runs=[run])[0], "skip")

    def test_writer_requires_a_single_canonical_pr_before_any_lookup(self):
        for value in ("", "#", " ", "0", "00", "-1", "1e2", "012", "#14", "14 ", "14,15", "14\n15", "１４"):
            with self.subTest(value=value), patch.dict(os.environ, {"GITHUB_REPOSITORY": "octo/repo", "PR": value},
                                                       clear=True), redirect_stdout(StringIO()) as out, \
                    patch.object(sys, "argv", ["triage_sweep.py", "--sweep-one"]), \
                    patch.object(triage_sweep, "gh_text", side_effect=AssertionError("unexpected discovery")):
                self.assertEqual(triage_sweep.main(), 1)
                self.assertIn("::error::", out.getvalue())

    def test_resolver_normalizes_legacy_numbers_and_rejects_unscoped_targets(self):
        for value, event, expected in ((" #014 ", "workflow_dispatch", "prs=[14]"),
                                       ("0014", "workflow_dispatch", "prs=[14]"),
                                       ("#", "workflow_dispatch", ""), (" ", "workflow_dispatch", ""),
                                       ("0", "workflow_dispatch", ""), ("", "workflow_run", ""),
                                       ("", "check_run", ""), ("", "issue_comment", "")):
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": value, "GITHUB_EVENT_NAME": event}
            with self.subTest(value=value, event=event), patch.dict(os.environ, env, clear=True), \
                    patch.object(sys, "argv", ["triage_sweep.py", "--resolve"]), redirect_stdout(StringIO()) as out, \
                    patch.object(triage_sweep, "gh_text", side_effect=AssertionError("unexpected broad lookup")):
                self.assertEqual(triage_sweep.main(), 0 if expected else 1)
                self.assertTrue(out.getvalue().startswith(expected or "::error::"))

    def test_shared_revision_discovers_all_pages_including_drafts_but_no_forks_or_old_heads(self):
        sha = "b" * 40
        head = dict(self.pr()["head"], sha=sha)
        first = self.pr(head=head)
        pages = [[first, self.pr(number=15, head=dict(head, repo={"full_name": "fork/repo"}))],
                 [self.pr(number=16), first, self.pr(number=17, head=head, draft=True),
                  self.pr(number=18, head=head, state="closed")]]
        env = {"GITHUB_REPOSITORY": "octo/repo", "HEAD_SHA": sha, "GITHUB_EVENT_NAME": "check_run"}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["triage_sweep.py", "--resolve"]), \
                patch.object(triage_sweep, "gh_text", return_value=json.dumps(pages)) as gh, \
                redirect_stdout(StringIO()) as out:
            self.assertEqual(triage_sweep.main(), 0)
            gh.assert_called_once_with(["api", "--paginate", "--slurp", f"repos/octo/repo/commits/{sha}/pulls?per_page=100"],
                                       timeout=None)
            self.assertEqual(out.getvalue().strip(), "prs=[14, 17]")

    def test_head_completion_routes_only_eligible_prs_and_skips_visible_dispatch(self):
        sha = "a" * 40
        head = {"repo": {"full_name": "octo/repo"}, "sha": sha, "ref": "feature/x"}
        prs = [self.pr(head=head), self.pr(number=15, draft=True, head=head),
               self.pr(number=16, head=dict(head, repo={"full_name": "stranger/repo"})),
               self.pr(number=17, state="closed", head=head), self.pr(number=18)]
        responses = {
            ("api", "--paginate", "--slurp", f"repos/octo/repo/commits/{sha}/pulls?per_page=100"):
                json.dumps([prs]),
            ("api", "repos/octo/repo/pulls/14"): json.dumps(prs[0]),
            ("api", "repos/octo/repo", "--jq", ".default_branch"): "main\n",
            ("api", "repos/octo/repo/collaborators/requester/permission"): '{"permission":"write"}',
        }
        runs = []
        env = {"GITHUB_REPOSITORY": "octo/repo", "HEAD_SHA": sha}
        with patch.object(triage_sweep.os, "environ", env), redirect_stdout(StringIO()) as out, \
                patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: responses[tuple(args)]), \
                patch.object(triage_sweep, "fetch_timeline", return_value=self.timeline()) as timeline, \
                patch.object(triage_sweep, "fetch_threads", return_value=[self.thread()]) as threads, \
                patch.object(triage_sweep, "fetch_triage_runs", side_effect=lambda repo: list(runs)), \
                patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(triage_sweep, "fetch_dispatched_triage_runs", return_value=[]), \
                patch.object(triage_sweep, "wait_until_dispatched", return_value=True), \
                patch.object(triage_sweep, "run_gh") as dispatch:
            self.assertEqual(triage_sweep.main(), 0)
            dispatch.assert_called_once_with(triage_sweep.dispatch_command("octo/repo", "main", 14, sha, "requester"), False)
            # Simulate a later head-commit completion caused by triage, once the dispatch is visible.
            runs.append({"display_title": "SDD review triage: PR #14", "created_at": "2026-12-05T22:23:00Z", "status": "queued"})
            dispatch.reset_mock()
            self.assertEqual(triage_sweep.main(), 0)
            dispatch.assert_not_called()
        self.assertEqual([entry.args for entry in timeline.call_args_list], [("octo/repo", 14)] * 2)
        self.assertEqual([entry.args for entry in threads.call_args_list], [("octo/repo", 14)] * 2)
        self.assertIn("PR #15: skip: draft", out.getvalue())
        self.assertIn("PR #16: skip: the branch isn't in this repository", out.getvalue())
        self.assertIn("PR #14: skip: triage was already started", out.getvalue())

    def test_event_without_untriaged_threads_never_loads_triage_runs_or_dispatches(self):
        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14"}
        responses = {
            ("api", "repos/octo/repo/pulls/14"): json.dumps(self.pr()),
            ("api", "--paginate", "--slurp", "repos/octo/repo/issues/14/timeline?per_page=100"):
                json.dumps([self.timeline()]),
        }
        with patch.object(triage_sweep.os, "environ", env), redirect_stdout(StringIO()) as out, \
                patch.object(triage_sweep, "fetch_triage_runs", side_effect=AssertionError("unexpected run lookup")), \
                patch.object(triage_sweep, "run_gh", side_effect=AssertionError("unexpected write")), \
                patch.object(triage_sweep, "gh_text", side_effect=lambda args, **kw: responses[tuple(args)]) as gh, \
                patch.object(triage_sweep, "fetch_threads", return_value=[self.thread("a-person")]) as threads:
            self.assertEqual(triage_sweep.main(), 0)
        self.assertEqual([tuple(call.args[0]) for call in gh.call_args_list], list(responses))
        threads.assert_called_once_with("octo/repo", 14)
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

    def test_pre_run_review_needs_an_exact_request_and_live_confirmation(self):
        requested = self.timeline()[0]["created_at"]
        newer = dict(self.timeline()[0], created_at="2026-12-05T21:30:00Z")
        clear = self.pr(requested_reviewers=[])
        for hint, timeline, live, expected in (
            (requested, self.timeline(), clear, True),
            ("", self.timeline(), clear, False),
            ("2026-12-05T21:26:00Z", self.timeline(), clear, False),
            (requested, self.timeline(newer), clear, False),
            (requested, self.timeline(), self.pr(), False),
            (requested, self.timeline(), self.pr(requested_reviewers=[self.COPILOT]), False),
            (requested, self.timeline(), self.pr(requested_reviewers=[{}]), False),
            (requested, [self.timeline()[0], dict(self.timeline()[1], user={"login": "person"})], clear, False),
        ):
            with self.subTest(hint=hint, timeline=timeline, live=live):
                clock = [0]
                with patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]):
                    landed = triage_sweep.wait_for_review(
                        lambda remaining: timeline, lambda s: clock.__setitem__(0, clock[0] + s),
                        timeout=40, not_before="2026-12-05T21:31:00Z",
                        requested_at=hint, load_pr=lambda remaining: live)
                self.assertIs(landed, expected)
                self.assertEqual(clock[0], 0 if expected else 40)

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

    def test_recovery_cli_charges_all_reads_to_deadline_and_checks_live_reviewers(self):
        clock = [0]
        calls = []

        def read(args, *, timeout):
            calls.append((args, timeout))
            clock[0] += 2
            return {"repos/octo/repo/actions/runs/99": "2026-12-05T21:31:00Z",
                    "repos/octo/repo/issues/14/timeline?per_page=100": json.dumps([self.timeline()]),
                    "repos/octo/repo/pulls/14": json.dumps(self.pr(requested_reviewers=[]))}[
                        next(arg for arg in args if arg.startswith("repos/"))]

        env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "GITHUB_RUN_ID": "99",
               "REQUESTED_AT": self.timeline()[0]["created_at"], "WAIT_SECONDS": "900"}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--wait-review"]), \
                patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(triage_sweep.time, "sleep", side_effect=AssertionError("unnecessary sleep")), \
                patch.object(triage_sweep, "gh_text", side_effect=read), redirect_stdout(StringIO()) as out:
            self.assertEqual(triage_sweep.main(), 0)
            self.assertIn("landed=true", out.getvalue())
            self.assertEqual([timeout for _, timeout in calls], [600, 598, 596])
            os.environ["REQUESTED_AT"] = "2026-13-01T10:00:00Z"
            self.assertEqual(triage_sweep.main(), 1)
            self.assertEqual(len(calls), 3)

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
        return {"databaseId": n, "url": f"u{n}", "createdAt": at, "body": body,
                "authorAssociation": "OWNER" if author is self.OWNER else "NONE", "author": author}

    def thread(self, tid, *comments):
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

    def snapshot(self, threads, locks=("2026-12-08T01:00:00Z",), rounds=0, evidence=None, decision_id="", group=None):
        """Runs the thread snapshot step against fake `gh` responses and returns threads.json. The step's
        outputs (GITHUB_OUTPUT) are in self.outputs."""
        def gh(args, **kwargs):
            query = next((a[6:] for a in args if a.startswith("query=")), "")
            if args[:3] == ["gh", "api", "repos/octo/repo/collaborators/owner/permission"]:
                data = {"permission": "admin"}
            elif args[:2] == ["gh", "api"] and "/collaborators/" in args[2]:
                data = {"permission": "read"}
            elif "LABELED_EVENT" in query:
                data = {"data": {"repository": {"pullRequest": {"timelineItems": {"nodes": [
                    {"createdAt": t, "label": {"name": "sdd:review-triage"}} for t in locks]}}}}}
            elif "reviewThreads" in query:
                data = {"data": {"repository": {"pullRequest": {"reviewThreads": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": threads}}}}}
            else:
                summary = {"body": "### Review triage: round 1" + self.FOOTER, "author": self.TRIAGE}
                data = {"data": {"repository": {"pullRequest": {"comments": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [summary] * rounds + ([group] if group else [])}}}}}
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps(data), stderr="")

        script = self.block("      - name: Write the review threads for the agent\n",
                            "\n          PY\n", 10).split("python3 -I - <<'PY'\n", 1)[1]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "threads.json")
            outputs = Path(tmp, "outputs")
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "THREADS_JSON": str(out), "GITHUB_OUTPUT": str(outputs),
                   "GITHUB_STEP_SUMMARY": str(Path(tmp, "summary")),
                   "TRUSTED_USERS": "Copilot copilot-pull-request-reviewer github-actions", "BLOCKED_USERS": "",
                   "EVIDENCE": json.dumps(evidence), "DECISION_ID": decision_id}
            with patch.dict(os.environ, env), patch("subprocess.run", side_effect=gh), redirect_stdout(StringIO()):
                exec(compile(script, "snapshot", "exec"), {"__name__": "__main__"})
            self.outputs = dict(line.split("=", 1) for line in outputs.read_text(encoding="utf-8").splitlines())
            return json.loads(out.read_text(encoding="utf-8"))

    def test_reply_budget_reserves_groups_then_oldest_human_requests_before_other_findings(self):
        evidence = {"head": "a" * 40, "branch": "feature"}
        finding = self.thread("new", self.comment(99, self.COPILOT, "2026-12-08T00:01:00Z", "Finding"))
        threads = [finding]
        for i in reversed(range(1, 32)):
            cmd = self.comment(100 + i, self.OWNER, f"2026-12-08T01:10:{i:02d}Z", "triage: apply")
            t = self.escalated(f"T{i}", cmd)
            t["comments"]["nodes"][0]["databaseId"] = i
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
                          "body": "Applied in fix.\nEvidence: passed at `aaaaaaaaaaaa`: regression.", "output_id": output})
            if not guard["resolved"]:
                items.append({"type": "resolve_pull_request_review_thread", "thread_id": guard["thread"],
                              "depends-on": output})
        triage_sweep.triage_decisions.check_inline_outputs(guards, items)
        group = self.comment(401, self.OWNER, "2026-12-08T01:11:00Z", "triage: apply E41 E42 @0123456789ab")
        data = self.snapshot(threads, evidence=evidence, decision_id="401", group=group)
        self.assertEqual({g["root"] for g in json.loads(self.outputs["inline_guards"])}, set(range(1, 29)))
        self.assertEqual(data["overflow"], [29, 30, 31, 99])
        self.assertIn("sdd:re-triage", self.outputs["route"])
        self.assertIn("E29", self.outputs["route"])
        # Selected escalations have no pending inline action until the trusted
        # validator binds the group. They must survive even a full reservation.
        selected = []
        for i in range(41, 71):
            t = self.escalated(f"T{i}")
            t["comments"]["nodes"][0]["databaseId"] = i
            t["isResolved"] = i == 41
            selected.append(t)
        for verb, count, inline in (("apply", 2, 28), ("apply", 30, 0), ("resolve", 2, 0)):
            ids = set(range(41, 41 + count))
            body = f"triage: {verb} " + " ".join(f"E{i}" for i in sorted(ids)) + " @0123456789ab"
            data = self.snapshot(threads + selected[:count], evidence=evidence, decision_id="401",
                                 group=dict(group, body=body))
            rows = data["unresolved_threads"] + data["resolved_threads"]
            self.assertEqual({r["reply_to_comment_id"] for r in rows if not r["needs_action"]}, ids)
            self.assertEqual(len(json.loads(self.outputs["inline_guards"] or "[]")), inline)
            self.assertEqual(len(data["overflow"]), len(threads) - inline)
            self.assertEqual(len(rows), inline + count)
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
        t["comments"]["nodes"].append(dict(command, databaseId=5, url=url + "5", createdAt="2026-12-08T01:20:00Z"))
        data = self.snapshot([t], evidence=dict(evidence, head="b" * 40))
        guard = json.loads(self.outputs["inline_guards"])[0]
        self.assertEqual((guard["previous"], guard["source"], guard["resolved"]), (line, url + "5", True))
        self.assertEqual(data["resolved_threads"][0]["handoff_line"],
                         line.replace(url + "3", url + "5").replace(head, "b" * 40))
        self.assertEqual(data["resolved_threads"][0]["recheck_line"], f"Decision E1: [decision]({url}5)")
        self.assertEqual(self.precheck("pull_request_review", review, [t], ["2026-12-08T01:00:00Z"])["needs_triage"],
                         "true")

    def test_isolated_decision_scripts_have_all_local_imports(self):
        bundles = re.findall(r"for file in (triage_sweep\.py [^;]+); do", self.WORKFLOW)
        self.assertEqual(len(bundles), 2, "preparation and publication both use isolated helpers")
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
        for result, pending in [(done, False), (dict(done, body=done["body"].replace(url + "5", url + "3")), True),
                                (dict(done, body=done["body"].replace("Evidence:", "Skipped:")), True),
                                (dict(done, author=self.STRANGER), True), (dict(done, isMinimized=True), True)]:
            with self.subTest(result=result):
                t = dict(self.escalated("A", msg, handoff, again, result), isResolved=True)
                raw = dict(t, comments=t["comments"]["nodes"])
                self.assertEqual(triage_sweep.review_thread_counts([raw], lambda _: True, locks)[0], int(pending))
                self.assertEqual(self.precheck("pull_request_review", {"pull_request": {"number": 14}}, [t], locks)
                                 ["needs_triage"], str(pending).lower())
                self.snapshot([t], locks=locks, evidence={"head": "b" * 40, "branch": "x"})
                self.assertEqual(self.outputs["run_agent"], str(pending).lower())

    def test_untrusted_or_edited_handoff_never_suppresses_a_decision(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r3"
        command = dict(self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"), url=url)
        body = f"🙋 **Escalated:** blocked\n\nHandoff E1: [decision]({url}) on `branch` at `{'a' * 40}`"
        receipt = self.comment(4, self.TRIAGE, "2026-12-08T01:15:00Z", body + self.FOOTER)
        for bad in [dict(receipt, author=self.STRANGER), dict(receipt, lastEditedAt="2026-12-08T01:16:00Z"),
                    dict(receipt, isMinimized=True), dict(receipt, body=body.replace("E1:", "E2:") + self.FOOTER)]:
            t = self.escalated("PRRT_A", command, bad)
            row = self.snapshot([t], evidence={"head": "a" * 40, "branch": "branch"})["unresolved_threads"][0]
            self.assertEqual(row["decision"], "apply")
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

    def test_snapshot_names_each_decision_and_the_round_limit(self):
        replies = {"A": "triage: apply", "B": "triage: reject Not reachable.", "C": "triage: use a constant instead",
                   "D": "triage: explain why?"}
        threads = [self.escalated(t, self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", body)) for t, body in replies.items()]
        threads.append(self.escalated("E"))
        data = self.snapshot(threads, rounds=3)
        self.assertEqual((data["completed_rounds"], data["round_limit_reached"]), (3, True))
        decisions = {t["thread_id"]: (t["needs_action"], t["decision"]) for t in data["unresolved_threads"]}
        self.assertEqual(decisions, {"A": (True, "apply"), "B": (True, "reject"), "C": (True, "instructions"),
                                     "D": (True, "explain"), "E": (False, None)})
        self.assertFalse(self.snapshot(threads, rounds=2)["round_limit_reached"])

    def test_snapshot_counts_decisions_before_triage_replies_and_in_resolved_threads(self):
        copilot = self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", "Bug.")
        # #112: a decision posted before triage's first reply in the thread, at round 0 and at the round limit.
        early = self.thread("A", copilot, self.comment(3, self.OWNER, "2026-12-08T00:55:00Z", "triage: reject Not reachable."))
        for rounds in (0, 3):
            with self.subTest(rounds=rounds):
                data = self.snapshot([early, self.thread("B", copilot)], rounds=rounds)
                flags = {t["thread_id"]: (t["needs_action"], t["decision"]) for t in data["unresolved_threads"]}
                self.assertEqual(flags, {"A": (True, "reject"), "B": (True, None)})
                self.assertEqual([c["pending_decision"] for c in data["unresolved_threads"][0]["comments"]], [False, True])
        # #109: a resolved thread is listed only while a decision other than a reject waits for triage.
        apply = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply")
        applied = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "Applied in fix: x." + self.FOOTER)

        def resolved(tid, *replies):
            return dict(self.escalated(tid, *replies), isResolved=True)

        data = self.snapshot([resolved("A", apply), resolved("B", dict(apply, body="triage: reject No.")), resolved("C"),
                              resolved("D", apply, applied)], locks=("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z"))
        self.assertEqual(data["unresolved_threads"], [])
        self.assertEqual([(t["thread_id"], t["needs_action"], t["decision"]) for t in data["resolved_threads"]],
                         [("A", True, "apply")])
        self.assertFalse(data["explain_only"])

    def copilot(self, tid, path="docs/guide.md", body="`recieve` is misspelled; use `receive`.", *replies):
        """An untriaged Copilot code review thread."""
        return dict(self.thread(tid, self.comment(1, self.COPILOT, "2026-12-08T00:50:00Z", body), *replies), path=path)

    def test_snapshot_routes_a_few_short_copilot_threads_to_the_cheap_tier(self):
        # A suggestion block may be long; only the prose around it counts toward the comment length.
        suggestion = "Off by one.\n\n```suggestion\n" + "    total = 1\n" * 200 + "```"
        threads = [self.copilot("A"), self.copilot("B", "src/app.py", "This counts tokens twice, as `utils.py` does."),
                   self.copilot("C", "tests/test_app.py", suggestion)]
        for rounds in (0, 1):
            with self.subTest(rounds=rounds):
                self.snapshot(threads, rounds=rounds)
                self.assertEqual((self.outputs["run_agent"], self.outputs["tier"]), ("true", "cheap"))
                self.assertEqual(self.outputs["route"],
                                 f"Model tier: **cheap** (`{self.outputs['model']}`): 3 short Copilot code review threads "
                                 f"without replies, nothing security-relevant, round {rounds + 1} of 3.")

    def test_snapshot_keeps_the_strong_tier_for_decisions_late_rounds_security_and_larger_rounds(self):
        decided = self.escalated("D", self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: apply"))
        asked = self.escalated("Q", self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain why?"))
        cases = [
            ("a person's `triage:` reply waits (1 thread)", [self.copilot("A"), decided], 0),
            ("a person's `triage:` reply waits (1 thread)", [asked], 0),
            ("last round before the limit (round 3 of 3)", [self.copilot("A")], 2),
            ("round limit reached (3 rounds)", [self.copilot("A")], 3),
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

    def test_snapshot_starts_the_agent_exactly_when_awaited_decision_or_an_untriaged_thread_says_so(self):
        # The round-start check that skips the agent, against tooling/ci/triage_sweep.py's shared rule.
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
        locks = ["2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z"]
        for name, thread in fixtures.items():
            with self.subTest(name):
                comments = thread["comments"]["nodes"]
                expected = (triage_sweep.awaited_decision(dict(thread, comments=comments), lambda login: login == "owner", locks)
                            is not None or (not thread["isResolved"] and not any(map(triage_sweep.is_triage_reply, comments[1:]))))
                self.snapshot([thread], locks=locks)
                self.assertEqual(self.outputs["run_agent"], str(expected).lower())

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
        # The fallback (no routing output) is the strong tier, and the cheap tier is a different model.
        self.assertIn(f"  model: ${{{{ needs.lock.outputs.model || '{tiers['strong']}' }}}}\n", frontmatter)
        self.assertNotEqual(tiers["cheap"], tiers["strong"])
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
                      "((!inputs.decision_id && !needs.lock.outputs.inline_guards) || needs.agent.result == 'success')\n", jobs)
        partial = jobs.split("      - name: Fail a partial rerun visibly\n", 1)[1]
        self.assertIn('if [ -n "${SNAPSHOT_ATTEMPT}" ] && [ "${SNAPSHOT_ATTEMPT}" != "${GITHUB_RUN_ATTEMPT}" ]; then', partial)
        # A failed snapshot (or cancelled lock job) still releases the lock label.
        self.assertIn("    if: always() && needs.lock.result != 'skipped'\n", jobs.split("  finish:\n", 1)[1])
        lock = (ROOT / ".github/workflows/sdd-review-triage.lock.yml").read_text(encoding="utf-8")
        self.assertIn(f"COPILOT_MODEL: ${{{{ needs.lock.outputs.model || '{tiers['strong']}' }}}}\n", lock)
        self.assertIn(f"COPILOT_MODEL: {tiers['strong']}\n", lock)
    def finish(self, current_head, failed_run=True, pushed=False, agent_token="true", pr_runs="0"):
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
                       GITHUB_REPOSITORY="octo/repo", PUSHED_SHA=old if pushed else "", SAFE_OUTPUTS_RESULT="success",
                       RUN_URL="u", AGENT_TOKEN_SET=agent_token, PR_RUNS=pr_runs,
                       DEFAULT_BRANCH="main", EVENT_ACTOR="owner", AW_CONTEXT="")
            subprocess.run([bash, "-c", f'chmod +x bin/gh bin/sleep && bash step.sh'], cwd=tmp, env=env, check=True,
                           capture_output=True, text=True, encoding="utf-8")
            return log.read_text(encoding="utf-8").splitlines()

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

    def test_an_answered_explain_request_gets_no_second_answer(self):
        locks = ("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z")
        explain = self.comment(3, self.OWNER, "2026-12-08T01:10:00Z", "triage: explain the risk of option A")
        answer = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "💬 **Explained** ([question](u#discussion_r3)): ..." + self.FOOTER)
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
        answer30 = dict(answer, body="💬 **Explained** ([question](u#discussion_r30)): ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", late, answer30)], locks=locks)
        self.assertTrue(data["unresolved_threads"][0]["needs_action"], "r30 doesn't answer r3")
        unlinked = self.comment(4, self.TRIAGE, "2026-12-08T01:20:00Z", "💬 **Explained:** ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", late, unlinked)], locks=locks)
        self.assertTrue(data["unresolved_threads"][0]["explain_only"], "without the link the question may be unseen")
        # The newest reply wins: an answered question doesn't revive the older decision it superseded.
        apply = self.comment(6, self.OWNER, "2026-12-08T01:16:00Z", "triage: apply")
        asked = self.comment(7, self.OWNER, "2026-12-08T01:18:00Z", "triage: explain first, what does it break?")
        answered = self.comment(8, self.TRIAGE, "2026-12-08T01:20:00Z", "💬 **Explained** ([question](u#discussion_r7)): ..." + self.FOOTER)
        data = self.snapshot([self.escalated("A", apply, asked, answered)], locks=locks)
        thread = data["unresolved_threads"][0]
        self.assertFalse(thread["needs_action"])
        self.assertFalse(any(c["pending_decision"] for c in thread["comments"]))

    def precheck(self, event, payload, threads=(), locks=()):
        if not shutil.which("node"):
            self.skipTest("node isn't installed")
        script = self.block("        script: |\n", "\n    - name: Check required secrets", 10)
        harness = """
const out = { info: [] };
const fixtures = JSON.parse(process.argv[1]);
const core = { info: m => out.info.push(m), setOutput: (k, v) => { out[k] = v; } };
const github = {
  paginate: async (fn, args) => fn(args),
  rest: {
    repos: { getCollaboratorPermissionLevel: async () => ({ data: { permission: "admin" } }) },
  },
  graphql: async () => ({ repository: { pullRequest: {
    state: "OPEN", isDraft: false, isCrossRepository: false,
    timelineItems: { nodes: fixtures.locks.map(t => ({ createdAt: t, label: { name: "sdd:review-triage" } })) },
    reviewThreads: { pageInfo: { hasNextPage: false }, nodes: fixtures.threads } } } }),
};
const context = { eventName: fixtures.event, payload: fixtures.payload, repo: { owner: "octo", repo: "repo" } };
(async () => {
%s
})().then(() => console.log(JSON.stringify(out)));
""" % script
        fixtures = {"event": event, "payload": payload, "threads": list(threads), "locks": list(locks)}
        res = subprocess.run(["node", "-e", harness, json.dumps(fixtures)], capture_output=True, text=True,
                             encoding="utf-8", check=True)
        return json.loads(res.stdout)

    def test_precheck_routes_a_triage_reply_by_its_review_event(self):
        # A reply in a thread submits a review made of only that reply; that review event is the one run.
        explain = {"body": "triage: explain option B", "createdAt": "2026-12-08T01:10:00Z", "author": {"__typename": "User", "login": "owner"}}
        thread = {"id": "A", "isResolved": False, "comments": {"pageInfo": {"hasNextPage": False}, "nodes": [
            {"body": "Bug.", "createdAt": "2026-12-08T00:50:00Z", "author": {"__typename": "Bot", "login": "copilot"}},
            {"body": "Escalated." + self.FOOTER, "createdAt": "2026-12-08T01:05:00Z", "author": {"__typename": "Bot", "login": "github-actions"}},
            explain]}}
        review = {"pull_request": {"number": 14}, "review": {"id": 7, "state": "commented", "user": {"type": "User"}}}
        out = self.precheck("pull_request_review", review, threads=[thread])
        self.assertEqual(out["needs_triage"], "true")
        # An approval can carry `triage:` replies too; it starts triage only for a pending decision.
        approved = {"pull_request": {"number": 14}, "review": {"id": 8, "state": "approved", "user": {"type": "User"}}}
        self.assertEqual(self.precheck("pull_request_review", approved, threads=[thread])["needs_triage"], "true")
        untriaged = {"id": "B", "isResolved": False, "comments": {"pageInfo": {"hasNextPage": False}, "nodes": [
            {"body": "Bug.", "createdAt": "2026-12-08T00:50:00Z", "author": {"__typename": "Bot", "login": "copilot"}}]}}
        self.assertEqual(self.precheck("pull_request_review", approved, threads=[untriaged])["needs_triage"], "false")
        self.assertEqual(self.precheck("pull_request_review", review, threads=[untriaged])["needs_triage"], "true")
        # Answered (linked) by the run that took the lock at 01:05, though asked after it: no second run.
        answer = {"body": "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER, "createdAt": "2026-12-08T01:20:00Z",
                  "author": {"__typename": "Bot", "login": "github-actions"}}
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], dict(explain, databaseId=9), answer]
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")
        answer["body"] = "💬 **Explained:** ..." + self.FOOTER
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "true", "without the link the question may be unseen")
        # An older `triage: apply` superseded by the answered question stays superseded.
        apply = {"body": "triage: apply", "createdAt": "2026-12-08T01:08:00Z", "author": {"__typename": "User", "login": "owner"}}
        answer["body"] = "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], apply, dict(explain, databaseId=9), answer]
        out = self.precheck("pull_request_review", review, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")

    def test_group_locator_routes_strong_but_does_not_authorize_a_thread(self):
        t = dict(self.escalated("A"), isResolved=True)
        event = {"inputs": {"item_number": "14", "decision_id": "401"}}
        self.assertEqual(self.precheck("workflow_dispatch", event, [t])["needs_triage"], "true")
        data = self.snapshot([t], rounds=4, decision_id="401")
        self.assertEqual((self.outputs["run_agent"], self.outputs["tier"]), ("true", "strong"))
        self.assertTrue(data["round_limit_reached"])
        self.assertIsNone(data["resolved_threads"][0]["decision"])
        self.assertFalse(data["resolved_threads"][0]["needs_action"])
        event["inputs"]["decision_id"] = "401 junk"
        self.assertEqual(self.precheck("workflow_dispatch", event, [t])["needs_triage"], "false")

    def test_pasted_group_is_not_an_inline_instruction(self):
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
                self.assertEqual(triage_sweep.awaited_decision(thread, lambda _: True, []), reply if kind else None)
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
                      "author": {"__typename": "Bot", "login": "github-actions"}}
        applied = dict(escalation, body="Applied in fix: x." + self.FOOTER, createdAt="2026-12-08T01:20:00Z")

        def thread(resolved, *replies):
            return {"id": "A", "isResolved": resolved, "comments": {"pageInfo": {"hasNextPage": False},
                                                                    "nodes": [copilot, *replies]}}

        def reply(body, at="2026-12-08T01:10:00Z"):
            return {"body": body, "createdAt": at, "author": {"__typename": "User", "login": "owner"}}

        def needs(payload, *threads, locks=("2026-12-08T01:00:00Z",)):
            return self.precheck("pull_request_review", payload, threads=list(threads), locks=list(locks))["needs_triage"]

        # #112: an approval starts triage only for a decision, also one posted before triage's first reply.
        self.assertEqual(needs(approved, thread(False, reply("triage: reject No.", "2026-12-08T00:55:00Z"))), "true")
        # #109: a resolved thread waits for triage while a decision other than a reject has no triage reply after it.
        self.assertEqual(needs(approved, thread(True, escalation, reply("triage: apply"))), "true")
        self.assertEqual(needs(review, thread(True, escalation, reply("triage: reject No."))), "false")
        self.assertEqual(needs(review, thread(True, escalation, reply("triage: apply"), applied),
                               locks=("2026-12-08T01:00:00Z", "2026-12-08T01:15:00Z")), "false")
        self.assertEqual(needs(review, thread(True), thread(True, escalation)), "false")

class NotifyTest(unittest.TestCase):
    BOT = {"login": "github-actions[bot]"}

    def comment(self, at, user=None, **marker):
        kind = marker.pop("kind", "waiting:sdd:needs-input")
        return {"user": user or self.BOT, "created_at": at, "body": f"🔔 @a\n\n{notify.marker(kind, **marker)}"}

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
