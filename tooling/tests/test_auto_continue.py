import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling/ci"))

import auto_continue  # noqa: E402
import notify  # noqa: E402
import status_block  # noqa: E402

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
AGENT = auto_continue.AGENT_PATH


def ledger_text(implement="in-progress", converge="pending", awaiting="agent", approval="approved",
                passes=0, history=("approved for implementation by @owner",)):
    front = (f"---\nfeature: 042-x\nissue: 42\nawaiting: {awaiting}\napproval: {approval}\n"
             f"implement: {implement}\nconverge: {converge}\nconverge_passes: {passes}\n---\n")
    return front + "\n# Gate ledger\n\n## History\n\n" + "".join(f"- 2026-12-10 — {h}\n" for h in history)


def tasks_text(done, total):
    return "## Phase 1\n" + "".join(f"- [{'X' if n <= done else ' '}] T{n:03d} task\n" for n in range(1, total + 1))


def ledger(done=3, total=20, questions="", **kw):
    return auto_continue.parse_ledger(ledger_text(**kw), tasks_text(done, total), questions)


def run(run_id, status="completed", conclusion="success", at="2026-12-10T11:00:00Z", path=AGENT):
    return {"id": run_id, "path": path, "status": status, "conclusion": conclusion, "created_at": at}


def relay(after, session, tasks, approval=1, passes=0, at="2026-12-10T11:30:00Z"):
    return {"after": str(after), "session": str(session), "tasks": str(tasks), "approval": str(approval),
            "passes": str(passes), "created_at": at}


class LedgerTest(unittest.TestCase):
    def test_waits_only_on_approved_agent_work_without_open_questions(self):
        self.assertEqual(auto_continue.waiting_reason(ledger()), "")
        self.assertEqual(auto_continue.waiting_reason(ledger(implement="done", converge="in-progress")), "")
        for kw, reason in (({"awaiting": "human"}, "waits on `human`"),
                           ({"approval": "pending"}, "isn't approved"),
                           ({"implement": "done", "converge": "converged"}, "no implement or converge work"),
                           ({"questions": "---\nstatus: open\n---\n"}, "open questions")):
            with self.subTest(kw=kw):
                self.assertIn(reason, auto_continue.waiting_reason(ledger(**kw)))
        assess = auto_continue.parse_ledger("---\nkind: assess\nawaiting: agent\n---\n")
        self.assertEqual(auto_continue.waiting_reason(assess), "not a feature ledger")


