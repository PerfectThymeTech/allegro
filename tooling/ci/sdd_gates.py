#!/usr/bin/env python3
"""Evaluate SDD gates for a pull request (used by .github/workflows/sdd-gates.yml).

Rules:
  * A pull request that changes behavior (any file outside the non-behavioral
    paths below) must own exactly one feature directory under specs/, unless
    it carries the ``sdd:exempt`` label. The directory must be new on the
    branch, or its ledger issue must be one the pull request closes, so an
    old, already-merged feature can't vouch for unrelated changes. Another
    feature's directory that comes unchanged from an open pull request's
    branch belongs to that one: a note in a draft, and once ready, that pull
    request must merge first.
  * Each feature directory touched must have a valid gates.md. Draft pull
    requests only need a valid ledger; ready pull requests need every gate
    passed (``gates.py check --require merge``).
  * A feature whose ledger says ``approval: approved`` fails when spec.md or
    plan.md changed, or a task in tasks.md was removed or reworded, since the
    commit that recorded the approval (git history of gates.md). Missing
    approval history blocks advancement. Ticking or adding tasks isn't drift.
  * Ready pull requests (exempt ones included) need every review thread
    handled and no review triage in progress. The SDD review triage resolves
    the threads it applies or rejects; escalated threads wait for a human.
  * Ready feature pull requests need a completed Copilot code review that
    covers their content, until two reviews completed since they last became
    ready (code_review.py). In the merge queue this is the pull request's own
    head, not the queue's commit.
  * An idea assessment pull request owns exactly one directory under
    .specify/assessments/ and contains evidence only: no feature specs and no
    behavior changes. An existing assessment can only be continued by a PR
    that references its issue (``Refs #N``). Ready assessment PRs need the
    assessment ledger merge-ready (stages done, verdict accepted by a human).

Environment: BASE_SHA, HEAD_SHA, IS_DRAFT ("true"/"false"), EXEMPT
("true"/"false"), PR_BODY, UNRESOLVED_THREADS, ESCALATED_THREADS,
TRIAGE_RUNNING ("true"/"false"), optional CHANGED_FILES (legacy path list).
Merge groups also require QUEUE_ENTRIES, QUEUE_BASE_REF, QUEUE_PR and
APPROVAL_HISTORY (the pull request's own head, set only in the merge queue)
from the live queue and event. COPILOT_REVIEWS and PR_EVENTS (JSON Lines
files with all reviews and events of the pull request) and BASE_REF (its base
branch), optional GITHUB_STEP_SUMMARY and GITHUB_OUTPUT. Outside the merge
queue, the fetched tip of BASE_REF replaces BASE_SHA: GitHub stores the base
when the branch is pushed, so it can predate commits that are on both branches.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)
from auto_continue import closes_feature, closing_issues, own_features  # noqa: E402

GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
REFERENCE_RE = re.compile(r"(?i)\b(?:refs?|references|part of|close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+#(\d+)")
ASSESSMENTS = ".specify/assessments"

NON_BEHAVIORAL = [
    "docs/*",
    "specs/*",
    ".github/*",
    ".specify/*",
    ".vscode/*",
    "tooling/*",
    "*.md",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    "LICENSE",
]


def is_behavioral(path: str) -> bool:
    return not any(fnmatch.fnmatch(path, pattern) for pattern in NON_BEHAVIORAL)


def feature_dirs(paths: list[str]) -> list[str]:
    dirs = set()
    for path in paths:
        parts = path.split("/")
        if len(parts) > 2 and parts[0] == "specs" and Path("specs", parts[1]).is_dir():
            dirs.add(f"specs/{parts[1]}")
    return sorted(dirs)


SourceAttribution = Callable[[list[str], list[str]], tuple[dict[str, Optional[int]], list[str]]]


def builds_on(repo: str, number: int, base: str, head: str) -> SourceAttribution:
    """Return the source PR for each directory (0 for none, None if unknown) and non-inherited behavior paths."""
    def find(dirs: list[str], behavioral: list[str]) -> tuple[dict[str, Optional[int]], list[str]]:
        if not dirs:
            return {}, behavioral
        try:
            pulls = [p for page in auto_continue.gh_pages(f"repos/{repo}/pulls?state=open&per_page=100") for p in page]
        except (OSError, ValueError, subprocess.SubprocessError):
            return dict.fromkeys(dirs), behavioral
        sources: dict[str, Optional[int]] = dict.fromkeys(dirs, 0)
        inherited_heads = set()
        for directory in dirs:
            for pull in pulls:
                if pull["number"] == number or not closes_feature(directory, closing_issues(pull["body"])):
                    continue
                tip = pull["head"]["sha"]
                changed_here = _git("rev-list", "-1", head, f"^{base}", f"^{tip}", "--", directory)
                if changed_here == "":
                    sources[directory] = pull["number"]
                    inherited_heads.add(tip)
                    break
                if changed_here is None:
                    sources[directory] = None

        if behavioral and 0 not in sources.values():
            # Attribute only paths the dependency itself changed and that still match its tree.
            inherited = set()
            for tip in sorted(inherited_heads):
                inherited.update(set(changed_files(base, tip)) - set(_changed(tip, head)))
            behavioral = [p for p in behavioral if p not in inherited]
        return sources, behavioral
    return find


def assessment_dirs(paths: list[str]) -> list[str]:
    dirs = set()
    for path in paths:
        parts = path.split("/")
        if (len(parts) > 3 and f"{parts[0]}/{parts[1]}" == ASSESSMENTS
                and Path(ASSESSMENTS, parts[2]).is_dir()):
            dirs.add(f"{ASSESSMENTS}/{parts[2]}")
    return sorted(dirs)


def _changed(*revisions: str) -> list[str]:
    # No rename detection: a move touches both paths.
    return subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames", *revisions, "--"]
                                   ).decode("utf-8").split("\0")[:-1]


def changed_files(base: str, head: str) -> list[str]:
    return _changed(f"{base}...{head}")


def still_different(paths: list[str], base: str, head: str) -> list[str]:
    """Leave out what the base has by now, for example from a squash-merged pull request that this one builds on."""
    now = set(_changed(base, head))
    return [path for path in paths if path in now]


def listed_files(path: str) -> list[str]:
    return [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def queue_members(entries: list, base: str, group: str, branch: str, number: int,
                  head: str) -> dict[str, list[str]]:
    """Bind the checked tree to this PR on top of the live queue entries ahead of it. GitHub builds each group from
    the one before it, or from the branch, so `base` already contains every earlier entry (#373)."""
    def sha(value: str) -> bool:
        return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{40}", value))

    if (not all(map(sha, (base, group, head))) or not branch or not isinstance(entries, list)
            or _git("rev-parse", "HEAD") != group + "\n"
            or _git("merge-base", base, group) != base + "\n"
            or _git("status", "--porcelain", "--untracked-files=all") != ""):
        raise ValueError("unverified merge-group base, revision or checkout")
    members = {}
    numbers = set()
    for position, entry in enumerate(entries, 1):
        pr = entry["pullRequest"]
        revision, owner = pr["headRefOid"], pr["number"]
        if (entry["position"] != position or pr["baseRefName"] != branch or not sha(revision)
                or revision in members or type(owner) is not int or owner in numbers):
            raise ValueError("ambiguous queue membership")
        numbers.add(owner)
        fork = (_git("merge-base", "--all", base, revision) or "").strip()
        if not sha(fork):
            raise ValueError("missing or ambiguous merge base")
        members[revision] = _changed(fork, revision)
        if owner == number:
            if revision != head or entry["headCommit"]["oid"] != group:
                raise ValueError("stale queue entry or PR head")
            break
    else:
        raise ValueError("missing queue entry")
    # Repeat the queue's own merge. GitHub reports a stale base for a PR behind its branch,
    # and a file changed on both sides matches neither side.
    tree = (_git("merge-tree", "--write-tree", f"--merge-base={fork}", base, head) or "").strip()
    if not sha(tree):
        raise ValueError("queue member doesn't merge cleanly")
    if _git("rev-parse", f"{group}^{{tree}}") != tree + "\n":
        raise ValueError("combined tree does not match the verified member changes")
    return members


def referenced_issues(body: str) -> set[int]:
    return {int(n) for n in REFERENCE_RE.findall(body or "")}


def existed_at(base: str) -> Callable[[str], bool]:
    def check(feature_dir: str) -> bool:
        proc = subprocess.run(["git", "cat-file", "-e", f"{base}:{feature_dir}/gates.md"],
                              capture_output=True)
        return proc.returncode == 0
    return check


def run_gates(*args: str, history: str = "HEAD", queue_head: str = "") -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(GATES), *args], capture_output=True, text=True,
                          encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8",
                                                 "APPROVAL_HISTORY": history, "SDD_QUEUE_HEAD": queue_head})
    return proc.returncode, (proc.stdout + proc.stderr).strip()


