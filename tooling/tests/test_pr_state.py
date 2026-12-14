import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


notify = load("notify_pr_state", "tooling/ci/notify.py")
status_block = load("status_block", "tooling/ci/status_block.py")
GATES = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"

BOT = {"login": "github-actions[bot]"}


def pull(number=7, mergeable=False, state="dirty", ref="copilot/x", sha="a" * 40, repo="o/r",
         body="Closes #3\n\nSummary", draft=False):
    return {"number": number, "state": "open", "mergeable": mergeable, "mergeable_state": state, "draft": draft,
            "user": {"login": "alice"}, "body": body, "base": {"ref": "main"},
            "head": {"ref": ref, "sha": sha, "repo": {"full_name": repo}}}


class ConflictNoticeTest(unittest.TestCase):
    def run_conflict(self, pulls, comments=(), argv=(), team="alice bob", fail=()):
        """Runs `notify.py conflict`; `pulls` maps a number to the reads of that pull request in order.
        Posting on a number in `fail` fails like a refused API call."""
        reads = {str(n): list(seq) for n, seq in pulls.items()}
        posted, listed = [], []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                if any(args[3] == f"repos/o/r/issues/{n}/comments" for n in fail):
                    raise subprocess.CalledProcessError(1, args, stderr="HTTP 403: Resource not accessible")
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            if args[:2] == ("api", "repos/o/r/issues/3"):
                return json.dumps({"user": {"login": "carol"}})
            number = args[1].rsplit("/", 1)[-1]
            seq = reads[number]
            return json.dumps(seq.pop(0) if len(seq) > 1 else seq[0])

        def gh_list(path):
            listed.append(path)
            if "/comments" in path:
                return list(comments)
            return [seq[0] for seq in reads.values()]

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team}), \
                patch.object(notify, "gh", side_effect=gh), \
                patch.object(notify, "gh_list", side_effect=gh_list), \
                patch.object(notify.time, "sleep"), redirect_stdout(StringIO()):
            self.code = notify.main(["conflict", *argv])
        return posted, listed

    def test_skips_drafts(self):
        posted, _ = self.run_conflict({7: [pull(draft=True)], 8: [pull(number=8)]})
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(self.run_conflict({7: [pull(draft=True)]}, argv=["--number", "7"])[0], [])

    def test_a_refused_comment_doesnt_stop_the_scan(self):
        posted, _ = self.run_conflict({7: [pull()], 8: [pull(number=8)]}, fail=(7,))
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(self.code, 1, "the run fails so the refusal is visible")

    def test_mentions_the_requester_and_maintainers_once_per_head_commit(self):
        posted, _ = self.run_conflict({7: [pull()]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        path, body = posted[0]
        self.assertEqual(path, "repos/o/r/issues/7/comments")
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: this pull request conflicts with `main`"))
        self.assertIn("`@copilot merge main into this branch and resolve the conflicts`", body)
        self.assertIn(f"<!-- sdd-notify:conflict head={'a' * 40} -->", body)
        # The same head commit was already announced: nothing new.
        announced = {"user": BOT, "created_at": "2026-12-07T12:00:00Z", "body": body}
        self.assertEqual(self.run_conflict({7: [pull()]}, [announced], ["--number", "7"])[0], [])
        # A new head commit that still conflicts is a new round; a forged marker doesn't count.
        forged = {**announced, "user": {"login": "mallory"}, "body": body.replace("a" * 40, "b" * 40)}
        self.assertEqual(len(self.run_conflict({7: [pull(sha="b" * 40)]}, [announced, forged],
                                               ["--number", "7"])[0]), 1)

    def test_waits_for_github_to_compute_mergeability(self):
        unknown = pull(mergeable=None, state="unknown")
        self.assertEqual(len(self.run_conflict({7: [unknown, unknown, pull()]}, argv=["--number", "7"])[0]), 1)
        clean = pull(mergeable=True, state="clean")
        self.assertEqual(self.run_conflict({7: [unknown, clean]}, argv=["--number", "7"])[0], [])

    def test_notifies_the_requester_for_a_closing_keyword_with_a_colon(self):
        posted, _ = self.run_conflict({7: [pull(body="Closes: #3\n\nSummary")]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0][1].startswith("🔔 @carol @alice @bob:"))

    def test_checks_only_this_repositorys_pull_requests(self):
        posted, listed = self.run_conflict({7: [pull()], 8: [pull(number=8, repo="fork/r")],
                                            9: [pull(number=9, mergeable=True, state="blocked")]})
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        self.assertIn("repos/o/r/pulls?state=open&per_page=100", listed)

    def test_peoples_own_branches_get_the_manual_steps(self):
        posted, _ = self.run_conflict({7: [pull(ref="feature", body="No issue")]}, argv=["--number", "7"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @alice @bob:"), "no issue: the author is the requester")
        self.assertIn("**Resolve conflicts**", body)
        self.assertNotIn("@copilot", body)

    def test_closing_issue(self):
        self.assertEqual(notify.closing_issue("Fixes #12 and closes #13"), "12")
        self.assertEqual(notify.closing_issue("Refs #3"), "")


class HarnessNoticeTest(unittest.TestCase):
    CHANGE = "c" * 40
    OTHER_CHANGE = "d" * 40
    MERGE = "m" * 40

    def run_harness(self, pr, status="behind", comments=(), timeline=(), merge_ref_error=None, argv=("--number", "7"),
                    history="behind", other_status="ahead", same_timestamp=False):
        """Mock the relationship of OTHER_CHANGE to CHANGE (`history`) and of the PR merge to each."""
        posted, calls = [], []

        def gh(*args, **kwargs):
            calls.append(args)
            if args[:3] == ("api", "--method", "POST"):
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            path = args[1]
            if path == "repos/o/r":
                return json.dumps({"default_branch": "main"})
            if path.startswith("repos/o/r/commits?sha=main&path="):
                triage = "sdd-review-triage" in path
                date = "2026-12-08T12:00:00Z" if same_timestamp or triage else "2026-12-01T00:00:00Z"
                return json.dumps([{"sha": self.CHANGE if triage else self.OTHER_CHANGE,
                                    "commit": {"committer": {"date": date}}}])
            if path == "repos/o/r/issues/3":
                return json.dumps({"user": {"login": "carol"}})
            if path == "repos/o/r/git/ref/pull/7/merge":
                if merge_ref_error is not None:
                    raise subprocess.CalledProcessError(1, args, stderr=merge_ref_error)
                return json.dumps({"object": {"sha": self.MERGE}})
            if path == f"repos/o/r/compare/{self.CHANGE}...{self.MERGE}?per_page=1":
                return json.dumps({"status": status})
            if path == f"repos/o/r/compare/{self.OTHER_CHANGE}...{self.MERGE}?per_page=1":
                return json.dumps({"status": other_status})
            if path == f"repos/o/r/compare/{self.CHANGE}...{self.OTHER_CHANGE}?per_page=1":
                return json.dumps({"status": history})
            if path == "repos/o/r/pulls/7":
                return json.dumps(pr)
            raise AssertionError(f"unexpected gh call: {args}")

        def gh_list(path):
            if path.endswith("/comments?per_page=100"):
                return list(comments)
            if path.endswith("/timeline?per_page=100"):
                return list(timeline)
            if path == "repos/o/r/pulls?state=open&base=main&per_page=100":
                return [pr]
            raise AssertionError(f"unexpected list: {path}")

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice bob"}), \
                patch.object(notify, "gh", side_effect=gh), patch.object(notify, "gh_list", side_effect=gh_list), \
                patch.object(notify.time, "sleep"), redirect_stdout(StringIO()) as output:
            self.code = notify.main(["harness", *argv])
        self.output = output.getvalue()
        return posted, calls

    def test_asks_once_per_change_to_update_a_pull_request_with_an_older_merge_commit(self):
        ready = pull(mergeable=True, state="clean", ref="feature/x")
        posted, _ = self.run_harness(ready)
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: this pull request still runs an older copy"))
        self.assertIn(f"does not include `{self.CHANGE[:7]}` from `main`", body)
        self.assertIn("Select **Update branch**", body)
        self.assertIn(f"<!-- sdd-notify:harness sha={self.CHANGE} -->", body)
        announced = {"user": BOT, "created_at": "2026-12-08T13:00:00Z", "body": body}
        self.assertEqual(self.run_harness(ready, comments=[announced])[0], [], "once per change")
        older = {**announced, "body": body.replace(self.CHANGE, "e" * 40)}
        self.assertEqual(len(self.run_harness(ready, status="diverged", comments=[older])[0]), 1)
        self.assertEqual(self.run_harness(pull(mergeable=True, state="clean"), argv=())[0][0][0],
                         "repos/o/r/issues/7/comments", "the scan lists open pull requests into main")

    def test_notices_the_descendant_when_watched_changes_have_the_same_timestamp(self):
        ready = pull(mergeable=True, state="clean")
        posted, _ = self.run_harness(ready, status="ahead", history="ahead", other_status="behind",
                                     same_timestamp=True)
        self.assertEqual(len(posted), 1)
        self.assertIn(f"<!-- sdd-notify:harness sha={self.OTHER_CHANGE} -->", posted[0][1])
        self.assertNotIn(self.CHANGE, posted[0][1])

    def test_checks_both_changes_from_divergent_histories(self):
        ready = pull(mergeable=True, state="clean")
        posted, _ = self.run_harness(ready, status="ahead", history="diverged", other_status="diverged")
        self.assertEqual(len(posted), 1)
        self.assertIn(f"<!-- sdd-notify:harness sha={self.OTHER_CHANGE} -->", posted[0][1])
        self.assertNotIn(self.CHANGE, posted[0][1])
        posted, _ = self.run_harness(ready, status="behind", history="diverged", other_status="behind")
        self.assertEqual(len(posted), 1, "group missing changes in a single comment")
        for sha in (self.CHANGE, self.OTHER_CHANGE):
            self.assertIn(f"<!-- sdd-notify:harness sha={sha} -->", posted[0][1])
        announced = {"user": BOT, "created_at": "2026-12-08T13:00:00Z", "body": posted[0][1]}
        self.assertEqual(self.run_harness(ready, history="diverged", other_status="behind",
                                          comments=[announced])[0], [])

    def test_skips_current_conflicted_draft_and_ineligible_pull_requests(self):
        ready = pull(mergeable=True, state="clean")
        for status in ("ahead", "identical"):
            self.assertEqual(self.run_harness(ready, status=status)[0], [])
        for pr in (pull(), pull(mergeable=None, state="unknown"), pull(mergeable=True, state="clean", draft=True),
                   pull(mergeable=True, state="clean", repo="fork/r"),
                   {**ready, "base": {"ref": "release"}}):
            posted, calls = self.run_harness(pr)
            self.assertEqual(posted, [])
            self.assertFalse(any("/git/ref/pull/" in c[1] for c in calls if len(c) > 1))

    def test_skips_a_missing_merge_ref(self):
        ready = pull(mergeable=True, state="clean")
        posted, _ = self.run_harness(ready, merge_ref_error="gh: Not Found (HTTP 404)\n")
        self.assertEqual(posted, [])
        self.assertEqual(self.code, 0)
        self.assertIn("#7: has no merge commit.", self.output)

    def test_other_merge_ref_errors_fail_the_scan(self):
        ready = pull(mergeable=True, state="clean")
        for error in ("gh: API rate limit exceeded (HTTP 403)", "gh: Service Unavailable (HTTP 503)",
                      "gh: error connecting to api.github.com"):
            with self.subTest(error=error):
                posted, _ = self.run_harness(ready, merge_ref_error=error)
                self.assertEqual(posted, [])
                self.assertEqual(self.code, 1)
                self.assertIn(f"::warning::Couldn't check or comment on #7: {error}", self.output)
                self.assertNotIn("has no merge commit", self.output)

    def test_the_scan_runs_in_its_own_job_on_default_branch_pushes(self):
        workflow = (ROOT / ".github/workflows/sdd-conflicts.yml").read_text(encoding="utf-8")
        conflicts, harness = workflow.split("\n  conflicts:\n", 1)[1].split("\n  harness:\n", 1)
        self.assertNotIn("notify.py harness", conflicts)
        self.assertIn("group: sdd-harness-freshness\n", harness)
        self.assertIn("github.ref == format('refs/heads/{0}', github.event.repository.default_branch)", harness)
        self.assertIn("python3 tooling/ci/notify.py harness\n", harness)

    def test_asks_copilot_to_merge_while_its_session_works(self):
        ready = pull(mergeable=True, state="clean")
        working = [{"event": "copilot_work_started", "created_at": "2026-12-08T13:00:00Z"}]
        body = self.run_harness(ready, timeline=working)[0][0][1]
        self.assertIn("Copilot is still working on this pull request, so don't push to its branch now", body)
        self.assertIn("`@copilot merge main into this branch`", body)
        self.assertNotIn("Update branch", body)
        done = [*working, {"event": "copilot_work_finished", "created_at": "2026-12-08T13:05:00Z"}]
        self.assertIn("Select **Update branch**", self.run_harness(ready, timeline=done)[0][0][1])



class HeldRunsNoticeTest(unittest.TestCase):
    PUSHED = "a" * 40

    def run_held(self, pr=None, runs=(), comments=(), agent_token="true", started=()):
        """Runs `notify.py held` for triage's push PUSHED on #7 with the given held (and all started) runs."""
        pr = pr or {**pull(mergeable=True, state="blocked", ref="feature"), "state": "open"}
        posted = []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            path = args[1]
            if path == "repos/o/r/pulls/7":
                return json.dumps(pr)
            if path == "repos/o/r/issues/3":
                return json.dumps({"user": {"login": "carol"}})
            if path == (f"repos/o/r/actions/runs?head_sha={self.PUSHED}&event=pull_request"
                        "&status=action_required&per_page=100"):
                return json.dumps({"workflow_runs": list(runs)})
            if path == f"repos/o/r/actions/runs?head_sha={self.PUSHED}&event=pull_request&per_page=100":
                return json.dumps({"workflow_runs": [*runs, *started]})
            raise AssertionError(f"unexpected gh call: {args}")

        def gh_list(path):
            if path == "repos/o/r/issues/7/comments?per_page=100":
                return list(comments)
            raise AssertionError(f"unexpected list: {path}")

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice bob"}), \
                patch.object(notify, "gh", side_effect=gh), patch.object(notify, "gh_list", side_effect=gh_list), \
                redirect_stdout(StringIO()):
            self.assertEqual(notify.main(["held", "--number", "7", "--sha", self.PUSHED,
                                          "--agent-token", agent_token]), 0)
        return posted

    def held_run(self, run_id, name, repo="o/r"):
        return {"id": run_id, "name": name, "html_url": f"https://github.com/o/r/actions/runs/{run_id}",
                "head_repository": {"full_name": repo}}

    def test_asks_once_per_pushed_commit_to_approve_its_held_runs(self):
        runs = [self.held_run(1, "CI"), self.held_run(2, "SDD gates"), self.held_run(3, "CI", repo="fork/r")]
        posted = self.run_held(runs=runs)
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: GitHub holds the checks that review triage's push "
                                        "`aaaaaaa` started ([CI](https://github.com/o/r/actions/runs/1), "
                                        "[SDD gates](https://github.com/o/r/actions/runs/2))"), body)
        self.assertIn("**Approve workflows to run**", body)
        self.assertIn(f"<!-- sdd-notify:held head={self.PUSHED} -->", body)
        announced = {"user": BOT, "created_at": "2026-12-09T10:00:00Z", "body": body}
        self.assertEqual(self.run_held(runs=runs, comments=[announced]), [], "once per pushed commit")

    def test_stays_quiet_without_held_runs_or_once_the_head_moved(self):
        self.assertEqual(self.run_held(runs=[self.held_run(3, "CI", repo="fork/r")]), [])
        moved = {**pull(mergeable=True, state="blocked", sha="b" * 40), "state": "open"}
        self.assertEqual(self.run_held(pr=moved, runs=[self.held_run(1, "CI")]), [])
        closed = {**pull(mergeable=True, state="blocked"), "state": "closed"}
        self.assertEqual(self.run_held(pr=closed, runs=[self.held_run(1, "CI")]), [])

    def test_asks_once_for_a_push_when_a_github_token_push_started_no_runs(self):
        # #112: without GH_AW_AGENT_TOKEN, triage pushed with GITHUB_TOKEN; a private repository starts no runs.
        posted = self.run_held(agent_token="false")
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: review triage pushed `aaaaaaa` with `GITHUB_TOKEN` "
                                        "because the `GH_AW_AGENT_TOKEN` secret isn't set"), body)
        self.assertIn("Close and reopen the pull request, or push a commit", body)
        self.assertIn("docs/setup.md#secrets-for-the-agentic-workflows", body)
        announced = {"user": BOT, "created_at": "2026-12-09T10:00:00Z", "body": body}
        self.assertEqual(self.run_held(agent_token="false", comments=[announced]), [], "once per pushed commit")
        # With the secret, or once a run of the push started (a fork's doesn't count), nothing to ask.
        self.assertEqual(self.run_held(), [])
        self.assertEqual(self.run_held(agent_token="false", started=[self.held_run(4, "CI")]), [])
        self.assertEqual(len(self.run_held(agent_token="false", started=[self.held_run(4, "CI", repo="fork/r")])), 1)


