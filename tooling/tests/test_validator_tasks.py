"""Contract checks for validator-aware prompts and their task examples."""

import re
import subprocess
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

from tooling.tests.test_agent_rules import IMPLEMENTATION_EVIDENCE
from tooling.tests.test_gates import gates, sdd_gates


PRESET = Path(__file__).resolve().parents[1] / "speckit/presets/agentic-sdd"


def wrapper(command):
    manifest = (PRESET / "preset.yml").read_text(encoding="utf-8")
    entry = manifest.split(f'name: "speckit.{command}"', 1)[1].split('- type:', 1)[0]
    if 'strategy: "wrap"' not in entry:
        raise AssertionError(f"{command} needs guidance before the core procedure")
    source = (PRESET / entry.split('file: "', 1)[1].split('"', 1)[0]).read_text(encoding="utf-8")
    before, after = source.split("{CORE_TEMPLATE}")
    return before, after


class TaskGenerationTest(unittest.TestCase):
    def test_initial_and_appended_tasks_respect_due_evidence_and_companions(self):
        for command in ("tasks", "converge"):
            before, _ = wrapper(command)
            rules = " ".join(before.split())
            for rule in ("evidence.required", "evidence.omitted", "diagram and its index entry",
                         "same push", "first failing", "linked fix", "ledger history"):
                with self.subTest(command=command, rule=rule):
                    self.assertIn(rule, rules)
        _, after = wrapper("tasks")
        self.assertLess(after.index("check --through tasks"), after.index("tasks=done"))

    def test_each_generator_names_evidence_destinations_before_writing_tasks(self):
        for command in ("tasks", "converge"):
            with self.subTest(command=command):
                before, _ = wrapper(command)
                if command == "converge":
                    before = before.split("0. **Ingest pending answers.**")[0]
                rules = " ".join(before.split())
                for rule in ("observed results", "allocations", "name a destination", "`gates.py log`",
                             "`research.md`", "pull request", "Never direct evidence anywhere in `tasks.md`",
                             "beside or under a task", "check and expected outcome"):
                    self.assertIn(rule, rules)

    def test_generation_rules_precede_core_and_ledger_resets_follow_it(self):
        before, after = wrapper("tasks")
        rules = " ".join(before.split())
        for rule in ("Project checks", "Do not run discovered commands", "one pushed commit per task",
                     "diagram and its index entry", "citation and its registration", "setting and its revalidation row",
                     "tests first within the same task", "expected failure", "restores green",
                     "expected outcome", "concrete manual check"):
            with self.subTest(rule=rule):
                self.assertIn(rule, rules)
        for reset in ("analyze=pending approval=pending approved_by=", "status: superseded",
                      "implement=pending converge=pending"):
            self.assertIn(reset, after)

    def test_example_is_one_task_and_its_check_is_approval_sensitive(self):
        before, _ = wrapper("tasks")
        example, = re.findall(r"```text\n(.*?)\n```", before, re.S)
        self.assertRegex(example, r"^- \[ \] T012 \[P\] \[US1\] .+flow\.svg.+index\.md")
        task, check = example.splitlines()
        self.assertIn("`make diagrams`", check)
        legacy = "## Story\n- [X] T011 [US1] Prepare docs\n"
        later = "\n## Polish\n- [ ] T013 Proofread docs\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
            with chdir(root):
                path = root / "tasks.md"
                path.write_text(legacy + example + later, encoding="utf-8")
                progress = gates.task_progress(path.parent)
                self.assertEqual((progress["total"], progress["done"], progress["scope"]), (3, 1, ["T012"]))

        def approved_lines(text):
            return sdd_gates._task_blocks(text)[0]["T012"]

        self.assertEqual(approved_lines(example), approved_lines(example.replace("[ ]", "[X]")))
        self.assertNotEqual(approved_lines(example), approved_lines(task))
        self.assertNotEqual(approved_lines(example), approved_lines(example.replace("make diagrams", "echo ok")))


class TaskImplementationTest(unittest.TestCase):
    def test_implementation_redirects_evidence_before_core_execution(self):
        before, _ = wrapper("implement")
        rules = " ".join(before.split())
        for rule in IMPLEMENTATION_EVIDENCE:
            with self.subTest(rule=rule):
                self.assertIn(rule, rules)


class PushAnalysisTest(unittest.TestCase):
    def setUp(self):
        before, _ = wrapper("analyze")
        run = before.index("`gates.py budget`")
        report = before.index("Increment `analyze_passes`", run)
        self.assertLess(report, before.index("3. **Ask about each remaining finding."))
        self.rules = " ".join(before[run:report].split())

    def test_each_pass_checks_design_before_approval_without_demanding_future_results(self):
        for rule in ("check --through tasks", "evidence.required", "evidence.omitted",
                     "first failing", "linked fix", "not yet due"):
            self.assertIn(rule, self.rules)

    def test_each_pass_flags_task_list_evidence_not_planned_checks(self):
        self.assertIn("Flag instructions to record", self.rules)
        self.assertIn("anywhere in `tasks.md`", self.rules)
        self.assertIn("below this checkbox", self.rules)
        self.assertIn("results section", self.rules)
        self.assertIn("`research.md`", self.rules)
        self.assertIn("pull request", self.rules)
        self.assertRegex(self.rules, r"\| Evidence \| [^|]*expected outcome[^|]*`gates.py log`[^|]*\| "
                         r"Record the starting result and allocations beside this task\. \|")

    def test_each_pass_checks_evidence_before_reporting_and_asking(self):
        for rule in ("Project checks", "Do not run discovered commands", "each planned push",
                     "shared files", "unsupported command", "manual check", "older tasks",
                     "task IDs", "source location", "specific fix"):
            with self.subTest(rule=rule):
                self.assertIn(rule, self.rules)

    def test_examples_distinguish_a_gap_from_a_valid_intermediate_state(self):
        # The pairs are part of the model-facing contract, not a second analyzer.
        cases = {
            "Diagram": ("index entry already exists", "index entry deferred"),
            "Test-first": ("required bug reproducer", "optional red push"),
            "Negative test": ("asserts rejection and passes", "unrelated failure"),
        }
        for case, (valid, invalid) in cases.items():
            with self.subTest(case=case):
                self.assertRegex(self.rules, rf"\| {case} \| [^|]*{valid}[^|]*\| [^|]*{invalid}[^|]*\|")
        self.assertIn("explicitly requires a separate failing step", self.rules)
        self.assertIn("same check passes", self.rules)
