#!/usr/bin/env python3
"""Evaluate SDD gates for a pull request (used by .github/workflows/sdd-gates.yml).

Rules:
  * A pull request that changes behavior (any file outside the non-behavioral
    paths below) must own exactly one feature directory under specs/, unless
    it carries the ``sdd:exempt`` label. The directory must be new on the
    branch, or its ledger issue must be one the pull request closes, so an
    old, already-merged feature can't vouch for unrelated changes.
  * Each feature directory touched must have a valid gates.md. Draft pull
    requests only need a valid ledger; ready pull requests need every gate
    passed (``gates.py check --require merge``).
  * A feature whose ledger says ``approval: approved`` fails when spec.md or
    plan.md changed, or a task in tasks.md was removed or reworded, since the
    commit that recorded the approval (git history of gates.md). Such changes
    reopen analyze and approval; ticking or adding tasks doesn't count.
  * Ready pull requests (exempt ones included) need every review thread
    resolved and no review triage in progress. The SDD review triage resolves
    the threads it applies or rejects; escalated threads wait for a human.
  * An idea assessment pull request owns exactly one directory under
    .specify/assessments/ and contains evidence only: no feature specs and no
    behavior changes. An existing assessment can only be continued by a PR
    that references its issue (``Refs #N``). Ready assessment PRs need the
    assessment ledger merge-ready (stages done, verdict accepted by a human).

Environment: BASE_SHA, HEAD_SHA, IS_DRAFT ("true"/"false"), EXEMPT
("true"/"false"), PR_BODY, UNRESOLVED_THREADS, ESCALATED_THREADS,
TRIAGE_RUNNING ("true"/"false"), optional CHANGED_FILES (a file listing the
pull request's own changed paths, one per line, used instead of
``git diff BASE_SHA...HEAD_SHA``; the merge queue sets it), optional
GITHUB_STEP_SUMMARY and GITHUB_OUTPUT.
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

GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
CLOSING_RE = re.compile(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+#(\d+)")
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


def assessment_dirs(paths: list[str]) -> list[str]:
    dirs = set()
    for path in paths:
        parts = path.split("/")
        if (len(parts) > 3 and f"{parts[0]}/{parts[1]}" == ASSESSMENTS
                and Path(ASSESSMENTS, parts[2]).is_dir()):
            dirs.add(f"{ASSESSMENTS}/{parts[2]}")
    return sorted(dirs)


def changed_files(base: str, head: str) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def listed_files(path: str) -> list[str]:
    return [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def closing_issues(body: str) -> set[int]:
    return {int(n) for n in CLOSING_RE.findall(body or "")}


def referenced_issues(body: str) -> set[int]:
    return {int(n) for n in REFERENCE_RE.findall(body or "")}


def existed_at(base: str) -> Callable[[str], bool]:
    def check(feature_dir: str) -> bool:
        proc = subprocess.run(["git", "cat-file", "-e", f"{base}:{feature_dir}/gates.md"],
                              capture_output=True)
        return proc.returncode == 0
    return check


def run_gates(*args: str) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(GATES), *args], capture_output=True, text=True,
                          encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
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
    log = _git("log", "--format=%H", "--reverse", history, "--", f"{feature_dir}/gates.md")
    approved, previous = "", ""
    for sha in (log or "").split():
        value = _approval(_git("show", f"{sha}:{feature_dir}/gates.md") or "")
        if value == "approved" and previous != "approved":
            approved = sha
        previous = value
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


def approval_drift(feature_dir: str, history: str = "HEAD") -> list[str]:
    """The approved artifacts in the working tree that changed since approval
    while the ledger still says `approved`. `history` is the commit whose history
    records the approval: the pull request's head in the merge queue, where a
    squash commit replaces that history. Requirement, plan, or task changes reopen analyze and
    approval (docs/process.md), so an agent can't skip re-approval. Ticking a
    task and adding a task (converge does both) don't count."""
    ledger = Path(feature_dir) / "gates.md"
    if not ledger.exists() or _approval(ledger.read_text(encoding="utf-8")) != "approved":
        return []
    sha = approved_commit(feature_dir, history)
    if not sha:
        return []
    changed = []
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
            if (any(now_tasks.get(task) != block for task, block in then_tasks.items())
                    or any(line not in now_other for line in then_other)):
                changed.append(name)
        elif _lines(then) != _lines(now):
            changed.append(name)
    if not changed:
        return []
    shown = ", ".join(f"`{name}`" for name in changed)
    return [f"{shown} changed after the implementation was approved (`{sha[:7]}`). Requirement, plan, or task "
            "changes reopen analyze and approval: set `analyze=in-progress approval=pending implement=pending "
            "converge=pending` in the ledger, run `/speckit-analyze`, ask for approval again, then implement and "
            "converge the changed design."]


