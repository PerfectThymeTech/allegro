#!/usr/bin/env python3
"""Apply the outcome of a merged idea assessment (.github/workflows/assess-outcome.yml).

After a pull request that owns one .specify/assessments/<NNN>-<slug>/ directory
is merged, this script reads the assessment ledger (gates.md) and decision.md
from the merged commit and applies the human-accepted verdict:

  go                    open a linked SDD feature issue (sdd:feature, sdd:triage),
                        pre-filled from the decision handoff; close the idea as completed
  kill                  comment with the decisive reason; close the idea as not planned
  needs-clarification   (accepted = parked) comment; close the idea as not planned

The script is idempotent: a re-run finds the feature issue it already opened
through the hidden ``assess-handoff:<N>`` marker instead of opening another.

Environment: PR (merged pull request number), GITHUB_REPOSITORY, optional
DRY_RUN=1 (print the gh commands instead of running them).
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ASSESSMENTS = ".specify/assessments"
GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
PHASE_LABELS = ["assess:running", "assess:clarify", "assess:approval", "assess:review",
                "assess:ready", "assess:triage", "sdd:needs-input"]
VERDICT_LABELS = {"go": "assess:go", "kill": "assess:kill", "needs-clarification": "assess:parked"}
MAX_SECTION = 6000


def load_gates(path: Path = GATES):
    spec = importlib.util.spec_from_file_location("gates", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def handoff_marker(issue: int) -> str:
    return f"<!-- assess-handoff:{issue} -->"


def assessment_dirs(files: list[str]) -> list[str]:
    dirs = set()
    for path in files:
        parts = path.split("/")
        if len(parts) > 3 and f"{parts[0]}/{parts[1]}" == ASSESSMENTS:
            dirs.add(f"{ASSESSMENTS}/{parts[2]}")
    return sorted(dirs)


def section(text: str, heading: str) -> str:
    """Body of the first `## <heading>...` section (prefix match, case-insensitive)."""
    lines = text.splitlines()
    out, inside = [], False
    for line in lines:
        if re.match(r"^##\s", line):
            if inside:
                break
            inside = line[2:].strip().lower().startswith(heading.lower())
            continue
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def bullets(text: str) -> dict[str, str]:
    """`- **Key**: value` bullets (with indented continuation lines) as a dict."""
    found: dict[str, str] = {}
    key = None
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s*\*\*(.+?)\*\*\s*:?\s*(.*)$", line)
        if m:
            key = m.group(1).strip().rstrip(":")
            found[key] = m.group(2).strip()
        elif key and line.strip() and (line.startswith("  ") or line.lstrip().startswith(("-", "*"))):
            found[key] = (found[key] + "\n" + line.rstrip()).strip()
        elif not line.strip():
            key = None
    return found


def title_of(text: str, fallback: str) -> str:
    m = re.search(r"^#\s+[^:\n]+:\s*(.+)$", text, re.MULTILINE)
    return m.group(1).strip() if m else fallback


def clip(text: str) -> str:
    text = text.strip()
    return text if len(text) <= MAX_SECTION else text[:MAX_SECTION].rstrip() + "\n\n_(truncated; see the assessment)_"


def read(dir_: Path, name: str) -> str:
    path = dir_ / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def build_feature_issue(dir_: Path, idea: int, pr: int, repo: str, approved_by: str) -> tuple[str, str]:
    decision, problem, concept = read(dir_, "decision.md"), read(dir_, "problem.md"), read(dir_, "concept.md")
    handoff = bullets(section(decision, "If go"))
    title = title_of(decision, dir_.name)
    link = f"https://github.com/{repo}/blob/main/{dir_.as_posix()}"
    none = "_Not recorded in the assessment._"

    def pick(*keys: str) -> str:
        for key in keys:
            for name, value in handoff.items():
                if name.lower().startswith(key.lower()) and value:
                    return value
        return ""

    problem_text = pick("Problem") or section(problem, "Problem Statement")
    approach = pick("Chosen approach", "Recommended")
    metrics = pick("Success metrics") or section(problem, "Success Metrics")
    scope = pick("In scope")
    non_goals = section(problem, "Non-Goals")
    open_questions = pick("Carried-forward", "Open questions") or section(problem, "Open Questions")
    visuals = pick("Expected visuals", "Visuals")
    body = f"""{handoff_marker(idea)}
