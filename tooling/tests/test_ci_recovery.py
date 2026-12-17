import json
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling/ci"))

import ci_recovery  # noqa: E402

ENABLED = {"AGENTIC_WORKFLOWS": "on", "SDD_AUTO_FIX_CI": "on"}


class StateTest(unittest.TestCase):
    def setUp(self):
        self.state = ci_recovery.State(repo_id=18, number=7, comment_id=90, edits=1)
        self.settings = ci_recovery.parse_settings(ENABLED)
        self.action = ci_recovery.Action("retry", 42, "a" * 40, "b" * 40, 101, 1, (19,), 55,
                                         "2026-12-10T11:00:00Z")

    def test_signature_covers_visible_body_history_and_all_identity_fields(self):
        state = self.state.reserve(self.action, self.settings)
        text = state.render("Retry pending", b"test key")
        read = ci_recovery.read_state
        self.assertEqual(read(text, b"test key", 18, 7, 90, 2), state)
        for binding in ((99, 7, 90, 2), (18, 8, 90, 2), (18, 7, 91, 2), (18, 7, 90, 3)):
            with self.subTest(binding=binding), self.assertRaises(ci_recovery.Ineligible):
                read(text, b"test key", *binding)
        for forged in (text.replace("pending", "passed"), text + "\n" + text, text[:-4], ""):
            with self.assertRaises(ci_recovery.Ineligible):
                read(forged, b"test key", 18, 7, 90, 2)
        for wrong in (b"", b"wrong"):
            with self.assertRaises(ci_recovery.Ineligible):
                read(text, wrong, 18, 7, 90, 2)

    def test_unconfirmed_action_is_never_replayed_or_displaced(self):
        reserved = self.state.reserve(self.action, self.settings)
        with self.assertRaises(ci_recovery.Ineligible):
            reserved.reserve(replace(self.action, revision="c" * 40), self.settings)
        confirmed = reserved.confirm(101)
        with self.assertRaises(ci_recovery.Ineligible):
            confirmed.reserve(replace(self.action, attempt=2, run_id=102), self.settings)
        with self.assertRaises(ci_recovery.Ineligible):
            confirmed.confirm(102)

    def test_lifetime_limits_survive_new_heads_and_changed_settings(self):
        state = self.state
        for n in range(4):
            revision = str(n) * 40
            action = replace(self.action, head=revision, revision=revision, run_id=100 + n)
            state = state.reserve(action, self.settings).confirm(100 + n)
            if n < 3:
                repair = replace(action, kind="repair", attempt=2)
                state = state.reserve(repair, self.settings).confirm(200 + n)
                with self.assertRaises(ci_recovery.Ineligible):
                    state.reserve(replace(repair, attempt=3), self.settings)
        for action in (self.action, replace(self.action, kind="repair", attempt=2)):
            with self.assertRaises(ci_recovery.Ineligible):
                state.reserve(action, self.settings)
        manual = replace(self.action, kind="repair", attempt=2)
        first = self.state.reserve(manual, self.settings).confirm(111)
        with self.assertRaises(ci_recovery.Ineligible):
            first.reserve(replace(manual, revision="d" * 40), ci_recovery.Settings(1, 1))
        for settings, action in ((ci_recovery.Settings(0, 0), self.action),
                                 (ci_recovery.Settings(1, 0), manual),
                                 (self.settings, replace(manual, attempt=1))):
            with self.assertRaises(ci_recovery.Ineligible):
                self.state.reserve(action, settings)


