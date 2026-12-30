"""Exercise the decision rule and the trusted checks on inline decisions without posting to GitHub."""

import json
import os
import tempfile
from pathlib import Path
import sys
import unittest
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
import notify
import triage_decisions as choices
import triage_sweep as sweep


BOT = {"__typename": "Bot", "login": "github-actions"}
FOOTER = "\n<!-- gh-aw-agentic-workflow: review, workflow_id: sdd-review-triage, run: x -->"
HEAD = "a" * 40
REPO = "octo/repo"
PR = {"number": 14, "state": "open", "draft": False,
      "head": {"sha": HEAD, "ref": "feature", "repo": {"full_name": REPO}},
      "base": {"repo": {"full_name": REPO}}, "labels": []}


def at(second):
    return f"2026-12-15T01:00:{second:02d}Z"


def reply(number, body, second=2, author=BOT):
    return {"databaseId": number, "url": f"https://github.com/{REPO}/pull/14#discussion_r{number}",
            "body": body, "author": author, "createdAt": at(second),
            "lastEditedAt": None, "isMinimized": False}


def thread(number):
    return {"id": f"PRRT_{number}", "isResolved": False, "isOutdated": False, "path": "example.py",
            "comments": [reply(number, "Review", 1, {"__typename": "User", "login": "reviewer"}),
                         reply(number + 100, "🙋 **Escalated:** Choose.\n**Recommended:** apply\nEvidence: line 4" + FOOTER)]}


