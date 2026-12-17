"""Exercise the sweep and the trusted grouped-decision checks without posting to GitHub."""

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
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
    return {"databaseId": number, "body": body, "author": author, "createdAt": at(second),
            "lastEditedAt": None, "isMinimized": False}


def thread(number):
    return {"id": f"PRRT_{number}", "isResolved": False, "isOutdated": False, "path": "example.py",
            "comments": [reply(number, "Review", 1, {"__typename": "User", "login": "reviewer"}),
                         reply(number + 100, "🙋 **Escalated:** Choose.\n**Recommended:** apply\nEvidence: line 4" + FOOTER)]}


def comment(body, number=301, second=3, login="github-actions[bot]", kind="Bot"):
    return {"event": "commented", "id": number, "body": body, "user": {"login": login, "type": kind},
            "created_at": at(second), "updated_at": at(second), "node_id": f"IC_{number}"}


def blocked(root=11, decision="discussion_r77", branch="feature", sha=HEAD):
    return ("🙋 **Escalated:** CI-only dependency missing.\n\n"
            f"Handoff E{root}: [decision](https://github.com/octo/repo/pull/14#{decision}) on `{branch}` at `{sha}`\n\n"
            "**Recommended:** Land the proposed change on this branch.\n\n"
            "**Evidence:** Run the project checks on the new head.\n\n"
            "Maintainer: reply `triage: apply` here after it lands.")


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.threads = [thread(11), thread(22), thread(33)]
        self.writer = lambda name: name in ("owner", "writer")
        env = patch.dict(os.environ, {"GITHUB_SERVER_URL": "https://github.com"})
        env.start()
        self.addCleanup(env.stop)

    def view(self, timeline=(), pr=PR):
        return sweep.decision_view(REPO, pr, self.threads, self.writer, list(timeline))

    def test_one_mobile_index_stable_ids_and_no_repeat_write(self):
        view = self.view()
        created = view.render()
        self.assertIn("3 outstanding", created)
        self.assertIn("triage: apply E11 @", created)
        self.assertIn("Recommended: apply", created)
        self.assertIn("Evidence: line 4", created)
        self.assertIn("https://github.com/octo/repo/pull/14#discussion_r11", created)
        self.assertNotIn("Review triage: round", created)
        self.assertNotIn("|", created)
        with patch.object(sweep, "run_gh") as write:
            sweep.refresh_index(view, False)
            self.assertIn("repos/octo/repo/issues/14/comments", write.call_args.args[0])
            index = comment(created)
            self.threads.reverse()
            sweep.refresh_index(self.view([index]), False)
            write.assert_called_once()
            self.threads.pop()
            reduced = self.view([index])
            self.assertIn("[E22]", reduced.render())
            self.assertNotIn("[E11]", reduced.render())
            self.assertNotEqual(view.code, reduced.code)
            sweep.refresh_index(reduced, False)
            self.assertIn("repos/octo/repo/issues/comments/301", write.call_args.args[0])
            self.threads.clear()
            empty = self.view([index]).render()
            self.assertIn("0 outstanding", empty)
            self.assertNotIn("triage: apply", empty)

    def test_sweep_uses_later_thread_and_reply_pages_for_one_index(self):
        def page(nodes, more=False):
            return {"nodes": nodes, "pageInfo": {"hasNextPage": more, "endCursor": "cursor"}}

        def threads_page(nodes, more=False):
            return json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": page(nodes, more)}}}})

        a, b, _ = self.threads
        pages = [threads_page([dict(a, comments=page(a["comments"]))], True),
                 threads_page([dict(b, comments=page(b["comments"][:1], True))]),
                 json.dumps({"data": {"node": {"comments": page(b["comments"][1:])}}})]
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "PR": "14", "DRY_RUN": "true"}, clear=True), \
                patch.object(sys, "argv", ["sweep"]), patch.object(sweep, "select_prs", return_value=[PR]), \
                patch.object(sweep, "fetch_timeline", return_value=[]), patch.object(sweep, "refresh_gates"), \
                patch.object(sweep, "gh_text", side_effect=pages), patch.object(sweep, "run_gh") as run:
            self.assertEqual(sweep.main(), 0)
            run.assert_called_once()
            args, dry = run.call_args.args
            self.assertTrue(dry)
            self.assertIn("[E11]", args[-1])
            self.assertIn("[E22]", args[-1])

    def test_resolved_undecided_remains_and_pending_inline_is_not_selectable(self):
        self.threads[0]["isResolved"] = True
        self.threads[1]["comments"].append(reply(99, "triage: apply", 4, {"__typename": "User", "login": "owner"}))
        self.threads[2]["comments"][1]["body"] += "\n<!-- gh-aw-agentic-workflow: workflow_id: other -->"
        view = self.view()
        self.assertEqual(view.selectable, {"E11"})
        self.assertLess(view.render().index("[E11]"), view.render().index("[E22]"))
        self.assertIn("Next: triage", view.render())
        self.assertNotIn("[E33]", view.render())

    def test_copies_and_untrusted_markdown_never_control_the_index(self):
        self.threads[0]["comments"][1]["body"] = (
            "🙋 **Escalated:** X\n**Recommended:** @copilot [run](https://bad) <!-- hide -->" + FOOTER)
        original = self.view().render()
        self.assertNotIn("@copilot", original)
        self.assertNotIn("https://bad", original)
        self.assertNotIn("<!-- hide", original)
        for copy in [comment(original, login="writer", kind="User"), comment(original, login="another[bot]")]:
            self.assertIsNone(self.view([copy]).index)
        with self.assertRaisesRegex(ValueError, "multiple"):
            self.view([comment(original), comment(original, 302)])

    def test_incomplete_or_oversized_view_has_no_command(self):
        self.threads = [thread(i) for i in range(1, 450)]
        self.assertNotIn("triage: apply", self.view().render())
        self.assertIn("inline", self.view().render())
        self.threads = [thread(1)]
        self.threads[0]["comments"][0]["databaseId"] = None
        self.assertNotIn("triage: apply", self.view().render())

    def published(self):
        view = self.view()
        return comment(view.render()), comment(f"triage: apply E11 E22 @{view.code}", 401, 4, "owner", "User")

    def choose(self, *timeline, pr=PR):
        return self.view(timeline, pr).choose(list(timeline), self.writer)

    def test_newest_complete_response_wins_without_combining_or_revival(self):
        index, first = self.published()
        second = comment(f"triage: reject E33 @{self.view([index]).code} -- documented exception",
                         402, 5, "writer", "User")
        chosen = self.choose(second, first, index)
        self.assertEqual((chosen.action, chosen.ids, chosen.reason, chosen.login, chosen.id),
                         ("reject", ("E33",), "documented exception", "writer", 402))
        self.assertIsNone(self.choose(index, first, dict(second, created_at=at(4), updated_at=at(4))))
        self.assertIsNone(self.choose(index, first, dict(second, updated_at=at(6))))
        self.assertEqual(self.choose(index, first, dict(second, user={"login": "stranger", "type": "User"})).id, 401)
        self.assertEqual(self.choose(index, dict(first, body=first["body"].replace("apply", "resolve"))).action,
                         "resolve")

    def test_unknown_newer_writer_never_revives_older_apply(self):
        index, older = self.published()
        newer = comment(older["body"].replace("apply", "resolve"), 402, 5, "writer", "User")
        events = [index, older, newer]
        for result in (subprocess.CalledProcessError(1, ["gh"], stderr="HTTP 503"), "{}", "null",
                       '{"permission":"unknown"}', '{"role_name":"write","permission":"read"}', "not json"):
            view = self.view(events)
            with self.subTest(result=result), patch.object(sweep, "run_gh") as run, \
                    patch.object(sweep, "original_response", return_value=True), \
                    patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), \
                    patch.object(sweep, "gh_text", side_effect=['{"permission":"write"}', result]):
                writer = sweep.permission_checker(REPO)
                self.assertTrue(writer("owner"))
                with self.assertRaisesRegex(RuntimeError, "permission.*writer"):
                    sweep.grouped_decision(view, events, writer, False)
                self.assertIsNone(view.claim)
                run.assert_not_called()

    def test_competing_writer_lookup_is_repeated_before_preparation_and_publication(self):
        events = self.claimed()
        source = events[1]
        events.append(comment(source["body"].replace("apply", "resolve"), 402, 7, "writer", "User"))
        for snapshot in ({}, None):
            with self.subTest(preparation=snapshot is not None), patch.object(sweep, "original_response", return_value=True), \
                    patch.object(sweep, "gh_text", side_effect=['{"permission":"write"}',
                                 subprocess.CalledProcessError(1, ["gh"], stderr="HTTP 503")]):
                writer = sweep.permission_checker(REPO)
                self.assertTrue(writer("owner"))
                with self.assertRaisesRegex(RuntimeError, "permission.*writer"):
                    sweep.validate_group(self.view(events), events, writer, 401, snapshot)
                self.assertFalse(snapshot)

    def test_confirmed_ineligibility_does_not_supersede_an_authorized_response(self):
        index, older = self.published()
        newer = comment(older["body"].replace("apply", "resolve"), 402, 5, "writer", "User")
        events = [index, older, newer]
        for denied in ({"permission": "none"}, {"role_name": "triage"}, {"role_name": "custom", "permission": "read"}):
            def check(args):
                return json.dumps(denied if "/writer/" in args[-1] else {"role_name": "maintain"})

            with self.subTest(denied=denied), patch.object(sweep, "gh_text", side_effect=check):
                selected = self.view(events).choose(events, sweep.permission_checker(REPO))
                self.assertEqual((selected.id, selected.action), (401, "apply"))
        with patch.object(sweep, "gh_text", return_value='{"permission":"write"}') as lookup:
            selected = self.view(events).choose(events, sweep.permission_checker(REPO))
            self.assertEqual((selected.id, selected.action), (402, "resolve"))
            lookup.assert_called_once_with(["api", "repos/octo/repo/collaborators/writer/permission"])

    def test_blocklisted_competitor_is_skipped_without_a_permission_request(self):
        index, older = self.published()
        newer = comment(older["body"].replace("apply", "resolve"), 402, 5, "writer", "User")
        env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "BLOCKED_USERS": "WRITER", "DRY_RUN": "true"}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep"]), \
                patch.object(sweep, "select_prs", return_value=[PR]), \
                patch.object(sweep, "fetch_timeline", return_value=[index, older, newer]), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), patch.object(sweep, "refresh_gates"), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(sweep, "original_response", return_value=True), \
                patch.object(sweep, "gh_text", side_effect=['{"permission":"write"}', "main"]) as lookup, \
                patch.object(sweep, "run_gh") as run:
            self.assertEqual(sweep.main(), 0)
            self.assertEqual(lookup.call_args_list[0].args[0][-1], "repos/octo/repo/collaborators/owner/permission")
            self.assertIn("decision_id=401", run.call_args.args[0])

    def test_rejects_blanket_unknown_or_ambiguous_commands_as_a_unit(self):
        index, source = self.published()
        code = self.view([index]).code
        for command in ["apply all", "apply E11 E999", "apply E11 E11", "apply E11-E22", "apply E11 -- no",
                        "apply E11\ntriage: apply E22", "resolve E11 reject E22", "reject E11", "explain E11"]:
            with self.subTest(command=command):
                self.assertIsNone(self.choose(index, dict(source, body=f"triage: {command} @{code}")))
        for body in ["> " + source["body"], "`" + source["body"] + "`", "triage: apply E11",
                     f"triage: reject E11 @{code} --  ", source["body"] + "\nOK", "triage: apply E11 @deadbeef1234"]:
            self.assertIsNone(self.choose(index, dict(source, body=body)))

    def test_stale_head_unselected_edit_and_untrusted_sources_are_rejected(self):
        index, source = self.published()
        self.assertEqual(self.choose(index, source).ids, ("E11", "E22"))
        for override in [{"updated_at": at(6)}, {"user": {"login": "owner", "type": "Bot"}},
                         {"user": {"login": "blocked", "type": "User"}}, {"minimized": True},
                         {"created_at": at(3), "updated_at": at(3)}, {"performed_via_github_app": {"slug": "x"}}]:
            self.assertIsNone(self.choose(index, dict(source, **override)))
        self.assertIsNone(self.choose(dict(index, body=index["body"] + "\nforged"), source))
        self.assertIsNone(self.choose(index, source, pr=dict(PR, head=dict(PR["head"], sha="b" * 40))))
        self.threads[-1]["comments"][0]["lastEditedAt"] = at(5)
        self.assertIsNone(self.choose(index, source))
        self.threads[-1]["comments"][0]["lastEditedAt"] = None
        self.threads[0]["comments"].append(reply(1111, "triage: explain why", 6,
                                                 {"__typename": "User", "login": "writer"}))
        self.assertIsNone(self.choose(index, source))

    def test_claim_is_persisted_before_dispatch_and_never_redispatched(self):
        index, source = self.published()
        events = [index, source]
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "PR": "14"}, clear=True), \
                patch.object(sys, "argv", ["sweep"]), patch.object(sweep, "select_prs", return_value=[PR]), \
                patch.object(sweep, "fetch_timeline", return_value=events), patch.object(sweep, "refresh_gates"), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(sweep, "fetch_dispatched_triage_runs", return_value=[
                    {"id": 22, "display_title": "SDD review triage: PR #14", "created_at": at(1),
                     "status": "completed", "conclusion": "success"}]), \
                patch.object(sweep, "wait_until_dispatched", return_value=True), \
                patch.object(sweep, "original_response", return_value=True), \
                patch.object(sweep, "gh_text", return_value="main"), patch.object(sweep, "run_gh") as run, \
                patch.object(sweep, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 15, 1, 1, tzinfo=timezone.utc)
            self.assertEqual(sweep.main(), 0)
            write, dispatch = run.call_args_list
            self.assertIn("PATCH", write.args[0])
            self.assertIn("decision_id=401", dispatch.args[0])
            self.assertNotIn("triage: apply", str(dispatch.args[0]))
            index.update(body=write.args[0][-1].removeprefix("body="), updated_at=at(5))
            self.assertNotIn("triage: apply", index["body"])
            self.assertLess(index["body"].index("[E33]"), index["body"].index("[E11]"))
            run.reset_mock()
            self.assertEqual(sweep.main(), 0)
            run.assert_not_called()
            events.append({"event": "labeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(6)})
            self.assertEqual(sweep.main(), 0)
            run.assert_not_called()
            events.append({"event": "unlabeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(7)})
            self.assertEqual(sweep.main(), 0)
            run.assert_called_once()
            fresh = run.call_args.args[0][-1].removeprefix("body=")
            self.assertNotIn(source["body"].split("@")[-1], fresh)
            self.assertIsNone(self.choose(comment(fresh, second=8), dict(source, id=999, created_at=at(9),
                                                                       updated_at=at(9))))

    def test_queued_direct_sweep_never_claims_a_group_on_a_replaced_head(self):
        events = list(self.published())
        moved = dict(PR, head=dict(PR["head"], sha="b" * 40))
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "PR": "14"}, clear=True), \
                patch.object(sys, "argv", ["sweep", "--sweep-one"]), \
                patch.object(sweep, "select_prs", side_effect=[[PR], [moved]]), \
                patch.object(sweep, "fetch_timeline", return_value=events), patch.object(sweep, "refresh_gates"), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(sweep, "fetch_dispatched_triage_runs", return_value=[]), \
                patch.object(sweep, "original_response", return_value=True), \
                patch.object(sweep, "gh_text", return_value="main"), patch.object(sweep, "run_gh") as run:
            self.assertEqual(sweep.main(), 0)
            run.assert_not_called()

    def test_claim_is_invalidated_by_partial_publication_and_cannot_fall_back(self):
        index, source = self.published()
        earlier = comment(source["body"].replace("apply", "resolve"), 402, 4, "writer", "User")
        source.update(created_at=at(5), updated_at=at(5))
        events = [index, earlier, source]
        view = self.view(events)
        with patch.object(sweep, "original_response", return_value=True), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), patch.object(sweep, "run_gh"):
            sweep.grouped_decision(view, events, self.writer, False)
        index.update(body=view.render(), updated_at=at(6))
        self.assertIsNone(self.choose(index, earlier))
        self.threads[0]["comments"].append(reply(199, "Applied" + FOOTER, 7))
        self.assertIsNone(self.choose(*events))
        with patch.object(sweep, "run_gh") as write, patch.object(sweep, "fetch_recent_triage_runs", return_value=[]):
            self.assertIsNone(sweep.grouped_decision(self.view(events), events, self.writer, False))
            self.assertNotIn(view.code, write.call_args.args[0][-1])

    def claimed(self, action="apply"):
        self.threads[1]["isResolved"] = True
        index, source = self.published()
        source["body"] = source["body"].replace("apply", action)
        if action == "reject":
            source["body"] += " -- documented exception"
        events = [index, source]
        view = self.view(events)
        with patch.object(sweep, "original_response", return_value=True), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), patch.object(sweep, "run_gh"):
            sweep.grouped_decision(view, events, self.writer, False)
        index.update(body=view.render(), updated_at=at(5))
        events.append({"event": "labeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(6)})
        return events

    def test_active_run_prevents_retirement_even_after_a_changed_selection(self):
        events = self.claimed()
        events.append(dict(events[-1], event="unlabeled", created_at=at(7)))
        self.threads[0]["isOutdated"] = True
        view = self.view(events)
        run = {"display_title": "SDD review triage: PR #14", "status": "in_progress"}
        with patch.object(sweep, "run_gh") as write, patch.object(sweep, "fetch_recent_triage_runs", return_value=[run]):
            self.assertIsNone(sweep.grouped_decision(view, events, self.writer, False))
            self.assertEqual(view.claim, 401)
            write.assert_not_called()
            run["status"] = "completed"
            self.assertIsNone(sweep.grouped_decision(view, events, self.writer, False))
            self.assertIsNone(view.claim)
            write.assert_called_once()

    def test_duplicate_indexes_do_not_block_inline_sweep(self):
        index, _ = self.published()
        events = [index, dict(index, id=311)]
        self.threads[0]["comments"].append(reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"}))
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "PR": "14", "DRY_RUN": "true"}, clear=True), \
                patch.object(sys, "argv", ["sweep"]), patch.object(sweep, "select_prs", return_value=[PR]), \
                patch.object(sweep, "fetch_timeline", return_value=events), patch.object(sweep, "refresh_gates"), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(sweep, "fetch_recent_triage_runs", return_value=[]), \
                patch.object(sweep, "fetch_triage_runs", return_value=[]), \
                patch.object(sweep, "gh_text", return_value="main"), patch.object(sweep, "run_gh") as run:
            self.assertEqual(sweep.main(), 0)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0], sweep.dispatch_command(REPO, "main", 14, HEAD, "owner"))

    def test_pre_and_post_validation_bind_actual_user_and_unchanged_threads(self):
        events = self.claimed()
        snapshot = {"evidence": {"head": HEAD}, "unresolved_threads": [], "resolved_threads": []}
        for t in self.threads:
            snapshot["resolved_threads" if t["isResolved"] else "unresolved_threads"].append({
                "thread_id": t["id"], "reply_to_comment_id": t["comments"][0]["databaseId"],
                "comments": [{"comment_id": c["databaseId"], "body": c["body"], "readable": True}
                             for c in t["comments"]], "needs_action": False})
        with patch.object(sweep, "original_response", return_value=True):
            sweep.validate_group(self.view(events), events, self.writer, 401, snapshot)
            a, untouched = snapshot["unresolved_threads"]
            b = snapshot["resolved_threads"][0]
            self.assertTrue(a["needs_action"] and b["needs_action"])
            self.assertFalse(untouched["needs_action"])
            self.assertEqual(a["grouped"]["author"], "owner")
            self.assertTrue(b["grouped"]["url"].endswith("#issuecomment-401"))
            self.assertEqual(len(a["comments"]), 2, "no synthetic inline reply")
            self.assertEqual(a["decision"], "apply")
            sweep.validate_group(self.view(events), events, self.writer, 401)
            for writer, locator in [(lambda _: False, 401), (self.writer, 402)]:
                with self.assertRaises(ValueError):
                    sweep.validate_group(self.view(events), events, writer, locator)
            with self.assertRaises(ValueError):
                sweep.validate_group(self.view(events), events, self.writer, 401, dict(snapshot, resolved_threads=[]))
            self.threads[-1]["isOutdated"] = True
            with self.assertRaises(ValueError):
                sweep.validate_group(self.view(events), events, self.writer, 401)
            self.threads[-1]["isOutdated"] = False
            events.append(dict(events[1], id=403, created_at=at(7), updated_at=at(7)))
            with self.assertRaises(ValueError):
                sweep.validate_group(self.view(events), events, self.writer, 401)

    def test_later_lock_and_same_second_edit_do_not_authorize_replay(self):
        events = self.claimed()
        source = events[1]
        node = {"databaseId": source["id"], "createdAt": at(4), "lastEditedAt": at(4), "isMinimized": False,
                "author": {"__typename": "User", "login": "owner"}, "body": source["body"]}
        with patch.object(sweep, "gh_text", return_value=json.dumps({"data": {"node": node}})):
            with self.assertRaises(ValueError):
                sweep.validate_group(self.view(events), events, self.writer, 401)
        events.append(dict(events[-1], created_at=at(7)))
        with patch.object(sweep, "original_response", return_value=True), self.assertRaises(ValueError):
            sweep.validate_group(self.view(events), events, self.writer, 401)

    def reviewed_outputs(self, action="apply"):
        items = []
        for key in ("E11", "E22"):
            audit = f"Decision {key}: {action} by `owner` ([source](https://github.com/octo/repo/pull/14#issuecomment-401))"
            status = "Not applied: documented exception." if action == "reject" else "Applied in `fix(example): handle null`."
            items.append({"type": "reply_to_pull_request_review_comment", "comment_id": int(key[1:]),
                          "body": f"{status}\n\n{audit}\n\nEvidence: passed at `{HEAD[:12]}`: regression case.",
                          "output_id": f"reply-{key}"})
        items.append({"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11",
                      "depends-on": "reply-E11"})
        return items

    def test_draft_requires_an_audit_on_every_original_thread_before_resolution(self):
        events = self.claimed()
        view = self.view(events)
        selected = view.choose(events, self.writer)
        items = self.reviewed_outputs()
        choices.check_outputs(view, selected, items)
        for invalid in [items[1:], items + [items[0]], items + [dict(items[-1], thread_id="PRRT_22")],
                        items + [dict(items[-1], thread_id="PRRT_33")], items[:2] + [dict(items[2], **{"depends-on": "other"})],
                        [dict(items[0], body=items[0]["body"].replace("401", "402")), *items[1:]],
                        [dict(items[0], body=items[0]["body"].replace(HEAD[:12], "b" * 12)), *items[1:]],
                        [dict(items[0], body=items[0]["body"].replace("passed at", "unavailable at")), *items[1:]],
                        [dict(items[0], body=items[0]["body"].split("Evidence:")[0]), *items[1:]]]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                choices.check_outputs(view, selected, invalid)
        handoff = dict(items[0], body=blocked(decision="issuecomment-401") + "\n\n" + items[0]["body"].splitlines()[2])
        choices.check_outputs(view, selected, [handoff, items[1]])
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [handoff, *items[1:]])
        for old, new in [("feature", "wrong"), (HEAD, "b" * 40), ("E11:", "E33:"),
                         ("issuecomment-401", "discussion_r401"), ("triage: apply", "looks fine"),
                         ("**Evidence:**", "missing"), ("**Recommended:**", "missing")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                choices.check_outputs(view, selected, [dict(handoff, body=handoff["body"].replace(old, new, 1)), items[1]])
        push = {"type": "push_to_pull_request_branch", "output_id": "push"}
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [push, *items])
        for item in items[:2]:
            item["depends-on"] = "push"
        # Starting-head success never covers a patch pushed this round.
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [push, *items])
        for item in items[:2]:
            item["body"] = item["body"].replace(f"at `{HEAD[:12]}`", "on matching patch")
        choices.check_outputs(view, selected, [push, *items])
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, items)

    def test_only_authenticated_completed_associations_clear_resolved_escalations(self):
        events = self.claimed()
        self.threads[0]["isResolved"] = True
        items = self.reviewed_outputs()
        a, b, _ = self.threads
        a["comments"].append(reply(201, items[0]["body"] + FOOTER, 8))
        b["comments"].append(reply(202, items[1]["body"].replace("Applied in", "🙋 **Escalated:**") + FOOTER, 8))

        def counts():
            threads = sweep.with_group_history(REPO, 14, self.threads, events, self.writer)
            return sweep.review_thread_counts(threads, self.writer, sweep.lock_times(events))

        with patch.object(sweep, "original_response", return_value=True):
            self.assertEqual(counts(), (2, ["PRRT_22", "PRRT_33"]))
            a["isResolved"] = False
            partial = sweep.with_group_history(REPO, 14, self.threads, events, self.writer)
            waiting = sweep.decision_view(REPO, PR, partial, self.writer, events)
            self.assertIn("resolution pending", waiting.render())
            self.assertNotIn("E11", waiting.selectable)
            a["isResolved"] = True
            for override in [{"author": {"login": "owner", "__typename": "User"}},
                             {"body": items[1]["body"] + FOOTER}, {"body": items[0]["body"]},
                             {"body": items[0]["body"] + FOOTER + "\n<!-- gh-aw-agentic-workflow: workflow_id: other -->"},
                             {"lastEditedAt": at(10)}, {"isMinimized": True}]:
                original = a["comments"][-1]
                a["comments"][-1] = dict(original, **override)
                self.assertEqual(counts()[0], 3)
                a["comments"][-1] = original
            self.assertEqual(counts()[0], 2)
            a["comments"].append(reply(203, "triage: apply", 9, {"__typename": "User", "login": "owner"}))
            self.assertEqual(counts()[0], 3)
            a["comments"].pop()
            a["comments"].append(reply(204, "🙋 **Escalated:** new issue" + FOOTER, 10))
            self.assertEqual(counts()[0], 3)
            a["comments"].pop()
        with patch.object(sweep, "original_response", return_value=False):
            self.assertEqual(counts()[0], 3)

    def test_live_publication_requires_fresh_permission_and_output_associations(self):
        events = self.claimed()
        locked = dict(PR, state="open", draft=False, labels=[{"name": sweep.LOCK_LABEL}])
        items = self.reviewed_outputs()
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_RUN_ATTEMPT": "1",
                                     "DECISION_ID": "401", "BLOCKED_USERS": "", "GH_AW_AGENT_OUTPUT": "detected.json"}, clear=True), \
                patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                patch.object(sweep, "select_prs", return_value=[locked]), \
                patch.object(sweep, "fetch_timeline", return_value=events), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(sweep, "original_response", return_value=True), \
                patch.object(Path, "read_text", side_effect=lambda **kw: json.dumps({"items": items})):
            self.assertEqual(sweep.main(), 0)
            with patch.dict(os.environ, {"BLOCKED_USERS": "OWNER"}), self.assertRaises(ValueError):
                sweep.main()
            with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}), self.assertRaises(ValueError):
                sweep.main()
            items.pop(0)
            with self.assertRaises(ValueError):
                sweep.main()

    def test_resolve_and_reject_are_not_interchangeable(self):
        events = self.claimed()
        view = self.view(events)
        selected = view.choose(events, self.writer)
        for action in ("resolve", "reject"):
            requested = selected._replace(action=action, reason="documented exception" if action == "reject" else "")
            items = self.reviewed_outputs(action)
            choices.check_outputs(view, requested, items)
            items[0]["body"] = items[0]["body"].replace("Not applied:", "Applied in").replace("Applied in `", "Not applied: `")
            with self.assertRaises(ValueError):
                choices.check_outputs(view, requested, items)

    def test_grouped_resolve_permits_no_branch_push_even_with_a_verified_reply(self):
        events = self.claimed("resolve")
        view = self.view(events)
        selected = view.choose(events, self.writer)
        items = self.reviewed_outputs("resolve")
        choices.check_outputs(view, selected, items)
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [*items, {"type": "push_to_pull_request_branch", "output_id": "p"}])

    def test_grouped_rejection_requires_dismissal_and_clears_only_audited_threads(self):
        events = self.claimed("reject")
        view = self.view(events)
        selected = view.choose(events, self.writer)
        items = self.reviewed_outputs("reject")
        choices.check_outputs(view, selected, items)
        blocked_reply = dict(items[0], body="🙋 **Escalated:** retry\n" + choices.audit_line(view.url, "E11", selected))
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [blocked_reply, items[1]])
        self.threads[0]["isResolved"] = True
        with patch.object(sweep, "original_response", return_value=True):
            for i, item in enumerate(items[:2]):
                self.threads[i]["comments"].append(reply(601 + i, item["body"] + FOOTER, 10))
                checked = sweep.with_group_history(REPO, 14, self.threads, events, self.writer)
                self.assertEqual(sweep.review_thread_counts(checked, self.writer, sweep.lock_times(events)),
                                 (2 - i, ["PRRT_22", "PRRT_33"] if not i else ["PRRT_33"]))
                current = sweep.decision_view(REPO, PR, checked, self.writer, events)
                self.assertIsNone(current.choose(events, self.writer))
                self.assertNotIn("E11", current.entries)

    def test_no_extra_targets_in_a_guarded_round(self):
        events = self.claimed()
        view = self.view(events)
        selected = view.choose(events, self.writer)
        items = self.reviewed_outputs()
        guard = {"root": 11, "thread": "PRRT_11", "action": "apply", "head": HEAD,
                 "resolved": False, "previous": ""}
        for outside in (dict(items[0], comment_id=900), dict(items[2], thread_id="PRRT_other")):
            with self.subTest(outside=outside), self.assertRaises(ValueError):
                choices.check_outputs(view, selected, [*items, outside])
            with self.subTest(outside=outside), self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], [items[0], items[2], outside])

    def test_only_independently_locked_inline_actions_may_share_a_group(self):
        events = self.claimed()
        view = self.view(events)
        selected = view.choose(events, self.writer)
        thread, escalation, _ = view.entries["E33"]
        view.entries["E33"] = (thread, escalation, "apply")
        items = self.reviewed_outputs()
        reply33 = dict(items[0], comment_id=33, output_id="other", body=f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: test.")
        close33 = dict(items[-1], thread_id="PRRT_33", **{"depends-on": "other"})
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [*items, reply33, close33])
        guard = {"root": 33, "thread": "PRRT_33", "action": "apply", "head": HEAD,
                 "resolved": False, "previous": ""}
        choices.check_outputs(view, selected, [*items, reply33, close33], [guard])
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [*items, dict(reply33, body="OK"), close33], [guard])

    def test_group_handoff_stays_linked_and_is_never_a_second_approval(self):
        events = self.claimed()
        a = self.threads[0]
        audit = self.reviewed_outputs()[0]["body"].splitlines()[2]
        a["comments"].append(reply(302, blocked(decision="issuecomment-401") + "\n\n" + audit + FOOTER, 8))
        with patch.object(sweep, "original_response", return_value=True):
            threads = sweep.with_group_history(REPO, 14, [a], events, self.writer)
        for sha in (HEAD, "b" * 40):
            for resolved in (False, True):
                threads[0]["isResolved"] = resolved
                view = sweep.decision_view(REPO, dict(PR, head=dict(PR["head"], sha=sha)), threads, self.writer, events)
                self.assertEqual(view.selectable, set())
                self.assertIn("[handoff](https://github.com/octo/repo/pull/14#discussion_r302)", view.render())
                self.assertIn("`feature`", view.render())
                self.assertIn("`aaaaaaa`", view.render())
                self.assertIn("Next: maintainer", view.render())
                self.assertEqual(sweep.review_thread_counts(threads, self.writer, sweep.lock_times(events)), (1, ["PRRT_11"]))
        with patch.object(sweep, "original_response", return_value=False):
            threads = sweep.with_group_history(REPO, 14, [a], events, self.writer)
            self.assertNotIn("[handoff]", sweep.decision_view(REPO, PR, threads, self.writer, events).render())

    def test_inline_handoff_is_keyed_to_real_thread_decision_and_revision(self):
        owner = {"__typename": "User", "login": "owner"}
        a = self.threads[0]
        a["comments"].append(dict(reply(77, "triage: apply", 4, owner),
                                  url="https://github.com/octo/repo/pull/14#discussion_r77"))
        a["comments"].append(reply(302, blocked() + FOOTER, 6))
        for _ in range(3):
            view = self.view()
            self.assertNotIn("E11", view.selectable)
            self.assertEqual(view.render().count("[handoff]"), 1)
        for override in [{"body": blocked(root=22) + FOOTER}, {"body": blocked(decision="discussion_r78") + FOOTER},
                         {"body": blocked() + FOOTER + "\n<!-- gh-aw-agentic-workflow: workflow_id: other -->"},
                         {"author": owner}, {"lastEditedAt": at(9)}]:
            old = a["comments"][-1]
            a["comments"][-1] = dict(old, **override)
            self.assertNotIn("[handoff]", self.view().render())
            a["comments"][-1] = old
        a["comments"].append(reply(78, "triage: apply", 10, owner))
        self.assertIn("Next: triage", self.view().render())
        self.assertEqual(sweep.awaited_decision(a, self.writer, [])["databaseId"], 78)

    def test_first_inline_apply_needs_proof_and_ordered_writes(self):
        guard = {"thread": "PRRT_11", "root": 11, "source": "https://github.com/octo/repo/pull/14#discussion_r77",
                 "branch": "feature", "head": HEAD, "action": "apply", "previous": "", "resolved": False}
        bare = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": "Applied in fix.",
                "output_id": "reply"}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "reply"}
        proof = dict(bare, body=f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: focused regression.")
        push = {"type": "push_to_pull_request_branch", "output_id": "push"}
        patch = dict(bare, body="Applied in fix.\nEvidence: passed on matching patch: focused regression.")
        for items in ([bare, close], [proof, dict(close, **{"depends-on": "other"})], [push, patch, close],
                      [push, dict(proof, **{"depends-on": "push"}), close]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], items)
        choices.check_inline_outputs([guard], [proof, close])
        choices.check_inline_outputs([guard], [push, dict(patch, **{"depends-on": "push"}), close])
        choices.check_inline_outputs([dict(guard, action="instructions")], [dict(bare, body="Not applied: as requested."), close])
        for body, closure in (("", close), ("Instructions carried out.", dict(close, **{"depends-on": "other"})),
                              ("Applied in unverified fix.", close)):
            with self.subTest(body=body), self.assertRaises(ValueError):
                choices.check_inline_outputs([dict(guard, action="instructions")], [dict(bare, body=body), closure])

    def test_pending_handoff_question_is_independent_of_other_grouped_actions(self):
        owner = {"__typename": "User", "login": "owner"}
        a = self.threads[0]
        a["comments"] += [dict(reply(77, "triage: apply", 4, owner),
                               url="https://github.com/octo/repo/pull/14#discussion_r77"),
                          reply(302, blocked() + FOOTER, 6), reply(78, "triage: explain limits?", 7, owner)]
        view = self.view()
        self.assertIn("explain · Next: triage", view.render())
        self.assertEqual(view.selectable, {"E22", "E33"})
        selected = choices.Response(402, "owner", at(9), "reject", ("E22",), view.code, "Not applicable")
        items = [{"type": "reply_to_pull_request_review_comment", "comment_id": 11,
                  "body": "💬 **Explained** ([question](https://github.com/octo/repo/pull/14#discussion_r78)): limits"},
                 {"type": "reply_to_pull_request_review_comment", "comment_id": 22, "output_id": "r",
                  "body": "Not applied: Not applicable\n" + choices.audit_line(view.url, "E22", selected)},
                 {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_22", "depends-on": "r"}]
        guard = {"root": 11, "thread": "PRRT_11", "action": "explain", "head": HEAD, "resolved": False,
                 "source": "https://github.com/octo/repo/pull/14#discussion_r78"}
        choices.check_outputs(view, selected, items, [guard])
        with self.assertRaises(ValueError):
            choices.check_outputs(view, selected, [*items, dict(items[-1], thread_id="PRRT_11")], [guard])
        a["comments"].append(reply(303, items[0]["body"] + FOOTER, 10))
        self.assertIn("[handoff]", self.view().render())

    def test_successful_inline_recheck_stays_visible_until_resolution_lands(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r"
        owner = {"__typename": "User", "login": "owner"}
        a = self.threads[0]
        self.threads = [a]
        a["comments"] += [dict(reply(77, "triage: apply", 4, owner), url=url + "77"),
                          reply(302, blocked() + FOOTER, 6),
                          dict(reply(78, "triage: apply", 7, owner), url=url + "78"),
                          reply(303, f"Applied in fix.\nDecision E11: [decision]({url}78)\n"
                                     "Evidence: passed at `bbbbbbbbbbbb`: regression." + FOOTER, 9)]
        pending = self.view()
        self.assertIn("1 outstanding", pending.render())
        self.assertIn(f"[apply recorded]({url}303), resolution pending · Next: maintainer", pending.render())
        self.assertFalse(pending.selectable)
        self.assertIsNone(sweep.awaited_decision(a, self.writer, []))
        a["isResolved"] = True
        self.assertIn("0 outstanding", self.view().render())

    def test_inline_publication_requires_one_handoff_and_evidence_on_recheck(self):
        source = "https://github.com/octo/repo/pull/14#discussion_r77"
        guard = {"thread": "PRRT_11", "root": 11, "source": source, "branch": "feature", "head": HEAD,
                 "previous": "", "resolved": False}
        answer = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": blocked(),
                  "output_id": "reply"}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "reply"}
        choices.check_inline_outputs([guard], [answer])
        for items in [[answer, answer], [answer, close], [close], [dict(answer, body=blocked(branch="wrong"))]]:
            with self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], items)
        guard["previous"] = choices.handoff(answer).line()
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [answer])
        guard.update(head="b" * 40, source=source.replace("77", "78"))
        fresh = dict(answer, body=blocked(decision="discussion_r78", sha=guard["head"]))
        choices.check_inline_outputs([guard], [fresh])
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [dict(answer, body="Applied in old.\nEvidence: passed at `aaaaaaaaaaaa`: CI"), close])
        proof = dict(answer, body="Applied in fix.\nEvidence: passed at `bbbbbbbbbbbb`: focused regression.")
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [proof, close])
        proof["body"] += f"\nDecision E11: [decision]({guard['source']})"
        choices.check_inline_outputs([guard], [proof, close])
        guard["resolved"] = True
        choices.check_inline_outputs([guard], [proof])
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [proof, close])

    def test_safe_output_guard_rechecks_live_branch_and_inline_source(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r77"
        source = dict(reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"}), url=url)
        self.threads[0]["comments"].append(source)
        locked = dict(PR, state="open", draft=False, labels=[{"name": sweep.LOCK_LABEL}])
        guard = {"thread": "PRRT_11", "root": 11, "source": url, "branch": "feature",
                 "head": HEAD, "previous": "", "resolved": False, "action": "apply"}
        items = [{"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": blocked()}]
        env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_RUN_ATTEMPT": "1",
               "GH_AW_AGENT_OUTPUT": "detected.json", "INLINE_GUARDS": json.dumps([guard])}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                patch.object(sweep, "select_prs", return_value=[locked]), \
                patch.object(sweep, "fetch_timeline", return_value=[]), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(Path, "read_text", return_value=json.dumps({"items": items})) as read, \
                patch.object(sweep, "run_gh", side_effect=AssertionError("validator must never write")):
            self.assertEqual(sweep.main(), 0)
            read.assert_called_once()
            index, _ = self.published()
            with patch.object(sweep, "fetch_timeline", return_value=[index, dict(index, id=311)]):
                self.assertEqual(sweep.main(), 0)
            with patch.dict(os.environ, {"BLOCKED_USERS": "owner"}), self.assertRaises(ValueError):
                sweep.main()
            with patch.dict(locked["head"], {"ref": "other"}), self.assertRaises(ValueError):
                sweep.main()
            with patch.dict(source, {"body": "triage: leave this unchanged"}), self.assertRaises(ValueError):
                sweep.main()
            lock = [{"event": "labeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(5)}]
            with patch.object(sweep, "fetch_timeline", return_value=lock):
                source["lastEditedAt"] = at(4)
                self.assertEqual(sweep.main(), 0)
                source["lastEditedAt"] = at(6)
                with self.assertRaises(ValueError):
                    sweep.main()
            source.pop("lastEditedAt")
            self.threads[0]["comments"].append(dict(source, databaseId=78, url=url[:-1] + "8", createdAt=at(7)))
            with self.assertRaises(ValueError):
                sweep.main()
