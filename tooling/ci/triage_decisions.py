"""The link lines in triage's replies, and the checks on a round's replies before they are published."""

from __future__ import annotations

import re
from typing import NamedTuple


HANDOFF = re.compile(r"^Handoff (E[1-9][0-9]*): \[decision\]\((https://[^()\s]+#discussion_r[0-9]+)\)"
                     r" on `([a-zA-Z0-9_./%~-]+)` at `([0-9a-f]{40})`$", re.M)


class RoundStopped(ValueError):
    """What stopped a round before it published anything, and what to do next. The finish job of
    sdd-review-triage.md posts this text on the pull request."""


def quoted(text: str, limit: int = 500) -> str:
    """Untrusted text as one short code span: no mention, link, HTML or gh-aw marker in it is active."""
    text = " ".join("".join(c if c.isprintable() and c not in "`<>" else " " for c in text).split())
    return f"`{text if len(text) <= limit else text[:limit - 1].rstrip() + '…'}`"


class Handoff(NamedTuple):
    entry: str
    source: str
    branch: str
    revision: str

    @property
    def key(self) -> tuple[str, str, str]:
        return self.entry, self.source, self.revision

    def line(self) -> str:
        return f"Handoff {self.entry}: [decision]({self.source}) on `{self.branch}` at `{self.revision}`"


def handoff(reply: dict) -> Handoff | None:
    """Parse only a trusted escalation's visible receipt; callers verify author and source."""
    body = reply.get("body") or ""
    if reply.get("lastEditedAt") or reply.get("isMinimized") or not body.startswith("🙋 **Escalated:**"):
        return None
    matches = HANDOFF.findall(body)
    return Handoff(*matches[0]) if len(matches) == 1 else None


def check_handoff(body: str, expected: Handoff, previous: Handoff | None = None) -> None:
    if (not expected.branch or handoff({"body": body}) != expected
            or (previous and previous.key == expected.key)
            or not re.search(r"^🙋 \*\*Escalated:\*\* \S", body)
            or not re.search(r"^\*\*Recommended:\*\* \S", body, re.M)
            or not re.search(r"^\*\*Evidence:\*\* \S", body, re.M)
            or not re.search(r"^Maintainer: [^\n]*`triage: apply`", body, re.M)):
        raise ValueError(f"{expected.entry} needs one actionable handoff for the original branch and decision.")


def recheck_line(root: int, source: str) -> str:
    return f"Decision E{root}: [decision]({source})"


def none_line(root: int) -> str:
    """A reply that acted on no human decision says so (direct decision rule, link lines)."""
    return f"Decision E{root}: none"


LINK_LINE = re.compile(r"(?:Decision|Handoff) E[0-9]+:")
RECHECK = re.compile(r"Decision (E[1-9][0-9]*): \[decision\]\((https://[^()\s]+)\)")
NONE = re.compile(r"Decision (E[1-9][0-9]*): none")
EXPLAINED = re.compile(r"💬 \*\*Explained\*\* \(\[question\]\((https://[^()\s]+)\)\):")


class Links(NamedTuple):
    """The decisions one reply links. `entry` is "" when only an explained answer names its question."""
    entry: str
    decisions: frozenset[str]
    conflict: bool


def linked_decisions(body: str, pr_url: str) -> Links | None:
    """The decision a reply's link lines name, an empty set for `none`, or None for a legacy reply with
    no link line. Lines that disagree, are malformed or name another PR are a conflict, never a link."""
    found = []
    explained = EXPLAINED.match(body)
    if explained:
        found.append(("", explained[1]))
    for line in body.splitlines():
        if not LINK_LINE.match(line):
            continue
        if match := NONE.fullmatch(line):
            found.append((match[1], ""))
        elif match := RECHECK.fullmatch(line) or HANDOFF.fullmatch(line):
            found.append((match[1], match[2]))
        else:
            found.append(("?", ""))
    if not found:
        return None
    entries = {entry for entry, _ in found if entry}
    decisions = frozenset(url for _, url in found if url)
    nothing = any(not url for entry, url in found if entry != "?")
    conflict = ("?" in entries or len(entries) > 1 or len(decisions) > 1 or (nothing and bool(decisions))
                or any(not re.fullmatch(re.escape(pr_url) + r"#discussion_r[0-9]+", url) for url in decisions))
    return Links(min(entries, default=""), decisions, conflict)


