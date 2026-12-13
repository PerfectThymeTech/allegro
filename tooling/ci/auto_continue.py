#!/usr/bin/env python3
"""Automatic continuation of paused SDD work (repository variable SDD_AUTO_CONTINUE=on).

A Copilot cloud agent session on GitHub Actions ends at 59 minutes, and one implement session takes
at most one tasks.md phase (the agentic-sdd preset's implement wrap). When a session ends with agent
work left, the triage sweep (triage_sweep.py, trusted code from the default branch) posts one
`@copilot continue` comment with GH_AW_AGENT_TOKEN, so it comes from the maintainer and Copilot starts
the next session. That session keeps the task's model and effort, not its custom agent; the
repository instructions carry the agent's rules.

It relays only on an open, same-repository pull request on a `copilot/*` branch whose ledger (read
through the API at the head commit, never executed) has `implement` or `converge` `in-progress`,
`awaiting=agent`, `approval=approved`, no open questions, and no `sdd:needs-input` label, and only
once Copilot's own Actions run for the branch (AGENT_PATH) has completed. A run that was cancelled at
the time limit counts like a clean pause. Each relay carries a marker naming the run it follows, so a
session end gets one relay.

Guards: at most CAP relays per approval (approvals are counted in the ledger history); the ticked
tasks or the converge passes must rise between relays; a relay that Copilot doesn't pick up within
NO_START_MINUTES stops. A stop posts one 🔔 (notify.py continue-stopped) and relays nothing more
until a person acts.

`status_note` renders the status block's line (status_block.py) from the same `decide` result and
the same trust rule (`write_checker`, `comment_trust`), so the block says when continuation stopped.
When the sweep stops while the block still shows CONTINUES_MARK, it reruns SDD gates to refresh it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import quote

CAP = 8
NO_START = timedelta(minutes=20)
AGENT_PATH = "dynamic/copilot-swe-agent/copilot"
ENABLED_VALUES = frozenset({"on", "true", "1", "yes"})
WRITE_ROLES = frozenset({"admin", "maintain", "write"})
# The status block's line while the next session starts by itself; the sweep refreshes a block that
# still shows it after continuation stopped.
CONTINUES_MARK = "🔁 **Continues automatically**"
NEEDS_INPUT_LABEL = "sdd:needs-input"
TRIAGE_LOCK_LABEL = "sdd:review-triage"
TRIAGE_BUSY_LABELS = (TRIAGE_LOCK_LABEL, "sdd:re-triage")

FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)
LINE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$")
TASK_RE = re.compile(r"^\s*- \[([ xX])\] T\d+\b", re.M)
HISTORY_ENTRY_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} — (.+)$", re.M)
RELAY_RE = re.compile(r"<!-- sdd-auto-continue:relay((?: [a-z]+=\S*)*) -->")
LEDGER_PATH_RE = re.compile(r"^specs/[^/]+/gates\.md$")
# gates.py's pause hint, which the status block replaces while continuation is on.
MANUAL_HINT = ("To continue, comment `@copilot continue` on the pull request "
               "(or run `/speckit-agentic-start` in a live session).")


def enabled(value: str | None) -> bool:
    return (value or "").strip().lower() in ENABLED_VALUES


# --- Ledger ---------------------------------------------------------------------

def parse_ledger(gates_text: str, tasks_text: str = "", questions_text: str = "") -> dict:
    """The fields the relay needs, from the raw files (never executed)."""
    data: dict[str, str] = {}
    front = FRONT_RE.match(gates_text or "")
    if front:
        for line in front.group(1).splitlines():
            match = LINE_RE.match(line)
            if match:
                value = match.group(2)
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                data[match.group(1)] = value
    body = (gates_text or "")[front.end():] if front else ""
    history = HISTORY_ENTRY_RE.findall(body.split("## History", 1)[-1]) if "## History" in body else []
    marks = TASK_RE.findall(tasks_text or "")
    questions = FRONT_RE.match(questions_text or "")
    passes = data.get("converge_passes", "0")
    return {
        "data": data,
        "history": [entry.strip() for entry in history],
        "approval_round": sum("approved for implementation" in entry for entry in history),
        "tasks_done": sum(mark != " " for mark in marks),
        "tasks_total": len(marks),
        "converge_passes": int(passes) if passes.isdigit() else 0,
        "questions_open": bool(questions and re.search(r"^status:\s*open\s*$", questions.group(1), re.M)),
    }


def waiting_reason(ledger: dict) -> str:
    """Why the ledger doesn't wait on agent work that a new session should continue; '' when it does."""
    data = ledger["data"]
    if data.get("kind", "sdd") != "sdd":
        return "not a feature ledger"
    if data.get("approval") != "approved":
        return "implementation isn't approved"
    if "in-progress" not in (data.get("implement"), data.get("converge")):
        return "no implement or converge work is in progress"
    if data.get("awaiting") != "agent":
        return f"the ledger waits on `{data.get('awaiting')}`"
    if ledger["questions_open"]:
        return "questions.md has open questions"
    return ""


