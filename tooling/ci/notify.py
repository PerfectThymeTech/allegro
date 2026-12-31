#!/usr/bin/env python3
"""Tell people when SDD work starts waiting on them (sdd-gates.yml and the intake workflows).

A pull request has one notice comment with a section for each open item:
questions, an approval, escalated threads, a merge conflict, a failed check in the
merge queue, or a finished draft.
A hint about outdated review automation joins them, but never comes alone.
GitHub notifies people only about new comments, so something new replaces the
comment, and every other change edits it. When nothing is open, the comment is
deleted.

Commands:
  waiting --number N --label LABEL [--requester LOGIN] [--issue N] [--phase LABEL]
          [--awaiting-human --round KEY] [--threads ID,ID] [--needs-info]
      The questions, approval, or escalated review threads that wait on the
      requester and the maintainers, a review that only a person can request
      now (REVIEW_STEP), or an intake's request for more information. A new comment comes for a new question round (KEY identifies
      it, for example the phase and the ledger's round counters) and when
      threads wait and none of them is in the notice yet, unless one of these
      people commented since the last push.
  ready --number N [--requester LOGIN] [--issue N]
      For a pull request that isn't a draft: request reviews from the
      maintainers other than its author who haven't been asked or reviewed
      since it became ready. Runs on every SDD gates run, so a cancelled run
      never loses a request.
      For Copilot's draft whose ledger is ready to merge (PHASE is
      `sdd:review` and `gates.py check --require merge` passes for
      LEDGER_DIR): ask the requester and the maintainers to select **Ready for
      review**, if the evaluated head is still live. PHASE and LEDGER_DIR come from the environment.
  queue --number N
      When the merge queue removed the pull request because of a check: mention
      the requester and the maintainers once per removal, and name the job that
      failed first. The section goes away once the pull request has a new commit,
      is queued again or is no longer open. Reads the live state on every SDD
      gates run, also in the queue, because GitHub can send the event late.
  conflict [--number N | --branch=REF]
      For open pull requests from this repository, also drafts, that
      conflict with their base branch (the one numbered N, those from or
      into the exact branch REF, or all when neither selector is given):
      mention the requester and the maintainers once per conflict, and say how
      to resolve it. While a Copilot session runs, or when automatic
      continuation can go on, write the output `start` instead (pairs of a
      pull request and `sweep` or a handoff key, continuation_wait.py). The
      next scan or SDD gates run after it's resolved removes that section. GitHub doesn't run pull_request
      workflows on a conflicted pull request, so CI and SDD gates stay silent
      until then (sdd-conflicts.yml). Incomplete scans fail with instructions
      for running a full check manually. If GitHub still hasn't computed a
      pull request's mergeability after the last poll, that's only a warning:
      the next push to its head or base branch checks it again. The workflow
      sets SDD_CONFLICT_DEADLINE before checkout to include checkout and push
      settling in the same budget.
  harness [--number N]
      For open, mergeable pull requests from this repository into the default
      branch, drafts excluded, whose merge commit lacks a latest change
      to a workflow that pull request events run from it (HARNESS_WORKFLOWS:
      review triage, the spec-conformance review, the triage sweep): say in the
      notice, if there is one, to update the branch (sdd-conflicts.yml, on
      pushes to the default branch). That mentions nobody. The next SDD gates
      run after the update removes it.
  held --number N --sha SHA [--agent-token true|false]
      After review triage pushed SHA: while it's still the head of the open
      pull request and GitHub holds pull request runs for it (approval
      required), mention the requester and the maintainers once per commit to
      approve them. The merge box counts only those runs, so a dispatched
      rerun can't replace them (sdd-review-triage.md, finish job). With
      `--agent-token false` (GH_AW_AGENT_TOKEN isn't set, so triage pushed
      with GITHUB_TOKEN) and no pull request run at all for SHA (a private
      repository starts none), ask instead for a push or a reopen, and for
      the secret.
  continue-stopped --number N --key KEY --reason TEXT
      Automatic continuation (auto_continue.py, SDD_AUTO_CONTINUE) stopped on
      the pull request: it hit its cap, the last session made no progress, or
      Copilot didn't start a session. Mention the requester and the
      maintainers once per KEY.
  diverted --number N
      After a review triage round that pushed nothing: when threat detection
      flagged triage's patch, gh-aw opens a review pull request (`[review] ...`,
      label `needs-review`) into the pull request's branch instead of pushing,
      while triage's replies still say `Applied in ...`. Mention the requester
      and the maintainers once per such open review pull request.
  denied --number N --file PATH
      After a review triage round: PATH is the agent job's scan of what the
      Copilot CLI denied because nobody can approve it in an unattended run
      (`{"commands": [...], "hosts": [...]}`): a shell command outside
      `tools.bash`, or a URL. Mention the requester and the maintainers with
      the fix, once per command or host on the pull request. Shell built-ins
      and file or text utilities (`cd`, `rm`, ...) only go to the job log:
      they aren't project checks. A refused comment fails with the request's
      method, path, HTTP status, and GitHub's reason, never its body.

Maintainers come from the SDD_MAINTAINERS variable (logins separated by
spaces or commas), or else from the people in .github/CODEOWNERS. Only
comments by github-actions[bot] that carry a marker count as notices.
Environment: GH_TOKEN, GITHUB_REPOSITORY, SDD_MAINTAINERS, and for `ready` the
optional PHASE and LEDGER_DIR.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import quote

CODEOWNERS = Path(".github/CODEOWNERS")
GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
NOTIFIER = "github-actions[bot]"
COMMENT_LIMIT = 60000  # GitHub allows 65536; the rest is for the notice's other sections.
FIXED_THREAD_GUIDANCE = (
    "If it's already fixed, reply `triage: fixed <commit>`. Resolve the thread first only if you've verified the fix; "
    "otherwise leave it open for triage to verify"
)
# SDD gates' job has five minutes; review enrichment must leave time for the waiting post itself.
ENRICH_SECONDS = 60
REVIEW_READ_ERRORS = (subprocess.SubprocessError, OSError, ValueError, LookupError, TypeError, AttributeError)
NOT_PEOPLE = {"copilot", "copilot-swe-agent", "github-actions", "ghost"}
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
MARKER_RE = re.compile(r"<!-- sdd-notify:(?P<kind>\S+)(?P<attrs>(?: [a-z]+=\S*)*) -->")
# A section of the notice comment: its text up to its marker.
SECTION_RE = re.compile(r"(.*?<!-- sdd-notify:(waiting|done|conflict|queue|harness)\b[^>]*-->)\s*", re.S)
SAFE_VALUE_RE = re.compile(r"[^A-Za-z0-9:._|,=+-]")
CLOSES_RE = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)(?:\s*:)?\s+#(\d+)\b", re.I)

PROCESS = "docs/process.md"
ANSWERS = {
    "sdd:specify": ("the clarify questions", "@copilot Q1: B, Q2: yes",
                    f"{PROCESS}#4-clarify-loop-human"),
    "sdd:clarify": ("the clarify questions", "@copilot Q1: B, Q2: yes",
                    f"{PROCESS}#4-clarify-loop-human"),
    "sdd:plan": ("the analyze findings", "@copilot Q1: A, accept Q3: <reason>",
                 f"{PROCESS}#6-analyze-loop-and-approval-human"),
    "sdd:analyze": ("the analyze findings", "@copilot Q1: A, accept Q3: <reason>",
                    f"{PROCESS}#6-analyze-loop-and-approval-human"),
    "sdd:approval": ("the approval question", "@copilot approve",
                     f"{PROCESS}#6-analyze-loop-and-approval-human"),
}
# The approval starts implementation. Only the comment's model picker sets its
# effort (GitHub ignores the effort an API assignment asks for); the model is
# the sdd-developer profile's (tests check that).
HINTS = {
    "sdd:approval": "On GitHub.com, choose Claude Opus 5.6 and High in the comment box's model picker "
                    "before you send it, so implementation runs at high effort",
}
# SDD_INTAKE_ASSIGN=manual: the intake asks a person to assign Copilot with the
# agent, its profile's model (tests check that), and High effort.
AGENT_MODELS = {"sdd-developer": "Claude Opus 5.6", "idea-assessor": "Claude Opus 5.6"}
ASSIGN_DOC = "docs/setup.md#intake-assignment"
ASSESS_ANSWER = ("the assessment's questions or verdict", "@copilot Q1: B, Q2: accept",
                 "docs/assessment.md#4-answer-questions-human-loop")


# --- People -------------------------------------------------------------------

def parse_logins(text: str) -> list[str]:
    """Logins from a list separated by spaces or commas; `@` is optional, teams are skipped."""
    out = []
    for token in re.split(r"[\s,]+", text or ""):
        login = token.strip().lstrip("@")
        if login and LOGIN_RE.match(login):
            out.append(login)
    return out


def codeowners_people(text: str) -> list[str]:
    """People named in a CODEOWNERS file, in order (teams and emails are skipped)."""
    people = []
    for line in (text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        for owner in line.split()[1:]:
            if owner.startswith("@") and "/" not in owner:
                people.append(owner[1:])
    return people


def is_person(login: str) -> bool:
    login = (login or "").strip()
    return bool(login) and not login.endswith("[bot]") and login.lower() not in NOT_PEOPLE


def unique_people(logins) -> list[str]:
    seen, out = set(), []
    for login in logins:
        if is_person(login) and login.lower() not in seen:
            seen.add(login.lower())
            out.append(login)
    return out


def maintainers(variable: str, codeowners: str) -> list[str]:
    return unique_people(parse_logins(variable) or codeowners_people(codeowners))


# --- Markers and rounds -----------------------------------------------------

def clean(value: str) -> str:
    """Marker attribute values keep only safe characters; compare them the same way."""
    return SAFE_VALUE_RE.sub("", value or "")


def marker(kind: str, **attrs: str) -> str:
    extra = "".join(f" {key}={clean(value)}" for key, value in attrs.items() if clean(value))
    return f"<!-- sdd-notify:{kind}{extra} -->"


def earlier(comments: list[dict], kind: str) -> list[dict]:
    """The attributes of every `kind` marker that github-actions[bot] posted."""
    found = []
    for c in comments:
        if (c.get("user") or {}).get("login") != NOTIFIER:
            continue
        for m in MARKER_RE.finditer(c.get("body") or ""):
            if m.group("kind") == kind:
                found.append(dict(pair.split("=", 1) for pair in m.group("attrs").split()))
    return found


def latest(events: list[dict], match: Callable[[dict], bool]) -> str:
    return max((e.get("created_at") or "" for e in events if match(e)), default="")


def read_notice(comments: list[dict]) -> tuple[list[int], dict[str, str]]:
    """The notice comment's IDs (several after a race or from older versions) and its sections, latest text first."""
    ids, sections = [], {}
    for c in comments:
        if (c.get("user") or {}).get("login") == NOTIFIER and (found := SECTION_RE.findall(c.get("body") or "")):
            ids.append(c["id"])
            sections.update({kind: text for text, kind in found})
    return ids, sections