APPROVED_ARTIFACTS = ("spec.md", "plan.md", "tasks.md")
CHECKBOX_RE = re.compile(r"^(\s*[-*] )\[[ xX]\] ")
TASK_RE = re.compile(r"^\s*[-*] (T\d+)\b")


def _git(*args: str) -> Optional[str]:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")
    return proc.stdout if proc.returncode == 0 else None


def _approval(ledger_text: str) -> str:
    front = re.match(r"\A---\r?\n(.*?)\r?\n---", ledger_text, re.DOTALL)
    if front:
        # Like gates.py, use the last value and remove one matching pair of quotes.
        for line in reversed(front.group(1).splitlines()):
            if line.startswith("approval:"):
                value = line.partition(":")[2].strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    return value[1:-1]
                return value
    return ""


def approved_commit(feature_dir: str, history: str = "HEAD") -> str:
    """The commit in `history` that last set the ledger's approval to `approved`,
    or '' when git history isn't available or approval never happened."""
    log = _git("log", "--format=%H", history, "--", f"{feature_dir}/gates.md")
    approved = ""
    for sha in (log or "").split():
        value = _approval(_git("show", f"{sha}:{feature_dir}/gates.md") or "")
        if value == "approved":
            approved = sha
        elif approved:
            # The oldest commit in the newest approved stretch is the baseline.
            break
    return approved