# --- Relays ---------------------------------------------------------------------

def _stamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def write_checker(repo: str, blocked_users: str = "") -> Callable[[str], bool]:
    """Whether a login has write access and isn't blocked (gh-aw's GH_AW_GITHUB_BLOCKED_USERS). The
    triage sweep's own check, for the status block."""
    blocked = {u.lower().removesuffix("[bot]") for u in re.split(r"[\s,]+", blocked_users or "") if u}
    cache: dict[str, bool] = {}

    def has_write(login: str) -> bool:
        if not login or login.lower().removesuffix("[bot]") in blocked:
            return False
        if login not in cache:
            try:
                data = json.loads(gh_text(["api", f"repos/{repo}/collaborators/{quote(login)}/permission"]))
                cache[login] = data.get("role_name") in WRITE_ROLES or data.get("permission") in WRITE_ROLES
            except (subprocess.CalledProcessError, json.JSONDecodeError):
                cache[login] = False
        return cache[login]

    return has_write


def comment_trust(has_write: Callable[[str], bool]) -> Callable[[dict], bool]:
    """Relay markers count only in comments by a person with write access."""
    def trusted(comment: dict) -> bool:
        user = comment.get("user") or {}
        return user.get("type") == "User" and has_write(user.get("login") or "")
    return trusted


def relays(comments: list[dict], trusted: Callable[[dict], bool]) -> list[dict]:
    """Earlier relays, oldest first: their marker attributes and when they were posted."""
    found = []
    for comment in comments:
        if not trusted(comment):
            continue
        for match in RELAY_RE.finditer(comment.get("body") or ""):
            attrs = dict(pair.split("=", 1) for pair in match.group(1).split())
            attrs["created_at"] = comment.get("created_at") or ""
            found.append(attrs)
    return sorted(found, key=lambda r: r["created_at"])


def _int(value: str | None) -> int:
    return int(value) if (value or "").isdigit() else -1


def this_approval(ledger: dict, earlier: list[dict]) -> list[dict]:
    return [r for r in earlier if _int(r.get("approval")) == ledger["approval_round"]]


def decide(ledger: dict, runs: list[dict], earlier: list[dict], now: datetime, cap: int = CAP) -> dict:
    """What the sweep does for one pull request: `skip`, `relay` (with `session`), or `stop` (with a `key`
    that the 🔔 is posted once for). `runs` are the branch's Actions runs; only Copilot's own count."""
    reason = waiting_reason(ledger)
    if reason:
        return {"action": "skip", "reason": reason}
    agent = sorted((r for r in runs if r.get("path") == AGENT_PATH), key=lambda r: r.get("created_at") or "")
    if not agent:
        return {"action": "skip", "reason": "no Copilot session has run on this branch"}
    # Any unfinished session, not only the newest: an older one can still be working on the branch.
    if any(r.get("status") != "completed" for r in agent):
        return {"action": "skip", "reason": "a Copilot session is running", "expected": True}
    latest = agent[-1]
    after = str(latest.get("id"))
    followed = [r for r in earlier if r.get("after") == after]
    if followed:
        if now - _stamp(followed[-1]["created_at"]) > NO_START:
            return {"action": "stop", "key": f"nostart-{after}",
                    "reason": f"Copilot didn't start a session for the `@copilot continue` posted at "
                              f"{followed[-1]['created_at']}"}
        return {"action": "skip", "reason": "already continued after this session; waiting for Copilot to start",
                "expected": True}
    approved = this_approval(ledger, earlier)
    if len(approved) >= cap:
        return {"action": "stop", "key": f"cap-{ledger['approval_round']}",
                "reason": f"it reached its cap of {cap} automatic sessions since the approval"}
    if approved:
        previous = approved[-1]
        if ledger["tasks_done"] <= _int(previous.get("tasks")) and \
                ledger["converge_passes"] <= _int(previous.get("passes")):
            return {"action": "stop", "key": f"stall-{after}",
                    "reason": "the last automatic session ticked no task and ran no converge pass"}
    return {"action": "relay", "after": after, "session": len(approved) + 1, "expected": True,
            "reason": f"Copilot's session ended with agent work left; starting automatic session "
                      f"{len(approved) + 1} of up to {cap}"}


