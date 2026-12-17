import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling/ci"))

import auto_continue  # noqa: E402
import ci_recovery as recovery  # noqa: E402
import ci_recovery_github as github  # noqa: E402
import triage_sweep  # noqa: E402

REPO = "org/project"
HEAD = "a" * 40
BRANCH = "copilot/feature"
START = "2026-12-10T10:00:00Z"
LATER = "2026-12-10T11:00:00Z"
GATES = """---
feature: 042-example
issue: 42
awaiting: agent
clarify: passed
plan: done
tasks: done
analyze: passed
approval: approved
approved_by: owner
implement: done
converge: converged
---
"""


def connection(nodes):
    return {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        repo = {"full_name": REPO, "id": 18}
        self.pr = {
            "number": 7, "state": "open", "draft": False, "labels": [], "changed_files": 2,
            "created_at": "2026-12-10T09:00:00Z", "body": "Closes #42", "requested_reviewers": [],
            "head": {"repo": repo.copy(), "ref": BRANCH, "sha": HEAD},
            "base": {"repo": repo.copy(), "ref": "main", "sha": "b" * 40},
        }
        self.files = [{"filename": f"specs/042-example/{name}.md", "status": "added"} for name in ("gates", "tasks")]
        self.blobs = {
            "gates": {"text": GATES, "isTruncated": False},
            "tasks": {"text": "- [X] T001 first\n- [x] T002 second\n", "isTruncated": False},
            "questions": {"text": "---\nstatus: answered\n---\n", "isTruncated": False},
            "pullRequest": {"headRefOid": HEAD, "closingIssuesReferences": {
                "nodes": [{"number": 42, "repository": {"nameWithOwner": REPO}}], "totalCount": 1}},
        }
        self.agent = {
            "id": 55, "event": "dynamic", "path": auto_continue.AGENT_PATH, "head_branch": BRANCH,
            "head_sha": "c" * 40, "head_repository": repo.copy(), "pull_requests": [{"number": 7}],
            "created_at": START, "status": "completed",
        }
        self.agents = [self.agent]
        self.triage = []
        self.spec_runs = []
        self.comments = []
        self.timeline = []
        self.threads = []
        self.thread_pages = []
        self.other_prs = []
        self.gh = Mock(side_effect=self.respond)
        self.api = github.GitHub(REPO, self.gh, triage_sweep)

    def respond(self, args, *, timeout):
        self.assertGreater(timeout, 0)
        self.assertLessEqual(timeout, 20)
        self.assertEqual(args[0], "api")
        if args[1] == "graphql":
            query = next(arg for arg in args if arg.startswith("query="))
            if "closingIssuesReferences" in query:
                self.assertIn(f"gates={HEAD}:specs/042-example/gates.md", args)
                data = {"repository": self.blobs}
            elif "reviewThreads" in query:
                threads = self.thread_pages.pop(0) if self.thread_pages else connection(self.threads)
                data = {"repository": {"pullRequest": {"reviewThreads": threads}}}
            elif "IssueComment" in query:
                self.assertIn("id=IC_401", args)
                data = {"node": self.source}
            else:
                self.fail("Unexpected GraphQL operation")
            return json.dumps({"data": data})
        path = next(arg for arg in args if arg.startswith("repos/")).removeprefix(f"repos/{REPO}/")
        if path == "pulls/7":
            return json.dumps(self.pr)
        if path == "collaborators/owner/permission":
            return json.dumps({"permission": "write"})
        if path == "collaborators/visitor/permission":
            return json.dumps({"permission": "read"})
        self.assertIn("--paginate", args)
        self.assertIn("--slurp", args)
        if path.startswith("actions/"):
            runs = self.triage if triage_sweep.TRIAGE_WORKFLOW in path else self.agents
            if "sdd-spec-review.lock.yml" in path:
                runs = self.spec_runs
            return json.dumps([{"workflow_runs": runs, "total_count": len(runs)}])
        items = {"pulls/7/files": self.files, "issues/7/timeline": self.timeline,
                 "issues/7/comments": self.comments, "pulls": [self.pr, *self.other_prs]}[path.split("?")[0]]
        return json.dumps([items])

    def test_current_approved_feature_does_not_require_session_start_sha_to_equal_head(self):
        snapshot = self.api.snapshot(7)
        self.assertEqual((snapshot.head, snapshot.issue, snapshot.agent_id), (HEAD, 42, 55))
        self.agent["pull_requests"] = []
        self.assertEqual(self.api.snapshot(7), snapshot)
        self.other_prs.append({"number": 9})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_stale_or_ambiguous_ownership_blocks_work(self):
        for changes in ({"head_branch": "copilot/other"}, {"event": "push"}, {"path": "dynamic/other"},
                        {"pull_requests": [{"number": 8}]}, {"head_repository": {"full_name": "else/repo"}},
                        {"status": "queued"}, {"status": "in_progress"}, {"id": None}, {"created_at": "unknown"},
                        {"created_at": "2026-12-09T10:00:00Z", "pull_requests": []}):
            self.agents = [dict(self.agent, **changes)]
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)
        self.agents = [dict(self.agent, status="in_progress", id=48), self.agent]
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_refresh_rechecks_permission_and_independent_linked_issue(self):
        self.api.snapshot(7)
        self.gh.side_effect = lambda args, timeout: (
            '{"permission":"read"}' if args[1].endswith("/permission") else self.respond(args, timeout=timeout))
        with self.assertRaisesRegex(recovery.Ineligible, "approver"):
            self.api.snapshot(7)
        self.gh.side_effect = self.respond
        self.blobs["pullRequest"]["closingIssuesReferences"]["nodes"][0]["number"] = 99
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_no_read_after_deadline(self):
        with self.assertRaisesRegex(recovery.Ineligible, "deadline"):
            github.GitHub(REPO, self.gh, triage_sweep, timeout=0).snapshot(7)
        self.gh.assert_not_called()

    def test_only_ready_same_repo_pr_without_review_or_human_gate(self):
        pr = self.pr
        for changes in ({"state": "closed"}, {"draft": True}, {"number": 8}, {"body": "Closes #43"},
                        {"head": dict(pr["head"], repo={"full_name": "fork/project"})},
                        {"head": dict(pr["head"], ref="feature")}, {"base": None},
                        {"requested_reviewers": [{"login": "copilot-pull-request-reviewer[bot]"}]},
                        *({"labels": [{"name": label}]} for label in
                          ("sdd:review-triage", "sdd:re-triage", "sdd:needs-input", "sdd:re-review"))):
            self.pr = dict(pr, **changes)
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)

    def test_approval_and_completion_must_be_unambiguous(self):
        for before, after in (("issue: 42", "issue: 43"), ("clarify: passed", "clarify: pending"),
                              ("analyze: passed", "analyze: pending"), ("approval: approved", "approval: pending"),
                              ("awaiting: agent", "awaiting: human"), ("implement: done", "implement: in-progress"),
                              ("converge: converged", "converge: in-progress"),
                              ("approved_by: owner", "approval: pending\napproval: approved\napproved_by: owner")):
            self.blobs["gates"]["text"] = GATES.replace(before, after)
            with self.subTest(after=after), self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)
        self.blobs["gates"]["text"] = GATES
        for tasks in ("", "- [ ] T001 open", "- [X] T001 done\n- [ ] T002 paused"):
            self.blobs["tasks"]["text"] = tasks
            with self.subTest(tasks=tasks), self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)
        self.blobs["tasks"]["text"] = "- [X] T001 done"
        for text in ("---\nstatus: open\n---\n", "broken"):
            self.blobs["questions"]["text"] = text
            with self.subTest(text=text), self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)

    def test_missing_files_stale_head_and_truncated_responses_fail_closed(self):
        self.pr["changed_files"] = 3
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.files.append({"filename": "specs/043-other/spec.md", "status": "modified"})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.files[-1]["filename"] = "README.md"
        self.blobs["pullRequest"]["headRefOid"] = "d" * 40
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.blobs["pullRequest"]["headRefOid"] = HEAD
        self.blobs["tasks"]["isTruncated"] = True
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_competing_work_including_manual_request_before_session_start(self):
        self.comments.append({"user": {"type": "User", "login": "owner"}, "created_at": LATER,
                              "body": "@copilot fix the failing test"})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.comments.clear()
        self.timeline.append({"event": "copilot_work_started", "created_at": LATER})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.timeline.clear()
        self.timeline.append({"event": "review_requested", "requested_reviewer": {"login": "Copilot"},
                              "created_at": LATER})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)
        self.timeline.clear()
        self.triage.append({"status": "queued", "display_title": "Review triage: PR #7"})
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_only_authorized_manual_requests_can_hold_the_recovery_slot(self):
        self.api.blocked.add("blocked")
        for login in ("visitor", "blocked"):
            self.comments.append({"user": {"type": "User", "login": login}, "created_at": LATER,
                                  "body": "@copilot fix CI"})
        self.assertEqual(self.api.snapshot(7).agent_id, 55)
        self.timeline.append({"event": "copilot_work_started", "created_at": LATER})
        with self.assertRaises(recovery.Pending):
            self.api.snapshot(7)

    def test_review_label_preserves_the_running_spec_review_clock(self):
        self.pr["labels"] = [{"name": "sdd:re-review"}]
        self.spec_runs = [{"status": "in_progress", "run_started_at": START, "pull_requests": [{"number": 7}]}]
        with self.assertRaises(recovery.Pending) as pending:
            self.api.snapshot(7)
        self.assertTrue(pending.exception.running)
        self.assertEqual(pending.exception.started_at, START)
        self.spec_runs[0]["pull_requests"] = [{"number": 8}]
        with self.assertRaises(recovery.Pending) as queued:
            self.api.snapshot(7)
        self.assertFalse(queued.exception.running)

    def test_completed_grouped_decision_requires_live_unedited_source(self):
        text = "triage: apply E11 @abcdef123456"
        self.timeline.append({"event": "commented", "id": 401, "node_id": "IC_401", "body": text,
                              "user": {"type": "User", "login": "owner"}, "created_at": START, "updated_at": START})
        self.source = {"databaseId": 401, "body": text, "createdAt": START, "lastEditedAt": None,
                       "isMinimized": False, "author": {"__typename": "User", "login": "owner"}}
        bot = {"login": "github-actions", "__typename": "Bot"}
        footer = "\n<!-- gh-aw-agentic-workflow: review, workflow_id: sdd-review-triage, run: x -->"
        audit = f"Decision E11: apply by `owner` ([source](https://github.com/{REPO}/pull/7#issuecomment-401))"
        self.threads = [{"id": "t", "isResolved": True, "comments": connection([
            {"databaseId": 11, "body": "review"},
            {"databaseId": 12, "author": bot, "createdAt": "2026-12-10T09:30:00Z",
             "body": "🙋 **Escalated:** Choose." + footer},
            {"databaseId": 13, "author": bot, "createdAt": LATER,
             "body": f"Applied in `fix(ci): test`.\n\n{audit}\n\nEvidence: passed at `{HEAD[:12]}`: test." + footer},
        ])}]
        with patch.object(triage_sweep, "gh_text", side_effect=AssertionError("unbounded transport")):
            self.assertEqual(self.api.snapshot(7).agent_id, 55)
            self.source["lastEditedAt"] = LATER
            with self.assertRaises(recovery.Ineligible):
                self.api.snapshot(7)

    def test_later_pages_with_an_open_thread_or_active_session_are_not_skipped(self):
        self.thread_pages = [{"nodes": [], "pageInfo": {"hasNextPage": True, "endCursor": "page2"}},
                             connection([{"id": "t", "isResolved": False, "comments": connection([])}])]
        with self.assertRaisesRegex(recovery.Ineligible, "review"):
            self.api.snapshot(7)
        self.assertFalse(self.thread_pages)
        self.gh.side_effect = lambda args, timeout: (
            json.dumps([{"total_count": 2, "workflow_runs": [self.agent]},
                        {"total_count": 2, "workflow_runs": [dict(self.agent, id=66, status="queued")]}])
            if any("/actions/runs?" in a for a in args) else self.respond(args, timeout=timeout))
        with self.assertRaises(recovery.Ineligible):
            self.api.snapshot(7)

    def test_malformed_or_incomplete_transport_is_not_an_empty_success(self):
        for reply in ("", "[]", "[{}]", '{"errors":[{}]}', '[{"workflow_runs":[],"total_count":1}]'):
            self.gh.side_effect = None
            self.gh.return_value = reply
            with self.subTest(reply=reply), self.assertRaises(recovery.Ineligible):
                self.api.pages("actions/runs?event=dynamic", "workflow_runs")
        self.gh.side_effect = subprocess.TimeoutExpired("gh", 20)
        with self.assertRaisesRegex(recovery.Ineligible, "unavailable"):
            self.api.snapshot(7)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = recovery.Snapshot(18, 7, BRANCH, HEAD, "b" * 40, "main", 42, "042-example", 55, "owner")
        self.agent = {"login": "github-actions[bot]", "type": "Bot"}
        self.editor = {"login": "github-actions", "__typename": "Bot"}
        self.comments, self.labels, self.events, self.edits = [], [], [], []
        self.include_creation = True
        self.writes = []
        self.action = recovery.Action("retry", 42, HEAD, HEAD, 101, 1, (201,), 55, LATER)
        self.api = github.GitHub(REPO, self.respond, triage_sweep)
        self.api.snapshot = Mock(return_value=self.snapshot)
        self.current = Mock(return_value=True)
        self.store = github.RecoveryStore(self.api, self.snapshot, b"fixture key", self.current)

    def respond(self, args, *, timeout):
        if args[1] == "graphql":
            edits = self.edits if self.include_creation else self.edits[:-1]
            history = connection(edits)
            history["totalCount"] = len(edits)
            node = {"fullDatabaseId": "90", "body": self.comments[0]["body"], "author": self.editor,
                    "includesCreatedEdit": self.include_creation, "userContentEdits": history}
            return json.dumps({"data": {"node": node}})
        path = next(a for a in args if a.startswith("repos/")).split("?")[0].removeprefix(f"repos/{REPO}/")
        if "--method" not in args:
            if path == "pulls/7":
                return json.dumps({"labels": self.labels, "number": 7, "state": "open", "draft": False,
                                   "head": {"sha": self.snapshot.head, "repo": {"id": 18, "full_name": REPO},
                                            "ref": BRANCH}})
            return json.dumps([{"issues/7/comments": self.comments, "issues/7/timeline": self.events}[path]])
        self.writes.append(path)
        if path == "issues/7/labels":
            self.assertIn("labels[]=sdd:ci-tracked", args)
            self.labels.append({"name": "sdd:ci-tracked"})
            self.events.append({"event": "labeled", "label": self.labels[0], "actor": self.agent})
            return json.dumps(self.labels)
        body = next(a for a in args if a.startswith("body="))[5:]
        if path == "issues/7/comments":
            self.comments.append({"id": 90, "node_id": "C_90", "user": self.agent, "body": body})
        else:
            self.assertEqual(path, "issues/comments/90")
            self.comments[0]["body"] = body
        self.edits.insert(0, {"id": str(len(self.edits)), "editor": self.editor, "deletedAt": None,
                              "editedAt": LATER})
        return json.dumps(self.comments[0])

    def test_one_owned_comment_across_competing_observers_and_confirmed_receipt(self):
        original = self.store.open()
        other = self.store.open()
        pending = self.store.reserve(original, self.action, recovery.Settings(1, 3))
        before = len(self.writes)
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(other, self.action, recovery.Settings(1, 3))
        self.assertEqual(len(self.writes), before)
        self.assertEqual(self.store.open(), pending)
        self.assertEqual(self.store.confirm(pending, 101), self.store.open())
        self.assertEqual(len(self.comments), 1)
        self.assertEqual(len(self.labels), 1)
        self.assertGreaterEqual(self.current.call_count, len(self.writes))

    def test_restoring_a_previously_valid_status_or_hiding_history_cannot_reset_spend(self):
        original = self.store.open()
        old = self.comments[0]["body"]
        self.store.reserve(original, self.action, recovery.Settings(1, 3))
        self.comments[0]["body"] = old
        with self.assertRaises(recovery.Ineligible):
            self.store.open()
        self.edits.pop(0)
        self.edits[0]["deletedAt"] = LATER
        with self.assertRaises(recovery.Ineligible):
            self.store.open()
        self.edits[0].update(deletedAt=None, editor={"login": "other", "__typename": "Bot"})
        with self.assertRaises(recovery.Ineligible):
            self.store.open()

    def test_receipt_can_be_recorded_when_the_requested_work_has_already_started(self):
        self.include_creation = False
        original = self.store.open()
        pending = self.store.reserve(original, self.action, recovery.Settings(1, 3))
        self.api.snapshot.side_effect = recovery.Ineligible("already working")
        self.current.return_value = False
        confirmed = self.store.confirm(pending, 101)
        self.assertEqual(confirmed.actions[-1].receipt, 101)
        self.assertEqual(self.store.open(), confirmed)
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(confirmed, replace(self.action, workflow_id=99), recovery.Settings(1, 3))

    def test_state_change_during_final_eligibility_read_cannot_authorize_work(self):
        original = self.store.open()

        def tamper():
            if len(self.edits) == 3:
                self.comments[0]["body"] += "unexpected"
            return True

        self.current.side_effect = tamper
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(original, self.action, recovery.Settings(1, 3))

    def test_missing_duplicate_or_removed_state_stops_instead_of_reinitializing(self):
        self.store.open()
        before = len(self.writes)
        self.comments.append(self.comments[0].copy())
        with self.assertRaises(recovery.Ineligible):
            self.store.open()
        self.comments.clear()
        with self.assertRaises(recovery.Ineligible):
            self.store.open()
        self.labels.clear()
        with self.assertRaises(recovery.Ineligible):
            self.store.open()
        self.assertEqual(len(self.writes), before)

    def test_head_change_or_evidence_change_invalidates_reservation(self):
        original = self.store.open()
        before = len(self.writes)
        self.api.snapshot.return_value = replace(self.snapshot, head="b" * 40)
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(original, self.action, recovery.Settings(1, 3))
        self.assertEqual(len(self.writes), before)
        self.api.snapshot.return_value = self.snapshot
        self.current.side_effect = [True, False]
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(original, self.action, recovery.Settings(1, 3))
        self.assertEqual(len(self.writes), before + 1)

    def test_lost_patch_response_does_not_authorize_a_second_request(self):
        original = self.store.open()

        def lost(args, *, timeout):
            result = self.respond(args, timeout=timeout)
            if "PATCH" in args:
                raise subprocess.TimeoutExpired("gh", 1)
            return result

        self.api.gh = lost
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(original, self.action, recovery.Settings(1, 3))
        before = len(self.writes)
        self.api.gh = self.respond
        with self.assertRaises(recovery.Ineligible):
            self.store.reserve(self.store.open(), self.action, recovery.Settings(1, 3))
        self.assertEqual(len(self.writes), before)