class StopTest(unittest.TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.start = "2026-12-10T11:00:00Z"
        self.settings = ci_recovery.Settings(1, 1)
        self.state = ci_recovery.State(18, 7, 90, 1)
        self.action = ci_recovery.Action("retry", 42, self.head, self.head, 101, 1, (19,), 55, self.start)

    def test_request_age_and_missing_evidence_are_bounded_at_twenty_minutes(self):
        pending = self.state.reserve(self.action, self.settings).confirm(101)
        waiting = pending.wait_for(self.head, "retry", "2026-12-10T11:19:59Z")
        self.assertEqual(waiting.deadline.since, self.start)
        self.assertEqual(waiting.actions, pending.actions)
        for state, stage in ((waiting, "retry"), (self.state.wait_for(self.head, "evidence", self.start), "evidence")):
            restored = ci_recovery.read_state(state.render("waiting", b"test"), b"test", 18, 7, 90, state.edits)
            self.assertEqual(restored.wait_for(self.head, stage, "2026-12-10T11:19:59Z"), restored)
            with self.assertRaises(ci_recovery.Ineligible) as error:
                restored.wait_for(self.head, stage, "2026-12-10T11:20:00Z")
            self.assertEqual(error.exception.stop, ci_recovery.Stop.NO_START)

    def test_running_work_keeps_original_start_and_stops_without_cancellation_at_two_hours(self):
        pending = self.state.reserve(self.action, self.settings).confirm(101)
        running = pending.wait_for(self.head, "retry", "2026-12-10T11:21:00Z", started_at="2026-12-10T11:10:00Z")
        self.assertEqual(running.wait_for(self.head, "retry", "2026-12-10T13:09:59Z", running=True), running)
        with self.assertRaises(ci_recovery.Ineligible) as error:
            running.wait_for(self.head, "retry", "2026-12-10T13:10:00Z", running=True)
        self.assertEqual(error.exception.stop, ci_recovery.Stop.TIMEOUT)
        self.assertIn("do not cancel", error.exception.stop.remedy.lower())
        self.assertEqual(running.actions, pending.actions)

    def test_earlier_revision_and_completed_stage_do_not_age_a_new_wait(self):
        pending = self.state.wait_for(self.head, "evidence", self.start)
        later = "2026-12-11T11:00:00Z"
        self.assertEqual(pending.wait_for("b" * 40, "evidence", later).deadline.since, later)
        self.assertEqual(pending.wait_for(self.head, "review", later).deadline.since, later)
        with self.assertRaises(ci_recovery.Ineligible):
            pending.wait_for(self.head, "evidence", self.start, started_at=later)

    def test_uncertain_receipt_no_progress_and_exhausted_budget_are_immediate(self):
        repair = replace(self.action, kind="repair", attempt=2, failures=("f" * 64,))
        pending = self.state.reserve(repair, self.settings)
        with self.assertRaises(ci_recovery.Ineligible) as error:
            pending.wait_for(self.head, "repair", self.start)
        self.assertEqual(error.exception.stop, ci_recovery.Stop.UNCERTAIN)
        confirmed = pending.confirm(202)
        with self.assertRaises(ci_recovery.Ineligible) as error:
            confirmed.check_repair_progress(self.head, 56)
        self.assertEqual(error.exception.stop, ci_recovery.Stop.NO_PROGRESS)
        changed = replace(repair, revision="b" * 40, head="b" * 40)
        for settings, reason in ((self.settings, ci_recovery.Stop.BUDGET),
                                 (ci_recovery.Settings(1, 3), ci_recovery.Stop.NO_PROGRESS)):
            with self.assertRaises(ci_recovery.Ineligible) as error:
                confirmed.reserve(changed, settings)
            self.assertEqual(error.exception.stop, reason)
        self.assertEqual(len(confirmed.actions), 1)

    def test_open_design_gate_and_missing_runner_have_specific_manual_remedies(self):
        with self.assertRaises(ci_recovery.Ineligible) as error:
            ci_recovery.approved_feature("042-x", 42, "Closes #42", "---\nawaiting: human\n---\n",
                                         "- [X] T001 done", "---\nstatus: open\n---\n")
        self.assertEqual(error.exception.stop, ci_recovery.Stop.DESIGN)
        self.assertIn("human", error.exception.stop.remedy.lower())
        job = ci_recovery.Job(1, 2, "Build", "failure", 0, ("Compile",), False)
        evidence = ci_recovery.Evidence(42, 101, 11, self.head, ((job,),), (job,))
        with self.assertRaises(ci_recovery.Ineligible) as error:
            ci_recovery.retry_disposition(ci_recovery.Workflow("head", {"Build": {"Build": ("Compile",)}}), evidence)
        self.assertEqual(error.exception.stop, ci_recovery.Stop.RUNNER)
        self.assertIn("runner", error.exception.stop.remedy.lower())


class SettingsTest(unittest.TestCase):
    def test_only_explicit_dual_opt_in_enables_recovery(self):
        self.assertIsNone(ci_recovery.parse_settings({}))
        for switch in ENABLED:
            for value in ("", "off", "true", "1", "yes", "on "):
                with self.subTest(switch=switch, value=value):
                    env = {**ENABLED, switch: value, "SDD_AUTO_CONTINUE": "on", "SDD_CI_RETRIES": "invalid"}
                    self.assertIsNone(ci_recovery.parse_settings(env))

    def test_continuation_does_not_control_recovery_or_its_defaults(self):
        for env in (ENABLED, dict(ENABLED, SDD_AUTO_CONTINUE="off", SDD_CI_RETRIES=""),
                    dict(ENABLED, SDD_AUTO_CONTINUE="on", SDD_CI_FIX_ROUNDS="")):
            with self.subTest(env=env):
                settings = ci_recovery.parse_settings(env)
                self.assertEqual((settings.retries, settings.repairs), (1, 3))

    def test_zero_retries_cannot_skip_directly_to_repairs(self):
        for retries, repairs, expected in (("0", "3", (0, 0)), ("1", "0", (1, 0)), ("1", "2", (1, 2))):
            with self.subTest(retries=retries, repairs=repairs):
                settings = ci_recovery.parse_settings(dict(ENABLED, SDD_CI_RETRIES=retries, SDD_CI_FIX_ROUNDS=repairs))
                self.assertEqual((settings.retries, settings.repairs), expected)

    def test_malformed_limits_block_instead_of_falling_back_or_echoing_input(self):
        for name, excessive in (("SDD_CI_RETRIES", "2"), ("SDD_CI_FIX_ROUNDS", "4")):
            for value in (excessive, "-1", "+1", "01", " 1", "1\n", "1.0", "unexpected-text"):
                with self.subTest(name=name, value=value):
                    with self.assertRaisesRegex(ValueError, name) as error:
                        ci_recovery.parse_settings({**ENABLED, name: value})
                    self.assertNotIn("unexpected-text", str(error.exception))


class PolicyTest(unittest.TestCase):
    def setUp(self):
        self.project = {
            "path": ".github/workflows/project.yml", "target": "merge",
            "required": {
                "Required summary": {"Integration (Windows)": ["Run integration tests"],
                                     "Integration (Linux)": ["Run integration tests"]},
                "Build": {"Build": ["Compile"]},
            },
        }
        self.example = json.dumps({"workflows": [self.project]})

    def test_documented_policy_distinguishes_contributors_from_direct_jobs(self):
        policy = ci_recovery.parse_policy(self.example)
        workflow = policy[".github/workflows/project.yml"]
        self.assertEqual(workflow.target, "merge")
        self.assertEqual(workflow.required["Build"], {"Build": ("Compile",)})
        self.assertEqual(workflow.required["Required summary"], {
            "Integration (Windows)": ("Run integration tests",),
            "Integration (Linux)": ("Run integration tests",),
        })

    def test_setup_example_parses_as_the_same_offline_replay_policy(self):
        setup = (ROOT / "docs/setup.md").read_text(encoding="utf-8")
        section = setup.split("### Automatic CI recovery\n", 1)[1].split("\n### ", 1)[0]
        sample = section.split("```json\n", 1)[1].split("\n```", 1)[0]
        self.assertEqual(ci_recovery.parse_policy(sample), ci_recovery.parse_policy(self.example))

    def test_multiple_workflows_match_only_the_exact_file_not_display_names(self):
        path = ".github/workflows/custom backend.yaml"
        other = {"path": path, "target": "head", "required": {"Unit": {"Unit": ["Build", "Run tests"]}}}
        policy = ci_recovery.parse_policy(json.dumps({"workflows": [self.project, other]}))
        self.assertEqual(policy[path].target, "head")
        self.assertNotIn("CI", policy)
        self.assertNotIn("custom backend.yaml", policy)

    def test_invalid_document_or_duplicate_json_keys_cannot_silently_override_policy(self):
        for text in ("{", "null", "[]", "{}", '{"workflows":[]}', '{"workflows":[null]}',
                     self.example.replace('"workflows":', '"extra": true, "workflows":'),
                     self.example.replace('"workflows":', '"workflows": [], "workflows":'),
                     self.example.replace('"target":', '"target": "head", "target":'),
                     self.example.replace('"Build": ["Compile"]', '"Build": [], "Build": ["Compile"]')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                ci_recovery.parse_policy(text)

    def test_invalid_or_framework_workflow_rejects_the_whole_policy(self):
        for name in ("../checks.yml", "nested/ci.yml", "ci*.yml", "project.yml", "ci.yml@main",
                     "sdd-gates.yml", "sdd-spec-review.lock.yml", "sdd-review-triage.lock.yml",
                     "sdd-triage-sweep.yml", "assess-intake.lock.yml", "speckit-sync.yml",
                     "copilot-setup-steps.yml", "ci.yml\n", "ci.yml?x", "a\\b.yml"):
            other = dict(self.project, path=f".github/workflows/{name}", required={"Unit": {"Unit": ["Test"]}})
            with self.subTest(name=name), self.assertRaises(ValueError):
                ci_recovery.parse_policy(json.dumps({"workflows": [self.project, other]}))

    def test_require_literal_unambiguous_job_and_step_evidence(self):
        for required in (None, {}, {"Build": {}}, {"": {"Job": ["Test"]}},
                         {"Build": {"Job": []}}, {"Build": {"Job": "Test"}},
                         {"Build": {"Job": ["Test", "Test"]}}, {"Build": {"Job": [None]}},
                         {"Build": {"Job": [" test "]}}, {"Build": {"*": ["Test"]}},
                         {"Build": {"Job": ["Test\n@copilot"]}}, {"Build": {"Job": ["${{ inputs.step }}"]}},
                         {"Build": {"Build": ["Compile"], "Test": ["Run"]}},
                         {"A": {"Test": ["Run"]}, "B": {"Test": ["Run"]}},
                         {"A": {"B": ["Run"]}, "B": {"C": ["Run"]}}):
            with self.subTest(required=required), self.assertRaises(ValueError):
                ci_recovery.parse_policy(json.dumps({"workflows": [dict(self.project, required=required)]}))

    def test_wrong_event_override_target_or_path_is_not_accepted(self):
        for changes in ({"event": "push"}, {"target": "latest"}, {"target": []}, {"path": 42},
                        {"path": "project.yml"}, {"path": ".github/workflows/project.yml/../ci.yml"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ci_recovery.parse_policy(json.dumps({"workflows": [dict(self.project, **changes)]}))