def completed(body: str, action: str, head: str = "", pushed: bool = False) -> bool:
    if action == "reject":
        return bool(re.match(r"Not applied: [^\s]", body))
    if not body.startswith("Applied in "):
        return False
    matching = re.search(r"^Evidence: passed on matching patch: \S", body, re.M)
    # A starting-head result predates the pushed patch; never promote it (FR-002, FR-009).
    if action == "apply" and pushed:
        return bool(matching)
    # On historical replies the branch may have moved since publication.
    if action == "apply" and not head and matching:
        return True
    proof = re.search(r"^Evidence: passed at `([0-9a-f]{12})`: \S", body, re.M)
    return bool(proof and (not head or proof[1] == head[:12]))


def check_completion(key: str, action: str, head: str, answer: dict, pushes: list[dict],
                     closures: list[dict], resolved: bool) -> None:
    if not completed(answer.get("body") or "", action, head, bool(pushes)):
        raise ValueError(f"{key} lacks a verified fix or reasoned rejection.")
    if action == "apply" and pushes and (
            not pushes[0].get("output_id") or answer.get("depends-on") != pushes[0]["output_id"]):
        raise ValueError(f"{key} must wait for the patch to land.")
    check_resolution(key, answer, closures, resolved)


def check_resolution(key: str, answer: dict, closures: list[dict], resolved: bool) -> None:
    if resolved:
        if closures:
            raise ValueError(f"{key} was already resolved.")
    elif not closures or not answer.get("output_id") or closures[0].get("depends-on") != answer["output_id"]:
        raise ValueError(f"{key} must resolve only after its verified reply.")


def check_link(key: str, body: str, url: str, source: str) -> None:
    """A reply carries one link: the guard's decision, or `none` when it acted on no decision (FR-003)."""
    found = linked_decisions(body, url)
    if (found is None or found.conflict or found.entry not in ("", key)
            or found.decisions != frozenset([source] if source else [])):
        raise ValueError(f"{key} must carry the supplied link line for {'its decision' if source else 'no decision'}.")


def use_replied_threads(guards: list[dict], items: list[dict]) -> list[dict]:
    """A resolution names the reply it waits for. Take the thread from that reply's finding, not from the ID that the
    agent typed: one wrong character would discard the whole round. check_inline_outputs refuses what is still wrong."""
    threads = {str(g["root"]): g["thread"] for g in guards}
    replied = {i["output_id"]: threads[str(i.get("comment_id"))] for i in items
               if i["type"] == "reply_to_pull_request_review_comment" and i.get("output_id")
               and str(i.get("comment_id")) in threads}
    return [dict(i, thread_id=replied[i["depends-on"]])
            if i["type"] == "resolve_pull_request_review_thread" and i.get("depends-on") in replied else i for i in items]


def leave_out(guards: list[dict], changed: list[dict], items: list[dict], url: str) -> tuple[list[dict], list[dict]]:
    """The guards and outputs to publish without the `changed` threads. A round pushes all its fixes together, so if
    one of them is for a changed thread, or that can't be told, no fix is published."""
    def answer(guard: dict) -> str:
        return next((i.get("body") or "" for i in items if i["type"] == "reply_to_pull_request_review_comment"
                     and str(i.get("comment_id")) == str(guard["root"])), "")

    if not changed:
        return guards, items
    left, note = changed, ""
    push = next((i for i in items if i["type"] == "push_to_pull_request_branch"), None)
    if push and any(not answer(g) or answer(g).startswith("Applied in ") for g in changed):
        left = changed + [g for g in guards if g not in changed and answer(g).startswith("Applied in ")]
        note = " No fix of this round was pushed, because one was for a changed thread."
        # SDD gates sets sdd:needs-input itself.
        items = [{k: v for k, v in i.items() if k != "depends-on" or v != push.get("output_id")} for i in items
                 if i is not push and i["type"] != "add_labels"]
    kept = [g for g in guards if g not in left]
    if not kept:
        return [], []
    roots, threads = {str(g["root"]) for g in left}, {g["thread"] for g in left}
    links = ", ".join(f"[E{g['root']}]({url}#discussion_r{g['root']})" for g in left)
    result = []
    for item in items:
        if str(item.get("comment_id")) in roots or item.get("thread_id") in threads:
            continue
        if item["type"] == "add_comment":
            heading, _, rest = (item.get("body") or "").partition("\n")
            item = dict(item, body=f"{heading}\n\n**Left out:** {links}. A thread changed during this round, so these "
                                   f"decisions weren't published.{note} The next round handles what is still open.\n{rest}")
        result.append(item)
    return kept, result