def _lines(text: str) -> list[str]:
    """Lines without line-ending, trailing-space, or leading and trailing blank-line
    differences. Blank lines inside the text count (fenced examples)."""
    return [line.rstrip() for line in (text or "").replace("\r\n", "\n").strip("\n").split("\n")]


def _task_blocks(text: str) -> tuple[dict[str, list[str]], list[str]]:
    """Each task's lines by task ID (its line and the indented lines under it, with
    checkboxes removed), and the other non-blank lines."""
    blocks: dict[str, list[str]] = {}
    other: list[str] = []
    current: Optional[list[str]] = None
    for line in _lines(text):
        line = CHECKBOX_RE.sub(r"\1", line)
        task = TASK_RE.match(line)
        if task:
            current = blocks.setdefault(task.group(1), [])
            current.append(line)
        elif not line:
            continue
        elif current is not None and line[0].isspace():
            current.append(line)
        else:
            current = None
            other.append(line)
    return blocks, other


def approval_drift(feature_dir: str, history: str = "HEAD", *, gate_output: str = "") -> list[str]:
    """The approved artifacts in the working tree that changed since approval
    while the ledger still says `approved`. `history` is the commit whose history
    records the approval: the pull request's head in the merge queue, where a
    squash commit replaces that history. Requirement, plan, or task changes reopen analyze and
    approval (docs/process.md), so an agent can't skip re-approval. Ticking a
    task and adding a task (converge does both) don't count."""
    ledger = Path(feature_dir) / "gates.md"
    # The CI harness may come from a different revision than the installed
    # validator. Check the checkout boundary before reading its approval data.
    for name in ("gates.md", *APPROVED_ARTIFACTS):
        path = Path(feature_dir) / name
        try:
            if (not path.absolute().is_relative_to(Path.cwd()) or path.absolute() != path.resolve()
                    or path.is_symlink() or (path.exists() and not path.is_file())):
                return [f"`{path}` must be a regular repository file without symlinks."]
        except (OSError, RuntimeError):
            return [f"Cannot verify `{path}` as a regular repository file."]
    if not ledger.exists() or _approval(ledger.read_text(encoding="utf-8")) != "approved":
        return []
    sha = approved_commit(feature_dir, history)
    if not sha:
        return ["Cannot verify approval history. Restore the pull request history before advancing."]
    changed = []
    lost_constraint = False
    for name in APPROVED_ARTIFACTS:
        then = _git("show", f"{sha}:{feature_dir}/{name}")
        path = Path(feature_dir) / name
        now = path.read_text(encoding="utf-8") if path.exists() else None
        if then is None and now is None:
            continue
        if then is None or now is None:
            changed.append(name)
            continue
        if name == "tasks.md":
            (then_tasks, then_other), (now_tasks, now_other) = _task_blocks(then), _task_blocks(now)
            lost_constraint = any(line not in now_other for line in then_other)
            if lost_constraint or any(now_tasks.get(task) != block for task, block in then_tasks.items()):
                changed.append(name)
        elif _lines(then) != _lines(now):
            changed.append(name)
    if not changed:
        return []
    shown = ", ".join(f"`{name}`" for name in changed)
    reset = "analyze=pending approval=pending approved_by= implement=pending converge=pending"
    # Replay may require an earlier reset than the current diff alone. Only
    # strengthen the advice; the independent drift check still fails.
    replay = re.search(r"(?m)^  - Stale approval history; reopen (clarify|tasks)=pending\b", gate_output)
    if "spec.md" in changed or (replay and replay[1] == "clarify"):
        reset = "clarify=pending plan=pending tasks=pending " + reset
    elif "plan.md" in changed or lost_constraint or replay:
        reset = "tasks=pending " + reset
    return [f"{shown} changed after the implementation was approved (`{sha[:7]}`). Set `{reset}` in the ledger, "
            "log the change and resume the affected gates before implementing under fresh approval."]


