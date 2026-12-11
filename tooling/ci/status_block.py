#!/usr/bin/env python3
"""Refresh a pull request's SDD status block from its ledger (sdd-gates.yml).

The block sits between `<!-- sdd-status:start -->` and `<!-- sdd-status:end -->`
in the pull request description, and it's what people read on GitHub Mobile.
Agents refresh it with /speckit-agentic-pr, but a cloud agent session can end
without doing so. This rewrites only the text between the markers, and only
when it changed; a description without the markers is left alone.

Usage: status_block.py --number N --ledger-dir DIR
Environment: GH_TOKEN, GITHUB_REPOSITORY, optional GITHUB_SERVER_URL.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)

GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
START, END = "<!-- sdd-status:start -->", "<!-- sdd-status:end -->"
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)
QUESTION_RE = re.compile(r"## (Q\d+):[ \t]*(\S.*?)\s*")
QUESTION_FIELD_RE = re.compile(r"\*\*(Question|Recommended):\*\*(.*)", re.S)
FEATURE_FILES = ["spec.md", "plan.md", "tasks.md", "gates.md", "questions.md"]
ASSESSMENT_FILES = ["intake.md", "research.md", "problem.md", "concept.md", "decision.md", "gates.md",
                    "questions.md"]


def open_questions(ledger_dir: Path) -> list[tuple[str, str]]:
    """The (Qn, summary) pairs of questions.md while its front matter says `status: open`."""
    path = ledger_dir / "questions.md"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    front = FRONT_RE.match(text)
    if not (front and re.search(r"^status:\s*open\s*$", front.group(1), re.M)):
        return []
    # The template includes a sample question inside an HTML comment.
    markdown = re.sub(r"<!--.*?-->|<!--.*\Z", "", text[front.end():], flags=re.S)
    questions = []
    for section in re.split(r"(?=^#{1,2}[ \t])", markdown, flags=re.M):
        heading, _, body = section.partition("\n")
        match = QUESTION_RE.fullmatch(heading)
        if not match:
            continue
        number, topic = match.groups()
        fields = {}
        for paragraph in re.split(r"\n[ \t]*\n", body.strip()):
            field = QUESTION_FIELD_RE.match(paragraph)
            if field:
                name, value = field.groups()
                fields[name] = " ".join(line.strip() for line in value.splitlines()).strip()
        summary = fields.get("Question") or topic
        if fields.get("Recommended"):
            summary += f" (recommended: {fields['Recommended']})"
        questions.append((number, summary))
    return questions


def render(status_md: str, ledger_dir: Path, blob_base: str) -> str:
    """The whole block, markers included. Links are absolute: relative links in a
    pull request description resolve against the pull request's page."""
    files = ASSESSMENT_FILES if (ledger_dir / "intake.md").exists() else FEATURE_FILES
    links = [f"[{name[:-3]}]({blob_base}/{ledger_dir.as_posix()}/{name})"
             for name in files if (ledger_dir / name).exists()]
    lines = [START, "<!-- SDD gates rewrites this block from the ledger on every run. -->",
             "### SDD status", "", status_md.strip()]
    if links:
        lines += ["", "Artifacts: " + " · ".join(links)]
    questions = open_questions(ledger_dir)
    if questions:
        lines += [""] + [f"- **{number}**: {summary}" for number, summary in questions]
        lines += ["", "Answer in one pull request comment, for example `@copilot Q1: B, Q2: yes`."]
    return "\n".join([*lines, END])


def continuation_note(repo: str, number: str, ledger_dir: Path, head_sha: str) -> str:
    """The status line about automatic continuation (SDD_AUTO_CONTINUE), or ''. It uses the triage
    sweep's own decision (auto_continue.decide) and trust rule, so it shows when continuation stopped."""
    mode = os.environ.get("SDD_AUTO_CONTINUE")
    # Without the blocklist (an older sdd-gates.yml), trust can't match the sweep's: keep manual guidance.
    if not auto_continue.enabled(mode) or "BLOCKED_USERS" not in os.environ:
        return ""
    read = lambda name: (ledger_dir / name).read_text(encoding="utf-8") if (ledger_dir / name).exists() else ""
    ledger = auto_continue.parse_ledger(read("gates.md"), read("tasks.md"), read("questions.md"))
    if auto_continue.waiting_reason(ledger):
        return ""
    pr = json.loads(gh("api", f"repos/{repo}/pulls/{number}"))
    if auto_continue.pr_skip_reason(repo, pr) or pr["head"].get("sha") != head_sha:
        return ""
    if auto_continue.ledger_dir(repo, int(number)) != ledger_dir.as_posix():
        return ""
    comments = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100") or "[]")
    trusted = auto_continue.comment_trust(auto_continue.write_checker(repo, os.environ["BLOCKED_USERS"]))
    earlier = auto_continue.relays([c for page in comments for c in page], trusted)
    # Copilot's runs for the branch: needs `actions: read` (sdd-gates.yml).
    runs = auto_continue.branch_runs(repo, pr["head"]["ref"])
    decision = auto_continue.decide(ledger, runs, earlier, datetime.now(timezone.utc))
    return auto_continue.status_note(mode, ledger, earlier, decision)


def replace_block(body: str, block: str) -> str | None:
    """The description with `block` in place of the current one, or None when it
    has no markers or already shows `block`."""
    if not BLOCK_RE.search(body or ""):
        return None
    updated = BLOCK_RE.sub(lambda _: block, body, count=1)
    return None if updated == body else updated


def gh(*args: str, input_text: str | None = None) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True,
                          encoding="utf-8", input=input_text).stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--number", required=True)
    parser.add_argument("--ledger-dir", required=True)
    args = parser.parse_args(argv)
    repo = os.environ["GITHUB_REPOSITORY"]
    ledger_dir = Path(args.ledger_dir)
    head_sha = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"],
                                       text=True, encoding="utf-8").strip()
    status_md = subprocess.run([sys.executable, str(GATES), "status", "--feature-dir", str(ledger_dir)],
                               check=True, capture_output=True, text=True, encoding="utf-8").stdout
    status_md = auto_continue.apply_note(status_md, continuation_note(repo, args.number, ledger_dir, head_sha))
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    block = render(status_md, ledger_dir, f"{server}/{repo}/blob/{head_sha}")
    # Read the live head and description just before the update, so an older
    # run can skip the write and edits outside the block survive.
    pr = json.loads(gh("api", f"repos/{repo}/pulls/{args.number}"))
    if (pr.get("head") or {}).get("sha") != head_sha:
        print(f"Skipping status refresh for #{args.number}: the pull request head changed.")
        return 0
    updated = replace_block(pr.get("body") or "", block)
    if updated is None:
        print("The status block is current, or the description has no sdd-status markers.")
        return 0
    gh("api", "--method", "PATCH", f"repos/{repo}/pulls/{args.number}", "-F", "body=@-", input_text=updated)
    print(f"Refreshed the status block of #{args.number} from {ledger_dir.as_posix()}/gates.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
