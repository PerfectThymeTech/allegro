#!/usr/bin/env python3
"""Author gate for the intake agentic workflows (SDD intake, Assess intake).

The workflows' `roles` check covers only the person who added the ready label.
Agents treat the issue's text, including its comments, as their instructions,
so this gate also checks who wrote them. An agent may start only when the issue
and every comment on it come from an owner, member, or collaborator, or from
this repository's own automation (for example, the feature issue that the
Assessment outcome workflow opens from a human-accepted `go` verdict).

Order of operations:
1. Check the issue's author. If they aren't trusted, remove the ready label and
   ask a maintainer to re-file the request in their own words.
2. Lock the conversation to collaborators, so nobody else can add comments
   while agents work on the issue.
3. With the conversation locked, check every comment. If any comes from
   someone else, remove the label, comment, and unlock the issue again if this
   gate locked it.
4. If Copilot already has an open pull request for the issue, remove the label
   and link it. Otherwise take Copilot off the issue: assigning it starts a
   session only if it isn't assigned yet.

Runs in the workflows' pre-activation job, before any AI. Environment:
GITHUB_EVENT_PATH, GITHUB_REPOSITORY, GITHUB_OUTPUT, GH_TOKEN, ASSIGN_TOKEN (the
token that assigns Copilot), LABEL (the ready label), optional DRY_RUN=1.
Output: allowed=true|false.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
# This repository's own automation: workflows that use GITHUB_TOKEN, and the
# Copilot cloud agent (its comments on issues appear under these logins).
TRUSTED_BOTS = frozenset({"github-actions[bot]", "Copilot", "copilot-swe-agent", "copilot-swe-agent[bot]"})
MARKER = "<!-- sdd-author-gate -->"


def is_trusted(login: str, association: str | None) -> bool:
    return str(association or "NONE").upper() in TRUSTED_ASSOCIATIONS or login in TRUSTED_BOTS


def decide(issue: dict) -> tuple[bool, str]:
    """Whether the issue's author may start an agent, and why."""
    login = (issue.get("user") or {}).get("login") or ""
    association = str(issue.get("author_association") or "NONE").upper()
    if association in TRUSTED_ASSOCIATIONS:
        return True, f"@{login} is {association}"
    if login in TRUSTED_BOTS:
        return True, f"{login} is this repository's automation"
    return False, f"@{login or 'unknown'} is {association}, not an owner, member, or collaborator"


def outside_commenters(comments: list[dict]) -> list[str]:
    """Logins of commenters who aren't trusted, sorted and unique."""
    found = set()
    for comment in comments:
        login = (comment.get("user") or {}).get("login") or "unknown"
        if not is_trusted(login, comment.get("author_association")):
            found.add(login)
    return sorted(found)


def refusal_comment(label: str, login: str) -> str:
    return (
        f"{MARKER}\n"
        f"Thanks for the request{', @' + login if login else ''}. Agents in this repository start only on issues "
        "written by an owner, member, or collaborator, because they treat the issue text as their "
        f"instructions. I removed `{label}`.\n\n"
        "**Maintainers:** to pursue this, open a new issue with the same form, describe the request in "
        "your own words, link this issue for context, and add the label there."
    )


def comments_refusal(label: str, logins: list[str]) -> str:
    names = ", ".join(f"@{login}" for login in logins)
    return (
        f"{MARKER}\n"
        f"This issue has comments from people who aren't owners, members, or collaborators ({names}). "
        "Agents read the whole conversation as their instructions, so they start only when every comment "
        f"comes from the repository's maintainers. I removed `{label}`.\n\n"
        "**Maintainers:** delete those comments and add the label again, or open a new issue that describes "
        "the request in your own words and links this one."
    )


def plan(event: dict, label: str) -> tuple[bool, str, list[list[str]]]:
    """Author decision and the gh commands that carry out a refusal. Pure: no I/O."""
    issue = event.get("issue") or {}
    number = issue.get("number")
    if not number:
        return False, "the event has no issue", []
    allowed, reason = decide(issue)
    if allowed:
        return True, reason, []
    n = str(number)
    login = (issue.get("user") or {}).get("login") or ""
    return False, reason, [
        ["issue", "edit", n, "--repo", "{repo}", "--remove-label", label],
        ["issue", "comment", n, "--repo", "{repo}", "--body", refusal_comment(label, login)],
    ]


