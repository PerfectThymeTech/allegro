"""Replay synthetic SDD histories without needing the baseline commit in shallow CI."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir
from unittest.mock import patch

from tooling.ci import sdd_gates, status_block
from tooling.tests.test_gates import (PASSED, assess_request, copy_gate_extension, gates, proof_entry, run,
                                      write_constitution)


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures/lightweight_sdd"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FeatureHistory(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.feature = self.root / "specs/002-count-once"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "SPECIFY_"))}
        self.env.update(SPECIFY_INIT_DIR=str(self.root), SPECIFY_FEATURE_DIRECTORY=str(self.feature),
                        SPECIFY_FEATURE_NO_PERSIST="1")
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.gates_script = copy_gate_extension(self.root, ROOT / "tooling/speckit/extensions/agentic")
        self.enterContext(patch.object(gates, "__file__", str(self.gates_script)))
        self.enterContext(patch.object(status_block, "GATES", self.gates_script))
        write_constitution(self.root)
        self.git("add", "tooling/speckit/extensions/agentic", ".specify/memory/constitution.md")
        self.git("commit", "-qm", "Fixture checkout")
        self.enterContext(chdir(self.root))

    def command(self, *args):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        return result.stdout.strip()

    def git(self, *args):
        return self.command("git", *args)

    def setup_script(self, script, *args):
        return json.loads(self.command("bash", ROOT / ".specify/scripts/bash" / script, "--json", *args))

    def gates(self, command, *args):
        return self.command(sys.executable, self.gates_script, command, "--feature-dir", self.feature, *args)

    def ci(self, *, draft, history="HEAD"):
        paths = self.git("diff", "--name-only", self.source["revision"]).splitlines()
        with chdir(self.root), patch.object(sdd_gates, "GATES", self.gates_script):
            return sdd_gates.evaluate(paths, draft=draft, exempt=False, closes={2}, approval_history=history,
                                      review=lambda: (False, ""))

    def commit(self, message):
        self.git("add", "specs")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def check_group(self, head, *, draft=False, missing=None):
        base = self.source["revision"]
        self.git("checkout", "-q", "--detach", base)
        (self.root / "unrelated.py").write_text("print('another change')\n")
        self.git("add", "unrelated.py")
        earlier = self.commit("Unrelated queued change")
        self.git("merge", "--squash", head)
        group = self.commit("Combined queue tree")
        entries = [
            {"position": i, "headCommit": {"oid": combined}, "pullRequest": {
                "number": i, "headRefOid": member, "baseRefName": "main"}}
            for i, (member, combined) in enumerate(((earlier, earlier), (head, group)), 1)
        ]
        with chdir(self.root), patch.object(sdd_gates, "GATES", ROOT / sdd_gates.GATES):
            members = sdd_gates.queue_members(entries, base, group, "main", 2, head)
            paths = members[head]
            self.assertNotIn("unrelated.py", paths)
            result = sdd_gates.evaluate(paths, draft=draft, exempt=False, closes={2},
                                         approval_history=head, queue_head=group, review=lambda: (False, ""))
            self.assertEqual(result["ok"], missing is None, result["messages"])
            if missing:
                self.assertIn(missing, " ".join(result["messages"]))
            (self.root / "unrelated.py").write_text("print('unattributed')\n")
            self.git("add", "unrelated.py")
            with self.assertRaises(ValueError):
                sdd_gates.queue_members(entries, base, group, "main", 2, head)
        self.git("restore", "--staged", "--worktree", "unrelated.py")
        self.git("checkout", "-q", "--detach", head)

    def approve_requirement(self, repair):
        original = self.root / "specs/001-count"
        original.mkdir(parents=True)
        (original / "spec.md").write_text(repair["requirement"], encoding="utf-8")
        (original / "gates.md").write_text("---\napproval: approved\napproved_by: fixture\n---\n")
        revision = self.commit("Approved count requirement")
        self.source = {"kind": "spec", "revision": revision, "reference": "specs/001-count/spec.md#fr-001",
                       "authority": "Approved count requirement"}
        return revision

    def scope(self, *flags, repair=True):
        keys = ("internalOnly", "intentChanged", "interaction", "interface", "data", "access",
                "security", "privacy", "breaking", "destructive", "irreversible")
        impact = {key: {"value": "yes" if key in flags else "no", "fact": f"Checked {key} against the diff"}
                  for key in keys}
        return {"repair": repair, "expected": "Count one ID once", "source": self.source if repair else None,
                "impact": impact}


class EvidenceBaselineTest(FeatureHistory):
    def inventory(self):
        files = sorted(p.relative_to(self.feature).as_posix()
                       for p in self.feature.rglob("*") if p.is_file())
        questions = self.feature.relative_to(self.root) / "questions.md"
        ids = set()
        for revision in self.git("log", "--format=%H", "--", questions).splitlines():
            text = self.git("show", f"{revision}:{questions.as_posix()}")
            if "gate: clarify" in text.split("---", 2)[1].splitlines():
                ids.update(re.findall(r"^## (Q\d+):", text, re.MULTILINE))
        return files, sorted(ids)

    def record_round(self, event):
        status = "answered" if "answer" in event else "open"
        text = (f"---\ngate: {event['gate']}\nround: {event['round']}\nstatus: {status}\n---\n"
                f"## {event['id']}: {event['question']}\n")
        if status == "answered":
            text += f"\nAnswer: {event['answer']}\n"
        (self.feature / "questions.md").write_text(text, encoding="utf-8")
        self.commit(f"{event['gate']} round {event['round']}: {event['id']} {status}")

    def start_repair(self):
        baseline = fixture("full-flow.json")
        self.assertEqual(baseline["revision"], "da212878636310652b7ab2d8a4748d9dae540526")
        repair = fixture("cases.json")["repair"]
        shutil.copytree(ROOT / ".specify/templates", self.root / ".specify/templates")
        (self.root / "count.py").write_text("def count(ids): return len(ids)\n")
        self.git("add", ".specify", "count.py")
        source = self.approve_requirement(repair)
        created = self.setup_script("create-new-feature.sh", "--number", "2", "--short-name", "count-once",
                                    repair["issue"])
        self.assertEqual(Path(created["SPEC_FILE"]), self.feature / "spec.md")
        self.gates("init")
        spec = f"{repair['issue']}\nRestores specs/001-count/spec.md#fr-001 at {source}.\n"
        (self.feature / "spec.md").write_text(spec, encoding="utf-8")
        for event in baseline["clarify_rounds"]:
            self.record_round(event)
            if "answer" in event:
                spec += f"{event['id']}: {event['answer']}\n"
        (self.feature / "spec.md").write_text(spec, encoding="utf-8")
        return baseline

    def test_full_repair_inventory(self):
        baseline = self.start_repair()
        self.assertEqual(Path(self.setup_script("setup-plan.sh")["IMPL_PLAN"]), self.feature / "plan.md")
        for name, content in baseline["documents"].items():
            path = self.feature / name
            self.assertTrue(path.resolve().is_relative_to(self.feature))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self.assertCountEqual(self.setup_script("setup-tasks.sh")["AVAILABLE_DOCS"],
                              ["research.md", "data-model.md", "quickstart.md"])
        (self.feature / "tasks.md").write_text(baseline["tasks"], encoding="utf-8")
        self.setup_script("check-prerequisites.sh", "--require-spec", "--require-tasks")
        self.gates("set", "clarify=passed", "plan=done", "tasks=done", "analyze=passed")
        self.assertEqual(baseline["approval"]["answer"], "approve")
        self.gates("set", "approval=approved", "approved_by=fixture")
        self.record_round(baseline["approval"])
        tasks = self.feature / "tasks.md"
        tasks.write_text(baseline["tasks"].replace("[ ]", "[X]"), encoding="utf-8")
        self.gates("set", "implement=done", "converge=converged", "awaiting=none")
        self.commit("Full-flow repair")
        self.assertEqual(self.inventory(), (baseline["files"], baseline["clarifications"]))
        self.assertEqual(self.git("diff", self.source["revision"], "--", "specs/001-count"), "")
        self.assertEqual(self.git("status", "--porcelain", "--", "specs"), "")

    def plan_repair(self, baseline, case):
        scope = self.scope("internalOnly")
        with (self.feature / "spec.md").open("a") as spec:
            spec.write(f"```sdd-scope\n{json.dumps(scope)}\n```\n")
        checklist = self.feature / "checklists/requirements.md"
        checklist.parent.mkdir(exist_ok=True)
        checklist.write_text(baseline["documents"]["checklists/requirements.md"])
        self.gates("check", "--through", "clarify")
        self.gates("set", "clarify=passed", "clarify_rounds=2")
        decision = json.loads(self.gates("status", "--format", "json"))["evidence"]
        self.assertEqual(decision["track"], case["track"])
        self.assertEqual(decision["due"], case["due"])
        self.assertCountEqual(decision["omitted"], case["omitted"])

        # Replay the installed short-plan branch, without setup-plan's full template.
        evidence = {key: decision[key] for key in ("track", "reason", "required")}
        (self.feature / "plan.md").write_text(
            "Rationale: " + baseline["documents"]["plan.md"]
            + "Checks: python3 -m unittest test_count; expect one.\nEvidence: " + json.dumps(evidence))
        self.gates("check", "--through", "plan")
        self.gates("set", "plan=done")
        self.assertEqual(self.setup_script("setup-tasks.sh")["AVAILABLE_DOCS"], [])
        test_id = "test_count.py::Counter.test_once"
        tasks = self.feature / "tasks.md"
        tasks.write_text(baseline["tasks"].replace("in test_count:", f"in {test_id}, expect")
                         .replace("; T002 restores", "; fix task T002 restores")
                         .replace("Run python3 -m unittest test_count;", f"Restore FR-001; rerun {test_id};"))
        self.setup_script("check-prerequisites.sh", "--require-spec", "--require-tasks")
        self.gates("check", "--through", "tasks")
        self.gates("set", "tasks=done", "analyze=passed", "analyze_passes=1")
        self.assertEqual(baseline["approval"]["answer"], "approve")
        self.gates("set", "approval=approved", "approved_by=fixture")
        self.record_round(baseline["approval"])
        return {"requirement": self.source["reference"], "test": test_id, "revision": "staged",
                "expected": scope["expected"]}

    def test_lightweight_repair_from_same_answers_through_merge_checks(self):
        baseline = self.start_repair()
        case = fixture("cases.json")["repair"]
        result = self.plan_repair(baseline, case)
        tasks = self.feature / "tasks.md"
        self.gates("set", "implement=in-progress")

        example = case["example"]
        (self.root / "test_count.py").write_text(
            "import unittest\nfrom count import count\n\nclass Counter(unittest.TestCase):\n"
            f"    def test_once(self): self.assertEqual(count({example['ids']!r}), {example['expected']})\n")
        command = [sys.executable, "-B", "-m", "unittest", "test_count"]
        red = subprocess.run(command, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(red.returncode, 1)
        self.assertIn(f"AssertionError: {example['observed']} != {example['expected']}", red.stderr)
        self.git("add", "test_count.py")
        result.update(actual="Counted the same ID twice", result="fail")
        self.gates("log", "reproduction " + json.dumps(result))
        self.gates("check", "--through", "first task")
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]", 1))
        self.commit("Reproduce the double count")
        self.gates("check", "--require", "any")

        (self.root / "count.py").write_text("def count(ids): return len(set(ids))\n")
        self.command(*command)
        self.git("add", "count.py")
        result.update(actual=result["expected"], result="pass")
        self.gates("log", "regression " + json.dumps(result))
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        self.commit("Restore the distinct count")
        self.gates("check", "--through", "implementation")
        self.gates("set", "implement=done")
        pending = self.ci(draft=False)
        self.assertFalse(pending["ok"])
        self.assertIn("gate `converge` is `pending`", " ".join(pending["messages"]))
        self.command(*command)
        self.gates("set", "converge=in-progress")
        self.gates("log", proof_entry(self.feature, "Checked restored count and tests."))
        self.gates("check", "--through", "completion")
        self.gates("set", "converge=converged", "converge_passes=1", "awaiting=none")
        head = self.commit("Verify the completed repair")
        self.gates("check", "--require", "merge")
        files, questions = self.inventory()
        omitted = {"data-model.md", "quickstart.md", "research.md"}
        self.assertCountEqual(files, set(baseline["files"]) - omitted)
        self.assertEqual(questions, baseline["clarifications"])
        self.assertEqual(self.git("diff", self.source["revision"], "--", "specs/001-count"), "")
        ready = self.ci(draft=False)
        self.assertTrue(ready["ok"], ready["messages"])
        self.check_group(head)
        self.git("checkout", "-q", "--orphan", "queue")
        self.commit("Squashed queue candidate")
        queued = self.ci(draft=False, history=head)
        self.assertTrue(queued["ok"], queued["messages"])
        ledger = self.feature / "gates.md"
        saved = ledger.read_text()
        for event, missing in (("reproduction", "failed reproduction"), ("regression", "passing regression")):
            ledger.write_text("".join(line for line in saved.splitlines(True) if f" — {event} " not in line))
            rejected = self.ci(draft=False, history=head)
            self.assertFalse(rejected["ok"])
            self.assertIn(f"missing evidence: {missing}", " ".join(rejected["messages"]))
        ledger.write_text(saved)

    def test_four_independent_evidence_expectations(self):
        cases = fixture("cases.json")
        self.assertEqual(set(cases), {"repair", "interaction", "contract", "escalation"})
        for name, case in cases.items():
            with self.subTest(case=name):
                required = set().union(*case["due"].values())
                self.assertTrue(required.isdisjoint(case["omitted"]))
                self.assertTrue({"spec", "plan", "tasks", "ledger"} <= required)
        self.assertEqual(cases["repair"]["track"], "lightweight")
        self.assertIn("failed reproduction", cases["repair"]["due"]["first task"])
        self.assertIn("passing regression", cases["repair"]["due"]["completion"])
        self.assertIn("visual decision", cases["interaction"]["due"]["clarify"])
        self.assertIn("compatibility", cases["contract"]["due"]["plan"])
        self.assertEqual(cases["escalation"]["track"], "high-risk")
        self.assertTrue({"data model", "rollout", "recovery"} <= set(cases["escalation"]["due"]["plan"]))


class ScopeHistory(FeatureHistory):
    def setUp(self):
        super().setUp()
        self.cases = fixture("cases.json")
        self.approve_requirement(self.cases["repair"])
        self.feature.mkdir()
        self.spec = self.feature / "spec.md"

    def classify(self, scope, extra=""):
        self.spec.write_text(f"# Scope\n```sdd-scope\n{json.dumps(scope)}\n```\n{extra}", encoding="utf-8")
        return gates.classify_scope(self.feature)


class ScopeTest(ScopeHistory):
    def test_tracks_and_stage_obligations_match_independent_cases(self):
        inputs = {"repair": self.scope("internalOnly"), "interaction": self.scope("interaction", repair=False),
                  "contract": self.scope("interface", repair=False),
                  "escalation": self.scope("data", "irreversible")}
        for name, scope in inputs.items():
            with self.subTest(case=name):
                expected = self.cases[name]
                scope["expected"] = expected["issue"]
                result = self.classify(scope)
                self.assertEqual(result["problems"], [])
                self.assertEqual(result["track"], expected["track"])
                self.assertTrue(result["reason"])
                self.assertEqual(result["due"], expected["due"])
                self.assertCountEqual(result["omitted"], expected["omitted"])
                self.assertCountEqual(result["required"], sum(expected["due"].values(), []))

    def test_only_a_human_not_required_decision_omits_the_diagram(self):
        unknown = self.scope(repair=False)
        unknown["impact"]["interaction"]["value"] = "unknown"
        decisions = {"required": "Diagram decision: required\n", "missing": "",
                     "duplicate": "Diagram decision: not required\nDiagram decision: not required\n",
                     "unknown": "Diagram decision: maybe later\n",
                     "commented": "<!-- Diagram decision: not required -->\n"}
        for impact, scope in (("yes", self.scope("interaction", repair=False)), ("unknown", unknown)):
            for name, line in decisions.items():
                with self.subTest(interaction=impact, decision=name):
                    result = self.classify(scope, "## Visual decision\n" + line)
                    self.assertIn("diagram", result["due"]["plan"])
                    self.assertIn("diagram index", result["due"]["plan"])
                    self.assertNotIn("diagram", result["omitted"])
            with self.subTest(interaction=impact, decision="not required"):
                result = self.classify(scope, "## Visual decision\nDiagram decision: not required\n")
                self.assertNotIn("diagram", result["required"])
                self.assertNotIn("diagram index", result["required"])
                self.assertIn("diagram", result["omitted"])
        for line in ("", "Diagram decision: required\n"):
            with self.subTest(nonvisual=line):
                result = self.classify(self.scope("interface", repair=False), line)
                self.assertNotIn("diagram", result["required"])
                self.assertIn("diagram", result["omitted"])

    def test_plan_needs_substantive_diagram_labels_unless_waived(self):
        self.gates("init")
        self.gates("set", "clarify=passed")
        for line, labels, ok in (("Diagram decision: required\n", "", False),
                                 ("", "Diagram: See flow.svg.\nDiagram index: Listed in docs/diagrams.md.\n", True),
                                 ("Diagram decision: required\n", "Diagram: TODO\nDiagram index:\n", False),
                                 ("Diagram decision: not required\n", "", True)):
            with self.subTest(decision=line, labels=labels):
                decision = self.classify(self.scope("interaction", repair=False), line)
                inputs = {key: decision[key] for key in ("track", "reason", "required")}
                design = ("Rationale: Focus order follows reading order.\nChecks: Run unittest.\n"
                          "Flow: Tab reaches the filter, then results.\nLayout: Filter above results.\n"
                          "Reading order: Filter, then results.\nAccessible use: Visible focus ring.\n")
                (self.feature / "plan.md").write_text(design + labels + "Evidence: " + json.dumps(inputs))
                for name in ("research.md", "data-model.md", "quickstart.md"):
                    (self.feature / name).write_text("Keyboard navigation keeps the stored results unchanged.\n")
                self.spec.write_text(self.spec.read_text() + "Visual decision: Keep the filter above results.\n")
                code, output = run("check", "--feature-dir", str(self.feature), "--through", "plan")
                self.assertEqual(code == 0, ok, output)
                if not ok:
                    self.assertIn("diagram", output)

    def test_prior_grant_keeps_a_required_diagram(self):
        scope = self.scope("interaction", repair=False)
        self.gates("init")
        approved = self.classify(scope, "Diagram decision: required\n")
        self.assertIn("diagram", approved["required"])
        (self.feature / "plan.md").write_text("Evidence: " + json.dumps(
            {key: approved[key] for key in ("track", "reason", "required")}))
        self.gates("set", "clarify=passed", "plan=done", "tasks=done", "analyze=passed",
                   "approval=approved", "approved_by=fixture")
        (self.feature / "tasks.md").write_text("- [ ] T001 Change focus order\n")
        self.commit("Approved interaction design")
        self.classify(scope, "Diagram decision: not required\n")
        self.assertIn("diagram", gates.classify_scope(self.feature)["omitted"])
        decision = json.loads(self.gates("status", "--format", "json"))["evidence"]
        self.assertIn("diagram", decision["required"])
        self.assertIn("diagram index", decision["required"])
        self.assertNotIn("diagram", decision["omitted"])

    def test_binding_versioned_manual_and_contract(self):
        for kind in ("manual", "contract"):
            with self.subTest(kind=kind):
                path = self.root / f"{kind}.md"
                path.write_text("## Counting\nCount an ID once per batch.\n")
                self.git("add", path.name)
                self.source.update(kind=kind, reference=f"{path.name}#counting",
                                   authority=f"Binding {kind} for all batches", revision=self.commit(kind))
                result = self.classify(self.scope("internalOnly"))
                self.assertEqual((result["track"], result["problems"]), ("standard", []))
                self.assertIn("binding proof", result["reason"])
                self.assertIn("requirement link", result["due"]["clarify"])
                for label in ("## Counting\nDecision:\nRationale:\n",
                              "## Counting\n| Field | Meaning |\n| --- | --- |\n"):
                    with self.subTest(evidence=label):
                        path.write_text(label, encoding="utf-8")
                        self.git("add", path.name)
                        self.source["revision"] = self.commit(f"Empty {kind} evidence")
                        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_self_asserted_manual_does_not_select_lightweight(self):
        notes = self.root / "notes.md"
        notes.write_text("## Counting\nThis note is the binding manual: count an ID once.\n")
        self.git("add", notes.name)
        self.source.update(kind="manual", reference="notes.md#counting",
                           authority="Self-declared binding manual", revision=self.commit("Notes"))
        result = self.classify(self.scope("internalOnly"))
        self.assertEqual((result["track"], result["problems"]), ("standard", []))
        self.assertIn("research", result["required"])
        self.source.update(reference="notes.md#missing")
        self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "standard")
        self.assertIn("Unverified requirement source", self.classify(self.scope("internalOnly"))["problems"])

    def test_quoted_source_approval_is_accepted(self):
        ledger = self.root / "specs/001-count/gates.md"
        for quote in ('"', "'"):
            with self.subTest(quote=quote):
                ledger.write_text(f"---\napproval: {quote}approved{quote}\napproved_by: {quote}fixture{quote}\n---\n")
                self.source["revision"] = self.commit(f"Quoted approval {quote}")
                self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        ledger.write_text("---\napproval: \"approved\"\napproval: approved\napproved_by: fixture\n---\n")
        self.source["revision"] = self.commit("Duplicate approval")
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_repeated_calculation_is_read_only(self):
        self.gates("init")
        expected = self.classify(self.scope("internalOnly"))
        self.commit("Repair scope")
        self.assertEqual(gates.classify_scope(self.feature), expected)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_exact_requirement_in_a_spec_list_or_line_reference(self):
        (self.root / "specs/001-count/spec.md").write_text(
            "# Counting\n\n- **FR-001**: Count each ID once.\n- **FR-002**: Preserve order.\n")
        self.source["revision"] = self.commit("Numbered requirements")
        for anchor in ("FR-001", "L3"):
            self.source["reference"] = f"specs/001-count/spec.md#{anchor}"
            self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        for anchor in ("L3-L4", "L99", "FR-003", "counting"):
            self.source["reference"] = f"specs/001-count/spec.md#{anchor}"
            self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_empty_requirement_blocks_cannot_borrow_neighboring_content(self):
        spec = self.root / "specs/001-count/spec.md"
        for requirement in (
                "## FR-001\nDecision:\nRationale:\n\n## FR-002\nPreserve order.\n",
                "## FR-001\n| Field | Meaning |\n| --- | --- |\n\n## FR-002\nPreserve order.\n"):
            with self.subTest(requirement=requirement):
                spec.write_text(requirement, encoding="utf-8")
                self.source["revision"] = self.commit("Empty requirement block")
                self.source["reference"] = "specs/001-count/spec.md#fr-001"
                self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

        spec.write_text("## FR-001\nCount each ID once.\n\n## FR-002\nPreserve order.\n", encoding="utf-8")
        self.source["revision"] = self.commit("Substantive requirement block")
        self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_source_verification_uses_the_invoking_checkout_boundary(self):
        foreign_root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source_spec = foreign_root / "specs/001-count/spec.md"
        source_spec.parent.mkdir(parents=True)
        source_spec.write_text("## FR-001\nCount each ID once.\n", encoding="utf-8")
        source_ledger = source_spec.with_name("gates.md")
        source_ledger.write_text("---\napproval: approved\napproved_by: fixture\n---\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=foreign_root, check=True)
        subprocess.run(["git", "config", "user.name", "Foreign Fixture"], cwd=foreign_root, check=True)
        subprocess.run(["git", "config", "user.email", "foreign@example.com"], cwd=foreign_root, check=True)
        subprocess.run(["git", "add", "specs"], cwd=foreign_root, check=True)
        subprocess.run(["git", "commit", "-qm", "Foreign checkout"], cwd=foreign_root, check=True)
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=foreign_root, check=True,
                                  capture_output=True, text=True).stdout.strip()
        foreign_feature = foreign_root / "specs/002-external"
        source = {"kind": "spec", "revision": revision,
                  "reference": "specs/001-count/spec.md#fr-001", "authority": "Approved count requirement"}

        self.assertFalse(gates._source_verified(foreign_feature, source, revision))

    def test_changes_to_the_cited_requirement_or_approval_stop_reuse(self):
        spec = self.root / "specs/001-count/spec.md"
        spec.write_text("## FR-001\nCount every occurrence.\n")
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        spec.write_text(self.cases["repair"]["requirement"])
        (spec.parent / "gates.md").write_text("---\napproval: pending\n---\n")
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_ambiguous_or_empty_authority_is_not_proof(self):
        ledger = self.root / "specs/001-count/gates.md"
        for approver in ("TBD", "fixture\napproved_by:"):
            ledger.write_text(f"---\napproval: approved\napproved_by: {approver}\n---\n")
            self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        manual = self.root / "manual.md"
        manual.write_text("# Counting\n\n## Results\nTBD\n")
        self.git("add", manual.name)
        self.source.update(kind="manual", revision=self.commit("Incomplete manual"))
        for anchor in ("counting", "L1", "L1-L4"):
            self.source["reference"] = f"manual.md#{anchor}"
            self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_strictest_track_unions_all_impacts(self):
        for flag in ("access", "security", "privacy", "breaking", "destructive", "irreversible"):
            with self.subTest(flag=flag):
                result = self.classify(self.scope("interface", "data", "interaction", "intentChanged", flag))
                self.assertEqual(result["track"], "high-risk")
                self.assertIn(flag, result["reason"])
                self.assertTrue({"compatibility", "transition", "accessible use", "acceptance scenarios",
                                 "rollout", "recovery"} <= set(result["required"]))
        self.assertIn("contract", self.classify(self.scope("breaking"))["required"])
        self.assertIn("integrity", self.classify(self.scope("destructive"))["required"])

    def test_unknowns_and_conflicts_never_remove_plausible_requirements(self):
        scope = self.scope("internalOnly", "interface")
        result = self.classify(scope)
        self.assertEqual(result["track"], "standard")
        self.assertIn("contract", result["required"])
        self.assertTrue(result["problems"])
        scope["impact"]["privacy"]["value"] = "unknown"
        scope["impact"]["data"]["value"] = "unknown"
        result = self.classify(scope)
        self.assertEqual(result["track"], "high-risk")
        self.assertTrue({"contract", "transition", "recovery"} <= set(result["required"]))
        self.assertTrue(result["problems"])

    def test_absent_duplicate_or_invalid_scope_does_not_allow_omissions(self):
        valid = json.dumps(self.scope("internalOnly"))
        block = f"```sdd-scope\n{valid}\n```\n"
        for text in ("# Bug", block * 2, block.rstrip("`\n"), block.replace(valid, "[]"),
                     block.replace(valid, "{"), block.replace(valid, '{"repair":false,' + valid[1:]),
                     block.replace('"value": "no"', '"value": "yes", "value": "no"')):
            with self.subTest(text=text[:60]):
                self.spec.write_text(text)
                result = gates.classify_scope(self.feature)
                self.assertTrue(result["problems"])
                self.assertEqual(result["track"], "high-risk")
                self.assertTrue({"contract", "transition", "accessible use", "rollout"} <= set(result["required"]))

    def test_all_fields_and_supporting_facts_are_required(self):
        valid = self.scope("internalOnly")
        for field in valid:
            with self.subTest(field=field):
                result = self.classify({k: v for k, v in valid.items() if k != field})
                self.assertTrue(result["problems"])
                self.assertNotEqual(result["track"], "lightweight")
        for field in valid["impact"]:
            for bad in (None, {"value": False, "fact": "false"}, {"value": "no", "fact": "  "}):
                with self.subTest(field=field, bad=bad):
                    scope = self.scope("internalOnly")
                    scope["impact"][field] = bad
                    result = self.classify(scope)
                    self.assertTrue(result["problems"])
                    self.assertNotEqual(result["track"], "lightweight")
        for invalid in ({"repair": 1}, {"expected": "TODO"}, {"expected": "[NEEDS CLARIFICATION]"},
                        {"track": "lightweight"}, {"impact": []}):
            self.assertTrue(self.classify(valid | invalid)["problems"])

    def test_unsupported_or_unverifiable_authority_is_not_proof(self):
        scope = self.scope("internalOnly")
        self.assertEqual(self.classify(scope | {"source": None})["track"], "standard")
        self.assertEqual(self.classify(self.scope("internalOnly", repair=False))["track"], "standard")
        for change in ({"kind": "issue"}, {"authority": ""}, {"revision": "main"}, {"revision": "a" * 40},
                       {"reference": "specs/001-count/spec.md#fr-999"}, {"reference": "specs/001-count/spec.md"},
                       {"reference": "https://example.org/manual#count"}, {"reference": "../manual.md#count"},
                       {"reference": "/manual.md#count"}, {"reference": "specs/002-count-once/spec.md#fr-001"}):
            with self.subTest(change=change):
                result = self.classify(scope | {"source": self.source | change})
                self.assertNotEqual(result["track"], "lightweight")
                self.assertTrue(result["problems"])
        (self.root / "specs/001-count/gates.md").write_text("---\napproval: pending\n---\n")
        self.source["revision"] = self.commit("Reopen approval")
        self.assertNotEqual(self.classify(scope)["track"], "lightweight")

    def test_current_citation_must_use_regular_spec_and_ledger_even_if_contents_match(self):
        self.gates("init")
        self.gates("set", "clarify=passed")
        self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        head = self.commit("Verified citation")
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("gates.md", "spec.md"):
            with self.subTest(name=name):
                path = self.root / "specs/001-count" / name
                original = path.read_bytes()
                target = outside / name
                target.write_bytes(original)
                path.unlink()
                path.symlink_to(target)
                try:
                    self.assertNotEqual(gates.classify_scope(self.feature)["track"], "lightweight")
                    for history in ("HEAD", head):
                        result = self.ci(draft=True, history=history)
                        self.assertFalse(result["ok"], result["messages"])
                        self.assertIn("Unverified requirement source", " ".join(result["messages"]))
                finally:
                    path.unlink()
                    path.write_bytes(original)
        self.assertTrue(self.ci(draft=True)["ok"])

    def test_symlinks_are_not_evidence(self):
        original = self.root / "specs/001-count/spec.md"
        self.assertEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        outside = self.root / "other.md"
        self.spec.rename(outside)
        self.spec.symlink_to(outside)
        self.assertTrue(gates.classify_scope(self.feature)["problems"])
        self.spec.unlink()
        link = self.root / "manual.md"
        link.symlink_to(original)
        self.git("add", link.name)
        self.source.update(kind="manual", reference="manual.md#fr-001", revision=self.commit("Link"))
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")


class GenerationTest(ScopeHistory):
    def test_reassessment_precedes_resume_direct_work_and_completion(self):
        def instructions(name):
            text = (ROOT / f".github/skills/speckit-{name}/SKILL.md").read_text(encoding="utf-8")
            return " ".join(text.split())

        start = instructions("agentic-start").split("4. **Ingest pending answers.**")[0]
        shared = (ROOT / ".github/copilot-instructions.md").read_text(encoding="utf-8")
        shared = " ".join(shared.split("<!-- sdd-agents:start -->")[1].split("### Assessing an idea")[0].split())
        for text in (start, shared):
            for rule in ("issue", "authority", "uncommitted", "approved", "gates.py log", "clarify=pending",
                         "approved_by=", "in-scope", "unchanged"):
                self.assertIn(rule, text)
        for name, work, finish in (("implement", "set implement=in-progress", "9. When every task"),
                                   ("converge", "set converge=in-progress", "Only `next=eligible`")):
            with self.subTest(name=name):
                text = instructions(name)
                before, after = text.split(work, 1)
                for rule in ("issue", "authority", "uncommitted", "gates.py log", "reopen", "agentic-start"):
                    self.assertIn(rule, before)
                final = after.split(finish, 1)[1].split("check --through ", 1)[0]
                self.assertIn("reassess", final.lower())
                if name == "converge":
                    self.assertIn("before appending", before)
                    handoff = after.split("4. **Apply repairs.**", 1)[1].split("set implement=in-progress", 1)[0]
                    self.assertLess(handoff.index("reassess"), handoff.index("check --through tasks"))
                else:
                    self.assertIn("before each task", before.lower())

    def test_a_converged_feature_starts_no_other_pass(self):
        instruction = ("Converge once: when the ledger says `converge=converged` and `gates.py check --through "
                       "completion` succeeds, report `Converged` and stop, unless a person explicitly asked for "
                       "another pass.")
        source = (ROOT / "tooling/speckit/presets/agentic-sdd/commands/speckit.converge.wrap.md").read_text()
        installed = (ROOT / ".github/skills/speckit-converge/SKILL.md").read_text()
        for text in (source, installed):
            with self.subTest(source=text is source):
                normalized = " ".join(text.split())
                self.assertIn(instruction, normalized)
                self.assertLess(normalized.index(instruction), normalized.index("4. **Apply repairs.**"))

    def test_installed_loops_consult_evidence_without_shortcutting_gates(self):
        for command, core, gate in (
                ("clarify", "Core clarify", "clarify=passed"),
                ("tasks", "Core task generation", "tasks=done"),
                ("analyze", "Core analyze", "approval=approved"),
                ("implement", "Core implement", "implement=done"),
                ("converge", "Core converge", "converge=converged")):
            with self.subTest(command=command):
                text = (ROOT / f".github/skills/speckit-{command}/SKILL.md").read_text()
                before, _ = text.split("## " + core, 1)
                self.assertIn("gates.py status --format json", " ".join(before.split()))
                self.assertIn("evidence.omitted", before)
                self.assertIn(gate, text)
                if command == "clarify":
                    self.assertIn("Visual decision:", before)
                    self.assertIn("Never ask solely", before)
                    self.assertLess(before.index("check --through clarify"), before.index(gate))
                if command in ("implement", "converge"):
                    self.assertIn("approval=approved", before)
                    stage = "implementation" if command == "implement" else "completion"
                    gate_command = f"gates.py set {gate}" if command == "converge" else gate
                    self.assertLess(before.index(f"check --through {stage}"), before.index(gate_command))
                if command == "implement":
                    for item in ("reproduction", "regression", "requirement", "test", "revision", "expected",
                                 "actual", "result", "staged", "check --through \"first task\""):
                        self.assertIn(item, before)

    def test_installed_commands_select_before_core_and_preserve_resets(self):
        def skill(name):
            return (ROOT / f".github/skills/speckit-{name}/SKILL.md").read_text(encoding="utf-8")

        self.assertIn("evidence.required", skill("agentic-start"))
        specify = skill("specify").split("## Pre-Execution Checks")[0]
        for field in ("sdd-scope", "repair", "expected", "source", "impact", *gates.IMPACTS):
            self.assertIn(field, specify)
        plan = skill("plan")
        before, core = plan.split("## Core plan procedure")
        core, after = core.split("## Agentic SDD: ledger update")
        self.assertIn("setup-plan.sh", core)
        for rule in ("status --format json", "lightweight", "standard", "high-risk", "Constitution Check",
                     "Rationale:", "Checks:", "Evidence:", "do not create", "do not delete"):
            self.assertIn(rule, " ".join(before.split()))
        self.assertLess(after.index("--through plan"), after.index("plan=done"))
        self.assertIn("tasks=pending analyze=pending approval=pending", after)
        self.assertIn("implement=pending converge=pending", after)

    def test_specify_initializes_the_ledger_before_reading_status(self):
        # `status` reads gates.md, so a fresh feature must run the idempotent init first.
        for path in (".github/skills/speckit-specify/SKILL.md",
                     ".specify/presets/agentic-sdd/.composed/speckit.specify.md",
                     "tooling/speckit/presets/agentic-sdd/commands/speckit.specify.prepend.md"):
            with self.subTest(path=path):
                text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
                init = text.find("gates.py init --feature-dir specs/<FEATURE_ID>")
                self.assertNotEqual(init, -1)
                self.assertLess(init, text.index("status --format json"))

    def test_installed_selection_accepts_short_plan_for_each_source_only(self):
        self.gates("init")
        self.gates("set", "clarify=passed")
        approved = dict(self.source)
        for kind in ("spec", "manual", "contract"):
            with self.subTest(kind=kind):
                if kind != "spec":
                    path = self.root / f"{kind}.md"
                    path.write_text("# Counting\nCount one ID once.\n")
                    self.git("add", path.name)
                    self.source.update(kind=kind, reference=f"{path.name}#counting", revision=self.commit(kind))
                self.classify(self.scope("internalOnly"))
                cli = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"
                decision = json.loads(self.command(sys.executable, cli, "status", "--format", "json",
                                                   "--feature-dir", self.feature))["evidence"]
                self.assertEqual(decision["track"], "lightweight" if kind == "spec" else "standard")
                inputs = {key: decision[key] for key in ("track", "reason", "required")}
                (self.feature / "plan.md").write_text("Rationale: A local set avoids shared state.\n"
                                                       "Checks: Run unittest.\nEvidence: " + json.dumps(inputs))
                if kind == "spec":
                    self.gates("check", "--through", "plan")
                else:
                    code, output = run("check", "--feature-dir", str(self.feature), "--through", "plan")
                    self.assertEqual(code, 1)
                    self.assertIn("missing evidence: research", output)
                self.assertEqual({p.name for p in self.feature.iterdir()}, {"spec.md", "plan.md", "gates.md"})
        self.source = approved
        self.classify(self.scope("internalOnly"))
        decision = json.loads(self.command(sys.executable, cli, "status", "--format", "json",
                                           "--feature-dir", self.feature))["evidence"]
        self.assertEqual(decision["track"], "lightweight")
        inputs = {key: decision[key] for key in ("track", "reason", "required")}
        (self.feature / "plan.md").write_text("Rationale: A local set avoids shared state.\n"
                                               "Checks: Run unittest.\nEvidence: " + json.dumps(inputs))
        authored = self.feature / "research.md"
        authored.write_text("Existing notes on batch counts.\n")
        self.gates("check", "--through", "plan")
        self.assertEqual(authored.read_text(), "Existing notes on batch counts.\n")
        self.classify(self.scope("interface", repair=False))
        code, output = run("check", "--feature-dir", str(self.feature), "--through", "plan")
        self.assertEqual(code, 1)
        self.assertIn("missing evidence: contract", output)


class ReviewTest(unittest.TestCase):
    def test_review_rules_distinguish_allowed_omissions_from_missing_design(self):
        cases = fixture("cases.json")
        rules = (ROOT / "REVIEW.md").read_text().split("## SDD pull requests")[1].split("## Tone")[0]
        rows = {}
        for line in rules.splitlines():
            if line.startswith("| "):
                trigger, evidence = line.strip("|").split("|")
                rows[trigger.strip().lower()] = evidence.lower()

        repair = rows["lightweight"]
        self.assertIn("may omit", repair)
        for name in cases["repair"]["omitted"]:
            self.assertIn(name, repair)
        for name, trigger in (("interaction", "interaction"), ("contract", "interface"),
                              ("escalation", "high-risk")):
            with self.subTest(case=name):
                design = rows["standard"] + rows[trigger]
                if name == "escalation":
                    design += rows["data"]
                for item in cases[name]["due"]["plan"][3:]:
                    self.assertIn(item, design)
        self.assertIn("visual decision", rows["interaction"])
        self.assertIn("index", rows["interaction"])
        self.assertIn("acceptance scenarios", rows["changed intent"])
        for rule in ("approved spec", "binding", "manual", "failed reproduction", "passing regression",
                     "missing evidence", "never downgrade", "prior approval", "irreversible"):
            self.assertIn(rule, " ".join(rules.lower().split()))

    def test_independent_workflow_checks_sources_not_just_status(self):
        workflow = (ROOT / ".github/workflows/sdd-spec-review.md").read_text()
        review = " ".join(workflow.split("# SDD spec-conformance review")[1].lower().split())
        for rule in ("base branch", "review.md", "full diff", "sdd-scope", "cited revision",
                     "authority", "omitted", "missing", "stale approval", "never execute"):
            self.assertIn(rule, review)


class StageTest(ScopeHistory):
    def setUp(self):
        super().setUp()
        self.gates("init")

    def evidence(self):
        code, output = run("status", "--feature-dir", str(self.feature), "--format", "json")
        self.assertEqual(code, 0)
        return json.loads(output)["evidence"]

    def check(self, *args, missing=None):
        code, output = run("check", "--feature-dir", str(self.feature), *args)
        self.assertEqual(code, int(bool(missing)), output)
        if missing:
            self.assertIn(missing, output)

    def plan(self, decision):
        inputs = {key: decision[key] for key in ("track", "reason", "required")}
        (self.feature / "plan.md").write_text(
            "Rationale: Python set instead of global state for batch isolation.\n"
            "Checks: python3 -m unittest in Linux CI.\nEvidence: " + json.dumps(inputs) + "\n")

    def test_local_and_pr_summaries_name_only_due_gaps(self):
        self.gates("set", "clarify=passed", "plan=done")
        generator = (ROOT / ".github/skills/speckit-plan/SKILL.md").read_text().split("## Core plan")[0].lower()
        for name, scope in (("repair", self.scope("internalOnly")),
                            ("interaction", self.scope("interaction", repair=False)),
                            ("contract", self.scope("interface", repair=False)),
                            ("escalation", self.scope("data", "irreversible"))):
            with self.subTest(case=name):
                expected = self.cases[name]
                self.plan(self.classify(scope))
                gaps = expected["due"]["plan"][3:]
                if name == "interaction":
                    gaps = ["visual decision", *gaps]
                code, local = run("status", "--feature-dir", str(self.feature))
                self.assertEqual(code, 0)
                snapshot = json.loads(status_block.gate_status(self.feature, "--format", "json"))
                details = snapshot["evidence"]
                self.assertEqual(details["due"], expected["due"])
                self.assertCountEqual(details["omitted"], expected["omitted"])
                for item in expected["due"]["plan"][1:]:
                    self.assertIn(item.replace("data model", "data-model"), generator)
                self.assertEqual(details["missing"], gaps)
                summary = f"{expected['track']} — {details['reason']}; "
                summary += "missing: " + ", ".join(gaps) if gaps else "none due"
                self.assertIn(summary, local)
                block = status_block.render(local, self.feature, "https://h/o/r/blob/abc", snapshot=snapshot)
                top = block.split("<details")[0]
                self.assertIn(f"| **Evidence** | {summary} |", top)
                self.assertIn("| **Next** |", top)
                self.assertEqual(block.count(summary), 1)
                self.assertNotIn("contracts/", block)
                self.git("add", "specs")
                draft = self.ci(draft=True)
                self.assertEqual(draft["ok"], not gaps, draft["messages"])
                self.assertIn(summary, draft["status_md"])
                for item in gaps:
                    self.assertIn(f"missing evidence: {item}", " ".join(draft["messages"]))

    def test_prospective_stage_never_advances_a_gate(self):
        self.spec.write_text("# Count\n")
        self.check()
        self.check("--through", "clarify", missing="scope")
        self.assertEqual(self.evidence()["missing"], [])
        self.gates("set", "clarify=passed")
        self.check(missing="scope")
        decision = self.classify(self.scope("internalOnly"))
        self.check()
        self.check("--through", "plan", missing="plan")
        self.plan(decision)
        self.check("--through", "plan")
        self.gates("set", "plan=done")
        self.check()
        evidence = self.evidence()
        self.assertEqual(evidence["missing"], [])
        self.assertEqual(evidence["required"], decision["required"])
        self.assertIn("specs/002-count-once/plan.md", evidence["links"])
        self.assertFalse(set(evidence["omitted"]) & set(evidence["required"]))
        (self.feature / "plan.md").write_text("## Rationale\nTODO\n## Checks\n[NEEDS CLARIFICATION]\n")
        self.check(missing="rationale")
        self.assertIn("checks", self.evidence()["missing"])

    def test_full_evidence_is_cumulative(self):
        decision = self.classify(self.scope("interface", "interaction", "data", "intentChanged", "privacy",
                                            repair=False))
        self.plan(decision)
        self.gates("set", "clarify=passed", "plan=done")
        self.check(missing="visual decision")
        self.assertIn("acceptance scenarios", self.evidence()["missing"])
        self.spec.write_text(self.spec.read_text() + "\nVisual decision: Q1 choose keyboard first.\n"
                             "Acceptance scenarios: Given focus, Tab reaches results.\n")
        documents = {"research.md": "Compared keyboard traversal options.", "quickstart.md": "Run the demo.",
                     "data-model.md": "Integrity: Unique IDs.\nTransition: Backfill IDs.",
                     "contracts/result.md": "Compatibility: Existing optional fields retained.",
                     "plan.md": "Flow: Filter to result.\nLayout: Filter above results.\nReading order: Filter first.\n"
                                "Accessible use: Tab between items.\nDiagram: Filter-to-result flow.\n"
                                "Diagram index: docs/diagrams/README.md lists the flow.\n"
                                "Impact: Sensitive IDs.\nRollout: Pilot.\n"
                                "Success and failure checks: Monitor rejects.\nRecovery: Restore backup."}
        for name, text in documents.items():
            path = self.feature / name
            path.parent.mkdir(exist_ok=True)
            with path.open("a") as handle:
                handle.write(text + "\n")
        self.check()
        for name, content in documents.items():
            path = self.feature / name
            saved = path.read_text()
            for line in content.splitlines():
                label = line.partition(":")[0].lower()
                if label not in decision["required"]:
                    continue
                with self.subTest(missing=label):
                    path.write_text(saved.replace(line, ""))
                    self.check(missing=f"missing evidence: {label}")
                    path.write_text(saved)
                    self.check()
        for name in documents:
            with self.subTest(name=name):
                path = self.feature / name
                content = path.read_text()
                path.write_text("## Placeholder\n<!-- not evidence -->\nTODO\n")
                self.assertTrue(self.evidence()["missing"])
                path.write_text(content)
        contract = self.feature / "contracts/result.md"
        other = self.feature / "contracts/events.md"
        other.write_text("Compatibility: New event stream is additive.\n")
        self.check()
        other.write_text("Events are published after each batch.\nCompatibility: TBD\n")
        self.check(missing="compatibility")
        other.write_text("Events are published after each batch.\n")
        self.check(missing="compatibility")
        for empty in ("Compatibility: TBD", "## Contract\n", "Compatibility: [NEEDS CLARIFICATION: callers]"):
            with self.subTest(contract=empty):
                other.write_text(empty)
                self.check(missing="contract")
                self.assertIn("compatibility", self.evidence()["missing"])
                self.git("add", "specs")
                result = self.ci(draft=True)
                self.assertFalse(result["ok"])
                self.assertIn("missing evidence: compatibility", " ".join(result["messages"]))
        other.unlink()
        contract.unlink()
        contract.symlink_to(self.feature / "plan.md")
        self.check(missing="contract")

    def test_pre_scope_recovery_excerpt_must_be_substantive_and_present(self):
        docs = {"spec": "", "plan": "Recovery:\n", "tasks": "", "ledger": "", "research": "",
                "data model": "", "quickstart": ""}
        decision = {"due": {"plan": ["recovery"]}}
        empty_excerpt = {"excerpts": {"recovery": "Recovery:"}}
        valid_excerpt = {"excerpts": {"recovery": "Recovery: Restore the previous backup."}}

        self.assertFalse(gates._design_evidence(docs, decision, empty_excerpt)["recovery"])
        self.assertFalse(gates._design_evidence(docs, decision, valid_excerpt)["recovery"])
        docs["plan"] = "Recovery: Restore the previous backup.\n"
        self.assertTrue(gates._design_evidence(docs, decision, valid_excerpt)["recovery"])

    def test_recovery_placeholder_cannot_become_evidence_by_stripping_brackets(self):
        self.plan(self.classify(self.scope("privacy", repair=False)))
        self.gates("set", "clarify=passed", "plan=done")
        plan = self.feature / "plan.md"
        with plan.open("a") as stream:
            stream.write("Recovery: **[NEEDS CLARIFICATION: choose rollback or restore]**\n")
        self.assertIn("recovery", self.evidence()["missing"])
        plan.write_text(plan.read_text().replace("[NEEDS CLARIFICATION: choose rollback or restore]",
                                                 "Restore the previous backup"))
        self.assertNotIn("recovery", self.evidence()["missing"])

    def test_repair_requires_a_complete_test_id_by_the_tasks_gate(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        for test_id in ("", "test_count.py", "test_count.py::", "test_count.py::.test_once",
                        "../test_count.py::test_once", "specs/test_count.py::test_once",
                        "test_count.py::one or test_count.py::two"):
            with self.subTest(test_id=test_id):
                tasks.write_text(f"- [ ] T001 Reproduce FR-001 in `{test_id}`; expected failure: counts two; fix task T002.\n"
                                 "- [ ] T002 Fix FR-001; rerun test_count.py::test_once.\n")
                self.check("--through", "tasks", missing="reproducer and linked fix")
        tasks.write_text("- [ ] T001 Reproduce FR-001 before fix task T002 in tests/test_count.py::Counter::once[a-b]"
                         "; expected failure: counts a duplicate twice.\n"
                         "- [ ] T002 Fix FR-001; rerun tests/test_count.py::Counter::once[a-b].\n")
        self.check("--through", "tasks")

    def test_repair_task_names_its_expected_failure_and_a_later_fix_task(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        later = "- [ ] T002 Fix FR-001; rerun test.py::case.\n- [ ] T003 Update the guide.\n"
        for first in ("Reproduce FR-001 in test.py::case; T002",
                      "Reproduce FR-001 in test.py::case before T002; expected failure: counts two.",
                      "Reproduce FR-001 in test.py::case before fix task T002.",
                      "Reproduce FR-001 in test.py::case; expected failure; fix task T002.",
                      "Reproduce FR-001 in test.py::case; expected failure: n/a; fix task T002.",
                      "Reproduce FR-001 in test.py::case; expected failure: counts two; fix task T009.",
                      "Reproduce FR-001 in test.py::case; expected failure: counts two; fix task T001.",
                      "Reproduce FR-001 in test.py::case; expected failure: counts two; fix T002, fix T003."):
            with self.subTest(first=first):
                tasks.write_text(f"- [ ] T001 {first}\n" + later)
                self.check("--through", "tasks", missing="reproducer and linked fix")
        for first in ("Reproduce FR-001 in test.py::case; expected failure: counts two; fix task T002.",
                      "Reproduce FR-001 in test.py::case, expects one but counts two, before fix T002."):
            with self.subTest(first=first):
                tasks.write_text(f"- [ ] T001 {first}\n" + later)
                self.check("--through", "tasks")

    def test_linked_fix_task_plans_the_fix_and_reruns_the_same_test(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        first = "- [ ] T001 Reproduce FR-001 in test.py::case; expected failure: counts two; fix task T003.\n"
        for fix in ("- [ ] T003 Update the guide.\n",
                    "- [ ] T003 Update the guide for FR-001.\n",
                    "- [ ] T003 Fix FR-001.\n",
                    "- [ ] T003 Fix FR-001; rerun test.py.\n",
                    "- [ ] T003 Fix FR-001; rerun test.py::other.\n",
                    "- [ ] T003 Fix FR-001; rerun test.py::case.sub.\n",
                    "- [ ] T003 Fix FR-0011; rerun test.py::case.\n",
                    "- [ ] T003 Fix the count; rerun test.py::case.\n",
                    "- [ ] T003 Update the guide.\n- [ ] T004 Fix FR-001; rerun test.py::case.\n",
                    "- [ ] T003 Update the guide.\n\nFix FR-001; rerun test.py::case.\n",
                    "- [ ] T003 Update the guide for FR-001; rerun test.py::case.\n",
                    "- [ ] T003 Update the guide for FR-001; see fix task T001; rerun test.py::case.\n",
                    "- [ ] T003 Fix FR-001; run test.py::case.\n",
                    "- [ ] T003 Fix FR-001 after test.py::case; rerun the suite.\n"):
            with self.subTest(fix=fix):
                tasks.write_text(first + "- [ ] T002 Add the batch fixture.\n" + fix)
                self.check("--through", "tasks", missing="reproducer and linked fix")
        for fix in ("- [ ] T003 Fix FR-001; rerun test.py::case.\n",
                    "- [ ] T003 Restore FR-001: count IDs once per batch; re-run `test.py::case`.\n",
                    "- [ ] T003 Fix FR-001: deduplicate IDs per batch.\n  Check: rerun `test.py::case`; expect one.\n"):
            with self.subTest(fix=fix):
                tasks.write_text(first + "- [ ] T002 Add the batch fixture.\n" + fix)
                self.check("--through", "tasks")

    def test_scoped_nonrepair_proof_is_bound_to_current_pass_and_code(self):
        self.plan(self.classify(self.scope("privacy", repair=False)))
        with (self.feature / "plan.md").open("a") as plan:
            plan.write("Impact: Private counts.\nRollout: Pilot.\nSuccess and failure checks: Check rejects.\n"
                       "Recovery: Restore backup.\n")
        for name in ("research", "data-model", "quickstart"):
            (self.feature / f"{name}.md").write_text("Keep batch counts private.")
        (self.feature / "tasks.md").write_text("- [X] T001 Count privately.\n")
        self.gates("set", *PASSED[:-3], "implement=done", "converge=in-progress")
        self.commit("Approve scoped design")
        self.check()
        self.check("--through", "completion", missing="current scope")
        proof = proof_entry(self.feature, "Verified the private count implementation.")
        self.gates("log", proof)
        self.check("--through", "completion")
        self.gates("set", "converge=converged", "converge_passes=1")
        head = self.commit("Converge")
        self.check_group(head)
        code = self.root / "count.py"
        code.write_text("count = 2\n")
        self.git("add", "count.py")
        fixed = self.commit("Fix after convergence")
        self.check("--require", "merge")
        for draft in (False, True):
            self.assertTrue(self.ci(draft=draft)["ok"])
        self.check_group(fixed)
        for name in ("spec", "plan", "tasks"):
            with self.subTest(changed=name):
                path = self.feature / f"{name}.md"
                text = path.read_text()
                path.write_text(text + "\nCount twice.\n")
                self.check("--require", "merge", missing="current scope")
                path.write_text(text)
        self.git("reset", "-q", "--soft", self.git("rev-list", "--max-parents=0", "HEAD"))
        self.commit("Replace the tested commit")
        self.check("--require", "merge", missing="current scope")
        self.git("reset", "-q", "--soft", fixed)
        self.check("--require", "merge")
        self.gates("set", "converge=in-progress")
        self.check()
        # The earlier pass's request names older code and pass 1, so it can't prove pass 2.
        with self.assertRaises(SystemExit):
            run("log", "--feature-dir", str(self.feature), proof)
        self.gates("log", proof_entry(self.feature, "Verified the changed count implementation."))
        self.check("--through", "completion")
        self.gates("set", "converge=converged", "converge_passes=2")
        self.check("--require", "merge")
        self.gates("set", "converge_passes=3")
        self.check(missing="current scope")

    def test_final_proof_requires_the_eligible_full_pass_result(self):
        self.plan(self.classify(self.scope("privacy", repair=False),
                                "- **FR-001**: Count privately.\n- **SC-001**: No shared counts.\n"))
        with (self.feature / "plan.md").open("a") as plan:
            plan.write("Impact: Private counts.\nRollout: Pilot.\nSuccess and failure checks: Check rejects.\n"
                       "Recovery: Restore backup.\n")
        for name in ("research", "data-model", "quickstart"):
            (self.feature / f"{name}.md").write_text("Keep batch counts private.")
        (self.feature / "tasks.md").write_text("- [X] T001 Count privately.\n")
        self.gates("set", *PASSED[:-3], "implement=done", "converge=in-progress")
        self.commit("Approve scoped design")
        older = assess_request(self.feature)
        (self.root / "count.py").write_text("count = 1\n")
        self.git("add", "count.py")
        self.commit("Implement the private count")
        valid = assess_request(self.feature)
        self.assertNotEqual(older["selection"]["snapshot"]["head"], valid["selection"]["snapshot"]["head"])

        def variant(change):
            request = json.loads(json.dumps(valid))
            change(request, request["selection"]["snapshot"])
            # Keep every copy of the tested snapshot alike, so only the binding can tell.
            snapshot = request["selection"]["snapshot"]
            request["current"] = request["results"]["unit tests"]["snapshot"] = snapshot
            return request

        def keys(category, values):
            def change(request, _):
                selection = request["selection"]
                for key in selection["sources"][category]:
                    del selection["inventory"][key]
                selection["sources"][category] = values
                selection["inventory"].update(
                    {key: {"inputs": ["spec.md"], "dependents": [], "checks": []} for key in values})
                request["checked"] = list(selection["inventory"])
            return change

        def setter(**fields):
            return lambda request, snapshot: snapshot.update(fields)

        result = valid["results"]["unit tests"]
        rejected = {
            "missing request": None,
            "copied assess output": {"type": "full", "reason": "final comparison", "checked": ["FR-001"],
                                     "omitted": [], "missing": [], "checks": {"unit tests": "success"},
                                     "failed": [], "repairs": {"action": "none"}, "next": "eligible",
                                     "eligible": True},
            "failed check": {**valid, "results": {"unit tests": {**result, "outcome": "failure"}}},
            "unavailable check": {**valid, "results": {"unit tests": {**result, "outcome": "unavailable"}}},
            "no check result": {**valid, "results": {}},
            "stale check result": {**valid, "results": {"unit tests": {**result, "ordinal": 1, "snapshot":
                                                                         older["selection"]["snapshot"]}}},
            "omitted coverage": {**valid, "checked": valid["checked"][1:]},
            "open task": {**valid, "open_tasks": ["T001"]},
            "remeasured change": {**valid, "current": older["selection"]["snapshot"]},
            "next ordinal": {**valid, "ordinal": 2, "results": {"unit tests": {**result, "ordinal": 2}}},
            "another feature": variant(setter(feature="003-count-twice")),
            "another approval": variant(setter(approval=valid["selection"]["snapshot"]["head"])),
            "another spec": variant(lambda _, snapshot: snapshot["inputs"].update(spec="0" * 64)),
            "another constitution": variant(lambda _, snapshot: snapshot["inputs"].update(constitution="0" * 64)),
            "another tree": variant(setter(tree=older["selection"]["snapshot"]["tree"])),
            "unknown head": variant(setter(head="0" * 40)),
            "superseded code": variant(setter(head=older["selection"]["snapshot"]["head"],
                                              tree=older["selection"]["snapshot"]["tree"])),
            "unknown base": variant(setter(base="0" * 40)),
            "task not compared": variant(keys("tasks", ["T002"])),
            "requirement not compared": variant(keys("requirements", ["FR-002"])),
            "success criterion not compared": variant(keys("success", [])),
        }
        history = (self.feature / "gates.md").read_text()
        for name, request in rejected.items():
            with self.subTest(name=name):
                entry = json.loads(proof_entry(self.feature, "Checked the private count.", valid).split(" ", 1)[1])
                if request is None:
                    del entry["request"]
                else:
                    entry["request"] = request
                with self.assertRaises(SystemExit):
                    run("log", "--feature-dir", str(self.feature), "final-reassessment " + json.dumps(entry))
                # A hand-written entry on the same snapshot is no proof either.
                self.gates("log", proof_entry(self.feature, "Checked the private count.", valid))
                ledger = (self.feature / "gates.md").read_text()
                logged = ledger.rsplit("final-reassessment ", 1)[1].rstrip("\n")
                record = json.loads(logged)
                if request is None:
                    del record["request"]
                else:
                    record["request"] = request
                (self.feature / "gates.md").write_text(
                    ledger.replace(logged, json.dumps(record, separators=(",", ":"))))
                self.check("--through", "completion", missing="current scope")
                self.gates("set", "converge=converged", "converge_passes=1")
                self.check("--require", "merge", missing="current scope")
                (self.feature / "gates.md").write_text(history)
        self.gates("log", proof_entry(self.feature, "Checked the private count.", valid))
        self.check("--through", "completion")
        self.gates("set", "converge=converged", "converge_passes=1")
        self.check("--require", "merge")

    def test_repair_requires_the_first_test_then_matching_observations(self):
        decision = self.classify(self.scope("internalOnly"))
        self.plan(decision)
        tasks = self.feature / "tasks.md"
        test_id = "test_count.py::Counter.test_once"
        first = f"- [ ] T001 Reproduce FR-001 in `{test_id}`; expected failure: counts twice; fix T002.\n"
        fix = "- [ ] T002 Restore FR-001 count once; rerun test_count.py::Counter.test_once.\n"
        self.gates("set", "clarify=passed", "plan=done", "tasks=done")
        for invalid in (fix + first, first.replace("T002", "T0021") + fix, first.replace("FR-001", "FR-0011") + fix):
            tasks.write_text(invalid)
            self.check(missing="reproducer and linked fix")
        tasks.write_text(first + fix)
        self.check()
        tasks.write_text(first.replace("[ ]", "[X]") + fix)
        self.check(missing="failed reproduction")
        test = self.root / "test_count.py"
        test.write_text("class Counter:\n    def test_once(self): assert count(['a', 'a']) == 1\n")
        self.git("add", test.name)
        red = {"requirement": self.source["reference"], "test": test_id,
               "revision": self.commit("Regression test"), "expected": "Count one ID once",
               "actual": "Counted twice", "result": "fail"}
        self.gates("log", "reproduction " + json.dumps(red))
        self.check()
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        self.gates("set", *PASSED)
        self.check(missing="passing regression")
        (self.root / "count.py").write_text("def count(batch): return len(set(batch))\n")
        self.git("add", "count.py")
        green = red | {"revision": self.commit("Restore count"), "actual": red["expected"], "result": "pass"}
        self.gates("log", "regression " + json.dumps(green))
        self.gates("set", "converge=in-progress")
        self.gates("log", proof_entry(self.feature, "Checked both repair results."))
        self.gates("set", "converge=converged", "converge_passes=1")
        self.check("--require", "merge")
        ledger = self.feature / "gates.md"
        saved = ledger.read_text()
        for observations in ((red,), (green,), (red, green)):
            with self.subTest(truncated=[obs["result"] for obs in observations]):
                changed = saved
                for obs in observations:
                    truncated = obs | {"test": "test_count.py::Counter"}
                    changed = changed.replace(json.dumps(obs), json.dumps(truncated))
                ledger.write_text(changed)
                missing = "failed reproduction" if red in observations else "passing regression"
                self.check("--require", "merge", missing=missing)
        for key in green:
            with self.subTest(key=key):
                ledger.write_text(saved.replace(json.dumps(green), json.dumps(green | {key: "mismatch"})))
                self.check(missing="passing regression")
        lines = saved.splitlines(keepends=True)
        ledger.write_text("".join(lines[:-3] + lines[-3:-1][::-1] + lines[-1:]))
        self.check(missing="passing regression")
        ledger.write_text(saved)
        (self.root / "count.py").write_text("def count(batch): return len({*batch})\n")
        self.git("add", "count.py")
        fixed = green | {"revision": self.commit("Review fix")}
        self.check("--require", "merge")
        self.gates("log", "regression " + json.dumps(fixed))
        self.check("--require", "merge")
        ledger.write_text(saved)
        self.gates("set", "converge=in-progress")
        self.check(missing="passing regression")
        self.gates("log", "regression " + json.dumps(fixed))
        self.check()
        test.write_text("def test_once(): pass\n")
        self.check(missing="failed reproduction")
        test.write_text("class Counter:\n    def test_once(self): assert count(['a', 'a']) == 1\n")
        (self.root / "count.py").write_text("def count(batch): return len(batch)\n")
        self.check(missing="passing regression")

    def test_approved_scope_change_blocks_resume_and_completion_until_reset(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001. Count. Rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve internal repair")
        self.check("--through", "tasks")
        tasks.write_text(tasks.read_text().replace("Count.", "Replace storage."))
        self.check(missing="analyze=pending")
        tasks.write_text(tasks.read_text().replace("Replace storage.", "Count."))
        self.plan(self.classify(self.scope("data", "irreversible")))
        for stage in ("tasks", "completion"):
            self.check("--through", stage, missing="clarify=pending")
            decision = self.evidence()
            self.assertEqual(decision["track"], "high-risk")
            for item in ("data model", "rollout", "recovery"):
                self.assertIn(item, decision["missing"])
        self.gates("set", "approval=pending")
        self.check(missing="clarify=pending")
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending", "approved_by=")
        self.check()
        self.check("--through", "plan", missing="recovery")

    def test_repeated_checks_and_follow_up_with_concurrent_impacts(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve internal repair")
        ledger = self.feature / "gates.md"
        original = ledger.read_bytes()
        tasks.write_text(tasks.read_text() + "\n## Phase 2: Convergence\n- [ ] T003 Check empty batches.\n")
        for _ in range(2):
            self.check("--through", "tasks")
            self.assertEqual(self.evidence()["track"], "lightweight")
        self.assertEqual(ledger.read_bytes(), original)

        self.classify(self.scope("data", "interface", "irreversible"))
        for stage in ("tasks", "completion"):
            self.check("--through", stage, missing="clarify=pending")
            decision = self.evidence()
            self.assertEqual(decision["track"], "high-risk")
            self.assertTrue({"contract", "compatibility", "data model", "integrity", "rollout", "recovery"}
                            .issubset(decision["missing"]))

    def test_approval_evidence_is_checked_against_the_original_decision(self):
        self.plan(self.classify(self.scope("internalOnly")))
        (self.feature / "tasks.md").write_text(
            "- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        plan = self.feature / "plan.md"
        valid = plan.read_text()
        for key, value in (("track", "standard"), ("reason", "No impact"), ("required", [])):
            with self.subTest(key=key):
                prefix, raw = valid.split("Evidence: ")
                plan.write_text(prefix + "Evidence: " + json.dumps(json.loads(raw) | {key: value}))
                self.commit("Record inconsistent approval")
                plan.write_text(valid)
                self.check(missing="approval history")
                self.git("reset", "--soft", "HEAD^")

    def test_invalid_plan_can_recover_only_after_full_reset_with_original_impacts(self):
        self.check_plan_recovery("Evidence: {malformed\n")

    def test_missing_historical_plan_preserves_impacts_until_verified_recovery(self):
        self.check_plan_recovery(None)

    def test_stricter_declared_obligations_survive_conflicting_scope_and_reapproval(self):
        decision = self.classify(self.scope(repair=False))
        self.plan(decision | {"track": "high-risk", "required": [*decision["required"], "contract",
                                                                  "compatibility", "rollout", "recovery"]})
        (self.feature / "tasks.md").write_text("- [ ] T001 Return optional counts.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve a plan stricter than its scope")
        self.plan(decision)
        self.reset_from("clarify")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        self.assertTrue({"contract", "compatibility", "rollout", "recovery"} <= set(floor["required"]))
        self.gates("set", *PASSED[:-3])
        self.commit("Reapprove without preserving declared obligations")
        self.check(missing="clarify=pending")
        self.assertIn("recovery", self.evidence()["missing"])

    def check_plan_recovery(self, plan_text):
        self.classify(self.scope("interface", "privacy", repair=False))
        if plan_text is not None:
            (self.feature / "plan.md").write_text(plan_text)
        (self.feature / "tasks.md").write_text("- [ ] T001 Return optional counts.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve with malformed metadata")
        self.check(missing="clarify=pending")
        self.assertIn("invalid Evidence:", " ".join(self.evidence()["problems"]))
        self.reset_from("tasks")
        self.check(missing="clarify=pending")
        self.classify(self.scope(repair=False))
        self.reset_from("clarify")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        self.assertIn("compatibility", floor["required"])
        self.assertIn("recovery", floor["required"])
        self.assertNotIn("failed reproduction", floor["required"])
        self.plan(floor)
        with (self.feature / "plan.md").open("a") as plan:
            plan.write("Impact: Private data.\nRollout: Pilot first.\n"
                       "Success and failure checks: Check error rates.\nRecovery: Restore backup.\n")
        for name in ("research", "quickstart", "data-model"):
            (self.feature / f"{name}.md").write_text("Keep counts private to each batch.")
        contracts = self.feature / "contracts"
        contracts.mkdir()
        (contracts / "counts.md").write_text("Compatibility: Existing callers ignore optional counts.\n")
        self.gates("log", "Corrected plan with earlier interface and privacy obligations")
        self.commit("Keep tasks pending for the corrected plan")
        self.check("--through", "tasks")
        self.gates("set", *PASSED[:-3])
        head = self.commit("Fresh valid approval")
        self.check()
        self.assertEqual(self.evidence()["required"], floor["required"])
        self.check_group(head, draft=True)
        (contracts / "counts.md").unlink()
        self.check(missing="contract")

    def test_grants_keep_their_own_citation_while_current_scope_needs_todays(self):
        self.plan(self.classify(self.scope("internalOnly")))
        (self.feature / "tasks.md").write_text(
            "- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve repair")
        spec = self.root / "specs/001-count/spec.md"
        spec.write_text(spec.read_text() + "\n## Notes\nClarified wording.\n")
        self.source["revision"] = self.commit("Edit cited spec")
        self.check("--through", "tasks", missing="scope")
        self.assertNotIn("Unverified approval history; reopen clarify=pending and downstream gates",
                         self.evidence()["problems"])
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        self.plan(self.classify(self.scope("internalOnly")))
        self.commit("Reopen for the updated citation")
        self.gates("set", *PASSED[:-3])
        self.commit("Reapprove with the updated citation")
        self.check("--through", "tasks")
        self.assertEqual(self.evidence()["track"], "lightweight")

    def test_floor_survives_reset_reapproval_and_queue_squash(self):
        self.plan(self.classify(self.scope("interface", "privacy", repair=False)))
        (self.feature / "tasks.md").write_text("- [ ] T001 Publish results.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve private interface")
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        self.classify(self.scope("interaction", repair=False))
        self.commit("Reopen for keyboard navigation")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        for item in ("contract", "compatibility", "visual decision", "accessible use", "rollout", "recovery"):
            self.assertIn(item, floor["required"])
            self.assertNotIn(item, floor["omitted"])
        self.assertIn("privacy", floor["reason"])
        self.plan(floor)
        self.gates("log", "Updated plan; tasks and later gates remain pending")
        self.commit("Record the revised plan before reapproval")
        self.gates("set", *PASSED[:-3])
        head = self.commit("Reapprove retaining prior obligations")
        self.assertNotIn("reopen", self.evidence())
        self.assertNotIn("plan", self.evidence()["missing"])
        self.git("checkout", "-q", "--orphan", "queue")
        self.commit("Queue squash")
        with patch.dict(os.environ, APPROVAL_HISTORY=head):
            self.assertEqual(self.evidence()["required"], floor["required"])
            self.assertIn("contract", self.evidence()["missing"])
            self.assertNotIn("plan", self.evidence()["missing"])
            self.spec.write_text("# Scope deleted\n")
            self.check(missing="scope")
        with patch.dict(os.environ, APPROVAL_HISTORY="f" * 40):
            self.check(missing="approval history")

    def test_reset_before_first_reassessment_keeps_every_plausible_obligation(self):
        installed = self.root / ".specify/extensions/agentic/scripts/python/gates.py"
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.write_text("# Before scope enforcement\n")
        self.git("add", ".specify")
        self.spec.write_text("Count one ID once.\n")
        (self.feature / "plan.md").write_text("Use Python to count each distinct ID.\n")
        (self.feature / "tasks.md").write_text("- [ ] T001 Count once.\n")
        self.gates("set", *PASSED[:-3])
        grant = self.commit("Approve before scope enforcement")
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        self.classify(self.scope(repair=False))
        self.commit("Reset without scope facts")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        for item in ("contract", "compatibility", "rollout", "recovery", "failed reproduction",
                     "passing regression", "visual decision", "transition"):
            self.assertIn(item, floor["required"])
        self.assertIn("Unverified historical scope", " ".join(floor["problems"]))
        self.gates("set", "clarify=passed")
        head = self.commit("Attempt advancement before historical verification")
        self.check_group(head, draft=True, missing="Unverified historical scope")
        self.gates("set", "clarify=pending")
        record = {"approval": grant, "changes": "Verified original count design against the current change",
                  "scope": self.scope("interface", repair=False)}
        self.gates("log", "reassessment " + json.dumps(record))
        self.commit("Record verified historical scope before fresh approval")
        decision = self.evidence()
        self.assertEqual(decision["track"], "standard")
        self.assertIn("contract", decision["required"])
        self.assertNotIn("recovery", decision["required"])

    def test_prior_approval_needs_verifiable_unchanged_design_and_reassessment(self):
        scope = self.scope("internalOnly", repair=False)
        installed = self.root / ".specify/extensions/agentic/scripts/python/gates.py"
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.write_text('"""Gate helper before scope enforcement."""\n')
        self.git("add", ".specify")
        self.spec.write_text("# Count\nCount a batch once.\n")
        self.plan({"track": "standard", "reason": "Full plan", "required": []})
        for name in ("quickstart", "research", "data-model"):
            (self.feature / f"{name}.md").write_text("Count each distinct ID once.")
        (self.feature / "tasks.md").write_text("- [ ] T001 Count distinct IDs and test.\n")
        self.commit("Initial design")
        self.gates("set", *PASSED[:-3])
        revision = self.commit("Approve design")
        self.check(missing="scope")
        record = {"approval": revision, "changes": "Checked issue and count implementation", "scope": scope}
        self.gates("log", "reassessment " + json.dumps(record))
        self.check()
        self.assertEqual(self.evidence()["track"], "standard")
        head = self.commit("Record full evidence reassessment")
        self.check_group(head, draft=True)
        with patch.dict(os.environ, APPROVAL_HISTORY=head):
            ahead = self.root / "specs/003-ahead/spec.md"
            ahead.parent.mkdir()
            ahead.write_text("Another queue entry.\n")
            self.git("add", "specs")
            self.check()
            ahead.unlink()
            self.git("add", "specs")
        self.gates("set", "approved_by=different")
        self.check(missing="scope")
        self.gates("set", "approved_by=octocat")
        (self.root / "new.py").write_text("print('unreviewed')\n")
        self.check(missing="scope")
        (self.root / "new.py").unlink()
        (self.feature / "research.md").unlink()
        self.check(missing="research")
        self.spec.write_text("# Changed\n")
        self.check(missing="scope")
        self.spec.write_text("# Count\nCount a batch once.\n")
        self.gates("log", "reassessment " + json.dumps(record | {"approval": "f" * 40}))
        self.check(missing="scope")
        self.classify(scope)
        self.commit("Add scope")
        self.spec.write_text("# Count\nCount a batch once.\n")
        self.commit("Remove scope")
        self.gates("log", "reassessment " + json.dumps(record))
        self.check(missing="scope")

    def test_historical_reassessment_cannot_drop_an_interface_at_the_same_track(self):
        installed = self.root / ".specify/extensions/agentic/scripts/python/gates.py"
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.write_text("# Gate helper before scope enforcement\n")
        self.git("add", ".specify")
        self.spec.write_text("Return an optional count field.\n")
        (self.feature / "plan.md").write_text("Rationale: Optional for compatibility.\nChecks: Run tests.\n")
        (self.feature / "tasks.md").write_text("- [ ] T001 Add count field.\n")
        self.gates("set", *PASSED[:-3])
        revision = self.commit("Approve format addition")
        record = {"approval": revision, "changes": "Reviewed format", "scope": self.scope("interface", repair=False)}
        self.gates("log", "reassessment " + json.dumps(record))
        head = self.commit("Verify interface obligation")
        self.check(missing="contract")
        record["scope"] = self.scope("data", repair=False)
        self.gates("log", "reassessment " + json.dumps(record))
        for history in ("HEAD", head):
            with patch.dict(os.environ, APPROVAL_HISTORY=history):
                decision = self.evidence()
                self.assertIn("contract", decision["missing"])
                self.assertIn("transition", decision["missing"])
                self.check(missing="clarify=pending")

    def test_new_approval_without_scope_cannot_claim_a_pre_scope_design(self):
        self.spec.write_text("# Count\nCount a batch once.\n")
        (self.feature / "plan.md").write_text("Use Python in CI.")
        installed = self.root / ".specify/extensions/agentic/scripts/python/gates.py"
        installed.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(gates.__file__, installed)
        self.git("add", ".specify")
        self.commit("Scope enforcement already in place")
        self.gates("set", *PASSED[:-3])
        revision = self.commit("Approval without scope")
        record = {"approval": revision, "changes": "Count implementation", "scope": self.scope(repair=False)}
        self.gates("log", "reassessment " + json.dumps(record))
        self.check(missing="scope")

    def approve_reset_fixture(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("Keep all validators enabled.\n- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n"
                         "- [ ] T002 Fix count for FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve repair and list-wide constraint")
        return tasks

    def reset_from(self, first):
        fields = ["clarify", "plan", "tasks", "analyze", "approval"]
        self.gates("set", *(f"{key}=pending" for key in fields[fields.index(first):]), "approved_by=")
        self.commit(f"Reopen {first} onward")

    def test_constraint_removal_requires_tasks_reset_through_reapproval(self):
        tasks = self.approve_reset_fixture()
        tasks.write_text(tasks.read_text().split("\n", 1)[1])
        self.check(missing="tasks=pending")
        for gate in ("approval", "analyze", "tasks"):
            self.reset_from(gate)
            self.gates("set", *PASSED[:-3])
            self.commit("Approve the remaining task blocks")
            self.check(missing=None if gate == "tasks" else "tasks=pending")

    def test_strongest_reset_survives_successive_edits_in_either_order(self):
        tasks = self.approve_reset_fixture()
        for order in ((tasks, self.spec), (self.spec, tasks)):
            for path in order:
                path.write_text(path.read_text().replace("Fix count", "Fix count carefully")
                                if path == tasks else path.read_text() + "Changed intent.\n")
                self.reset_from("approval")
                self.gates("set", *PASSED[:-3])
                self.commit("Insufficient reapproval")
                if path == self.spec:
                    self.check(missing="clarify=pending")
            self.reset_from("analyze")
            self.gates("set", *PASSED[:-3])
            self.commit("Weaker reset must not supersede the stronger one")
            self.check(missing="clarify=pending")
            self.reset_from("clarify")
            self.gates("set", *PASSED[:-3])
            self.commit("Approve after complete reset")
            self.check()

    def test_reset_cannot_cover_a_spec_edit_after_clarification_closed(self):
        self.approve_reset_fixture()
        self.spec.write_text(self.spec.read_text() + "First version.\n")
        self.reset_from("clarify")
        self.gates("set", "clarify=passed", "plan=done", "tasks=done", "analyze=passed")
        self.commit("Close gates on first version")
        self.spec.write_text(self.spec.read_text() + "Second version.\n")
        self.check(missing="clarify=pending")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve different version")
        self.check(missing="clarify=pending")

    def test_reset_before_edit_cannot_authorize_new_design_in_grant_commit(self):
        self.approve_reset_fixture()
        self.reset_from("clarify")
        self.spec.write_text(self.spec.read_text() + "New intent introduced at approval.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve without a reset on the edited version")
        self.check(missing="clarify=pending")

    def test_whitespace_only_spec_and_plan_drift_matches_ci(self):
        self.approve_reset_fixture()
        for path in (self.spec, self.feature / "plan.md"):
            path.write_text(path.read_text().rstrip() + "   \n\n")
        self.check()

    def test_later_complete_reset_recovers_from_a_stale_reapproval(self):
        self.plan(self.classify(self.scope("internalOnly")))
        (self.feature / "tasks.md").write_text(
            "- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve repair")
        self.gates("set", "approval=pending", "approved_by=")
        self.commit("Partial reset")
        self.spec.write_text(self.spec.read_text() + "Count across batches too.\n")
        self.gates("set", "approval=approved", "approved_by=@octocat")
        self.commit("Reapprove a changed spec without the full reset")
        self.check(missing="Stale approval history")
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        self.commit("Complete reset")
        self.gates("set", *PASSED[:-3])
        self.commit("Fresh approval")
        self.check("--through", "tasks")
        self.assertEqual(self.evidence()["problems"], [])

    def test_repair_evidence_survives_reapproval_as_non_repair(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3])
        self.commit("Approve repair")
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        scope = self.scope("internalOnly", repair=False) | {"source": self.source}
        self.classify(scope)
        self.commit("Reopen as a non-repair")
        floor = self.evidence()
        self.assertIn("failed reproduction", floor["required"])
        self.plan(floor)
        for name in ("research", "data-model", "quickstart"):
            (self.feature / f"{name}.md").write_text("Count each distinct ID once.\n")
        self.gates("log", "Updated plan; tasks and later gates remain pending")
        self.commit("Record the revised plan before reapproval")
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]", 1))
        self.gates("set", *PASSED[:-3], "implement=in-progress")
        self.commit("Reapprove retaining repair evidence")
        (self.root / "test.py").write_text("def once(): assert count([1, 1]) == 1\n")
        self.git("add", "test.py")
        obs = {"requirement": self.source["reference"], "test": "test.py::once", "revision": "staged",
               "expected": "Count one ID once", "actual": "Counted twice", "result": "fail"}
        self.gates("log", "reproduction " + json.dumps(obs))
        self.commit("Red")
        self.check()
        (self.root / "count.py").write_text("def count(ids): return len(set(ids))\n")
        self.git("add", "count.py")
        obs.update(actual=obs["expected"], result="pass")
        self.gates("log", "regression " + json.dumps(obs))
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        self.commit("Green")
        self.check("--through", "implementation")

    def test_whole_reproducer_must_match_index_and_fresh_failure(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("- [X] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3], "implement=in-progress")
        test = self.root / "test.py"
        original = "def once(): assert count([1, 1]) == 1\n"
        extra = "def empty(): assert count([]) == 0\n"
        test.write_text(original)
        self.git("add", test.name)
        red = {"requirement": self.source["reference"], "test": "test.py::once",
               "revision": self.commit("Original failing case"), "expected": "Count one ID once",
               "actual": "Counted twice", "result": "fail"}
        self.gates("log", "reproduction " + json.dumps(red))
        self.commit("Record failure")
        test.write_text(original + extra)
        self.git("add", test.name)
        test.write_text(original)
        self.check(missing="failed reproduction")
        test.write_text(original + extra)
        red["revision"] = self.commit("Change only an independent case")
        self.check(missing="failed reproduction")
        self.assertFalse(self.ci(draft=True)["ok"])
        self.gates("log", "reproduction " + json.dumps(red))
        self.commit("Rerun the changed module against the original behavior")
        self.check()
        (self.root / "test_separate.py").write_text("def another(): pass\n")
        (self.root / "count.py").write_text("def count(ids): return len(set(ids))\n")
        self.git("add", "test_separate.py", "count.py")
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        green = red | {"actual": red["expected"], "result": "pass", "revision": self.commit("Fix in isolation")}
        self.gates("log", "regression " + json.dumps(green))
        self.check("--through", "implementation")
        self.gates("check", "--through", "implementation")

    def test_staged_revision_remains_verifiable_after_each_task_commit(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("- [X] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n- [ ] T002 Fix FR-001; rerun test.py::once.\n")
        self.gates("set", *PASSED[:-3], "implement=in-progress")
        self.commit("Approve repair before checking the reproduction")
        (self.root / "test.py").write_text("def once(): assert count([1, 1]) == 1\n")
        self.git("add", "test.py")
        obs = {"requirement": self.source["reference"], "test": "test.py::once", "revision": "staged",
               "expected": "Count one ID once", "actual": "Counted twice", "result": "fail"}
        self.gates("log", "reproduction " + json.dumps(obs))
        self.check()
        self.commit("Red")
        self.check()
        (self.root / "count.py").write_text("def count(ids): return len(set(ids))\n")
        self.git("add", "count.py")
        obs.update(actual=obs["expected"], result="pass")
        self.gates("log", "regression " + json.dumps(obs))
        self.check("--through", "implementation")
        tasks.write_text(tasks.read_text().replace("[ ]", "[X]"))
        self.commit("Green")
        self.check("--through", "implementation")
        (self.root / "count.py").write_text("def count(ids): return len(ids)\n")
        self.check("--through", "completion", missing="passing regression")
