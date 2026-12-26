import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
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

    def test_a_later_error_review_keeps_the_earlier_coverage(self):
        error = "Copilot encountered an error and was unable to review this pull request."
        self.assertTrue(self.coverage(review(self.reviewed), review(self.reviewed, "2026-12-03T10:00:00Z",
                                                                     body=error)).covered)
        self.git("reset", "--soft", "main")
        self.commit("replace the reviewed commit")
        result = self.coverage(review(self.reviewed), review(self.reviewed, "2026-12-03T10:00:00Z", body=error))
        self.assertFalse(result.covered, "ancestry still matters")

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


class RequestTest(Repository):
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

    def request(self, expected, mutations=0, *options):
        before, out = len(self.hub.mutations), io.StringIO()
        self.hub.reads = 0
        with contextlib.redirect_stdout(out):
            code = code_review.main(["request", "--number", "7", *options])
        printed = out.getvalue()
        self.assertEqual(printed.count("\n"), 1)
        self.assertEqual(printed.partition(":")[0].strip(), expected, printed)
        self.assertEqual(code, expected == "failed")
        self.assertEqual(len(self.hub.mutations) - before, mutations)
        return printed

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
        for _ in range(2):
            self.reviewed_then_pushed()
        self.hub.reviewed(state="CHANGES_REQUESTED")
        self.request("blocked")
        repaired = self.push()
        self.request("ended")
        self.assertEqual(code_review.coverage(self.hub.reviews, "main", repaired).reason,
                         code_review.CHANGES_REQUESTED, "the limit never clears the change request")

    def test_replay_readiness_bookkeeping_and_one_repair_make_two_automatic_requests(self):
        self.hub.ready()
        self.hub.reviewed()
        ledger = Path(LEDGER).read_text(encoding="utf-8")
        for push in range(3):
            ledger += f"- 2026-12-03 — paused {push}\n"
            self.write(LEDGER, ledger)
            self.commit("ledger")
            self.request("covered")
        for push in range(2):
            self.main_changes(f"other{push}.py", "from main\n")
            self.git("update-ref", "refs/remotes/origin/main", "main")
            self.git("merge", "-q", "--no-edit", "main")
            self.request("covered")
        self.push()
        self.request("requested", 1)
        for _ in range(2):
            self.request("pending")
        self.hub.reviewed()
        for _ in range(2):
            self.request("covered")
        self.assertEqual([e["event"] for e in self.hub.timeline].count("review_requested"), 2)

    def test_a_triage_round_requests_only_for_its_own_material_push(self):
        self.reviewed_then_pushed()  # as a draft, so this review isn't counted
        self.hub.ready(requested_by=None)
        start = self.git("rev-parse", "HEAD")
        self.write(LEDGER, Path(LEDGER).read_text(encoding="utf-8") + "- 2026-12-03 — review round 1\n")
        bookkeeping = self.commit("ledger")
        self.request("bookkeeping", 0, "--before", start, "--after", bookkeeping)
        self.request("unproven", 0, "--before", "", "--after", bookkeeping)
        self.request("unproven", 0, "--after", bookkeeping)
        self.request("moved", 0, "--before", start, "--after", start)
        self.request("requested", 1, "--before", "a" * 40, "--after", bookkeeping)
        self.request("pending", 0, "--before", "a" * 40, "--after", bookkeeping)
        self.hub.reviewed()
        repaired = self.push()
        self.request("requested", 1, "--before", bookkeeping, "--after", repaired)
        self.request("pending", 0, "--before", bookkeeping, "--after", repaired)

    def test_someone_elses_push_before_the_round_reads_or_writes_is_left_to_the_gates(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        start = self.git("rev-parse", "HEAD")
        pushed = self.push()
        self.push()
        self.request("moved", 0, "--before", start, "--after", pushed)
        self.git("reset", "-q", "--hard", pushed)
        self.hub.before_recheck = self.push
        self.request("moved", 0, "--before", start, "--after", pushed)

    def test_evidence_that_lands_before_the_write_prevents_the_request(self):
        for landed, expected in ((lambda: self.hub.asked("github-actions[bot]"), "pending"),
                                 (lambda: self.hub.reviewed(), "covered"),
                                 (lambda: self.hub.pr.update(draft=True), "draft")):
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
        ledger = self.commit("ledger")
        self.request("blocked")
        self.request("bookkeeping", 0, "--before", start, "--after", ledger)
        self.request("blocked", 0, "--before", "a" * 40, "--after", ledger)
        repaired = self.push()
        self.request("moved", 0, "--before", ledger, "--after", ledger)
        unproven = {"missing": "a" * 40, "short": repaired[:7], "absent": None}
        for name, commit in unproven.items():
            with self.subTest(name):
                self.hub.reviews[-1]["commit_id"] = commit
                self.request("blocked")
        self.hub.reviews[-1]["commit_id"] = start
        self.git("reset", "-q", "--soft", "main")
        self.commit("replace the reviewed commit")
        self.request("blocked", 0, "--before", ledger, "--after", self.git("rev-parse", "HEAD"))
        self.git("reset", "-q", "--hard", repaired)
        self.request("requested", 1, "--before", ledger, "--after", repaired)
        self.request("pending")
        self.assertEqual(code_review.coverage(self.hub.reviews, "main", repaired).reason,
                         code_review.CHANGES_REQUESTED, "the request never supersedes the change request")

    def test_a_change_request_that_lands_before_the_write_blocks_the_request(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        self.hub.before_recheck = lambda: self.hub.reviewed(state="CHANGES_REQUESTED")
        self.request("blocked")
        self.hub.before_recheck = None
        self.assertEqual(self.hub.mutations, [])

    def test_a_push_between_the_reads_stops_the_request(self):
        self.hub.ready()
        self.reviewed_then_pushed()
        self.hub.reads, self.hub.before_recheck = 0, self.push
        self.request("failed")
        self.assertEqual(self.hub.mutations, [])

    def test_a_failed_review_is_not_requested_again_for_the_same_head(self):
        self.hub.ready()
        self.hub.reviewed()
        start = self.head()
        pushed = self.push()
        delivery = ("--before", start, "--after", pushed)
        self.request("requested", 1, *delivery)
        self.hub.reviewed(body=ERROR)
        for options in (delivery, delivery, ()):
            self.request("attempted", 0, *options)
        self.assertFalse(code_review.coverage(self.hub.reviews, "main", pushed).covered, "an error isn't coverage")
        self.hub.asked("marvinbuss")
        self.request("pending", 0, *delivery)
        self.hub.reviewed(body=ERROR)
        self.request("attempted", 0, *delivery)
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


if __name__ == "__main__":
    unittest.main()
