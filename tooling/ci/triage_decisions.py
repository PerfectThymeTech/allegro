"""The review decision index is a view of the threads, never a source of consent."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from typing import Callable, NamedTuple
from urllib.parse import quote


MARK = "<!-- sdd-review-decisions:v1 "
HEADER = re.compile(re.escape(MARK) + r"([0-9a-f]{16})(?: ([1-9]\d*) ([0-9T:Z-]+))?( refresh)? -->\n")
LIMIT = 60000  # Leave room under GitHub's limit, even with non-ASCII excerpts.
COMMAND = re.compile(r"triage: (apply|resolve|reject)((?: E[1-9][0-9]*){1,30}) @([0-9a-f]{12})(?: -- ([^\r\n]+))?")
HANDOFF = re.compile(r"^Handoff (E[1-9][0-9]*): \[decision\]\((https://[^()\s]+#(?:discussion_r|issuecomment-)[0-9]+)\)"
                     r" on `([a-zA-Z0-9_./%~-]+)` at `([0-9a-f]{40})`$", re.M)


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


class Response(NamedTuple):
    id: int
    login: str
    created: str
    action: str
    ids: tuple[str, ...]
    code: str
    reason: str


def parse(c: dict) -> Response | None:
    match = COMMAND.fullmatch(c.get("body") or "")
    if (not match or not c.get("id") or not c.get("created_at") or c.get("minimized")
            or c.get("updated_at") != c["created_at"] or c.get("performed_via_github_app")
            or (c.get("user") or {}).get("type") != "User" or not c["user"].get("login")):
        return None
    action, targets, code, reason = match.groups()
    ids = tuple(targets.split())
    if len(set(ids)) != len(ids) or (action == "reject") != (reason is not None) or (reason and not reason.strip()):
        return None
    return Response(c["id"], c["user"]["login"], c["created_at"], action, ids, code, (reason or "").strip())


def audit_line(url: str, key: str, selected: Response) -> str:
    return (f"Decision {key}: {selected.action} by `{selected.login}` "
            f"([source]({url}#issuecomment-{selected.id}))")


def recheck_line(root: int, source: str) -> str:
    return f"Decision E{root}: [decision]({source})"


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


def check_inline_outputs(guards: list[dict], items: list[dict], *, grouped: tuple = ()) -> None:
    """Check decided handoffs and explicit rechecks against the lock job's original targets."""
    roots = {str(g["root"]) for g in guards} | {root for root, _ in grouped}
    threads = {g["thread"] for g in guards} | {thread for _, thread in grouped}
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
        if len(answers) != 1 or len(closures) > 1 or (guard["resolved"] and closures):
            raise ValueError(f"{key} needs one reply in the original thread; never resolve twice.")
        answer = answers[0]
        body = answer.get("body") or ""
        action = guard.get("action", "apply")
        previous = HANDOFF.fullmatch(guard.get("previous", ""))
        if not body.strip():
            raise ValueError(f"{key} needs a nonempty acknowledgment.")
        if action == "explain":
            if closures or not body.startswith(f"💬 **Explained** ([question]({guard['source']})):"):
                raise ValueError(f"{key} needs an answer linked to the question, not a resolution.")
        elif action == "reject":
            check_completion(key, action, guard["head"], answer, pushes, closures, guard["resolved"])
        elif body.startswith("🙋 **Escalated:**"):
            if closures:
                raise ValueError(f"{key} cannot resolve while blocked.")
            if action == "review":
                continue
            expected = Handoff(key, guard["source"], guard["branch"], guard["head"])
            check_handoff(body, expected, Handoff(*previous.groups()) if previous else None)
        elif previous or action == "apply" or body.startswith("Applied in "):
            if previous and recheck_line(guard["root"], guard["source"]) not in body.splitlines():
                raise ValueError(f"{key} must link the exact inline recheck decision.")
            check_completion(key, "apply", guard["head"], answer, pushes, closures, guard["resolved"])
        else:
            # Instructions may ask for an acknowledgment without a code change.
            check_resolution(key, answer, closures, guard["resolved"])