def blocked(root=11, decision="discussion_r77", branch="feature", sha=HEAD):
    return ("🙋 **Escalated:** CI-only dependency missing.\n\n"
            f"Handoff E{root}: [decision](https://github.com/octo/repo/pull/14#{decision}) on `{branch}` at `{sha}`\n\n"
            "**Recommended:** Land the proposed change on this branch.\n\n"
            "**Evidence:** Run the project checks on the new head.\n\n"
            "Maintainer: reply `triage: apply` here after it lands.")


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.threads = [thread(11), thread(22), thread(33)]
        self.enterContext(patch.object(sweep, "_review_head", return_value=HEAD))
        self.writer = lambda name: name in ("owner", "writer")
        env = patch.dict(os.environ, {"GITHUB_SERVER_URL": "https://github.com"})
        env.start()
        self.addCleanup(env.stop)

    def guidance(self, notified=("PRRT_11", "PRRT_22", "PRRT_33")):
        with patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.dict(os.environ, {"BLOCKED_USERS": ""}), \
                patch.object(sweep, "run_gh", side_effect=AssertionError("must not write")):
            return notify.escalation_reason(REPO, 14, list(notified), self.threads)

    def test_notice_lists_mixed_threads_once_in_gate_order(self):
        first, second, _ = self.threads
        first["isResolved"] = True
        second["comments"][0]["author"] = {"__typename": "Bot", "login": "review-app[bot]"}
        second["comments"] += [reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"}),
                               reply(302, blocked(root=22) + FOOTER, 6)]
        self.threads.reverse()
        text = self.guidance(["PRRT_11", "PRRT_22"])
        self.assertTrue(text.startswith("2 escalated review threads"))
        self.assertEqual(text.count("#discussion_r"), 2)
        self.assertLess(text.index("[E11]"), text.index("[E22]"))
        self.assertIn("[E11](https://github.com/octo/repo/pull/14#discussion_r11) · reviewer · "
                      "resolved, still undecided", text)
        self.assertIn("[E22](https://github.com/octo/repo/pull/14#discussion_r22) · review-app[bot] · "
                      "triage couldn't carry out the decision · its last reply in the thread says what it needs", text)
        self.assertNotRegex(text, r"@|E33|github-actions|Recommended|Evidence|Review decisions")
        only_handoff = self.guidance(["PRRT_22"])
        for notice in (text, only_handoff):
            self.assertIn("reply in each thread", notice)
            for command in ("apply", "reject <reason>", "<instructions>", "explain <question>"):
                self.assertIn(f"`triage: {command}`", notice.split("\n\n", 2)[-1])

    def test_notice_keeps_safe_root_details_without_echoing_comment_content(self):
        first, second, third = [t["comments"][0] for t in self.threads]
        first.update(author=None, url="https://bad.example", body="@someone [link](https://bad.example)")
        second["author"]["login"] = "name\n@someone <!-- hide -->"
        third.update(databaseId="33](https://bad.example)", author={"login": "known"})
        text = self.guidance()
        self.assertIn("[E11](https://github.com/octo/repo/pull/14#discussion_r11) · unknown reviewer", text)
        self.assertIn("[E22](https://github.com/octo/repo/pull/14#discussion_r22) · unknown reviewer", text)
        self.assertIn("known ·", text)
        self.assertEqual(text.count("#discussion_r"), 2)
        self.assertNotRegex(text, r"@|bad\.example|github-actions|<!--|PRRT_")

    def test_notice_omits_ambiguous_links_but_keeps_other_threads(self):
        self.threads[1]["comments"][0]["databaseId"] = 11
        text = self.guidance()
        self.assertNotIn("#discussion_r11", text)
        self.assertIn("[E33](https://github.com/octo/repo/pull/14#discussion_r33)", text)
        self.assertEqual(text.count("  - "), 3)

    def test_notices_keep_unverified_fixes_open_for_triage(self):
        notices = {"thread list": self.guidance(),
                   "summary": "\n".join(notify.waiting_reasons("", False, 1, False))}
        for kind, text in notices.items():
            with self.subTest(kind=kind):
                self.assertIn("`triage: fixed <commit>`", text)
                self.assertIn("Resolve the thread first only if you've verified the fix", text)
                self.assertIn("leave it open for triage to verify", text)

    def test_notice_reports_pending_triage_and_resolution_without_requesting_replay(self):
        owner = {"__typename": "User", "login": "owner"}
        url = "https://github.com/octo/repo/pull/14#discussion_r77"
        self.threads[0]["comments"] += [
            reply(77, "triage: apply", 4, owner),
            reply(201, f"Applied in fix.\n{choices.recheck_line(11, url)}\n"
                       f"Evidence: passed at `{HEAD[:12]}`: regression." + FOOTER, 8)]
        self.threads[2]["comments"].append(reply(99, "triage: apply", 9, owner))
        text = self.guidance(["PRRT_11", "PRRT_33"])
        self.assertIn("resolution pending", text)
        self.assertIn("awaiting triage", text)
        self.assertEqual(text.count("No reply needed"), 2)
        self.assertNotRegex(text, r"triage:|E22")
        with patch.dict(os.environ, {"SDD_TRIAGE": "on-request"}):
            self.assertIn("add `sdd:re-triage` to start triage", self.guidance(["PRRT_33"]))
        self.threads[0]["isResolved"] = True
        resolved = self.guidance(["PRRT_11"])
        self.assertIn("decision recorded · **No reply needed**", resolved)
        self.assertNotIn("triage:", resolved)

    def test_notice_never_guesses_writer_access(self):
        self.threads[0]["comments"].append(reply(99, "triage: apply", 4, {"__typename": "User", "login": "owner"}))
        self.assertIn("awaiting triage", self.guidance(["PRRT_11"]))
        with patch.object(self, "writer", side_effect=sweep.PermissionUnavailable):
            text = self.guidance(["PRRT_11"])
        self.assertIn("check current status", text)
        self.assertNotIn("No reply needed", text)

    def test_decision_checker_respects_blocks_and_distinguishes_unknown_permissions(self):
        permissions = ['{"permission":"read"}', '{"permission":"write"}', '{}']
        with patch.dict(os.environ, {"BLOCKED_USERS": "other, WRITER[bot]"}), \
                patch.object(sweep, "gh_text", side_effect=permissions) as lookup:
            decides = sweep.decision_checker(REPO)
            self.assertFalse(decides("writer"))
            lookup.assert_not_called()
            self.assertFalse(decides("reader"))
            self.assertTrue(decides("owner"))
            self.assertTrue(decides("owner"))
            self.assertEqual(lookup.call_count, 2, "reuse the cached writer permission")
            with self.assertRaises(sweep.PermissionUnavailable):
                decides("unknown")

    def test_a_round_publishes_only_the_outcome_its_guard_asks_for(self):
        """Every accepted and refused set of proposed writes for one finding (E11), by the decision in its guard."""
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        guard = {"thread": "PRRT_11", "root": 11, "source": url + "77", "branch": "feature", "head": HEAD, "previous": "",
                 "resolved": False}
        link = "\n" + choices.recheck_line(11, url + "77")
        proven = f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: test."
        refused = "Not applied: as requested."
        push = {"type": "push_to_pull_request_branch", "output_id": "push"}
        patched = "Applied in fix.\nEvidence: passed on matching patch: test." + link
        explained = f"💬 **Explained** ([question]({url}77)): limits"

        def says(body, **changes):
            return {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "output_id": "reply", "body": body, **changes}

        def close(after="reply", thread="PRRT_11"):
            return {"type": "resolve_pull_request_review_thread", "thread_id": thread, "depends-on": after}

        after_push = {"depends-on": "push"}
        # A finding that was handed back before: a new decision on a new head, checked again.
        again = {"previous": choices.handoff(says(blocked())).line(), "head": "b" * 40, "source": url + "78"}
        fresh = f"Applied in fix.\nEvidence: passed at `bbbbbbbbbbbb`: test."
        relinked = f"{fresh}\n{choices.recheck_line(11, url + '78')}"
        for name, decision, proposed, accepted in [
                ("proven fix", "apply", [says(proven + link), close()], True),
                ("pushed fix", "apply", [push, says(patched, **after_push), close()], True),
                ("no evidence", "apply", [says("Applied in fix." + link), close()], False),
                ("resolved before the reply", "apply", [says(proven + link), close("other")], False),
                ("reply doesn't wait for the push", "apply", [push, says(patched), close()], False),
                ("evidence is older than the push", "apply", [push, says(proven + link, **after_push), close()], False),
                ("no link", "apply", [says(proven), close()], False),
                ("two links", "apply", [says(f"{proven}{link}\n{choices.none_line(11)}"), close()], False),
                ("another decision", "apply", [says(proven + link.replace("r77", "r78")), close()], False),
                ("another finding", "apply", [says(proven + link.replace("E11", "E22")), close()], False),
                ("another pull request", "apply", [says(proven + link.replace("pull/14", "pull/15")), close()], False),
                ("a second thread's reply", "apply", [says(proven + link), close(), says(proven + link, comment_id=900)], False),
                ("a second thread resolved", "apply", [says(proven + link), close(), close(thread="PRRT_other")], False),
                ("handed back", "apply", [says(blocked())], True),
                ("handed back twice", "apply", [says(blocked()), says(blocked())], False),
                ("handed back and resolved", "apply", [says(blocked()), close()], False),
                ("resolved without a reply", "apply", [close()], False),
                ("handed back for another branch", "apply", [says(blocked(branch="wrong"))], False),
                ("rejected", "reject", [says(refused + link), close()], True),
                ("a person's rejection escalated again", "reject", [says(blocked())], False),
                ("instructions declined", "instructions", [says(refused + link), close()], True),
                ("instructions carried out", "instructions", [says(proven + link), close()], True),
                ("instructions only acknowledged", "instructions", [says("Instructions carried out." + link), close()], False),
                ("instructions without evidence", "instructions", [says("Applied in unverified fix." + link), close()], False),
                ("instructions without a link", "instructions", [says(refused), close()], False),
                ("empty reply", "instructions", [says(""), close()], False),
                ("answered", "explain", [says(explained)], True),
                ("answered and resolved", "explain", [says(explained), close()], False),
                ("another question answered", "explain", [says(explained.replace("r77", "r78"))], False),
                ("same handoff repeated", {"previous": again["previous"]}, [says(blocked())], False),
                ("handed back again", again, [says(blocked(decision="discussion_r78", sha="b" * 40))], True),
                ("evidence from the old head", again, [says(relinked.replace("b" * 12, "a" * 12)), close()], False),
                ("fix without a link", again, [says(fresh), close()], False),
                ("fix on the new head", again, [says(relinked), close()], True),
                ("already resolved", dict(again, resolved=True), [says(relinked)], True),
                ("already resolved, resolved again", dict(again, resolved=True), [says(relinked), close()], False)]:
            changes = decision if isinstance(decision, dict) else {"action": decision}
            with self.subTest(name):
                if accepted:
                    choices.check_inline_outputs([dict(guard, **changes)], proposed)
                else:
                    with self.assertRaises(ValueError):
                        choices.check_inline_outputs([dict(guard, **changes)], proposed)

    def test_a_mistyped_thread_id_is_taken_from_the_reply(self):
        """#477: one wrong character in one resolution discarded a whole round."""
        guards = [{"thread": f"PRRT_{n}", "root": n, "resolved": False, "action": "review", "head": HEAD} for n in (11, 12)]
        says = [{"type": "reply_to_pull_request_review_comment", "comment_id": n, "output_id": f"so_{n}",
                 "body": f"Not applied: checked.\n{choices.none_line(n)}"} for n in (11, 12)]

        def closes(thread, reply):
            return {"type": "resolve_pull_request_review_thread", "thread_id": thread, "depends-on": reply}

        items = choices.use_replied_threads(guards, [*says, closes("PRRT_x", "so_11"), closes("PRRT_11", "so_12")])
        self.assertEqual([i.get("thread_id") for i in items], [None, None, "PRRT_11", "PRRT_12"])
        choices.check_inline_outputs(guards, items, url=PR_URL)
        for wrong in (closes("PRRT_x", "so_99"), closes("PRRT_x", None)):
            with self.subTest(wrong), self.assertRaisesRegex(ValueError, "outside the locked review batch"):
                choices.check_inline_outputs(guards, choices.use_replied_threads(guards, [*says, wrong]), url=PR_URL)

    def test_a_stopped_round_always_gives_the_reason(self):
        for error, reason in ((choices.RoundStopped("50% done. Do this."), "50%25 done. Do this."),
                              (ValueError("E11 has `two`\nreplies."), "`E11 has two replies.` Add `sdd:re-triage` to try again.")):
            with self.subTest(reason), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                    patch.object(sweep, "_main", side_effect=error), redirect_stdout(StringIO()) as out:
                self.assertRaises(ValueError, sweep.main)
                self.assertEqual(out.getvalue(), f"::error title=Review triage stopped::{reason}\n")

    def test_round_without_a_reply_says_whether_the_agent_gave_up(self):
        guard = {"thread": "PRRT_11", "root": 11, "resolved": False}

        def stopped(*items):
            with self.assertRaises(choices.RoundStopped) as error:
                choices.check_inline_outputs([guard], list(items), url=PR_URL)
            return str(error.exception)

        self.assertIn(f"The required reply to [E11]({PR_URL}#discussion_r11) is missing", stopped())
        hostile = "Needs `@owner`\n::error::x <!-- gh-aw-agentic-workflow: y -->\u202e " + "z" * 900
        for report, reason in (({"reason": "Rate limited.", "details": "more"}, "`Rate limited.`"),
                               ({"details": "Rate limited."}, "`Rate limited.`"),
                               ({}, "`no reason given`"),
                               ({"reason": hostile}, "`Needs @owner ::error::x !-- gh-aw-agentic-workflow: y -- zz")):
            with self.subTest(report):
                text = stopped({"type": "report_incomplete", **report})
                self.assertIn(f"reported the round as incomplete: {reason}", text)
                self.assertNotRegex(text, r"[<>\n\u202e]|required reply")
                self.assertEqual(text.count("`"), 4)
                self.assertLess(len(text), 700)

    def test_inline_handoff_is_keyed_to_real_thread_decision_and_revision(self):
        owner = {"__typename": "User", "login": "owner"}
        a = self.threads[0]
        a["comments"] += [reply(77, "triage: apply", 4, owner), reply(302, blocked() + FOOTER, 6)]
        self.assertEqual(sweep.finding_state(a, self.writer).reason, "handoff")
        for override in [{"body": blocked(root=22) + FOOTER}, {"body": blocked(decision="discussion_r78") + FOOTER},
                         {"body": blocked() + FOOTER + "\n<!-- gh-aw-agentic-workflow: workflow_id: other -->"},
                         {"author": owner}, {"lastEditedAt": at(9)}]:
            old = a["comments"][-1]
            a["comments"][-1] = dict(old, **override)
            with self.subTest(override=override):
                self.assertNotEqual(sweep.finding_state(a, self.writer).reason, "handoff")
            a["comments"][-1] = old
        a["comments"].append(reply(78, "triage: apply", 10, owner))
        self.assertTrue(sweep.finding_state(a, self.writer).decision.url.endswith("#discussion_r78"))

    @contextmanager
    def publication(self, guards, items):
        """Yields a function that checks a round before publication: (what is left to publish, whether another round
        follows)."""
        self.live = dict(PR, head=dict(PR["head"]), labels=[{"name": sweep.LOCK_LABEL}])
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp, "agent_output.json")
            env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GH_AW_AGENT_OUTPUT": str(output),
                   "INLINE_GUARDS": json.dumps(guards)}

            def publish():
                output.write_text(json.dumps({"items": items}), encoding="utf-8")
                with redirect_stdout(StringIO()) as out, \
                        patch.object(sweep, "_review_head", return_value=self.live["head"]["sha"]):
                    self.assertEqual(sweep.main(), 0)
                return (json.loads(output.read_text(encoding="utf-8"))["items"],
                        "::notice title=Review triage continues::" in out.getvalue())

            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                    patch.object(sweep, "fetch_pr", side_effect=lambda *_: self.live), \
                    patch.object(sweep, "fetch_timeline", return_value=[]), \
                    patch.object(sweep, "fetch_threads", side_effect=lambda *_, **__: self.threads), \
                    patch.object(sweep, "permission_checker", return_value=self.writer), \
                    patch.object(sweep, "run_gh", side_effect=AssertionError("validator must never write")):
                yield publish

    def test_a_round_never_publishes_an_answer_to_something_else(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r77"
        source = reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"})
        comments = self.threads[0]["comments"]
        comments.append(source)
        root = comments[0]
        guard = {"thread": "PRRT_11", "root": 11, "source": url, "branch": "feature",
                 "head": HEAD, "previous": "", "resolved": False, "action": "apply",
                 "revision": sweep.root_revision(root), "replies": sweep.replies_revision(comments)}
        items = [{"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": blocked()}]
        plain = reply(79, "The other caller needs this too.", 9, source["author"])
        done = reply(400, f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: test.\n{choices.recheck_line(11, url)}" + FOOTER, 8)
        unproven = reply(399, f"Applied in abc1234.\n{choices.recheck_line(11, url)}" + FOOTER, 7)
        newer = dict(source, databaseId=78, url=url[:-1] + "8", createdAt=at(9))
        with self.publication([guard], items) as publish:
            self.assertEqual(publish(), (items, False))
            for why, target, changes, again in (
                    ("the branch moved", self.live["head"], {"sha": "b" * 40}, True),
                    ("the branch was renamed", self.live["head"], {"ref": "other"}, True),
                    ("merged and unlocked", self.live, {"state": "closed", "labels": []}, False),
                    ("back to draft", self.live, {"draft": True}, False),
                    ("resolved, but the change is still open", self.threads[0], {"isResolved": True}, True),
                    ("the finding was edited, so its decision is stale", root, {"lastEditedAt": at(5)}, False),
                    ("the finding's text differs", root, {"body": "Review. Also rename it."}, True),
                    ("the decision was edited", source, {"lastEditedAt": at(5)}, True),
                    ("the decision became an instruction", source, {"body": "triage: leave this unchanged"}, True),
                    ("the decision was withdrawn", source, {"isMinimized": True}, False),
                    ("a reply that decides nothing", self.threads[0], {"comments": [*comments, plain]}, True),
                    ("a newer decision", self.threads[0], {"comments": [*comments, newer]}, True),
                    ("carried out meanwhile", self.threads[0], {"comments": [*comments, done]}, False)):
                with self.subTest(why), patch.dict(target, changes):
                    self.assertEqual(publish(), ([], again))
        # A linked reply without a verified fix leaves the decision open (US1 scenario 4).
        comments.append(unproven)
        with self.publication([dict(guard, replies=sweep.replies_revision(comments))], items) as publish:
            self.assertEqual(publish(), (items, False))
            # Someone who may not decide any more, and an incomplete read, publish nothing.
            with patch.dict(os.environ, {"BLOCKED_USERS": "owner"}):
                self.assertEqual(publish(), ([], False))
            with patch.object(sweep, "fetch_threads", side_effect=sweep.HistoryIncomplete("partial page")), \
                    redirect_stdout(StringIO()):
                self.assertEqual(sweep.main(), 1)

    def test_a_missing_reply_names_the_watchdog_that_ended_the_agent(self):
        thread = self.threads[1]
        guard = {"thread": thread["id"], "root": thread["comments"][0]["databaseId"], "source": "", "branch": "feature",
                 "head": HEAD, "resolved": False, "action": "review", "revision": sweep.root_revision(thread["comments"][0])}
        del thread["comments"][1:]
        armed = "[copilot-harness] attempt 1: post-result watchdog armed inactivityTimeout=600000ms\n"
        fired = "[copilot-harness] attempt 1: post-result watchdog terminating idle process after 600703ms (SIGTERM)\n"
        with self.publication([guard], []) as publish:
            log = Path(os.environ["GH_AW_AGENT_OUTPUT"]).with_name("agent-stdio.log")
            for text, named in ((None, False), (armed, False), (armed + "$ grep " + fired, False), (armed + fired, True)):
                with self.subTest(text), self.assertRaises(choices.RoundStopped) as error:
                    if text:
                        log.write_text(text, encoding="utf-8")
                    publish()
                self.assertEqual("gh-aw ended the agent" in str(error.exception), named)

    def test_a_draft_still_requires_the_original_locked_round(self):
        guard = {"head": HEAD, "branch": "feature"}
        with self.publication([guard], []):
            self.live["draft"] = True
            for why, target, changes in (
                    ("fork", self.live["head"], {"repo": {"full_name": "other/repo"}}),
                    ("missing lock", self.live, {"labels": []}),
                    ("missing guards", os.environ, {"INLINE_GUARDS": ""})):
                with self.subTest(why), patch.dict(target, changes), \
                        self.assertRaisesRegex(ValueError, "original locked round"):
                    sweep.validate_live_decisions(REPO, 14, self.writer)

    def test_a_changed_thread_is_left_out_and_its_fix_keeps_every_fix_back(self):
        """#341: E11 changes during the round. E22 is another fix, E33 is a rejection."""
        guards = [{"thread": t["id"], "root": t["comments"][0]["databaseId"], "source": "", "branch": "feature", "head": HEAD,
                   "resolved": False, "action": "review", "revision": sweep.root_revision(t["comments"][0])} for t in self.threads]
        for t in self.threads:
            del t["comments"][1:]
        push = {"type": "push_to_pull_request_branch", "output_id": "push"}

        def answer(root, body, **after):
            return [{"type": "reply_to_pull_request_review_comment", "comment_id": root, "output_id": f"r{root}",
                     "body": f"{body}\n{choices.none_line(root)}", **after},
                    {"type": "resolve_pull_request_review_thread", "thread_id": f"PRRT_{root}", "depends-on": f"r{root}"}]

        fixed, rejected = "Applied in fix.\nEvidence: passed on matching patch: test.", "Not applied: not needed."
        fix, other = answer(22, fixed, **{"depends-on": "push"}), answer(33, rejected)
        label = {"type": "add_labels", "labels": ["sdd:re-review"], "depends-on": "push"}
        summary = {"type": "add_comment", "body": "### Review triage: round 1\n\n| Thread |", "depends-on": "push"}
        for why, first, left, pushed in (("its answer was a rejection", answer(11, rejected), ("E11",), True),
                                         ("its answer was a fix", answer(11, fixed, **{"depends-on": "push"}), ("E11", "E22"), False),
                                         ("it has no answer", [], ("E11", "E22"), False)):
            with self.subTest(why), self.publication(guards, [push, *first, *fix, *other, label, summary]) as publish, \
                    patch.dict(self.threads[0], {"isResolved": True}):
                published, again = publish()
                self.assertEqual(published[:-1], [push, *fix, *other, label] if pushed else other)
                self.assertEqual(published[-1].get("depends-on"), "push" if pushed else None)
                body = published[-1]["body"]
                self.assertTrue(body.startswith("### Review triage: round 1\n\n**Left out:** [E11]("))
                self.assertTrue(body.endswith("\n| Thread |"))
                self.assertEqual([key for key in ("E11", "E22", "E33") if f"[{key}](" in body], list(left))
                self.assertEqual("No fix of this round was pushed" in body, not pushed)
                self.assertEqual(again, not pushed, "E22 still needs its fix; E11 was resolved")


PR_URL = "https://github.com/octo/repo/pull/14"


class LinkLineTest(unittest.TestCase):
    """The link-line grammar (specs/283-direct-review-decisions/contracts/decision-rule.md#link-lines)."""

    def links(self, body):
        return choices.linked_decisions(body, PR_URL)

    def test_each_line_names_one_decision(self):
        inline = f"{PR_URL}#discussion_r905"
        cases = {
            "recheck": (f"Applied in x\n{choices.recheck_line(901, inline)}\nEvidence: passed", "E901", inline),
            "handoff": (blocked(901, "discussion_r905"), "E901", inline),
            "explained": (f"💬 **Explained** ([question]({inline})): because", "", inline),
            "none": (f"Applied in x\n{choices.none_line(901)}", "E901", None),
        }
        for name, (body, entry, url) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.links(body),
                                 choices.Links(entry, frozenset({url} if url else ()), False))
        self.assertEqual(choices.none_line(901), "Decision E901: none")

    def test_conflicting_lines_link_nothing(self):
        cases = {
            "two decisions": f"Decision E901: [decision]({PR_URL}#discussion_r905)\n"
                             f"Decision E901: [decision]({PR_URL}#discussion_r906)",
            "none and a decision": f"Decision E901: none\nDecision E901: [decision]({PR_URL}#discussion_r905)",
            "two findings": f"Decision E901: [decision]({PR_URL}#discussion_r905)\n"
                            f"Decision E902: [decision]({PR_URL}#discussion_r905)",
            "malformed": "Decision E901: apply by someone",
            "inline link to a PR comment": f"Decision E901: [decision]({PR_URL}#issuecomment-905)",
            "handoff link to a PR comment": blocked(901, "issuecomment-4400"),
            "former grouped line": f"Decision E901: apply by `maintainer` ([source]({PR_URL}#issuecomment-4400))",
        }
        for name, body in cases.items():
            with self.subTest(name):
                self.assertTrue(self.links(body).conflict)

    def test_wrong_pr_is_a_conflict(self):
        for other in ("https://github.com/octo/repo/pull/15", "https://github.com/octo/other/pull/14",
                      "https://github.com/octo/repo/pull/140"):
            with self.subTest(other):
                links = self.links(f"Applied in x\nDecision E901: [decision]({other}#discussion_r905)")
                self.assertTrue(links.conflict)
                self.assertEqual(links.decisions, frozenset({f"{other}#discussion_r905"}))
        self.assertTrue(self.links(f"💬 **Explained** ([question](https://github.com/octo/repo/pull/15"
                                   "#discussion_r905)): because").conflict)

    def test_a_reply_without_a_link_line_is_legacy(self):
        for body in ("Applied in abc1234.\nEvidence: passed at `abc1234def56`: tests",
                     "Not applied: out of scope", "🙋 **Escalated:** Choose.\n**Recommended:** apply",
                     f"See {PR_URL}#discussion_r905 and Decision E901 later", ""):
            with self.subTest(body):
                self.assertIsNone(self.links(body))


FIX = "Applied in abc1234.\nEvidence: passed at `abc1234def56`: unit tests"


def note(number, body, second, author=BOT, edited=None):
    return {"databaseId": number, "url": f"{PR_URL}#discussion_r{number}", "body": body, "author": author,
            "createdAt": at(second), "lastEditedAt": edited and at(edited), "isMinimized": False}


def outcome(number, body, second, edited=None):
    return note(number, body + FOOTER, second, edited=edited)


def escalate(number, second, extra=""):
    return outcome(number, "🙋 **Escalated:** Choose.\n**Recommended:** apply\n**Evidence:** line 4" + extra, second)


def decide(number, text, second, login="owner", edited=None):
    return note(number, text, second, {"__typename": "User", "login": login}, edited)


def finding(root, *replies, resolved=False, edited=None):
    copilot = {"__typename": "Bot", "login": "copilot-pull-request-reviewer", "databaseId": 175728472}
    return {"id": f"PRRT_{root}", "isResolved": resolved, "isOutdated": False, "path": "example.py",
            "comments": [note(root, "Null check missing", 1, copilot, edited), *replies]}


def linked(root, number):
    return choices.recheck_line(root, f"{PR_URL}#discussion_r{number}")


class FindingStateTest(unittest.TestCase):
    """The direct decision rule (specs/283-direct-review-decisions/contracts/decision-rule.md)."""

    def setUp(self):
        self.decides = lambda login: login in ("owner", "writer")

    def observed(self, threads):
        found = set()
        for item in threads:
            state = sweep.finding_state(item, self.decides)
            found.add((state.entry, state.state, state.reason, state.decision.url if state.decision else None))
        for resolved in (False, True):
            self.check_readers([dict(t, isResolved=resolved) for t in threads])
        return found

    def check_readers(self, threads):
        """Every Python reader reports exactly the findings and decisions the shared rule does."""
        rule = {t["id"]: sweep.finding_state(t, self.decides) for t in threads}
        escalated = {t["id"] for t in threads if any(sweep.ESCALATION.match(c["body"]) and not c.get("lastEditedAt")
                                                  and not c.get("isMinimized") for c in t["comments"][1:])}
        waiting = {key for key, s in rule.items() if s.state == "human"
                   or (s.decision and s.decision.action == "explain" and key in escalated)}
        open_threads = {t["id"] for t in threads if not t["isResolved"]}
        self.assertEqual({t["id"] for t in threads if any(
            "needs a human" in line for line in sweep.finding_actions([t], self.decides))}, waiting)
        self.assertEqual(sweep.review_thread_counts(threads, self.decides),
                         (len(open_threads | {key for key, s in rule.items() if s.state != "handled"}), sorted(waiting)))
        self.assertEqual({t["id"] for t in threads if sweep.waiting_since(t, self.decides)}, waiting)

    def r(self, number):
        return f"{PR_URL}#discussion_r{number}"

    def test_the_decision_rule(self):
        """Replies in thread E1 -> its state, the reason and the comment whose decision triage carries out."""
        asked, apply = escalate(2, 2), decide(3, "triage: apply", 3)
        reject, explain = decide(3, "triage: reject -- not needed", 3), decide(3, "triage: explain why", 3)
        advise = decide(3, "triage: rename the helper", 3)
        fixed, none = f"{FIX}\n{linked(1, 3)}", "\n" + choices.none_line(1)
        declined, unproven = "Not applied: the name is public API.", f"Applied in abc1234.\n{linked(1, 3)}"
        answer = f"💬 **Explained** ([question]({self.r(3)})): because"
        grouped = f"{FIX}\nDecision E1: apply by `owner` ([source]({PR_URL}#issuecomment-4400))"
        retracted = [asked, apply, outcome(4, fixed, 4), decide(5, "No longer a triage command", 5, edited=7),
                     outcome(6, f"Not applied: not needed.\n{linked(1, 5)}", 6)]

        def changed(item, **changes):
            return dict(item, **changes)

        edited, hidden = {"lastEditedAt": at(6)}, {"isMinimized": True}
        waits, legacy, stale = ("human", "escalated", None), ("human", "legacy", None), ("human", "stale", None)
        done, triage = ("handled", "", None), ("follow", "", None)

        def pending(number):
            return ("follow", "", number)

        for why, replies, expected, *root in [
                ("untriaged", [], triage),
                ("resolved without triage", [], done, {"resolved": True}),
                ("undecided", [asked], waits),
                ("resolved by an unknown account", [asked], waits, {"resolved": True}),
                ("carried out", [asked, apply, outcome(4, fixed, 4)], done),
                ("the same outcome twice", [asked, apply, outcome(4, fixed, 4), outcome(5, fixed, 5)], done),
                ("decided again during triage",
                 [asked, apply, decide(4, "triage: reject -- no", 4), outcome(5, fixed, 5)], pending(4)),
                ("decided again after the outcome",
                 [asked, apply, outcome(4, fixed, 4), decide(5, "triage: reject -- revert", 5)], pending(5)),
                ("two decisions in one second", [asked, apply, decide(4, "triage: reject -- no", 3)], pending(4)),
                # Only a writer's visible comment decides.
                ("a stranger decides", [asked, decide(3, "triage: apply", 3, login="stranger")], waits),
                ("a stranger's decision carried out",
                 [asked, decide(3, "triage: apply", 3, login="stranger"), outcome(4, fixed, 4)], waits),
                ("a bot decides", [asked, note(3, "triage: apply", 3, {"__typename": "Bot", "login": "owner"})], waits),
                ("minimized decision", [asked, changed(apply, **hidden)], waits),
                # Edits: a decision covers only what the person saw.
                ("finding edited after the decision", [asked, apply], stale, {"edited": 4}),
                ("finding edited before the decision", [escalate(2, 3), decide(3, "triage: apply", 4)], pending(3), {"edited": 2}),
                ("escalation edited after the decision", [changed(asked, **edited), apply], stale),
                ("the same, escalated again", [changed(asked, **edited), apply, escalate(4, 4, none)], stale),
                ("the same, escalated and decided again",
                 [changed(asked, **edited), escalate(3, 3), decide(4, "triage: apply", 4)], pending(4)),
                ("decision edited after the outcome",
                 [asked, decide(3, "triage: apply", 3, edited=6), outcome(4, fixed, 5)], ("human", "edited", None)),
                ("decision edited before the outcome",
                 [asked, decide(3, "triage: apply", 3, edited=4), outcome(4, fixed, 5)], done),
                ("decision edited into plain text", retracted, ("human", "edited", None)),
                ("the same, decided again", [*retracted, decide(8, "triage: apply", 8)], pending(8)),
                # A later escalation asks again; an older outcome or decision doesn't answer it.
                ("reopened after the outcome", [asked, apply, outcome(4, fixed, 4), escalate(5, 5, none)], waits),
                ("escalated between decision and outcome", [asked, apply, escalate(4, 4, none), outcome(5, fixed, 5)], waits),
                ("the same, but edited", [asked, apply, changed(escalate(4, 4, none), **edited), outcome(5, fixed, 5)], stale),
                ("the same, but minimized", [asked, apply, changed(escalate(4, 4, none), **hidden), outcome(5, fixed, 5)], done),
                ("escalated again without an outcome", [asked, apply, escalate(4, 4, none)], waits),
                ("first escalation, unaware of the decision", [apply, escalate(4, 4, none)], pending(3)),
                ("escalation about the older decision",
                 [asked, apply, decide(4, "triage: reject -- no", 4), escalate(5, 5, "\n" + linked(1, 3))], pending(4)),
                ("only an edited escalation", [changed(asked, **edited)], triage),
                ("only a minimized escalation, then a question", [changed(asked, **hidden), explain], pending(3)),
                # An escalation without a decision is answered only by an explicit "none".
                ("unlinked outcome without a decision", [asked, outcome(4, FIX, 4)], waits),
                ("the same, edited", [asked, outcome(4, FIX, 4, edited=5)], waits),
                ("the same, minimized", [asked, changed(outcome(4, FIX, 4), **hidden)], waits),
                ("no longer needs a decision", [asked, outcome(4, FIX + none, 4)], done),
                ("none and a decision", [asked, outcome(4, f"{FIX}{none}\n{linked(1, 3)}", 4)], ("human", "conflict", None)),
                # An outcome counts only for the decision it links, and only with proof.
                ("unlinked fix", [asked, apply, outcome(4, FIX, 4)], legacy),
                ("the same in a resolved thread", [asked, apply, outcome(4, FIX, 4)], legacy, {"resolved": True}),
                ("unlinked rejection", [asked, reject, outcome(4, declined, 4)], legacy),
                ("unlinked fix, decided again", [asked, apply, outcome(4, FIX, 4), decide(5, "triage: apply", 5)], pending(5)),
                ("outcome that denies the decision", [asked, apply, outcome(4, FIX + none, 4)], pending(3)),
                ("outcome for another pull request",
                 [asked, apply, outcome(4, fixed.replace("pull/14", "pull/15"), 4)], ("human", "conflict", None)),
                ("apply without evidence", [asked, apply, outcome(4, unproven, 4)], pending(3)),
                ("the same, then fixed", [asked, apply, outcome(4, unproven, 4), outcome(5, fixed, 5)], done),
                ("the same, decision edited",
                 [asked, decide(3, "triage: apply", 3, edited=5), outcome(4, unproven, 4)], ("human", "edited", None)),
                ("the same, escalated", [asked, apply, outcome(4, unproven, 4), escalate(5, 5, none)], waits),
                ("rejection answered with a fix", [asked, reject, outcome(4, fixed, 4)], ("human", "unproven", None)),
                ("instructions only acknowledged",
                 [asked, advise, outcome(4, f"Done.\n{linked(1, 3)}", 4)], ("human", "unproven", None)),
                ("instructions carried out", [asked, advise, outcome(4, fixed, 4)], done),
                ("instructions declined with a reason", [asked, advise, outcome(4, f"{declined}\n{linked(1, 3)}", 4)], done),
                # Questions and handoffs go back to whoever waited.
                ("question", [asked, explain], pending(3)),
                ("answered question", [asked, explain, outcome(4, answer, 4)], waits),
                ("another question answered", [asked, explain, outcome(4, answer.replace("r3)", "r33)"), 4)], pending(3)),
                ("answered question without an escalation", [explain, outcome(4, answer, 4)], done),
                ("handed back", [asked, apply, outcome(4, blocked(1, "discussion_r3"), 4)], ("human", "handoff", None)),
                ("handoff of another finding", [asked, apply, outcome(4, blocked(2, "discussion_r3"), 4)], ("human", "conflict", None)),
                ("question answered after a handoff",
                 [asked, apply, outcome(4, blocked(1, "discussion_r3"), 4), decide(5, "triage: explain why", 5),
                  outcome(6, answer.replace("r3)", "r5)"), 6)], waits),
                # Decisions for several findings in a PR comment no longer exist, so citing one clears nothing.
                ("cites a grouped decision", [asked, outcome(4, grouped, 4)], ("human", "conflict", None), {"resolved": True}),
                ("handed back for a grouped decision",
                 [asked, outcome(4, blocked(1, "issuecomment-4400"), 4)], ("human", "conflict", None))]:
            state, reason, decision = expected
            with self.subTest(why):
                self.assertEqual(self.observed([finding(1, *replies, **dict(*root))]),
                                 {("E1", state, reason, decision and self.r(decision))})

    def test_a_thread_that_its_reviewer_or_a_writer_resolved_is_handled(self):
        """#335, without reopening #109: a change that a person asked for blocks until triage carried it out."""
        reviewer, owner = ("Copilot", 175728472), ("owner", 1)
        asked, apply = escalate(2, 2), decide(3, "triage: apply", 3)
        instructions = decide(3, "triage: rename it", 3)
        link = "\n" + linked(1, 3)
        waits, done, pending = ("human", "escalated"), ("handled", ""), ("follow", "")
        for why, replies, by, expected, *reason in [
                ("the reviewer, fixed", [asked], reviewer, done, "ADDRESSED"),
                ("the reviewer, withdrawn", [asked], reviewer, done, "INVALID"),
                ("the reviewer, valid but left open", [asked], reviewer, waits, "WONT_FIX"),
                ("the same, and nobody answered", [], reviewer, waits, "WONT_FIX"),
                ("the same, rejected by a person", [decide(3, "triage: reject -- rare", 3)], reviewer, done, "WONT_FIX"),
                ("the same, and triage recorded it", [decide(3, "triage: reject -- rare", 3),
                                                      outcome(4, "Not applied: rare." + link, 4)], reviewer, done, "WONT_FIX"),
                ("the same, resolved by a person", [], owner, done, "WONT_FIX"),
                ("the reviewer, fixed, and nobody answered", [], reviewer, done, "ADDRESSED"),
                ("a writer", [asked], owner, done),
                ("someone without write access", [asked], ("stranger", 2), waits),
                ("the coding agent, which shares the reviewer's login", [asked], ("Copilot", 198982749), waits),
                ("a workflow", [asked], ("github-actions[bot]", 41898282), waits),
                ("cites a grouped decision",
                 [asked, outcome(4, f"{FIX}\nDecision E1: apply by `owner` ([source]({PR_URL}#issuecomment-4400))", 4)],
                 reviewer, done),
                ("rejected", [asked, decide(3, "triage: reject -- fixed", 3)], reviewer, done),
                ("said to be fixed", [asked, decide(3, "triage: fixed in `abc1234`", 3)], owner, done),
                ("apply, then said to be fixed", [asked, apply, decide(4, "triage: Fixed", 4)], owner, done),
                ("said to be fixed by someone without write access", [asked, apply, decide(4, "triage: fixed", 4, login="stranger")],
                 owner, pending),
                ("a list of findings settles none", [asked, apply, decide(4, "triage: fixed E1 E2", 4)], owner, pending),
                ("asked", [asked, decide(3, "triage: explain why", 3)], owner, done),
                ("apply is open", [asked, apply], owner, pending),
                ("apply is open, then a question", [asked, apply, decide(4, "triage: explain why", 4)], owner, pending),
                ("apply, then rejected", [asked, apply, decide(4, "triage: reject -- fixed", 4)], reviewer, done),
                ("instructions are open", [asked, instructions], reviewer, pending),
                ("handed back", [asked, apply, outcome(4, blocked(1, "discussion_r3"), 4)], reviewer, ("human", "handoff")),
                ("a fix unaware of the apply", [asked, apply, outcome(4, f"{FIX}\n{choices.none_line(1)}", 4)], owner, pending),
                ("a linked fix without evidence", [asked, apply, outcome(4, "Applied in fix." + link, 4)], owner, pending),
                ("instructions declined without a reason", [asked, instructions, outcome(4, "Not applied: " + link, 4)],
                 reviewer, ("human", "unproven")),
                ("instructions declined with a reason", [asked, instructions, outcome(4, "Not applied: public API." + link, 4)],
                 reviewer, done),
                ("a fix linked to the wrong finding", [asked, apply, outcome(4, f"{FIX}\n{linked(2, 3)}", 4)],
                 owner, ("human", "conflict")),
                ("fixed, in the format before 2.0", [asked, apply, outcome(4, "Applied in fix.", 4)], reviewer, done),
                ("refused, in the format before 2.0", [asked, apply, outcome(4, "Not applied: no.", 4)], reviewer,
                 ("human", "legacy")),
                ("fixed, then the decision was edited",
                 [asked, decide(3, "triage: apply", 3, edited=6), outcome(4, f"{FIX}\n{linked(1, 3)}", 4)], owner,
                 ("human", "edited"))]:
            item = dict(finding(1, *replies, resolved=True), resolvedBy=dict(zip(("login", "databaseId"), by)),
                        resolutionReason=(reason or [None])[0])
            with self.subTest(why):
                state = sweep.finding_state(item, self.decides)
                self.assertEqual((state.state, state.reason), expected)
                self.assertEqual(sweep.review_thread_counts([item], self.decides)[0], int(expected != done))
                self.assertEqual(self.precheck([item]), expected == pending)
        # Triage resolves with the account that also posts the spec review's findings.
        own = finding(1, asked, resolved=True)
        own["comments"][0]["author"] = dict(BOT, databaseId=41898282)
        own["resolvedBy"] = {"login": "github-actions[bot]", "databaseId": 41898282}
        self.assertEqual(sweep.finding_state(own, self.decides).reason, "escalated")
        # A person who resolves their own finding settles it, whatever the reason.
        person = {"login": "stranger", "databaseId": 2}
        own["comments"][0]["author"] = {"__typename": "User", **person}
        self.assertEqual(sweep.finding_state(dict(own, resolvedBy=person, resolutionReason="WONT_FIX"), self.decides).state,
                         "handled")

    def test_a_rejection_settles_a_thread_that_triage_resolved(self):
        """#385: triage applied the finding and resolved its thread, then a person rejected it."""
        fixed = outcome(2, f"{FIX}\n{choices.none_line(1)}", 2)
        reject = decide(3, "triage: reject -- belongs in the template", 3)
        for why, replies, expected, *root in [
                ("rejected", [fixed, reject], ("handled", "", None)),
                ("the thread is open", [fixed, reject], ("follow", "", 3), {"resolved": False}),
                ("then apply", [fixed, reject, decide(4, "triage: apply", 4)], ("follow", "", 4)),
                ("then instructions", [fixed, reject, decide(4, "triage: rename it", 4)], ("follow", "", 4)),
                ("then apply without write access",
                 [fixed, reject, decide(4, "triage: apply", 4, login="stranger")], ("handled", "", None)),
                ("rejected without write access",
                 [escalate(2, 2), decide(3, "triage: reject -- no", 3, login="stranger")], ("human", "escalated", None)),
                ("triage's fix came later", [decide(2, "triage: reject -- no", 2),
                                             outcome(3, f"{FIX}\n{choices.none_line(1)}", 3)], ("follow", "", 2)),
                ("the finding was edited later", [fixed, reject], ("human", "stale", None), {"edited": 5}),
                ("the escalation was edited later",
                 [note(2, escalate(2, 2)["body"], 2, edited=5), reject], ("human", "stale", None))]:
            item = dict(finding(1, *replies, **{"resolved": True, **dict(*root)}),
                        resolvedBy={"login": "github-actions[bot]", "databaseId": 41898282})
            state, reason, decision = expected
            with self.subTest(why):
                self.assertEqual(self.observed([item]), {("E1", state, reason, decision and self.r(decision))})

    def test_fixed_settles_only_a_resolved_thread_and_is_checked_like_an_apply_elsewhere(self):
        """#401: the finding was right and is fixed. In an open thread that's a claim, so triage verifies it."""
        asked, fixed = escalate(2, 2), decide(3, "triage: fixed in `abc1234`", 3)
        checked = outcome(4, f"{FIX}\n{linked(1, 3)}", 4)
        for why, replies, resolved, expected in [
                ("resolved by triage", [outcome(2, f"{FIX}\n{choices.none_line(1)}", 2), fixed], True, ("handled", None)),
                ("open", [asked, fixed], False, ("follow", "apply")),
                ("open, nobody answered yet", [fixed], False, ("follow", "apply")),
                ("open, and triage found no fix", [asked, fixed, outcome(4, "Not applied: no." + "\n" + linked(1, 3), 4)],
                 False, ("follow", "apply")),
                ("open, and triage verified the fix", [asked, fixed, checked], False, ("handled", None)),
                ("triage didn't know the reply", [fixed, outcome(4, f"{FIX}\n{choices.none_line(1)}", 4)], True,
                 ("follow", "apply"))]:
            item = dict(finding(1, *replies, resolved=resolved),
                        resolvedBy={"login": "github-actions[bot]", "databaseId": 41898282} if resolved else None)
            with self.subTest(why):
                state = sweep.finding_state(item, self.decides)
                self.assertEqual((state.state, state.decision and state.decision.action), expected)
                self.assertEqual(self.precheck([item]), expected[0] == "follow")
                self.check_readers([item])

    def test_a_superseded_decisions_access_is_never_looked_up(self):
        def decides(login):
            self.assertEqual(login, "owner")
            return True

        item = finding(1, escalate(2, 2), decide(3, "triage: apply", 3, login="former"), decide(4, "triage: apply", 4))
        self.assertEqual(sweep.finding_state(item, decides).decision.url, self.r(4))

    def test_inline_decision_permalink_must_name_its_own_comment_on_this_pr(self):
        decision = decide(3, "triage: apply", 3)
        self.assertEqual(sweep.finding_state(finding(1, decision), self.decides).decision.url, self.r(3))
        for url in (self.r(4), self.r(3) + "x", self.r(3).replace("/pull/14", "/pull/15")):
            with self.subTest(url=url), self.assertRaisesRegex(sweep.HistoryIncomplete, "invalid review comment"):
                sweep.finding_state(finding(1, dict(decision, url=url)), self.decides)

    def test_receipt_requires_complete_edit_and_minimization_metadata(self):
        receipt = outcome(4, f"{FIX}\n{linked(1, 3)}", 4)
        decision = decide(3, "triage: apply", 3)
        invalid = (("lastEditedAt", False), ("isMinimized", None), ("lastEditedAt", "not a timestamp"))
        for key, value in invalid:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(sweep.HistoryIncomplete, "reply metadata"):
                sweep.finding_state(finding(1, decision, dict(receipt, **{key: value})), self.decides)
        for key in ("lastEditedAt", "isMinimized"):
            with self.subTest(missing=key), self.assertRaisesRegex(sweep.HistoryIncomplete, "reply metadata"):
                sweep.finding_state(finding(1, decision, {k: v for k, v in receipt.items() if k != key}), self.decides)
        for changes in ({}, {"lastEditedAt": at(5)}, {"isMinimized": True}):
            with self.subTest(changes=changes):
                state = sweep.finding_state(finding(1, decision, dict(receipt, **changes)), self.decides)
                self.assertEqual(state.state, "follow" if changes else "handled")

    def precheck(self, threads):
        pr = {"state": "open", "draft": False, "head": {"sha": HEAD, "repo": {"full_name": REPO}}}
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "pull_request"}, clear=True), \
                patch.object(sweep, "gh_text", return_value=json.dumps(pr)), \
                patch.object(sweep, "verified_review_history", return_value=([], threads)):
            return sweep.triage_precheck(REPO, 14, self.decides)[0]

    def publishable_review(self, thread):
        """Whether publication accepts a review of an undecided thread the snapshot offered."""
        guard = {"thread": thread["id"], "root": thread["comments"][0]["databaseId"], "resolved": thread["isResolved"],
                 "head": HEAD, "branch": "feat", "revision": sweep.root_revision(thread["comments"][0]),
                 "action": "review"}
        pr = dict(PR, labels=[{"name": sweep.LOCK_LABEL}], head={"sha": HEAD, "ref": "feat", "repo": {"full_name": REPO}})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "agent.json")
            out.write_text(json.dumps({"items": []}), encoding="utf-8")
            env = {"INLINE_GUARDS": json.dumps([guard]), "GH_AW_AGENT_OUTPUT": str(out)}
            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                    patch.object(sweep, "fetch_pr", return_value=pr), \
                    patch.object(sweep, "verified_review_history", return_value=([], [thread])), \
                    patch.object(choices, "check_inline_outputs") as check, redirect_stdout(StringIO()):
                sweep.validate_live_decisions(REPO, 14, self.decides)
        return check.call_args.args[0] == [guard]

    def test_an_invalidated_reply_never_handles_an_undecided_open_finding(self):
        """E5035500451/E5036920255: an open finding with no decision or escalation whose only triage reply was
        edited or minimized still needs triage (follow(None)) in every reader, the pre-check and publication."""
        def hidden(number, body):
            reply = outcome(number, body, 4)
            reply["isMinimized"] = True
            return reply

        invalid = [finding(1, outcome(4, FIX, 4, edited=5)), finding(11, hidden(14, FIX)),
                   finding(21, outcome(24, f"{FIX}\n{choices.none_line(21)}", 4, edited=5)),
                   finding(31, hidden(34, f"Not applied: not needed.\n{choices.none_line(31)}"))]
        self.assertEqual(self.observed(invalid), {(f"E{k}", "follow", "", None) for k in (1, 11, 21, 31)})
        for item in invalid:
            with self.subTest(item["id"]):
                self.assertTrue(self.precheck([item]))
                self.assertTrue(self.publishable_review(item))
        # Controls: a trusted reply handles the finding; a resolved thread with only invalid output is not pending.
        trusted = finding(41, outcome(44, f"{FIX}\n{choices.none_line(41)}", 4))
        resolved = finding(51, outcome(54, FIX, 4, edited=5), resolved=True)
        self.assertEqual(self.observed([trusted]), {("E41", "handled", "", None)})
        self.assertEqual(sweep.finding_state(resolved, self.decides).state, "handled")
        self.assertFalse(self.precheck([trusted]))
        self.assertFalse(self.publishable_review(trusted))

    def test_a_posted_outcome_on_an_open_thread_asks_for_manual_closure(self):
        """E5036993994: a still-open thread whose verified outcome is posted keeps blocking and is listed once for
        a maintainer to resolve. Triage doesn't repeat the reply and nothing closes it automatically."""
        receipt = f"{FIX}\n{linked(1, 3)}"
        open_done = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4))
        undecided_done = finding(11, outcome(14, f"{FIX}\n{choices.none_line(11)}", 4))
        closed = dict(open_done, id="PRRT_21", isResolved=True)
        self.assertEqual(sweep.review_thread_counts([open_done, undecided_done, closed], self.decides), (2, []))
        self.assertFalse(self.precheck([open_done, undecided_done]))
        closure = (f"- [E{{0}}]({{1}}) · outcome posted ([reply]({{2}})): resolve the thread; triage won't "
                   "repeat the reply.")
        self.assertEqual(sweep.finding_actions([open_done, undecided_done, closed], self.decides),
                         [closure.format(1, self.r(1), self.r(4)), closure.format(11, self.r(11), self.r(14))])

    def test_an_incomplete_read_stops(self):
        no_author = decide(3, "triage: apply", 3)
        no_author["author"] = None
        anonymous = outcome(4, FIX, 4)
        anonymous["author"] = {}
        no_url = finding(1)
        del no_url["comments"][0]["url"]
        for name, item in {"decision author": finding(1, escalate(2, 2), no_author),
                           "triage author": finding(1, anonymous), "root URL": no_url,
                           "no comments": dict(finding(1), comments=[]),
                           "resolution": dict(finding(1), isResolved=None)}.items():
            with self.subTest(name), self.assertRaises(sweep.HistoryIncomplete):
                sweep.finding_state(item, self.decides)

    def test_the_gates_summary_lists_each_blocking_finding_once(self):
        unlinked = [escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, FIX, 4)]
        threads = [finding(1, *unlinked), finding(11, escalate(12, 2)), finding(21), finding(31, *unlinked, resolved=True)]
        ask = "reply `triage: <decision>` in the thread."
        with tempfile.TemporaryDirectory() as tmp:
            summary, output = Path(tmp, "summary.md"), Path(tmp, "output")
            env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_STEP_SUMMARY": str(summary),
                   "GITHUB_OUTPUT": str(output)}
            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--count-review-threads"]), \
                    patch.object(sweep, "decision_checker", return_value=self.decides), \
                    patch.object(sweep, "verified_review_history", return_value=([], threads)), \
                    redirect_stdout(StringIO()) as out:
                self.assertEqual(sweep.main(), 0)
            self.assertEqual(summary.read_text(encoding="utf-8"),
                             "### Review findings that need a person\n\n"
                             f"- [E1]({self.r(1)}) · needs a human (legacy): {ask}\n"
                             f"- [E11]({self.r(11)}) · needs a human (escalated): {ask}\n"
                             f"- [E31]({self.r(31)}) · needs a human (legacy), already resolved on GitHub: {ask}\n")
            self.assertIn("escalated_ids=PRRT_1,PRRT_11,PRRT_31\n", output.read_text(encoding="utf-8"))
            self.assertNotIn("discussion_r", out.getvalue())
