"""Offline replay of the two final-sweep races in #164."""

import json
import os
import re
import subprocess
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling/ci"))

import auto_continue  # noqa: E402
import continuation_wait  # noqa: E402
import triage_sweep  # noqa: E402


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.pr = {"number": 14, "draft": True, "state": "open", "base": {"ref": "main"},
                   "created_at": "2026-12-15T09:00:00Z",
                   "head": {"ref": "copilot/x", "sha": "a" * 40, "repo": {"full_name": "o/r"}}}
        self.run_info = {"id": 88, "event": "dynamic", "path": auto_continue.AGENT_PATH,
                         "name": "Addressing comment on PR #14", "head_sha": "b" * 40,
                         "created_at": "2026-12-15T11:00:00Z", "head_branch": "copilot/x"}
        self.ledger = ("---\nissue: 42\napproval: approved\nawaiting: agent\nimplement: in-progress\n"
                       "converge: pending\n---\n## History\n- 2026-12-15 — approved for implementation by @owner\n"
                       "- 2026-12-15 — paused after phase: session scope\n")
        self.comments = []
        self.tasks = "- [X] T001 done\n- [ ] T002 next\n"
        self.questions = ""
        self.other_runs = []
        self.triage_runs = []
        self.waits = []
        self.rechecks = []
        self.people = []
        self.posts = []
        self.seconds = -146
        self.enterContext(patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "PR": "14", "DEFAULT_BRANCH": "main",
                                                 "SDD_AUTO_CONTINUE": "on", "RELAY_TOKEN": "fake",
                                                 "UNTRIAGED": "0"}, clear=True))
        self.enterContext(patch.object(sys, "argv", ["triage_sweep.py"]))
        self.real_run = subprocess.run
        self.enterContext(patch.object(subprocess, "run", side_effect=self.github))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(continuation_wait.time, "monotonic", side_effect=lambda: self.seconds))
        self.enterContext(patch.object(continuation_wait.time, "sleep", side_effect=self.advance))
        clock = self.enterContext(patch.object(auto_continue, "datetime", wraps=datetime))
        clock.now.return_value = datetime(2026, 12, 15, 11, 55, tzinfo=timezone.utc)

    def advance(self, seconds):
        self.seconds += seconds

    def handoff(self):
        return next(arg.split("=", 1)[1] for arg in self.waits[0] if arg.startswith("handoff="))

    def gates(self):
        """The check in SDD gates, then what its `start` job runs for the outputs."""
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            output.touch()
            started = len(self.waits), len(self.rechecks)
            with patch.object(sys, "argv", ["continuation_wait.py", "--from-gates"]), \
                    patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}):
                self.assertEqual(continuation_wait.main(), 0)
            self.assertEqual((len(self.waits), len(self.rechecks)), started, "the gates job can only read")
            for line in output.read_text(encoding="utf-8").splitlines():
                if line.startswith("person="):
                    self.people.append(line.removeprefix("person="))
                elif line == "sweep=true":
                    self.rechecks.append(["--ref", "main", "pr=14"])
                else:
                    self.assertRegex(line, r"^handoff=[0-9a-f]{64}$")
                    self.waits.append(["--ref", "main", "pr=14", line])

    def wait(self, run_id="90"):
        with patch.dict(os.environ, {"HANDOFF": self.handoff(), "GITHUB_RUN_ID": run_id}):
            return continuation_wait.main()

    def recheck(self):
        self.assertEqual(triage_sweep.main(), 0)

    @staticmethod
    def comment(body):
        return {"user": {"type": "User", "login": "owner"}, "created_at": "2026-12-15T11:55:00Z", "body": body}

    def github(self, cmd, **kwargs):
        self.assertEqual(cmd[0], "gh")
        path = next((s for s in cmd if s.startswith("repos/")), "")
        if cmd[1:4] in (["workflow", "run", "sdd-triage-sweep.yml"], ["workflow", "run", "sdd-conflicts.yml"]):
            self.rechecks.append(cmd)
            data = ""
        elif cmd[1:4] == ["api", "--method", "POST"]:
            self.posts.append(cmd)
            self.comments.append(self.comment(cmd[-1].removeprefix("body=")))
            data = {}
        elif path == "repos/o/r/pulls/14":
            data = self.pr
        elif "/pulls/14/files" in path:
            data = [[{"filename": "specs/042-x/gates.md"}]]
        elif path == f"repos/o/r/compare/main...{self.pr['head']['sha']}?per_page=1":
            data = {"files": [{"filename": "specs/042-x/gates.md"}]}
        elif "/contents/" in path:
            self.assertTrue(path.endswith("?ref=" + self.pr["head"]["sha"]))
            data = self.ledger if "gates.md" in path else self.tasks if "tasks.md" in path else self.questions
        elif "/issues/14/comments" in path:
            data = [self.comments]
        elif "/actions/runs?branch=" in path and "&event=dynamic" in path:
            session = dict(self.run_info, status="in_progress" if self.seconds < 0 else "completed")
            data = [{"workflow_runs": [session, *self.other_runs]}]
        elif path == "repos/o/r/actions/runs/50" and cmd[-1] == ".run_started_at":
            data = "2026-12-15T11:55:00Z"
        elif "/actions/workflows/sdd-continuation-wait.yml/runs" in path:
            data = [{"workflow_runs": [{"id": 90, "display_title": f"SDD continuation: PR #14 {self.handoff()}",
                                        "head_branch": "main", "event": "workflow_dispatch"}] if self.waits else []}]
        elif "/actions/workflows/sdd-review-triage.lock.yml/runs" in path:
            data = [{"workflow_runs": self.triage_runs}]
        elif "/actions/workflows/" in path:
            data = [{"workflow_runs": []}]
        elif "/collaborators/owner/permission" in path:
            data = {"permission": "write"}
        elif "/collaborators/" in path:
            raise subprocess.CalledProcessError(1, cmd, stderr="gh: Not Found (HTTP 404)")
        elif cmd[1:] == ["api", "user"]:
            data = {"login": "owner"}
        else:
            self.fail(f"Unexpected command: {cmd}")
        return subprocess.CompletedProcess(cmd, 0, data if isinstance(data, str) else json.dumps(data), "")

    def test_last_sweeps_arrange_one_follow_up_without_project_ci_or_cron(self):
        for first, last, used, ci_at, later_ci in ((-146, -117, 2, 788, "failure"), (-36, -20, 7, 2476, "success")):
            with self.subTest(later_ci=later_ci):
                self.waits.clear()
                self.posts.clear()
                self.rechecks.clear()
                self.comments = [{"user": {"type": "User", "login": "owner"}, "created_at": "2026-12-15T10:50:00Z",
                                  "body": f"<!-- sdd-auto-continue:relay after={i} approval=1 session={i} tasks=0 passes=0 -->"}
                                 for i in range(1, used + 1)]
                for self.seconds in (first, last):
                    self.gates()
                self.assertEqual(self.posts, [])
                self.assertEqual(len(self.waits), 1, "the last activity must arrange one follow-up")
                self.assertEqual(self.wait(), 0)
                self.assertTrue(0 <= self.seconds <= 60)
                self.assertEqual(len(self.rechecks), 1)
                for cmd in self.waits + self.rechecks:
                    self.assertEqual(cmd[cmd.index("--ref") + 1], "main")
                    self.assertIn("pr=14", cmd)
                self.recheck()
                self.assertLess(self.seconds, ci_at)
                self.assertEqual(len(self.posts), 1)
                self.assertIn(f"after=88 approval=1 session={used + 1} ", self.posts[0][-1])
                self.recheck()
                self.assertEqual(len(self.posts), 1)

    def test_session_that_ends_well_after_its_last_push_still_continues(self):
        self.seconds = -900
        self.gates()
        self.assertEqual(self.wait(), 0)
        self.assertEqual(len(self.rechecks), 1)
        workflow = (ROOT / ".github/workflows/sdd-continuation-wait.yml").read_text(encoding="utf-8")
        self.assertGreater(int(re.search(r"timeout-minutes: (\d+)", workflow)[1]) * 60, continuation_wait.WAIT_SECONDS)

    def test_a_conflicted_draft_continues_after_its_session_without_sdd_gates(self):
        """#398: the conflict scan starts the wait, the wait starts the scan again, and that one starts the sweep."""
        def scan():
            return continuation_wait.during_conflict("o/r", self.pr, 1200)

        self.pr["mergeable"] = False
        key = scan()
        self.assertRegex(key, r"^[0-9a-f]{64}$")
        self.waits.append([f"handoff={key}"])
        self.assertEqual(self.wait(), 0)
        self.assertEqual([cmd[3] for cmd in self.rechecks], ["sdd-conflicts.yml"])
        self.assertEqual((scan(), self.posts), ("sweep", []), "only the sweep posts")
        with patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "off"}):
            self.assertIsNone(scan())
        with patch.dict(self.pr, {"labels": [{"name": "sdd:needs-input"}]}):
            self.assertIsNone(scan())
        self.recheck()
        self.assertEqual((scan(), len(self.posts)), ("", 1), "the next session is about to start")

    def test_conflict_assessment_uses_the_remaining_deadline_for_every_read(self):
        self.seconds = 1
        self.comments = [self.comment("@copilot continue")]
        reads = []

        def github(cmd, *, timeout, **kwargs):
            reads.append((cmd, timeout))
            self.advance(1)
            return self.github(cmd, timeout=timeout, **kwargs)

        with patch.dict(os.environ, GITHUB_RUN_ID="50"), patch.object(subprocess, "run", side_effect=github):
            self.assertIsNone(continuation_wait.during_conflict("o/r", self.pr, 12))
        self.assertIn("repos/o/r/collaborators/owner/permission", reads[-1][0])
        self.assertEqual([timeout for _, timeout in reads], list(range(11, 11 - len(reads), -1)))

    def test_timeout_duplicate_and_rerun_do_not_extend_the_wait(self):
        self.seconds = -1500
        self.gates()
        self.assertEqual(self.wait(), 0)
        self.assertIn("timed out", self.output.getvalue())
        self.assertEqual(self.seconds, -300)
        self.assertEqual(self.wait(run_id="91"), 0)
        with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
            self.assertEqual(self.wait(), 0)
        self.recheck()
        self.gates()
        self.assertEqual(self.seconds, -300)
        self.assertEqual((len(self.waits), self.rechecks, self.posts), (1, [], []))

    def test_wait_job_admits_only_the_first_attempt_on_the_default_branch(self):
        workflow = (ROOT / ".github/workflows/sdd-continuation-wait.yml").read_text(encoding="utf-8")
        guard = " ".join(workflow.split("    if:", 1)[1].split("    runs-on:", 1)[0].split())
        self.assertEqual(guard, ">- vars.AGENTIC_WORKFLOWS == 'on' && github.run_attempt == '1' && "
                                "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)")

    def test_no_wait_on_progress_terminal_work_or_human_gates(self):
        for before, after in (("paused", "resumed"), ("awaiting: agent", "awaiting: human"),
                              ("approved", "pending"), ("in-progress", "done")):
            with self.subTest(after=after), patch.object(self, "ledger", self.ledger.replace(before, after)):
                self.gates()
        with patch.object(self, "questions", "---\nstatus: open\n---\n"):
            self.gates()
        with patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "off"}):
            self.gates()
        self.tasks = "- [X] T001 done\n"
        self.gates()
        self.assertEqual((self.waits, self.posts), ([], []))
        self.ledger = self.ledger.replace("implement: in-progress", "implement: done").replace(
            "converge: pending", "converge: in-progress")
        self.gates()
        self.assertEqual(len(self.waits), 1, "convergence can remain after all tasks are done")

    def test_cap_stall_and_existing_request_never_start_waiters(self):
        def marker(i, tasks=0):
            return self.comment(f"<!-- sdd-auto-continue:relay after={i} approval=1 session=1 tasks={tasks} passes=0 -->")

        for comments in ([marker(i) for i in range(8)], [marker(87, 1)], [marker(88)],
                         [self.comment("@copilot continue")]):
            self.comments = comments
            self.gates()
        self.assertEqual((self.waits, self.posts), ([], []))

    def test_takeover_stale_identity_and_human_or_triage_locks_abort(self):
        self.gates()
        self.seconds = 1
        for changes in ({"sha": "c" * 40}, {"ref": "copilot/renamed"}, {"repo": {"full_name": "fork/r"}}):
            with self.subTest(changes=changes), patch.dict(self.pr["head"], changes), \
                    patch.dict(self.run_info, {"head_branch": self.pr["head"]["ref"]}):
                self.assertEqual(self.wait(), 0)
        with patch.dict(self.run_info, {"id": 89}):
            self.assertEqual(self.wait(), 0)
        self.assertEqual(self.rechecks, [])
        # Everything else is the sweep's to check, with the live state.
        self.triage_runs = [{"display_title": "SDD review triage: PR #14", "status": "in_progress"}]
        for label in ("sdd:needs-input", "sdd:review-triage", "sdd:re-triage"):
            with self.subTest(label=label), patch.dict(self.pr, {"labels": [{"name": label}]}):
                self.assertEqual(self.wait(), 0)
                self.recheck()
        with patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "off"}):
            self.assertEqual(self.wait(), 0)
            self.recheck()
        self.comments.append(self.comment("@copilot+claude-opus-5.6:high continue"))
        self.recheck()
        self.assertEqual(self.posts, [])

    def test_busy_older_run_and_unknown_state_are_not_completion(self):
        self.gates()
        self.seconds = 1
        self.other_runs = [dict(self.run_info, id=80, status="in_progress", created_at="2026-12-15T10:00:00Z")]
        self.assertEqual(self.wait(), 0)
        self.recheck()
        self.other_runs.clear()
        with patch.object(auto_continue, "branch_runs", return_value=[]):
            self.assertEqual(self.wait(), 0)
            self.recheck()
        with patch.object(auto_continue, "branch_runs", side_effect=subprocess.TimeoutExpired("gh", 5)):
            self.assertEqual(self.wait(), 0)
            self.assertIn("verification timed out", self.output.getvalue())
        with patch.object(auto_continue, "gh_pages", side_effect=subprocess.CalledProcessError(1, "gh")):
            self.assertEqual(self.wait(), 1)
            self.recheck()
        self.assertEqual((self.rechecks, self.posts), ([], []))

    def test_older_running_session_with_a_cancelled_latest_one_arranges_a_follow_up(self):
        self.other_runs = [dict(self.run_info, id=80, status="in_progress", created_at="2026-12-15T10:00:00Z")]
        with patch.object(self, "run_info", dict(self.run_info, status="completed", conclusion="cancelled")):
            original = self.github

            def latest_cancelled(cmd, **kwargs):
                result = original(cmd, **kwargs)
                if "&event=dynamic" in next((s for s in cmd if s.startswith("repos/")), ""):
                    data = json.loads(result.stdout)
                    data[0]["workflow_runs"][0]["status"] = "completed"
                    if self.seconds >= 0:
                        data[0]["workflow_runs"][1]["status"] = "completed"
                    result = subprocess.CompletedProcess(cmd, 0, json.dumps(data), "")
                return result

            with patch.object(subprocess, "run", side_effect=latest_cancelled):
                self.seconds = -60
                self.gates()
                self.assertEqual((len(self.waits), self.posts), (1, []))
                self.seconds = 1
                self.assertEqual(self.wait(), 0)
                self.assertEqual(len(self.rechecks), 1)
                self.recheck()
        self.assertEqual(len(self.posts), 1)
        self.assertIn("after=88 ", self.posts[0][-1])

    def test_waiter_without_confirmed_ownership_does_not_poll(self):
        self.gates()
        self.seconds = 1
        with patch.object(continuation_wait, "waiter_ids", return_value=[]):
            self.assertEqual(self.wait(), 0)
        self.assertIn("couldn't confirm this run owns the handoff", self.output.getvalue())
        self.assertEqual((self.seconds, self.rechecks, self.posts), (1, [], []))

    def test_completion_before_wait_job_starts_and_manual_resume_before_write(self):
        self.gates()
        self.seconds = 1
        self.assertEqual(self.wait(), 0)
        self.assertEqual((self.seconds, len(self.rechecks)), (1, 1))
        original = auto_continue.gh_text

        def manual_during_check(args, **kwargs):
            if args == ["api", "user"]:
                self.comments.append(self.comment("@copilot continue"))
            return original(args, **kwargs)

        with patch.object(auto_continue, "gh_text", side_effect=manual_during_check):
            self.recheck()
        self.assertEqual(self.posts, [])

    def test_outside_users_manual_request_is_ignored_not_fatal(self):
        stranger = dict(self.comment("@copilot continue"), user={"type": "User", "login": "stranger"})
        self.comments = [stranger]
        self.gates()
        self.assertEqual(len(self.waits), 1)
        self.assertEqual(self.wait(), 0)
        self.assertEqual(len(self.rechecks), 1)
        self.recheck()
        self.assertEqual(len(self.posts), 1)

    def test_waiter_has_no_relay_authority_or_sweep_lock(self):
        waiter = (ROOT / ".github/workflows/sdd-continuation-wait.yml").read_text(encoding="utf-8")
        self.assertNotIn("secrets.", waiter)
        self.assertNotIn("pull-requests: write", waiter)
        self.assertNotIn("sdd-triage-sweep-pr-", waiter)
        self.assertIn("SDD continuation: PR #${{ inputs.pr }} ${{ inputs.handoff }}", waiter)
        self.assertIn("HANDOFF: ${{ inputs.handoff }}", waiter)
        self.assertIn("DEFAULT_BRANCH: ${{ github.event.repository.default_branch }}", waiter)

    def test_bad_or_unscoped_dispatch_cannot_expand_to_all_prs(self):
        for pr, key in (("", "a" * 64), ("0", "a" * 64), ("14", "bad")):
            with self.subTest(pr=pr), patch.dict(os.environ, {"PR": pr, "HANDOFF": key}):
                if pr != "14":
                    self.assertNotEqual(triage_sweep.main(), 0)
                self.assertNotEqual(continuation_wait.main(), 0)
        self.assertEqual(self.posts, [])

    def test_gates_start_only_a_run_that_has_something_to_do(self):
        self.gates()
        self.gates()
        self.assertEqual((len(self.waits), self.rechecks), (1, []), "one wait per pause, and no sweep while it runs")
        self.seconds = 1
        self.gates()
        self.assertEqual((len(self.waits), len(self.rechecks)), (1, 1), "the session finished with work left")
        self.recheck()
        self.assertEqual((len(self.waits), len(self.posts)), (1, 1), "a sweep never starts a wait")
        self.gates()
        self.assertEqual(len(self.rechecks), 1, "nothing to do until Copilot starts")
        # Copilot never started: the sweep has to say so.
        self.comments[-1]["created_at"] = "2026-12-15T11:30:00Z"
        self.gates()
        self.assertEqual(len(self.rechecks), 2)

    def test_a_waiting_copilot_thread_starts_the_sweep_even_without_continuation(self):
        self.seconds = 1
        with patch.dict(os.environ, {"UNTRIAGED": "2", "SDD_AUTO_CONTINUE": "off"}):
            self.gates()  # Triage never runs on a draft.
            self.pr["draft"] = False
            with patch.dict(self.pr, {"labels": [{"name": "sdd:review-triage"}]}):
                self.triage_runs = [{"display_title": "SDD review triage: PR #14", "status": "in_progress"}]
                self.gates()
            with patch.dict(self.pr["head"], {"ref": "feature/x"}):
                self.gates()
            with patch.dict(os.environ, {"SDD_TRIAGE": "on-request"}):
                self.gates()
            self.assertEqual(self.rechecks, [])
            self.gates()
        self.assertEqual((len(self.rechecks), self.waits), (1, []))

    def test_gates_start_the_sweep_when_the_triage_round_they_judged_is_over(self):
        self.seconds = 1
        locked = {"draft": False, "labels": [{"name": "sdd:review-triage"}]}
        round_ = {"display_title": "SDD review triage: PR #14", "status": "in_progress"}
        # Judged with the lock, sweeps afterwards: none while the round runs, one after it ended with or without
        # removing the label. The gates that never saw the lock have nothing to repeat.
        with patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "off"}), \
                patch.object(continuation_wait.code_review, "due", return_value=([], "", {}, [])):
            for judged, pr, status, sweeps in (("true", locked, "in_progress", 0), ("true", locked, "completed", 1),
                                               ("true", {"draft": False}, "completed", 1),
                                               ("false", {"draft": False}, "completed", 0)):
                with self.subTest(judged=judged, pr=pr, status=status), patch.dict(self.pr, pr), \
                        patch.dict(os.environ, {"TRIAGE_RUNNING": judged}):
                    self.triage_runs = [dict(round_, status=status)]
                    self.rechecks.clear()
                    self.gates()
                    self.assertEqual(len(self.rechecks), sweeps)

    def test_a_due_review_starts_the_sweep_on_any_branch_or_waits_for_the_running_session(self):
        due = patch.object(continuation_wait.code_review, "due", return_value=(["spec"], "Add `sdd:re-review`", {}, []))
        with due, patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "off"}), patch.dict(self.pr["head"], {"ref": "feature/x"}), \
                patch.dict(self.run_info, {"head_branch": "feature/x"}):
            self.gates()
            self.assertEqual((len(self.waits), self.rechecks), (1, []), "Copilot is still working")
            self.assertEqual(self.wait(), 0)
            self.assertEqual(len(self.rechecks), 1, "the wait ends with a sweep")
            self.gates()
            self.assertEqual((len(self.waits), len(self.rechecks)), (1, 2))
        self.assertEqual(self.people, ["Add `sdd:re-review`"] * 2)

    def test_unreadable_state_starts_nothing_and_does_not_fail_the_gates(self):
        self.seconds = 1
        with patch.object(auto_continue, "gh_pages", side_effect=subprocess.CalledProcessError(1, "gh", stderr="HTTP 502")):
            self.gates()
        self.assertEqual((self.waits, self.rechecks), ([], []))
        self.assertIn("::warning::PR #14: couldn't check whether the sweep has something to do (HTTP 502)",
                      self.output.getvalue())

    def test_each_pull_request_has_one_waiting_sweep_and_gates_start_it_directly(self):
        sweep = (ROOT / ".github/workflows/sdd-triage-sweep.yml").read_text(encoding="utf-8")
        self.assertNotIn("workflow_run:", sweep)
        queue = sweep.split("\n  sweep:\n", 1)[1].split("    concurrency:\n", 1)[1].split("    permissions:\n", 1)[0]
        self.assertEqual(queue, "      group: sdd-triage-sweep-pr-${{ inputs.pr || github.event.pull_request.number }}\n"
                                "      cancel-in-progress: false\n")
        gates = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        self.assertIn("  actions: read\n", gates.split("\nconcurrency:", 1)[0])
        before, step = gates.split("      - name: Check whether the triage sweep has something to do\n", 1)
        step = step.split("\n      - name:", 1)[0]
        self.assertIn("- name: Sync phase and needs-input labels", before, "it reads the labels of this run")
        self.assertIn("UNTRIAGED: ${{ steps.threads.outputs.untriaged }}", step)
        self.assertIn('continuation_wait.py" --from-gates', step)
        self.assertIn("steps.pr.outputs.same_repo == 'true' && github.event_name != 'merge_group'", step)

    def test_only_the_start_job_can_start_workflows_and_it_runs_nothing_from_the_pull_request(self):
        gates = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        checks, job = gates.split("\n  start:\n", 1)
        self.assertNotIn("actions: write", checks)
        self.assertIn("${{ !cancelled() && (needs.gates.outputs.sweep != '' || needs.gates.outputs.handoff != '' ||\n", job)
        self.assertIn("    permissions:\n      actions: write\n      pull-requests: read\n    steps:\n", job)
        for forbidden in ("uses:", "python", "HARNESS"):
            self.assertNotIn(forbidden, job)
        bash = shutil.which("bash")
        if not bash or os.name == "nt":
            self.skipTest("needs a Unix shell")
        start_step, rerun_step = (("\n".join(line[10:] for line in part.split("\n      - name:")[0].splitlines()))
                                  for part in job.split("        run: |\n")[1:])
        key = "a" * 64
        wait, sweep = f"run sdd-continuation-wait.yml pr=14 handoff={key}", "run sdd-triage-sweep.yml pr=14"
        for pr, start, handoff, expected in (("14", "true", "", [sweep]), ("14", "", key, [wait]),
                                             ("14", "true", key, [wait, sweep]), ("14", "", key + "\nx", None),
                                             ("14", "true", "bad", None), ("14 -f x=y", "true", "", None)):
            with self.subTest(pr=pr, start=start, handoff=handoff), tempfile.TemporaryDirectory() as tmp:
                gh = Path(tmp) / "gh"
                gh.write_text("#!/bin/sh\necho run $3 $9 ${11}\n", encoding="utf-8")
                gh.chmod(0o755)
                result = self.real_run([bash, "-c", start_step], capture_output=True, text=True, env={
                    "PATH": f"{tmp}:/usr/bin:/bin", "PR": pr, "SWEEP": start, "HANDOFF": handoff,
                    "GITHUB_REPOSITORY": "o/r", "DEFAULT_BRANCH": "main"})
                self.assertEqual(result.returncode == 0, expected is not None, result.stderr)
                self.assertEqual([line.strip() for line in result.stdout.splitlines() if line.startswith("run ")],
                                 expected or [])
        # This has to stay the last step: the rerun cancels its own workflow run.
        for run, head, expected in (("2", "aaa", (0, ["rerun 2"])), ("2", "bbb", (0, [])), ("2 --repo x/y", "aaa", (1, []))):
            with self.subTest(run=run, head=head), tempfile.TemporaryDirectory() as tmp:
                gh = Path(tmp) / "gh"
                gh.write_text('#!/bin/sh\ncase "$*" in\n'
                              f'  "api repos/o/r/pulls/14 --jq .head.sha") echo {head} ;;\n'
                              '  "run rerun "*) echo "rerun $3" ;;\n  *) exit 1 ;;\nesac\n', encoding="utf-8")
                gh.chmod(0o755)
                result = self.real_run([bash, "-c", rerun_step], capture_output=True, text=True, env={
                    "PATH": f"{tmp}:/usr/bin:/bin", "PR": "14", "HEAD_SHA": "aaa", "RED": run, "GITHUB_REPOSITORY": "o/r"})
                self.assertEqual((result.returncode, [line for line in result.stdout.splitlines() if "::" not in line]),
                                 expected, result.stderr)

    def test_a_passed_gates_run_finds_the_red_run_of_the_other_event_once(self):
        gates = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        checks, start = gates.split("\n  start:\n", 1)
        step = checks.split("      - name: Look for a red run that this one doesn't replace\n", 1)[1]
        self.assertNotIn("\n      - name:", step, "it runs last, so only after the check itself passed")
        self.assertIn("        if: steps.pr.outputs.same_repo == 'true' && ", step)
        self.assertIn("EVENT: ${{ github.event_name == 'pull_request' && 'pull_request_review' || 'pull_request' }}\n", step)
        self.assertIn("        if: needs.gates.outputs.red != ''\n", start)
        bash, jq = shutil.which("bash"), shutil.which("jq")
        if not bash or not jq or os.name == "nt":
            self.skipTest("needs a Unix shell and jq")
        script = "\n".join(line[10:] for line in step.split("        run: |\n", 1)[1].splitlines())
        copilot, pr, review = "Copilot", "pull_request", "pull_request_review"
        for why, event, runs, check, expected in (
                ("this run cancelled it", review, [("cancelled", "me")], "cancelled", ["red=1"]),
                ("it failed on a thread that is resolved now", review, [("success", "me"), ("failure", "me")], "failure", ["red=2"]),
                ("the other direction", pr, [("cancelled", copilot)], "cancelled", ["red=1"]),
                ("its rerun of this run cancelled it after its check passed", review, [("cancelled", "me")], "success", []),
                ("the newest is green", review, [("failure", "me"), ("success", "me")], "success", []),
                ("the newest is still going", review, [("failure", "me"), (None, "me")], "failure", []),
                ("a run of Copilot's review has no job", review, [("success", "me"), ("failure", copilot)], "success", []),
                ("another pull request with the same commit", review, [("failure", "me"), ("cancelled", "me", 15)], "failure", ["red=1"]),
                ("no run", review, [], "failure", [])):
            with self.subTest(why), tempfile.TemporaryDirectory() as tmp:
                listed = json.dumps({"workflow_runs": [{"id": n, "event": event, "conclusion": conclusion, "actor": {"login": login},
                                                        "pull_requests": [{"number": number} for number in (other or [14])]}
                                                       for n, (conclusion, login, *other) in enumerate(runs, 1)][::-1]})
                jobs = json.dumps({"jobs": [{"name": "SDD gates", "conclusion": check},
                                            {"name": "Start the triage sweep", "conclusion": "cancelled"}]})
                gh, output = Path(tmp) / "gh", Path(tmp) / "output"
                gh.write_text('#!/bin/sh\ncase "$2" in\n'
                              f'  "repos/o/r/actions/workflows/sdd-gates.yml/runs?event={event}&head_sha=aaa&"*)'
                              f" echo '{listed}' | {jq} -r \"$4\" ;;\n"
                              f"  repos/o/r/actions/runs/*/jobs) echo '{jobs}' | {jq} -r \"$4\" ;;\n  *) exit 1 ;;\nesac\n",
                              encoding="utf-8")
                gh.chmod(0o755)
                output.touch()
                result = self.real_run([bash, "-c", script], capture_output=True, text=True, env={
                    "PATH": f"{tmp}:/usr/bin:/bin", "EVENT": event, "HEAD_SHA": "aaa", "PR": "14", "GITHUB_REPOSITORY": "o/r",
                    "GITHUB_OUTPUT": str(output)})
                self.assertEqual((result.returncode, output.read_text(encoding="utf-8").splitlines()), (0, expected), result.stderr)