BASE = "b" * 40
MERGE = "c" * 40
PROJECT = ".github/workflows/custom backend.yml"


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = recovery.Snapshot(18, 7, BRANCH, HEAD, BASE, "main", 42, "042-example", 55, "owner")
        self.workflow = recovery.Workflow("merge", {"Required summary": {
            "Test (Windows)": ("Run tests",), "Test (Linux)": ("Run tests",)}, "Build": {"Build": ("Compile",)}})
        self.registered = {"id": 42, "path": PROJECT, "state": "active"}
        self.pr = {"number": 7, "head": {"sha": HEAD}, "base": {"sha": BASE}, "merge_commit_sha": MERGE}
        self.files = {"defaultBranchRef": {"target": {"oid": BASE}},
                      "trusted": {"oid": "f" * 40, "text": "name: Custom\nrun-name: sdd-ci-merge-${{ github.sha }}\n",
                                  "isTruncated": False},
                      "head": {"oid": "f" * 40}, "source": {"oid": "f" * 40}}
        self.parents = {"sha": MERGE, "parents": [{"sha": BASE}, {"sha": HEAD}]}
        self.original_merge = "6" * 40
        self.original_parents = {"sha": self.original_merge, "parents": [{"sha": "5" * 40}, {"sha": HEAD}]}
        self.original_file = {"type": "file", "path": PROJECT, "sha": "f" * 40}
        self.run = {"id": 101, "workflow_id": 42, "path": PROJECT, "head_branch": BRANCH, "head_sha": HEAD,
                    "event": "pull_request", "repository": {"id": 18}, "head_repository": {"id": 18},
                    "pull_requests": [{"number": 7}], "run_attempt": 1, "check_suite_id": 80,
                    "display_title": "sdd-ci-merge-" + MERGE, "status": "completed", "conclusion": "failure"}
        self.runs = [self.run]
        self.attempts = {1: self.run.copy()}
        self.jobs = {1: [self.job(1, "Test (Windows)", "failure"), self.job(2, "Test (Linux)", "success"),
                         self.job(3, "Required summary", "failure"), self.job(4, "Build", "success")]}
        self.checks = {HEAD: [self.check(j) for j in self.jobs[1][2:]], MERGE: []}
        self.api = github.GitHub(REPO, self.respond, triage_sweep)

    @staticmethod
    def job(job_id, name, result, attempt=1):
        return {"id": job_id, "name": name, "run_id": 101, "run_attempt": attempt, "head_sha": HEAD,
                "status": "completed", "conclusion": result, "runner_id": 11,
                "check_run_url": f"https://api.github.com/repos/{REPO}/check-runs/{job_id + 100}",
                "steps": [{"name": "Run tests", "status": "completed", "conclusion": result}]}

    @staticmethod
    def check(job):
        return {"name": job["name"], "databaseId": job["id"] + 100, "status": "COMPLETED",
                "conclusion": job["conclusion"].upper(), "isRequired": True,
                "checkSuite": {"databaseId": 80, "app": {"slug": "github-actions"}}}

    def rerun(self, result):
        self.run.update(run_attempt=2, conclusion=result)
        self.attempts[2] = self.run.copy()
        self.jobs[2] = [self.job(5, "Test (Windows)", result, 2), self.job(6, "Required summary", result, 2)]
        self.checks[HEAD][0] = self.check(self.jobs[2][1])

    def respond(self, args, *, timeout):
        self.assertNotIn("--method", args)
        if args[1] == "graphql":
            query = args[args.index("-f") + 1]
            if "defaultBranchRef" in query:
                self.assertIn(f"trusted={BASE}:{PROJECT}", args)
                self.assertIn(f"head={self.snapshot.head}:{PROJECT}", args)
                self.assertIn(f"source={self.pr['merge_commit_sha']}:{PROJECT}", args)
                return json.dumps({"data": {"repository": self.files}})
            self.assertIn("isRequired(pullRequestNumber:", query)
            self.assertIn("pr=7", args)
            sha = next(a[4:] for a in args if a.startswith("sha="))
            rollup = {"contexts": connection(self.checks[sha])} if self.checks[sha] else None
            return json.dumps({"data": {"repository": {"object": {"oid": sha, "statusCheckRollup": rollup}}}})
        path = next(a for a in args if a.startswith("repos/")).removeprefix(f"repos/{REPO}/")
        if path.startswith("actions/workflows/42/runs?"):
            self.assertIn("event=pull_request", path)
            self.assertIn("head_sha=" + self.snapshot.head, path)
            return json.dumps([{"total_count": len(self.runs), "workflow_runs": self.runs}])
        if path.startswith(f"actions/runs/{self.run['id']}/attempts/"):
            attempt = int(path.split("/")[4])
            if "/jobs?" in path:
                jobs = self.jobs[attempt]
                return json.dumps([{"total_count": len(jobs), "jobs": jobs}])
            return json.dumps(self.attempts[attempt])
        if path == f"git/commits/{self.original_merge}":
            return json.dumps(self.original_parents)
        if path == f"contents/.github/workflows/custom%20backend.yml?ref={self.original_merge}":
            return json.dumps(self.original_file)
        return json.dumps({"actions/workflows/custom%20backend.yml": self.registered, "pulls/7": self.pr,
                           "git/commits/" + self.parents["sha"]: self.parents,
                           f"actions/runs/{self.run['id']}": self.run}[path])

    def evidence(self):
        return self.api.evidence(self.snapshot, PROJECT, self.workflow, BASE)

    def test_labeled_workflow_is_joined_to_the_exact_job_not_its_summary(self):
        evidence = self.evidence()
        self.assertEqual(evidence.revision, MERGE)
        self.assertEqual((evidence.workflow_id, evidence.run_id, evidence.attempt), (42, 101, 1))
        self.assertEqual([j.name for j in evidence.failed], ["Test (Windows)"])
        self.workflow = replace(self.workflow, target="head")
        self.files["trusted"]["text"] = "name: Any project display name"
        self.attempts[1]["head_commit"] = {"id": MERGE}
        self.assertEqual(self.evidence().revision, HEAD)

    def test_wrong_event_repo_workflow_suite_or_pr_fails_closed(self):
        for changes in ({"event": "workflow_dispatch"}, {"event": "push"}, {"head_sha": MERGE},
                        {"path": ".github/workflows/other.yml"}, {"workflow_id": 999},
                        {"head_repository": {"id": 19}}, {"pull_requests": [{"number": 8}]},
                        {"head_branch": "copilot/other"}, {"check_suite_id": 90}, {"run_attempt": 0}):
            self.runs = [dict(self.run, **changes)]
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.evidence()

    def test_rejects_mismatched_or_ambiguous_required_check_and_job(self):
        check = self.checks[HEAD][0]
        for changes in ({"isRequired": False}, {"databaseId": 500}, {"conclusion": "SUCCESS"},
                        {"checkSuite": {"databaseId": 80, "app": {"slug": "other"}}},
                        {"checkSuite": {"databaseId": 81, "app": {"slug": "github-actions"}}}):
            self.checks[HEAD][0] = dict(check, **changes)
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.evidence()
        self.checks[HEAD][0] = check
        self.checks[HEAD].append(check)
        with self.assertRaises(recovery.Ineligible):
            self.evidence()
        self.checks[HEAD].pop()
        job = self.jobs[1][0]
        for changes in ({"run_id": 11}, {"run_attempt": 3}, {"head_sha": BASE}, {"name": "Test (Linux)"},
                        {"name": "Unrelated"}, {"conclusion": "success"}):
            self.jobs[1][0] = dict(job, **changes)
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.evidence()

    def test_stale_merge_parent_or_unreviewed_workflow_cannot_use_a_matching_title(self):
        for item, key, value in ((self.pr["base"], "sha", "d" * 40), (self.parents["parents"][0], "sha", HEAD),
                                 (self.pr, "merge_commit_sha", None), (self.files["head"], "oid", "1" * 40),
                                 (self.files["source"], "oid", "2" * 40), (self.registered, "state", "disabled_manually"),
                                 (self.files["defaultBranchRef"]["target"], "oid", HEAD),
                                 (self.files["trusted"], "text", "  run-name: sdd-ci-merge-${{ github.sha }}"),
                                 (self.files["trusted"], "isTruncated", True)):
            original, item[key] = item[key], value
            with self.subTest(key=key, value=value), self.assertRaises(recovery.Ineligible):
                self.evidence()
            item[key] = original
        self.rerun("success")
        self.attempts[1]["display_title"] = "sdd-ci-merge-" + BASE
        with self.assertRaises(recovery.Ineligible):
            self.evidence()

    def test_head_checkout_does_not_trust_a_different_merge_workflow(self):
        self.workflow = replace(self.workflow, target="head")
        self.files["source"]["oid"] = "7" * 40
        with self.assertRaisesRegex(recovery.Ineligible, "reviewed"):
            self.evidence()

    def test_head_checkout_requires_the_original_merge_workflow_after_base_drift(self):
        self.workflow = replace(self.workflow, target="head")
        self.run["display_title"] = "sdd-ci-merge-" + self.original_merge
        self.attempts[1] = dict(self.run, head_commit={"id": self.original_merge})
        self.rerun("failure")
        self.original_file["sha"] = "9" * 40
        with self.assertRaisesRegex(recovery.Ineligible, "original"):
            self.evidence()
        self.original_file["sha"] = self.files["trusted"]["oid"]
        self.assertEqual(self.evidence().revision, HEAD)
        self.original_parents["parents"][1]["sha"] = "8" * 40
        with self.assertRaises(recovery.Ineligible):
            self.evidence()

    def test_forged_historical_title_without_matching_source_identity_fails_closed(self):
        self.workflow = replace(self.workflow, target="head")
        self.run["display_title"] = "sdd-ci-merge-" + self.original_merge
        for head_commit in (None, {"id": None}, {"id": HEAD}, {"id": "7" * 40}):
            self.attempts[1] = dict(self.run, head_commit=head_commit)
            with self.subTest(head_commit=head_commit), self.assertRaises(recovery.Ineligible):
                self.evidence()
        self.attempts[1] = dict(self.run, head_commit={"id": self.original_merge})
        self.assertEqual(self.evidence().revision, HEAD)

    def test_head_commit_equal_to_pr_head_is_not_source_proof(self):
        self.workflow = replace(self.workflow, target="head")
        self.attempts[1]["head_commit"] = {"id": HEAD}
        self.files["trusted"]["text"] = "name: Ordinary CI"
        with self.assertRaises(recovery.Ineligible):
            self.evidence()
        self.files["trusted"]["text"] = "run-name: sdd-ci-merge-${{ github.sha }}"
        self.attempts[1]["display_title"] = "unbound"
        with self.assertRaises(recovery.Ineligible):
            self.evidence()

    def test_new_attempt_beats_prior_success_but_must_match_current_checks(self):
        self.rerun("failure")
        self.attempts[1]["conclusion"] = "success"
        for job in self.jobs[1]:
            job["conclusion"] = "success"
        self.assertEqual([j.id for j in self.evidence().failed], [5])
        self.checks[HEAD][0] = self.check(self.jobs[1][2])
        with self.assertRaises(recovery.Ineligible):
            self.evidence()
        self.run["status"] = "queued"
        with self.assertRaises(recovery.Pending):
            self.evidence()

    def test_ambiguous_runs_and_merge_status_shadowing_head_are_not_ignored(self):
        self.runs.append(dict(self.run, id=99))
        with self.assertRaises(recovery.Ineligible):
            self.evidence()
        self.runs.pop()
        self.workflow = replace(self.workflow, target="head")
        self.checks[MERGE] = [dict(self.checks[HEAD][0], databaseId=15, conclusion="SUCCESS")]
        with self.assertRaises(recovery.Ineligible):
            self.evidence()

    def test_new_attempt_mid_read_and_partial_manual_attempt_cannot_clear_a_failure(self):
        self.rerun("success")
        self.jobs[2].pop(0)
        with self.assertRaises(recovery.Ineligible):
            self.evidence()
        self.rerun("success")
        self.assertFalse(self.evidence().failed)
        self.api.gh = lambda args, timeout: (
            json.dumps(dict(self.run, run_attempt=3, status="queued", conclusion=None))
            if args[-1].endswith("actions/runs/101") else self.respond(args, timeout=timeout))
        with self.assertRaises(recovery.Ineligible):
            self.evidence()