class DecideTest(unittest.TestCase):
    def decide(self, led=None, runs=(run(7),), earlier=(), now=NOW):
        return auto_continue.decide(led or ledger(), list(runs), list(earlier), now)

    def test_relays_once_per_ended_session(self):
        decision = self.decide()
        self.assertEqual((decision["action"], decision["after"], decision["session"]), ("relay", "7", 1))
        # A session cancelled at the time limit counts like a clean pause.
        self.assertEqual(self.decide(runs=[run(7, conclusion="cancelled")])["action"], "relay")
        self.assertEqual(self.decide(runs=[run(7, conclusion="failure")])["action"], "relay")
        # Already relayed after this run: wait for Copilot to start.
        decision = self.decide(earlier=[relay(7, 1, 3, at="2026-12-10T11:50:00Z")])
        self.assertEqual(decision["action"], "skip")
        self.assertIn("waiting for Copilot to start", decision["reason"])

    def test_never_relays_while_a_session_runs_or_before_any_session(self):
        for status in ("queued", "in_progress"):
            self.assertEqual(self.decide(runs=[run(7), run(8, status=status, at="2026-12-10T11:40:00Z")])["action"], "skip")
        # An older session still works on the branch while a newer, queued one was cancelled.
        runs = [run(6, status="in_progress", at="2026-12-10T10:00:00Z"), run(7, conclusion="cancelled")]
        self.assertEqual(self.decide(runs=runs)["reason"], "a Copilot session is running")
        # Code review and other dynamic runs on the branch aren't Copilot's sessions.
        decision = self.decide(runs=[run(9, path="dynamic/agents/copilot-pull-request-reviewer", status="in_progress")])
        self.assertEqual((decision["action"], decision["reason"]), ("skip", "no Copilot session has run on this branch"))

    def test_progress_must_rise_between_relays(self):
        earlier = [relay(7, 1, tasks=3)]
        self.assertEqual(self.decide(led=ledger(done=5), runs=[run(7), run(8, at="2026-12-10T11:40:00Z")],
                                     earlier=earlier)["session"], 2)
        stall = self.decide(led=ledger(done=3), runs=[run(7), run(8, at="2026-12-10T11:40:00Z")], earlier=earlier)
        self.assertEqual((stall["action"], stall["key"]), ("stop", "stall-8"))
        # In converge, a new pass counts as progress.
        converging = ledger(done=3, implement="done", converge="in-progress", passes=2)
        self.assertEqual(self.decide(led=converging, runs=[run(7), run(8, at="2026-12-10T11:40:00Z")],
                                     earlier=earlier)["action"], "relay")

    def test_stops_at_the_cap_per_approval(self):
        runs = [run(n, at=f"2026-12-10T1{n % 10}:00:00Z") for n in range(1, 10)]
        earlier = [relay(n, n, tasks=n) for n in range(1, 9)]
        self.assertEqual(self.decide(led=ledger(done=12), runs=runs[:-1], earlier=earlier[:-1])["session"], 8)
        decision = self.decide(led=ledger(done=12), runs=runs, earlier=earlier)
        self.assertEqual((decision["action"], decision["key"]), ("stop", "cap-1"))
        # A new approval starts a new count.
        reapproved = ledger(done=12, history=("approved for implementation by @a", "approved for implementation by @a"))
        self.assertEqual(self.decide(led=reapproved, runs=runs, earlier=earlier)["session"], 1)

    def test_stops_when_copilot_never_starts_the_relayed_session(self):
        earlier = [relay(7, 1, 3, at="2026-12-10T11:30:00Z")]
        self.assertEqual(self.decide(earlier=earlier, now=NOW - timedelta(minutes=10))["action"], "skip")
        decision = self.decide(earlier=earlier, now=NOW)
        self.assertEqual((decision["action"], decision["key"]), ("stop", "nostart-7"))

    def test_relay_body_names_the_issue_and_carries_its_marker(self):
        led = ledger(done=3, total=20)
        body = auto_continue.relay_body(led, {"after": "7", "session": 2})
        self.assertTrue(body.startswith("@copilot continue: run `/speckit-agentic-start 42`"))
        self.assertIn("Keep working across phases and into convergence while the session budget allows.", body)
        self.assertNotIn("next session scope", body)
        # The relayed session runs without the custom agent, so the comment names where the rules are.
        self.assertIn("*Implementing an SDD feature* rules in `.github/copilot-instructions.md`", body)
        self.assertIn("Automatic continuation 2 of up to 8", body)
        self.assertIn("3/20 tasks done", body)
        trusted = lambda c: True
        parsed = auto_continue.relays([{"body": body, "created_at": "2026-12-10T11:30:00Z"}], trusted)
        self.assertEqual(parsed, [relay(7, 2, 3, at="2026-12-10T11:30:00Z")])
        # Only trusted authors' markers count.
        self.assertEqual(auto_continue.relays([{"body": body, "created_at": "x"}], lambda c: False), [])