def check_outputs(view: View, selected: Response, items: list[dict], guards: list[dict] | None = None) -> None:
    """Require a source-linked safe-output reply before resolving any grouped thread."""
    replies = [i for i in items if i["type"] == "reply_to_pull_request_review_comment"]
    resolves = [i for i in items if i["type"] == "resolve_pull_request_review_thread"]
    pushes = [i for i in items if i["type"] == "push_to_pull_request_branch"]
    if len(replies) > 30 or len(resolves) > 30:
        raise ValueError("Round exceeds the review safe-output limit.")
    if selected.action == "resolve" and (pushes or guards):
        raise ValueError("Grouped resolve verifies the existing head; it cannot share edits or push.")
    targets = tuple((key[1:], view.entries[key][0]["id"]) for key in selected.ids)
    check_inline_outputs(guards or [], items, grouped=targets)
    for key, (thread, _, pending) in view.entries.items():
        answers = [i for i in replies if str(i.get("comment_id")) == key[1:]]
        closures = [i for i in resolves if i.get("thread_id") == thread["id"]]
        if key not in selected.ids:
            if pending in ("", "resolution pending", "handoff") and (answers or closures):
                raise ValueError(f"{key} was not selected.")
            continue
        if len(answers) != 1 or len(closures) > 1:
            raise ValueError(f"{key} needs exactly one audit reply and at most one resolution.")
        answer = answers[0]
        body = answer.get("body") or ""
        if audit_line(view.url, key, selected) not in body.splitlines():
            raise ValueError(f"{key} is missing its original decision link.")
        if selected.action != "reject" and body.startswith("🙋 **Escalated:**") and not closures:
            check_handoff(body, Handoff(key, f"{view.url}#issuecomment-{selected.id}", view.branch, view.head))
            continue
        check_completion(key, selected.action, view.head, answer, pushes, closures, thread["isResolved"])


def excerpt(body: str, label: str) -> str:
    match = re.search(rf"^\s*(?:[-*] )?\**{label}\**\s*:\**\s*([^\n]+)", body, re.I | re.M)
    if not match:
        return "see linked escalation"
    # Don't turn quoted review text into mentions, links, markup or commands.
    text = re.sub(r"https?://\S+", "", match[1], flags=re.I)
    text = " ".join(re.sub(r"[^\w .,;:()/+-]", " ", text).split())
    return text[:140] or "see linked escalation"


def index_comments(timeline: list[dict]) -> list[dict]:
    return [c for c in timeline if c.get("event") == "commented"
            and (c.get("user") or {}).get("type") == "Bot"
            and c["user"].get("login") == "github-actions[bot]"
            and (c.get("body") or "").startswith(MARK)]