def ready_since(pr: dict, events: list[dict]) -> str:
    """When the pull request last became ready: its latest ready_for_review, or its creation."""
    return latest(events, lambda e: e.get("event") == "ready_for_review") or pr.get("created_at") or ""


def handled_reviewers(events: list[dict], reviews: list[dict], since: str) -> set[str]:
    """People who were asked for a review, or reviewed, since `since`."""
    asked = {((e.get("requested_reviewer") or {}).get("login") or "").lower() for e in events
             if e.get("event") == "review_requested" and (e.get("created_at") or "") >= since}
    reviewed = {((r.get("user") or {}).get("login") or "").lower() for r in reviews
                if (r.get("submitted_at") or "") >= since}
    return (asked | reviewed) - {""}


# --- Messages ------------------------------------------------------------------

def valid_comment_id(value: object) -> bool:
    return type(value) is int and value > 0


def thread_states(repo: str, number: int, threads: list[dict]) -> dict[str, str]:
    """Each thread's state for the notice, by the shared rule; "" is undecided. An unread thread has none."""
    import triage_sweep as sweep

    states = {}
    try:
        if len({thread["id"] for thread in threads}) != len(threads):
            return states
        sweep.verify_review_roots(repo, number, threads)
        decides = sweep.decision_checker(repo)
        for thread in threads:
            found = sweep.finding_state(thread, decides)
            if found.state == "human":
                state = "handoff" if found.reason == "handoff" else ""
            elif found.state == "follow":
                state = ("decided, add `sdd:re-triage` to start triage" if sweep.auto_continue.triage_on_request()
                         else "awaiting triage")
            else:
                state = "decision recorded" if thread["isResolved"] else "resolution pending"
            states[thread["id"]] = state
    except (sweep.PermissionUnavailable, *REVIEW_READ_ERRORS):
        pass  # Malformed data and failed reads cannot establish a current choice.
    return states


def escalation_reason(repo: str, number: int, notified: list[str], threads: list[dict]) -> str:
    """One waiting reason, in gate order, with links to the original review comments."""
    states = thread_states(repo, number, threads)
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    by_id = {}
    root_counts = Counter()
    for thread in threads:
        key = thread.get("id")
        root = (thread.get("comments") or [{}])[0]
        if valid_comment_id(root.get("databaseId")):
            root_counts[root["databaseId"]] += 1
        by_id[key] = (root, thread.get("isResolved")) if key not in by_id else ({}, False)

    count = len(notified)
    lines = [f"{count} escalated review thread{'s' if count != 1 else ''}.", ""]
    needs_help = False
    for position, key in enumerate(notified, 1):
        root, resolved = by_id.get(key, ({}, False))
        root_id = root.get("databaseId")
        target = f"Thread {position}"
        if valid_comment_id(root_id) and root_counts[root_id] == 1:
            target = f"[E{root_id}]({server}/{repo}/pull/{number}#discussion_r{root_id})"
        login = (root.get("author") or {}).get("login")
        if not isinstance(login, str) or not LOGIN_RE.fullmatch(login.removesuffix("[bot]")):
            login = "unknown reviewer"

        state = states.get(key)
        if state == "handoff":
            action = "triage couldn't carry out the decision · its last reply in the thread says what it needs"
            needs_help = True
        elif state:
            action = f"{state} · **No reply needed**"
        else:
            action = "undecided" if state == "" else "check current status"
            if resolved and state == "":
                action = "resolved, still undecided"
            needs_help = True
        lines.append(f"  - {target} · {login} · {action}")
    if needs_help:
        lines += ["", "  To decide, or to change a decision, reply in each thread with "
                  "`triage: apply`, `triage: reject <reason>` or `triage: <instructions>`. "
                  f"{FIXED_THREAD_GUIDANCE}. Ask `triage: explain <question>` for detail without deciding"]
    return "\n".join(lines)


def waiting_reasons(phase: str, awaiting_human: bool, escalated: int, needs_info: bool,
                    docs: str = "", assign: str = "") -> list[str]:
    """Why people are needed. `docs` is the base URL for links into the repository's docs. `assign` is the
    custom agent a person should assign Copilot with (the intake found the issue ready but doesn't assign)."""
    reasons = []
    if assign:
        reasons.append(f"Ready: assign Copilot from the issue (**Assign** → **Copilot**) with the `{assign}` agent, "
                       f"{AGENT_MODELS.get(assign, 'its profile model')}, and High ([how]({docs}{ASSIGN_DOC}))")
    if needs_info:
        reasons.append("The intake's questions in the comment above. Edit the issue to answer them, "
                       "then add the ready label again")
    if awaiting_human:
        what, example, doc = ASSESS_ANSWER if phase.startswith("assess:") else ANSWERS.get(
            phase, ("the agent's questions", "@copilot Q1: B", PROCESS))
        if phase in ("sdd:specify", "sdd:clarify", "sdd:plan", "sdd:analyze"):
            reasons.append(f"{what[0].upper()}{what[1:]} in this pull request. Copy the presentation ID and "
                           f"reply example from the PR status block ([how to answer]({docs}{doc}))")
        else:
            reasons.append(f"{what[0].upper()}{what[1:]} in this pull request. Answer them with one comment, "
                           f"for example `{example}` ([how to answer]({docs}{doc}))")
        if phase in HINTS:
            reasons.append(HINTS[phase])
    if escalated:
        reasons.append(f"{escalated} escalated review thread(s). Open the PR's escalated conversations. "
                       "For an undecided thread, reply inline with "
                       "`triage: apply`, `triage: reject <reason>`, or `triage: <instructions>` "
                       "(`triage: explain <question>` for more detail first). "
                       f"{FIXED_THREAD_GUIDANCE}")
    return reasons


