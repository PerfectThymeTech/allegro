"""Full and focused convergence passes, their repairs and their evidence."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from tooling.ci import sdd_gates
from tooling.speckit.extensions.agentic.scripts.python import convergence, gates
from tooling.tests.test_gates import copy_gate_extension, gates as gate_cli, run as run_gate
from tooling.tests.test_validator_tasks import wrapper


ROOT = Path(__file__).resolve().parents[2]


UNCHANGED = (
    "FR-002", "US2/AC1", "test:filenames",
    "SC-001", "plan:encoding", "constitution:III",
    "T001", "T002", "T003",
)
OBLIGATIONS = ("FR-001", "US1/AC1", "test:formats", *UNCHANGED)


TASKS = """\
## Phase 1: Export
- [X] T001 Encode CSV and JSON exports as UTF-8 per FR-001 and plan:encoding
  Check: read both exported formats as UTF-8.
- [X] T002 Preserve filenames per FR-002
## Phase 2: Convergence
- [X] T003 Preserve non-ASCII filenames per US2/AC1
  Check: round-trip a filename with accents.
"""


def initial_request():
    sources = {
        "requirements": ["FR-001", "FR-002"], "acceptance": ["US1/AC1", "US2/AC1"],
        "success": ["SC-001"], "plan": ["plan:encoding"], "constitution": ["constitution:III"],
        "tasks": ["T001", "T002", "T003"], "tests": ["test:formats", "test:filenames"],
    }
    inventory = {key: {"inputs": ["export.py"], "dependents": [], "checks": []}
                 for key in OBLIGATIONS}
    inventory["FR-001"]["inputs"] = ["formats.py"]
    inventory["FR-001"]["dependents"] = ["US1/AC1"]
    inventory["US1/AC1"]["dependents"] = ["test:formats"]
    for key in sources["tests"]:
        inventory[key]["inputs"] = ["test_export.py"]
        inventory[key]["checks"] = [key]
    return {
        "operation": "select", "purpose": "initial",
        "snapshot": {
            "feature": "042-exports", "approval": "a" * 40, "head": "b" * 40,
            "base": "c" * 40, "tree": "d" * 40,
            "inputs": {name: str(i) * 64 for i, name in enumerate(
                ("spec", "plan", "tasks", "constitution", "implementation", "tests", "config"), 1)},
        },
        "sources": sources, "inventory": inventory, "checks": [*sources["tests"], "lint"],
    }


class ConvergenceInputTest(unittest.TestCase):
    def test_initial_selects_every_obligation_and_check_once(self):
        request = initial_request()
        result = convergence.select(request)
        self.assertEqual(result["type"], "full")
        self.assertIn("initial", result["reason"])
        self.assertCountEqual(result["selected"], OBLIGATIONS)
        self.assertEqual(result["omitted"], [])
        self.assertCountEqual(result["checks"], request["checks"])
        self.assertEqual(request, initial_request())

    def test_snapshot_requires_exact_revisions_and_all_input_versions(self):
        for field in initial_request()["snapshot"]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                request = initial_request()
                del request["snapshot"][field]
                convergence.select(request)
        for field in initial_request()["snapshot"]["inputs"]:
            with self.subTest(input=field), self.assertRaises(ValueError):
                request = initial_request()
                request["snapshot"]["inputs"][field] = "unknown"
                convergence.select(request)
        for field, value in (("tree", "HEAD"), ("head", True), ("base", "abc123"),
                             ("approval", None), ("feature", " ")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                request = initial_request()
                request["snapshot"][field] = value
                convergence.select(request)

    def test_inventory_must_match_every_independently_listed_source(self):
        for category in initial_request()["sources"]:
            with self.subTest(category=category), self.assertRaises(ValueError):
                request = initial_request()
                del request["sources"][category]
                convergence.select(request)
        for key in OBLIGATIONS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                request = initial_request()
                del request["inventory"][key]
                convergence.select(request)

    def test_success_and_constitution_sources_may_be_empty(self):
        for category, key in (("success", "SC-001"), ("constitution", "constitution:III")):
            with self.subTest(category=category):
                request = initial_request()
                request["sources"][category] = []
                del request["inventory"][key]
                result = convergence.select(request)
                self.assertEqual(result["type"], "full")
                self.assertNotIn(key, result["selected"])
                self.assertEqual(convergence.route_repairs(request["sources"], [], [], []),
                                 {"action": "none"})
        for category in ("requirements", "acceptance", "plan", "tests"):
            with self.subTest(required=category), self.assertRaises(ValueError):
                request = initial_request()
                request["sources"][category] = []
                convergence.select(request)
        for value in ("SC-001", ["SC-001", "SC-001"], ["plan:encoding"]):
            with self.subTest(success=value), self.assertRaises(ValueError):
                request = initial_request()
                request["sources"]["success"] = value
                convergence.select(request)

    def test_duplicate_unknown_or_malformed_references_are_rejected(self):
        for field, value in (("inputs", []), ("inputs", [False]), ("inputs", ["a", "a"]),
                             ("dependents", ["FR-999"]), ("dependents", ["T001", "T001"]),
                             ("checks", ["unknown"]), ("checks", "lint")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                request = initial_request()
                request["inventory"]["FR-001"][field] = value
                convergence.select(request)
        for tasks in ([], ["T001", "T002"], ["T001", "T002", "T003", "T003"],
                      ["T001", "T002", "T003", "FR-001"]):
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                request = initial_request()
                request["sources"]["tasks"] = tasks
                convergence.select(request)

    def run_cli(self, payload, cwd):
        return subprocess.run([sys.executable, convergence.__file__], input=payload,
                              cwd=cwd, capture_output=True, timeout=5)

    def test_cli_treats_input_references_as_data(self):
        request = initial_request()
        request["inventory"]["T003"]["inputs"] = ["$(touch private-marker)"]
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(json.dumps(request).encode(), tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), convergence.select(request))
            self.assertNotIn(b"private-marker", result.stdout)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_cli_accepts_hashes_as_the_ledger_labels_them(self):
        request = intermediate_request()
        labeled = gates._label_hashes(json.dumps(request))
        self.assertNotRegex(labeled, r'"[0-9a-f]{40}')
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(json.loads(self.run_cli(labeled.encode(), tmp).stdout), convergence.select(request))

    def test_cli_only_defers_the_configured_full_suite(self):
        request = pending_assessment("Project checks")
        with tempfile.TemporaryDirectory() as tmp:
            ruleset = Path(tmp) / convergence.RULESET
            ruleset.parent.mkdir(parents=True)
            ruleset.write_text(required_checks(), encoding="utf-8")
            instructions = Path(tmp) / ".github/copilot-instructions.md"
            instructions.parent.mkdir()
            for suite, expected in (("Project checks", "eligible"), ("Harness checks", "collect_evidence")):
                with self.subTest(suite=suite):
                    instructions.write_text(working_rules(suite), encoding="utf-8")
                    result = self.run_cli(json.dumps(request).encode(), tmp)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout)["next"], expected)

    def test_cli_does_not_strip_labels_from_non_hash_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            for label, suffix in (("commit", "abc123"), ("commit", "a" * 64), ("sha256", "b" * 40)):
                with self.subTest(label=label, length=len(suffix)):
                    request = intermediate_request()
                    request["snapshot"]["feature"] = suffix
                    request["history"][0]["snapshot"]["feature"] = f"{label}:{suffix}"
                    result = self.run_cli(json.dumps(request).encode(), tmp)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout)["reason"], "unrelated baseline")

    def test_cli_rejects_invalid_input_without_echoing_it(self):
        valid = json.dumps(initial_request()).encode()
        with tempfile.TemporaryDirectory() as tmp:
            for payload in (b'{"private":', b"\xff", b"[]", valid + valid,
                            valid.replace(b'"head":', b'"head":"private","head":'),
                            valid.replace(b'"initial"', b'"private"'),
                            valid.replace(b'"select"', b'"private"'),
                            valid.replace(b'"lint"', b'"lint","lint"'),
                            valid.replace(b'"lint"', b'{"private":1}'),
                            valid.replace(b'"inventory":', b'"private":true,"inventory":')):
                with self.subTest(payload=payload[:40]):
                    result = self.run_cli(payload, tmp)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"Invalid", result.stderr)
                    self.assertNotIn(b"private", result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])


def previous_pass(request, checked, unresolved):
    record = {key: deepcopy(request[key]) for key in ("snapshot", "sources", "inventory", "checks")}
    history = request.get("history", [])
    return dict(record, ordinal=history[-1]["ordinal"] + 1 if history else 1,
                type="focused" if history else "full", checked=list(checked), unresolved=list(unresolved))


def intermediate_request():
    request = initial_request()
    request.update(
        purpose="intermediate",
        history=[previous_pass(request, OBLIGATIONS, ["FR-001"])],
        impact={
            "from": deepcopy(request["snapshot"]), "scope": "bounded",
            "reason": "Reviewed format handling and its consumers",
            "changed": {"implementation": ["formats.py"]}, "affected": [], "regressions": [],
        },
    )
    request["snapshot"].update(head="e" * 40, tree="f" * 40)
    request["snapshot"]["inputs"]["implementation"] = "8" * 64
    return request


class FocusedSelectionTest(unittest.TestCase):
    def assertFocused(self, request, keys, checks):
        result = convergence.select(request)
        self.assertEqual(result["type"], "focused")
        self.assertCountEqual(result["selected"], keys)
        self.assertCountEqual(result["omitted"], set(request["inventory"]) - set(keys))
        self.assertCountEqual(result["checks"], checks)

    def assertFull(self, request):
        result = convergence.select(request)
        self.assertEqual(result["type"], "full")
        self.assertTrue(result["reason"])
        self.assertCountEqual(result["selected"], request["inventory"])
        self.assertEqual(result["omitted"], [])
        self.assertCountEqual(result["checks"], request["checks"])

    def test_local_fix_and_final_verification(self):
        request = intermediate_request()
        self.assertFocused(request, OBLIGATIONS[:3], ["test:formats"])
        request["purpose"] = "final"
        self.assertFull(request)

    def test_bounded_shared_change_follows_cycles_checks_and_independent_risks(self):
        request = intermediate_request()
        for record in (request, *request["history"]):
            inventory = record["inventory"]
            inventory["FR-002"]["inputs"].append("formats.py")
            inventory["FR-002"]["dependents"] = ["US2/AC1", "US1/AC1"]
            inventory["US2/AC1"]["dependents"] = ["FR-002"]
            inventory["US2/AC1"]["checks"] = ["test:filenames"]
            inventory["test:filenames"]["dependents"] = ["SC-001"]
        request["history"][0]["unresolved"] = ["T003"]
        request["impact"].update(affected=["T001"], regressions=["plan:encoding"])
        self.assertFocused(request, [*OBLIGATIONS[:8], "T001", "T003"],
                           ["test:formats", "test:filenames"])

    def test_reversion_keeps_intervening_uses_and_unchecked_gaps(self):
        request = intermediate_request()
        request["history"][0]["unresolved"] = ["T001", "FR-002"]
        partial = previous_pass(request, ["FR-002"], [])
        partial["inventory"]["FR-001"]["dependents"].append("T003")
        request["history"].append(partial)
        request["impact"]["from"] = partial["snapshot"]
        request["snapshot"] = deepcopy(request["history"][0]["snapshot"])
        self.assertFocused(request, [*OBLIGATIONS[:3], "T001", "T003"], ["test:formats"])

    def test_verified_bookkeeping_does_not_hide_other_changes_or_require_an_empty_pass(self):
        request = intermediate_request()
        request["impact"].update(changed={}, bookkeeping="Only ledger progress changed")
        request["snapshot"]["inputs"] = request["impact"]["from"]["inputs"].copy()
        self.assertFocused(request, OBLIGATIONS[:3], ["test:formats"])
        request["history"][0]["unresolved"] = []
        self.assertFull(request)
        request["history"][0]["unresolved"] = ["FR-001"]
        request["snapshot"]["inputs"]["tests"] = "9" * 64
        self.assertFull(request)

    def test_uncertain_reach_or_unverified_baseline_requires_full_coverage(self):
        for field, value in (("scope", "broad"), ("scope", "uncertain"), ("reason", ""),
                             ("changed", {}), ("changed", {"implementation": ["unknown.py"]}),
                             ("affected", ["T999"]), ("regressions", ["test:unknown"])):
            with self.subTest(field=field, value=value):
                request = intermediate_request()
                request["impact"][field] = value
                self.assertFull(request)
        for field in ("history", "impact"):
            request = intermediate_request()
            del request[field]
            self.assertFull(request)
        request = intermediate_request()
        request["history"][0]["checked"].pop()
        self.assertFull(request)
        request = intermediate_request()
        request["impact"]["from"]["head"] = "0" * 40
        self.assertFull(request)
        request = intermediate_request()
        del request["history"][0]["inventory"]["T001"]
        self.assertFull(request)

    def test_history_starts_at_a_full_pass_and_has_no_skipped_comparisons(self):
        request = intermediate_request()
        request["history"][0]["type"] = "focused"
        self.assertFull(request)
        request = intermediate_request()
        partial = previous_pass(request, OBLIGATIONS[:3], [])
        partial["ordinal"] += 1
        request["history"].append(partial)
        request["impact"]["from"] = partial["snapshot"]
        self.assertFull(request)

    def test_incomplete_prior_context_broadens_but_invalid_types_are_rejected(self):
        for field in ("affected", "regressions", "changed"):
            request = intermediate_request()
            del request["impact"][field]
            self.assertFull(request)
        for field, value in (("ordinal", True), ("checked", ["T001", "T001"])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                request = intermediate_request()
                request["history"][0][field] = value
                convergence.select(request)


def gap(source, outcome, severity="HIGH"):
    return {"source": source, "outcome": outcome, "severity": severity,
            "in_scope": True, "evidence": "research.md#export-check"}


def match(finding, *tasks):
    return {"source": finding["source"], "outcome": finding["outcome"], "tasks": list(tasks)}


class RepairRoutingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, capture_output=True)
        self.enterContext(chdir(self.root))
        self.sources = initial_request()["sources"]
        self.original = gap("plan:encoding", "utf8")
        self.follow_up = gap("US2/AC1", "preserve-accents")

    def test_reverted_original_and_follow_up_resume_their_own_phase(self):
        for finding, task, phase in ((self.original, "T001", "Phase 1: Export"),
                                     (self.follow_up, "T003", "Phase 2: Convergence")):
            with self.subTest(task=task), tempfile.TemporaryDirectory(dir=self.root) as tmp:
                path = Path(tmp) / "tasks.md"
                matches = [match(finding, task)]
                result = convergence.route_repairs(self.sources, [finding], matches, [])
                self.assertEqual(result, {"action": "repair", "reopen": [task], "keep_open": [], "append": []})
                reopened, = result["reopen"]
                path.write_text(TASKS.replace(f"[X] {reopened}", f"[ ] {reopened}"), encoding="utf-8")
                text = path.read_text(encoding="utf-8")
                self.assertEqual(sdd_gates._task_blocks(text), sdd_gates._task_blocks(TASKS))
                progress = gates.task_progress(path.parent)
                self.assertEqual((progress["phase"], progress["next"], progress["done"]), (phase, task, 2))

                repeated = dict(finding, severity="MEDIUM", evidence="research.md#rerun")
                result = convergence.route_repairs(self.sources, [repeated], matches, [task])
                self.assertEqual(result, {"action": "repair", "reopen": [], "keep_open": [task], "append": []})
                path.write_text(text.replace(f"[ ] {task}", f"[X] {task}"), encoding="utf-8")
                self.assertEqual(path.read_text(encoding="utf-8"), TASKS)
                self.assertEqual(gates.task_progress(path.parent)["done"], 3)

    def test_only_new_outcomes_get_ids_above_maximum_in_severity_order(self):
        self.sources["tasks"].insert(0, "T099")
        low = gap("US2/AC1", "preserve-spaces", "LOW")
        critical = gap("constitution:III", "check-export", "CRITICAL")
        findings = [low, self.follow_up, critical]
        matches = [match(self.follow_up, "T003"), match(critical), match(low)]
        result = convergence.route_repairs(self.sources, findings, matches, [])
        self.assertEqual(result["reopen"], ["T003"])
        self.assertEqual(result["append"], [
            {"task": "T100", "source": "constitution:III", "outcome": "check-export"},
            {"task": "T101", "source": "US2/AC1", "outcome": "preserve-spaces"},
        ])
        self.sources["tasks"].extend(["T100", "T101"])
        self.assertEqual(convergence.route_repairs(self.sources, [low], [match(low, "T101")], [])["reopen"],
                         ["T101"])

    def test_shared_task_reopens_once_and_no_gaps_create_no_work(self):
        other = gap("FR-002", "preserve-accents")
        findings = [other, self.follow_up]
        result = convergence.route_repairs(self.sources, findings, [match(f, "T003") for f in findings], [])
        self.assertEqual(result["reopen"], ["T003"])
        self.assertEqual(result["append"], [])
        self.assertEqual(convergence.route_repairs(self.sources, [], [], []), {"action": "none"})

    def test_constitution_repairs_precede_other_critical_findings(self):
        findings = [gap("FR-001", "format", "CRITICAL"), gap("constitution:III", "coverage", "CRITICAL")]
        result = convergence.route_repairs(self.sources, findings, [match(f) for f in findings], [])
        self.assertEqual([item["source"] for item in result["append"]], ["constitution:III", "FR-001"])

    def test_ambiguous_missing_or_stale_matches_stop_all_repairs(self):
        findings = [self.original, self.follow_up]
        for candidates in ([], [match(self.follow_up, "T002", "T003")], [match(self.follow_up, "T999")],
                           [match(gap("FR-002", "preserve-accents"), "T003")]):
            with self.subTest(candidates=candidates):
                matches = [match(self.original, "T001"), *candidates]
                self.assertEqual(convergence.route_repairs(self.sources, findings, matches, []),
                                 {"action": "investigate"})
        findings.append(dict(gap("FR-002", "rename"), in_scope=False))
        self.assertEqual(convergence.route_repairs(self.sources, findings, [], []), {"action": "reopen_gates"})

    def test_invalid_repair_inputs_never_generate_work(self):
        finding = self.original
        for findings, matches, opened in (
            ([finding, finding], [match(finding)], []),
            ([finding], [match(finding), match(finding, "T001")], []),
            ([finding], [match(finding, "T001", "T001")], []),
            ([dict(finding, in_scope="false")], [], []),
            ([dict(finding, severity="unknown")], [], []),
            ([dict(finding, source="FR-999")], [], []),
            ([dict(finding, outcome="")], [], []),
            ([finding], [], ["T999"]),
        ):
            with self.subTest(findings=findings, matches=matches), self.assertRaises(ValueError):
                convergence.route_repairs(self.sources, findings, matches, opened)


def assessment(selection, checked, checks, scope):
    ordinal = selection["history"][-1]["ordinal"] + 1 if selection.get("history") else 1
    applicable = {name: {"environment": "local", "run": None, "attempt": None}
                  for name in selection["checks"]}
    results = {
        name: dict(applicable[name], snapshot=deepcopy(selection["snapshot"]), ordinal=ordinal,
                   scope=scope, outcome="success", reference="research.md#export-check")
        for name in checks
    }
    return {
        "operation": "assess", "selection": selection, "ordinal": ordinal,
        "current": deepcopy(selection["snapshot"]), "checked": list(checked),
        "open_tasks": [], "gaps": [], "matches": [], "applicable": applicable, "results": results,
    }


def final_assessment():
    selection = intermediate_request()
    selection["purpose"] = "final"
    return assessment(selection, OBLIGATIONS, selection["checks"], "full")


def pending_assessment(name, **change):
    request = final_assessment()
    request["selection"]["checks"].append(name)
    request["selection"]["inventory"]["FR-001"]["checks"].append(name)
    run = {"environment": "merge", "run": 123, "attempt": 1}
    request["applicable"][name] = run
    request["results"][name] = {**request["results"]["lint"], **run, "outcome": "pending", **change}
    return request


def required_checks():
    """The project's ruleset without its App pins, which a project may add."""
    policy = json.loads((ROOT / convergence.RULESET).read_text(encoding="utf-8"))
    for rule in policy["rules"]:
        for check in rule.get("parameters", {}).get("required_status_checks", []):
            check.pop("integration_id", None)
    return json.dumps(policy)


