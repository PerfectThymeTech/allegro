import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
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

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", *args], check=True, capture_output=True)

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
        self.assertIn("analyze=in-progress approval=pending implement=pending converge=pending", problems[0])
        Path(FEATURE, "spec.md").unlink()
        self.assertIn("`spec.md`", sdd_gates.approval_drift(FEATURE)[0], "a deleted artifact counts")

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
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [])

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
        head = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        self.git("checkout", "-q", "--orphan", "queue")
        self.commit("squashed queue entry")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "a squash commit has no approval history")
        self.assertIn("`plan.md` changed", "\n".join(sdd_gates.approval_drift(FEATURE, head)))

    def test_without_history_or_approval_nothing_is_reported(self):
        self.git("checkout", "-q", "--orphan", "fresh")
        self.assertEqual(sdd_gates.approval_drift(FEATURE), [], "no commit recorded the approval")
        self.assertEqual(sdd_gates.approval_drift("specs/999-missing"), [])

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
        head = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        self.git("checkout", "-q", "--orphan", "queue")
        self.commit("squashed queue entry")
        result = sdd_gates.evaluate([f"{FEATURE}/plan.md"], draft=False, exempt=False, approval_history=head)
        self.assertTrue(any("changed after the implementation was approved" in m for m in result["messages"]))


if __name__ == "__main__":
    unittest.main()