def docs_base(repo: str) -> str:
    """Absolute links: relative links in comments resolve against the comment's page."""
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    return f"{server}/{repo}/blob/HEAD/"


def mention_line(people: list[str]) -> str:
    return " ".join(f"@{p}" for p in people)


def waiting_body(people: list[str], reasons: list[str], label: str, round_key: str = "",
                 threads: list[str] = ()) -> str:
    lines = [f"🔔 {mention_line(people)}: this is waiting on you."]
    lines += [f"- {r}." for r in reasons]
    lines += ["", marker(f"waiting:{label}", round=round_key, threads=",".join(threads))]
    return "\n".join(lines)


SAME_BRANCH = "Work directly on this branch, don't open another pull request."


def done_body(people: list[str]) -> str:
    return "\n".join([f"🔔 {mention_line(people)}: Copilot finished, and every gate in the ledger passed.",
                      "Select **Ready for review** (one tap in GitHub Mobile) to start Copilot code review "
                      "and the spec-conformance review. If CI still fails for this commit, comment "
                      f"`@copilot repair CI. {SAME_BRANCH}` and add a link to the failed job.", "", marker("done")])


def conflict_body(people: list[str], base: str, head_sha: str) -> str:
    return "\n".join([
        f"🔔 {mention_line(people)}: this pull request conflicts with `{base}`, so GitHub doesn't "
        "run its checks (CI and SDD gates) until the conflict is resolved.",
        f"Ask Copilot with one comment: `@copilot merge {base} and resolve the conflicts. {SAME_BRANCH}` "
        "If Copilot is waiting on your answers, add that request to the same comment. Or resolve them yourself.",
        "", marker("conflict", head=head_sha)])


def queue_body(people: list[str], base: str, removed: dict) -> str:
    """`removed` is the removal event of QUEUE_QUERY. Name a job only from the run of a required check. A job that
    collects others fails after the one that caused it."""
    commit, timed_out = removed["beforeCommit"], removed["reason"] == "checks_timed_out"
    failed = [(run["conclusion"] == "CANCELLED", run["completedAt"] or "~", run["name"], run["url"], run["conclusion"], suite)
              for suite in commit["checkSuites"]["nodes"] if any(r["isRequired"] for r in suite["checkRuns"]["nodes"])
              for run in suite["checkRuns"]["nodes"] if not timed_out or run["conclusion"] == "TIMED_OUT"]
    if failed:
        *_, name, url, conclusion, suite = min(failed, key=lambda f: f[:3])
        name, run = one_line(name).replace("`", "'"), suite["workflowRun"]
        problem = {"TIMED_OUT": "timed out", "STARTUP_FAILURE": "failed to start"}.get(conclusion, "failed")
        cause = f"[`{name}`]({url}) {problem}" + (f" ([run]({run['url']}))" if run else "")
        fix = f'the check "{name}", which {problem} in the merge queue ({url})'
    else:
        problem, url = "didn't finish in time" if timed_out else "failed", f"{commit['url']}/checks"
        cause = f"a required check {problem} ([checks]({url}))"
        fix = f"the required check that {problem} in the merge queue ({url})"
    return "\n".join([
        f"🔔 {mention_line(people)}: the merge queue removed this pull request, because {cause}.",
        "If that has nothing to do with this change, select **Merge when ready** again. Otherwise ask Copilot with "
        f"one comment: `@copilot merge {base} and fix {fix}. {SAME_BRANCH}`",
        "", marker("queue", removed=removed["createdAt"])])


def closing_issue(body: str) -> str:
    """The first issue the PR body closes (`Closes #N` or `Closes: #N`), or ''."""
    match = CLOSES_RE.search(body or "")
    return match.group(1) if match else ""


# --- GitHub I/O -------------------------------------------------------------

def gh(*args: str, input_text: str | None = None, timeout: float | None = None) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True,
                          encoding="utf-8", input=input_text, timeout=timeout).stdout


def gh_json(path: str, *, timeout: float | None = None) -> dict:
    return json.loads(gh("api", path, timeout=timeout))


def gh_list(path: str, *, timeout: float | None = None) -> list[dict]:
    out = gh("api", "--paginate", "--slurp", path, timeout=timeout)
    return [item for page in json.loads(out or "[]") for item in page]


def post(repo: str, number: str, body: str, *, timeout: float | None = None) -> str:
    # --include keeps the response's status and headers for api_failure().
    return gh("api", "--method", "POST", f"repos/{repo}/issues/{number}/comments", "-F", "body=@-", "--include",
              input_text=body, timeout=timeout)


def publish(repo: str, number: str, updates: dict[str, str | None], new: bool = False,
            timeout: Callable[[], float | None] = lambda: None) -> None:
    """Set or remove (None) sections of the one notice comment. Something `new` gets a new comment, which
    notifies people, in place of every older one. An edit that another job makes between the read and the delete
    is lost until the next SDD gates run or scan writes its section again."""
    path = f"repos/{repo}/issues/{number}/comments?per_page=100"
    ids, before = read_notice(gh_list(path, timeout=timeout()))
    after = {**updates, **before, **updates} if new else {**before, **updates}
    after = {kind: text for kind, text in after.items() if text}
    if after.keys() == {"harness"}:
        after = {}
    # Conflict scans of different branches can overlap and announce the same conflict. The first notice stays.
    scan = bool(updates.get("conflict"))
    if scan and "conflict" in before or after == before and len(ids) < 2 and not new:
        return
    body, stale = "\n\n".join(after.values()), ids
    if after and (new or not ids):
        reply = post(repo, number, body, timeout=timeout())
        posted = json.loads(reply.replace("\r\n", "\n").partition("\n\n")[2])["id"]
        if not valid_comment_id(posted):
            raise ValueError("no comment ID")
    elif after:
        gh("api", "--method", "PATCH", f"repos/{repo}/issues/comments/{ids[-1]}", "-F", "body=@-",
           input_text=body, timeout=timeout())
        stale = ids[:-1]
    try:
        if scan and any(c["id"] < posted and c["id"] not in ids and "conflict" in read_notice([c])[1]
                        for c in gh_list(path, timeout=timeout())):
            stale = [posted]
            print(f"#{number}: another scan was first; removing the duplicate notice.")
        for comment in stale:
            gh("api", "--method", "DELETE", f"repos/{repo}/issues/comments/{comment}", timeout=timeout())
    except (subprocess.SubprocessError, OSError, ValueError, LookupError, TypeError):
        print(f"::warning::Couldn't remove an outdated notice on #{number}.")


def answered(repo: str, pr: dict, people: list[str]) -> bool:
    """Whether one of `people` had the last word: a comment after the head commit and every other comment."""
    comments = [c for c in gh_list(f"repos/{repo}/issues/{pr['number']}/comments?per_page=100")
                if not MARKER_RE.search(c.get("body") or "")]
    last = max(comments, key=lambda c: c["created_at"], default=None)
    # gh-aw can post with a maintainer's token.
    return (last is not None and last["user"]["login"].lower() in {p.lower() for p in people}
            and "<!-- gh-aw-" not in last["body"]
            and last["created_at"] > gh_json(f"repos/{repo}/commits/{pr['head']['sha']}")["commit"]["committer"]["date"])


TOKEN_RE = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})|(?i:bearer|token)\s+[A-Za-z0-9_.-]{20,}")
# Response headers worth naming: which token permissions the endpoint accepts, and the ID for GitHub support.
FAILURE_HEADERS = ("x-accepted-github-permissions", "x-github-request-id")


