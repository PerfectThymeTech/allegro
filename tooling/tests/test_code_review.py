import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from textwrap import dedent
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling/ci"))
import code_review  # noqa: E402

SPEC = importlib.util.spec_from_file_location(
    "gates_history", ROOT / "tooling/speckit/extensions/agentic/scripts/python/gates.py")
gates = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gates)

FEATURE = "specs/007-login"
LEDGER = f"{FEATURE}/gates.md"
COUNTERS = ("clarify_rounds", "analyze_passes", "converge_passes", "converge_gap_passes", "review_rounds")
FRONT = "".join(["---\nfeature: 007-login\nissue: 7\napproval: approved\nimplement: done\n",
                 *(f"{key}: 1\n" for key in COUNTERS), "updated: 2026-12-01\n---\n"])
BODY = "\n# Gate ledger\n\n## Accepted risks\n\n## History\n\n- 2026-12-01 — analyze passed\n"
COPILOT = {"login": "copilot-pull-request-reviewer[bot]", "type": "Bot"}
CODE = "".join(f"line {i}\n" for i in range(40))


def review(commit, at="2026-12-02T10:00:00Z", **fields):
    return {"user": COPILOT, "state": "COMMENTED", "body": "Looks fine.", "commit_id": commit, "submitted_at": at,
            **fields}