class RetryTest(unittest.TestCase):
    """Use the actual evidence reader and authenticated store against two independent fake services."""

    def setUp(self):
        self.ci = EvidenceTest()
        self.ci.setUp()
        self.history = StoreTest()
        self.history.setUp()
        self.api = self.history.api
        self.api.evidence = self.ci.api.evidence
        self.api.gh = self.respond
        self.endpoints = []
        self.response = "HTTP/2.0 201 Created\r\n\r\n"
        self.settings = recovery.Settings(1, 3)
        self.enabled = Mock(return_value=True)

    def respond(self, args, *, timeout):
        if "--method" in args and any(arg.startswith(f"repos/{REPO}/actions/") for arg in args):
            self.assertEqual(args[args.index("--method") + 1], "POST")
            self.assertIn("--include", args)
            self.endpoints.append(next(arg for arg in args if arg.startswith("repos/")))
            if isinstance(self.response, Exception):
                raise self.response
            return self.response
        return self.history.respond(args, timeout=timeout)

    def reconcile(self):
        return github.reconcile_retry(self.api, self.ci.snapshot, {PROJECT: self.ci.workflow}, BASE,
                                      self.settings, b"fixture key", self.enabled, LATER)

    def test_duplicate_observations_wait_then_record_a_confirmed_pass_once(self):
        self.assertEqual(self.reconcile().outcome, "requested")
        before = len(self.history.writes)
        self.assertEqual(self.reconcile().outcome, "waiting")
        self.assertEqual(len(self.history.writes), before)
        self.ci.rerun("success")
        self.assertEqual(self.reconcile().outcome, "cleared")
        self.assertIn("passed", self.history.comments[0]["body"])
        self.assertEqual(self.reconcile().outcome, "cleared")
        self.assertEqual(len(self.history.writes), before + 1)
        self.assertEqual(self.endpoints, [f"repos/{REPO}/actions/jobs/1/rerun"])
        self.assertEqual(len(self.history.comments), 1)
        self.assertNotIn("@copilot", self.history.comments[0]["body"])

    def test_manual_retry_needs_no_automatic_spend(self):
        self.ci.rerun("failure")
        result = self.reconcile()
        self.assertEqual(result.outcome, "persistent")
        self.assertEqual(result.evidence.attempt, 2)
        self.ci.rerun("success")
        self.ci.jobs[1].append(self.ci.job(7, "Private optional job", "failure"))
        self.ci.jobs[2].append(self.ci.job(8, "Private optional job", "success", 2))
        self.assertEqual(self.reconcile().outcome, "cleared")
        status = self.history.comments[0]["body"].split("<!--")[0]
        for expected in ("runs/101/attempts/2", "runs/101/job/5", "Retries: 0/4", "Repairs: 0/3"):
            self.assertIn(expected, status)
        for excluded in ("job/1", "job/6", "job/8", "Private optional job", "Test (Windows)"):
            self.assertNotIn(excluded, status)
        self.assertFalse(self.history.store.open().actions)
        self.assertFalse(self.endpoints)

    def test_single_direct_job_does_not_rerun_a_failed_optional_sibling(self):
        self.ci.jobs[1][0]["conclusion"] = "success"
        self.ci.jobs[1][2]["conclusion"] = "success"
        self.ci.jobs[1][3]["conclusion"] = "failure"
        self.ci.checks[HEAD] = [self.ci.check(j) for j in self.ci.jobs[1][2:]]
        self.ci.jobs[1].append(self.ci.job(15, "Optional", "failure"))
        self.assertEqual(self.reconcile().outcome, "requested")
        self.assertEqual(self.endpoints, [f"repos/{REPO}/actions/jobs/4/rerun"])

    def test_all_passing_workflows_settle_in_one_observation(self):
        self.ci.rerun("success")
        first = self.ci.evidence()
        second = replace(first, workflow_id=43, run_id=102)
        store = self.history.store
        for item in (first, second):
            action = replace(self.history.action, workflow_id=item.workflow_id, run_id=item.run_id,
                             revision=item.revision, jobs=(1,))
            store.confirm(store.reserve(store.open(), action, self.settings), item.run_id)
        policy = {PROJECT: self.ci.workflow, "second.yml": self.ci.workflow}
        self.api.evidence = lambda snapshot, path, workflow, default: first if path == PROJECT else second

        def reconcile():
            return github.reconcile_retry(self.api, self.ci.snapshot, policy, BASE, self.settings,
                                          b"fixture key", self.enabled, LATER)

        self.assertEqual(reconcile().outcome, "cleared")
        state = store.open()
        self.assertEqual([a.completed for a in state.actions], [True, True])
        now = "2026-12-10T11:45:00Z"
        self.assertEqual(state.wait_for(HEAD, "retry", now).deadline.since, now)
        self.assertEqual(reconcile().outcome, "cleared")
        self.assertEqual(store.open(), state)
        self.assertFalse(self.endpoints)

    def test_multiple_mapped_roots_require_a_fully_covered_failed_set(self):
        self.ci.jobs[1][1]["conclusion"] = "failure"
        self.ci.jobs[1].append(self.ci.job(15, "Optional", "failure"))
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.endpoints)
        self.ci.jobs[1].pop()
        self.assertEqual(self.reconcile().outcome, "requested")
        self.assertEqual(self.endpoints, [f"repos/{REPO}/actions/runs/101/rerun-failed-jobs"])
        self.assertEqual(self.history.store.open().actions[0].jobs, (1, 2))

    def test_newer_unrelated_attempt_is_not_an_equivalent_retry(self):
        self.ci.rerun("failure")
        self.ci.jobs[2] = [self.ci.job(10, "Build", "success", 2)]
        self.ci.checks[HEAD] = [self.ci.check(self.ci.jobs[1][2]), self.ci.check(self.ci.jobs[2][0])]
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.endpoints)

    def test_no_writes_when_disabled_or_only_optional_jobs_fail(self):
        self.settings = None
        self.assertEqual(self.reconcile().outcome, "idle")
        self.settings = recovery.Settings(0, 0)
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.settings = recovery.Settings(1, 3)
        self.ci.jobs[1][0]["conclusion"] = self.ci.jobs[1][2]["conclusion"] = "success"
        self.ci.checks[HEAD][0] = self.ci.check(self.ci.jobs[1][2])
        self.ci.jobs[1].append(self.ci.job(15, "Optional", "failure"))
        self.assertEqual(self.reconcile().outcome, "idle")
        self.assertFalse(self.history.writes)
        self.assertFalse(self.endpoints)

    def test_lost_receipt_is_not_replayed_on_the_next_sweep(self):
        self.response = subprocess.TimeoutExpired("gh", 20)
        for _ in range(2):
            with self.assertRaises(recovery.Ineligible):
                self.reconcile()
        self.assertEqual(len(self.endpoints), 1)
        self.assertEqual(self.history.store.open().actions[0].receipt, 0)

    def test_non_created_response_is_not_a_receipt(self):
        self.response = "HTTP/2 403 Forbidden\r\n\r\n"
        with self.assertRaisesRegex(recovery.Ineligible, "not confirmed"):
            self.reconcile()
        self.assertEqual(self.history.store.open().actions[0].receipt, 0)

    def test_unrelated_historical_job_cannot_confirm_an_automatic_retry(self):
        self.reconcile()
        self.ci.rerun("success")
        self.ci.jobs[1][0] = self.ci.job(26, "Test (Windows)", "failure")
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertNotIn("passed", self.history.comments[0]["body"])

    def test_later_failure_after_a_passing_retry_is_not_persistent(self):
        self.ci.rerun("success")
        self.ci.run.update(run_attempt=3, conclusion="failure")
        self.ci.attempts[3] = self.ci.run.copy()
        self.ci.jobs[3] = [self.ci.job(7, "Test (Windows)", "failure", 3),
                           self.ci.job(8, "Required summary", "failure", 3)]
        self.ci.checks[HEAD][0] = self.ci.check(self.ci.jobs[3][1])
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.endpoints)

    def test_recheck_compares_attempt_before_submitting_a_reserved_job(self):
        def moved():
            if len(self.history.edits) == 3:
                self.ci.rerun("success")
            return True

        self.enabled.side_effect = moved
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.endpoints)
        self.assertEqual(self.history.store.open().actions[0].receipt, 0)

    def test_pending_attempt_or_unavailable_runner_never_spends_a_retry(self):
        self.ci.run["status"] = "in_progress"
        with self.assertRaises(recovery.Pending):
            self.reconcile()
        self.ci.run["status"] = "completed"
        self.ci.jobs[1][0]["runner_id"] = None
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.endpoints)