def one_line(text: str, limit: int = 200) -> str:
    """Single-line, printable, length-limited text with token-like strings removed, safe in an annotation."""
    text = TOKEN_RE.sub("[redacted]", " ".join(str(text or "").split()))
    text = "".join(c for c in text if c.isprintable()).replace("%", "%25")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def api_failure(err: subprocess.CalledProcessError) -> str:
    """Why a `gh api ... --include` call failed: method, path, HTTP status, GitHub's message, the token
    permissions the endpoint accepts, and the request ID. Never the request body or the full response."""
    cmd = [str(a) for a in (err.cmd or [])]
    method = cmd[cmd.index("--method") + 1] if "--method" in cmd[:-1] else "GET"
    path = next((a for a in cmd[2:] if "/" in a and "=" not in a and not a.startswith("-")), "")
    out, stderr = (err.output or "").replace("\r\n", "\n"), (err.stderr or "").strip()
    status = re.match(r"HTTP/\S+ (\d{3})", out) or re.search(r"\(HTTP (\d{3})\)", stderr)
    head, _, rest = out.partition("\n\n") if out.startswith("HTTP/") else ("", "", out)
    headers = {}
    for line in head.splitlines()[1:]:
        name, sep, value = line.partition(":")
        if sep and name.strip().lower() in FAILURE_HEADERS:
            headers[name.strip().lower()] = value.strip()
    try:
        reply = json.loads(rest) if rest.strip() else {}
    except ValueError:
        reply = {}
    reply = reply if isinstance(reply, dict) else {}
    message = reply.get("message") or ""
    if not message and stderr:
        last = stderr.splitlines()[-1]
        found = re.fullmatch(r"gh: (.*?)(?: \(HTTP \d{3}\))?", last)
        message = found.group(1) if found else last
    text = f"{method} {path or '(no path)'} failed"
    text += f": HTTP {status.group(1)}" if status else f" (exit {err.returncode})"
    if message:
        text += f" {one_line(message)}"
    if headers.get("x-accepted-github-permissions"):
        text += f". The endpoint accepts these token permissions: {one_line(headers['x-accepted-github-permissions'])}"
    if reply.get("documentation_url"):
        text += f". Docs: {one_line(reply['documentation_url'])}"
    if headers.get("x-github-request-id"):
        text += f". Request ID: {one_line(headers['x-github-request-id'], 64)}"
    return text + "."


def load_maintainers() -> list[str]:
    text = CODEOWNERS.read_text(encoding="utf-8") if CODEOWNERS.exists() else ""
    return maintainers(os.environ.get("SDD_MAINTAINERS", ""), text)


def requester_of(repo: str, args: argparse.Namespace | ConflictState, *, timeout: float | None = None) -> str:
    """The issue's author when --issue is given and readable, else --requester."""
    if args.issue:
        try:
            issue = gh_json(f"repos/{repo}/issues/{args.issue}", timeout=timeout)
            login = issue.get("user", {}).get("login")
            if isinstance(login, str) and login.strip():
                return login
        except (subprocess.CalledProcessError, ValueError, AttributeError):
            print(f"::warning::Couldn't read issue #{args.issue}; using --requester instead.")
    return args.requester


def recipients(repo: str, pr: dict) -> list[str]:
    who = argparse.Namespace(issue=closing_issue(pr.get("body") or ""), requester=(pr.get("user") or {}).get("login", ""))
    people = unique_people([requester_of(repo, who), *load_maintainers()])
    if not people:
        print("::warning::No one to notify: set the SDD_MAINTAINERS variable or list people in .github/CODEOWNERS.")
    return people


# --- Commands -----------------------------------------------------------------

def conflict_resolved(pr: dict) -> dict[str, None]:
    return {"conflict": None} if pr.get("mergeable") is True else {}


def cmd_waiting(repo: str, args: argparse.Namespace) -> int:
    threads = [t for t in (args.threads or "").split(",") if t]
    escalated = len(threads) or args.escalated
    reasons = waiting_reasons(args.phase or "", args.awaiting_human, escalated, args.needs_info,
                              docs_base(repo), args.assign)
    if review := os.environ.get("REVIEW_STEP"):  # From code_review.py, only while no review thread is open.
        reasons.insert(0, review)
    on_issue = args.needs_info or bool(args.assign)  # An intake runs once per round.
    pr = {} if on_issue else gh_json(f"repos/{repo}/pulls/{args.number}")
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100")
    sections = read_notice(comments)[1]
    updated = harness_updated(repo, pr, sections.get("harness", ""))
    if not reasons:
        publish(repo, args.number, {"waiting": None, **updated, **conflict_resolved(pr)})
        print("Nothing is waiting on a person.")
        return 0
    notice = MARKER_RE.search(sections.get("waiting", ""))
    prior = dict(pair.split("=", 1) for pair in notice["attrs"].split()) if notice else {}
    waiting, known = {clean(t) for t in threads}, set(filter(None, prior.get("threads", "").split(",")))
    asked = clean(args.round) == prior.get("round", "")
    if notice and not on_issue and asked and waiting == known:
        publish(repo, args.number, {**updated, **conflict_resolved(pr)})
        print("The notice already says so.")
        return 0
    people = unique_people([requester_of(repo, args), *load_maintainers()])
    if not people:
        print("::warning::No one to notify: set the SDD_MAINTAINERS variable or list people in .github/CODEOWNERS.")
        return 0
    new = not notice or on_issue or (args.awaiting_human and not asked) or bool(waiting) and not waiting & known
    if new and not on_issue and answered(repo, pr, people):
        if not notice:
            print("No new notice: a person already answered.")
            return 0
        new = False
    body = waiting_body(people, reasons, args.label, args.round, threads)
    if threads:
        import triage_sweep as sweep

        # Only the last reason (escalations) is optional to enrich. Never retry or delay a due post:
        # one deadline bounds every enrichment read, and an expired read falls back to inline guidance.
        try:
            number = int(args.number)
            with sweep.read_deadline(ENRICH_SECONDS):
                reviews = sweep.fetch_threads(repo, number)
                reason = escalation_reason(repo, number, threads, reviews)
            enriched = waiting_body(people, [*reasons[:-1], reason], args.label, args.round, threads)
            if len(enriched.encode()) <= COMMENT_LIMIT:
                body = enriched
        except REVIEW_READ_ERRORS:
            print("::warning::Review details unavailable; sending inline guidance.")
        pr = gh_json(f"repos/{repo}/pulls/{args.number}")  # A conflict can have appeared during these reads.
    publish(repo, args.number, {"waiting": body, **updated, **conflict_resolved(pr)}, new)
    print(f"Notified {', '.join(people)}." if new else "Updated the notice.")
    return 0


# The last of these events tells whether a removal still stands. One page of checks is enough: only failed ones count.
QUEUE_QUERY = """query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    state
    timelineItems(last: 1, itemTypes: [REMOVED_FROM_MERGE_QUEUE_EVENT, ADDED_TO_MERGE_QUEUE_EVENT, PULL_REQUEST_COMMIT,
                                       HEAD_REF_FORCE_PUSHED_EVENT]) {
      nodes { ... on RemovedFromMergeQueueEvent {
        createdAt reason
        beforeCommit { url checkSuites(first: 50) { nodes {
          workflowRun { url }
          checkRuns(first: 50, filterBy: {checkType: LATEST, conclusions: [FAILURE, TIMED_OUT, STARTUP_FAILURE, CANCELLED]}) {
            nodes { name conclusion completedAt url isRequired(pullRequestNumber: $number) }
          }
        } } }
      } }
    }
  } }
}"""


def cmd_queue(repo: str, args: argparse.Namespace) -> int:
    owner, name = repo.split("/", 1)
    pr = json.loads(gh("api", "graphql", "-F", f"owner={owner}", "-F", f"name={name}", "-F", f"number={args.number}",
                       "-f", f"query={QUEUE_QUERY}"))["data"]["repository"]["pullRequest"]
    removed = (pr["timelineItems"]["nodes"] or [{}])[-1]
    if pr["state"] != "OPEN" or removed.get("reason") not in ("failed_checks", "checks_timed_out"):
        publish(repo, args.number, {"queue": None})
        print("No failed check in the merge queue waits on a person.")
        return 0
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100")
    if marker("queue", removed=removed["createdAt"]) in read_notice(comments)[1].get("queue", ""):
        print("The notice already says so.")
        return 0
    live = gh_json(f"repos/{repo}/pulls/{args.number}")
    if people := recipients(repo, live):
        publish(repo, args.number, {"queue": queue_body(people, live["base"]["ref"], removed)}, new=True)
        print(f"Told {', '.join(people)} that the merge queue removed the pull request.")
    return 0