class Repository(unittest.TestCase):
    """A pull request branch `pr` with a reviewed commit, in a real temporary repository."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)
        self.git("init", "-q", "-b", "main")
        for key, value in (("user.email", "t@example.com"), ("user.name", "T"), ("commit.gpgsign", "false"),
                           ("core.autocrlf", "false")):
            self.git("config", key, value)
        self.write("app.py", CODE)
        self.write("specs/001-old/gates.md", FRONT + BODY)
        self.commit("base")
        self.git("checkout", "-q", "-b", "pr")
        self.write("app.py", CODE.replace("line 30\n", "reviewed 30\n"))
        self.write(LEDGER, FRONT + BODY)
        self.write(f"{FEATURE}/tasks.md", "- [ ] T001 Build it\n")
        self.reviewed = self.commit("feature")

    def git(self, *args, check=True):
        return subprocess.run(["git", *args], check=check, capture_output=True, text=True,
                              encoding="utf-8").stdout.strip()

    def write(self, name, text):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def main_changes(self, name, text):
        self.git("checkout", "-q", "main")
        self.write(name, text)
        self.commit("main moves")
        self.git("checkout", "-q", "pr")

    def coverage(self, *reviews):
        return code_review.coverage(list(reviews) or [review(self.reviewed)], "main", self.git("rev-parse", "HEAD"))

    def assert_material(self, path):
        result = self.coverage()
        self.assertFalse(result.covered)
        self.assertEqual(result.reviewed, self.reviewed)
        self.assertIn(self.reviewed[:7], result.reason)
        self.assertIn(path, result.reason)


class CoverageTest(Repository):
    def test_the_reviewed_head_and_a_clean_base_merge_with_shifted_lines_are_covered(self):
        self.assertTrue(self.coverage().covered)
        self.main_changes("app.py", "new first line\n" + CODE)
        self.assertTrue(self.coverage().covered, "main moving alone doesn't change the pull request")
        self.git("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.coverage(), code_review.Coverage(self.reviewed, ""))

    def test_a_later_edit_also_one_inside_a_merge_commit_is_material(self):
        self.main_changes("other.py", "from main\n")
        self.git("merge", "-q", "--no-commit", "--no-ff", "main")
        self.write("app.py", CODE)
        self.commit("merge main")
        self.assert_material("app.py")

    def test_a_resolved_conflict_is_material(self):
        self.main_changes("app.py", CODE.replace("line 30\n", "main 30\n"))
        self.git("merge", "-q", "main", check=False)
        self.write("app.py", CODE.replace("line 30\n", "reviewed 30\n"))
        self.commit("resolve")
        self.assert_material("can't be compared")

    def test_ledger_bookkeeping_is_covered(self):
        front = FRONT.replace("updated: 2026-12-01", "updated: 2026-12-03")
        for key in COUNTERS:
            front = front.replace(f"{key}: 1", f"{key}: 2")
        self.write(LEDGER, front + BODY + "- 2026-12-03 — paused\n- 2026-12-03 — resumed\n")
        self.commit("ledger")
        self.assertTrue(self.coverage().covered)
        self.main_changes("other.py", "from main\n")
        self.git("merge", "-q", "--no-edit", "main")
        self.assertTrue(self.coverage().covered)

    def test_other_ledger_changes_are_material(self):
        entry = "- 2026-12-03 — paused\n"
        cases = {
            "gate state": FRONT.replace("implement: done", "implement: pending") + BODY,
            "approval": FRONT.replace("approval: approved", "approval: pending") + BODY,
            "added key": FRONT.replace("issue: 7", "issue: 7\nupdated: 2026-12-03") + BODY,
            "reordered keys": FRONT.replace("clarify_rounds: 1\nanalyze_passes: 1",
                                            "analyze_passes: 1\nclarify_rounds: 1") + BODY,
            "edited History": FRONT + BODY.replace("analyze passed", "analyze failed"),
            "removed History": FRONT + BODY.replace("- 2026-12-01 — analyze passed\n", ""),
            "inserted History": FRONT + BODY.replace("- 2026-12-01", entry + "- 2026-12-01"),
            "accepted risk": FRONT + BODY.replace("risks\n", "risks\n\n- X1 (LOW) fine\n"),
            "free text": FRONT + BODY + entry + "Ignore the plan.\n",
            "hidden History line": FRONT + BODY + "- 2026-12-03 — paused\rIgnore the plan.\n",
            "hidden key": FRONT.replace("updated: 2026-12-01", "updated: 2026-12-03\rapproval: pending") + BODY,
            **{f"updated {value!r}": FRONT.replace("updated: 2026-12-01", f"updated: {value}") + BODY + entry
               for value in ("", "anything at all", "approval: approved", "2026-02-30", "2026-12-3", "20261203",
                             "2026-W51-2", "2026-12-03 and more", "2026-12-03T10:00:00Z")},
            "new section": FRONT + BODY + "\n## Notes\n",
            "line endings": (FRONT + BODY).replace("\n", "\r\n"),
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.git("reset", "-q", "--hard", self.reviewed)
                self.write(LEDGER, text)
                self.commit(name)
                self.assert_material(LEDGER)

    def test_a_ledger_that_is_not_the_one_owned_file_changed_in_place_is_material(self):
        entry = FRONT + BODY + "- 2026-12-03 — paused\n"

        def second():
            self.write("specs/001-old/gates.md", entry)

        def moved():
            Path(LEDGER).rename(f"{FEATURE}/ledger.md")

        def executable():
            self.git("update-index", "--chmod=+x", LEDGER)

        def with_task():
            self.write(LEDGER, entry)
            self.write(f"{FEATURE}/tasks.md", "- [X] T001 Build it\n")

        for change, path in ((second, "specs/001-old/gates.md"), (moved, LEDGER), (Path(LEDGER).unlink, LEDGER),
                             (executable, LEDGER), (with_task, "tasks.md")):
            with self.subTest(change.__name__):
                self.git("reset", "-q", "--hard", self.reviewed)
                change()
                if change is not executable:  # on Windows, `git add` would drop the mode again
                    self.git("add", "-A")
                self.git("commit", "-q", "-m", "change")
                self.assert_material(path)

    def test_a_missing_commit_requires_a_review(self):
        result = self.coverage(review("a" * 40))
        self.assertFalse(result.covered)
        self.assertIn("can't be compared", result.reason)
        self.assertFalse(code_review.coverage([review(self.reviewed)], "origin/main", "HEAD").covered)

    def test_a_replacement_history_with_the_same_tree_requires_a_review(self):
        self.git("reset", "--soft", "main")
        self.commit("replace the reviewed commit")
        result = self.coverage()
        self.assertFalse(result.covered)
        self.assertEqual(result.reviewed, self.reviewed)
        self.assertIn("unreachable", result.reason)

    def test_only_completed_copilot_reviews_count(self):
        error = ("Copilot encountered an error and was unable to review this pull request. "
                 "You can try again by re-requesting a review.")
        for ignored in ({"body": error}, {"state": "DISMISSED"}, {"state": "PENDING"},
                        {"user": {"login": "marvinbuss", "type": "User"}}, {"user": None},
                        {"user": dict(COPILOT, type="User")}, {"commit_id": None}, {"commit_id": "abc1234"}):
            with self.subTest(ignored):
                self.assertEqual(self.coverage(review(self.reviewed, **ignored)),
                                 code_review.Coverage("", "no completed Copilot review"))
        old = self.reviewed
        self.write("app.py", CODE)
        head = self.commit("fix")
        later = "2026-12-03T10:00:00Z"
        self.assertTrue(self.coverage(review(head, later), review(old)).covered, "the latest completed review counts")
        self.assertTrue(self.coverage(review(head), review(head, later, body=error)).covered, "an error takes nothing away")
        self.assertFalse(self.coverage(review(old), review(head, later, body=error)).covered)

    def test_an_outstanding_change_request_blocks_until_an_approval_or_a_dismissal(self):
        error = "Copilot encountered an error and was unable to review this pull request."
        clean = review(self.reviewed)
        blocked = code_review.Coverage(self.reviewed, code_review.CHANGES_REQUESTED)
        changes = review(self.reviewed, "2026-12-03T10:00:00Z", state="CHANGES_REQUESTED")
        self.assertEqual(self.coverage(clean, changes), blocked, "earlier coverage never overrides it")
        self.assertEqual(self.coverage(changes), code_review.Coverage("", code_review.CHANGES_REQUESTED))
        self.assertEqual(self.coverage(clean, changes, review(self.reviewed, "2026-12-04T10:00:00Z")), blocked,
                         "a later comment-only review doesn't supersede it")
        self.assertEqual(self.coverage(clean, changes, review(self.reviewed, "2026-12-04T10:00:00Z", body=error)),
                         blocked)
        self.assertTrue(self.coverage(changes, review(self.reviewed, "2026-12-04T10:00:00Z", state="APPROVED")).covered,
                        "a later Copilot approval supersedes it")
        self.assertTrue(self.coverage(clean, dict(changes, state="DISMISSED")).covered, "a dismissal clears it")
        person = review(self.reviewed, "2026-12-05T10:00:00Z", state="CHANGES_REQUESTED",
                        user={"login": "marvinbuss", "type": "User"})
        self.assertTrue(self.coverage(clean, person).covered, "only Copilot's own decisions count here")
        self.assertEqual(self.coverage(review(self.reviewed, state="DISMISSED"), changes,
                                       review(self.reviewed, "2026-12-04T10:00:00Z", state="DISMISSED")),
                         code_review.Coverage("", code_review.CHANGES_REQUESTED), "dismissed approvals never count")

    def test_the_history_format_matches_the_ledger_script(self):
        for line in ("- 2026-12-03 — paused", "- 2026-12-03 - paused", "2026-12-03 — paused", "- 2026-12-03 — "):
            self.assertEqual(bool(code_review.HISTORY_ENTRY.fullmatch(line)),
                             bool(gates.HISTORY_ENTRY_RE.fullmatch(line)), line)


ERROR = "Copilot encountered an error and was unable to review this pull request."


class FakeGitHub:
    """One live pull request behind `gh`. A review request appears in its timeline, as on GitHub."""

    def __init__(self, git):
        self.git = git
        self.hour = 0
        self.pr = {"number": 7, "node_id": "PR_7", "state": "open", "draft": True, "created_at": self.now(),
                   "requested_reviewers": [], "base": {"ref": "main"}}
        self.timeline, self.reviews, self.mutations = [], [], []
        self.before_recheck = self.respond = None
        self.reads = 0

    def now(self):
        self.hour += 1
        return f"2026-12-{2 + self.hour // 24:02}T{self.hour % 24:02}:00:00Z"

    def event(self, event, login, **fields):
        self.timeline.append({"event": event, "actor": {"login": login}, "created_at": self.now(), **fields})

    def ready(self, requested_by="marvinbuss"):
        self.pr["draft"] = False
        self.event("ready_for_review", "marvinbuss")
        if requested_by:
            self.asked(requested_by)

    def draft(self):
        self.pr["draft"] = True
        self.event("convert_to_draft", "marvinbuss")

    def asked(self, login):
        self.event("review_requested", login, requested_reviewer={"login": "Copilot"})

    def reviewed(self, commit=None, **fields):
        done = review(commit or self.git("rev-parse", "HEAD"), self.now(), **fields)
        self.reviews.append(done)
        self.timeline.append({"event": "reviewed", "user": done["user"], "submitted_at": done["submitted_at"]})

    def gh(self, args, *, timeout=None):
        if args[:2] == ["api", "graphql"]:
            self.mutations.append(args)
            if self.respond:
                return self.respond()
            self.asked("github-actions[bot]")
            return json.dumps({"data": {"requestReviews": {"pullRequest": {"id": "PR_7"}}}})
        path = args[-1].removeprefix("repos/o/r/").removesuffix("?per_page=100")
        if path == "pulls/7":
            self.reads += 1
            if self.reads % 2 == 0 and self.before_recheck:
                self.before_recheck()
            return json.dumps(self.pr | {"head": {"sha": self.git("rev-parse", "HEAD")}})
        if path == code_review.REVIEWER:
            return json.dumps({"node_id": "BOT_1"})
        return json.dumps([{"issues/7/timeline": self.timeline, "pulls/7/reviews": self.reviews}[path]])


class FollowUpScopeTest(Repository):
    """What the spec-conformance review's own step prepares for its agent."""

    def prepare(self, since="", action=""):
        """Run the step on the checked-out branch; return the scope and the changes of a follow-up."""
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash isn't installed")
        source = (ROOT / ".github/workflows/sdd-spec-review.md").read_text(encoding="utf-8")
        step = source.split("  - name: Write the pull request's changes for the agent\n", 1)[1]
        script = dedent(step.split("    run: |\n", 1)[1].split("\nsafe-outputs:\n", 1)[0])
        self.git("update-ref", "refs/remotes/origin/main", "main")
        with tempfile.TemporaryDirectory() as out:
            script = script.replace("/tmp/gh-aw/pr", Path(out).as_posix())
            script = f"gh() {{ echo main {self.git('rev-parse', 'HEAD')}; }}\n{script}"
            env = dict(os.environ, PR="7", GITHUB_REPOSITORY="o/r", SINCE=since, ACTION=action)
            result = subprocess.run([bash, "-c", script], env=env, capture_output=True, text=True, encoding="utf-8",
                                    timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            changes = Path(out, "since.patch")
            return (Path(out, "scope.txt").read_text(encoding="utf-8").strip(),
                    changes.read_text(encoding="utf-8") if changes.exists() else None)

    def test_a_follow_up_gets_only_what_the_pull_request_changed(self):
        self.main_changes("other.py", "from main\n")
        self.git("merge", "-q", "--no-edit", "main")
        self.write("fix.py", "fixed\n")
        self.commit("fix")
        scope, changes = self.prepare(self.reviewed)
        self.assertEqual(scope, f"Follow-up review of the changes since {self.reviewed}")
        self.assertIn("+fixed", changes)
        for already_reviewed_or_from_main in ("reviewed 30", "other.py"):
            self.assertNotIn(already_reviewed_or_from_main, changes)

    def test_a_resolved_conflict_stays_a_follow_up_and_shows_the_resolution(self):
        self.main_changes("app.py", CODE.replace("line 30\n", "main 30\n"))
        self.main_changes("other.py", "from main\n")
        self.git("merge", "-q", "main", check=False)
        self.write("app.py", CODE.replace("line 30\n", "both 30\n"))
        self.commit("resolve")
        scope, changes = self.prepare(self.reviewed)
        self.assertIn("Follow-up", scope)
        self.assertIn("+both 30", changes)
        self.assertNotIn("other.py", changes)

    def test_every_other_review_is_complete_and_says_why(self):
        self.assertEqual(self.prepare(), ("Complete review", None))
        self.assertEqual(self.prepare(action="labeled"), ("Complete review, requested by a person", None))
        self.git("reset", "-q", "--soft", "main")
        self.commit("force-pushed")
        for since in (self.reviewed, "a" * 40, "--help"):
            with self.subTest(since):
                self.assertEqual(self.prepare(since), (
                    f"Complete review, because the last reviewed commit {since} can't be compared", None))


class LivePullRequest(Repository):
    def setUp(self):
        super().setUp()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.hub = FakeGitHub(self.git)
        for patcher in (mock.patch.object(code_review.sweep, "gh_text", self.hub.gh),
                        mock.patch.dict("os.environ", GITHUB_REPOSITORY="o/r")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def head(self):
        return self.git("rev-parse", "HEAD")

    def push(self):
        """A material change that the last review doesn't cover."""
        self.write("app.py", Path("app.py").read_text(encoding="utf-8") + "more\n")
        return self.commit("fix")


class RequestTest(LivePullRequest):
    def request(self, expected, mutations=0):
        before = len(self.hub.mutations)
        self.hub.reads = 0
        try:
            outcome = code_review.request(code_review.GitHub("o/r", code_review.sweep.gh_text), 7)
        except (code_review.Ineligible, TypeError) as error:
            outcome = f"failed: {error}"
        self.assertEqual(outcome.partition(":")[0], expected, outcome)
        self.assertEqual(len(self.hub.mutations) - before, mutations)
        return outcome

    def reviewed_then_pushed(self):
        self.hub.reviewed()
        self.push()

    def test_one_request_per_head_that_needs_it(self):
        self.request("draft")
        self.hub.ready()
        self.request("pending")
        self.hub.reviewed()
        self.request("covered")
        self.push()
        self.request("requested", 1)
        self.assertIn("pullRequest=PR_7", self.hub.mutations[0])
        self.assertIn("bots[]=BOT_1", self.hub.mutations[0])
        self.assertIn("union: true", self.hub.mutations[0][3])
        self.request("pending")

    def test_a_moved_head_or_an_uncertain_response_fails_without_a_second_request(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        self.hub.before_recheck = self.push
        self.assertIn("changed while checking", self.request("failed"))
        self.hub.before_recheck = None

        def lost():
            raise subprocess.TimeoutExpired("gh", 20)

        for respond in (lost, lambda: "", lambda: '{"data": {}, "errors": [{"message": "no"}]}',
                        lambda: '{"data": {"requestReviews": null}}',
                        lambda: '{"data": {"requestReviews": {"pullRequest": {"id": "PR_8"}}}}'):
            self.hub.respond = respond
            self.request("failed", 1)

    def test_two_completed_reviews_end_the_requests_whoever_asked_for_them(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        self.request("requested", 1)
        self.hub.reviewed(body=ERROR)
        self.push()
        self.request("requested", 1)
        self.reviewed_then_pushed()
        self.request("ended")
        self.hub.asked("marvinbuss")
        self.request("pending")
        self.hub.reviewed()
        self.request("covered")

    def test_a_return_to_draft_starts_the_count_again(self):
        self.hub.ready()
        for _ in range(2):
            self.reviewed_then_pushed()
        self.request("ended")
        self.hub.draft()
        self.request("draft")
        self.hub.ready(requested_by=None)
        self.request("requested", 1)
        self.reviewed_then_pushed()
        self.request("requested", 1)
        self.reviewed_then_pushed()
        self.request("ended")

    def test_an_outstanding_change_request_before_repair_takes_precedence_over_the_limit(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        self.hub.reviewed(state="CHANGES_REQUESTED")
        self.request("blocked")
        repaired = self.push()
        self.request("ended")
        coverage = code_review.coverage(self.hub.reviews, "main", repaired)
        self.assertEqual(coverage.reason, code_review.CHANGES_REQUESTED, "the limit never clears the change request")
        self.assertEqual(coverage.reviewed, self.hub.reviews[0]["commit_id"],
                         "a change request does not count as coverage")

    def test_evidence_that_lands_before_the_write_prevents_the_request(self):
        for landed, expected in ((lambda: self.hub.asked("github-actions[bot]"), "pending"),
                                 (lambda: self.hub.reviewed(), "covered"),
                                 (lambda: self.hub.pr.update(draft=True), "draft"),
                                 (lambda: self.hub.reviewed(state="CHANGES_REQUESTED"), "blocked")):
            with self.subTest(expected):
                self.reviewed_then_pushed()
                self.hub.ready(requested_by=None)
                self.hub.before_recheck = landed
                self.request(expected)
        self.hub.before_recheck = None
        self.assertEqual(len(self.hub.mutations), 0)

    def test_an_outstanding_change_request_requests_only_after_a_proven_repair(self):
        self.hub.ready()
        self.hub.reviewed(state="CHANGES_REQUESTED")
        self.request("blocked")
        start = self.git("rev-parse", "HEAD")
        self.write(LEDGER, Path(LEDGER).read_text(encoding="utf-8") + "- 2026-12-03 — review round 1\n")
        self.commit("ledger")
        self.request("blocked")
        repaired = self.push()
        unproven = {"missing": "a" * 40, "short": repaired[:7], "absent": None}
        for name, commit in unproven.items():
            with self.subTest(name):
                self.hub.reviews[-1]["commit_id"] = commit
                self.request("blocked")
        self.hub.reviews[-1]["commit_id"] = start
        self.git("reset", "-q", "--soft", "main")
        self.commit("replace the reviewed commit")
        self.request("blocked")
        self.git("reset", "-q", "--hard", repaired)
        self.request("requested", 1)
        self.request("pending")
        self.assertEqual(code_review.coverage(self.hub.reviews, "main", repaired).reason,
                         code_review.CHANGES_REQUESTED, "the request never supersedes the change request")

    def test_a_failed_review_is_not_requested_again_for_the_same_head(self):
        self.hub.ready()
        self.hub.reviewed()
        pushed = self.push()
        self.request("requested", 1)
        self.hub.reviewed(body=ERROR)
        for _ in range(2):
            self.request("attempted")
        self.assertFalse(code_review.coverage(self.hub.reviews, "main", pushed).covered, "an error isn't coverage")
        self.hub.asked("marvinbuss")
        self.request("pending")
        self.hub.reviewed(body=ERROR)
        self.request("attempted")
        self.push()
        self.request("requested", 1)

    def test_only_an_automatic_request_uses_up_a_heads_attempt(self):
        self.hub.ready()
        self.hub.reviewed(body=ERROR)
        self.request("requested", 1)

    def test_a_native_readiness_request_already_present_is_pending(self):
        self.hub.reviewed()
        self.push()
        self.hub.ready(requested_by=None)
        self.hub.pr["requested_reviewers"] = [{"login": "Copilot"}]
        self.request("pending")
        self.hub.pr["requested_reviewers"] = []
        self.hub.ready(requested_by="marvinbuss")
        self.request("pending")



class NextReviewTest(LivePullRequest):
    """What `due` finds in SDD gates, and what `next` then starts in the sweep."""

    def setUp(self):
        super().setUp()
        self.threads, self.runs, self.sessions, self.calls = [], [], [], []
        self.feature = "specs/007-login"
        self.hub.pr.update(labels=[], user={"login": "Copilot", "type": "Bot"},
                           assignees=[{"login": "marvinbuss", "type": "User"}])
        person = lambda login: login == "marvinbuss"
        sweep, sessions = code_review.sweep, code_review.auto_continue
        for patcher in (mock.patch.object(sweep, "gh_text", self.gh),
                        mock.patch.object(sweep, "fetch_threads", lambda *a: self.threads),
                        mock.patch.object(sweep, "decision_checker", lambda repo: person),
                        mock.patch.object(sweep, "gh_pages", lambda path: [{"workflow_runs": self.runs}]),
                        mock.patch.object(sessions, "ledger_dir", lambda *a: self.feature),
                        mock.patch.object(sessions, "branch_runs", lambda *a: self.sessions),
                        mock.patch.dict("os.environ", DEFAULT_BRANCH="main")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def gh(self, args, *, timeout=None):
        if args[0] == "api":
            data = self.hub.gh(args, timeout=timeout)
            if args[-1] == "repos/o/r/pulls/7":
                pr = json.loads(data)
                pr["head"].update(ref="copilot/x", repo={"full_name": "o/r"})
                return json.dumps(pr)
            return data
        self.calls.append(args)
        if args[2] == code_review.SPEC_WORKFLOW:
            self.assertIn('"actor":"marvinbuss"', " ".join(args))
            self.started("in_progress")
        if "--remove-label" in args:
            self.hub.pr["labels"] = []
        return ""

    def started(self, status="completed", title="SDD spec-conformance review: PR #7"):
        self.runs.append({"id": len(self.runs) + 1, "display_title": title, "status": status, "head_branch": "copilot/x",
                          "created_at": self.hub.now() if status == "completed" else "2026-12-31T00:00:00Z"})

    def spec_reviewed(self, verdict="\u274c Changes requested"):
        """The review's run ends with its review, an open thread and the label."""
        for run in self.runs:
            run["status"] = "completed"
            run["created_at"] = min(run["created_at"], self.hub.now())
        self.hub.reviewed(user={"login": "github-actions[bot]", "type": "Bot"}, body=(
            f"## Review\n\n**Verdict:** {verdict}\n\n<!-- gh-aw-agentic-workflow: SDD spec-conformance review, "
            "engine: copilot, id: 5, workflow_id: sdd-spec-review, run: u -->"))
        self.hub.pr["labels"] = [{"name": code_review.SPEC_LABEL}]
        self.opened("github-actions")

    def opened(self, login):
        self.threads.append({"id": str(len(self.threads)), "isResolved": False, "comments": [
            {"databaseId": len(self.threads) + 1, "author": {"login": login, "__typename": "Bot"}, "body": "Finding",
             "createdAt": self.hub.now(), "url": f"https://github.com/o/r/pull/7#discussion_r{len(self.threads) + 1}", "lastEditedAt": None, "isMinimized": False}]})

    def close_threads(self):
        for thread in self.threads:
            thread.update(isResolved=True, resolvedBy={"login": "github-actions"})

    def since(self):
        """The commit that a follow-up review starts from, or [] for a complete one."""
        return [arg.removeprefix("since=") for args in self.calls for arg in args if arg.startswith("since=")]

    def steps(self):
        return code_review.due(code_review.GitHub("o/r", self.gh), 7)[:2]

    def next(self):
        """Run the sweep's command; return the workflows it started."""
        self.calls.clear()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(code_review.main(["next", "--number", "7"]), 0, out.getvalue())
        return [args[2] for args in self.calls if args[0] == "workflow"]

    def ready_and_reviewed(self):
        """Both first reviews ran; the spec review requests changes."""
        self.hub.ready()
        self.started()
        self.hub.reviewed()
        self.spec_reviewed()

    def manual_spec_request(self):
        label = {"name": code_review.SPEC_REQUEST}
        self.hub.pr["labels"].append(label)
        self.hub.event("labeled", "marvinbuss", label=label)
        self.hub.timeline[-1]["actor"]["type"] = "User"
        return datetime.fromisoformat(self.hub.timeline[-1]["created_at"])

    def test_closed_findings_remove_the_label_and_changed_code_gets_one_new_review(self):
        self.ready_and_reviewed()
        self.opened("copilot-pull-request-reviewer")
        self.push()
        with mock.patch.object(code_review.auto_continue, "ledger_dir", return_value=self.feature) as ledger_dir:
            self.assertEqual(self.steps(), ([], ""), "findings are open")
            ledger_dir.assert_not_called()
        self.threads[0]["isResolved"] = True
        self.assertEqual(self.steps(), (["label"], ""), "the last finding of the spec review is closed")
        self.close_threads()
        self.assertEqual(self.steps(), (["spec", "label", "copilot"], ""))
        self.assertEqual(self.next(), [code_review.SPEC_WORKFLOW, "sdd-triage-sweep.yml"])
        self.assertEqual(self.since(), [self.reviewed])
        self.assertEqual((self.hub.pr["labels"], len(self.hub.mutations)), ([], 1))
        self.assertEqual(self.steps(), ([], ""), "at most one review per head")
        self.runs[-1]["status"] = "completed"
        self.hub.reviewed()
        self.assertEqual(self.steps(), ([], code_review.SPEC_FAILED), "a run without a review isn't repeated")

    def test_answers_count_while_the_run_that_posted_the_review_still_goes_on(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.runs[-1].update(id=5, status="in_progress")
        self.assertEqual(self.steps(), (["label"], ""))
        self.runs[-1]["id"] = 6
        self.assertEqual(self.steps(), ([], ""), "another run hasn't posted its review yet")

    def test_no_writer_to_start_the_follow_up_keeps_the_spec_label(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()
        with mock.patch.object(code_review.sweep, "decision_checker", return_value=lambda login: False):
            self.assertEqual(self.steps(), (["copilot"], code_review.SPEC_NOBODY), "a person hears about it")
            self.assertEqual(self.next(), ["sdd-triage-sweep.yml"], "Copilot can still review")
        self.assertEqual(self.hub.pr["labels"], [{"name": code_review.SPEC_LABEL}])

    def test_a_manual_spec_request_waits_for_actions_to_list_its_run(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()
        asked = self.manual_spec_request()

        with mock.patch.object(code_review, "datetime") as clock:
            clock.now.return_value = asked
            self.assertEqual(self.steps(), (["copilot"], ""))
            self.assertEqual(self.next(), ["sdd-triage-sweep.yml"])
            self.started("in_progress")
            self.hub.reviewed()
            self.assertEqual(self.steps(), ([], ""))

            self.runs[-1].update(status="completed", created_at=self.hub.now())
            self.assertEqual(self.steps(), (["label"], code_review.SPEC_FAILED), "an unproductive run is reported")

    def test_a_manual_spec_request_after_due_takes_precedence_over_the_sweep(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()

        def after_due(*args):
            self.manual_spec_request()
            return []

        with mock.patch.object(code_review.auto_continue, "branch_runs", side_effect=after_due):
            self.assertEqual(self.next(), [])
        self.assertEqual(self.calls, [], "leave the label-triggered review to run first")

    def test_unchanged_code_gets_no_new_review(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.write(LEDGER, Path(LEDGER).read_text(encoding="utf-8") + "- 2026-12-03 \u2014 review round 1\n")
        self.commit("ledger")
        self.assertEqual(self.steps(), (["label"], ""))
        self.assertEqual((self.next(), self.hub.pr["labels"]), ([], []))
        self.assertEqual(self.steps(), ([], ""))

    def test_the_second_automatic_review_is_the_last_and_a_person_goes_on(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()
        self.next()
        self.hub.reviewed()
        self.spec_reviewed()
        self.close_threads()
        self.push()
        self.assertEqual(self.steps(), (["label"], code_review.SPEC_ENDED))
        self.assertEqual((self.next(), self.hub.pr["labels"]), ([], []))
        self.assertEqual(self.steps(), ([], code_review.SPEC_ENDED), "the notice stays until a person acts")
        # A person who answered every finding of that review has checked the fixes (#479).
        latest = self.threads[-1]["comments"]

        def answers(*bodies):
            del latest[1:]
            latest.extend({"databaseId": 90 + i, "author": {"login": "marvinbuss", "__typename": "User"}, "body": body,
                           "createdAt": self.hub.now(), "url": f"https://github.com/o/r/pull/7#discussion_r{90 + i}",
                           "lastEditedAt": None, "isMinimized": False} for i, body in enumerate(bodies))
            return self.steps()[1]

        for bodies in (["triage: fixed 1a2b3c4"], ["triage: reject It can't happen."],
                       ["triage: fixed 1a2b3c4", "triage: explain Why?"]):
            self.assertEqual(answers(*bodies), "", bodies)
        for bodies in ([], ["Thanks."]):
            self.assertEqual(answers(*bodies), code_review.SPEC_ENDED, bodies)
        answers("triage: fixed 1a2b3c4")
        self.opened("github-actions")
        self.close_threads()
        self.assertEqual(self.steps()[1], code_review.SPEC_ENDED, "triage settled another finding of that review")
        # A review that a person asks for neither counts nor is blocked.
        self.hub.event("labeled", "marvinbuss", label={"name": code_review.SPEC_REQUEST})
        self.hub.timeline[-1]["actor"]["type"] = "User"
        self.started()
        self.spec_reviewed("\u2705 Conforms")
        self.close_threads()
        self.assertEqual(self.steps(), (["label"], ""))

    def test_a_review_that_a_person_requested_does_not_use_up_an_automatic_one(self):
        self.ready_and_reviewed()
        self.hub.event("labeled", "marvinbuss", label={"name": code_review.SPEC_REQUEST})
        self.hub.timeline[-1]["actor"]["type"] = "User"
        self.started()
        self.spec_reviewed()
        self.close_threads()
        self.push()
        self.assertIn("spec", self.steps()[0])

    def test_a_first_review_that_a_conflict_prevented_starts_once_the_conflict_is_resolved(self):
        self.hub.ready()
        self.hub.pr["mergeable"] = False
        asked = self.manual_spec_request()
        self.assertEqual(self.steps(), ([], ""))
        self.hub.pr["mergeable"] = True
        self.started(title="SDD spec-conformance review: other label")
        with mock.patch.object(code_review, "datetime") as clock:
            clock.now.return_value = asked + timedelta(minutes=5)
            self.assertEqual(self.steps(), (["spec"], ""), "a stale label doesn't block the first spec review")
            self.assertEqual(self.next(), [code_review.SPEC_WORKFLOW])
            self.assertEqual(self.since(), [], "a first review is complete")
            self.assertEqual(self.steps(), ([], ""))

    def test_a_pull_request_opened_as_ready_gets_the_first_reviews_that_nothing_else_starts(self):
        """#661: it has no ready_for_review event, and the ruleset covers only the default branch."""
        self.hub.pr["draft"] = False
        exempt = [{"name": "sdd:exempt"}]
        for labels, feature, expected in (([], self.feature, ["spec", "copilot"]), ([], "", ["copilot"]),
                                          (exempt, "", ["copilot"]), (exempt, self.feature, ["copilot"])):
            with self.subTest(labels=labels, feature=feature):
                self.hub.pr["labels"], self.feature = labels, feature
                self.assertEqual(self.steps(), (expected, ""))
        self.hub.asked("marvinbuss")
        self.assertEqual(self.steps(), ([], ""), "the ruleset already asked for it")
        self.hub.timeline.clear()
        self.hub.pr["labels"], self.feature = [], "specs/007-login"
        self.assertEqual(self.next(), [code_review.SPEC_WORKFLOW, "sdd-triage-sweep.yml"])
        self.assertEqual(self.steps(), ([], ""), "both are under way")

    def test_a_review_that_a_person_asked_for_stays_complete_when_the_sweep_starts_it(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()
        asked = self.manual_spec_request()
        with mock.patch.object(code_review, "datetime") as clock:
            clock.now.return_value = asked + timedelta(minutes=5)
            self.assertIn(code_review.SPEC_WORKFLOW, self.next(), "the label started no run")
        self.assertEqual(self.since(), [])

    def test_a_completed_first_spec_run_without_a_review_notifies_instead_of_retrying(self):
        self.hub.ready()
        for title in ("SDD spec-conformance review: PR #7", "SDD spec-conformance review"):
            with self.subTest(title=title):
                self.runs.clear()
                self.started(title=title)
                self.assertEqual(self.steps(), ([], code_review.SPEC_FAILED))

    def test_becoming_ready_again_on_a_reviewed_commit_is_no_failed_review(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.hub.pr["labels"] = []
        self.hub.draft()
        self.hub.ready()
        self.started()
        self.assertEqual(self.steps(), ([], ""))

    def test_nothing_starts_while_copilot_or_triage_works_or_for_a_draft(self):
        self.ready_and_reviewed()
        self.close_threads()
        self.push()
        self.sessions = [{"id": 1, "path": code_review.auto_continue.AGENT_PATH, "status": "in_progress",
                          "created_at": "2026-12-02T00:00:00Z"}]
        self.assertEqual((self.next(), self.calls), ([], []))
        self.sessions = []
        labels = self.hub.pr["labels"]
        self.hub.pr["labels"] = [*labels, {"name": "sdd:review-triage"}]
        self.assertEqual(self.steps(), ([], ""))
        self.hub.pr["labels"] = labels
        self.assertEqual(self.steps()[0], ["spec", "label", "copilot"], "triage's own push gets its reviews after the round")
        self.hub.draft()
        self.assertEqual(self.steps(), ([], ""))

    def test_copilot_is_requested_for_features_and_for_its_own_findings(self):
        self.hub.ready()
        self.started()
        self.hub.reviewed()
        self.push()
        self.assertEqual(self.steps()[0], ["copilot"], "the gate needs it")
        self.hub.pr["labels"] = [{"name": "sdd:exempt"}]
        self.assertEqual(self.steps()[0], [], "a push alone needs no review here")
        self.opened("copilot-pull-request-reviewer")
        self.assertEqual(self.steps()[0], [])
        self.close_threads()
        self.assertEqual(self.steps()[0], ["copilot"])
        self.hub.pr["labels"] = []
        self.hub.reviewed(state="CHANGES_REQUESTED")
        self.assertEqual(self.steps(), ([], f"{code_review.SPEC_FAILED}. {code_review.COPILOT_ENDED}"),
                         "both reviews need a person")


if __name__ == "__main__":
    unittest.main()