class RepairTest(unittest.TestCase):
    def setUp(self):
        self.retry = RetryTest()
        self.retry.setUp()
        self.ci = self.retry.ci
        self.ci.rerun("failure")
        self.api = self.retry.api
        self.actor = {"login": "maintainer", "id": 71, "type": "User"}
        self.api.relay = self.relay
        self.api.can_write = Mock(return_value=True)
        self.posts = []
        self.result = None

    def relay(self, args, *, timeout):
        self.assertGreater(timeout, 0)
        if args == ["api", "user"]:
            return json.dumps(self.actor)
        self.assertIn(f"repos/{REPO}/issues/7/comments", args)
        self.assertIn("POST", args)
        body = next(a for a in args if a.startswith("body="))[5:]
        self.posts.append(body)
        if isinstance(self.result, Exception):
            raise self.result
        return json.dumps(self.result or {"id": 901, "user": self.actor, "body": body,
                                          "issue_url": f"https://api.github.com/repos/{REPO}/issues/7"})

    def reconcile(self):
        return github.reconcile_repair(self.api, self.ci.snapshot, {PROJECT: self.ci.workflow}, BASE,
                                       self.retry.settings, b"fixture key", self.retry.enabled, LATER)

    def test_repair_names_only_verified_evidence_and_is_not_a_continuation(self):
        self.ci.jobs[2][0]["steps"][0]["log"] = "private text @someone"
        self.assertEqual(self.reconcile().outcome, "repair_requested")
        self.assertEqual(self.reconcile().outcome, "waiting")
        self.assertEqual(len(self.posts), 1)
        body = self.posts[0]
        for required in ("@copilot repair CI", "#42", HEAD, MERGE, "workflow 42", "runs/101/attempts/2",
                         "runs/101/job/5", "1 of 3", "root cause", "approved scope", "regression",
                         "never weaken", "human gates", "independent"):
            self.assertIn(required, body)
        for excluded in ("private text", "@someone", "runs/101/job/6", "@copilot continue", "sdd-auto-continue"):
            self.assertNotIn(excluded, body)
        self.assertFalse(self.retry.endpoints)
        self.assertEqual(self.retry.history.store.open().actions[-1].receipt, 901)

    def test_changed_unknown_or_mixed_step_and_runner_problems_never_use_credits(self):
        for attempt, changes in (
                (1, {"runner_id": None}), (2, {"runner_id": 0}), (2, {"steps": []}),
                (1, {"steps": [{"name": "Compile", "status": "completed", "conclusion": "failure"}]}),
                (2, {"steps": [{"name": "Set up runner", "status": "completed", "conclusion": "failure"}]}),
                (2, {"steps": [{"name": "Run tests", "status": "completed", "conclusion": "failure"},
                               {"name": "Cleanup", "status": "completed", "conclusion": "failure"}]}),
                (1, {"steps": [{"name": "Run tests", "status": "completed", "conclusion": "failure"},
                               {"name": "Run tests", "status": "completed", "conclusion": "success"}]})):
            job = self.ci.jobs[attempt][0]
            self.ci.jobs[attempt][0] = dict(job, **changes)
            with self.subTest(changes=changes), self.assertRaises(recovery.Ineligible):
                self.reconcile()
            self.ci.jobs[attempt][0] = job
        self.ci.jobs[1].append(self.ci.job(23, "Setup", "cancelled"))
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.posts)

    def test_two_partial_retries_do_not_hide_a_still_timed_out_job(self):
        self.ci.jobs[1].append(self.ci.job(99, "Runner setup", "timed_out"))
        self.ci.run["run_attempt"] = 3
        self.ci.attempts[3] = self.ci.run.copy()
        self.ci.jobs[3] = [self.ci.job(11, "Test (Windows)", "failure", 3),
                           self.ci.job(12, "Required summary", "failure", 3)]
        self.ci.checks[HEAD][0] = self.ci.check(self.ci.jobs[3][1])
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.posts)

    def test_unavailable_untrusted_or_revoked_writer_never_posts(self):
        self.api.relay = None
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.api.relay = self.relay
        self.actor["type"] = "Bot"
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.actor["type"] = "User"
        self.api.can_write.side_effect = [True, False]
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.posts)

    def test_two_different_configured_steps_are_not_a_persistent_cause(self):
        self.ci.workflow.required["Required summary"]["Test (Windows)"] = ("Compile", "Run tests")
        self.ci.jobs[1][0]["steps"][0]["name"] = "Compile"
        with self.assertRaisesRegex(recovery.Ineligible, "step changed"):
            self.reconcile()
        self.assertFalse(self.posts)

    def test_blocked_writer_is_rejected_before_using_relay_for_a_comment(self):
        self.api.blocked = {"maintainer"}
        del self.api.can_write
        with self.assertRaisesRegex(recovery.Ineligible, "trusted writer"):
            self.reconcile()
        self.assertFalse(self.posts)

    def test_lost_repair_response_is_not_replayed(self):
        self.result = subprocess.TimeoutExpired("gh", 3)
        for _ in range(2):
            with self.assertRaises(recovery.Ineligible):
                self.reconcile()
        self.assertEqual(len(self.posts), 1)
        self.assertEqual(self.retry.history.store.open().actions[-1].receipt, 0)

    def test_retry_only_policy_and_intervening_manual_work(self):
        self.retry.settings = recovery.Settings(1, 0)
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.retry.settings = recovery.Settings(1, 3)
        self.api.snapshot.side_effect = recovery.Ineligible("manual work")
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.posts)


FIX = "d" * 40
FIX_MERGE = "e" * 40


