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


CASES = json.loads((Path(__file__).parent / "fixtures/lightweight_sdd/cases.json").read_text(encoding="utf-8"))
REPAIR_TASKS = ("- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n"
                "- [ ] T002 Fix FR-001. Count. Rerun test.py::once.\n")


class InstalledSkillTest(unittest.TestCase):
    def test_scope_evidence_and_human_gate_order(self):
        for skill, start, end, rules in (
                ("agentic-start", "**Use the shared evidence decision.**", "4. **Ingest pending answers.**",
                 ("--format json", "evidence.required", "evidence.omitted", "Reassess scope on every resume",
                  "approved design in PR history", "including uncommitted work", "clarify=pending plan=pending",
                  "approval=pending approved_by= implement=pending converge=pending", "fresh human approval")),
                ("specify", "", "## Pre-Execution Checks",
                 ("sdd-scope", "gates.py init --feature-dir specs/<FEATURE_ID>", "gates.py status --format json",
                  "evidence.required", "evidence.omitted")),
                ("plan", "", "## Core plan procedure",
                 ("check --through clarify", "status --format json", "evidence.required", "evidence.omitted",
                  "lightweight", "do not create research", "do not delete authored work")),
                ("plan", "## Agentic SDD: ledger update", "",
                 ("check --through plan", "plan=done", "tasks=pending analyze=pending approval=pending approved_by=",
                  "implement=pending converge=pending")),
                ("clarify", "", "## Core clarify procedure",
                 ("evidence.required", "evidence.omitted", "check --through clarify", "set clarify=passed")),
                ("tasks", "", "## Core task generation procedure",
                 ("--through plan", "evidence.required", "evidence.omitted")),
                ("analyze", "", "## Core analyze procedure",
                 ("status --format json", "evidence.required", "evidence.omitted", 'attributable `approve`',
                  "set approval=approved approved_by=<login>")),
                ("implement", "", "## Core implement procedure",
                 ("analyze=passed", "approval=approved", "check `gates.py converge-limit`", "Reassess scope",
                  "including uncommitted changes", "status --format json", "check --through tasks",
                  "evidence.required", "evidence.omitted", "set implement=in-progress", "reassess scope",
                  "check --through implementation", "set implement=done")),
                ("converge", "", "## Core converge procedure",
                 ("Reassess scope", "including uncommitted changes", "status --format json", "evidence.required",
                  "evidence.omitted", "approval=approved", "Converge once:", "converge=converged",
                  "check --through completion", "report `Converged` and stop", "set converge=in-progress",
                  "Only `next=eligible`", "Reassess scope against the final diff", "check --through completion",
                  "set converge=converged", "4. **Apply repairs.**", "Before handoff, reassess",
                  "check --through tasks", "set implement=in-progress", "without a new human decision, stop")),
        ):
            with self.subTest(skill=skill, section=start or end):
                text = (ROOT / f".github/skills/speckit-{skill}/SKILL.md").read_text(encoding="utf-8")
                if start:
                    _, text = text.split(start, 1)
                if end:
                    text, _ = text.split(end, 1)
                text = " ".join(text.split())
                offset = 0
                for rule in rules:
                    index = text.find(rule, offset)
                    self.assertNotEqual(index, -1, f"Missing or out of order: {rule}")
                    offset = index + len(rule)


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
            members = sdd_gates.queue_members(entries, earlier, group, "main", 2, head)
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
                sdd_gates.queue_members(entries, earlier, group, "main", 2, head)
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


