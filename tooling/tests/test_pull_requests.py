import contextlib
import copy
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "repo"))
import pull_requests as tool  # noqa: E402

REPO, HEAD = "o/r", "a" * 40
FIXED, REJECT = "triage: fixed 1a2b3c4\n\nEs prüft jetzt – auch „leer“.", "triage: reject The caller checks it."


def comment(number, body, login="copilot-pull-request-reviewer", kind="Bot"):
    return {"databaseId": number, "body": body, "createdAt": f"2026-12-29T10:00:{number % 60:02}Z", "lastEditedAt": None,
            "isMinimized": False, "url": f"https://github.com/{REPO}/pull/7#discussion_r{number}",
            "author": {"login": login, "__typename": kind}}


def thread(root, *replies):
    return {"id": f"T{root}", "path": "app.py", "line": 3, "isResolved": False, "resolvedBy": None,
            "resolutionReason": None, "comments": [comment(root, "A finding"), *replies]}


class GitHub:
    """What `answer` can see and change. `fail_at` breaks off before or after that change."""

    def __init__(self, *threads):
        self.threads, self.draft, self.submitted = list(threads), None, []
        self.pr = {"number": 7, "state": "open", "head": {"sha": HEAD}, "labels": []}
        self.runs, self.log, self.fail_at, self.done, self.on_reply = [], [], None, False, None

    def fetch_threads(self, repo, number, *, head):
        return copy.deepcopy(self.threads)

    def graphql(self, query, **given):
        if query == tool.DRAFT:
            drafts = [self.draft] if self.draft else []
            return {"viewer": {"login": "owner"},
                    "repository": {"pullRequest": {"id": "PR", "reviews": {"nodes": copy.deepcopy(drafts)}}}}
        for name in ("START", "REPLY", "DISCARD"):
            if query == getattr(tool, name):
                return self.change(name, **given)
        # GitHub runs the parts in the order of the request.
        for key in re.findall(r"resolveReviewThread\(input: {threadId: \$(\w+)}", query):
            self.change("RESOLVE", thread=given[key])
        assert "review" not in given or query.rfind("resolveReviewThread") < query.find("submitPullRequestReview")
        return {"submitted": self.change("SUBMIT", review=given["review"])} if "review" in given else {}

    def change(self, name, **given):
        fails = self.fail_at == len(self.log)
        if fails and not self.done:
            raise subprocess.CalledProcessError(1, "gh", stderr="connection lost")
        self.log.append(name)
        result = getattr(self, name.lower())(**given)
        if fails:
            raise subprocess.CalledProcessError(1, "gh", stderr="connection lost")
        return result

    def start(self, pr, oid):
        assert not self.draft, "GitHub allows one unsent review"
        self.draft = {"id": "R", "body": "", "comments": {"pageInfo": {"hasNextPage": False}, "nodes": []}}
        return {"addPullRequestReview": {"pullRequestReview": {"id": "R"}}}

    def reply(self, review, thread, body):
        found = next(t for t in self.threads if t["id"] == thread)
        number = 900 + sum(len(t["comments"]) for t in self.threads)
        self.draft["comments"]["nodes"].append(
            {"id": str(number), "body": body, "replyTo": {"id": str(found["comments"][0]["databaseId"])}})
        found["comments"].append(comment(number, body, "owner", "User"))
        if self.on_reply:
            self.on_reply()

    def resolve(self, thread):
        next(t for t in self.threads if t["id"] == thread).update(isResolved=True, resolvedBy={"login": "owner"})

    def submit(self, review):
        assert all(t["isResolved"] for t in self.threads if t["comments"][-1]["author"]["login"] == "owner")
        self.submitted.append([c["body"] for c in self.draft["comments"]["nodes"]])
        self.draft = None
        return {"pullRequestReview": {"url": "https://review"}}

    def discard(self, review):
        gone = {int(c["id"]) for c in self.draft["comments"]["nodes"]}
        for found in self.threads:
            found["comments"] = [c for c in found["comments"] if c["databaseId"] not in gone]
        self.draft = None


