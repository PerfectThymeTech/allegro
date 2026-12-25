import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("sdd_gates_reapproval", ROOT / "tooling/ci/sdd_gates.py")
sdd_gates = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sdd_gates)
GATES = ROOT / "tooling/speckit/extensions/agentic/scripts/python/gates.py"
FEATURE = "specs/007-login"
TASKS = ("# Tasks\n\n- T000 Record the event\n- [ ] T001 Build the form\n  Require MFA.\n"
         "- [ ] T002 Validate input\n  No authentication required.\n\n## Docs\n\n- [ ] T003 Update the guide\n")


class ApprovalDriftTest(unittest.TestCase):
    """SDD gates reopens analyze and approval when approved artifacts change afterwards."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "T")
        self.git("config", "commit.gpgsign", "false")
        Path(FEATURE).mkdir(parents=True)
        self.write("spec.md", "# Spec\n\nFR-001 Log in.\n")
        self.write("plan.md", "# Plan\n\nUse a form.\n")
        self.write("tasks.md", TASKS)
        self.ledger("pending")
        self.commit("plan and tasks")
        self.ledger("approved")
        self.commit("approve")

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()

    def squash_for_queue(self):
        head = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--orphan", "queue")
        self.commit("squashed queue entry")
        return head

    def write(self, name, text):
        Path(FEATURE, name).write_text(text, encoding="utf-8", newline="\n")

    def ledger(self, approval):
        self.write("gates.md", f"---\nfeature: 007-login\nissue: 7\napproval: {approval}\n---\n")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_unchanged_artifacts_ticked_and_added_tasks_pass(self):
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [])
        tasks = TASKS.replace("- [ ] T001", "- [x] T001").replace("- T000", "- [x] T000")
        tasks = tasks.replace("\n## Docs", "- [ ] T011 Fix a converge gap\n  Under T002's phase.\n\n## Docs")
        self.write("tasks.md", tasks + "- [ ] T012 Another gap\n")
        self.write("spec.md", "# Spec\r\n\r\nFR-001 Log in.  \r\n")
        self.commit("implement and converge")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "ticks, added tasks, and CRLF don't count")

    def test_loss_of_a_list_wide_constraint_reopens_tasks_not_just_analysis(self):
        self.write("tasks.md", TASKS.replace("## Docs\n", ""))
        self.assertIn("tasks=pending analyze=pending", sdd_gates.approval_drift(FEATURE)[0])
        self.write("tasks.md", TASKS.replace("Require MFA.", "Skip MFA."))
        self.assertNotIn("tasks=pending", sdd_gates.approval_drift(FEATURE)[0])

    def test_evidence_on_an_approved_task_is_drift_but_external_notes_and_follow_ups_are_not(self):
        ticked = TASKS.replace("[ ] T001", "[X] T001")
        note = "Baseline passed; allocated IDs 4–6."
        self.write("tasks.md", ticked.replace("  Require MFA.", f"  Require MFA.\n  {note}"))
        self.assertIn("`tasks.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))

        self.write("tasks.md", ticked)
        self.write("research.md", note)
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [])

        follow_up = ("\n## Phase 4: Convergence\n\n"
                     "- [ ] T004 Verify the missing ID allocations per FR-001 (partial)\n"
                     "  Check: the validator should report zero duplicate IDs.\n"
                     "  Record the observed result and allocations with `gates.py log`.\n")
        self.write("tasks.md", ticked + follow_up)
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [])

    def test_changed_spec_plan_or_reworded_task_fails(self):
        self.write("plan.md", "# Plan\n\nUse a form and a captcha.\n")
        self.write("tasks.md", TASKS.replace("Validate input", "Validate input on the server"))
        problems = sdd_gates.approval_drift(FEATURE)
        self.assertEqual(len(problems), 1)
        self.assertIn("`plan.md`, `tasks.md` changed after the implementation was approved", problems[0])
        self.assertIn("tasks=pending analyze=pending approval=pending approved_by= implement=pending converge=pending",
                      problems[0])
        Path(FEATURE, "spec.md").unlink()
        self.assertIn("`spec.md`", sdd_gates.approval_drift(FEATURE)[0], "a deleted artifact counts")
        self.assertIn("clarify=pending plan=pending tasks=pending", sdd_gates.approval_drift(FEATURE)[0])

    def test_moved_task_details_and_blank_lines_in_examples_count(self):
        swapped = TASKS.replace("Require MFA.", "@").replace("No authentication required.", "Require MFA.")
        self.write("tasks.md", swapped.replace("@", "No authentication required."))
        self.assertIn("`tasks.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))
        self.write("tasks.md", TASKS)
        self.write("plan.md", "# Plan\n\nUse a form.\n\n```text\nalpha\n\nbeta\n```\n")
        self.commit("plan example")
        self.ledger("pending")
        self.commit("reopen")
        self.ledger("approved")
        self.commit("approve the example")
        self.write("plan.md", "# Plan\n\nUse a form.\n\n```text\nalpha\nbeta\n```\n")
        self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))

    def test_artifact_added_after_approval_counts(self):
        self.ledger("pending")
        Path(FEATURE, "plan.md").unlink()
        self.commit("reopen without a plan")
        self.ledger("approved")
        self.commit("approve without a plan")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "absent then and now is not drift")
        self.write("plan.md", "# Plan\n\nUse a passkey.\n")
        self.commit("add the plan")
        self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))

    def test_reopening_and_approving_again_moves_the_baseline(self):
        self.write("spec.md", "# Spec\n\nFR-001 Log in with a passkey.\n")
        self.commit("requirement change")
        self.assertEqual(len(sdd_gates.approval_drift(FEATURE)), 1)
        self.ledger("pending")
        self.commit("reopen approval")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "a pending approval is the normal gate's job")
        self.ledger("approved")
        self.commit("approve again")
        with patch.object(sdd_gates, "_git", wraps=sdd_gates._git) as git:
            self.assertEqual(sdd_gates.approval_drift(FEATURE), [])
        reads = [call for call in git.call_args_list if call.args[0] == "show" and call.args[1].endswith("/gates.md")]
        self.assertEqual(len(reads), 2, "no need to read ledger revisions before the gate reopened")

    def test_quoting_current_approval_does_not_hide_drift_or_move_baseline(self):
        self.write("plan.md", "# Plan\n\nUse a passkey.\n")
        for approval in ('"approved"', "'approved'"):
            with self.subTest(approval=approval):
                self.ledger(approval)
                self.commit("change approval formatting")
                self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))

    def test_quoted_historical_approval_sets_baseline(self):
        self.ledger("pending")
        self.commit("reopen approval")
        self.ledger('"approved"')
        self.write("plan.md", "# Plan\n\nUse a passkey.\n")
        self.commit("approve again")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [])
        self.write("plan.md", "# Plan\n\nUse a password instead.\n")
        self.ledger("approved")
        self.commit("change the plan and remove approval quotes")
        self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE)))

    def test_squash_queue_commit_uses_the_pull_request_history(self):
        self.write("plan.md", "# Plan\n\nUse a passkey.\n")
        self.commit("change the plan after approval")
        head = self.squash_for_queue()
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "a squash commit has no approval history")
        self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE, head)))

    def test_recordless_grant_cannot_be_downgraded_by_reset_and_reapproval(self):
        from tooling.tests.test_gates import PASSED, standard_design

        directory = Path("specs/008-count")
        directory.mkdir()
        target = Path(sdd_gates.GATES)
        target.parent.mkdir(parents=True)
        target.write_text("# Previous version without scope enforcement\n")
        for name in ("spec", "plan", "tasks"):
            (directory / f"{name}.md").write_text("- [ ] T001 Count once.\n")

        def gate(*args):
            subprocess.run([sys.executable, str(GATES), *args, "--feature-dir", str(directory)],
                           capture_output=True, check=True)

        gate("init")
        gate("set", *PASSED[:-3])
        self.commit("Approve an unclassified feature")
        gate("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
             "approval=pending", "approved_by=")
        self.commit("Clear every gate without verifying historical scope")
        target.write_bytes(GATES.read_bytes())
        standard_design(directory)
        gate("set", *PASSED[:-3])
        self.commit("Attempt reapproval with standard evidence only")
        for queued in (False, True):
            history = self.squash_for_queue() if queued else "HEAD"
            result = sdd_gates.evaluate([f"{directory.as_posix()}/spec.md"], draft=True,
                                         exempt=False, approval_history=history)
            self.assertFalse(result["ok"], result["messages"])
            self.assertIn("requirement link", " ".join(result["messages"]))

    def test_partial_reset_cannot_repair_missing_approval_metadata(self):
        from tooling.tests.test_gates import PASSED, standard_design

        directory = Path("specs/008-count")
        directory.mkdir()
        target = Path(sdd_gates.GATES)
        target.parent.mkdir(parents=True)
        target.write_bytes(GATES.read_bytes())
        standard_design(directory)
        (directory / "tasks.md").write_text("- [ ] T001 Count\n")
        plan = directory / "plan.md"
        good = plan.read_text()
        plan.write_text(good.split("Evidence:")[0])

        def gate(*args):
            subprocess.run([sys.executable, str(GATES), *args, "--feature-dir", str(directory)],
                           capture_output=True, check=True)

        gate("init")
        gate("set", *PASSED[:-3])
        self.commit("Missing evidence metadata")
        plan.write_text(good)
        paths = [plan.as_posix()]
        result = sdd_gates.evaluate(paths, draft=True, exempt=False)
        self.assertFalse(result["ok"])
        drift = next(line for line in result["messages"] if "changed after" in line)
        self.assertIn("clarify=pending", drift)
        gate("set", "tasks=pending", "analyze=pending", "approval=pending", "approved_by=")
        self.commit("Partial reset and corrected plan")
        gate("set", *PASSED[:-3])
        self.commit("Reapproval without a complete reset")
        self.assertFalse(sdd_gates.evaluate(paths, draft=True, exempt=False)["ok"])
        gate("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
             "approval=pending", "approved_by=")
        self.commit("Complete reset")
        gate("set", *PASSED[:-3])
        self.commit("Reapprove the corrected metadata")
        head = self.squash_for_queue()
        result = sdd_gates.evaluate(paths, draft=True, exempt=False, approval_history=head)
        self.assertTrue(result["ok"], result["messages"])

    def test_malformed_historical_scope_keeps_its_floor_and_allows_recovery(self):
        from tooling.tests.test_gates import PASSED, standard_design

        target = Path(sdd_gates.GATES)
        target.parent.mkdir(parents=True)
        target.write_bytes(GATES.read_bytes())

        for number, corrupt in ((8, lambda text: text.replace('"repair": false', '"repair": false, "repair": false')),
                                (9, lambda text: text.replace("}\n```", "\n```", 1))):
            with self.subTest(corrupt=number):
                directory = Path(f"specs/00{number}-count")
                directory.mkdir()
                standard_design(directory)
                (directory / "tasks.md").write_text("- [ ] T001 Count\n")
                spec = directory / "spec.md"
                good = spec.read_text()
                spec.write_text(corrupt(good))
                self.assertNotEqual(spec.read_text(), good)

                def gate(*args):
                    subprocess.run([sys.executable, str(GATES), *args, "--feature-dir", str(directory)],
                                   capture_output=True, check=True)

                gate("init")
                gate("set", *PASSED[:-3])
                self.commit("Approve a malformed scope record")
                paths = [spec.as_posix()]
                spec.write_text(good)
                messages = " ".join(sdd_gates.evaluate(paths, draft=True, exempt=False)["messages"])
                self.assertIn("invalid sdd-scope at", messages)
                gate("set", "tasks=pending", "analyze=pending", "approval=pending", "approved_by=")
                self.commit("Partial reset and corrected scope")
                gate("set", *PASSED[:-3])
                self.commit("Reapproval without a complete reset")
                messages = " ".join(sdd_gates.evaluate(paths, draft=True, exempt=False)["messages"])
                self.assertIn("Stale approval history", messages)
                gate("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                     "approval=pending", "approved_by=")
                # The plan wrapper copies the decision, which now carries the retained floor.
                status = subprocess.run([sys.executable, str(GATES), "status", "--format", "json",
                                         "--feature-dir", str(directory)],
                                        capture_output=True, check=True, text=True).stdout
                decision = json.loads(status)["evidence"]
                self.assertEqual(decision["track"], "high-risk")
                self.assertIn("requirement link", decision["required"])
                inputs = {key: decision[key] for key in ("track", "reason", "required")}
                plan = directory / "plan.md"
                plan.write_text(plan.read_text().split("Evidence:")[0] + "Evidence: " + json.dumps(inputs) + "\n")
                self.commit("Complete reset and replan for the retained floor")
                gate("set", *PASSED[:-3])
                self.commit("Reapprove the floor with a valid record")
                branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
                for queued in (False, True):
                    history = self.squash_for_queue() if queued else "HEAD"
                    result = sdd_gates.evaluate(paths, draft=True, exempt=False, approval_history=history)
                    messages = " ".join(result["messages"])
                    self.assertFalse(result["ok"], messages)
                    # Replay continues past the invalid record: only its conservative floor remains due.
                    self.assertNotIn("Unverified approval history", messages)
                    self.assertNotIn("Stale approval history", messages)
                    for floor in ("requirement link", "rollout"):
                        self.assertIn(floor, messages)
                    if queued:
                        self.git("checkout", "-q", branch)
                        self.git("branch", "-q", "-D", "queue")

    def test_approved_ledger_without_history_blocks_advancement(self):
        self.git("checkout", "-q", "--orphan", "fresh")
        self.assertIn("approval history", sdd_gates.approval_drift(FEATURE)[0])
        self.assertEqual(sdd_gates.approval_drift("specs/999-missing"), [])

    def test_evaluation_checks_the_pr_evidence_even_in_a_squashed_queue(self):
        from tooling.tests.test_gates import PASSED, final_proof, standard_design, write_constitution

        # A new feature, independent of the unscoped login approval.
        directory = Path("specs/008-count")
        directory.mkdir()
        target = Path(".specify/extensions/agentic/scripts/python")
        target.mkdir(parents=True)
        for name in ("gates.py", "convergence.py"):
            (target / name).write_bytes(GATES.with_name(name).read_bytes())
        write_constitution(".")
        standard_design(directory)
        tasks = directory / "tasks.md"
        tasks.write_text("- [ ] T001 Count\n")
        for command, *args in (("init",), ("set", *PASSED)):
            subprocess.run([sys.executable, str(GATES), command, "--feature-dir", str(directory), *args], check=True,
                           capture_output=True)
        self.commit("Approve scoped count")
        tasks.write_text("- [x] T001 Count\n- [x] T002 Check count\n")
        self.commit("Implement and add an in-scope check")
        final_proof(directory)
        self.commit("Record the checked member snapshot")
        head = self.squash_for_queue()
        paths = [tasks.as_posix()]
        for history in (head, "f" * 40):
            result = sdd_gates.evaluate(paths, draft=False, exempt=False, approval_history=history,
                                        review=lambda: (False, ""))
            self.assertEqual(result["ok"], history == head, result["messages"])
        # The squash alone would accept the changed rationale as the approved design.
        plan = directory / "plan.md"
        plan.write_text(plan.read_text().replace("Python", "Go"))
        self.commit("Change approved rationale")
        result = sdd_gates.evaluate(paths, draft=True, exempt=False, approval_history=head)
        self.assertFalse(result["ok"])
        self.assertIn("Stale approval history", "\n".join(result["messages"]))

    def test_evaluate_fails_a_ready_and_a_draft_pull_request(self):
        target = Path(".specify/extensions/agentic/scripts/python")
        target.mkdir(parents=True)
        (target / "gates.py").write_bytes(GATES.read_bytes())
        self.write("plan.md", "# Plan\n\nSomething else.\n")
        for draft in (True, False):
            result = sdd_gates.evaluate([f"{FEATURE}/plan.md"], draft=draft, exempt=False)
            self.assertFalse(result["ok"])
            self.assertTrue(any("changed after the implementation was approved" in m for m in result["messages"]))
        self.commit("change the plan")
        head = self.squash_for_queue()
        result = sdd_gates.evaluate([f"{FEATURE}/plan.md"], draft=False, exempt=False, approval_history=head)
        self.assertTrue(any("changed after the implementation was approved" in m for m in result["messages"]))


if __name__ == "__main__":
    unittest.main()