def check_inline_outputs(guards: list[dict], items: list[dict], *, url: str = "", ended: bool = False) -> None:
    """Check decided handoffs and explicit rechecks against the lock job's original targets."""
    if not url:
        prefixes = {g["source"].split("#", 1)[0] for g in guards if g.get("source")}
        if len(prefixes) > 1:
            raise ValueError("The locked review batch names more than one pull request.")
        url = next(iter(prefixes), "")
    roots = {str(g["root"]) for g in guards}
    threads = {g["thread"] for g in guards}
    for item in items:
        if item["type"] == "reply_to_pull_request_review_comment" and str(item.get("comment_id")) not in roots:
            raise ValueError("Reply is outside the locked review batch.")
        if item["type"] == "resolve_pull_request_review_thread" and item.get("thread_id") not in threads:
            raise ValueError("Resolution is outside the locked review batch.")
    pushes = [i for i in items if i["type"] == "push_to_pull_request_branch"]
    for guard in guards:
        key = f"E{guard['root']}"
        answers = [i for i in items if i["type"] == "reply_to_pull_request_review_comment"
                   and str(i.get("comment_id")) == str(guard["root"])]
        closures = [i for i in items if i["type"] == "resolve_pull_request_review_thread"
                    and i.get("thread_id") == guard["thread"]]
        if not answers:
            if reports := [i for i in items if i["type"] == "report_incomplete"]:
                reason = str(reports[0].get("reason") or reports[0].get("details") or "no reason given")
                raise RoundStopped(f"The triage agent reported the round as incomplete: {quoted(reason)}. "
                                   "Settle that, then add `sdd:re-triage`.")
            why = (" gh-aw ended the agent, because it was quiet for too long after its first result, usually while "
                   "it waited for a test." if ended else "")
            raise RoundStopped(f"The required reply to [{key}]({url}#discussion_r{guard['root']}) is missing from the "
                               f"agent's output.{why} Add `sdd:re-triage` to try again.")
        if len(answers) != 1 or len(closures) > 1 or (guard["resolved"] and closures):
            raise ValueError(f"{key} needs one reply in the original thread; never resolve twice.")
        answer = answers[0]
        body = answer.get("body") or ""
        action = guard.get("action", "apply")
        previous = HANDOFF.fullmatch(guard.get("previous", ""))
        if not body.strip():
            raise ValueError(f"{key} needs a nonempty acknowledgment.")
        if action != "review" and not guard.get("source"):
            raise ValueError(f"{key} has no decision to carry out.")
        check_link(key, body, url, guard.get("source", "") if action != "review" else "")
        if action == "explain":
            if closures or not body.startswith(f"💬 **Explained** ([question]({guard['source']})):"):
                raise ValueError(f"{key} needs an answer linked to the question, not a resolution.")
        elif action == "reject":
            if body.startswith("🙋 **Escalated:**"):
                raise ValueError(f"{key} was rejected by a person, which is final: reply `Not applied: <reason>` and "
                                 "resolve the thread. Never escalate it again.")
            check_completion(key, action, guard["head"], answer, pushes, closures, guard["resolved"])
        elif body.startswith("🙋 **Escalated:**"):
            if closures:
                raise ValueError(f"{key} cannot resolve while blocked.")
            if action == "review":
                continue
            expected = Handoff(key, guard["source"], guard["branch"], guard["head"])
            check_handoff(body, expected, Handoff(*previous.groups()) if previous else None)
        elif previous or action in ("apply", "instructions") or body.startswith("Applied in "):
            if previous and recheck_line(guard["root"], guard["source"]) not in body.splitlines():
                raise ValueError(f"{key} must link the exact inline recheck decision.")
            # Instructions need a verified change or a reasoned refusal; an acknowledgment alone is no outcome.
            outcome = "reject" if action == "instructions" and body.startswith("Not applied: ") else "apply"
            check_completion(key, outcome, guard["head"], answer, pushes, closures, guard["resolved"])
        else:
            # A finding no person decided on may be acknowledged without a code change.
            check_resolution(key, answer, closures, guard["resolved"])