class AnswerTest(unittest.TestCase):
    def answer(self, github, replies=None, head=HEAD[:8], write=True):
        output = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")  # as in a Windows console
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(output), \
                contextlib.redirect_stderr(output), \
                mock.patch.object(tool, "graphql", github.graphql), \
                mock.patch.object(tool.notify, "gh", lambda *a: '{"nameWithOwner": "o/r"}'), \
                mock.patch.multiple(tool.sweep, fetch_threads=github.fetch_threads, fetch_pr=lambda *a: github.pr,
                                    fetch_recent_triage_runs=lambda *a: github.runs,
                                    decision_checker=lambda repo: lambda login: write):
            path = Path(folder, "replies.json")
            path.write_text(json.dumps(replies or {"11": FIXED, "E12": REJECT}, ensure_ascii=False), encoding="utf-8")
            code = tool.main(["answer", "7", "--head", head, str(path)])
            output.flush()
            return code, output.buffer.getvalue().decode("utf-8")

    def test_answers_resolve_first_go_out_in_one_review_and_only_once(self):
        github = GitHub(thread(11), thread(12), thread(13))
        code, output = self.answer(github)
        self.assertEqual((code, github.submitted), (0, [[FIXED, REJECT]]))
        self.assertEqual(github.log, ["START", "REPLY", "REPLY", "RESOLVE", "RESOLVE", "SUBMIT"])
        self.assertIn("Other open findings: 1", output)
        for found in github.threads[:2]:
            self.assertEqual(tool.sweep.finding_state(found, lambda login: True).state, "handled")

        github.runs = [{"display_title": "SDD review triage: PR #7", "status": "queued"}]
        self.assertIn("Nothing to do", self.answer(github)[1])
        self.assertEqual(len(github.log), 6)

    def test_a_call_that_broke_off_is_finished_by_the_next_one(self):
        for step in range(6):
            for done in (False, True):
                with self.subTest(step=step, done=done):
                    github = GitHub(thread(11), thread(12))
                    github.fail_at, github.done = step, done
                    self.assertEqual(self.answer(github)[0], 1)
                    github.fail_at = None
                    self.assertEqual(self.answer(github)[0], 0)
                    self.assertEqual(github.submitted, [[FIXED, REJECT]])
                    self.assertTrue(all(t["isResolved"] and len(t["comments"]) == 2 for t in github.threads))

    def test_a_reply_that_was_posted_first_is_not_repeated(self):
        github = GitHub(thread(11, comment(12, FIXED, "owner", "User")))
        code, output = self.answer(github, {"11": FIXED})
        self.assertEqual((code, github.log), (0, ["RESOLVE"]))
        self.assertIn("Rerun `SDD gates`", output)

    def test_stops_without_changing_anything(self):
        def own_draft(github):
            github.draft = {"id": "R", "body": "", "comments": {"pageInfo": {"hasNextPage": False}, "nodes": [
                {"id": "99", "body": "My own note", "replyTo": {"id": "11"}}]}}

        dispatched = [{"display_title": "SDD review triage: PR #7", "status": "queued", "head_branch": "main"}]
        for expected, change, call in (
            ("not at bbbbbbbb", lambda g: None, {"head": "b" * 8}),
            ("`sdd:review-triage` is set", lambda g: g.pr.update(labels=[{"name": "sdd:review-triage"}]), {}),
            ("a triage run is queued or running", lambda g: g.runs.extend(dispatched), {}),
            ("#7 is closed", lambda g: g.pr.update(state="closed"), {}),
            ("you have an unsent review", own_draft, {}),
            ("no write access", lambda g: None, {"write": False}),
            ("no finding 14", lambda g: None, {"replies": {"14": FIXED}}),
            ("must start with", lambda g: None, {"replies": {"11": "triage: apply"}}),
            ("must start with", lambda g: None, {"replies": {"11": "triage: fixed"}}),
            ("must start with", lambda g: None, {"replies": {"11": "Done.\ntriage: fixed 1a2b3c4"}}),
        ):
            with self.subTest(expected=expected, call=call):
                github = GitHub(thread(11), thread(12))
                change(github)
                code, output = self.answer(github, **call)
                self.assertEqual((code, github.log), (1, []))
                self.assertIn(expected, output)

    def test_a_push_or_round_during_the_preparation_leaves_no_trace(self):
        for change in (lambda g: g.pr.update(head={"sha": "b" * 40}),
                       lambda g: g.pr.update(labels=[{"name": "sdd:review-triage"}])):
            github = GitHub(thread(11), thread(12))
            github.on_reply = lambda: change(github)
            self.assertEqual(self.answer(github)[0], 1)
            self.assertEqual((github.submitted, github.draft), ([], None))
            self.assertFalse(any(t["isResolved"] or len(t["comments"]) > 1 for t in github.threads))