class VerificationTest(unittest.TestCase):
    def setUp(self):
        repair = RepairTest()
        repair.setUp()
        self.assertEqual(repair.reconcile().outcome, "repair_requested")
        self.history = repair.retry.history
        self.snapshot = replace(repair.ci.snapshot, head=FIX, agent_id=56)
        self.history.snapshot = self.snapshot
        self.api = repair.api
        self.api.snapshot.return_value = self.snapshot
        self.api.gh = self.respond
        self.api.relay = self.relay
        self.actor = repair.actor
        self.requests = []
        self.reviews = []
        self.active = []
        self.expected = [{"context": "Required summary", "integration_id": 15368}, {"context": "Build"}]
        self.classic = {"contexts": [], "checks": [], "enforcement_level": "off"}
        self.session = {"id": 56, "event": "dynamic", "path": auto_continue.AGENT_PATH, "head_branch": BRANCH,
                        "head_repository": {"id": 18}, "head_sha": HEAD, "status": "completed", "conclusion": "success",
                        "created_at": "2026-12-10T11:01:00Z", "updated_at": "2026-12-10T11:20:00Z"}
        self.comparison = {
            "status": "ahead", "merge_base_commit": {"sha": HEAD}, "total_commits": 1,
            "commits": [{"sha": FIX, "author": {"type": "Bot", "login": "copilot-swe-agent[bot]"},
                         "commit": {"committer": {"date": "2026-12-10T11:15:00Z"}, "verification": {"verified": True}}}],
            "files": [{"filename": "src/example.py"}],
        }
        self.ancestry = {FIX: "ahead"}
        self.comparison["commits"][0]["parents"] = [{"sha": HEAD}]
        self.changes = {FIX: self.comparison["files"]}
        self.code = {"id": 31, "user": {"type": "Bot", "login": "copilot-pull-request-reviewer[bot]"},
                     "body": "Reviewed", "commit_id": FIX, "state": "COMMENTED"}
        self.spec = {"id": 32, "user": self.history.agent, "commit_id": FIX, "state": "COMMENTED",
                     "body": "**Verdict:** ✅ Conforms\n<!-- gh-aw-agentic-workflow: workflow_id: sdd-spec-review, x -->"}
        self.workflow = repair.ci.workflow
        self.ci = repair.ci
        self.ci.snapshot = self.snapshot
        self.ci.pr.update(head={"sha": FIX}, merge_commit_sha=FIX_MERGE)
        self.ci.parents.update(sha=FIX_MERGE, parents=[{"sha": BASE}, {"sha": FIX}])
        self.ci.run.update(id=201, head_sha=FIX, display_title="sdd-ci-merge-" + FIX_MERGE, run_attempt=1,
                           check_suite_id=180, conclusion="success")
        self.ci.jobs = {1: [dict(job, head_sha=FIX, run_id=201, conclusion="success", steps=[])
                           for job in self.ci.jobs[1]]}
        self.ci.attempts = {1: self.ci.run.copy()}
        self.ci.checks = {FIX: [dict(self.ci.check(job), checkSuite={"databaseId": 180, "app": {
                                    "slug": "github-actions", "databaseId": 15368}})
                                for job in self.ci.jobs[1][2:]], FIX_MERGE: []}
        del self.api.evidence
        self.enabled = Mock(return_value=True)

    def respond(self, args, *, timeout):
        if args[1] == "graphql":
            if any("userContentEdits" in a for a in args):
                return self.history.respond(args, timeout=timeout)
            return self.ci.respond(args, timeout=timeout)
        path = next(a for a in args if a.startswith("repos/")).split("?")[0].removeprefix(f"repos/{REPO}/")
        if path == "pulls/7":
            return json.dumps(dict(self.ci.pr, labels=self.history.labels, state="open", draft=False,
                                   head={"sha": FIX, "repo": {"id": 18}, "ref": BRANCH}))
        if path == "actions/runs/56":
            return json.dumps(self.session)
        if path == "rules/branches/main":
            return json.dumps([[{"type": "required_status_checks",
                                 "parameters": {"required_status_checks": self.expected}}]])
        if path == "branches/main":
            return json.dumps({"commit": {"sha": BASE}, "protection": {"required_status_checks": self.classic}})
        if path == f"compare/{HEAD}...{FIX}":
            return json.dumps(self.comparison)
        if path.startswith(f"compare/{BASE}..."):
            sha = path.split("...")[1]
            return json.dumps({"status": self.ancestry.get(sha), "base_commit": {"sha": BASE}})
        if path.startswith("commits/"):
            sha = path.split("/")[1]
            return json.dumps({"sha": sha, "files": self.changes[sha]})
        if path == "pulls/7/reviews":
            return json.dumps([self.reviews])
        if path == "actions/workflows/sdd-spec-review.lock.yml/runs":
            return json.dumps([{"workflow_runs": self.active, "total_count": len(self.active)}])
        if path.startswith(("actions/", "git/")):
            return self.ci.respond(args, timeout=timeout)
        return self.history.respond(args, timeout=timeout)

    def relay(self, args, *, timeout):
        if args == ["api", "user"]:
            return json.dumps(self.actor)
        if args[:2] == ["pr", "edit"]:
            self.assertEqual(args, ["pr", "edit", "7", "--repo", REPO, "--add-reviewer", "@copilot"])
            self.requests.append("code")
            return f"https://github.com/{REPO}/pull/7\n"
        self.assertIn(f"repos/{REPO}/issues/7/labels", args)
        self.assertIn("labels[]=sdd:re-review", args)
        self.requests.append("spec")
        return '[{"name":"sdd:re-review"}]'

    def reconcile(self):
        return github.reconcile_ci(self.api, self.snapshot, {PROJECT: self.workflow}, BASE,
                                   recovery.Settings(1, 3), b"fixture key", self.enabled, LATER)

    def rerun_repaired_head(self, contributor):
        self.ci.run.update(run_attempt=2, status="completed", conclusion="success")
        self.ci.attempts[2] = self.ci.run.copy()
        jobs = [dict(job, id=job["id"] + 10, run_attempt=2, conclusion="success",
                     check_run_url=f"https://api.github.com/repos/{REPO}/check-runs/{job['id'] + 110}")
                for job in self.ci.jobs[1]]
        if contributor is None:
            jobs.pop(0)
        else:
            jobs[0]["conclusion"] = contributor
        self.ci.jobs[2] = jobs
        self.ci.checks[FIX] = [dict(self.ci.check(job), checkSuite={"databaseId": 180, "app": {
                                   "slug": "github-actions", "databaseId": 15368}})
                               for job in jobs[-2:]]

    def test_green_summary_cannot_substitute_for_a_passing_retried_contributor(self):
        self.ci.attempts[1]["conclusion"] = "failure"
        self.ci.jobs[1][0]["conclusion"] = self.ci.jobs[1][2]["conclusion"] = "failure"
        for contributor in ("skipped", None):
            self.rerun_repaired_head(contributor)
            for reviews in ([], [self.code, self.spec]):
                self.reviews = reviews
                with self.subTest(contributor=contributor, reviewed=bool(reviews)), self.assertRaises(recovery.Ineligible):
                    self.reconcile()
        self.assertNotIn("verified", self.history.comments[0]["body"])
        self.assertFalse(self.requests)
        self.rerun_repaired_head("success")
        self.assertEqual(self.reconcile().outcome, "verified")

    def test_only_current_reviews_clear_repair_and_missing_reviews_requested_once(self):
        self.reviews.extend([dict(self.code, commit_id=HEAD), dict(self.spec, commit_id=HEAD)])
        self.assertEqual(self.reconcile().outcome, "review_requested")
        self.assertEqual(self.reconcile().outcome, "waiting")
        self.assertEqual(self.requests, ["code"])
        self.reviews.append(self.code)
        self.assertEqual(self.reconcile().outcome, "review_requested")
        self.assertEqual(self.reconcile().outcome, "waiting")
        self.assertEqual(self.requests, ["code", "spec"])
        self.reviews.append(self.spec)
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assertIn(FIX[:12], self.history.comments[0]["body"])
        count = len(self.history.writes)
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assertEqual(len(self.history.writes), count)

    def test_repaired_revision_must_pass_the_originally_failed_job(self):
        self.reviews.extend([self.code, self.spec])
        self.ci.jobs[1] = [job for job in self.ci.jobs[1] if job["name"] != "Test (Windows)"]
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertNotIn("verified", self.history.comments[0]["body"])
        self.assertFalse(self.requests)

    def test_later_approval_supersedes_the_same_reviewers_change_request(self):
        changes = dict(self.code, id=33, state="CHANGES_REQUESTED")
        self.reviews.extend([changes, self.spec])
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.reviews.append(dict(self.code, id=34, state="COMMENTED"))
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.reviews.append(dict(self.code, id=35, state="APPROVED"))
        self.assertEqual(self.reconcile().outcome, "verified")
        self.reviews.append(dict(changes, id=36, user={"type": "User", "login": "octocat"}))
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.requests)

    def test_copilot_bot_login_counts_as_code_review(self):
        self.reviews.extend([dict(self.code, user={"type": "Bot", "login": "Copilot"}), self.spec])
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assertFalse(self.requests)

    def test_active_spec_review_or_newer_pending_ci_takes_precedence(self):
        self.reviews.append(self.code)
        self.active.append({"status": "in_progress", "pull_requests": [{"number": 7}]})
        with self.assertRaises(recovery.Pending):
            self.reconcile()
        self.active.clear()
        self.ci.run["status"] = "queued"
        with self.assertRaises(recovery.Pending):
            self.reconcile()
        self.ci.run["status"] = "completed"
        self.ci.checks[FIX].append({"name": "Other CI", "isRequired": True, "status": "IN_PROGRESS"})
        with self.assertRaises(recovery.Pending):
            self.reconcile()
        self.assertFalse(self.requests)

    def test_unreported_required_context_and_uncovered_classic_rules_block_verification(self):
        self.reviews.extend([self.code, self.spec])
        self.expected.append({"context": "External"})
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.ci.checks[FIX].append({"context": "External", "isRequired": True, "state": "SUCCESS"})
        self.classic["contexts"] = ["Undeclared classic job"]
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.classic["contexts"] = []
        self.assertEqual(self.reconcile().outcome, "verified")

    def test_classic_summary_without_checks_is_safe_only_when_empty(self):
        self.reviews.extend([self.code, self.spec])
        self.classic = {"contexts": [], "enforcement_level": "off"}
        self.assertEqual(self.reconcile().outcome, "verified")
        self.classic = {"contexts": ["Build"], "enforcement_level": "everyone"}
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()

    def test_merge_supersedes_only_same_provider_and_preserves_head_only_checks(self):
        self.reviews.extend([self.code, self.spec])
        extra = {"name": "External", "isRequired": True, "status": "COMPLETED", "conclusion": "FAILURE",
                 "checkSuite": {"app": {"databaseId": 81, "slug": "example"}}}
        self.expected.append({"context": "External", "integration_id": 81})
        self.ci.checks[FIX].append(extra)
        self.ci.checks[FIX_MERGE].append(dict(extra, conclusion="SUCCESS"))
        self.assertEqual(self.reconcile().outcome, "verified")
        self.ci.checks[FIX_MERGE][0]["checkSuite"] = {"app": {"databaseId": 82, "slug": "other"}}
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.ci.checks[FIX_MERGE].clear()
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.ci.checks[FIX_MERGE].extend([dict(extra, conclusion="SUCCESS")] * 2)
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()

    def test_mapped_merge_result_supersedes_pending_head_not_separate_status(self):
        self.reviews.extend([self.code, self.spec])
        self.ci.checks[FIX_MERGE].append(self.ci.checks[FIX][0].copy())
        self.ci.checks[FIX][0].update(status="QUEUED", conclusion=None)
        self.assertEqual(self.reconcile().outcome, "verified")
        self.ci.checks[FIX].append({"context": "Required summary", "state": "FAILURE", "isRequired": True})
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()

    def test_prior_revision_change_request_blocks_until_approval_or_dismissal(self):
        human = {"login": "reviewer", "type": "User"}
        prior = dict(self.code, user=human, commit_id=HEAD, state="CHANGES_REQUESTED")
        self.reviews.extend([prior, self.code, self.spec, dict(self.code, user=human)])
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.reviews.append(dict(self.code, user=human, state="APPROVED"))
        self.assertEqual(self.reconcile().outcome, "verified")
        self.reviews.pop()
        prior["state"] = "DISMISSED"
        self.assertEqual(self.reconcile().outcome, "verified")
    def test_status_failure_and_review_findings_never_verify(self):
        self.reviews.extend([self.code, self.spec])
        self.ci.checks[FIX].append({"context": "External CI", "state": "FAILURE", "isRequired": True})
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.ci.checks[FIX].pop()
        self.reviews.append(dict(self.code, state="CHANGES_REQUESTED"))
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.reviews.pop()
        self.spec["body"] = self.spec["body"].replace("Conforms", "Changes requested")
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertNotIn("verified", self.history.comments[0]["body"])
        self.assertFalse(self.requests)

    def test_spoofed_or_dismissed_review_cannot_verify(self):
        self.reviews.extend([self.code, dict(self.spec, state="DISMISSED"),
                             dict(self.spec, user={"login": "other", "type": "Bot"}),
                             dict(self.spec, body=self.spec["body"] +
                                  "\n<!-- gh-aw-agentic-workflow: workflow_id: sdd-review-triage, x -->")])
        self.assertEqual(self.reconcile().outcome, "review_requested")
        self.assertEqual(self.requests, ["spec"])

    def test_no_credit_for_an_unrelated_or_ledger_only_push(self):
        for item, field, invalid in ((self.session, "id", 55), (self.session, "created_at", START),
                                     (self.comparison["commits"][0]["author"], "login", "unrelated"),
                                     (self.comparison, "files", [{"filename": "specs/042-example/gates.md"}]),
                                     (self.comparison, "status", "diverged")):
            original, item[field] = item[field], invalid
            with self.subTest(field=field), self.assertRaises(recovery.Ineligible):
                self.reconcile()
            item[field] = original
        self.assertFalse(self.requests)

    def test_base_ancestry_does_not_exempt_a_merge_or_replace_a_real_fix(self):
        self.reviews.extend([self.code, self.spec])
        inherited, own = "1" * 40, "2" * 40
        merge = self.comparison["commits"][0]
        fix = dict(merge, sha=own)
        merge["parents"] = [{"sha": own}, {"sha": inherited}]
        self.comparison.update(total_commits=3, commits=[{"sha": inherited, "author": None}, fix, merge])
        self.ancestry.update({inherited: "behind", own: "diverged"})
        self.changes[own] = [{"filename": "src/fix.py"}]
        self.assertEqual(self.reconcile().outcome, "verified")
        self.ancestry[inherited] = "unknown"
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.ancestry[inherited] = "behind"
        merge["author"] = {"login": "other", "type": "User"}
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        merge["author"] = fix["author"]
        self.changes[own] = [{"filename": "specs/042-example/gates.md"}]
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()

    def test_all_repair_rounds_require_their_original_jobs_until_verified(self):
        store = github.RecoveryStore(self.api, self.snapshot, b"fixture key", self.enabled)
        state = store.open()
        linux = hashlib.sha256(json.dumps([42, "Test (Linux)", "Run tests"]).encode()).hexdigest()
        earlier = replace(state.actions[-1], failures=(linux,), head="1" * 40, revision="2" * 40, run_id=90)
        store._persist(replace(state, actions=(earlier, *state.actions), edits=state.edits + 1), "Second round")
        self.reviews.extend([self.code, self.spec])
        self.ci.jobs[1][1]["conclusion"] = "skipped"
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.requests)
        self.ci.jobs[1][1]["conclusion"] = "success"
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assertTrue(all(a.completed for a in store.open().actions))

    def test_review_arriving_during_reservation_is_not_requested_again(self):
        def move():
            if len(self.history.edits) > before:
                self.reviews.append(self.code)
            return True

        before = len(self.history.edits)
        self.enabled.side_effect = move
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertFalse(self.requests)

    def test_lost_review_receipt_cannot_trigger_another_request(self):
        def lost(args, *, timeout):
            response = self.relay(args, timeout=timeout)
            if args[:2] == ["pr", "edit"]:
                raise subprocess.TimeoutExpired("gh", 1)
            return response

        self.api.relay = lost
        for _ in range(2):
            with self.assertRaises(recovery.Ineligible):
                self.reconcile()
        self.assertEqual(self.requests, ["code"])

    def test_verification_rechecks_eligibility_and_a_later_attempt(self):
        self.reviews.extend([self.code, self.spec])
        self.api.snapshot.side_effect = recovery.Ineligible("new review thread")
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertNotIn("verified", self.history.comments[0]["body"])
        self.api.snapshot.side_effect = None
        self.assertEqual(self.reconcile().outcome, "verified")
        self.ci.run["status"] = "in_progress"
        with self.assertRaises(recovery.Pending):
            self.reconcile()
        self.assertFalse(self.requests)

    def test_repaired_revision_cannot_reuse_the_original_run_identity(self):
        self.ci.run["id"] = self.ci.attempts[1]["id"] = 101
        for job in self.ci.jobs[1]:
            job["run_id"] = 101
        self.reviews.extend([self.code, self.spec])
        with self.assertRaises(recovery.Ineligible):
            self.reconcile()
        self.assertNotIn("verified", self.history.comments[0]["body"])

    def test_reverified_same_head_clears_waiting_status_and_deadline_once(self):
        self.reviews.extend([self.code, self.spec])

        def watch():
            return github.monitor(self.api, 7, {PROJECT: self.workflow}, BASE, recovery.Settings(1, 3),
                                  b"fixture key", self.enabled, "2026-12-10T12:00:00Z", "owner", "", self.fail)

        self.assertEqual(watch().outcome, "verified")
        self.ci.run.update(status="queued", run_attempt=2, conclusion=None)
        self.assertEqual(watch().outcome, "waiting")
        self.assertIn("waiting", self.history.comments[0]["body"])
        self.rerun_repaired_head("success")
        self.assertEqual(watch().outcome, "verified")
        self.assertIn("verified", self.history.comments[0]["body"])
        self.assertIsNone(github.RecoveryStore(self.api, self.snapshot, b"fixture key", self.enabled).open().deadline)
        writes = len(self.history.writes)
        self.assertEqual(watch().outcome, "verified")
        self.assertEqual(len(self.history.writes), writes)
        self.assertFalse(self.requests)

    def test_verified_repaired_head_settles_its_retry_without_refunding_it(self):
        store = github.RecoveryStore(self.api, self.snapshot, b"fixture key", self.enabled)
        action = replace(self.history.action, head=FIX, revision=FIX_MERGE, run_id=201, jobs=(1,), agent_id=56)
        store.confirm(store.reserve(store.open(), action, recovery.Settings(1, 3)), 201)
        self.ci.attempts[1]["conclusion"] = "failure"
        self.ci.jobs[1][0]["conclusion"] = self.ci.jobs[1][2]["conclusion"] = "failure"
        self.rerun_repaired_head("success")
        self.reviews.extend([self.code, self.spec])
        self.assertEqual(self.reconcile().outcome, "verified")
        state = store.open()
        self.assertEqual(len(state.actions), 2)
        self.assertTrue(state.actions[-1].completed)
        later = "2026-12-10T12:45:00Z"
        self.assertEqual(state.wait_for(FIX, "retry", later).deadline.since, later)