class DivertedNoticeTest(unittest.TestCase):
    def run_diverted(self, reviews=(), comments=(), state="open"):
        """Runs `notify.py diverted` for #7 (branch `copilot/x`) with these open pull requests into the branch."""
        pr = {**pull(mergeable=True, state="blocked"), "state": state}
        posted, listed = [], []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            if args[1] == "repos/o/r/pulls/7":
                return json.dumps(pr)
            if args[1] == "repos/o/r/issues/3":
                return json.dumps({"user": {"login": "carol"}})
            raise AssertionError(f"unexpected gh call: {args}")

        def gh_list(path):
            listed.append(path)
            if path == "repos/o/r/pulls?state=open&base=copilot%2Fx&per_page=100":
                return list(reviews)
            if path == "repos/o/r/issues/7/comments?per_page=100":
                return list(comments)
            raise AssertionError(f"unexpected list: {path}")

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice"}), \
                patch.object(notify, "gh", side_effect=gh), patch.object(notify, "gh_list", side_effect=gh_list), \
                redirect_stdout(StringIO()):
            self.assertEqual(notify.main(["diverted", "--number", "7"]), 0)
        return posted, listed

    @staticmethod
    def review(number, title="[review] fix(x): y", labels=("needs-review",)):
        return {"number": number, "title": title, "labels": [{"name": n} for n in labels]}

    def test_announces_each_review_pull_request_once(self):
        # As gh-aw opened #93 for #90: `[review] <title>`, label needs-review, into the pull request's branch.
        reviews = [self.review(93), self.review(94, title="Unrelated"), self.review(95, labels=())]
        posted, _ = self.run_diverted(reviews)
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @carol @alice: review triage's fixes weren't pushed to this branch."))
        self.assertIn("gh-aw opened #93 into this branch", body)
        self.assertIn("`Applied in ...`", body)
        self.assertIn("<!-- sdd-notify:diverted review=93 -->", body)
        self.assertNotIn("#94", body)
        announced = {"user": BOT, "created_at": "2026-12-09T10:00:00Z", "body": body}
        self.assertEqual(self.run_diverted(reviews, comments=[announced])[0], [], "once per review pull request")
        self.assertEqual(len(self.run_diverted([*reviews, self.review(96)], comments=[announced])[0]), 1)

    def test_stays_quiet_without_a_review_pull_request(self):
        posted, listed = self.run_diverted()
        self.assertEqual(posted, [])
        self.assertNotIn("repos/o/r/issues/7/comments?per_page=100", listed)
        self.assertEqual(self.run_diverted([self.review(93)], state="closed")[0], [])
    CHECKED_OUT_SHA = "a" * 40

    def run_ready(self, phase="sdd:review", ref="copilot/x", events=(), comments=(), ready=True,
                  head_at_post=CHECKED_OUT_SHA, draft_at_post=True):
        pr = {"draft": True, "state": "open", "user": {"login": "alice"},
              "head": {"ref": ref, "sha": self.CHECKED_OUT_SHA},
              "created_at": "2026-12-07T08:00:00Z"}
        live_pr = {**pr, "draft": draft_at_post, "head": {**pr["head"], "sha": head_at_post}}
        pr_reads = iter([pr, live_pr])
        posted, checked = [], []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                posted.append(kwargs.get("input_text", ""))
                return "{}"
            return json.dumps(next(pr_reads) if args[1] == "repos/o/r/pulls/7" else {"user": {"login": "carol"}})

        def merge_ready(ledger_dir):
            checked.append(ledger_dir)
            return ready

        lists = {"/events": events, "/comments": comments}
        env = {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice bob", "PHASE": phase, "LEDGER_DIR": "specs/003-x"}
        with patch.dict(os.environ, env), \
                patch.object(notify, "gh", side_effect=gh), \
                patch.object(notify, "merge_ready", side_effect=merge_ready), \
                patch.object(notify.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                patch.object(notify, "gh_list", side_effect=lambda path: list(next(
                    v for k, v in lists.items() if k in path))), redirect_stdout(StringIO()):
            notify.main(["ready", "--number", "7", "--issue", "3"])
        self.assertTrue(set(checked) <= {"specs/003-x"})
        return posted

    def test_asks_once_per_draft_round_to_mark_copilots_finished_draft_ready(self):
        posted = self.run_ready()
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0].startswith("🔔 @carol @alice @bob: Copilot finished"))
        self.assertIn("**Ready for review**", posted[0])
        asked = {"user": BOT, "created_at": "2026-12-07T09:00:00Z", "body": posted[0]}
        self.assertEqual(self.run_ready(comments=[asked]), [])
        back_to_draft = {"event": "convert_to_draft", "created_at": "2026-12-07T10:00:00Z"}
        self.assertEqual(len(self.run_ready(events=[back_to_draft], comments=[asked])), 1)
        asked_again = {**asked, "created_at": "2026-12-07T11:00:00Z"}
        self.assertEqual(self.run_ready(events=[back_to_draft], comments=[asked, asked_again]), [])

    def test_only_copilots_drafts_whose_ledger_is_ready_to_merge(self):
        self.assertEqual(self.run_ready(phase="sdd:implement"), [])
        self.assertEqual(self.run_ready(ref="feature"), [])
        self.assertEqual(self.run_ready(ready=False), [], "unchecked tasks or open questions")

    def test_does_not_announce_a_draft_whose_head_moved_before_posting(self):
        self.assertEqual(self.run_ready(head_at_post="b" * 40), [])

    def test_does_not_announce_a_pr_already_marked_ready_before_posting(self):
        self.assertEqual(self.run_ready(draft_at_post=False), [])

    def test_merge_ready_runs_the_ledgers_merge_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "specs" / "003-x"
            d.mkdir(parents=True)
            subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d), "--issue", "3"],
                           check=True, capture_output=True)
            with patch.object(notify, "GATES", GATES):
                self.assertFalse(notify.merge_ready(str(d)))
                self.assertFalse(notify.merge_ready(""))
                passed = ["clarify=passed", "plan=done", "tasks=done", "analyze=passed", "approval=approved",
                          "approved_by=@octocat", "implement=done", "converge=converged", "awaiting=none"]
                subprocess.run([sys.executable, str(GATES), "set", "--feature-dir", str(d), *passed],
                               check=True, capture_output=True)
                (d / "spec.md").write_text("# Spec\n", encoding="utf-8")
                (d / "tasks.md").write_text("- [ ] T001 Build it\n", encoding="utf-8")
                self.assertFalse(notify.merge_ready(str(d)), "an unchecked task")
                (d / "tasks.md").write_text("- [x] T001 Build it\n", encoding="utf-8")
                self.assertTrue(notify.merge_ready(str(d)))