def working_rules(suite):
    return f"## This project's working rules\n\nFull suite: the check `{suite}`.\n"


class AssessmentTest(unittest.TestCase):
    def test_focused_success_never_finishes_even_with_every_key_and_check(self):
        selection = intermediate_request()
        selection["impact"]["affected"] = list(OBLIGATIONS)
        selection["inventory"]["T001"]["checks"] = ["lint"]
        result = convergence.assess(assessment(selection, OBLIGATIONS, selection["checks"], "full"))
        self.assertEqual(result["type"], "focused")
        self.assertFalse(result["eligible"])
        self.assertEqual(result["next"], "final")

    def test_reusing_a_completed_pass_ordinal_cannot_make_old_evidence_current(self):
        request = final_assessment()
        request["ordinal"] = request["selection"]["history"][-1]["ordinal"]
        for result in request["results"].values():
            result["ordinal"] = request["ordinal"]
        with self.assertRaises(ValueError):
            convergence.assess(request)

    def test_intervening_pass_missing_at_assessment_requires_full_evidence(self):
        request = assessment(intermediate_request(), OBLIGATIONS[:3], ["test:formats"], "focused")
        request["ordinal"] += 1
        result = convergence.assess(request)
        self.assertEqual(result["type"], "full")
        self.assertCountEqual(result["missing"], UNCHANGED)
        self.assertEqual(result["next"], "collect_evidence")

    def test_full_pass_requires_independent_current_coverage_and_completed_tasks(self):
        request = final_assessment()
        request["selection"]["sources"]["tasks"].append("T004")
        request["selection"]["inventory"]["T004"] = deepcopy(request["selection"]["inventory"]["T003"])
        result = convergence.assess(request)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["missing"], ["T004"])
        self.assertEqual(result["omitted"], ["T004"])
        self.assertEqual(result["next"], "collect_evidence")
        request["checked"].append("T004")
        request["open_tasks"] = ["T004"]
        result = convergence.assess(request)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["next"], "implement")
        request["open_tasks"] = []
        self.assertTrue(convergence.assess(request)["eligible"])

    def test_an_open_repair_blocks_completion_despite_complete_evidence(self):
        request = final_assessment()
        finding = gap("US2/AC1", "preserve-accents")
        request.update(gaps=[finding], matches=[match(finding, "T003")])
        result = convergence.assess(request)
        self.assertEqual((result["next"], result["eligible"]), ("repair", False))

    def test_mid_pass_change_or_stale_tested_inputs_block_completion(self):
        for field in ("head", "base", "tree", "approval", "inputs"):
            for location in ("current", "tested"):
                with self.subTest(field=field, location=location):
                    request = final_assessment()
                    snapshot = request["current"] if location == "current" else request["results"]["lint"]["snapshot"]
                    if field == "inputs":
                        snapshot[field]["config"] = "0" * 64
                    else:
                        snapshot[field] = "0" * 40
                    result = convergence.assess(request)
                    self.assertFalse(result["eligible"])
                    self.assertEqual(result["next"], "restart" if location == "current" else "collect_evidence")

    def test_every_incomplete_outcome_is_distinct_from_failure(self):
        for outcome in ("failure", "skipped", "cancelled", "pending", "unavailable", "missing"):
            with self.subTest(outcome=outcome):
                request = final_assessment()
                name = "lint" if outcome == "failure" else "test:filenames"
                if outcome == "missing":
                    del request["results"][name]
                else:
                    request["results"][name]["outcome"] = outcome
                result = convergence.assess(request)
                self.assertFalse(result["eligible"])
                self.assertEqual(result["checks"][name], outcome)
                self.assertEqual(result["failed"], [name] if outcome == "failure" else [])
                self.assertEqual(result["next"], "investigate" if outcome == "failure" else "collect_evidence")
                self.assertEqual(result["repairs"], {"action": "none"})

    def test_a_pass_finishes_while_a_check_that_the_merge_requires_still_runs(self):
        """#480: converge waited for CI, although the merge waits for it, too."""
        ruleset = required_checks()
        instructions = working_rules("Project checks")
        for expected, name, change, policy in (
                ("eligible", "Project checks", {}, ruleset),
                ("investigate", "Project checks", {"outcome": "failure"}, ruleset),
                ("collect_evidence", "Project checks", {"outcome": "cancelled"}, ruleset),
                ("collect_evidence", "Project checks", {"attempt": 2}, ruleset),
                ("collect_evidence", "Project checks", {}, ruleset.replace('"active"', '"disabled"')),
                ("collect_evidence", "Project checks", {}, ruleset.replace('"branch"', '"tag"')),
                ("collect_evidence", "Project checks", {}, ruleset.replace('"~DEFAULT_BRANCH"', '"refs/heads/other"')),
                ("collect_evidence", "Project checks", {}, ruleset.replace('"exclude": []',
                                                                          '"exclude": ["~DEFAULT_BRANCH"]')),
                ("collect_evidence", "Project checks", {}, "")):
            with self.subTest(expected=expected, change=change, policy=policy[:160]):
                request = pending_assessment(name, **change)
                result = convergence.assess(request, convergence.awaited_check(policy, instructions))
                self.assertEqual((result["next"], result["eligible"]), (expected, expected == "eligible"))
        name = "Project checks"
        request = pending_assessment(name)
        request["applicable"][name] = {"environment": "local", "run": None, "attempt": None}
        request["results"][name].update(request["applicable"][name])
        self.assertFalse(convergence.assess(request, convergence.awaited_check(ruleset, instructions))["eligible"])

    def test_only_the_awaited_pending_check_needs_no_run(self):
        """#498: naming the run took a second push, which cancelled exactly that run."""
        ruleset = (ROOT / convergence.RULESET).read_text(encoding="utf-8")
        awaited = convergence.awaited_check(ruleset, working_rules("Project checks"))
        none, named = {"run": None, "attempt": None}, {"run": 123, "attempt": 1}
        for why, name, expected, result, outcome in (
                ("no run yet", "Project checks", none, none, "eligible"),
                ("the run is known", "Project checks", named, named, "eligible"),
                ("they disagree", "Project checks", none, named, "collect_evidence"),
                ("green", "Project checks", none, {**none, "outcome": "success"}, None),
                ("failed", "Project checks", none, {**none, "outcome": "failure"}, None),
                ("only half a run", "Project checks", none, {**none, "run": 123}, None),
                ("another environment", "Project checks", {**none, "environment": "queue"},
                 {**none, "environment": "queue"}, None),
                ("another check", "Harness checks", none, none, None)):
            with self.subTest(why):
                request = pending_assessment(name, **result)
                request["applicable"][name] = {**request["applicable"][name], **expected}
                if outcome:
                    self.assertEqual(convergence.assess(request, awaited)["next"], outcome)
                else:
                    self.assertRaises(ValueError, convergence.assess, request, awaited)

    def test_the_template_shows_a_declaration_that_counts(self):
        ruleset = required_checks()
        rules = (ROOT / convergence.WORKING_RULES).read_text(encoding="utf-8")
        _, marker, rest = rules.partition("<!-- Example, not a rule yet")
        if not marker:
            self.skipTest("this project replaced the example with its own rules")
        example = "## This project's working rules\n\n" + marker + rest.split("\n-->")[0] + "\n-->\n"
        self.assertIsNone(convergence.awaited_check(ruleset, example), "an example is no declaration")
        shown = "".join(line for line in example.splitlines(True) if "<!-- Example" not in line).replace("\n-->", "\n")
        self.assertEqual(convergence.awaited_check(ruleset, shown), "Project checks")
        self.assertEqual(convergence.awaited_check(ruleset, working_rules("Project checks")), "Project checks")

    def test_no_pending_proof_without_one_declared_required_full_suite(self):
        ruleset = required_checks()
        instructions = working_rules("Project checks")
        for name, text in (
                ("Harness checks", instructions),
                ("SDD gates", working_rules("SDD gates")),
                ("Unit tests", working_rules("Unit tests")),
                ("Project checks", ""),
                ("Project checks", instructions.replace("Full suite:", "Document the policy: Full suite:")),
                ("Project checks", instructions.replace("Full suite:", "<!-- Full suite:") + "-->\n"),
                ("Project checks", instructions.replace("Full suite:", "```md\nFull suite:") + "```\n"),
                ("Project checks", instructions + "Full suite: the check `Harness checks`.\n"),
                ("Project checks", instructions.replace("working rules", "other rules"))):
            with self.subTest(name=name, instructions=text):
                result = convergence.assess(pending_assessment(name), convergence.awaited_check(ruleset, text))
                self.assertEqual(result["next"], "collect_evidence")

    def test_pending_proof_requires_the_full_suite_to_have_no_provider_pin(self):
        name = "Project checks"
        ruleset = json.loads(required_checks())
        for pinned, eligible in ((name, False), ("Harness checks", True)):
            with self.subTest(pinned=pinned):
                policy = deepcopy(ruleset)
                checks = next(rule["parameters"]["required_status_checks"] for rule in policy["rules"]
                              if rule["type"] == "required_status_checks")
                next(check for check in checks if check["context"] == pinned)["integration_id"] = 123
                awaited = convergence.awaited_check(json.dumps(policy), working_rules(name))
                result = convergence.assess(pending_assessment(name), awaited)
                self.assertEqual(result["next"], "eligible" if eligible else "collect_evidence")

    def test_superseded_narrow_or_wrong_environment_evidence_cannot_substitute(self):
        request = final_assessment()
        expected = {"environment": "pr_head", "run": 123, "attempt": 2}
        request["applicable"]["lint"] = expected
        lint = request["results"]["lint"]
        lint.update(expected)
        self.assertTrue(convergence.assess(request)["eligible"])
        for field, value in (("attempt", 1), ("run", 122), ("scope", "focused"), ("ordinal", 1),
                             ("environment", "merge"), ("environment", "queue")):
            with self.subTest(field=field, value=value):
                stale = deepcopy(request)
                stale["results"]["lint"][field] = value
                result = convergence.assess(stale)
                self.assertFalse(result["eligible"])
                self.assertEqual(result["checks"]["lint"], "stale")
        lint.update(environment="local", run=None, attempt=None)
        self.assertFalse(convergence.assess(request)["eligible"])
        lint["environment"] = "restored"
        self.assertFalse(convergence.assess(request)["eligible"])

    def test_malformed_or_inconsistent_evidence_is_not_a_valid_assessment(self):
        for field, value in (("attempt", True), ("scope", "draft"), ("reference", ""),
                             ("environment", "unknown"), ("outcome", "ok"), ("ordinal", True)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                request = final_assessment()
                request["results"]["lint"][field] = value
                convergence.assess(request)
        for field in ("results", "applicable"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                request = final_assessment()
                request[field]["unknown"] = request[field]["lint"]
                convergence.assess(request)
        request = final_assessment()
        del request["applicable"]["lint"]
        with self.assertRaises(ValueError):
            convergence.assess(request)
        for key in ("FR-001", "T999"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                request = final_assessment()
                request["checked"].append(key)
                convergence.assess(request)

    def test_cli_recomputes_final_coverage_without_trusting_or_echoing_claims(self):
        request = final_assessment()
        request["results"]["lint"]["reference"] = "private-reference"
        for invalid in (False, True):
            if invalid:
                request["eligible"] = True
            result = subprocess.run([sys.executable, convergence.__file__], input=json.dumps(request),
                                    text=True, capture_output=True, timeout=5)
            self.assertNotIn("private-reference", result.stdout + result.stderr)
            if invalid:
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["next"], "eligible")


class ConvergenceWrapperTest(unittest.TestCase):
    def setUp(self):
        self.rules = " ".join(wrapper("converge")[0].split())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(chdir(tmp.name))
        subprocess.run(["git", "init", "-q"], check=True, capture_output=True)
        gate_script = copy_gate_extension(Path(tmp.name), ROOT / "tooling/speckit/extensions/agentic")
        self.enterContext(patch.object(gates, "__file__", str(gate_script)))
        subprocess.run(["git", "config", "user.name", "Fixture"], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "fixture@example.com"], check=True, capture_output=True)
        subprocess.run(["git", "add", "tooling/speckit/extensions/agentic"], check=True, capture_output=True)
        subprocess.run(["git", "commit", "-qm", "Fixture checkout"], check=True, capture_output=True)
        self.enterContext(patch.object(gate_cli, "__file__", str(gate_script)))
        self.feature = Path(tmp.name) / "042-exports"
        self.gate("init")
        self.tasks = self.feature / "tasks.md"
        self.tasks.write_text(TASKS, encoding="utf-8")
        self.gate("set", "clarify=passed", "plan=done", "tasks=done", "analyze=passed",
                  "approval=approved", "approved_by=reviewer", "implement=done", "converge=in-progress")

    def gate(self, command, *args, expected=0):
        code, output = run_gate(command, "--feature-dir", str(self.feature), *args)
        self.assertEqual(code, expected, output)
        return output.strip()

    def transition(self, template, **values):
        self.assertIn(f"`gates.py set {template}`", self.rules)
        for key, value in values.items():
            template = template.replace(f"<{key}>", str(value))
        self.gate("set", *template.split())

    def test_fifth_recurring_gap_stops_before_repair_until_explicit_restart(self):
        update = "converge_passes=<n> converge_gap_passes=<g>"
        count = self.rules.index(f"`gates.py set {update}`")
        limit = self.rules.index("`gates.py converge-limit`", count)
        self.assertLess(limit, self.rules.index("**Apply repairs.**"))
        self.assertIn("A routine `@copilot continue` is not an answer", self.rules)
        self.gate("set", "converge_passes=7")
        request = final_assessment()
        finding = gap("US2/AC1", "preserve-accents")
        request.update(gaps=[finding], matches=[match(finding, "T003")])
        for attempt in range(1, 6):
            self.gate("converge-limit")
            request["ordinal"] = int(self.gate("get", "converge_passes")) + 1
            for check in request["results"].values():
                check["ordinal"] = request["ordinal"]
            result = convergence.assess(request)
            self.assertEqual(result["repairs"]["reopen"], ["T003"])
            self.assertEqual(result["repairs"]["append"], [])
            self.transition(update, n=request["ordinal"], g=int(self.gate("get", "converge_gap_passes")) + 1)
            if attempt < 5:
                self.gate("converge-limit")
                self.transition("implement=in-progress")
                self.tasks.write_text(TASKS.replace("[X] T003", "[ ] T003"), encoding="utf-8")
                self.gate("log", f"paused in converge after pass {request['ordinal']}: repair")
                self.gate("log", "resumed: T003")
                self.assertEqual(gates.task_progress(self.feature)["next"], "T003")
                self.tasks.write_text(TASKS, encoding="utf-8")
                self.gate("set", "implement=done")
        self.gate("converge-limit", expected=1)
        self.transition("awaiting=human")
        self.gate("log", "resumed: converge")
        self.gate("converge-limit", expected=1)
        self.assertEqual(self.gate("get", "implement"), "done")
        self.assertEqual(self.tasks.read_text(encoding="utf-8"), TASKS)
        self.gate("log", "Q1: A — explicit human restart")
        self.transition("converge_gap_passes=0 awaiting=agent")
        self.gate("converge-limit")
        self.assertEqual(self.gate("get", "converge_passes"), "12")