> Opened automatically from the accepted **go** verdict of the idea assessment in #{idea}
> (PR #{pr}, accepted by @{approved_by.lstrip('@') or 'unknown'}). Artifacts: [{dir_.as_posix()}]({link}).
> A person triages this issue and adds `sdd:ready` to start Spec-Driven Development.

### Problem and desired outcome

{clip(problem_text) or none}

### Users and scenarios

{clip(section(problem, "Affected Users")) or none}

### Acceptance criteria

{clip(metrics) or none}

_These are the assessment's success metrics. `/speckit-clarify` turns them into testable acceptance criteria._

### Expected visuals or UX (optional)

{clip(visuals) or none}

### Scope and non-goals

{clip(scope) or none}

{('**Non-goals:**' + chr(10) + chr(10) + clip(non_goals)) if non_goals else ''}

### Constraints

{clip(section(concept, "Assumptions to Validate")) or none}

### Technical direction (optional)

{clip(approach) or none}

_Concept level only; `/speckit-plan` chooses the implementation._

### Priority

_Set during triage._

### Open questions carried forward from the assessment

{clip(open_questions) or none}
"""
    body = re.sub(r"\n{3,}", "\n\n", body)
    return f"[Feature]: {title}", body


def plan(dir_: Path, ledger: dict[str, str], pr: int, repo: str,
         existing_handoff: int | None) -> list[dict]:
    """Actions to apply for an assessment, in order. Pure: no network calls."""
    idea = int(ledger.get("issue", "0") or 0) if str(ledger.get("issue", "")).isdigit() else 0
    verdict = ledger.get("verdict", "pending")
    approver = ledger.get("approved_by", "")
    if not idea:
        return [{"type": "error", "message": f"{dir_.as_posix()}/gates.md has no issue number"}]
    if ledger.get("approval") != "approved" or verdict not in VERDICT_LABELS:
        return [
            {"type": "comment", "issue": idea, "body": (
                f"⚠️ PR #{pr} merged the assessment in `{dir_.as_posix()}`, but its verdict "
                f"(`{verdict}`, approval `{ledger.get('approval')}`) wasn't accepted by a person, "
                "so no outcome was applied. Accept the verdict in a follow-up assessment PR.")},
            {"type": "error", "message": "verdict not accepted"},
        ]
    decision = read(dir_, "decision.md")
    actions: list[dict] = []
    who = f"@{approver.lstrip('@')}" if approver else "a maintainer"
    if verdict == "go":
        if existing_handoff:
            feature = existing_handoff
        else:
            title, body = build_feature_issue(dir_, idea, pr, repo, approver)
            actions.append({"type": "create_issue", "title": title, "body": body,
                            "labels": ["sdd:feature", "sdd:triage"]})
            feature = None
        actions.append({"type": "comment", "issue": idea, "feature": feature, "body": (
            f"🟢 **Go**: the assessment verdict was accepted by {who} and merged in PR #{pr}.\n\n"
            "Opened {feature_ref} as an SDD feature request from the decision's handoff. "
            "Triage it and add `sdd:ready` to start Spec-Driven Development.")})
        reason = "completed"
    elif verdict == "kill":
        rationale = section(decision, "Verdict") or "See decision.md."
        actions.append({"type": "comment", "issue": idea, "body": (
            f"🛑 **Kill**: the assessment verdict was accepted by {who} and merged in PR #{pr}. "
            f"Stopping with a documented reason is a successful outcome.\n\n{clip(rationale)}\n\n"
            f"The record stays in `{dir_.as_posix()}/decision.md`.")})
        reason = "not_planned"
    else:
        blocking = section(decision, "If needs-clarification") or "See decision.md."
        actions.append({"type": "comment", "issue": idea, "body": (
            f"⏸️ **Parked**: {who} accepted the `needs-clarification` verdict as final in PR #{pr}.\n\n"
            f"{clip(blocking)}\n\nTo resume later, reopen this issue, answer the questions here, "
            "and add `assess:ready`.")})
        reason = "not_planned"
    actions.append({"type": "labels", "issue": idea, "add": [VERDICT_LABELS[verdict]], "remove": PHASE_LABELS})
    actions.append({"type": "close", "issue": idea, "reason": reason})
    return actions


def gh(args: list[str], dry_run: bool, capture: bool = False) -> str:
    if dry_run:
        print("DRY RUN: gh " + " ".join(json.dumps(a) if " " in a else a for a in args))
        return "https://github.com/example/repo/issues/0" if capture else ""
    proc = subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8")
    return proc.stdout.strip()


def find_handoff(repo: str, idea: int) -> int | None:
    out = subprocess.run(["gh", "api", "--paginate", "--slurp",
                          f"repos/{repo}/issues?state=all&labels=sdd:feature&per_page=100"],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    for page in json.loads(out or "[]"):
        for item in page:
            if handoff_marker(idea) in (item.get("body") or ""):
                return int(item["number"])
    return None


def apply(actions: list[dict], repo: str, dry_run: bool) -> int:
    feature_ref = ""
    for action in actions:
        kind = action["type"]
        if kind == "error":
            print(f"::error::{action['message']}")
            return 1
        if kind == "create_issue":
            with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
                fh.write(action["body"])
            args = ["issue", "create", "--repo", repo, "--title", action["title"], "--body-file", fh.name]
            for label in action["labels"]:
                args += ["--label", label]
            url = gh(args, dry_run, capture=True)
            os.unlink(fh.name)
            feature_ref = "#" + url.rstrip("/").rsplit("/", 1)[-1]
            print(f"opened feature issue {url}")
        elif kind == "comment":
            ref = f"#{action['feature']}" if action.get("feature") else feature_ref
            body = action["body"].replace("{feature_ref}", ref or "a feature issue")
            gh(["issue", "comment", str(action["issue"]), "--repo", repo, "--body", body], dry_run)
        elif kind == "labels":
            current = set()
            if not dry_run:
                out = gh(["issue", "view", str(action["issue"]), "--repo", repo, "--json", "labels"], False, True)
                current = {label["name"] for label in json.loads(out)["labels"]}
            args = ["issue", "edit", str(action["issue"]), "--repo", repo]
            for label in action["add"]:
                args += ["--add-label", label]
            for label in action["remove"]:
                if dry_run or label in current:
                    args += ["--remove-label", label]
            gh(args, dry_run)
        elif kind == "close":
            gh(["api", "-X", "PATCH", f"repos/{repo}/issues/{action['issue']}",
                "-f", "state=closed", "-f", f"state_reason={action['reason']}", "--silent"], dry_run)
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo, pr = os.environ["GITHUB_REPOSITORY"], int(os.environ["PR"])
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    info = json.loads(gh(["pr", "view", str(pr), "--repo", repo, "--json", "state,files"], False, True))
    if info["state"] != "MERGED":
        print(f"PR #{pr} isn't merged ({info['state']}); nothing to do.")
        return 0
    dirs = assessment_dirs([f["path"] for f in info["files"]])
    if not dirs:
        print(f"PR #{pr} doesn't change an assessment; nothing to do.")
        return 0
    if len(dirs) > 1:
        print(f"::error::PR #{pr} changes several assessments: {', '.join(dirs)}")
        return 1
    dir_ = Path(dirs[0])
    if not (dir_ / "gates.md").exists():
        print(f"::error::{dir_.as_posix()}/gates.md not found in the merged commit")
        return 1
    ledger, _ = load_gates()._read(dir_ / "gates.md")
    idea = int(ledger["issue"]) if str(ledger.get("issue", "")).isdigit() else 0
    existing = find_handoff(repo, idea) if idea and ledger.get("verdict") == "go" and not dry_run else None
    actions = plan(dir_, ledger, pr, repo, existing)
    return apply(actions, repo, dry_run)


if __name__ == "__main__":
    sys.exit(main())