def merge_ready(ledger_dir: str) -> bool:
    """Whether the ledger passes the merge check: every gate, every task, no open question."""
    if not ledger_dir:
        return False
    proc = subprocess.run([sys.executable, str(GATES), "check", "--feature-dir", ledger_dir, "--require", "merge"],
                          capture_output=True, text=True, encoding="utf-8")
    return proc.returncode == 0


def cmd_ready(repo: str, args: argparse.Namespace) -> int:
    pr = known_mergeability(repo, args.number)
    if pr.get("state") != "open":
        print("The pull request isn't open.")
        return 0
    author, team, text, new = (pr.get("user") or {}).get("login", ""), load_maintainers(), "", False
    if not pr.get("draft"):
        events = gh_list(f"repos/{repo}/issues/{args.number}/events?per_page=100")
        handled = handled_reviewers(events, gh_list(f"repos/{repo}/pulls/{args.number}/reviews?per_page=100"),
                                    ready_since(pr, events))
        reviewers = [m for m in team if m.lower() != author.lower() and m.lower() not in handled]
        if reviewers:
            try:
                gh("pr", "edit", args.number, "--repo", repo, "--add-reviewer", ",".join(reviewers))
                print(f"Requested reviews from {', '.join(reviewers)}.")
            except subprocess.CalledProcessError as err:
                print(f"::warning::Couldn't request reviews from {', '.join(reviewers)}: {err.stderr.strip()}")
    elif (((pr.get("head") or {}).get("ref") or "").startswith("copilot/") and os.environ.get("PHASE") == "sdd:review"
            and merge_ready(os.environ.get("LEDGER_DIR", ""))):
        args.requester = args.requester or author
        people = unique_people([requester_of(repo, args), *team])
        text = read_notice(gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100"))[1].get("done", "")
        if people and not text:
            head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True, encoding="utf-8").strip()
            live = gh_json(f"repos/{repo}/pulls/{args.number}")
            new = (live.get("state") == "open" and bool(live.get("draft")) and live["head"]["sha"] == head
                   and not answered(repo, pr, people))
            if new:
                text = done_body(people)
            print(f"Asked {', '.join(people)} to mark the draft ready." if new
                  else "No new notice: the pull request changed or a person answered.")
    publish(repo, args.number, {"done": text, **conflict_resolved(pr)}, new)
    return 0


def known_mergeability(repo: str, number: str, tries: int = 6, wait: float = 5.0) -> dict:
    """The pull request once GitHub knows whether it merges cleanly: it computes
    that in the background after a push, and reports `mergeable: null` until then."""
    pr = gh_json(f"repos/{repo}/pulls/{number}")
    for _ in range(tries - 1):
        if pr.get("mergeable") is not None or pr.get("state") != "open":
            break
        time.sleep(wait)
        pr = gh_json(f"repos/{repo}/pulls/{number}")
    return pr


REPO_NAME = re.compile(r"[\w-]+/(?!\.{1,2}$)[\w.-]+", re.ASCII)


def valid_branch_ref(ref: object) -> bool:
    """Validate the short name as data under refs/heads/, not a revision expression."""
    return (isinstance(ref, str) and bool(ref) and not ref.endswith(".")
            and ".." not in ref and "@{" not in ref
            and not re.search(r"[\x00-\x20\x7f\ud800-\udfff~^:?*\[\\]", ref)
            and all(part and not part.startswith(".") and not part.endswith(".lock") for part in ref.split("/")))


def conflict_eligible(repo: str, pr: dict, branch: str | None) -> bool | None:
    """Only explicit exclusions can skip a PR without a fresh read."""
    if pr.get("state") == "closed":
        return False
    head = pr.get("head")
    source = head.get("repo") if isinstance(head, dict) else None
    name = source.get("full_name") if isinstance(source, dict) else None
    if not isinstance(name, str) or not REPO_NAME.fullmatch(name):
        return None
    if name.lower() != repo.lower():
        return False
    if branch is not None:
        base = pr.get("base")
        head_ref = head.get("ref")
        base_ref = base.get("ref") if isinstance(base, dict) else None
        if not valid_branch_ref(head_ref) or not valid_branch_ref(base_ref):
            return None
        if branch not in (head_ref, base_ref):
            return False
    return True if pr.get("state") == "open" else None


def readable_comment(comment: dict) -> bool:
    user = comment.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    return (isinstance(login, str) and bool(login.strip())
            and isinstance(comment.get("created_at"), str) and bool(comment["created_at"].strip())
            and isinstance(comment.get("body"), str))


class ConflictState(NamedTuple):
    head_ref: str
    head_sha: str
    base_ref: str
    base_sha: str
    issue: str
    requester: str