class StatusNoteTest(unittest.TestCase):
    STATUS = ("| Implement | 🔄 in-progress | 3/20 tasks; next T004 |\n\n⏸️ **Paused** after T003: Phase 1 done. "
              + auto_continue.MANUAL_HINT)

    def note(self, led=None, earlier=(), runs=(run(7),), now=NOW, value="on"):
        led = led or ledger()
        decision = auto_continue.decide(led, list(runs), list(earlier), now)
        return auto_continue.status_note(value, led, list(earlier), decision)

    def test_follows_the_sweeps_decision(self):
        self.assertIn("1 of up to 8 automatic sessions used", self.note(earlier=[relay(6, 1, 2, at="2026-12-10T11:50:00Z")]))
        self.assertIn(auto_continue.CONTINUES_MARK, self.note(runs=[run(7, status="in_progress")]))
        self.assertEqual(self.note(value="off"), "")
        self.assertEqual(self.note(led=ledger(awaiting="human")), "")
        self.assertEqual(self.note(runs=()), "", "no Copilot session: the sweep never relays")
        # Each stop the sweep would ring the bell for shows here too, with the manual way on.
        runs = [run(n, at=f"2026-12-10T1{n % 10}:00:00Z") for n in range(1, 10)]
        capped = self.note(led=ledger(done=12), runs=runs, earlier=[relay(n, n, tasks=n) for n in range(1, 9)])
        self.assertIn("⏹️ **Automatic continuation stopped**: it reached its cap of 8", capped)
        stalled = self.note(runs=[run(7), run(8, at="2026-12-10T11:40:00Z")], earlier=[relay(7, 1, tasks=3)])
        self.assertIn("ticked no task", stalled)
        never = self.note(earlier=[relay(7, 1, 3, at="2026-12-10T11:30:00Z")])
        self.assertIn("didn't start a session", never)

    def test_replaces_the_manual_pause_hint_only_while_it_continues(self):
        note = self.note()
        updated = auto_continue.apply_note(self.STATUS, note)
        self.assertNotIn("comment `@copilot continue`", updated.split("\n\n🔁")[0])
        self.assertIn("It should continue automatically (see below).", updated)
        # The manual fallback stays visible: the renderer can't verify the relay token's owner.
        self.assertIn("If no session starts within about 20 minutes, comment `@copilot continue`.", note)
        self.assertNotIn("No comment needed", note)
        self.assertTrue(updated.endswith(note))
        self.assertEqual(auto_continue.apply_note(self.STATUS, ""), self.STATUS)
        stopped = self.note(earlier=[relay(7, 1, 3, at="2026-12-10T11:30:00Z")])
        self.assertIn(auto_continue.MANUAL_HINT, auto_continue.apply_note(self.STATUS, stopped))


class TrustTest(unittest.TestCase):
    def test_only_unblocked_people_with_write_access_count(self):
        permissions = {"owner": "admin", "writer": "write", "reader": "read"}

        def gh_text(args, token=None, *, deadline=None):
            login = args[1].split("/collaborators/")[1].split("/")[0]
            if login not in permissions:
                raise subprocess.CalledProcessError(1, args, stderr="gh: Not Found (HTTP 404)")
            return json.dumps({"permission": permissions[login]})

        with patch.object(auto_continue, "gh_text", side_effect=gh_text) as gh:
            trusted = auto_continue.comment_trust(auto_continue.write_checker("o/r", "Writer, someone[bot]"))
            person = lambda login: {"user": {"login": login, "type": "User"}}
            self.assertTrue(trusted(person("owner")))
            self.assertFalse(trusted(person("writer")), "blocked")
            self.assertFalse(trusted(person("reader")), "read-only member or collaborator")
            self.assertFalse(trusted(person("stranger")))
            self.assertFalse(trusted({"user": {"login": "owner", "type": "Bot"}}))
            self.assertTrue(trusted(person("owner")))
        self.assertEqual(sum("owner" in call.args[0][1] for call in gh.call_args_list), 1, "cached")