class View:
    def __init__(self, repo: str, pr: dict, timeline: list[dict], entries: list[tuple]):
        self.repo, self.number, self.head = repo, pr["number"], pr["head"]["sha"]
        self.branch = quote(pr["head"].get("ref") or "")
        self.url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/pull/{self.number}"
        indexes = index_comments(timeline)
        if len(indexes) > 1:
            raise ValueError("multiple decision indexes; use inline replies until reconciled")
        self.index = indexes[0] if indexes else None
        body = self.index["body"] if self.index else ""
        header = HEADER.match(body)
        self.nonce = header[1] if header else secrets.token_hex(8)
        self.claim = int(header[2]) if header and header[2] else None
        self.issued = header[3] if self.claim else (self.index or {}).get("updated_at", "")
        self.notice = bool(header and header[4])
        self.response = None
        self.entries = {}
        self.selectable = set()
        self.complete = bool(re.fullmatch("[0-9a-f]{40}", self.head))
        for thread, escalation, decision in entries:
            root = thread["comments"][0].get("databaseId")
            key = f"E{root}"
            if (key in self.entries or not root or not thread.get("id") or not escalation.get("databaseId")
                    or any(not c.get("databaseId") or not c.get("createdAt") or c.get("body") is None
                           for c in thread["comments"])):
                self.complete = False
                continue
            self.entries[key] = (thread, escalation, decision)
            if not decision:
                self.selectable.add(key)
        context = json.dumps([repo, self.number, self.head, pr["head"].get("ref"), self.entries],
                             sort_keys=True, separators=(",", ":"))
        self.digest = hashlib.sha256(context.encode()).hexdigest()
        if len(self.render().encode()) > LIMIT:
            self.complete = False
        if not self.complete:
            self.selectable.clear()

    @property
    def code(self) -> str:
        return hashlib.sha256((self.nonce + self.digest).encode()).hexdigest()[:12]

    def choose(self, timeline: list[dict], decides: Callable[[str], bool]) -> Response | None:
        """Only the original response grants authority. A stored claim can narrow, never expand it."""
        if not self.index or not self.issued or not self.selectable or self.index.get("minimized"):
            return None
        candidates = []
        for c in timeline:
            user = c.get("user") or {}
            if (c.get("event") != "commented" or user.get("type") != "User" or not user.get("login")
                    or (c.get("created_at") or "") <= self.issued or not (c.get("body") or "").startswith("triage:")):
                continue
            candidates.append(c)
        # Check newest first. Only a confirmed denial permits looking further back.
        # At the winning timestamp check every competing author before accepting.
        latest = None
        for c in sorted(candidates, key=lambda item: item["created_at"], reverse=True):
            if latest and c["created_at"] < latest["created_at"]:
                break
            if decides(c["user"]["login"]):
                if latest:
                    return None
                latest = c
        winner = parse(latest) if latest else None
        if (not winner or winner.code != self.code or not self.selectable.issuperset(winner.ids)
                or (self.claim and (self.claim != winner.id or self.issued < self.index["created_at"]
                                   or winner.created > self.index["updated_at"]))):
            return None
        if self.claim:
            self.response = winner
        if self.render() != self.index["body"]:
            self.response = None
            return None
        return winner

    def rotate(self, notice: bool) -> None:
        self.nonce = secrets.token_hex(8)
        self.claim = self.response = None
        self.notice = notice

    def render(self) -> str:
        claim = f" {self.claim} {self.issued}" if self.claim else ""
        lines = [f"{MARK}{self.nonce}{claim}{' refresh' if self.notice else ''} -->", "### Review decisions",
                 f"**{len(self.entries)} outstanding** · head `{self.head[:7]}`"]
        if not self.complete:
            return "\n".join(lines[:2] + ["Incomplete or oversized index. Use inline replies."])
        if self.claim:
            lines.append(f"[Grouped response]({self.url}#issuecomment-{self.claim}) awaiting verification.")
        elif self.selectable:
            example = min(self.selectable)
            lines += [f"Code `@{self.code}` · Comment once, naming each ID: `triage: apply {example} @{self.code}`",
                      "Use `resolve` for a verified fix, or `reject` with ` -- reason` after the code."]
            if self.notice:
                lines.append("Previous selection no longer applies. Review the current entries and use the new code.")
        claimed = set(self.response.ids) if self.response else set()

        def triage_next(key):
            return key in claimed or self.entries[key][2] not in ("", "resolution pending", "handoff")

        for key in sorted(self.entries, key=lambda k: (triage_next(k), k)):
            thread, escalation, decision = self.entries[key]
            link = f"{self.url}#discussion_r{escalation['databaseId']}"
            body = "" if escalation.get("isMinimized") else escalation["body"]
            state = f"{decision} · Next: triage" if decision else "undecided · Next: maintainer"
            extra = ""
            if key in claimed:
                state = f"{self.response.action} requested · Next: triage"
            elif decision == "handoff":
                blocked = thread["handoff"]
                state = (f"[handoff]({link}) · [decision]({blocked.source}) blocked on "
                         f"`{blocked.branch}` at `{blocked.revision[:7]}` · Next: maintainer")
                extra = "- After the fix lands, reply `triage: apply` in the original thread."
            elif decision == "resolution pending":
                receipt = f"{self.url}#discussion_r{thread['completed_reply']}"
                state = f"[{thread['completed_action']} recorded]({receipt}), resolution pending · Next: maintainer"
            lines += ["", f"**[{key}]({self.url}#discussion_r{key[1:]})** · {state}",
                      f"- Recommended: {excerpt(body, 'Recommended')}",
                      f"- Evidence: {excerpt(body, 'Evidence')} ([escalation]({link}))"]
            if extra:
                lines.append(extra)
        return "\n".join(lines)