class ConflictScan:
    """One budget for discovery, shared polling rounds and publication."""

    NOTICE_RESERVE_SECONDS = 15

    def __init__(self, repo: str, branch: str | None = None):
        self.repo = repo
        self.branch = branch
        self.deadline = time.monotonic() + 480
        self.failed = False
        self.team = None
        self.pending: dict[str, int] = {}  # PR number → publication preparations
        self.unknown: set[str] = set()  # PR numbers whose last read found no mergeability yet
        self.start: list[str] = []  # what the workflow starts instead of a notice

    def remaining(self) -> float:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise subprocess.TimeoutExpired("gh", 0)
        return left

    def incomplete(self, stage: str, number: str = "") -> None:
        self.failed = True
        target = f" for #{number}" if number else ""
        print(f"::warning::Incomplete conflict scan: {stage}{target}.")

    def unresolved(self, stage: str, number: str) -> None:
        if number in self.unknown:
            print(f"::warning::GitHub hasn't computed yet whether #{number} can be merged. "
                  "The next push to its head or base branch checks it again.")
        else:
            self.incomplete(stage, number)

    def pages(self, path: str) -> tuple[list[dict], bool]:
        """Keep usable discovery rows, but never trust a partial notice history."""
        complete = True
        try:
            raw = gh("api", "--paginate", "--slurp", path, timeout=self.remaining())
        except subprocess.CalledProcessError as err:
            raw, complete = err.stdout or "", False
        pages = json.loads(raw)
        if not isinstance(pages, list) or not pages:
            return [], False
        rows = []
        for page in pages:
            if not isinstance(page, list):
                complete = False
                continue
            for row in page:
                if isinstance(row, dict):
                    rows.append(row)
                else:
                    complete = False
        return rows, complete

    def discover(self, path: str, stage: str = "discovery") -> None:
        for _ in range(2):
            try:
                rows, complete = self.pages(path)
            except (OSError, ValueError):
                continue
            for pr in rows:
                number = pr.get("number")
                if type(number) is not int or number <= 0:
                    complete = False
                elif conflict_eligible(self.repo, pr, self.branch) is not False:
                    self.pending[str(number)] = 0
            if complete:
                return
        self.incomplete(stage)

    def current(self, number: str) -> ConflictState | bool | None:
        """None means definitively excluded, False clean. Inconclusive reads must not resolve a poll."""
        self.unknown.discard(number)
        pr = gh_json(f"repos/{self.repo}/pulls/{number}", timeout=self.remaining())
        if not isinstance(pr, dict) or type(pr.get("number")) is not int or str(pr["number"]) != number:
            raise ValueError
        eligible = conflict_eligible(self.repo, pr, self.branch)
        if eligible is False:
            return None
        if eligible is None:
            raise ValueError
        state = pr.get("mergeable_state")
        if pr.get("mergeable") is True and state in ("clean", "blocked", "behind", "unstable", "has_hooks"):
            return False
        if "mergeable" in pr and pr["mergeable"] is None and state == "unknown":
            self.unknown.add(number)
            raise ValueError
        if pr.get("mergeable") is not False or state != "dirty":
            raise ValueError
        head, base = pr["head"], pr.get("base")
        for revision in (head, base):
            if (not isinstance(revision, dict) or not valid_branch_ref(revision.get("ref"))
                    or not isinstance(revision.get("sha"), str) or not re.fullmatch(r"[0-9a-f]{40}", revision["sha"])):
                raise ValueError
        author = (pr.get("user") or {}).get("login", "")
        if not isinstance(author, str) or not author.strip() or "body" not in pr:
            raise ValueError
        if pr["body"] is not None and not isinstance(pr["body"], str):
            raise ValueError
        self.pr = pr
        return ConflictState(head["ref"], head["sha"], base["ref"], base["sha"],
                             closing_issue(pr["body"] or ""), author)

    def following(self) -> str | None:
        """A failed read never holds back a notice."""
        import continuation_wait  # here: some workflows check out only this file

        try:
            return continuation_wait.during_conflict(self.repo, self.pr, self.deadline - self.NOTICE_RESERVE_SECONDS)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError, LookupError, TypeError) as err:
            print(f"::warning::Couldn't check whether Copilot works on #{self.pr['number']} or continues: {err}")
            return None

    def poll(self, number: str) -> bool:
        """Retry unresolved reads and changed preparations, never an attempted write."""
        try:
            conflict = self.current(number)
        except (subprocess.CalledProcessError, OSError, ValueError, TypeError, AttributeError):
            return False
        if conflict is False:
            # A leftover section would hide the next conflict: a push to the base starts no SDD gates here.
            try:
                publish(self.repo, number, {"conflict": None}, timeout=self.remaining)
            except (subprocess.CalledProcessError, OSError, ValueError, TypeError, AttributeError):
                self.incomplete("outdated notice", number)
        if not conflict:
            return True
        self.pending[number] += 1
        stage = "notice history"
        try:
            comments, complete = self.pages(f"repos/{self.repo}/issues/{number}/comments?per_page=100")
            if not complete or not all(map(readable_comment, comments)):
                raise ValueError
            if (following := self.following()) is not None:
                self.start += [f"{number}={following}"] if following else []
                print(f"#{number}: no notice, because Copilot works on the branch or continues soon.")
                return True
            if "conflict" in read_notice(comments)[1]:
                print(f"#{number}: already notified about this conflict.")
                return True
            stage = "recipients"
            if self.team is None:
                self.team = load_maintainers()
            people = unique_people([requester_of(self.repo, conflict, timeout=self.remaining()), *self.team])
            if not people:
                raise ValueError
            body = conflict_body(people, conflict.base_ref, conflict.head_sha)
        except (subprocess.CalledProcessError, OSError, ValueError, TypeError, AttributeError):
            self.incomplete(stage, number)
            return True

        try:
            latest = self.current(number)
            if not latest:
                return True
            if latest != conflict:
                raise ValueError
        except (subprocess.CalledProcessError, OSError, ValueError, TypeError, AttributeError):
            if self.pending[number] < 2:
                return False
            self.unresolved("final validation", number)
            return True

        try:
            publish(self.repo, number, {"conflict": body}, new=True, timeout=self.remaining)
            print(f"#{number}: posted conflict notice.")
        except (subprocess.CalledProcessError, OSError, ValueError, LookupError, TypeError, AttributeError):
            self.incomplete("publication", number)
        return True

    def run(self, number: str | None) -> int:
        try:
            if "SDD_CONFLICT_DEADLINE" in os.environ:
                try:
                    cutoff = float(os.environ["SDD_CONFLICT_DEADLINE"])
                except ValueError:
                    cutoff = 0
                if not 0 < cutoff <= self.deadline:
                    raise subprocess.TimeoutExpired("invalid conflict deadline", 0)
                self.deadline = cutoff
                # GitHub recomputes mergeability in the background after a push.
                if os.environ.get("GITHUB_EVENT_NAME") == "push":
                    if self.remaining() <= 15:
                        raise subprocess.TimeoutExpired("push settling", 0)
                    time.sleep(15)
            if (not REPO_NAME.fullmatch(self.repo)
                    or (number is not None and not re.fullmatch(r"[1-9][0-9]*", number))
                    or (self.branch is not None and not valid_branch_ref(self.branch))):
                self.incomplete("invalid scan scope")
            elif number is not None:
                self.pending[number] = 0
            elif self.branch is not None:
                owner = self.repo.split("/", 1)[0]
                pulls = f"repos/{self.repo}/pulls?state=open"
                head = quote(f"{owner}:{self.branch}", safe="")
                self.discover(f"{pulls}&head={head}&per_page=100", "head discovery")
                self.discover(f"{pulls}&base={quote(self.branch, safe='')}&per_page=100", "base discovery")
            else:
                self.discover(f"repos/{self.repo}/pulls?state=open&per_page=100")
            for attempt in range(6):
                for candidate in list(self.pending):
                    if self.poll(candidate):
                        del self.pending[candidate]
                if not self.pending or attempt == 5:
                    break
                if self.remaining() <= 5:
                    if not self.unknown.issuperset(self.pending):
                        self.incomplete("deadline too close for another polling round")
                    break
                time.sleep(5)
            for candidate in self.pending:
                self.unresolved("PR read or mergeability", candidate)
        except subprocess.TimeoutExpired:
            self.incomplete("deadline exhausted")
            for candidate in self.pending:
                self.incomplete("unfinished check", candidate)
        if self.failed:
            print("::error::Retry via Actions → SDD conflicts → Run workflow on the default branch.")
            return 1
        return 0


def cmd_conflict(repo: str, args: argparse.Namespace) -> int:
    scan = ConflictScan(repo, args.branch)
    code = scan.run(args.number)
    if scan.start and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"start={' '.join(scan.start)}\n")
    return code


# --- Older review automation (`harness`) ---------------------------------------

# Workflows that pull request events run from the pull request's merge commit.
# GitHub rebuilds it when the pull request's head changes, but not reliably when
# the base branch moves (#63 kept a five-hour-old one through two merges), so a
# change to one of them may reach a pull request only after its branch is
# updated. The check reads the actual merge commit, so a rebuilt one counts. (SDD gates takes its scripts from the default
# branch, so its fixes reach every pull request at once.)
HARNESS_WORKFLOWS = (
    ".github/workflows/sdd-review-triage.lock.yml",
    ".github/workflows/sdd-spec-review.lock.yml",
    ".github/workflows/sdd-triage-sweep.yml",
)


def harness_text(base: str, changes: list[str]) -> str:
    commits = ", ".join(f"`{sha[:7]}`" for sha in changes)
    return "\n".join([
        f"ℹ️ This pull request still runs an older copy of the review automation, without {commits} from `{base}`. "
        f"Select **Update branch**, or merge `{base}` into the branch.",
        "", marker("harness", sha=",".join(changes))])


def harness_updated(repo: str, pr: dict, section: str) -> dict[str, None]:
    """Removes the hint once the branch contains every change it names. A failed read keeps it."""
    if not (named := MARKER_RE.search(section)):
        return {}
    changes = named["attrs"].partition("sha=")[2].split(",")
    try:
        current = all(compare_status(repo, sha, pr["head"]["sha"]) in ("ahead", "identical") for sha in changes)
    except REVIEW_READ_ERRORS:
        print("::warning::Review automation comparison unavailable; keeping the existing hint.")
        return {}
    return {"harness": None} if current else {}


def compare_status(repo: str, base: str, head: str) -> str:
    return gh_json(f"repos/{repo}/compare/{base}...{head}?per_page=1")["status"]


def latest_harness_changes(repo: str, base: str) -> list[str]:
    """Latest watched changes, omitting ancestors already covered by another watched change."""
    changes: dict[str, None] = {}
    for path in HARNESS_WORKFLOWS:
        commits = json.loads(gh("api", f"repos/{repo}/commits?sha={base}&path={path}&per_page=1") or "[]")
        if commits:
            changes[commits[0]["sha"]] = None
    # Commit dates do not imply ancestry. Diverged changes must both be checked.
    superseded = set()
    for first, second in combinations(changes, 2):
        status = compare_status(repo, first, second)
        if status == "ahead":
            superseded.add(first)
        elif status == "behind":
            superseded.add(second)
    return [sha for sha in changes if sha not in superseded]


def missing_harness_changes(repo: str, number: str, changes: list[str]) -> list[str] | None:
    """Which changes the pull request's merge commit lacks; None on a merge-ref HTTP 404."""
    try:
        merge = gh_json(f"repos/{repo}/git/ref/pull/{number}/merge")["object"]["sha"]
    except subprocess.CalledProcessError as err:
        if re.fullmatch(r"gh: [^\r\n]* \(HTTP 404\)", (err.stderr or "").strip()):
            return None
        raise
    return [sha for sha in changes if compare_status(repo, sha, merge) in ("behind", "diverged")]