def relay_body(ledger: dict, decision: dict, cap: int = CAP) -> str:
    issue = ledger["data"].get("issue", "")
    target = f" {issue}" if issue.isdigit() else ""
    done, total = ledger["tasks_done"], ledger["tasks_total"]
    marker = (f"<!-- sdd-auto-continue:relay after={decision['after']} approval={ledger['approval_round']} "
              f"session={decision['session']} tasks={done} passes={ledger['converge_passes']} -->")
    return "\n".join([
        f"@copilot continue: run `/speckit-agentic-start{target}` and resume from the gate ledger and the "
        "ticked tasks. Take the next session scope, push after every task, and pause cleanly as the "
        "implement and converge commands describe. Follow the *Implementing an SDD feature* rules in "
        "`.github/copilot-instructions.md`: this session runs without the custom agent.",
        "",
        f"Automatic continuation {decision['session']} of up to {cap} (`SDD_AUTO_CONTINUE`): the previous "
        f"session ended with {done}/{total} tasks done.",
        marker,
    ])


def status_note(enabled_value: str | None, ledger: dict, earlier: list[dict], decision: dict, cap: int = CAP) -> str:
    """The status block's line about continuation, from the sweep's own `decide` result, or ''."""
    if not enabled(enabled_value) or waiting_reason(ledger):
        return ""
    if decision.get("action") == "stop":
        return (f"⏹️ **Automatic continuation stopped**: {decision['reason']}. "
                "Comment `@copilot continue` to go on.")
    if not decision.get("expected"):
        return ""
    used = len(this_approval(ledger, earlier))
    # The renderer can't check the relay token's owner (the sweep does, with the token), so the manual
    # fallback always stays visible.
    return (f"{CONTINUES_MARK}: when the current session ends, the sweep starts the next one "
            f"({used} of up to {cap} automatic sessions used since the approval). If no session starts "
            f"within about {int(NO_START.total_seconds() // 60)} minutes, comment `@copilot continue`.")


def apply_note(status_md: str, note: str) -> str:
    """The gates.py status with the note, in place of its manual pause hint when continuation is on."""
    if not note:
        return status_md
    if note.startswith(CONTINUES_MARK) and MANUAL_HINT in status_md:
        return status_md.replace(MANUAL_HINT, "It should continue automatically (see below).").rstrip() + "\n\n" + note
    return status_md.rstrip() + "\n\n" + note


# --- GitHub I/O -------------------------------------------------------------------

def gh_text(args: list[str], token: str | None = None) -> str:
    env = dict(os.environ, GH_TOKEN=token) if token else None
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8",
                          env=env).stdout


def gh_pages(path: str) -> list:
    return json.loads(gh_text(["api", "--paginate", "--slurp", path]) or "[]")


def ledger_dir(repo: str, number: int) -> str:
    """The pull request's one feature directory (the gates.md it adds or changes), or ''."""
    files = [f.get("filename") or "" for page in gh_pages(f"repos/{repo}/pulls/{number}/files?per_page=100")
             for f in page]
    dirs = sorted({str(Path(name).parent.as_posix()) for name in files if LEDGER_PATH_RE.match(name)})
    return dirs[0] if len(dirs) == 1 else ""


def read_file(repo: str, path: str, ref: str) -> str:
    """A file at `ref`, or '' when it doesn't exist."""
    try:
        return gh_text(["api", f"repos/{repo}/contents/{quote(path)}?ref={ref}",
                        "-H", "Accept: application/vnd.github.raw"])
    except subprocess.CalledProcessError as err:
        if "HTTP 404" in (err.stderr or ""):
            return ""
        raise