def waiting_round(ledger_dir: Path, label: str, ledger: dict[str, str]) -> str:
    """Identifies the question round a ledger waits on, so each new round notifies once:
    the phase, the ledger's round counters, and questions.md's gate and round. '' when no
    question is open and no approval is due, whatever the ledger's `awaiting` says."""
    # Unkeyed `get` returns only stored values. Preserve the keyed defaults for sparse ledgers.
    assessment = ledger.get("kind") == "assess"
    parts = [label, ledger.get("clarify_rounds", "0").strip(),
             ledger.get("analyze_passes", "" if assessment else "0").strip(),
             ledger.get("approval", "pending").strip(),
             ledger.get("verdict", "pending" if assessment else "").strip()]
    questions = ledger_dir / "questions.md"
    front = re.match(r"\A---\r?\n(.*?)\r?\n---", questions.read_text(encoding="utf-8"), re.DOTALL) \
        if questions.exists() else None
    if not label.endswith(":approval") and not (front and re.search(r"^status:\s*open\s*$", front.group(1), re.M)):
        return ""
    for key in ("gate", "round"):
        found = re.search(rf"^{key}:\s*(\S+)", front.group(1), re.MULTILINE) if front else None
        parts.append(found.group(1) if found else "")
    return "|".join(parts)


def review_problems(draft: bool, unresolved: int, escalated: int, triage_running: bool) -> list[str]:
    if draft:
        return []
    problems = []
    if triage_running:
        problems.append(
            "Review triage is in progress (`sdd:review-triage` label). If no triage run is active, the next "
            "triage sweep removes the label, or you can remove it. Add `sdd:re-triage` for a new round."
        )
    if unresolved:
        waiting = unresolved - escalated
        parts = []
        if escalated:
            parts.append(f"{escalated} escalated to a human: reply in the thread with "
                         "`triage: apply` or `triage: reject <reason>`. If it's already fixed, resolve the thread "
                         "and reply `triage: fixed <commit>`")
        if waiting:
            parts.append(f"{waiting} open: fix them, resolve the threads and reply `triage: fixed <commit>`, or add "
                         "`sdd:re-triage` to start review triage"
                         if os.environ.get("SDD_TRIAGE", "").lower() == "on-request" else
                         f"{waiting} waiting for triage: the SDD review triage handles them, or add `sdd:re-triage`")
        problems.append(f"{unresolved} review thread(s) still open or undecided ({'; '.join(parts)}).")
    return problems