def cmd_harness(repo: str, args: argparse.Namespace) -> int:
    """Say in the notice of each pull request that still runs an older copy of the automation to update it."""
    base = gh_json(f"repos/{repo}").get("default_branch") or "main"
    changes = latest_harness_changes(repo, base)
    if not changes:
        print("No change to the review automation found.")
        return 0
    if args.number:
        numbers = [args.number]
    else:
        numbers = [str(p["number"]) for p in gh_list(f"repos/{repo}/pulls?state=open&base={base}&per_page=100")
                   if ((p.get("head") or {}).get("repo") or {}).get("full_name") == repo and not p.get("draft")]
    failed = []
    for number in numbers:
        try:
            pr = known_mergeability(repo, number)
            head = pr.get("head") or {}
            if (pr.get("state") != "open" or pr.get("draft") or (head.get("repo") or {}).get("full_name") != repo
                    or (pr.get("base") or {}).get("ref") != base):
                print(f"#{number}: not an open, ready pull request from this repository into {base}; skipped.")
                continue
            if pr.get("mergeable") is not True:
                # A conflict gets its own notice (conflict), and an unknown state is checked on the next push.
                print(f"#{number}: mergeability is {pr.get('mergeable_state') or 'unknown'}; skipped.")
                continue
            ids, sections = read_notice(gh_list(f"repos/{repo}/issues/{number}/comments?per_page=100"))
            if not sections.keys() - {"harness"}:
                if ids:  # Up to 2.1.0, the hint was a comment of its own.
                    publish(repo, number, {"harness": None})
                print(f"#{number}: has no notice that the hint could join.")
                continue
            missing = missing_harness_changes(repo, number, changes)
            if missing is None:
                print(f"#{number}: has no merge commit.")
                continue
            publish(repo, number, {"harness": harness_text(base, missing) if missing else None})
        except subprocess.CalledProcessError as err:
            print(f"::warning::Couldn't check or comment on #{number}: {(err.stderr or '').strip()}")
            failed.append(number)
            continue
        print(f"#{number}: lacks {', '.join(sha[:7] for sha in missing) or 'no change to the review automation'}.")
    return 1 if failed else 0



def held_body(people: list[str], sha: str, runs: list[dict]) -> str:
    names = ", ".join(f"[{r.get('name') or r.get('id')}]({r.get('html_url')})" for r in runs)
    return "\n".join([
        f"🔔 {mention_line(people)}: GitHub holds the checks that review triage's push `{sha[:7]}` started "
        f"({names}) until someone with write access approves them, and the merge box counts only those runs.",
        "Select **Approve workflows to run** in the merge box. If it isn't offered, close and reopen the pull "
        "request, or push a commit, to start them again.", "", marker("held", head=sha)])


def unstarted_body(people: list[str], sha: str, docs: str) -> str:
    return "\n".join([
        f"🔔 {mention_line(people)}: review triage pushed `{sha[:7]}` with `GITHUB_TOKEN` because the "
        "`GH_AW_AGENT_TOKEN` secret isn't set, and that push started no pull request checks. The round's last job "
        "dispatches `CI` and `SDD gates` on it when it can (see its run), so their results show in the **Actions** "
        "tab, but the merge box counts only the pull request's own runs.",
        "Close and reopen the pull request, or push a commit, to start them. Set `GH_AW_AGENT_TOKEN` "
        f"([setup]({docs}docs/setup.md#secrets-for-the-agentic-workflows)) so triage's pushes start checks like "
        "a person's.", "", marker("held", head=sha)])


def _own_runs(repo: str, path: str) -> list[dict]:
    return [r for r in gh_json(path).get("workflow_runs", [])
            if ((r.get("head_repository") or {}).get("full_name") or "") == repo]


def cmd_held(repo: str, args: argparse.Namespace) -> int:
    """Mention people once per pushed commit whose pull request runs wait for approval, or, when triage
    pushed with GITHUB_TOKEN, never started."""
    pr = gh_json(f"repos/{repo}/pulls/{args.number}")
    if pr.get("state") != "open" or (pr.get("head") or {}).get("sha") != args.sha:
        print(f"#{args.number} isn't open at {args.sha[:7]} anymore; nothing to check.")
        return 0
    runs = _own_runs(repo, f"repos/{repo}/actions/runs?head_sha={args.sha}&event=pull_request"
                           "&status=action_required&per_page=100")
    unstarted = (not runs and args.agent_token == "false"
                 and not _own_runs(repo, f"repos/{repo}/actions/runs?head_sha={args.sha}&event=pull_request"
                                         "&per_page=100"))
    if not runs and not unstarted:
        print(f"No pull request run for {args.sha[:7]} waits for approval.")
        return 0
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100")
    if clean(args.sha) in {p.get("head") for p in earlier(comments, "held")}:
        print(f"Already asked to approve the runs for {args.sha[:7]}.")
        return 0
    if not (people := recipients(repo, pr)):
        return 0
    post(repo, args.number, unstarted_body(people, args.sha, docs_base(repo)) if unstarted
         else held_body(people, args.sha, runs))
    print(f"Asked {', '.join(people)} to " + (f"start the checks for {args.sha[:7]}." if unstarted
                                              else f"approve {len(runs)} held run(s) for {args.sha[:7]}."))
    return 0



def continue_stopped_body(people: list[str], reason: str, key: str) -> str:
    return "\n".join([
        f"🔔 {mention_line(people)}: automatic continuation stopped: {reason}.",
        "Check the latest session and the status block, then comment `@copilot continue` to go on. After a "
        "session that ticks tasks, automatic continuation picks up again until its cap.", "",
        marker("continue-stopped", key=key)])


def cmd_continue_stopped(repo: str, args: argparse.Namespace) -> int:
    """Mention people once per stop of automatic continuation."""
    pr = gh_json(f"repos/{repo}/pulls/{args.number}")
    if pr.get("state") != "open":
        print(f"#{args.number} isn't open; nothing to report.")
        return 0
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100")
    if clean(args.key) in {p.get("key") for p in earlier(comments, "continue-stopped")}:
        print(f"Already reported this stop ({args.key}).")
        return 0
    if not (people := recipients(repo, pr)):
        return 0
    post(repo, args.number, continue_stopped_body(people, args.reason, args.key))
    print(f"Told {', '.join(people)} that automatic continuation stopped ({args.key}).")
    return 0


REVIEW_LABEL = "needs-review"


def diverted_body(people: list[str], reviews: list[dict]) -> str:
    links = ", ".join(f"#{r['number']}" for r in reviews)
    return "\n".join([
        f"🔔 {mention_line(people)}: review triage's fixes weren't pushed to this branch. Threat detection "
        f"flagged the patch, so gh-aw opened {links} into this branch for a person to review instead.",
        "Replies from review triage that say `Applied in ...` describe changes that are only there, and the "
        "threads they answer stay open. Review the changes: merge the review pull request into this branch if "
        "they're right, or close it and answer the threads again with `triage:`.", "",
        *(marker("diverted", review=str(r["number"])) for r in reviews)])


def cmd_diverted(repo: str, args: argparse.Namespace) -> int:
    """Announce gh-aw's review pull requests into this pull request's branch once each."""
    pr = gh_json(f"repos/{repo}/pulls/{args.number}")
    head_ref = (pr.get("head") or {}).get("ref") or ""
    if pr.get("state") != "open" or not head_ref:
        print(f"#{args.number} isn't open; nothing to check.")
        return 0
    reviews = [p for p in gh_list(f"repos/{repo}/pulls?state=open&base={quote(head_ref, safe='')}&per_page=100")
               if (p.get("title") or "").startswith("[review] ")
               and any(label.get("name") == REVIEW_LABEL for label in p.get("labels") or [])]
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100") if reviews else []
    announced = {p.get("review") for p in earlier(comments, "diverted")}
    new = [r for r in reviews if clean(str(r["number"])) not in announced]
    if not new:
        print("No new review pull request into this branch.")
        return 0
    if not (people := recipients(repo, pr)):
        return 0
    post(repo, args.number, diverted_body(people, new))
    print(f"Told {', '.join(people)} about " + ", ".join(f"#{r['number']}" for r in new) + ".")
    return 0