class CheckPrTest(unittest.TestCase):
    PR = {"number": 14, "state": "open", "base": {"ref": "main"},
          "head": {"ref": "copilot/x", "sha": "abc", "repo": {"full_name": "o/r"}}}

    def check(self, pr=None, gates=ledger_text(), runs=(run(7),), comments=(), token="pat",
              files=("specs/042-x/gates.md",), live_pr=None, sender="owner", now=NOW, landed=()):
        posted, notified = [], []
        pr = self.PR if pr is None else pr

        def gh_text(args, token=None, *, deadline=None):
            if args[:3] == ["api", "--method", "POST"]:
                posted.append((args, token))
                return "{}"
            if args == ["api", "user"]:
                self.assertEqual(token, "pat", "the relay's sender is the token's owner")
                if sender is None:
                    raise subprocess.CalledProcessError(1, args, stderr="gh: Bad credentials (HTTP 401)")
                return json.dumps({"login": sender})
            path = args[1] if args[0] == "api" else ""
            if path == "repos/o/r/compare/main...abc?per_page=1":
                return json.dumps({"merge_base_commit": {"sha": "merged"},
                                   "files": [{"filename": f} for f in files if f not in landed][:300]})
            if path == "repos/o/r/actions/runs/5":
                return {".created_at": "2026-12-10T10:00:00Z\n",
                        ".run_started_at": "2026-12-10T11:40:00Z\n"}[args[-1]]
            if path == "repos/o/r/pulls/14":
                self.assertIsNone(token, "the maintainer token is only for posting the relay")
                return json.dumps(pr if live_pr is None else live_pr)
            if path == "repos/o/r/contents/specs/042-x/gates.md?ref=merged" and "specs/042-x/gates.md" not in landed:
                raise subprocess.CalledProcessError(1, args, stderr="gh: Not Found (HTTP 404)")
            if "/contents/specs/042-x/gates.md" in path:
                return gates
            if "/contents/specs/042-x/tasks.md" in path:
                return tasks_text(3, 20)
            if "/contents/" in path:
                raise subprocess.CalledProcessError(1, args, stderr="gh: Not Found (HTTP 404)")
            raise AssertionError(f"unexpected gh call: {args}")

        def gh_pages(path, *, deadline=None):
            if path.startswith("repos/o/r/pulls/14/files"):
                return [[{"filename": f} for f in files]]
            if path.startswith("repos/o/r/issues/14/comments"):
                return [list(comments)]
            if path.startswith("repos/o/r/actions/runs?branch=copilot%2Fx&event=dynamic"):
                return [{"workflow_runs": list(runs)}]
            raise AssertionError(f"unexpected list: {path}")

        with patch.object(auto_continue, "gh_text", side_effect=gh_text), \
                patch.object(auto_continue, "gh_pages", side_effect=gh_pages), \
                patch.object(auto_continue.subprocess, "run", side_effect=lambda a, **k: notified.append(a)), \
                redirect_stdout(StringIO()):
            result = auto_continue.check_pr("o/r", pr, lambda login: login == "owner", token, False, now)
        return result, posted, notified

    def test_posts_the_relay_with_the_maintainer_token(self):
        (action, _), posted, _ = self.check()
        self.assertEqual(action, "relay")
        (args, token), = posted
        self.assertEqual((args[3], token), ("repos/o/r/issues/14/comments", "pat"))
        self.assertIn("@copilot continue", args[-1])

    def test_does_not_post_when_the_live_pr_closed_or_advanced(self):
        for live_pr in (dict(self.PR, state="closed"), dict(self.PR, head=dict(self.PR["head"], sha="new")),
                        dict(self.PR, head=dict(self.PR["head"], ref="copilot/other"))):
            with self.subTest(live_pr=live_pr):
                (action, reason), posted, _ = self.check(live_pr=live_pr)
                self.assertEqual(action, "skip")
                self.assertIn("closed or its head changed", reason)
                self.assertEqual(posted, [])

    def test_a_manual_continue_wins_even_before_a_new_run_is_listed(self):
        manual = {"user": {"type": "User", "login": "owner"}, "body": "Thanks, looks good.\n\n@copilot continue",
                  "created_at": "2026-12-10T11:55:00Z"}
        self.assertEqual(self.check(comments=[manual])[1], [])
        named = manual | {"body": "@copilot+claude-opus-5.6:high continue: run `/speckit-agentic-start 42`"}
        self.assertEqual(self.check(comments=[named])[1], [])
        for ignored in ({"user": {"type": "User", "login": "stranger"}}, {"created_at": "2026-12-10T10:00:00Z"},
                        {"body": "> @copilot continue"}, {"body": "Example:\n```\n@copilot continue\n```"},
                        {"body": "Example:\n    @copilot continue"}, {"body": "Please don't @copilot continue yet"}):
            with self.subTest(ignored):
                self.assertEqual(self.check(comments=[manual | ignored])[0][0], "relay")

    def test_the_relay_keeps_the_model_a_person_last_named(self):
        def comment(minute, body, login="owner"):
            return {"user": {"type": "User", "login": login}, "body": body, "created_at": f"2026-12-10T10:{minute}:00Z"}

        earlier = auto_continue.relay_body(ledger(done=1), {"after": "6", "session": 1}, model="+gpt-6")
        ignored = [comment(30, "@copilot+gpt-6 continue", "stranger"), comment(31, "> @copilot+gpt-6 continue"),
                   comment(32, "```\n@copilot+gpt-6 continue\n```"), comment(33, "@copilot continue"), comment(34, earlier)]
        named = [comment(10, "@copilot+gpt-6 fix it"), comment(20, "@copilot+claude-opus-5.6:high, Q1: B")]
        for comments, start in (([], "@copilot continue: run"), (ignored, "@copilot continue: run"),
                                (named + ignored, "@copilot+claude-opus-5.6:high continue: run")):
            with self.subTest(start=start, comments=len(comments)):
                body = self.check(comments=comments)[1][0][0][-1].removeprefix("body=")
                self.assertTrue(body.startswith(start), body)

    def test_time_in_the_runner_queue_does_not_count_as_copilot_not_starting(self):
        posted = {"body": auto_continue.relay_body(ledger(), {"after": "7", "session": 1}),
                  "user": {"login": "owner", "type": "User"}}
        for at, action in (("2026-12-10T11:30:00Z", "skip"), ("2026-12-10T11:15:00Z", "stop")):
            with self.subTest(at=at), patch.dict(os.environ, {"GITHUB_RUN_ID": "5"}):
                # SDD gates ran at 10:00 and was rerun at 11:40. It's noon now: the job waited for a runner.
                self.assertEqual(self.check(comments=[posted | {"created_at": at}], now=None)[0][0], action)

    def test_does_not_post_while_a_person_or_a_triage_round_holds_the_pull_request(self):
        waiting = dict(self.PR, labels=[{"name": "sdd:needs-input"}])
        locked = dict(self.PR, labels=[{"name": "sdd:review-triage"}])
        for kwargs, label in (({"pr": waiting}, "sdd:needs-input"), ({"live_pr": waiting}, "sdd:needs-input"),
                              ({"live_pr": locked}, "sdd:review-triage")):
            with self.subTest(kwargs=kwargs):
                (action, reason), posted, _ = self.check(**kwargs)
                self.assertEqual((action, posted), ("skip", []))
                self.assertIn(label, reason)

    def test_relays_only_when_the_token_owner_passes_the_marker_trust_rule(self):
        for sender in ("stranger", None):
            with self.subTest(sender=sender), redirect_stdout(StringIO()):
                (action, reason), posted, _ = self.check(sender=sender)
                self.assertEqual((action, posted), ("skip", []))
                self.assertIn("relay token's owner", reason)

    def test_skips_without_token_ledger_or_copilot_branch(self):
        self.assertEqual(self.check(token="")[0][0], "skip")
        self.assertEqual(self.check(files=("README.md",))[0], ("skip", "no single feature ledger in the pull request"))
        two = ("specs/042-x/gates.md", "specs/043-y/gates.md")
        self.assertEqual(self.check(files=two)[0][0], "skip")
        self.assertEqual(self.check(files=two, landed=two[1:])[0][0], "relay", "the other one is on the base branch by now")
        self.assertEqual(self.check(files=two, pr=dict(self.PR, body="Closes #42"))[0][0], "relay", "it builds on the other one")
        self.assertEqual(self.check(files=two, pr=dict(self.PR, body="Closes #42, closes #43"))[0][0], "skip")
        other = dict(self.PR, head=dict(self.PR["head"], ref="feature/x"))
        self.assertEqual(self.check(pr=other)[0][0], "skip")
        closed = dict(self.PR, state="closed")
        self.assertEqual(self.check(pr=closed)[1], [])
        fork = dict(self.PR, head=dict(self.PR["head"], repo={"full_name": "fork/r"}))
        self.assertEqual(self.check(pr=fork)[0][0], "skip")

    def test_skips_when_the_only_listed_ledger_has_landed(self):
        result, posted, _ = self.check(landed=("specs/042-x/gates.md",))
        self.assertEqual(result, ("skip", "no single feature ledger in the pull request"))
        self.assertEqual(posted, [])

    def test_checks_a_ledger_omitted_by_the_compare_file_limit(self):
        ledger_file = "specs/042-x/gates.md"
        files = (*(f"src/file-{i}.py" for i in range(300)), ledger_file)
        self.assertEqual(self.check(files=files)[0][0], "relay", "the omitted ledger is still changed")
        self.assertEqual(self.check(files=files, landed=(ledger_file,))[0][0], "skip", "the omitted ledger has landed")

    def test_counts_only_relays_from_people_with_write_access(self):
        body = auto_continue.relay_body(ledger(), {"after": "7", "session": 1})
        forged = {"body": body, "created_at": "2026-12-10T11:30:00Z", "user": {"login": "stranger", "type": "User"}}
        self.assertEqual(self.check(comments=[forged])[0][0], "relay")
        real = dict(forged, user={"login": "owner", "type": "User"}, created_at="2026-12-10T11:55:00Z")
        self.assertEqual(self.check(comments=[real])[0][0], "skip")

    def test_a_stop_rings_the_bell(self):
        body = auto_continue.relay_body(ledger(), {"after": "7", "session": 1})
        old = {"body": body, "created_at": "2026-12-10T11:00:00Z", "user": {"login": "owner", "type": "User"}}
        (action, _), posted, notified = self.check(comments=[old])
        self.assertEqual((action, posted), ("stop", []))
        self.assertEqual(notified[0][2:6], ["continue-stopped", "--number", "14", "--key"])
        self.assertEqual(notified[0][6], "nostart-7")