def plan_comments(number: int, label: str, comments: list[dict], locked_here: bool) -> tuple[bool, str, list[list[str]]]:
    """Comment decision (made while the conversation is locked). Pure: no I/O."""
    outsiders = outside_commenters(comments)
    if not outsiders:
        return True, f"all {len(comments)} comment(s) come from maintainers or automation", []
    n = str(number)
    commands = [
        ["issue", "edit", n, "--repo", "{repo}", "--remove-label", label],
        ["issue", "comment", n, "--repo", "{repo}", "--body", comments_refusal(label, outsiders)],
    ]
    if locked_here:
        commands.append(["api", "-X", "DELETE", f"repos/{{repo}}/issues/{n}/lock", "--silent"])
    return False, "comments from " + ", ".join(f"@{login}" for login in outsiders), commands


def plan_restart(repo: str, number: int, label: str, pulls: list[dict]) -> tuple[bool, str, list[list[str]]]:
    """Decide from the open pull requests whether Copilot may start on the issue. Pure: no I/O."""
    # The author can be the person who assigned Copilot, so its branch in this repository tells. In a fork, anyone can
    # choose that name.
    own = [pull for pull in pulls if pull["headRefName"].startswith("copilot/") and not pull["isCrossRepository"]]
    pull = next((pull["url"] for pull in own if (
        any(issue["url"].endswith(f"/{repo}/issues/{number}") for issue in pull["closingIssuesReferences"])
        or re.search(rf"(?m)^Refs #{number}\b", pull["body"] or ""))), "")
    if not pull:
        return True, "Copilot has no open pull request for it", []
    n = str(number)
    return False, f"Copilot already has an open pull request: {pull}", [
        ["issue", "edit", n, "--repo", "{repo}", "--remove-label", label],
        ["issue", "comment", n, "--repo", "{repo}", "--body",
         f"Copilot already has an open pull request for this issue: {pull}. I didn't start it again and removed "
         f"`{label}`.\n\n- To go on there, comment `@copilot continue` on the pull request.\n"
         f"- To start over, close the pull request and add `{label}` again."],
    ]


def gh(args: list[str], repo: str, dry_run: bool) -> None:
    args = [part.replace("{repo}", repo) for part in args]
    if dry_run:
        print("DRY RUN: gh " + " ".join(args))
    else:
        subprocess.run(["gh", *args], check=True)


def fetch_comments(repo: str, number: int) -> list[dict]:
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100"],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return [comment for page in json.loads(out or "[]") for comment in page]


def fetch_pulls(repo: str) -> list[dict]:
    out = subprocess.run(["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "1000", "--json",
                          "url,headRefName,isCrossRepository,body,closingIssuesReferences"],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return json.loads(out)


def unassign_copilot(repo: str, number: int) -> None:
    # GitHub ignores a name that it can't remove, such as `Copilot`, so check what's left.
    out = subprocess.run(["gh", "api", "-X", "DELETE", f"repos/{repo}/issues/{number}/assignees",
                          "-f", "assignees[]=copilot-swe-agent[bot]"],
                         check=True, capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "GH_TOKEN": os.environ["ASSIGN_TOKEN"]}).stdout
    if any(assignee["login"] in TRUSTED_BOTS for assignee in json.loads(out)["assignees"]):
        raise SystemExit("::error::Copilot is still assigned, so a new assignment wouldn't start a session. "
                         "Remove Copilot from the issue's assignees and add the label again.")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as fh:
        event = json.load(fh)
    repo = os.environ["GITHUB_REPOSITORY"]
    label = os.environ["LABEL"]
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    allowed, reason, commands = plan(event, label)
    if allowed:
        issue = event["issue"]
        number = int(issue["number"])
        locked_here = not issue.get("locked")
        if locked_here:
            gh(["api", "-X", "PUT", f"repos/{{repo}}/issues/{number}/lock", "--silent"], repo, dry_run)
        allowed, comment_reason, commands = plan_comments(number, label, fetch_comments(repo, number), locked_here)
        reason = f"{reason}; {comment_reason}"
        if allowed:
            allowed, restart_reason, commands = plan_restart(repo, number, label, fetch_pulls(repo))
            reason = f"{reason}; {restart_reason}"
        if allowed and not dry_run:
            unassign_copilot(repo, number)
    print(f"{'Allowed' if allowed else 'Blocked'}: {reason}.")
    for command in commands:
        gh(command, repo, dry_run)
    if not allowed:
        print(f"::notice title=Author gate::Removed {label}: {reason}.")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(f"allowed={'true' if allowed else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())