TRIAGE_WORKFLOW = ".github/workflows/sdd-review-triage.md"
TRIAGE_ACCESS_DOC = "docs/setup.md#let-review-triage-run-your-checks-and-read-sources"
DENIED_COMMAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
DENIED_HOST_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+$")
# Commands to replace rather than allow: web access goes through web-fetch, and the sandbox has no GitHub token.
FETCH_COMMANDS = {"curl", "wget"}
NO_TOKEN_COMMANDS = {"gh"}
# Shell built-ins and file or text utilities. The CLI names them when it denies a compound command
# (`cd dir && ...`) or a cleanup step (#148). They aren't project checks, and triage has its own file
# tools, so the notice never suggests allowing them; the job log still lists them.
NOT_CHECKS = frozenset(
    "alias awk base64 basename cat cd chmod chown cmp column comm command cp cut date df diff dirname dirs du "
    "echo egrep env eval exec exit export false fgrep file find fold grep gunzip gzip head hexdump id kill less "
    "ln ls md5sum mkdir more mv nl nohup od paste popd printf ps pushd pwd read readlink realpath rev rg rm "
    "rmdir sed seq set sha1sum sha256sum sleep sort source stat strings tail tar tee test time timeout touch "
    "tr trap tree true type umask uname uniq unset unzip wait wc which whoami xargs xxd yes zip".split())


def denied_items(data: dict) -> tuple[list[str], list[str], list[str]]:
    """The valid command names to announce, the hosts, and the commands that aren't project checks
    (NOT_CHECKS), in order, at most 10 each."""
    commands = [c for c in data.get("commands") or [] if isinstance(c, str) and DENIED_COMMAND_RE.match(c)]
    hosts = [h for h in data.get("hosts") or [] if isinstance(h, str) and DENIED_HOST_RE.match(h)]
    commands = list(dict.fromkeys(commands))
    others = [c for c in commands if c in NOT_CHECKS]
    commands = [c for c in commands if c not in NOT_CHECKS]
    return commands[:10], list(dict.fromkeys(hosts))[:10], others[:10]


def denied_body(people: list[str], commands: list[str], hosts: list[str], docs: str) -> str:
    workflow = f"`{TRIAGE_WORKFLOW}`"
    lines = [f"🔔 {mention_line(people)}: review triage was denied something it tried in this round, because "
             "nobody can approve a command or URL in an unattended run. It escalates fixes it can't verify, so:"]
    for name in commands:
        if name in FETCH_COMMANDS:
            lines.append(f"- `{name}`: don't allow it; it can also send data. To let triage read web pages, add "
                         f"their hosts to `network.allowed` and uncomment `web-fetch:` in {workflow}.")
        elif name in NO_TOKEN_COMMANDS:
            lines.append(f"- `{name}`: don't allow it. The sandbox has no GitHub token; triage reads GitHub "
                         "through its own tools.")
        else:
            lines.append(f"- `{name}`: if it runs one of your project checks, add `\"{name}:*\"` to `tools.bash` in "
                         f"{workflow}. The Copilot CLI matches the command name only, so this allows any `{name}` "
                         "command, no more than `python3:*` already allows in the sandbox. If the check installs "
                         "packages, also add their ecosystem (for example `node` or `dotnet`) to `network.allowed`.")
    for host in hosts:
        lines.append(f"- A URL on `{host}`: if triage should check sources there, add `{host}` to "
                     f"`network.allowed` and uncomment `web-fetch:` in {workflow} (a GET-only tool). "
                     "Don't allow `curl` instead.")
    lines += [f"Then run `gh aw compile` and commit both workflow files ([how]({docs}{TRIAGE_ACCESS_DOC})).", "",
              *(marker("denied", command=c) for c in commands), *(marker("denied", host=h) for h in hosts)]
    return "\n".join(lines)


def cmd_denied(repo: str, args: argparse.Namespace) -> int:
    """Name the fix for each command or host review triage was denied, once per pull request."""
    try:
        with open(args.file, encoding="utf-8") as f:
            commands, hosts, others = denied_items(json.load(f))
    except (OSError, ValueError, AttributeError) as err:
        print(f"No readable denial scan ({err}); nothing to report.")
        return 0
    if others:
        print("Not announced, because they aren't project checks (shell built-ins and file or text utilities, "
              "usually part of a compound command): " + ", ".join(others) + ".")
    if not commands and not hosts:
        print("Review triage wasn't denied anything to announce.")
        return 0
    pr = gh_json(f"repos/{repo}/pulls/{args.number}")
    if pr.get("state") != "open":
        print(f"#{args.number} isn't open; nothing to report.")
        return 0
    comments = gh_list(f"repos/{repo}/issues/{args.number}/comments?per_page=100")
    prior = earlier(comments, "denied")
    commands = [c for c in commands if clean(c) not in {p.get("command") for p in prior}]
    hosts = [h for h in hosts if clean(h) not in {p.get("host") for p in prior}]
    if not commands and not hosts:
        print("Already reported every command and host triage was denied.")
        return 0
    if not (people := recipients(repo, pr)):
        return 0
    try:
        post(repo, args.number, denied_body(people, commands, hosts, docs_base(repo)))
    except subprocess.CalledProcessError as err:
        print(f"::error::Couldn't post the denial notice on #{args.number}: {api_failure(err)}")
        return 1
    print(f"Told {', '.join(people)} that triage was denied " + ", ".join([*commands, *hosts]) + ".")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    waiting = sub.add_parser("waiting")
    waiting.add_argument("--number", required=True)
    waiting.add_argument("--label", required=True)
    waiting.add_argument("--requester", default="")
    waiting.add_argument("--issue", default="")
    waiting.add_argument("--phase", default="")
    waiting.add_argument("--awaiting-human", action="store_true")
    waiting.add_argument("--round", default="", help="identifies the question round that's waiting")
    waiting.add_argument("--threads", default="", help="IDs of the escalated review threads, comma-separated")
    waiting.add_argument("--escalated", type=int, default=0)
    waiting.add_argument("--needs-info", action="store_true")
    waiting.add_argument("--assign", default="", choices=["", *AGENT_MODELS],
                         help="the intake found the issue ready: ask for Copilot with this custom agent")
    ready = sub.add_parser("ready")
    ready.add_argument("--number", required=True)
    ready.add_argument("--requester", default="")
    ready.add_argument("--issue", default="")
    queue = sub.add_parser("queue", help="say which check made the merge queue remove the pull request")
    queue.add_argument("--number", required=True)
    conflict = sub.add_parser("conflict")
    scope = conflict.add_mutually_exclusive_group()
    scope.add_argument("--number", help="check only this pull request")
    scope.add_argument("--branch", help="check pull requests from or into this exact branch")
    harness = sub.add_parser("harness", help="ask to update pull requests that run an older review automation")
    harness.add_argument("--number", default="", help="check only this pull request")
    held = sub.add_parser("held", help="ask to approve the held pull request runs of review triage's push")
    held.add_argument("--number", required=True)
    held.add_argument("--sha", required=True, help="the commit review triage pushed")
    held.add_argument("--agent-token", choices=("true", "false"), default="true",
                      help="whether GH_AW_AGENT_TOKEN is set (false: triage pushed with GITHUB_TOKEN)")
    diverted = sub.add_parser("diverted", help="announce triage fixes that gh-aw diverted to a review pull request")
    diverted.add_argument("--number", required=True)
    denied = sub.add_parser("denied", help="name the fix for commands and URLs review triage was denied")
    denied.add_argument("--number", required=True)
    denied.add_argument("--file", required=True, help="the agent job's denial scan (JSON)")
    stopped = sub.add_parser("continue-stopped", help="say once that automatic continuation stopped")
    stopped.add_argument("--number", required=True)
    stopped.add_argument("--key", required=True, help="identifies this stop, for example cap-1 or stall-<run id>")
    stopped.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    if args.command == "conflict":
        return cmd_conflict(os.environ.get("GITHUB_REPOSITORY", ""), args)
    repo = os.environ["GITHUB_REPOSITORY"]
    commands = {"waiting": cmd_waiting, "ready": cmd_ready, "queue": cmd_queue, "harness": cmd_harness,
                "held": cmd_held, "diverted": cmd_diverted, "denied": cmd_denied,
                "continue-stopped": cmd_continue_stopped}
    return commands[args.command](repo, args)


if __name__ == "__main__":
    sys.exit(main())