class StatusEligibilityTest(unittest.TestCase):
    def test_preserves_manual_resume_when_the_pull_request_is_ineligible(self):
        pr = CheckPrTest.PR
        head = pr["head"]
        cases = (
            ("local branch", dict(pr, head=dict(head, ref="feature/x")), True, False),
            ("fork", dict(pr, head=dict(head, repo={"full_name": "fork/r"})), True, False),
            ("closed", dict(pr, state="closed"), True, False),
            ("advanced head", dict(pr, head=dict(head, sha="new")), True, False),
            ("waiting for a review decision", dict(pr, labels=[{"name": "sdd:needs-input"}]), True, False),
            ("no single feature ledger", pr, False, False),
            ("eligible draft", dict(pr, draft=True), True, True),
        )
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "specs/042-x"
            directory.mkdir(parents=True)
            (directory / "gates.md").write_text(ledger_text(), encoding="utf-8")
            status = "⏸️ **Paused**\n" + auto_continue.MANUAL_HINT
            for name, live_pr, single_ledger, eligible in cases:
                with self.subTest(name=name), patch.dict(os.environ, {"SDD_AUTO_CONTINUE": "on", "BLOCKED_USERS": "", "GITHUB_RUN_ID": ""}), \
                        patch.object(status_block, "gh", side_effect=[json.dumps(live_pr), "[[]]"]) as gh, \
                        patch.object(auto_continue, "branch_runs", return_value=[run(7)]), \
                        patch.object(auto_continue, "ledger_dir", return_value=directory.as_posix() if single_ledger else ""):
                    note = status_block.continuation_note("o/r", "14", directory, "abc")
                    updated = auto_continue.apply_note(status, note)
                    if eligible:
                        self.assertIn("Continues automatically", updated)
                        self.assertNotIn(auto_continue.MANUAL_HINT, updated)
                        self.assertEqual(gh.call_count, 2)
                    else:
                        self.assertEqual(updated, status)
                        gh.assert_called_once_with("api", "repos/o/r/pulls/14")

    def test_shows_the_stop_and_needs_the_blocklist(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "specs/042-x"
            directory.mkdir(parents=True)
            (directory / "gates.md").write_text(ledger_text(), encoding="utf-8")
            (directory / "tasks.md").write_text(tasks_text(3, 20), encoding="utf-8")
            body = auto_continue.relay_body(ledger(), {"after": "7", "session": 1})
            relay_comment = {"body": body, "created_at": "2026-12-09T08:00:00Z", "user": {"login": "owner", "type": "User"}}

            def note(env):
                with patch.dict(os.environ, env, clear=True), \
                        patch.object(status_block, "gh", side_effect=[json.dumps(CheckPrTest.PR), json.dumps([[relay_comment]])]), \
                        patch.object(auto_continue, "gh_text", return_value='{"permission":"admin"}'), \
                        patch.object(auto_continue, "branch_runs", return_value=[run(7)]), \
                        patch.object(auto_continue, "ledger_dir", return_value=directory.as_posix()):
                    return status_block.continuation_note("o/r", "14", directory, "abc")

            # Copilot never started the relayed session: the block says so instead of "continues automatically".
            self.assertIn("⏹️ **Automatic continuation stopped**", note({"SDD_AUTO_CONTINUE": "on", "BLOCKED_USERS": ""}))
            # A blocked relay author doesn't count, as in the sweep: it relays again.
            self.assertIn(auto_continue.CONTINUES_MARK, note({"SDD_AUTO_CONTINUE": "on", "BLOCKED_USERS": "owner"}))
            # An older sdd-gates.yml without the blocklist keeps the manual guidance.
            self.assertEqual(note({"SDD_AUTO_CONTINUE": "on"}), "")


class SweepWiringTest(unittest.TestCase):
    def sweep(self, value="on", draft=False, labels=(), triage_action="skip", runs=(), stale=False,
              result=("relay", "why"), body=""):
        import triage_sweep
        pr = {"number": 14, "state": "open", "draft": draft, "labels": [{"name": name} for name in labels], "body": body,
              "head": {"ref": "copilot/x", "sha": "abc", "repo": {"full_name": "o/r"}}, "base": {"repo": {"full_name": "o/r"}}}
        env = {"GITHUB_REPOSITORY": "o/r", "PR": "14", "SDD_AUTO_CONTINUE": value, "RELAY_TOKEN": "pat", "DRY_RUN": "true"}
        with patch.dict(os.environ, env, clear=True), patch.object(triage_sweep.sys, "argv", ["x"]), \
                patch.object(triage_sweep, "fetch_pr", return_value=pr), \
                patch.object(triage_sweep, "permission_checker", return_value=lambda login: True), \
                patch.object(triage_sweep, "verified_review_history", return_value=([], [{"id": "T1", "comments": [{}]}])), \
                patch.object(triage_sweep, "waiting_since", return_value="2026-12-20T10:00:00Z" if stale else ""), \
                patch.object(triage_sweep, "stale_lock", return_value=False), \
                patch.object(triage_sweep, "refresh_gates") as refresh, \
                patch.object(triage_sweep, "plan", return_value=(triage_action, "why", "owner")), \
                patch.object(triage_sweep, "gh_text", return_value="main\n"), \
                patch.object(triage_sweep, "run_gh") as dispatch, \
                patch.object(triage_sweep, "fetch_recent_triage_runs", return_value=runs), \
                patch.object(triage_sweep.auto_continue, "check_pr", return_value=result) as check, \
                redirect_stdout(StringIO()) as out:
            self.assertEqual(triage_sweep.main(), 0)
        self.refreshed = refresh.called
        return check, dispatch, out.getvalue()

    def test_a_stop_refreshes_a_status_block_that_still_says_it_continues(self):
        for result, body, refreshed in ((("stop", "cap"), auto_continue.CONTINUES_MARK, True), (("stop", "cap"), "stopped", False),
                                        (("relay", "why"), auto_continue.CONTINUES_MARK, False)):
            with self.subTest(result=result, body=body):
                self.sweep(draft=True, result=result, body=body)
                self.assertEqual(self.refreshed, refreshed)

    def test_the_sweep_runs_continuation_only_when_turned_on_even_for_drafts(self):
        for value, called in (("on", True), ("", False), ("off", False)):
            with self.subTest(value=value):
                check, _, _ = self.sweep(value=value, draft=True)
                self.assertEqual(check.called, called)
                if called:
                    self.assertEqual(check.call_args.args[3], "pat")

    def test_defers_continuation_while_triage_is_locked_queued_or_dispatched(self):
        queued = {"display_title": "SDD review triage: PR #14", "status": "queued"}
        cases = (({"labels": ["sdd:review-triage"]}, "sdd:review-triage"),
                 ({"labels": ["sdd:re-triage"]}, "sdd:re-triage"),
                 ({"runs": [queued]}, "a review triage run is queued or active"),
                 ({"triage_action": "dispatch"}, "review triage was dispatched in this sweep"),
                 ({"triage_action": "wait"}, "review triage follows the running spec-conformance review"),
                 ({"stale": True}, "an escalated review thread waits for a human decision"))
        for kwargs, reason in cases:
            with self.subTest(kwargs=kwargs):
                check, dispatch, out = self.sweep(**kwargs)
                check.assert_not_called()
                self.assertIn(reason, out)
                self.assertEqual(dispatch.called, kwargs.get("triage_action") == "dispatch")

        completed = dict(queued, status="completed")
        other_pr = dict(queued, display_title="SDD review triage: PR #15")
        check, _, _ = self.sweep(runs=[completed, other_pr])
        check.assert_called_once()

    def test_the_workflows_pass_the_variable_and_token(self):
        sweep = (ROOT / ".github/workflows/sdd-triage-sweep.yml").read_text(encoding="utf-8")
        self.assertIn("SDD_AUTO_CONTINUE: ${{ vars.SDD_AUTO_CONTINUE }}", sweep)
        self.assertIn("RELAY_TOKEN: ${{ secrets.GH_AW_AGENT_TOKEN }}", sweep)
        gates = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        self.assertIn("SDD_AUTO_CONTINUE: ${{ vars.SDD_AUTO_CONTINUE }}", gates)
        # The status block reads Copilot's runs and applies the sweep's blocklist.
        self.assertIn("\npermissions:\n  # Read Copilot's runs", gates)
        status_step = gates.split("- name: Refresh the status block", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("BLOCKED_USERS: ${{ vars.GH_AW_GITHUB_BLOCKED_USERS }}", status_step)
        notify_step = gates.split("- name: Notify the people this waits on", 1)[1].split("\n      - name:", 1)[0]
        for step in (status_step, notify_step):
            self.assertIn("SDD_MAINTAINERS: ${{ vars.SDD_MAINTAINERS }}", step)
        # The stop notice can read the linked issue to name its requester.
        sweep_job = sweep.split("\n  sweep:\n", 1)[1]
        self.assertIn("      issues: read\n", sweep_job.split("    steps:", 1)[0])


class StoppedNoticeTest(unittest.TestCase):
    def test_mentions_people_once_per_stop(self):
        pr = {"state": "open", "user": {"login": "alice"}, "body": "Closes #3"}
        posted = []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                posted.append(kwargs.get("input_text", ""))
                return "{}"
            return json.dumps(pr if args[1] == "repos/o/r/pulls/14" else {"user": {"login": "carol"}})

        def run(comments):
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "bob"}), \
                    patch.object(notify, "gh", side_effect=gh), \
                    patch.object(notify, "gh_list", return_value=list(comments)), redirect_stdout(StringIO()):
                notify.main(["continue-stopped", "--number", "14", "--key", "cap-1", "--reason", "it reached its cap"])

        run([])
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0].startswith("🔔 @carol @bob: automatic continuation stopped: it reached its cap."))
        self.assertIn("<!-- sdd-notify:continue-stopped key=cap-1 -->", posted[0])
        run([{"user": {"login": "github-actions[bot]"}, "created_at": "2026-12-10T12:00:00Z", "body": posted[0]}])
        self.assertEqual(len(posted), 1, "once per stop")


if __name__ == "__main__":
    unittest.main()