class ScopeHistory(FeatureHistory):
    def setUp(self):
        super().setUp()
        self.approve_requirement(CASES["repair"])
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
                expected = CASES[name]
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

    def test_a_manual_or_contract_never_allows_the_lightweight_track(self):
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
                self.source["reference"] = f"{path.name}#missing"
                self.assertIn(f"Unverified requirement source: {path.name}#missing",
                              self.classify(self.scope("internalOnly"))["problems"])

    def test_only_an_exact_requirement_of_an_approved_spec_proves_a_repair(self):
        listed = "# Counting\n\n- **FR-001**: Count each ID once.\n- **FR-002**: Preserve order.\n"
        block = "## FR-001\n{}\n\n## FR-002\nPreserve order.\n"
        approved = "approval: approved\napproved_by: fixture\n"
        for spec, ledger, anchor, proven in (
                (listed, approved, "FR-001", True), (listed, approved, "L3", True),
                *((listed, approved, anchor, False) for anchor in ("L3-L4", "L99", "FR-003", "counting")),
                (block.format("Count each ID once."), approved, "fr-001", True),
                # An empty block can't borrow the next requirement's text.
                (block.format("Decision:\nRationale:"), approved, "fr-001", False),
                (block.format("| Field | Meaning |\n| --- | --- |"), approved, "fr-001", False),
                (listed, 'approval: "approved"\napproved_by: "fixture"\n', "FR-001", True),
                (listed, "approval: 'approved'\napproved_by: 'fixture'\n", "FR-001", True),
                (listed, 'approval: "approved"\n' + approved, "FR-001", False),
                (listed, "approval: approved\napproved_by: TBD\n", "FR-001", False),
                (listed, approved + "approved_by:\n", "FR-001", False),
                (listed, "approval: pending\n", "FR-001", False)):
            with self.subTest(spec=spec, ledger=ledger, anchor=anchor):
                (self.root / "specs/001-count/spec.md").write_text(spec)
                (self.root / "specs/001-count/gates.md").write_text(f"---\n{ledger}---\n")
                self.git("add", "specs/001-count")
                self.git("commit", "-q", "--allow-empty", "-m", "Cited requirement")
                self.source.update(revision="commit:" + self.git("rev-parse", "HEAD"),
                                   reference=f"specs/001-count/spec.md#{anchor}")
                self.assertEqual(self.classify(self.scope("internalOnly"))["track"] == "lightweight", proven)

    def test_a_requirement_in_another_checkout_is_not_proof(self):
        foreign = Path(self.enterContext(tempfile.TemporaryDirectory())) / "clone"
        self.git("clone", "-q", self.root, foreign)
        revision = self.source["revision"]
        self.assertTrue(gates._source_verified(self.feature, self.source, revision))
        self.assertFalse(gates._source_verified(foreign / "specs/002-count-once", self.source, revision))

    def test_changes_to_the_cited_requirement_or_approval_stop_reuse(self):
        spec = self.root / "specs/001-count/spec.md"
        spec.write_text("## FR-001\nCount every occurrence.\n")
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")
        spec.write_text(CASES["repair"]["requirement"])
        (spec.parent / "gates.md").write_text("---\napproval: pending\n---\n")
        self.assertNotEqual(self.classify(self.scope("internalOnly"))["track"], "lightweight")

    def test_only_a_change_in_the_cited_part_invalidates_a_citation(self):
        """#427, #524: other pull requests change the rest of a cited document, also above the cited lines."""
        manual = ("# Guide\n\n## Voice\nStreams audio.\n```sh\n# Start it\nrun\n```\nOne stream.\n\n"
                  "### Limits\nTen minutes.\n\n## Text\nSends text.\n")
        spec = ("# Counting\n\n- **FR-001**: Count once.\n  Per batch.\n- **FR-002**: Keep order.\n\n"
                "### FR-003\nSort.\n\n#### Ties\nBy ID.\n\n## Notes\nNone.\n")
        for text, anchor, old, new, valid in (
                (manual, "voice", "Sends text.", "Sends words.", True),
                (manual, "voice", "# Guide\n", "# Guide\n\n## Setup\nInstall it.\n", True),
                (manual, "text", "Sends text.\n", "Sends text.\n\n## Video\nPlanned.\n", True),
                (manual, "text", "Sends text.\n", "Sends text.\n \t\n## Video\nPlanned.\n", True),
                (manual, "text", "Sends text.\n", "Sends text.  \n", False),
                (manual, "voice", "Streams audio.", "Streams video.", False),
                (manual, "voice", "One stream.", "Two streams.", False),  # `# Start it` is code, no heading.
                (manual, "voice", "Ten minutes.", "Two minutes.", False),
                (manual, "voice", "## Voice", "## Voice?", False),  # The same anchor.
                (manual, "voice", "## Text", "## Voice", False),
                (manual, "L4", "One stream.", "Two streams.", True),
                (manual, "L4", "# Guide\n", "# Guide\n\n", True),
                (manual, "L4", "Sends text.", "Streams audio.", True),  # Still at its old line.
                (manual, "L4", "# Guide\n", "# Guide\nStreams audio.\n", False),  # Moved, and there twice.
                (manual, "L4-L9", "# Guide\n", "# Guide\n\n", True),
                (manual, "L4-L9", "run\n", "run\nstop\n", False),
                (spec, "L3-L4", "# Counting\n", "# Counting\n\n", True),
                (spec, "L3-L4", "# Counting\n", "# Counting\n```\n", False),  # Code is no requirement.
                (manual, "L7", "run\n", "run\t\n", False),
                (spec, "FR-001", "Keep order.", "Sort by name.", True),
                (spec, "FR-001", "Per batch.", "Per day.", False),
                (spec, "FR-003", "None.", "Some.", True),
                (spec, "FR-003", "By ID.", "By name.", False)):
            with self.subTest(anchor=anchor, new=new):
                name, kind = ("specs/001-count/spec.md", "spec") if text is spec else ("guide.md", "manual")
                path = self.root / name
                path.write_text(text)
                self.git("add", name)
                self.git("commit", "-q", "--allow-empty", "-m", "Cited")
                source = {"kind": kind, "revision": self.git("rev-parse", "HEAD"), "reference": f"{name}#{anchor}",
                          "authority": "Approved"}
                self.assertTrue(gates._source_verified(self.feature, source))
                self.assertEqual(text.count(old), 1)
                path.write_text(text.replace(old, new))
                self.assertEqual(gates._source_verified(self.feature, source), valid)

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
        self.spec.rename(outside / "own.md")
        self.spec.symlink_to(outside / "own.md")
        self.assertTrue(gates.classify_scope(self.feature)["problems"])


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

    def reset_from(self, first):
        fields = ["clarify", "plan", "tasks", "analyze", "approval"]
        self.gates("set", *(f"{key}=pending" for key in fields[fields.index(first):]), "approved_by=")
        self.commit(f"Reopen {first} onward")

    def grant(self, message, *extra):
        self.gates("set", *PASSED[:-3], *extra)
        return self.commit(message)

    def private_count(self, extra=""):
        """An approved high-risk design whose only task is done, before its final proof."""
        self.plan(self.classify(self.scope("privacy", repair=False), extra))
        with (self.feature / "plan.md").open("a") as plan:
            plan.write("Impact: Private counts.\nRollout: Pilot.\nSuccess and failure checks: Check rejects.\n"
                       "Recovery: Restore backup.\n")
        for name in ("research", "data-model", "quickstart"):
            (self.feature / f"{name}.md").write_text("Keep batch counts private.")
        (self.feature / "tasks.md").write_text("- [X] T001 Count privately.\n")
        self.grant("Approve scoped design", "implement=done", "converge=in-progress")

    def before_scope_enforcement(self):
        installed = self.root / ".specify/extensions/agentic/scripts/python/gates.py"
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.write_text("# Before scope enforcement\n")
        self.git("add", ".specify")

    def test_local_and_pr_summaries_name_only_due_gaps(self):
        self.gates("set", "clarify=passed", "plan=done")
        for name, scope in (("repair", self.scope("internalOnly")), ("escalation", self.scope("data", "irreversible"))):
            with self.subTest(case=name):
                self.plan(self.classify(scope))
                gaps = CASES[name]["due"]["plan"][3:]
                _, local = run("status", "--feature-dir", str(self.feature))
                snapshot = json.loads(status_block.gate_status(self.feature, "--format", "json"))
                self.assertEqual(snapshot["evidence"]["missing"], gaps)
                summary = f"{CASES[name]['track']} — {snapshot['evidence']['reason']}; "
                summary += "missing: " + ", ".join(gaps) if gaps else "none due"
                self.assertIn(summary, local)
                block = status_block.render(local, self.feature, "https://h/o/r/blob/abc", snapshot=snapshot)
                self.assertIn(f"| **Evidence** | {summary} |", block.split("<details")[0])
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
        self.spec.write_text("# Count\nCount each ID once.\n")
        self.gates("set", "clarify=passed", "plan=done")
        _, output = run("check", "--feature-dir", str(self.feature))
        self.assertEqual([line.split(".")[0] for line in output.splitlines()[1:]],
                         ["  - missing evidence: scope", "  - spec"], "one cause, not every unknown impact")
        self.assertIn("exactly one valid `sdd-scope` block", output)
        self.assertEqual(self.evidence()["missing"], ["scope"])
        self.gates("set", "plan=pending")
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

    def test_repair_tasks_link_a_failing_test_to_a_later_fix_that_reruns_it(self):
        self.plan(self.classify(self.scope("internalOnly")))
        first = "Reproduce FR-001 in {}; expected failure: counts two; fix task T003."
        red, green = first.format("test.py::case"), "Fix FR-001; rerun test.py::case."
        parametrized = "tests/test_count.py::Counter::once[a-b]"
        rejected = (
            *((first.format(test_id), green) for test_id in (
                "", "test.py", "test.py::", "test.py::.case", "../test.py::case", "specs/test.py::case",
                "test.py::one or test.py::two")),
            ("Reproduce FR-001 in test.py::case; T003", green),
            ("Reproduce FR-001 in test.py::case before T003; expected failure: counts two.", green),
            ("Reproduce FR-001 in test.py::case before fix task T003.", green),
            (red.replace("counts two", "n/a"), green), (red.replace(": counts two", ""), green),
            (red.replace("T003", "T009"), green), (red.replace("T003", "T001"), green),
            (red.replace("fix task T003", "fix T002, fix T003"), green),
            *((red, fix) for fix in (
                "Update the guide.", "Update the guide for FR-001; rerun test.py::case.", "Fix FR-001.",
                "Fix FR-001; rerun test.py.", "Fix FR-001; rerun test.py::other.", "Fix FR-001; rerun test.py::case.sub.",
                "Fix FR-0011; rerun test.py::case.", "Fix the count; rerun test.py::case.", "Fix FR-001; run test.py::case.",
                "Update the guide.\n- [ ] T004 Fix FR-001; rerun test.py::case.",
                "Update the guide.\n\nFix FR-001; rerun test.py::case.",
                "Update the guide for FR-001; see fix task T001; rerun test.py::case.",
                "Fix FR-001 after test.py::case; rerun the suite.")))
        accepted = (
            (red, green), (first.format(parametrized), f"Fix FR-001; rerun {parametrized}."),
            ("Reproduce FR-001 in test.py::case, expects one but counts two, before fix T003.", green),
            (red, "Restore FR-001: count IDs once per batch; re-run `test.py::case`."),
            (red, "Fix FR-001: deduplicate IDs per batch.\n  Check: rerun `test.py::case`; expect one."))
        for cases, missing in ((rejected, "reproducer and linked fix"), (accepted, None)):
            for reproduce, fix in cases:
                with self.subTest(reproduce=reproduce, fix=fix):
                    (self.feature / "tasks.md").write_text(
                        f"- [ ] T001 {reproduce}\n- [ ] T002 Add the batch fixture.\n- [ ] T003 {fix}\n")
                    self.check("--through", "tasks", missing=missing)

    def test_scoped_nonrepair_proof_is_bound_to_current_pass_and_code(self):
        self.private_count()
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

    def test_final_proof_survives_a_constitution_change_on_main_only(self):
        self.private_count()
        self.gates("log", proof_entry(self.feature, "Verified the private count implementation."))
        self.gates("set", "converge=converged", "converge_passes=1")
        finished = self.commit("Converge")
        constitution = self.root / ".specify/memory/constitution.md"

        def amend(text):
            constitution.write_text(constitution.read_text() + text + "\n", newline="\n")
            self.git("commit", "-qm", "Amend the constitution", "--", constitution)
            return self.git("rev-parse", "HEAD")

        self.git("checkout", "-q", "--detach", self.source["revision"])
        main = amend("Prefer small changes.")
        self.git("update-ref", "refs/remotes/origin/main", main)
        self.git("merge", "-q", "--squash", finished)
        self.commit("Queue tree")
        with patch.dict(os.environ, APPROVAL_HISTORY=finished, BASE_SHA=main):
            self.check("--require", "merge")

        self.git("checkout", "-q", "--detach", finished)
        self.git("merge", "-q", "--no-edit", main)
        self.check("--require", "merge")
        for name in ("spec", "plan", "tasks"):
            with self.subTest(changed=name):
                path = self.feature / f"{name}.md"
                text = path.read_text()
                path.write_text(text + "\nCount twice.\n")
                self.check("--require", "merge", missing="current scope")
                path.write_text(text)
        ledger = self.feature / "gates.md"
        text = ledger.read_text()
        # Secret scanners flag bare hashes in quotes. Ledgers from before the labels stay valid.
        self.assertNotRegex(text, r'"[0-9a-f]{40}')
        ledger.write_text(re.sub(r'"(?:commit|sha256):', '"', text))
        self.check("--require", "merge")
        tested = json.loads(text.rsplit("final-reassessment ", 1)[1].splitlines()[0])
        digest = tested["request"]["current"]["inputs"]["constitution"]
        ledger.write_text(text.replace(digest, "0" * 64))
        self.check("--require", "merge", missing="current scope")
        ledger.write_text(text)

        merged = self.git("rev-parse", "HEAD")
        amend("The branch adds its own rule.")
        self.check("--require", "merge", missing="current scope")
        self.git("reset", "-q", "--hard", finished)
        self.git("merge", "-q", "--no-commit", "--no-ff", main)
        constitution.write_text(constitution.read_text() + "The merge adds its own rule.\n", newline="\n")
        self.git("add", constitution)
        self.git("commit", "-qm", "Merge main with another rule")
        self.check("--require", "merge", missing="current scope")
        self.git("reset", "-q", "--hard", merged)
        self.check("--require", "merge")

    def test_final_proof_rejects_a_constitution_change_in_a_merged_side_branch(self):
        self.private_count()
        self.gates("log", proof_entry(self.feature, "Verified the private count implementation."))
        self.gates("set", "converge=converged", "converge_passes=1")
        finished = self.commit("Converge")
        self.check("--require", "merge")

        base = self.source["revision"]
        self.git("update-ref", "refs/remotes/origin/main", base)
        self.git("checkout", "-q", "--detach", base)
        constitution = self.root / ".specify/memory/constitution.md"
        constitution.write_text(constitution.read_text() + "The side branch adds its own rule.\n", newline="\n")
        self.git("commit", "-qm", "Amend the constitution on the side branch", "--", constitution)
        side = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", finished)
        self.git("merge", "-q", "--no-edit", side)
        self.check("--require", "merge", missing="current scope")

    def test_a_pending_check_uses_the_full_suite_and_ruleset_of_the_tested_commit(self):
        self.private_count()
        ruleset = self.root / "tooling/repo/rulesets/main.json"
        ci = {"environment": "merge", "run": None, "attempt": None}

        def pending_proof():
            request = assess_request(self.feature)
            request["applicable"]["unit tests"] = ci
            request["results"]["unit tests"].update(ci, outcome="pending")
            return proof_entry(self.feature, "Compared all.", request)

        with self.assertRaises(SystemExit, msg="nothing says that the merge waits for the check"):
            run("log", "--feature-dir", str(self.feature), pending_proof())

        ruleset.parent.mkdir(parents=True)
        ruleset.write_text(json.dumps({"target": "branch", "enforcement": "active",
            "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}}, "rules": [{
            "type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "unit tests"}]}}]}))
        self.git("add", ruleset)
        self.commit("Require the unit tests")
        with self.assertRaises(SystemExit, msg="the required check is not the declared full suite"):
            run("log", "--feature-dir", str(self.feature), pending_proof())

        instructions = self.root / ".github/copilot-instructions.md"
        instructions.parent.mkdir()
        instructions.write_text("## This project's working rules\n\nFull suite: the check `unit tests`.\n")
        self.git("add", instructions)
        self.commit("Declare the full suite")
        self.gates("log", pending_proof())
        self.gates("set", "converge=converged", "converge_passes=1")
        self.commit("Converge")
        self.check("--require", "merge")
        self.git("rm", "-q", ruleset, instructions)
        self.commit("Rename the checks later")
        self.check("--require", "merge")

    def test_final_proof_requires_the_eligible_full_pass_result(self):
        self.private_count("- **FR-001**: Count privately.\n- **SC-001**: No shared counts.\n")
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
        # What repeats or nobody reads can be left out (#528, #535).
        selection = {key: value for key, value in valid["selection"].items() if key != "inventory"}
        inputs = {key: selection["snapshot"]["inputs"][key] for key in ("spec", "plan", "tasks", "constitution")}
        selection["snapshot"] = {**selection["snapshot"], "inputs": inputs}
        short = {key: value for key, value in valid.items() if key not in ("current", "checked")}
        short.update(selection=selection, applicable={}, results={"unit tests": {"outcome": "success"}})
        self.gates("log", proof_entry(self.feature, "Checked the private count.", short))
        self.check("--through", "completion")
        self.gates("set", "converge=converged", "converge_passes=1")
        self.check("--require", "merge")
        ledger_path = self.feature / "gates.md"
        converged = ledger_path.read_text()
        for record in ("[]", "null"):
            with self.subTest(non_object_proof=record):
                ledger_path.write_text(converged + f"- 2026-12-03 — final-reassessment {record}\n")
                self.check("--require", "merge", missing="current scope")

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
        saved = re.sub(r'"(?:commit|sha256):', '"', ledger.read_text())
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
        self.gates("log", "reproduction " + json.dumps(red))
        self.gates("log", "regression " + json.dumps(fixed))
        self.check("--require", "merge")
        ledger.write_text(saved.replace(json.dumps(green), json.dumps(green | {"result": "mismatch"})))
        self.gates("log", "regression " + json.dumps(green))
        self.check("--require", "merge", missing="passing regression")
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

    def test_finds_the_newest_commit_that_recorded_an_entry(self):
        """#419: `git log -S` can miss an entry in which a character occurs last 256 or 512 bytes before the end. It
        always does when the text before the entry has that length, because its search then starts on the character."""
        ledger = self.feature / "gates.md"

        def record(*lines):
            with ledger.open("a", encoding="utf-8", newline="\n") as file:
                file.writelines(f"- {line}\n" for line in lines)
            return self.commit("Ledger")

        def found(entry):
            return gates._observation_revision(self.feature, {"revision": "snapshot:" + "0" * 64}, entry)

        with patch.object(gates, "_snapshot", side_effect=lambda _, commit: "snapshot:" + "0" * 64):
            for distance in (255, 256, 512, 513):
                entry = 'reproduction {"actual": "H' + "x" * (distance - 2) + '"}'
                with self.subTest(distance=distance):
                    ledger.write_text("." * (distance - 3) + "\n", encoding="utf-8", newline="\n")
                    self.commit("Earlier text")
                    recorded = record(entry)
                    record("Later")
                    self.assertEqual(found(entry), recorded)
            self.assertEqual(found(entry.replace("H", "h")), "", "not committed yet")
            main = self.git("rev-parse", "HEAD")
            again = record(entry)
            self.git("checkout", "-q", "-b", "side", main)
            (self.root / "other.py").write_text("")
            self.git("add", "other.py")
            record()
            self.git("merge", "-q", "--no-edit", again)
            record("After the merge")
            self.assertEqual(found(entry), again, "a merge doesn't record it")

    def test_approved_scope_change_blocks_resume_and_completion_until_reset(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text(REPAIR_TASKS)
        self.grant("Approve internal repair")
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

    def test_approval_evidence_is_checked_against_the_original_decision(self):
        self.plan(self.classify(self.scope("internalOnly")))
        (self.feature / "tasks.md").write_text(REPAIR_TASKS)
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

    def test_an_unchanged_plan_stays_valid_after_its_approval(self):
        plan, tasks = self.feature / "plan.md", self.feature / "tasks.md"
        start = self.git("rev-parse", "HEAD")
        for kind in ("contract", "manual"):
            with self.subTest(kind=kind):
                self.git("reset", "-q", "--hard", start)
                self.gates("init")
                for name in ("research", "data-model", "quickstart"):
                    (self.feature / f"{name}.md").write_text("Count each ID once per batch.\n")
                source = self.root / f"{kind}.md"
                source.write_text("## FR-001\nCount an ID once per batch.\n")
                self.git("add", source.name)
                self.source.update(kind=kind, reference=f"{source.name}#fr-001", authority=f"Published {kind}",
                                   revision=self.commit(kind))
                self.plan(self.classify(self.scope("internalOnly")))
                tasks.write_text(REPAIR_TASKS)
                self.gates("set", *PASSED[:4])
                self.check()
                self.grant("Approve the repair")
                self.check()
                tasks.write_text(REPAIR_TASKS.replace("Count.", "Count carefully."))
                self.reset_from("analyze")
                self.check()
                self.grant("Approve the reworded task with the same plan")
                self.check()

                approved = plan.read_text()
                prefix, raw = approved.split("Evidence: ")
                for key, value in (("track", "lightweight"), ("reason", "No impact"), ("required", [])):
                    plan.write_text(prefix + "Evidence: " + json.dumps(json.loads(raw) | {key: value}))
                    self.check(missing="missing evidence: plan")
                plan.write_text(approved)
                self.classify(self.scope("internalOnly") | {"expected": "Count another way"})
                self.check(missing="missing evidence: plan")
                self.classify(self.scope("data"))
                self.check(missing="missing evidence: plan")

    def test_invalid_plan_can_recover_only_after_full_reset_with_original_impacts(self):
        self.check_plan_recovery("Evidence: {malformed\n")

    def test_missing_historical_plan_preserves_impacts_until_verified_recovery(self):
        self.check_plan_recovery(None)

    def test_stricter_declared_obligations_survive_conflicting_scope_and_reapproval(self):
        decision = self.classify(self.scope(repair=False))
        self.plan(decision | {"track": "high-risk", "required": [*decision["required"], "contract",
                                                                  "compatibility", "rollout", "recovery"]})
        (self.feature / "tasks.md").write_text("- [ ] T001 Return optional counts.\n")
        self.grant("Approve a plan stricter than its scope")
        self.plan(decision)
        self.reset_from("clarify")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        self.assertTrue({"contract", "compatibility", "rollout", "recovery"} <= set(floor["required"]))
        self.grant("Reapprove without preserving declared obligations")
        self.check(missing="clarify=pending")
        self.assertIn("recovery", self.evidence()["missing"])

    def check_plan_recovery(self, plan_text):
        self.classify(self.scope("interface", "privacy", repair=False))
        if plan_text is not None:
            (self.feature / "plan.md").write_text(plan_text)
        (self.feature / "tasks.md").write_text("- [ ] T001 Return optional counts.\n")
        self.grant("Approve with malformed metadata")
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
        head = self.grant("Fresh valid approval")
        self.check()
        self.assertEqual(self.evidence()["required"], floor["required"])
        self.check_group(head, draft=True)
        (contracts / "counts.md").unlink()
        self.check(missing="contract")

    def test_grants_keep_their_own_citation_while_current_scope_needs_todays(self):
        self.plan(self.classify(self.scope("internalOnly")))
        (self.feature / "tasks.md").write_text(REPAIR_TASKS)
        self.grant("Approve repair")
        spec = self.root / "specs/001-count/spec.md"
        spec.write_text(spec.read_text() + "IDs are compared exactly.\n")
        self.source["revision"] = self.commit("Edit cited requirement")
        self.check("--through", "tasks", missing="scope")
        self.assertNotIn("Unverified approval history; reopen clarify=pending and downstream gates",
                         self.evidence()["problems"])
        self.plan(self.classify(self.scope("internalOnly")))
        self.reset_from("clarify")
        self.grant("Reapprove with the updated citation")
        self.check("--through", "tasks")
        self.assertEqual(self.evidence()["track"], "lightweight")

    def test_floor_survives_reset_reapproval_and_queue_squash(self):
        self.plan(self.classify(self.scope("interface", "privacy", repair=False)))
        (self.feature / "tasks.md").write_text("- [ ] T001 Publish results.\n")
        self.grant("Approve private interface")
        self.classify(self.scope("interaction", repair=False))
        self.reset_from("clarify")
        floor = self.evidence()
        self.assertEqual(floor["track"], "high-risk")
        for item in ("contract", "compatibility", "visual decision", "accessible use", "rollout", "recovery"):
            self.assertIn(item, floor["required"])
            self.assertNotIn(item, floor["omitted"])
        self.assertIn("privacy", floor["reason"])
        self.plan(floor)
        self.gates("log", "Updated plan; tasks and later gates remain pending")
        self.commit("Record the revised plan before reapproval")
        head = self.grant("Reapprove retaining prior obligations")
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
        self.before_scope_enforcement()
        self.spec.write_text("Count one ID once.\n")
        (self.feature / "plan.md").write_text("Use Python to count each distinct ID.\n")
        (self.feature / "tasks.md").write_text("- [ ] T001 Count once.\n")
        grant = self.grant("Approve before scope enforcement")
        self.classify(self.scope(repair=False))
        self.reset_from("clarify")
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
        self.before_scope_enforcement()
        self.spec.write_text("# Count\nCount a batch once.\n")
        self.plan({"track": "standard", "reason": "Full plan", "required": []})
        for name in ("quickstart", "research", "data-model"):
            (self.feature / f"{name}.md").write_text("Count each distinct ID once.")
        (self.feature / "tasks.md").write_text("- [ ] T001 Count distinct IDs and test.\n")
        self.commit("Initial design")
        revision = self.grant("Approve design")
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
        self.before_scope_enforcement()
        self.spec.write_text("Return an optional count field.\n")
        (self.feature / "plan.md").write_text("Rationale: Optional for compatibility.\nChecks: Run tests.\n")
        (self.feature / "tasks.md").write_text("- [ ] T001 Add count field.\n")
        revision = self.grant("Approve format addition")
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
        revision = self.grant("Approval without scope")
        record = {"approval": revision, "changes": "Count implementation", "scope": self.scope(repair=False)}
        self.gates("log", "reassessment " + json.dumps(record))
        self.check(missing="scope")

    def approve_reset_fixture(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text("Keep all validators enabled.\n- [ ] T001 Reproduce FR-001 in test.py::once; expected failure: counts two; fix task T002.\n"
                         "- [ ] T002 Fix count for FR-001; rerun test.py::once.\n")
        self.grant("Approve repair and list-wide constraint")
        return tasks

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
        self.grant("Approve different version")
        self.check(missing="clarify=pending")

    def test_repair_evidence_survives_reapproval_as_non_repair(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text(REPAIR_TASKS)
        self.grant("Approve repair")
        self.gates("set", "clarify=pending", "plan=pending", "tasks=pending", "analyze=pending",
                   "approval=pending", "approved_by=")
        scope = self.scope("internalOnly", repair=False) | {"source": self.source}
        self.classify(scope)
        self.commit("Reopen as a non-repair")
        floor = self.evidence()
        self.assertIn("failed reproduction", floor["required"])

    def test_whole_reproducer_must_match_index_and_fresh_failure(self):
        self.plan(self.classify(self.scope("internalOnly")))
        tasks = self.feature / "tasks.md"
        tasks.write_text(REPAIR_TASKS.replace("[ ]", "[X]", 1))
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