class StatusTest(unittest.TestCase):
    PR = {"number": 7, "title": "Titel – ä", "isDraft": False, "headRefOid": HEAD, "headRefName": "feature",
          "baseRefName": "main", "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN", "reviewDecision": None,
          "headRepository": {"nameWithOwner": REPO}, "mergeQueueEntry": None, "autoMergeRequest": None,
          "labels": {"nodes": []}}
    GREEN = {"name": "SDD gates", "conclusion": "SUCCESS", "databaseId": 2, "url": "https://green"}

    def describe(self, checks=None, findings=(), runs=(), **changes):
        pr = {**self.PR, **changes}
        return "\n".join(tool.describe(pr, {"SDD gates": set()}, [self.GREEN] if checks is None else checks, list(findings),
                                       tool.running(pr, list(runs)), tool.started_workflows(pr, list(runs)), "main"))

    def check(self, number, conclusion):
        return {"name": "SDD gates", "conclusion": conclusion, "databaseId": number, "url": f"https://run{number}"}

    def test_required_check_counts_only_results_from_its_provider(self):
        def run(number, conclusion, provider):
            return {**self.check(number, conclusion), "checkSuite": {"app": {"databaseId": provider}}}

        green = run(2, "SUCCESS", 7)
        red = run(1, "FAILURE", 7)
        other_green = run(3, "SUCCESS", 42)
        other_red = run(4, "FAILURE", 42)
        legacy = {"name": "SDD gates", "conclusion": "SUCCESS", "url": "https://status"}
        for providers, checks, state, expected in (
            ([7], [other_green], "CLEAN", "(GitHub App 7) hasn't started"),
            ([7], [legacy], "CLEAN", "(GitHub App 7) hasn't started"),
            ([7], [red, other_green], "CLEAN", "(GitHub App 7) failed: https://run1"),
            ([7], [green, other_red], "CLEAN", "READY TO MERGE"),
            ([7, 42], [green], "CLEAN", "(GitHub App 42) hasn't started"),
            ([7, 42], [green, other_green], "CLEAN", "READY TO MERGE"),
            ([], [legacy], "CLEAN", "READY TO MERGE"),
            ([7], [green, other_red], "BLOCKED", "GitHub blocks the merge for a reason"),
            ([7], [red, green, other_red], "BLOCKED", "still counts, rerun it: https://run1"),
        ):
            with self.subTest(providers=providers, checks=checks, state=state):
                context = {"context": "SDD gates"}
                rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [
                    {**context, "integration_id": provider} for provider in providers] or [context]}}]
                with mock.patch.object(tool.sweep, "gh_pages", return_value=[rules]):
                    required = tool.required_checks(REPO, "main")
                pr = {**self.PR, "mergeStateStatus": state}
                self.assertIn(expected, "\n".join(tool.describe(pr, required, checks, [], [], [], "main")))

    def test_says_what_is_missing(self):
        run = {"head_repository": {"full_name": REPO}, "path": ".github/workflows/sdd-review-triage.lock.yml"}
        for expected, given in (
            ("READY TO MERGE", {}),
            # A canceled duplicate, older or newer than the green run (#429).
            ("READY TO MERGE", {"checks": [self.check(1, "CANCELLED"), self.GREEN], "mergeStateStatus": "UNSTABLE"}),
            ("READY TO MERGE", {"checks": [self.GREEN, self.check(3, "CANCELLED")], "mergeStateStatus": "UNSTABLE"}),
            ("READY TO MERGE", {"checks": [self.GREEN, {**self.check(3, "FAILURE"), "name": "Optional"}]}),
            ("`SDD gates` hasn't started", {"checks": []}),
            # A job that waits for others isn't listed yet (#478).
            ("`SDD gates` hasn't started yet (running: `Foundation CI`)", {"checks": [], "runs": [
                {"path": ".github/workflows/ci.yml", "name": "Foundation CI", "head_sha": HEAD, "head_branch": "feature"},
                {"path": ".github/workflows/ci.yml", "name": "Old CI", "head_sha": "b" * 40, "head_branch": "feature"},
                {**run, "name": "SDD review triage", "display_title": "SDD review triage", "head_sha": HEAD}]}),
            ("draft: Titel – ä\n    missing: to be marked ready for review; a person's answer (`sdd:needs-input`)",
             {"isDraft": True, "labels": {"nodes": [{"name": "sdd:needs-input"}]}}),
            ("`SDD gates` is running", {"checks": [self.GREEN, self.check(3, None)]}),
            ("`SDD gates` failed: https://run3", {"checks": [self.GREEN, self.check(3, "FAILURE")]}),
            ("`SDD gates` was canceled: https://run3", {"checks": [self.check(3, "CANCELLED")]}),
            ("still counts, rerun it: https://run1",
             {"checks": [self.check(1, "FAILURE"), self.GREEN], "mergeStateStatus": "BLOCKED"}),
            ("GitHub blocks the merge", {"mergeStateStatus": "BLOCKED"}),
            ("conflicts with `main`", {"mergeable": "CONFLICTING", "mergeStateStatus": "DIRTY"}),
            ("draft: Titel – ä\n    missing: to be marked ready for review", {"isDraft": True}),
            ("1 open finding\n    11 app.py", {"findings": ["    11 app.py"]}),
            ("needs an approving review", {"reviewDecision": "REVIEW_REQUIRED"}),
            ("merge queue, place 3 (awaiting checks)",
             {"mergeQueueEntry": {"position": 3, "state": "AWAITING_CHECKS"}, "mergeStateStatus": "UNSTABLE"}),
            ("merge queue, place 3 (awaiting checks): Titel – ä\n    missing: `SDD gates` is running",
             {"mergeQueueEntry": {"position": 3, "state": "AWAITING_CHECKS"}, "checks": [self.check(3, None)]}),
            ("READY TO MERGE (into `next`)", {"baseRefName": "next"}),
            # GitHub lists a dispatched round under the default branch.
            ("a triage round is running",
             {"runs": [{**run, "display_title": "SDD review triage: PR #7", "head_branch": "main"}]}),
            ("a triage round is running", {"labels": {"nodes": [{"name": "sdd:review-triage"}]}}),
            ("READY TO MERGE", {"runs": [{**run, "display_title": "SDD review triage: PR #77", "head_branch": "main"},
                                         {**run, "display_title": "SDD review triage", "head_branch": "feature"}]}),
            ("a Copilot review is running", {"runs": [
                {**run, "path": "dynamic/agents/copilot-pull-request-reviewer", "display_title": "Review",
                 "head_branch": "feature"}]}),
        ):
            with self.subTest(expected=expected, given=given):
                self.assertIn(expected, self.describe(**given))

    def test_held_runs_of_copilots_reviews_dont_count(self):
        held = {"id": 1, "event": "pull_request_review", "actor": {"login": "Copilot"}}
        real = {"id": 2, "event": "pull_request_review", "actor": {"login": "owner"}}
        with mock.patch.object(tool.sweep, "gh_pages", return_value=[{"workflow_runs": [held, real]}]):
            self.assertEqual(tool.active_runs(REPO), [real])

    def test_a_finding_says_who_acts_next(self):
        footer = "\n<!-- gh-aw-agentic-workflow: x, workflow_id: sdd-review-triage, run: y -->"
        escalated = thread(11, comment(12, "🙋 **Escalated:** unclear" + footer, "github-actions"))
        resolved = {**thread(11), "isResolved": True, "resolvedBy": {"login": "owner"}}
        for expected, found in (("waits for triage", thread(11)), ("waits for a person", escalated), ("", resolved)):
            with self.subTest(expected=expected):
                line = tool.finding_line(found, lambda login: True)
                self.assertIn(expected, line)
                self.assertEqual(bool(line), bool(expected))


if __name__ == "__main__":
    unittest.main()