def waiting_round(ledger_dir: Path, label: str) -> str:
    """Identifies the question round a ledger waits on, so each new round notifies once:
    the phase, the ledger's round counters, and questions.md's gate and round."""
    parts = [label]
    for key in ("clarify_rounds", "analyze_passes", "approval", "verdict"):
        code, value = run_gates("get", "--feature-dir", str(ledger_dir), key)
        parts.append(value.strip() if code == 0 else "")
    questions = ledger_dir / "questions.md"
    front = re.match(r"\A---\r?\n(.*?)\r?\n---", questions.read_text(encoding="utf-8"), re.DOTALL) \
        if questions.exists() else None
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
            "Review triage is in progress (`sdd:review-triage` label). If no triage run is active, "
            "remove the label and add `sdd:re-triage`."
        )
    if unresolved:
        waiting = unresolved - escalated
        parts = []
        if escalated:
            parts.append(f"{escalated} escalated to a human: reply in the thread with "
                         "`triage: apply` or `triage: reject <reason>`")
        if waiting:
            parts.append(f"{waiting} waiting for triage: the SDD review triage handles them, or add `sdd:re-triage`")
        problems.append(f"{unresolved} unresolved review thread(s) ({'; '.join(parts)}).")
    return problems


def evaluate(paths: list[str], draft: bool, exempt: bool,
             closes: Optional[set[int]] = None,
             existed_before: Optional[Callable[[str], bool]] = None,
             unresolved: int = 0, escalated: int = 0, triage_running: bool = False,
             references: Optional[set[int]] = None, approval_history: str = "HEAD") -> dict:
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
            shown = ", ".join(f"`{p}`" for p in behavioral[:10])
            fail(f"Behavior changes without a feature spec: {shown}. Link an issue and run "
                 "`/speckit-agentic-start <issue>`, or add the `sdd:exempt` label with a reason.")
        else:
            result["messages"].append("No behavior changes and no feature directory: nothing to gate.")
        return result
    else:
        if len(dirs) > 1:
            fail("One pull request must own exactly one feature directory; found " + ", ".join(dirs) + ".")
        ledgers, kind, allowed = dirs, "feature", closes

    require = "any" if draft else "merge"
    for d in ledgers:
        code, output = run_gates("check", "--feature-dir", d, "--require", require)
        result["messages"].append(f"```text\n{output}\n```")
        if code != 0:
            result["ok"] = False
        if kind == "feature":
            for problem in approval_drift(d, approval_history):
                fail(problem)
        if (Path(d) / "gates.md").exists():
            result["ledger_dir"] = result["ledger_dir"] or d
            _, status_md = run_gates("status", "--feature-dir", d)
            result["status_md"] += status_md + "\n"
            code, phase_json = run_gates("phase", "--feature-dir", d)
            if code == 0:
                phase = json.loads(phase_json)
                result.update(phase=phase["phase"], label=phase["label"],
                              phase_labels=phase.get("phase_labels", []),
                              awaiting_human=result["awaiting_human"] or phase["needs_input"],
                              needs_input=result["needs_input"] or phase["needs_input"])
                if phase["needs_input"]:
                    result["waiting_round"] = waiting_round(Path(d), phase["label"])
            code, issue = run_gates("get", "--feature-dir", d, "issue")
            if code == 0 and issue.strip().isdigit():
                result["issue"] = issue.strip()
            needs_owner = kind == "assessment" or (
                bool(behavioral) and existed_before is not None and existed_before(d)
            )
            if needs_owner and allowed is not None:
                owner = int(issue.strip()) if code == 0 and issue.strip().isdigit() else None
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
    paths = listed_files(listed) if listed else changed_files(base, head)
    result = evaluate(paths, draft, exempt, closes, existed_at(base),
                      unresolved=int(os.environ.get("UNRESOLVED_THREADS") or 0),
                      escalated=int(os.environ.get("ESCALATED_THREADS") or 0),
                      triage_running=os.environ.get("TRIAGE_RUNNING", "false").lower() == "true",
                      references=referenced_issues(os.environ.get("PR_BODY", "")),
                      approval_history=os.environ.get("APPROVAL_HISTORY") or "HEAD")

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