class DeniedNoticeTest(unittest.TestCase):
    def run_denied(self, scan, comments=(), state="open"):
        """Runs `notify.py denied` for #7 with this denial scan (a dict, or None for no file)."""
        pr = {**pull(mergeable=True, state="blocked"), "state": state}
        posted, called = [], []

        def gh(*args, **kwargs):
            called.append(args)
            if args[:3] == ("api", "--method", "POST"):
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            if args[1] == "repos/o/r/pulls/7":
                return json.dumps(pr)
            if args[1] == "repos/o/r/issues/3":
                return json.dumps({"user": {"login": "carol"}})
            raise AssertionError(f"unexpected gh call: {args}")

        def gh_list(path):
            if path == "repos/o/r/issues/7/comments?per_page=100":
                return list(comments)
            raise AssertionError(f"unexpected list: {path}")

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "denials.json")
            if scan is not None:
                path.write_text(json.dumps(scan), encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice"}), \
                    patch.object(notify, "gh", side_effect=gh), patch.object(notify, "gh_list", side_effect=gh_list), \
                    redirect_stdout(StringIO()):
                self.assertEqual(notify.main(["denied", "--number", "7", "--file", str(path)]), 0)
        return posted, called

    def test_names_the_fix_once_per_denied_command_or_host(self):
        # #131: the north-star rounds were denied `pwsh` (its project check) and URLs on learn.microsoft.com.
        scan = {"commands": ["pwsh", "curl", "gh"], "hosts": ["learn.microsoft.com"]}
        posted, _ = self.run_denied(scan)
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @carol @alice: review triage was denied something it tried"), body)
        self.assertIn("- `pwsh`: if it runs one of your project checks, add `\"pwsh:*\"` to `tools.bash` in "
                      "`.github/workflows/sdd-review-triage.md`", body)
        self.assertIn("matches the command name only", body)
        self.assertIn("- `curl`: don't allow it", body)
        self.assertIn("- `gh`: don't allow it. The sandbox has no GitHub token", body)
        self.assertIn("- A URL on `learn.microsoft.com`: if triage should check sources there, add "
                      "`learn.microsoft.com` to `network.allowed` and uncomment `web-fetch:`", body)
        self.assertIn("docs/setup.md#let-review-triage-run-your-checks-and-read-sources", body)
        for m in ("command=pwsh", "command=curl", "command=gh", "host=learn.microsoft.com"):
            self.assertIn(f"<!-- sdd-notify:denied {m} -->", body)
        # Later rounds announce only what's new.
        announced = {"user": BOT, "created_at": "2026-12-13T10:00:00Z", "body": body}
        self.assertEqual(self.run_denied(scan, comments=[announced])[0], [], "once per command and host")
        again = self.run_denied({"commands": ["pwsh", "npm"], "hosts": ["learn.microsoft.com"]}, comments=[announced])[0]
        self.assertEqual(len(again), 1)
        self.assertIn("`\"npm:*\"`", again[0][1])
        self.assertNotIn("pwsh", again[0][1])
        # Someone else's comment with the marker doesn't suppress the notice.
        forged = {"user": {"login": "mallory"}, "created_at": "2026-12-13T10:00:00Z", "body": body}
        self.assertEqual(len(self.run_denied(scan, comments=[forged])[0]), 1)

    def test_distinguishes_denied_commands_with_plus_signs_across_rounds(self):
        posted, _ = self.run_denied({"commands": ["clang"]})
        prior = [{"user": BOT, "created_at": "2026-12-13T10:00:00Z", "body": posted[0][1]}]

        scan = {"commands": ["clang", "clang++"]}
        posted, _ = self.run_denied(scan, comments=prior)
        self.assertEqual(len(posted), 1)
        body = posted[0][1]
        self.assertIn('`"clang++:*"`', body)
        self.assertIn("<!-- sdd-notify:denied command=clang++ -->", body)
        self.assertNotIn("<!-- sdd-notify:denied command=clang -->", body)

        prior.append({"user": BOT, "created_at": "2026-12-13T11:00:00Z", "body": body})
        self.assertEqual(self.run_denied(scan, comments=prior)[0], [])

    def test_stays_quiet_without_a_valid_denial(self):
        # No scan, an empty one, or only invalid entries (validated again here): no API calls at all.
        for scan in (None, {}, {"commands": [], "hosts": []}, "not an object",
                     {"commands": ["rm -rf /", "`x`", 7], "hosts": ["Example.COM", "localhost", "a..b"]}):
            with self.subTest(scan=scan):
                self.assertEqual(self.run_denied(scan), ([], []))
        self.assertEqual(self.run_denied({"commands": ["pwsh"]}, state="closed")[0], [])


class StatusBlockTest(unittest.TestCase):
    QUESTIONS = "---\nfeature: 003-x\ngate: analyze\nround: 2\nstatus: open\n---\n\n# Open questions\n\n## Q1: Keep the review trigger?\n"
    CHECKED_OUT_SHA = "a" * 40

    def ledger(self, tmp, questions=QUESTIONS):
        d = Path(tmp) / "specs" / "003-x"
        d.mkdir(parents=True)
        subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d), "--issue", "3"],
                       check=True, capture_output=True)
        (d / "spec.md").write_text("# Spec\n", encoding="utf-8")
        if questions:
            (d / "questions.md").write_text(questions, encoding="utf-8")
        return d

    def test_render_links_existing_artifacts_and_lists_open_questions(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp)
            block = status_block.render("| Gate |", d, "https://h/o/r/blob/copilot/x")
            self.assertTrue(block.startswith("<!-- sdd-status:start -->") and block.endswith("<!-- sdd-status:end -->"))
            self.assertIn(f"[spec](https://h/o/r/blob/copilot/x/{d.as_posix()}/spec.md)", block)
            self.assertIn("[questions](", block)
            self.assertNotIn("[plan](", block, "only artifacts that exist")
            self.assertIn("- **Q1**: Keep the review trigger?", block)
            (d / "questions.md").write_text(self.QUESTIONS.replace("status: open", "status: answered"), encoding="utf-8")
            self.assertNotIn("**Q1**", status_block.render("| Gate |", d, "https://h"))

    def test_render_preserves_full_template_questions_and_recommendations(self):
        questions = self.QUESTIONS.replace("Keep the review trigger?", "Severity threshold") + """
**Question:** Which severity threshold should block
the merge?

Why it matters: This decides when to ask for a maintainer.

**Recommended:** Option A: Block high-severity findings,
and record lower-severity findings as risks.

| Option | Description |
| --- | --- |
| A | Block high-severity findings |

## Q2: Approval

**Question:** Do you approve the plan?

<!--
## Q3: Example only

**Question:** Should this template example be shown?
-->
"""
        with tempfile.TemporaryDirectory() as tmp:
            block = status_block.render("| Gate |", self.ledger(tmp, questions), "https://h")
        self.assertIn("- **Q1**: Which severity threshold should block the merge? "
                      "(recommended: Option A: Block high-severity findings, "
                      "and record lower-severity findings as risks.)", block)
        self.assertIn("- **Q2**: Do you approve the plan?\n", block)
        self.assertIn("`@copilot Q1: B, Q2: yes`", block)
        self.assertNotIn("Severity threshold\n", block)
        self.assertNotIn("Why it matters", block)
        self.assertNotIn("| Option |", block)
        self.assertNotIn("Q3", block)

    def test_replace_block_touches_only_the_marked_text(self):
        block = "<!-- sdd-status:start -->\nnew\n<!-- sdd-status:end -->"
        body = "Closes #3\r\n\r\nSummary\r\n<!-- sdd-status:start -->\r\nold\r\n<!-- sdd-status:end -->\r\nTail"
        self.assertEqual(status_block.replace_block(body, block), f"Closes #3\r\n\r\nSummary\r\n{block}\r\nTail")
        self.assertIsNone(status_block.replace_block(f"x\n{block}\ny", block), "already current")
        self.assertIsNone(status_block.replace_block("No markers here", block))
        self.assertIsNone(status_block.replace_block(None, block))

    def test_main_writes_the_description_only_when_the_block_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            pr = {"head": {"sha": self.CHECKED_OUT_SHA},
                  "body": "Closes #3\n\n<!-- sdd-status:start -->\nstale\n<!-- sdd-status:end -->\n\nSuffix"}
            patched = []

            def gh(*args, input_text=None):
                if args[:3] == ("api", "--method", "PATCH"):
                    patched.append(input_text)
                    pr["body"] = input_text
                    return "{}"
                return json.dumps(pr)

            env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SERVER_URL": "https://github.com"}
            with patch.dict(os.environ, env), patch.object(status_block, "GATES", GATES), \
                    patch.object(status_block.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                    patch.object(status_block, "gh", side_effect=gh), redirect_stdout(StringIO()):
                status_block.main(["--number", "7", "--ledger-dir", str(d)])
                status_block.main(["--number", "7", "--ledger-dir", str(d)])
            self.assertEqual(len(patched), 1)
            self.assertTrue(patched[0].startswith("Closes #3\n\n<!-- sdd-status:start -->"))
            self.assertTrue(patched[0].endswith("<!-- sdd-status:end -->\n\nSuffix"))
            self.assertIn("**Issue** #3", patched[0])
            self.assertIn(f"/blob/{self.CHECKED_OUT_SHA}/", patched[0])
            self.assertNotIn("stale", patched[0])

    def test_main_does_not_write_when_the_pull_request_head_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            pr = {"head": {"sha": "b" * 40},
                  "body": "<!-- sdd-status:start -->\nnewer run\n<!-- sdd-status:end -->"}
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r"}), \
                    patch.object(status_block, "GATES", GATES), \
                    patch.object(status_block.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                    patch.object(status_block, "gh", return_value=json.dumps(pr)) as gh, \
                    redirect_stdout(StringIO()) as stdout:
                self.assertEqual(status_block.main(["--number", "7", "--ledger-dir", str(d)]), 0)
            gh.assert_called_once_with("api", "repos/o/r/pulls/7")
            self.assertIn("head changed", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