class NotificationTest(unittest.TestCase):
    def setUp(self):
        self.retry = RetryTest()
        self.retry.setUp()
        self.api = self.retry.api
        self.ci = self.retry.ci
        self.history = self.retry.history
        self.alerts = []
        self.summaries = []
        self.api.gh = self.respond
        self.deny_alert = False

    def respond(self, args, *, timeout):
        if ("POST" in args and f"repos/{REPO}/issues/7/comments" in args
                and not any(recovery.STATE_MARKER in arg for arg in args)):
            body = next(arg[5:] for arg in args if arg.startswith("body="))
            self.alerts.append(body)
            if self.deny_alert:
                raise subprocess.CalledProcessError(403, "gh", stderr="PRIVATE @copilot raw error")
            return json.dumps({"id": 300 + len(self.alerts), "user": self.history.agent, "body": body})
        return self.retry.respond(args, timeout=timeout)

    def watch(self, now=LATER):
        return github.monitor(self.api, 7, {PROJECT: self.ci.workflow}, BASE, self.retry.settings, b"fixture key",
                              self.retry.enabled, now, "owner, @owner, @copilot, ops", "", self.summaries.append)

    def test_delayed_retry_stops_once_without_resetting_a_spent_action(self):
        self.assertEqual(self.watch().outcome, "requested")
        self.assertEqual(self.watch("2026-12-10T11:19:59Z").outcome, "waiting")
        self.assertFalse(self.alerts)
        self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "stopped")
        writes = len(self.history.writes)
        self.assertEqual(self.watch("2026-12-10T12:20:00Z").outcome, "stopped")
        self.assertEqual(len(self.history.writes), writes)
        self.assertEqual(len(self.retry.endpoints), 1)
        self.assertEqual(len(self.alerts), 1)
        self.assertIn("@owner @ops", self.alerts[0])
        self.assertNotIn("@copilot", self.alerts[0])
        status = self.history.comments[0]["body"]
        for fragment in ("20 minutes", "manually", HEAD[:12], "job 1", "runs/101/job/1", "Retries: 1/4",
                         "Repairs: 0/3"):
            self.assertIn(fragment, status)
        self.assertEqual(len(self.history.store.open().actions), 1)

    def test_later_manual_rerun_after_a_passing_retry_gets_a_fresh_clock(self):
        self.assertEqual(self.watch().outcome, "requested")
        self.ci.rerun("success")
        self.assertEqual(self.watch("2026-12-10T11:10:00Z").outcome, "cleared")
        self.ci.run.update(status="queued", run_attempt=3, conclusion=None)
        self.assertEqual(self.watch("2026-12-10T12:00:00Z").outcome, "waiting")
        self.assertFalse(self.alerts)
        self.assertEqual(self.watch("2026-12-10T12:19:59Z").outcome, "waiting")
        self.assertEqual(self.watch("2026-12-10T12:20:00Z").outcome, "stopped")
        self.assertEqual(len(self.retry.endpoints), 1)
        self.assertEqual(len(self.history.store.open().actions), 1)

    def test_running_retry_times_out_without_cancelling_or_reposting(self):
        self.watch()
        self.ci.run.update(status="in_progress", run_started_at="2026-12-10T11:05:00Z", run_attempt=2)
        self.assertEqual(self.watch("2026-12-10T13:04:59Z").outcome, "waiting")
        self.assertEqual(self.watch("2026-12-10T13:05:00Z").outcome, "stopped")
        self.assertIn("do not cancel", self.alerts[0].lower())
        self.assertEqual(self.retry.endpoints, [f"repos/{REPO}/actions/jobs/1/rerun"])

    def test_stopped_incident_accepts_only_a_new_verified_manual_pass(self):
        self.ci.jobs[1][0]["runner_id"] = 0
        self.assertEqual(self.watch().outcome, "stopped")
        writes = len(self.history.writes)
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(len(self.history.writes), writes)
        self.ci.rerun("success")
        self.ci.jobs[2][0]["conclusion"] = "skipped"
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(len(self.history.writes), writes)
        self.ci.jobs[2][0]["conclusion"] = "success"
        self.assertEqual(self.watch().outcome, "cleared")
        self.assertIn("retry passed", self.history.comments[0]["body"])
        self.assertEqual(self.watch().outcome, "cleared")
        self.assertEqual(len(self.history.writes), writes + 1)
        self.assertFalse(self.history.store.open().actions)
        self.assertEqual(len(self.alerts), 1)
        self.assertFalse(self.retry.endpoints)

    def test_late_pass_preserves_spend_and_stopped_revision_cannot_restart(self):
        self.watch()
        self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "stopped")
        before = self.history.store.open()
        self.ci.rerun("success")
        self.assertEqual(self.watch("2026-12-10T11:21:00Z").outcome, "cleared")
        self.assertIn("runs/101/job/5", self.history.comments[0]["body"])
        self.assertNotIn("runs/101/job/1", self.history.comments[0]["body"])
        after = self.history.store.open()
        self.assertEqual(before.alerts, after.alerts)
        self.assertEqual(before.actions, tuple(replace(a, completed=False) for a in after.actions))
        self.assertTrue(all(a.completed for a in after.actions))
        self.ci.rerun("failure")
        self.assertEqual(self.watch("2026-12-10T11:22:00Z").outcome, "stopped")
        self.assertEqual(len(self.alerts), 1)
        self.assertEqual(len(self.retry.endpoints), 1)

    def test_unavailable_runner_shows_numeric_evidence_not_hostile_job_or_log_text(self):
        bad = "private @copilot [click](https://example.invalid) <!--sdd-->"
        self.ci.workflow.required["Required summary"][bad] = self.ci.workflow.required["Required summary"].pop(
            "Test (Windows)")
        self.ci.jobs[1][0].update(name=bad, runner_id=None, log="PRIVATE")
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(len(self.alerts), 1)
        for body in (self.alerts[0], self.history.comments[0]["body"]):
            self.assertIn("runner", body.lower())
            self.assertIn("runs/101/job/1", body)
            for fragment in ("PRIVATE", "private", "@copilot", "example.invalid", "<!--sdd-->"):
                self.assertNotIn(fragment, body)
        self.assertFalse(self.retry.endpoints)

    def test_denied_alert_writes_only_sanitized_operator_fallback_and_does_not_retry(self):
        self.deny_alert = True
        self.ci.jobs[1][0]["runner_id"] = None
        self.assertEqual(self.watch().outcome, "blocked")
        self.assertEqual(self.watch().outcome, "blocked")
        self.assertEqual(len(self.alerts), 1)
        self.assertTrue(self.summaries)
        for summary in self.summaries:
            self.assertIn("PR #7", summary)
            self.assertIn("permissions", summary)
            self.assertNotIn("PRIVATE", summary)
            self.assertNotIn("@copilot", summary)

    def test_uncertain_request_alerts_without_replaying_or_leaking_exception(self):
        self.retry.response = subprocess.TimeoutExpired("private command", 20)
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertEqual(len(self.retry.endpoints), 1)
        self.assertEqual(len(self.alerts), 1)
        self.assertIn("outcome unknown", self.alerts[0])
        self.assertNotIn("private command", self.alerts[0])
        self.ci.rerun("success")
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertNotIn("retry passed", self.history.comments[0]["body"])

    def test_no_mutations_when_disabled_or_unrelated(self):
        self.retry.settings = None
        self.assertEqual(self.watch().outcome, "idle")
        self.api.snapshot.assert_not_called()
        self.retry.settings = recovery.Settings(1, 3)
        self.api.snapshot.side_effect = recovery.Ineligible("unrelated PR")
        self.assertEqual(self.watch().outcome, "idle")
        self.assertFalse(self.alerts or self.history.writes or self.retry.endpoints)

    def assert_unavailable_deadline(self, observation):
        self.api.snapshot.side_effect = observation
        self.assertEqual(self.watch().outcome, "idle")
        self.assertFalse(self.alerts or self.history.writes)
        self.api.snapshot.side_effect = None
        self.assertEqual(self.watch().outcome, "requested")
        writes = len(self.history.writes)
        self.api.snapshot.side_effect = recovery.Ineligible("Unresolved review or pending triage decision")
        self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "idle")
        self.api.snapshot.side_effect = observation
        self.assertEqual(self.watch("2026-12-10T11:19:59Z").outcome, "waiting")
        self.assertEqual(len(self.history.writes), writes)
        self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "stopped")
        self.assertEqual(self.watch("2026-12-10T11:30:00Z").outcome, "stopped")
        self.assertEqual(len(self.alerts), 1)
        self.assertIn("20 minutes", self.alerts[0])
        self.assertNotIn("private listing detail", self.alerts[0] + self.history.comments[0]["body"])
        self.assertFalse(self.summaries)
        self.assertEqual(len(self.retry.endpoints), 1)

    def test_unavailable_observation_of_a_tracked_incident_still_enforces_its_deadline(self):
        self.assert_unavailable_deadline(recovery.Unavailable("private listing detail"))

    def test_invalid_session_timestamp_preserves_the_tracked_deadline(self):
        source = SnapshotTest()
        source.setUp()
        source.agent["created_at"] = "private listing detail"
        self.assert_unavailable_deadline(source.api.snapshot)

    def test_missing_single_closing_issue_preserves_the_tracked_deadline(self):
        source = SnapshotTest()
        source.setUp()
        source.blobs["pullRequest"]["closingIssuesReferences"]["nodes"] = []
        self.assert_unavailable_deadline(source.api.snapshot)

    def test_session_linked_to_this_and_another_pr_preserves_the_tracked_deadline(self):
        source = SnapshotTest()
        source.setUp()
        source.agent["pull_requests"] = [{"number": 8}, {"number": 7}]
        self.assert_unavailable_deadline(source.api.snapshot)

    def test_unrelated_runs_and_ineligible_issue_counts_still_skip_tracked_recovery(self):
        self.assertEqual(self.watch().outcome, "requested")
        writes = len(self.history.writes)
        source = SnapshotTest()
        source.setUp()
        self.api.snapshot.side_effect = source.api.snapshot
        links = source.blobs["pullRequest"]["closingIssuesReferences"]
        for count in (0, 2):
            with self.subTest(count=count), patch.dict(links, totalCount=count, nodes=links["nodes"] * count):
                self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "idle")
        for created in (START, "invalid"):
            with self.subTest(created=created), patch.dict(source.agent, created_at=created,
                                                          pull_requests=[{"number": 8}, {"number": 9}]):
                self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "idle")
        self.assertEqual(len(self.history.writes), writes)
        self.assertFalse(self.alerts or self.summaries)
        self.assertEqual(len(self.retry.endpoints), 1)

    def test_tracked_human_gate_alerts_but_never_resumes_the_agent(self):
        self.watch()
        self.api.snapshot.side_effect = recovery.Ineligible("private design detail", recovery.Stop.DESIGN)
        self.assertEqual(self.watch().outcome, "stopped")
        self.assertIn("human gates", self.alerts[0])
        self.assertNotIn("private design detail", self.alerts[0])
        self.assertEqual(len(self.retry.endpoints), 1)

    def test_initial_running_ci_is_not_yet_a_recovery_incident(self):
        self.ci.run.update(status="in_progress", run_started_at=START)
        self.assertEqual(self.watch().outcome, "waiting")
        self.assertFalse(self.history.writes or self.alerts or self.retry.endpoints)

    def test_missing_retry_evidence_keeps_the_original_request_clock(self):
        self.watch()
        self.ci.runs.clear()
        self.assertEqual(self.watch("2026-12-10T11:20:00Z").outcome, "stopped")
        self.assertEqual(len(self.retry.endpoints), 1)
        self.assertIn("20 minutes", self.alerts[0])

    def test_distinct_stop_causes_alert_once_each_on_the_same_revision(self):
        self.ci.jobs[1][0]["runner_id"] = 0
        self.watch()
        self.api.snapshot.side_effect = recovery.Ineligible("design changed", recovery.Stop.DESIGN)
        self.watch()
        self.watch()
        self.assertEqual(len(self.alerts), 2)
        self.assertIn("runner", self.alerts[0].lower())
        self.assertIn("human gates", self.alerts[1])
        self.assertEqual(len(self.history.comments), 1)

    def test_failed_status_initialization_produces_sanitized_operator_notice(self):
        def denied(args, *, timeout):
            if "--method" in args:
                raise subprocess.CalledProcessError(403, "gh", stderr="private error @copilot")
            return self.respond(args, timeout=timeout)

        self.api.gh = denied
        self.assertEqual(self.watch().outcome, "blocked")
        self.assertEqual(len(self.summaries), 1)
        self.assertNotIn("private error", self.summaries[0])
        self.assertFalse(self.retry.endpoints)