REVIEWS_NOT_LOADED = ("Copilot code review required: this branch's workflow didn't load the pull request's reviews and "
                      "events. Update the branch from the default branch.")


def _json_lines(path: str) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("not a list of objects")
    return rows


def review_required(reviews_file: str, events_file: str, base_branch: str, head: str) -> tuple[bool, str]:
    """Whether the head still needs a Copilot code review, and what to tell people about it."""
    import code_review  # here: only the merge gate needs it

    try:
        if not base_branch:
            return True, REVIEWS_NOT_LOADED
        reviews, events, base = _json_lines(reviews_file), _json_lines(events_file), code_review.base_ref(base_branch)
        result = code_review.coverage(reviews, base, head)
        if result.covered:
            ended = code_review.spec_follow_up(reviews, events, base, head) == "ended"
            return False, f"{code_review.SPEC_ENDED}." if ended else ""
        if not code_review.changes_requested(reviews) and code_review.requirement_ended(reviews, events):
            return False, (f"No further Copilot code review is required: {code_review.LIMIT} completed since the pull "
                           f"request became ready. Before merging, check what no review saw: {result.reason}. "
                           "To have it reviewed, re-request a review from Copilot.")
    except (OSError, ValueError):
        return True, REVIEWS_NOT_LOADED
    return True, (f"Copilot code review required: {result.reason}. One is requested automatically once every finding "
                  "is closed and Copilot isn't working. If that doesn't happen, re-request a review from Copilot; this "
                  "check refreshes when it finishes.")


