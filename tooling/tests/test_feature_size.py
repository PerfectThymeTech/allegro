"""Read-only size analysis of generated task plans."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from tooling.speckit.extensions.agentic.scripts.python import decisions, size
from tooling.tests.test_sdd_decisions import REVISION, SOURCE, clarify, present, reply
from tooling.tests.test_validator_tasks import wrapper


SIZE = Path(__file__).resolve().parents[1] / "speckit/extensions/agentic/scripts/python/size.py"


class MeasurementTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.feature = Path(directory.name)
        self.tasks = self.feature / "tasks.md"

    def invoke(self, comparison=None):
        command = [sys.executable, str(SIZE), "measure", "--feature-dir", str(self.feature)]
        if comparison is not None:
            command.append("--compare")
        return subprocess.run(command, input=comparison, cwd=self.feature,
                              capture_output=True, text=True, timeout=10)

    def measure(self, text, answered=None):
        self.tasks.write_text(text, encoding="utf-8")
        result = self.invoke(json.dumps(answered) if answered is not None else None)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(self.feature.iterdir()), [self.tasks])
        self.assertEqual(self.tasks.read_text(encoding="utf-8"), text)
        return json.loads(result.stdout)

    def plan(self, setup, stories):
        lines = []
        task = 0
        for phase, count in enumerate([setup, *stories]):
            lines.append(f"## Phase {phase}: User Story {phase}" if phase else "## Setup")
            for _ in range(count):
                task += 1
                lines.append(f"- [{' ' if phase else 'X'}] T{task:03d} Work")
        return "\n".join(lines)

    def test_fixed_limits_and_one_above_each(self):
        for setup, stories, expected, exceeded in (
            (2, [5, 5], (12, 2, 5), []),
            (0, [15, 10, 8, 7], (40, 4, 15), []),
            (0, [15, 10, 9, 7], (41, 4, 15), ["total"]),
            (0, [15, 10, 7, 5, 3], (40, 5, 15), ["story_phases"]),
            (16, [6, 6, 6, 6], (40, 4, 16), ["largest"]),
            (16, [5, 5, 5, 5, 5], (41, 5, 16), ["total", "story_phases", "largest"]),
        ):
            with self.subTest(expected=expected):
                result = self.measure(self.plan(setup, stories))
                self.assertNotIn("added", result)
                self.assertEqual((result["total"], result["story_phases"], result["largest"]), expected)
                self.assertEqual(result["exceeded"], exceeded)
                if setup == 16:
                    self.assertEqual(result["largest_phases"], [{"title": "Setup", "line": 1}])

    def test_compare_only_reports_limits_outside_the_answered_set(self):
        for stories, answered, exceeded, added in (
            ([15, 10, 9, 7], ["total"], ["total"], []),
            ([15, 10, 9, 8], ["total"], ["total"], []),
            ([15, 10, 9, 8], ["largest", "total"], ["total"], []),
            ([16, 10, 9, 7], ["total"], ["total", "largest"], ["largest"]),
            ([16, 10, 9, 5], ["total"], ["largest"], ["largest"]),
            ([16, 10, 9, 5, 2], ["total"], ["total", "story_phases", "largest"], ["story_phases", "largest"]),
            ([15, 10, 9, 6], ["total"], [], []),
        ):
            with self.subTest(stories=stories, answered=answered):
                result = self.measure(self.plan(0, stories), answered)
                self.assertEqual(result["total"], sum(stories))
                self.assertEqual(result["exceeded"], exceeded)
                self.assertEqual(result["added"], added)

    def test_compare_rejects_malformed_or_unknown_answered_limits(self):
        self.tasks.write_text(self.plan(16, [5]), encoding="utf-8")
        for raw in ("", "{}", '"total"', '["total", "total"]', '["unknown"]', "[{}]"):
            with self.subTest(raw=raw):
                result = self.invoke(raw)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("--compare", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_export_delivery_choice_across_revisions(self):
        data = clarify()
        data.update(gate="analyze", candidates=[], scan={"revision": REVISION, "pass": 1, "finding_ids": []})
        ordinary = self.measure(self.plan(2, [5, 5]))
        self.assertFalse(ordinary["exceeded"])
        self.assertEqual(decisions.reconcile(data)["ready"], [])

        measured = self.measure(self.plan(0, [15, 10, 9, 7]))
        proposal = export_proposal()
        groups = size.check_proposal(proposal)["groups"]
        self.assertEqual(groups, [["A", "B"], ["C"]])
        finding = {"revision": REVISION, "pass": 2, "id": "SIZE", "severity": "MEDIUM",
                   "location": "tasks.md", "summary": "41 tasks, 4 story phases, largest 15",
                   "source": "tasks.md#exports"}
        data["scan"].update({"pass": 2, "finding_ids": ["SIZE"]})
        data["candidates"] = [{
            "id": "Q1", "feature": data["feature"], "decision": decisions.SIZE_DECISION,
            "question": "How should we deliver exports?", "scope": "Report exports",
            "consequences": "Choose the delivery scope before approval", "prerequisites": [],
            "premises": [json.dumps(proposal["slices"], sort_keys=True), *proposal["parent"]["decisions"],
                         *measured["exceeded"]],
            "requirements": [proposal["parent"]["spec"]], "findings": [finding], "evidence": [],
            "options": decisions.SIZE_OPTIONS, "recommendation": "A", "rationale": "A and B are independent",
        }]
        self.assertEqual(len(present(data)["ready"]), 1)
        data["replies"] = [reply({"Q1": "B"}, gate="analyze")]
        old, = decisions.reconcile(data)["settled"]
        old["presented"] = dict(gate="analyze", status="settled", revision=REVISION)
        data.update(previous=[old], replies=[], revision="def5678")
        item, = data["candidates"]
        source, = deepcopy(old["evidence"])
        source["verification"] = dict(at=data["revision"], kind="feature-answer", constitution="compatible",
                                      **{k: source[k] for k in ("revision", "answer", "author", "source",
                                                                "scope", "premises")})
        item["evidence"] = [source]
        for number, stories in enumerate(([15, 10, 9, 8], [16, 10, 9, 7]), 3):
            current = self.measure(self.plan(0, stories), measured["exceeded"])
            data["scan"].update({"revision": data["revision"], "pass": number})
            finding.update({"revision": data["revision"], "pass": number,
                            "summary": f"42 tasks, 4 story phases, largest {current['largest']}"})
            item["premises"] = old["premises"] + current["added"]
            view = decisions.reconcile(data)
            self.assertEqual(list(view["dispositions"]), ["SIZE"])
            if number == 3:
                self.assertFalse(view["ready"])
                self.assertEqual(view["settled"][0]["evidence"][0]["source"], SOURCE)
            else:
                self.assertEqual([q["id"] for q in view["ready"]], ["Q1"])
                self.assertFalse(view["settled"])

    def test_counts_nonempty_sections_not_story_ids_or_open_work(self):
        result = self.measure(
            "## US1 and US2\n- [x] T001 First\n### Tests\n- [X] T002 Second\n"
            "## US1 and US2\n- [ ] T003 Third\n- [ ] T004 Fourth\n"
            "## Tests (User Stories 1–3)\n- [ ] T005 Fifth\n"
            "## User Story 4\n## Polish\n- [ ] T006 [US4] Documentation\n"
            "## Phase 6: Convergence (US4)\n- [ ] T007 Follow-up\n")
        self.assertEqual(result, {
            "total": 7, "story_phases": 3, "largest": 2, "exceeded": [],
            "largest_phases": [{"title": "US1 and US2", "line": 1}, {"title": "US1 and US2", "line": 5}],
        })

    def test_excludes_examples_and_comments_without_losing_line_numbers(self):
        result = self.measure(
            "````markdown\n## US2\n```\n- [ ] T001 Example\n````\n"
            "  ~~~text\n<!--\n- [x] T002 Example\n  ~~~\n"
            "<!--\n## US3\n- [ ] T003 Example\n-->\n"
            "## Setup <!-- US5 -->\nA reference to - [ ] T001\n- [ ] T001 Real task\n")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["story_phases"], 0)
        self.assertEqual(result["largest_phases"], [{"title": "Setup", "line": 14}])

    def test_treats_untrusted_content_as_data(self):
        title = 'US1 | "$(touch injected)"'
        result = self.measure(f"## {title}\n- [ ] T001 `touch injected`\n")
        self.assertEqual(result["largest_phases"], [{"title": title, "line": 1}])

    def test_descriptive_phase_with_story_work_is_surfaced_not_counted_as_shared(self):
        nested = "".join(
            f"## Phase {phase}: Recover a paused handoff safely (P1)\n"
            f"### US{phase} - Resume without a reminder\n"
            + "".join(f"- [ ] T{phase * 5 + task:03d} Work\n" for task in range(5))
            for phase in range(5))
        tagged = "## Phase 1: Recover a paused handoff\n- [ ] T001 Reproduce\n- [ ] T002 [US2] Repair\n"
        for text, line in ((nested, "line 1"), (tagged, "line 1"),
                           ("## Setup\n- [ ] T001 Work\n## Review follow-ups\n### User Story 2\n"
                            "- [ ] T002 Fix\n", "line 3")):
            with self.subTest(text=text[:40]):
                self.tasks.write_text(text, encoding="utf-8")
                result = self.invoke()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(f"{line}: unclear phase", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_descriptive_shared_phases_still_measure(self):
        result = self.measure(
            "## Phase 1: User Story 1\n- [ ] T001 [US1] Build\n"
            "## Phase 2: Verify\n- [ ] T002 [US1] Check\n"
            "## Phase 3: Docs and verification\n### Notes\n- [ ] T003 Write\n"
            "## Phase 4: Integration\n### US1 wiring\n- [ ] T004 Wire\n"
            "## Phase 5: Review remediation\n- [ ] T005 [US1] Fix\n"
            "## Phase 6: Review follow-ups\n- [ ] T006 Tidy\n")
        self.assertEqual((result["total"], result["story_phases"], result["largest"]), (6, 1, 1))
        self.assertEqual(result["exceeded"], [])

    def test_missing_or_ambiguous_input_never_reports_a_small_plan(self):
        valid = "## Setup\n- [ ] T001 Real task\n"
        for text, diagnostic in (
            (None, "tasks.md"),
            ("## Empty\n", "no tasks"),
            ("- [ ] T001 Orphan\n", "line 1"),
            (valid + "## US1\n- [x] T001 Duplicate\n", "T001"),
            (valid + "- [?] T002 Invalid checkbox\n", "line 3"),
            (valid + "- [ ] Work missing a task ID\n", "line 3"),
            (valid + "- [ ] T002abc Invalid ID\n", "line 3"),
            (valid + "## User Story ?\n- [ ] T002 Ambiguous\n", "line 3"),
            (valid + "```\n- [ ] T002 Hidden\n", "fence"),
            (valid + "<!--\n- [ ] T002 Hidden\n", "comment"),
        ):
            with self.subTest(text=text):
                if text is not None:
                    self.tasks.write_text(text, encoding="utf-8")
                result = self.invoke()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(diagnostic, result.stderr)
                self.assertNotIn("Traceback", result.stderr)


class SizeWrapperTest(unittest.TestCase):
    def test_measure_after_generation_and_before_each_scan_inventory(self):
        _, generated = wrapper("tasks")
        analyze, _ = wrapper("analyze")
        command = "size.py measure --feature-dir <FEATURE_DIR>"
        self.assertIn(command, generated)
        self.assertNotIn("taskstoissues", generated)
        detection = analyze.split("2. **Run a pass.**")[1].split("Capture `scan`")[0]
        self.assertIn(command, detection)
        self.assertIn("one `SIZE`", detection)
        self.assertIn("MEDIUM", detection)
        self.assertNotIn("size.py", "".join(wrapper("converge")))

    def test_proposal_and_answer_contract_precedes_separate_approval(self):
        analyze, _ = wrapper("analyze")
        rules = " ".join(analyze.split("6. **Approval.**")[0].split())
        for term in ("size.py check-proposal", "measure --compare", decisions.SIZE_DECISION,
                     *decisions.SIZE_OPTIONS.values(), "depends_on", "owns", "criteria", "checks",
                     "parallel", "commit permalink", "awaiting=human", "on resume",
                     "without merging", "regenerate", "separate approval"):
            with self.subTest(term=term):
                self.assertIn(term, rules)


def export_proposal():
    return {
        "parent": {
            "issue": 42,
            "spec": f"https://github.com/example/project/blob/{'a' * 40}/specs/042-exports/spec.md",
            "requirements": ["FR-001", "FR-002", "FR-003"],
            "criteria": ["AC1", "AC2", "AC3", "AC4"],
            "decisions": ["D1"],
        },
        "slices": [
            {"id": "A", "title": "CSV export", "scope": "Export selected rows as CSV",
             "requirements": ["FR-001"], "owns": {"AC1": "A reader opens the selected rows"},
             "depends_on": [], "checks": [
                 {"criteria": ["AC1"], "action": "Read CSV row IDs", "result": "IDs match D1"}]},
            {"id": "B", "title": "Spreadsheet", "scope": "Export selected rows as a workbook",
             "requirements": ["FR-002"], "owns": {"AC2": "The workbook opens with selected rows"},
             "depends_on": [], "checks": [
                 {"criteria": ["AC2"], "action": "Read sheet row IDs", "result": "IDs match D1"}]},
            {"id": "C", "title": "Combined download", "scope": "Package both formats together",
             "requirements": ["FR-003"], "owns": {"AC3": "One download contains both formats"},
             "depends_on": ["A", "B"], "checks": [
                 {"criteria": ["AC4"], "action": "Compare both files", "result": "Row IDs match"}]},
        ],
    }


class ProposalTest(unittest.TestCase):
    def invoke(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(SIZE), "check-proposal"], input=raw,
                                    cwd=directory, capture_output=True, text=True, timeout=10)
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertNotIn("Traceback", result.stderr)
            return result

    def test_parallel_exports_then_combined_download_in_either_peer_order(self):
        data = export_proposal()
        a, b, c = data["slices"]
        a["title"] = 'CSV | "$(touch injected)"'
        for order in ([a, b, c], [c, b, a]):
            data["slices"] = order
            result = self.invoke(json.dumps(data))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "groups": [["A", "B"], ["C"]],
                "coverage": {
                    "AC1": {"owner": "A", "checks": ["A"]},
                    "AC2": {"owner": "B", "checks": ["B"]},
                    "AC3": {"owner": "C", "checks": []},
                    "AC4": {"owner": None, "checks": ["C"]},
                },
            })

    def test_missing_integration_coverage_names_the_parent_criterion(self):
        data = export_proposal()
        checks = data["slices"][2]["checks"]
        checks[0]["criteria"] = ["AC3"]
        for remaining in (checks, []):
            data["slices"][2]["checks"] = remaining
            result = self.invoke(json.dumps(data))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("AC4", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_story_scoped_criterion_can_be_checked_by_multiple_slices(self):
        data = export_proposal()
        data["parent"]["criteria"].append("US1/AC1")
        for row in data["slices"][:2]:
            row["checks"][0]["criteria"].append("US1/AC1")
        data["slices"].reverse()
        coverage = size.check_proposal(data)["coverage"]
        self.assertEqual(coverage["US1/AC1"], {"owner": None, "checks": ["A", "B"]})

    def test_bad_json_and_duplicate_owner_keys_do_not_hide_conflicts(self):
        raw = json.dumps(export_proposal())
        for invalid in ("{", "[]", raw + raw, raw.replace('"AC1":', '"AC1": "other", "AC1":')):
            with self.subTest(invalid=invalid):
                result = self.invoke(invalid)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_unknown_ids_conflicts_and_cycles(self):
        for field, value, diagnostic in (
            ("requirements", ["FR-999"], "FR-999"),
            ("owns", {"AC5": "Missing"}, "AC5"),
            ("owns", {"AC2": "Conflicting"}, "AC2"),
            ("depends_on", ["Z"], "Z"),
            ("depends_on", ["A"], "cycle"),
            ("depends_on", ["C"], "cycle"),
            ("id", "B", "duplicate"),
        ):
            with self.subTest(field=field, value=value):
                data = export_proposal()
                data["slices"][0][field] = value
                with self.assertRaisesRegex(ValueError, diagnostic):
                    size.check_proposal(data)

    def test_requires_valid_inventory_scope_acceptance_and_integration_checks(self):
        for part, field, value in (
            ("parent", "issue", True),
            ("parent", "spec", "https://github.com/example/project/blob/main/specs/042-exports/spec.md"),
            ("parent", "spec", "file:///tmp/spec.md"),
            ("parent", "criteria", ["AC1", "AC1"]),
            ("parent", "decisions", "D1"),
            ("slice", "title", " "),
            ("slice", "scope", ""),
            ("slice", "id", "$(touch injected)"),
            ("slice", "requirements", []),
            ("slice", "owns", {}),
            ("slice", "owns", {"AC1": " "}),
            ("slice", "checks", []),
            ("slice", "depends_on", [{}]),
            ("check", "criteria", ["AC5"]),
            ("check", "criteria", []),
            ("check", "action", None),
            ("check", "result", ""),
        ):
            with self.subTest(part=part, field=field):
                data = export_proposal()
                first = data["slices"][0]
                target = {"parent": data["parent"], "slice": first, "check": first["checks"][0]}[part]
                target[field] = value
                with self.assertRaises(ValueError):
                    size.check_proposal(data)

    def test_requires_at_least_two_slices(self):
        data = export_proposal()
        data["slices"] = data["slices"][:1]
        with self.assertRaisesRegex(ValueError, "two"):
            size.check_proposal(data)