class SweepIntegrationTest(unittest.TestCase):
    """Invoke the real sweep command. Only the gh subprocess boundary is simulated."""

    def setUp(self):
        self.pr = SnapshotTest()
        self.pr.setUp()
        self.retry = RetryTest()
        self.retry.setUp()
        self.ci = self.retry.ci
        self.history = self.retry.history
        self.pr.pr["merge_commit_sha"] = MERGE
        self.pr.pr["labels"] = self.history.labels
        self.pr.timeline = self.history.events
        self.pr.comments = self.history.comments
        self.env = {
            "GITHUB_REPOSITORY": REPO, "PR": "7", "GITHUB_SHA": BASE, "GITHUB_EVENT_NAME": "workflow_run",
            "DEFAULT_BRANCH": "main", "GITHUB_REF": "refs/heads/main", "GITHUB_SERVER_URL": "https://github.com",
            "AGENTIC_WORKFLOWS": "on", "SDD_AUTO_FIX_CI": "on", "SDD_CI_STATE_KEY": "fixture-key-" * 4,
            "GH_TOKEN": "actions-fixture", "RELAY_TOKEN": "relay-fixture", "SDD_MAINTAINERS": "owner",
            "SDD_CI_VARIABLES_TOKEN": "reader-fixture",
        }
        self.variables = {k: self.env[k] for k in ("AGENTIC_WORKFLOWS", "SDD_AUTO_FIX_CI", "SDD_MAINTAINERS")}
        self.history.store.key = self.env["SDD_CI_STATE_KEY"].encode()
        self.calls = []
        self.relay_comments = []
        self.tip = BASE
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.policy = Path(directory.name) / "policy.json"
        self.policy.write_text(json.dumps({"workflows": [{"path": PROJECT, "target": "merge",
                                                          "required": self.ci.workflow.required}]}), encoding="utf-8")
        self.summary = Path(directory.name) / "summary"
        self.env["GITHUB_STEP_SUMMARY"] = str(self.summary)

    def transport(self, command, *, env, timeout, **kwargs):
        self.assertEqual(command[0], "gh")
        self.assertNotIn("SDD_CI_STATE_KEY", env)
        self.assertNotIn("RELAY_TOKEN", env)
        self.assertNotIn("SDD_CI_VARIABLES_TOKEN", env)
        self.assertNotIn("reader-fixture", str(command))
        self.assertNotIn(self.env["SDD_CI_STATE_KEY"], str(command))
        self.assertNotIn(self.env["RELAY_TOKEN"], str(command))
        args = command[1:]
        self.calls.append(args)
        token = env["GH_TOKEN"]
        route = next((a for a in args if a.startswith("repos/")), "").split("?")[0].removeprefix(f"repos/{REPO}/")
        if route == "actions/variables":
            self.assertEqual(token, "reader-fixture")
            self.assertNotIn("--method", args)
            values = [{"name": k, "value": v} for k, v in self.variables.items()]
            text = json.dumps([{"total_count": len(values), "variables": values}])
        elif args == ["api", "user"]:
            self.assertEqual(token, "relay-fixture")
            text = json.dumps({"id": 11, "login": "owner", "type": "User"})
        elif token == "relay-fixture":
            self.assertEqual(route, "issues/7/comments")
            self.assertIn("POST", args)
            body = next(arg[5:] for arg in args if arg.startswith("body="))
            self.relay_comments.append(body)
            text = json.dumps({"id": 799, "user": {"id": 11, "login": "owner", "type": "User"},
                               "body": body, "issue_url": f"https://api.github.com/repos/{REPO}/issues/7"})
        else:
            self.assertEqual(token, "actions-fixture")
            if route == "branches/main":
                text = json.dumps({"commit": {"sha": self.tip}})
            elif "--method" in args or any("userContentEdits" in arg for arg in args):
                text = self.retry.respond(args, timeout=timeout)
            elif (route.startswith(("actions/workflows/custom", "actions/workflows/42/", "actions/runs/101",
                                    "git/commits/")) or any("statusCheckRollup" in arg or "trusted:object" in arg
                                                          for arg in args)):
                text = self.ci.respond(args, timeout=timeout)
            else:
                text = self.pr.respond(args, timeout=timeout)
        return subprocess.CompletedProcess(command, 0, stdout=text)

    def sweep(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(github, "POLICY_PATH", self.policy), \
                patch.object(sys, "argv", ["triage_sweep.py", "--recover-ci"]), \
                patch.object(subprocess, "run", side_effect=self.transport), redirect_stdout(StringIO()) as output:
            code = triage_sweep.main()
        return code, output.getvalue()

    def test_custom_project_retry_and_success_are_reconciled_without_an_agent(self):
        self.assertEqual(self.sweep()[0], 0)
        self.assertEqual(self.retry.endpoints, [f"repos/{REPO}/actions/jobs/1/rerun"])
        self.ci.rerun("success")
        self.assertEqual(self.sweep()[0], 0)
        self.assertIn("passed", self.history.comments[0]["body"])
        self.assertIn("cleared", self.summary.read_text(encoding="utf-8"))
        self.assertEqual(len(self.history.comments), 1)
        self.assertFalse(self.relay_comments)

    def test_direct_comment_and_numbered_dispatch_share_one_retry_without_continuation(self):
        for event in ("issue_comment", "workflow_dispatch", "issue_comment"):
            with self.subTest(event=event), patch.dict(self.env, GITHUB_EVENT_NAME=event, SDD_AUTO_CONTINUE="off"):
                self.calls.clear()
                self.assertEqual(self.sweep()[0], 0)
                self.assertTrue(self.calls, "each direct event must independently reconcile current evidence")
                self.assertEqual(self.retry.endpoints, [f"repos/{REPO}/actions/jobs/1/rerun"])
                self.assertFalse(self.relay_comments)

    def test_invalid_direct_targets_never_reach_the_transport(self):
        for number in ("", "0", "-7", "007", "#7", "7e1", "7,8", "[7,8]", "7\n8"):
            with self.subTest(number=number), patch.dict(self.env, GITHUB_EVENT_NAME="workflow_dispatch", PR=number):
                self.assertEqual(self.sweep()[0], 1)
        self.assertFalse(self.calls)

    def test_persistent_failure_uses_relay_only_once_and_does_not_dispatch_continuation(self):
        self.ci.rerun("failure")
        self.assertEqual(self.sweep()[0], 0)
        self.assertEqual(self.sweep()[0], 0)
        self.assertEqual(len(self.relay_comments), 1)
        self.assertTrue(self.relay_comments[0].startswith("@copilot repair CI"))
        self.assertFalse(self.retry.endpoints)

    def test_disabled_pr_context_waiters_and_nondefault_dispatches_do_not_read_policy_or_call_gh(self):
        self.policy.unlink()
        for changes in ({"SDD_AUTO_FIX_CI": ""}, {"AGENTIC_WORKFLOWS": "off"},
                        {"GITHUB_EVENT_NAME": "pull_request"}, {"GITHUB_EVENT_NAME": "pull_request_target"},
                        {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/other"},
                        {"GITHUB_EVENT_NAME": "workflow_dispatch", "RECOVERY_WAITER": "true"},
                        {"GITHUB_EVENT_NAME": "workflow_dispatch", "HANDOFF": "a" * 64}):
            with self.subTest(changes=changes), patch.dict(self.env, changes):
                self.assertEqual(self.sweep()[0], 0)
        self.assertFalse(self.calls)

    def test_live_opt_out_and_handoff_ownership_prevent_any_recovery_write(self):
        self.variables["SDD_AUTO_FIX_CI"] = "off"
        self.assertEqual(self.sweep()[0], 0)
        self.variables["SDD_AUTO_FIX_CI"] = "on"
        self.pr.pr["labels"].append({"name": "sdd:review-triage"})
        self.assertEqual(self.sweep()[0], 0)
        self.pr.pr["labels"].clear()
        self.pr.blobs["gates"]["text"] = GATES.replace("implement: done", "implement: in-progress")
        self.assertEqual(self.sweep()[0], 0)
        self.assertFalse(self.history.writes or self.retry.endpoints or self.relay_comments)

    def test_misconfiguration_fails_in_the_operator_summary_without_printing_input(self):
        self.policy.write_text("private input @copilot", encoding="utf-8")
        code, text = self.sweep()
        self.assertNotEqual(code, 0)
        summary = self.summary.read_text(encoding="utf-8")
        self.assertIn("policy", summary)
        self.assertNotIn("private input", text + summary)
        self.assertFalse(self.history.writes or self.retry.endpoints or self.relay_comments)

    def test_policy_or_limit_changes_while_queued_suppress_requests(self):
        self.tip = "1" * 40
        self.assertEqual(self.sweep()[0], 0)
        self.tip = BASE
        self.variables["SDD_CI_FIX_ROUNDS"] = "0"
        self.assertEqual(self.sweep()[0], 0)
        self.assertFalse(self.history.writes or self.retry.endpoints or self.relay_comments)

    def test_opt_out_after_reservation_wins_before_retry(self):
        transport = self.transport

        def disable(command, **kwargs):
            response = transport(command, **kwargs)
            if any("retry reserved" in arg for arg in command):
                self.variables["SDD_AUTO_FIX_CI"] = "off"
            return response

        self.transport = disable
        self.assertEqual(self.sweep()[0], 0)
        self.assertEqual(self.variables["SDD_AUTO_FIX_CI"], "off")
        self.assertFalse(self.retry.endpoints or self.relay_comments)
        self.assertEqual(self.history.store.open().actions[-1].receipt, 0)

    def test_missing_key_or_relay_is_an_operator_error_without_network_access(self):
        for key in ("SDD_CI_STATE_KEY", "RELAY_TOKEN", "SDD_CI_VARIABLES_TOKEN"):
            with self.subTest(key=key), patch.dict(self.env, {key: ""}):
                self.assertNotEqual(self.sweep()[0], 0)
        self.assertFalse(self.calls)

    def test_tracked_approver_access_loss_blocks_with_an_operator_summary(self):
        self.assertEqual(self.sweep()[0], 0)
        writes = list(self.history.writes)
        transport = self.transport

        def revoked(command, **kwargs):
            if command[-1].endswith("collaborators/owner/permission"):
                return subprocess.CompletedProcess(command, 0, stdout='{"permission":"read"}')
            return transport(command, **kwargs)

        self.transport = revoked
        self.assertEqual(self.sweep()[0], 1)
        self.assertIn("Recovery access unavailable", self.summary.read_text(encoding="utf-8"))
        self.assertEqual(self.history.writes, writes)
        self.assertFalse(self.relay_comments)

    def test_approved_paused_convergence_waits_only_for_tracked_repair(self):
        paused = GATES.replace("converge: converged", "converge: in-progress")
        self.pr.blobs["gates"]["text"] = paused
        self.assertIn("idle", self.sweep()[1])
        self.assertFalse(self.history.writes)
        self.pr.blobs["gates"]["text"] = GATES
        self.ci.rerun("failure")
        self.assertIn("repair_requested", self.sweep()[1])
        self.pr.blobs["gates"]["text"] = paused
        self.assertIn("waiting", self.sweep()[1])
        self.pr.blobs["gates"]["text"] = paused.replace("implement: done", "implement: in-progress")
        self.assertIn("waiting", self.sweep()[1])
        self.assertEqual(len(self.relay_comments), 1)
        self.assertFalse(self.retry.endpoints)

    def test_first_observation_of_running_repair_uses_run_start_despite_pending_convergence(self):
        self.ci.rerun("failure")
        with patch.object(github, "datetime") as clock:
            clock.now.return_value.strftime.return_value = START
            self.assertIn("repair_requested", self.sweep()[1])
            self.pr.blobs["gates"]["text"] = GATES.replace("converge: converged", "converge: in-progress")
            self.pr.agents.append(dict(self.pr.agent, id=56, status="in_progress",
                                       created_at="2026-12-10T10:10:00Z", run_started_at="2026-12-10T10:11:00Z"))
            clock.now.return_value.strftime.return_value = LATER
            self.assertIn("waiting", self.sweep()[1])
            self.assertEqual(self.history.store.open().deadline.started_at, "2026-12-10T10:11:00Z")
            self.assertEqual(len(self.relay_comments), 1)

    def test_variables_reader_must_be_distinct_and_denial_never_falls_back(self):
        for alias in ("SDD_CI_STATE_KEY", "RELAY_TOKEN", "GH_TOKEN"):
            with self.subTest(alias=alias), patch.dict(self.env, {"SDD_CI_VARIABLES_TOKEN": self.env[alias]}):
                self.assertEqual(self.sweep()[0], 1)
        self.assertFalse(self.calls)
        transport = self.transport
        reads = []

        def denied(command, **kwargs):
            if any("actions/variables?" in arg for arg in command):
                reads.append(kwargs["env"]["GH_TOKEN"])
                raise subprocess.CalledProcessError(1, command, stderr="PRIVATE")
            return transport(command, **kwargs)

        self.transport = denied
        code, output = self.sweep()
        self.assertEqual(code, 1)
        self.assertEqual(reads, ["reader-fixture"])
        self.assertNotIn("PRIVATE", output)
        self.assertFalse(self.history.writes or self.retry.endpoints or self.relay_comments)