def evaluate(paths: list[str], draft: bool, exempt: bool,
             closes: Optional[set[int]] = None,
             existed_before: Optional[Callable[[str], bool]] = None,
             unresolved: int = 0, escalated: int = 0, triage_running: bool = False,
             references: Optional[set[int]] = None, approval_history: str = "HEAD", queue_head: str = "",
             review: Callable[[], tuple[bool, str]] = lambda: (True, REVIEWS_NOT_LOADED),
             source: SourceAttribution = lambda dirs, behavioral: ({}, behavioral)) -> dict:
    result = {"ok": True, "messages": [], "features": [], "assessments": [], "phase": "", "label": "",
              "phase_labels": [], "needs_input": escalated > 0, "awaiting_human": False, "waiting_round": "",
              "issue": "", "status_md": "", "ledger_dir": ""}
    behavioral = [p for p in paths if is_behavioral(p)]
    dirs = feature_dirs(paths)
    assessments = assessment_dirs(paths)
    result["features"] = dirs
    result["assessments"] = assessments
    references = (references or set()) | (closes or set())

    def fail(message: str) -> None:
        result["ok"] = False
        result["messages"].append(message)

    def missing_spec(behavior_paths: list[str]) -> None:
        shown = ", ".join(f"`{p}`" for p in behavior_paths[:10])
        fail(f"Behavior changes without a feature spec: {shown}. Link an issue and run "
             "`/speckit-agentic-start <issue>`, or add the `sdd:exempt` label with a reason.")

    for problem in review_problems(draft, unresolved, escalated, triage_running):
        fail(problem)

    if exempt:
        result["messages"].append("`sdd:exempt`: spec requirements are skipped for this pull request.")
        if dirs or assessments:
            result["messages"].append("Note: the pull request is exempt but still changes "
                                      + ", ".join(dirs + assessments) + ".")
        return result

    if assessments:
        if len(assessments) > 1:
            fail("One pull request must own exactly one assessment directory; found "
                 + ", ".join(assessments) + ".")
        if dirs:
            fail("An assessment pull request can't also change feature specs ("
                 + ", ".join(dirs) + "). A `go` verdict opens a separate feature issue after merge.")
        outside_assessment = [p for p in paths if not p.startswith(f"{assessments[0]}/")]
        if outside_assessment:
            shown = ", ".join(f"`{p}`" for p in outside_assessment[:10])
            fail(f"An assessment pull request may change only its owned assessment directory, "
                 f"but it changes {shown}.")
        ledgers, kind, allowed = assessments, "assessment", references
    elif not dirs:
        if behavioral:
            missing_spec(behavioral)
        else:
            result["messages"].append("No behavior changes and no feature directory: nothing to gate.")
        return result
    else:
        other_dirs = [d for d in dirs if closes and not closes_feature(d, closes)]
        sources, own_behavioral = source(other_dirs, behavioral if other_dirs == dirs else [])
        for d, number in sources.items():
            if number is None:
                message = f"Can't tell whether `{d}` comes from another open pull request. Rerun this check."
            elif number:
                message = f"Merge #{number} first: this pull request builds on it and includes `{d}`."
            else:
                continue
            result["messages"].append(message) if draft else fail(message)
        dirs = result["features"] = [d for d in dirs if sources.get(d, 0) == 0]
        if not dirs:
            if own_behavioral:
                missing_spec(own_behavioral)
            return result
        if len(dirs) > 1:
            fail("One pull request must own exactly one feature directory; found " + ", ".join(dirs) + ". Another "
                 "feature's directory may only come unchanged from an open pull request's branch. If that one is "
                 "merged or has moved on, merge the default branch or its branch again.")
        ledgers, kind, allowed = own_features(dirs, closes or set()), "feature", closes
        required, message = (False, "") if draft else review()
        if required:
            fail(message)
        elif message:
            result["messages"].append(message)

    require = "any" if draft else "merge"
    for d in ledgers:
        code, output = run_gates("check", "--feature-dir", d, "--require", require,
                                 history=approval_history, queue_head=queue_head)
        result["messages"].append(f"```text\n{output}\n```")
        if code != 0:
            result["ok"] = False
            if kind == "feature" and "missing evidence: current scope" in output:
                result["messages"].append(
                    "Reassess the current change against its approval. Before completion, rerun full "
                    "convergence and verify the final snapshot with `gates.py check --through completion`."
                )
        if kind == "feature":
            for problem in approval_drift(d, approval_history, gate_output=output):
                fail(problem)
        if (Path(d) / "gates.md").exists():
            result["ledger_dir"] = result["ledger_dir"] or d
            _, status_md = run_gates("status", "--feature-dir", d, history=approval_history, queue_head=queue_head)
            result["status_md"] += status_md + "\n"
            code, fields = run_gates("get", "--feature-dir", d)
            if code != 0:
                fail(f"Cannot read gate metadata for `{d}`: {fields}")
                continue
            ledger = json.loads(fields)
            issue = ledger.get("issue", "").strip()
            if issue.isdigit():
                result["issue"] = issue
            code, phase_json = run_gates("phase", "--feature-dir", d)
            if code == 0:
                phase = json.loads(phase_json)
                result.update(phase=phase["phase"], label=phase["label"],
                              phase_labels=phase.get("phase_labels", []),
                              needs_input=result["needs_input"] or phase["needs_input"])
                if phase["needs_input"]:
                    result["waiting_round"] = waiting_round(Path(d), phase["label"], ledger)
                    result["awaiting_human"] = bool(result["waiting_round"])
            needs_owner = kind == "assessment" or (
                bool(behavioral) and existed_before is not None and existed_before(d)
            )
            if needs_owner and allowed is not None:
                owner = int(issue) if issue.isdigit() else None
                if owner not in allowed:
                    keyword = "Refs" if kind == "assessment" else "Closes"
                    fail(f"`{d}` belongs to issue #{owner if owner else '?'}, which this pull request "
                         f"doesn't reference. Add `{keyword} #{owner}` if this PR continues that {kind}, "
                         f"or open a new issue for the change.")
    if draft and result["ok"]:
        result["messages"].append(
            "Draft pull request: only ledger validity is enforced. Mark it ready to enforce every gate."
        )
    return result


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    base, head = os.environ["BASE_SHA"], os.environ["HEAD_SHA"]
    draft = os.environ.get("IS_DRAFT", "false").lower() == "true"
    exempt = os.environ.get("EXEMPT", "false").lower() == "true"
    closes = closing_issues(os.environ.get("PR_BODY", ""))
    listed = os.environ.get("CHANGED_FILES", "")
    own_head = os.environ.get("APPROVAL_HISTORY")
    history = own_head or "HEAD"
    queue_head = ""
    if os.environ.get("GITHUB_EVENT_NAME") == "merge_group" or history != "HEAD":
        try:
            entries = json.loads(Path(os.environ["QUEUE_ENTRIES"]).read_text(encoding="utf-8"))
            members = queue_members(entries, base, head, os.environ["QUEUE_BASE_REF"],
                                    int(os.environ["QUEUE_PR"]), history)
        except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
            print(f"Cannot verify merge-group attribution: {exc}", file=sys.stderr)
            return 1
        queue_head = head
        paths = members.pop(history)
        for entry, (revision, earlier) in zip(entries, members.items()):
            # Each member has its own ownership/review run. Recheck its evidence
            # here against the combined documents, without borrowing the last PR's history.
            labels = entry["pullRequest"].get("labels") or {}
            if any(label["name"] == "sdd:exempt" for label in labels.get("nodes", [])):
                continue
            for directory in feature_dirs(earlier):
                code, output = run_gates("check", "--feature-dir", directory, "--require", "merge",
                                         history=revision, queue_head=head)
                drift = approval_drift(directory, revision, gate_output=output)
                if code or drift:
                    print(output, *drift, sep="\n", file=sys.stderr)
                    return 1
    else:
        # Only an older copy of the workflow passes no branch.
        if branch := os.environ.get("BASE_REF"):
            base = (_git("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}^{{commit}}") or "").strip()
            if not base:
                # The stored base could hide that a changed feature already existed, so don't fall back to it.
                print(f"::error::Can't read the current commit of `{branch}`, which this pull request is compared with. "
                      "Rerun this check.")
                return 1
            os.environ["BASE_SHA"] = base  # for gates.py
        paths = listed_files(listed) if listed else changed_files(base, head)
    if not listed:
        # In the queue, compare the pull request's own head, like its own run: the group's commit combines changes.
        paths = still_different(paths, base, own_head or head)
    result = evaluate(paths, draft, exempt, closes, existed_at(base),
                      unresolved=int(os.environ.get("UNRESOLVED_THREADS") or 0),
                      escalated=int(os.environ.get("ESCALATED_THREADS") or 0),
                      triage_running=os.environ.get("TRIAGE_RUNNING", "false").lower() == "true",
                      references=referenced_issues(os.environ.get("PR_BODY", "")),
                      approval_history=history, queue_head=queue_head,
                      review=lambda: review_required(os.environ.get("COPILOT_REVIEWS", ""),
                                                     os.environ.get("PR_EVENTS", ""),
                                                     os.environ.get("BASE_REF", ""), own_head or head),
                      source=builds_on(os.environ.get("GITHUB_REPOSITORY", ""), int(os.environ.get("QUEUE_PR") or 0),
                                       base, own_head or head))

    summary = ["## SDD gates", "", "✅ Passed" if result["ok"] else "❌ Failed", ""]
    if result["status_md"]:
        summary += [result["status_md"], ""]
    summary += [m + "\n" for m in result["messages"]]
    text = "\n".join(summary)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"phase={result['phase']}\nlabel={result['label']}\n")
            fh.write(f"phase_labels={' '.join(result['phase_labels'])}\n")
            fh.write(f"needs_input={'true' if result['needs_input'] else 'false'}\n")
            fh.write(f"awaiting_human={'true' if result['awaiting_human'] else 'false'}\n")
            fh.write(f"waiting_round={result['waiting_round']}\n")
            fh.write(f"issue={result['issue']}\n")
            fh.write(f"ledger_dir={result['ledger_dir']}\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
