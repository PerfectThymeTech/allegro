import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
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


class GatesLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "specs" / "042-photo-albums"
        self.dir.mkdir(parents=True)
        (self.dir / "spec.md").write_text("# Spec\n", encoding="utf-8")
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
                         "Option A", "Conflict policy?"):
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
        self.assertEqual(self.refs('- "uses": actions/checkout@main\n'), ["actions/checkout@main"])
        self.assertEqual(self.refs(f"- 'uses': actions/checkout@{self.SHA} # v7.0.1\n"), [])
        flow = "- {uses: actions/checkout@main}\n"
        self.assertEqual(self.refs(flow), [flow.strip()])
        self.assertEqual(self.refs(f"- {{uses: actions/checkout@{self.SHA}}} # v7.0.1\n"),
                         [f"- {{uses: actions/checkout@{self.SHA}}} # v7.0.1"])
        self.assertEqual(self.refs("  # uses: actions/checkout@main\n"), [])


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
              "head": {"repo": repo, "sha": "abc123"}, "base": {"repo": repo}}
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

    def plan(self, pr=None, timeline=None, threads=None, runs=(), writers=("requester", "maintainer")):
        threads = [self.thread()] if threads is None else threads
        return triage_sweep.plan(pr or self.pr(), self.timeline() if timeline is None else timeline,
                                 lambda: threads, lambda: list(runs), lambda login: login in writers)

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

    def test_head_completion_routes_only_eligible_prs_and_skips_visible_dispatch(self):
        sha = "a" * 40
        head = {"repo": {"full_name": "octo/repo"}, "sha": sha}
        prs = [self.pr(head=head), self.pr(number=15, draft=True, head=head),
               self.pr(number=16, head=dict(head, repo={"full_name": "stranger/repo"})),
               self.pr(number=17, state="closed", head=head), self.pr(number=18)]
        responses = {
            ("api", "--paginate", "--slurp", f"repos/octo/repo/commits/{sha}/pulls?per_page=100"):
                json.dumps([prs]),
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
        gh.assert_called_once_with(["api", "repos/octo/repo/actions/runs/99", "--jq", ".created_at"])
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
            self.assertFalse(triage_sweep.wait_for_review(load, sleep, timeout=60, interval=20))
        self.assertEqual(budgets, [60, 34, 8])
        self.assertEqual(sleeps, [20, 20, 2])
        self.assertEqual(now, 160)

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

    def test_intakes_assign_the_profile_model_at_high_effort(self):
        for agent, intake in (("sdd-developer", "sdd-intake"), ("idea-assessor", "assess-intake")):
            with self.subTest(agent=agent):
                profile = (ROOT / f".github/agents/{agent}.agent.md").read_text(encoding="utf-8")
                model = re.search(r"\A---\n(?:.*\n)*?model:\s*(\S+)\n", profile).group(1)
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

    def snapshot(self, threads, locks=("2026-12-08T01:00:00Z",)):
        """Runs the thread snapshot step against fake `gh` responses and returns threads.json."""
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
                data = {"data": {"repository": {"pullRequest": {"comments": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}}}}}
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps(data), stderr="")

        script = self.block("python3 -I - <<'PY'\n", "\n      PY\n", 6)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "threads.json")
            env = {"GITHUB_REPOSITORY": "octo/repo", "PR": "14", "THREADS_JSON": str(out),
                   "TRUSTED_USERS": "Copilot copilot-pull-request-reviewer github-actions", "BLOCKED_USERS": ""}
            with patch.dict(os.environ, env), patch("subprocess.run", side_effect=gh), redirect_stdout(StringIO()):
                exec(compile(script, "snapshot", "exec"), {"__name__": "__main__"})
            return json.loads(out.read_text(encoding="utf-8"))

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

    def precheck(self, event, payload, review_comments=(), threads=(), locks=()):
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
    pulls: { listCommentsForReview: async () => fixtures.reviewComments },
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
        fixtures = {"event": event, "payload": payload, "reviewComments": list(review_comments), "threads": list(threads),
                    "locks": list(locks)}
        res = subprocess.run(["node", "-e", harness, json.dumps(fixtures)], capture_output=True, text=True,
                             encoding="utf-8", check=True)
        return json.loads(res.stdout)

    def test_precheck_runs_once_per_triage_reply(self):
        explain = {"body": "triage: explain option B", "createdAt": "2026-12-08T01:10:00Z", "author": {"__typename": "User", "login": "owner"}}
        thread = {"id": "A", "isResolved": False, "comments": {"pageInfo": {"hasNextPage": False}, "nodes": [
            {"body": "Bug.", "createdAt": "2026-12-08T00:50:00Z", "author": {"__typename": "Bot", "login": "copilot"}},
            {"body": "Escalated." + self.FOOTER, "createdAt": "2026-12-08T01:05:00Z", "author": {"__typename": "Bot", "login": "github-actions"}},
            explain]}}
        review = {"pull_request": {"number": 14}, "review": {"id": 7, "state": "commented", "user": {"type": "User"}}}
        out = self.precheck("pull_request_review", review, review_comments=[{"in_reply_to_id": 1}], threads=[thread])
        self.assertEqual(out["needs_triage"], "false")
        self.assertIn("only replies", out["info"][-1])
        out = self.precheck("pull_request_review_comment",
                            {"pull_request": {"number": 14}, "comment": {"body": explain["body"], "user": {"type": "User"}}},
                            threads=[thread])
        self.assertEqual(out["needs_triage"], "true", "the explain reply's own event starts triage")
        # A review with a new comment (not only replies) is still triaged.
        out = self.precheck("pull_request_review", review, review_comments=[{"in_reply_to_id": None}], threads=[thread])
        self.assertEqual(out["needs_triage"], "true")
        # Answered (linked) by the run that took the lock at 01:05, though asked after it: no second run.
        answer = {"body": "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER, "createdAt": "2026-12-08T01:20:00Z",
                  "author": {"__typename": "Bot", "login": "github-actions"}}
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], dict(explain, databaseId=9), answer]
        comment = {"pull_request": {"number": 14}, "comment": {"body": explain["body"], "user": {"type": "User"}}}
        out = self.precheck("pull_request_review_comment", comment, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")
        answer["body"] = "💬 **Explained:** ..." + self.FOOTER
        out = self.precheck("pull_request_review_comment", comment, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "true", "without the link the question may be unseen")
        # An older `triage: apply` superseded by the answered question stays superseded.
        apply = {"body": "triage: apply", "createdAt": "2026-12-08T01:08:00Z", "author": {"__typename": "User", "login": "owner"}}
        answer["body"] = "💬 **Explained** ([question](u#discussion_r9)): ..." + self.FOOTER
        thread["comments"]["nodes"] = [*thread["comments"]["nodes"][:2], apply, dict(explain, databaseId=9), answer]
        out = self.precheck("pull_request_review_comment", comment, threads=[thread], locks=["2026-12-08T01:05:00Z"])
        self.assertEqual(out["needs_triage"], "false")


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