def read_ledger(repo: str, directory: str, ref: str) -> dict:
    return parse_ledger(read_file(repo, f"{directory}/gates.md", ref), read_file(repo, f"{directory}/tasks.md", ref),
                        read_file(repo, f"{directory}/questions.md", ref))


def branch_runs(repo: str, branch: str) -> list[dict]:
    pages = gh_pages(f"repos/{repo}/actions/runs?branch={quote(branch, safe='')}&event=dynamic&per_page=100")
    return [run for page in pages for run in page.get("workflow_runs", [])]


def triage_busy_reason(pr: dict) -> str:
    labels = {label.get("name") for label in pr.get("labels") or []}
    return next((f"`{label}` is set" for label in TRIAGE_BUSY_LABELS if label in labels), "")


def pr_skip_reason(repo: str, pr: dict) -> str:
    """Why the pull request itself is ineligible for a relay, or '' when eligible."""
    head = pr.get("head") or {}
    if pr.get("state") != "open" or not (head.get("ref") or "").startswith("copilot/"):
        return "not an open Copilot pull request"
    if (head.get("repo") or {}).get("full_name") != repo:
        return "the branch isn't in this repository"
    if any(label.get("name") == NEEDS_INPUT_LABEL for label in pr.get("labels") or []):
        return "`sdd:needs-input` is set; waiting for a human decision"
    return triage_busy_reason(pr)


def check_pr(repo: str, pr: dict, has_write: Callable[[str], bool], relay_token: str, dry_run: bool,
             now: datetime | None = None) -> tuple[str, str]:
    """Decide one pull request and carry it out. Returns (action, reason) for the sweep's summary."""
    if reason := pr_skip_reason(repo, pr):
        return "skip", reason
    number = int(pr["number"])
    head = pr["head"]
    directory = ledger_dir(repo, number)
    if not directory:
        return "skip", "no single feature ledger in the pull request"
    ledger = read_ledger(repo, directory, head["sha"])
    if waiting_reason(ledger):
        return "skip", waiting_reason(ledger)
    comments = [c for page in gh_pages(f"repos/{repo}/issues/{number}/comments?per_page=100") for c in page]
    trusted = comment_trust(has_write)
    decision = decide(ledger, branch_runs(repo, head["ref"]), relays(comments, trusted),
                      now or datetime.now(timezone.utc))
    if decision["action"] == "relay":
        if not relay_token:
            return "skip", "GH_AW_AGENT_TOKEN isn't available, so the sweep can't post `@copilot continue`"
        args = ["api", "--method", "POST", f"repos/{repo}/issues/{number}/comments",
                "-f", f"body={relay_body(ledger, decision)}"]
        if dry_run:
            print("DRY RUN: gh " + " ".join(args[:4]))
        else:
            # The relay's marker counts only when its sender passes the same trust rule; otherwise every
            # sweep would post "automatic session 1" again.
            try:
                sender = json.loads(gh_text(["api", "user"], token=relay_token)).get("login") or ""
            except (subprocess.CalledProcessError, json.JSONDecodeError):
                sender = ""
            if not sender or not has_write(sender):
                print(f"::warning::PR #{number}: the owner of GH_AW_AGENT_TOKEN ({sender or 'unknown'}) needs write "
                      "access and must not be in GH_AW_GITHUB_BLOCKED_USERS for automatic continuation.")
                return "skip", "the relay token's owner isn't trusted or couldn't be verified; continue manually"
            live = json.loads(gh_text(["api", f"repos/{repo}/pulls/{number}"]))
            if live.get("state") != "open" or (live.get("head") or {}).get("sha") != head["sha"]:
                return "skip", "the pull request closed or its head changed while checking continuation"
            if reason := pr_skip_reason(repo, live):
                return "skip", reason
            gh_text(args, token=relay_token)
    elif decision["action"] == "stop":
        args = [sys.executable, str(Path(__file__).with_name("notify.py")), "continue-stopped", "--number", str(number),
                "--key", decision["key"], "--reason", decision["reason"]]
        if dry_run:
            print("DRY RUN: " + " ".join(args))
        else:
            subprocess.run(args, check=True)
    return decision["action"], decision["reason"]
