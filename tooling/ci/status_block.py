#!/usr/bin/env python3
"""Generate or refresh an SDD pull request's owned metadata.

The block sits between `<!-- sdd-status:start -->` and `<!-- sdd-status:end -->`
in the pull request description, and it's what people read on GitHub Mobile.
Agents refresh it with /speckit-agentic-pr, but a cloud agent session can end
without doing so. Older descriptions only grant ownership of that block.
New feature PRs also mark a final issue reference so it can follow a suffix.

Usage: status_block.py --ledger-dir DIR (--number N [--preview] | --new feat|fix [--offline])
Environment: GH_TOKEN, GITHUB_REPOSITORY, optional GITHUB_SERVER_URL.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)
import sdd_gates  # noqa: E402

GATES = Path(".specify/extensions/agentic/scripts/python/gates.py")
START, END = "<!-- sdd-status:start -->", "<!-- sdd-status:end -->"
REFS = "<!-- sdd-refs -->"
TEMPLATE = Path(".github/pull_request_template.md")
BLOCK_RE = re.compile(r"^" + re.escape(START) + r"\r?\n.*?^" + re.escape(END) + r"(?=\r?$)", re.M | re.S)
FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)
QUESTION_RE = re.compile(r"## (Q\d+):[ \t]*(\S.*?)\s*")
QUESTION_FIELD_RE = re.compile(r"\*\*(Question|Recommended):\*\*(.*)", re.S)
APPROVAL_TOPICS = {"approval", "approval to implement", "implementation approval",
                   "do you approve the spec, plan, and tasks for implementation?"}
TEST_PATH = re.compile(r"(?:^|/)(?:tests?/|test_[^/]+$|[^/]+[._](?:test|spec)\.[^/]+$)", re.I)
QUESTION_ESCAPES = {ord(c): f"&#{ord(c)};" for c in r"\[]`@#/*_~"}
MAX_QUESTION_CHARS = 12000
PRIORITY_CHECKS = ("SDD gates", "Harness checks", "Project checks", "Dependency review")
MAX_CHECK_LINKS = 4
FEATURE_FILES = ["spec.md", "plan.md", "tasks.md", "gates.md", "questions.md"]
ASSESSMENT_FILES = ["intake.md", "research.md", "problem.md", "concept.md", "decision.md", "gates.md",
                    "questions.md"]


def open_questions(ledger_dir: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Return the active gate and round with their (Qn, summary) pairs."""
    path = ledger_dir / "questions.md"
    if not path.exists():
        return {}, []
    text = path.read_text(encoding="utf-8")
    front = FRONT_RE.match(text)
    if not (front and re.search(r"^status:\s*open\s*$", front.group(1), re.M)):
        return {}, []
    metadata = dict(re.findall(r"^(gate|round):[ \t]*(\w+)[ \t]*$", front.group(1), re.M))
    presentation = re.search(r"^presentation_id:[ \t]*([A-Za-z0-9][A-Za-z0-9._:-]{0,127})[ \t]*$",
                             front.group(1), re.M)
    if presentation:
        metadata["presentation_id"] = presentation[1]
    # The template includes a sample question inside an HTML comment.
    markdown = re.sub(r"<!--.*?-->|<!--.*\Z", "", text[front.end():], flags=re.S)
    questions = []
    group = "ready"
    for section in re.split(r"(?=^#{1,2}[ \t])", markdown, flags=re.M):
        heading, _, body = section.partition("\n")
        if metadata.get("gate") in ("clarify", "analyze"):
            section_name = re.match(r"^## (Ready|Blocked|Settled|Superseded)\b", heading, re.I)
            if section_name:
                group = section_name[1].lower()
            if group == "blocked" and re.search(r"\bQ\d+\b", section):
                metadata["blocked"] = "true"
            if group != "ready":
                continue
        match = QUESTION_RE.fullmatch(heading)
        if not match:
            continue
        number, topic = match.groups()
        if metadata.get("gate") == "analyze" and topic.lower() in APPROVAL_TOPICS:
            metadata["approval"] = (metadata.get("approval", "") + " " + number).strip()
        fields = {}
        for paragraph in re.split(r"\n[ \t]*\n", body.strip()):
            field = QUESTION_FIELD_RE.match(paragraph)
            if field:
                name, value = field.groups()
                fields[name] = " ".join(line.strip() for line in value.splitlines()).strip()
        summary = fields.get("Question") or topic
        if fields.get("Recommended"):
            summary += f" (recommended: {fields['Recommended']})"
        # A question is text, not an issue command, mention or Markdown link.
        plain = html.escape(summary, quote=False).translate(QUESTION_ESCAPES)
        questions.append((number, plain))
    return metadata, questions


def decision_list(questions: list[tuple[str, str]], gate: str, url: str, approval: bool,
                  presentation_id: str = "") -> list[str]:
    lines = []
    size = 5 if gate == "clarify" else 10
    for index, (number, summary) in enumerate(questions):
        if len(questions) > size and index % size == 0:
            last = min(index + size, len(questions))
            label = f"{index + 1}–{last}" if last > index + 1 else str(last)
            lines += ["", f"**Ready {label}**", ""]
        lines.append(f"- **{number}**: {summary}")
    if len("\n".join(lines)) > MAX_QUESTION_CHARS:
        lines = [f"[Full approval question]({url})" if approval else
                 "The questions are too long to display here. See the complete record below."]
    if approval:
        return lines + ["", "Comment `@copilot approve` to start implementation or describe the requested changes."]
    lines += ["", f"[Full decision list]({url}) · Ready, blocked and settled choices with sources."]
    if questions:
        if presentation_id:
            example = ", ".join(f"{number}: <answer>" for number, _ in questions[:2])
            lines += ["", f"Answer in one pull request comment, for example `@copilot {presentation_id} {example}`. "
                      "You can name any ready items across groups."]
        else:
            lines += ["", "This list has no valid presentation ID. Ask `@copilot` to republish it before answering; "
                      "then you can name any ready items across groups."]
    return lines


def current_base(base: dict) -> str:
    """The base branch's fetched tip, unless GitHub's stored base is newer than this clone. GitHub stores it at the
    last push, so it can predate commits that are on both branches."""
    stored = base.get("sha") or ""
    tip = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{base.get('ref')}^{{commit}}"],
                         capture_output=True, text=True).stdout.strip()
    newer = tip and subprocess.run(["git", "merge-base", "--is-ancestor", stored, tip], capture_output=True).returncode == 0
    return tip if newer else stored


def changed_paths(base: str, head: str) -> list[str] | None:
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base):
        print("Change scope unavailable: missing or invalid base revision.", file=sys.stderr)
        return None
    try:
        # Count both sides of a rename, including moves into the spec directory.
        paths = subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames", f"{base}...{head}"],
                                        text=True, encoding="utf-8", errors="replace")
    except subprocess.CalledProcessError as error:
        print(f"Change scope unavailable: git diff exited {error.returncode}.", file=sys.stderr)
        return None
    return [path for path in paths.split("\0") if path]


def change_scope(ledger_dir: Path, paths: list[str] | None) -> str:
    if paths is None:
        return "unavailable"
    if not paths:
        return "No changed paths"
    other = [path for path in paths if not path.startswith(f"specs/{ledger_dir.name}/")]
    if not other:
        return f"Feature artifacts only ({len(paths)})"
    tests = sum(bool(TEST_PATH.search(path)) for path in other)
    artifacts = len(paths) - len(other)
    return (f"{artifacts} feature artifact{'s' if artifacts != 1 else ''} · "
            f"{tests} test path{'s' if tests != 1 else ''} · "
            f"{len(other) - tests} other path{'s' if len(other) - tests != 1 else ''}")


def builds_on(paths: list[str], issue: str, repo: str, number: str, base: str, head: str) -> list[int]:
    """The open pull requests that another feature's unchanged files come from, as SDD gates recognizes them."""
    others = [d for d in sdd_gates.feature_dirs(paths) if not sdd_gates.closes_feature(d, {int(issue)})]
    sources, _ = sdd_gates.builds_on(repo, int(number), base, head)(others, [])
    return sorted({source for source in sources.values() if source})


def review_action(pr_url: str) -> str:
    unresolved = os.environ.get("UNRESOLVED_THREADS", "")
    escalated = os.environ.get("ESCALATED_THREADS", "")
    discussion = f"[review discussion]({pr_url})" if pr_url else "review discussion"
    if not (unresolved.isdecimal() and escalated.isdecimal()):
        return f"Reviewers: check the {discussion} (counts unavailable)"
    if int(escalated):
        return f"Maintainer: decide {escalated} escalated of {unresolved} unresolved · {discussion}"
    if int(unresolved):
        return f"Review triage: {unresolved} unresolved · {discussion}"
    return "Reviewers: review this revision"


def feature_summary(ledger_dir: Path, snapshot: dict, paths: list[str] | None, note: str, pr_url: str,
                    *, metadata: dict[str, str] | None = None, question_count: int = 0,
                    sources: list[int] | None = None) -> str:
    phase = snapshot["phase"]
    if phase == "implement" and snapshot.get("implement") == "done":
        phase = "converge"
    stage = phase.capitalize()
    if phase in ("clarify", "analyze", "converge", "review"):
        unit = "pass" if phase in ("analyze", "converge") else "round"
        counter = "passes" if unit == "pass" else "rounds"
        count = snapshot.get(f"{phase}_{counter}", "0")
        # An analyze notification round can exceed the scan pass, so only rounds use it.
        if unit == "round" and metadata and metadata.get("gate") == phase:
            count = metadata.get("round", count)
        if str(count).isdecimal() and str(count) != "0":
            stage += f" · {unit} {count}"
    total = snapshot.get("tasks_total", 0)
    progress = f"{snapshot['tasks_done']}/{total}" if total else "No tasks listed"
    if question_count and metadata and metadata.get("gate") in ("clarify", "analyze") \
            and not metadata.get("presentation_id"):
        action = "Ask agent to republish the decision list"
    elif question_count:
        action = f"Answer {question_count} open question" + ("s" if question_count != 1 else "")
    elif phase == "approval" and not (metadata and metadata.get("blocked")):
        action = "Maintainer: approve or request changes"
    elif snapshot.get("awaiting") == "human":
        action = "Maintainer: see the open decision"
    elif phase == "review":
        action = review_action(pr_url)
    elif note.startswith(auto_continue.CONTINUES_MARK):
        action = "Agent continues automatically"
    elif snapshot.get("paused") or note.startswith("⏹️"):
        action = "Comment `@copilot continue`"
    else:
        action = "Agent continues the current stage"

    rows = [("Stage", stage), ("Tasks", progress), ("Next", action), ("Changes", change_scope(ledger_dir, paths))]
    if sources:
        rows.append(("Builds on", ", ".join(f"#{number}" for number in sources)))
    if decision := snapshot.get("evidence"):
        gaps = "missing: " + ", ".join(decision["missing"]) if decision["missing"] else "none due"
        summary = f"{decision['track']} — {decision['reason']}; {gaps}"
        rows.append(("Evidence", html.escape(summary, quote=False).translate(QUESTION_ESCAPES)))
    lines = ["| Field | Status |", "| --- | --- |"]
    for label, value in rows:
        # Keep literal separators in the cell without escaping links or inline commands.
        cell = " ".join(value.splitlines()).replace("\\", "&#92;").replace("|", "&#124;")
        lines.append(f"| **{label}** | {cell} |")
    return "\n".join(lines)


def check_evidence(server: str, repo: str, head: str, *, offline: bool = False) -> str:
    """Link observed runs, not conclusions that can change on a rerun."""
    base = f"{server}/{repo}"
    revision_link = f"Revision: [`{head[:7]}`]({base}/commit/{head})"
    unavailable = f"{revision_link} · Checks unavailable"
    if offline:
        return unavailable + " (offline)"
    try:
        page = json.loads(gh("api", f"repos/{repo}/commits/{head}/check-runs?per_page=100"))
    except (FileNotFoundError, subprocess.CalledProcessError, json.JSONDecodeError, UnicodeDecodeError) as error:
        print(f"Check evidence unavailable: {type(error).__name__}.", file=sys.stderr)
        return unavailable
    runs = page.get("check_runs") if isinstance(page, dict) else None
    if not isinstance(runs, list):
        print("Check evidence unavailable: invalid check-run response.", file=sys.stderr)
        return unavailable
    if not runs:
        return f"{unavailable} (no runs returned)"

    # Never use details_url: apps can send readers to arbitrary destinations.
    allowed = re.compile(re.escape(base) + rf"/(?:actions/runs/[0-9]+(?:/job/[0-9]+)?|runs/[0-9]+|"
                         rf"commit/{head}/checks/[0-9]+)", re.I)
    links: dict[str, tuple[int, str]] = {}
    for run in runs:
        if not isinstance(run, dict) or run.get("head_sha") != head:
            continue
        url, name = run.get("html_url"), run.get("name")
        if not isinstance(url, str) or not allowed.fullmatch(url):
            continue
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,39}", name):
            name = "Check " + url.rsplit("/", 1)[-1]
        # Several suites can report the same job. Prefer the newest check ID.
        identifier = run.get("id")
        candidate = (identifier if isinstance(identifier, int) else 0, url)
        if name not in links or candidate > links[name]:
            links[name] = candidate
    if not links:
        return f"{unavailable} (no matching links)"
    names = [name for name in PRIORITY_CHECKS if name in links]
    names.extend(sorted(links.keys() - set(PRIORITY_CHECKS)))
    shown = names[:MAX_CHECK_LINKS]
    partial = len(shown) != len(runs) or page.get("total_count") != len(runs)
    label = "Checks (partial)" if partial else "Checks"
    return f"{revision_link} · {label}: " + " · ".join(f"[{name}]({links[name][1]})" for name in shown)


def render(status_md: str, ledger_dir: Path, blob_base: str, *, snapshot: dict | None = None,
           paths: list[str] | None = None, note: str = "", pr_url: str = "", evidence: str = "",
           legacy: bool = False, sources: list[int] | None = None) -> str:
    """The whole block, markers included. Links are absolute: relative links in a
    pull request description resolve against the pull request's page."""
    feature = snapshot is not None and snapshot["kind"] == "sdd"
    files = ASSESSMENT_FILES if (ledger_dir / "intake.md").exists() else FEATURE_FILES
    directory = f"specs/{ledger_dir.name}" if feature else ledger_dir.as_posix()
    base = f"{blob_base}/{quote(directory, safe='/:')}"
    links = [f"[{name[:-3]}]({base}/{name})"
             for name in files if (ledger_dir / name).exists()]
    metadata, questions = open_questions(ledger_dir)
    lines = [START, "<!-- SDD gates rewrites this block from the ledger on every run. -->", "### SDD status", ""]
    gate = metadata.get("gate")
    approval_ids = metadata.get("approval", "").split()
    approval = (feature and snapshot["phase"] == "approval" and not metadata.get("blocked") and len(questions) == 1
                and approval_ids == [questions[0][0]])
    if feature and approval_ids and not approval:
        questions = [(number, text) for number, text in questions if number not in approval_ids]
    if feature:
        count = 0 if approval else len(questions)
        # The ledger's generic notice counts every Q heading, including approval.
        if gate in ("clarify", "analyze"):
            notice = re.search(r"^❓ \*\*(\d+) open question\(s\)\*\* .*$", status_md, re.M)
            if notice and notice[1] != str(count):
                status_md = status_md.replace(notice[0], "")
        lines.append(feature_summary(ledger_dir, snapshot, paths, note, pr_url,
                                     metadata=metadata, question_count=count, sources=sources))
        supporting = []
        if decision := snapshot.get("evidence"):
            # The local gate row is already shown in the mobile summary.
            status_md = re.sub(r"^\| \*\*Evidence\*\* \| .*\n?", "", status_md, count=1, flags=re.M)
            for link in decision.get("links", []):
                name = link.removeprefix(directory + "/")
                if not re.fullmatch(r"research\.md|data-model\.md|quickstart\.md|contracts/[\w.-]+\.md", name):
                    continue
                path = ledger_dir / name
                if path.is_file() and path.resolve() == path.absolute():
                    supporting.append(f"[{name[:-3]}]({base}/{quote(name)})")
        lines += ["", "<details open>", "<summary>Gate details</summary>", "", status_md.strip()]
        if supporting:
            lines += ["", "Supporting evidence: " + " · ".join(supporting)]
        lines += ["", "</details>"]
        if evidence:
            lines += ["", evidence]
    else:
        lines.append(status_md.strip())
    if links:
        lines += ["", "Artifacts: " + " · ".join(links)]
    if feature and gate in ("clarify", "analyze"):
        lines += [""] + decision_list(questions, gate, f"{base}/questions.md", approval,
                                      metadata.get("presentation_id", ""))
        if approval_ids and not approval:
            lines += ["", "Implementation approval must be requested separately after clean analysis."]
    elif questions:
        lines += [""] + [f"- **{number}**: {summary}" for number, summary in questions]
        lines += ["", "Answer in one pull request comment, for example `@copilot Q1: B, Q2: yes`."]
    if feature and legacy:
        title = html.escape(feature_title(ledger_dir, "feat"), quote=False).translate(QUESTION_ESCAPES)
        # Entities render literally inside a code span, so the escaped title stays outside one.
        lines += ["", f"**Squash preview** (advisory): {title} (use `fix` for a bug); "
                  f"end with `Refs #{snapshot['issue']}`."]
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
    if auto_continue.ledger_dir(repo, pr) != ledger_dir.as_posix():
        return ""
    comments = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100") or "[]")
    trusted = auto_continue.comment_trust(auto_continue.write_checker(repo, os.environ["BLOCKED_USERS"]))
    earlier = auto_continue.relays([c for page in comments for c in page], trusted)
    # Copilot's runs for the branch: needs `actions: read` (sdd-gates.yml).
    runs = auto_continue.branch_runs(repo, pr["head"]["ref"])
    decision = auto_continue.decide(ledger, runs, earlier, auto_continue.run_started(repo))
    return auto_continue.status_note(mode, ledger, earlier, decision)


def status_region(body: str) -> re.Match | None:
    if body.count(START) != 1 or body.count(END) != 1:
        return None
    return BLOCK_RE.search(body)


def replace_block(body: str, block: str) -> str | None:
    """The description with `block` in place of the current one, or None when it
    has no markers or already shows `block`."""
    region = status_region(body or "")
    if not region or region.group().replace("\r\n", "\n") == block:
        return None
    return body[:region.start()] + block + body[region.end():]


def gh(*args: str, input_text: str | None = None) -> str:
    # Binary stdin preserves the author's line endings even on Windows.
    return subprocess.run(["gh", *args], check=True, capture_output=True,
                          input=input_text.encode("utf-8") if input_text is not None else None).stdout.decode("utf-8")


def gate_status(ledger_dir: Path, *args: str) -> str:
    return subprocess.run([sys.executable, str(GATES), "status", "--feature-dir", str(ledger_dir), *args],
                          check=True, capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout


def matches_issue(body: str, snapshot: dict) -> bool:
    issue = snapshot.get("issue", "")
    if not issue.isdecimal():
        return False
    authored = BLOCK_RE.sub("", body)
    closes = sdd_gates.closing_issues(authored)
    if snapshot["kind"] == "assess":
        # Cloud agent sessions append `Fixes #N` for the assessment's own issue; only other issues conflict.
        return closes <= {int(issue)} and int(issue) in sdd_gates.referenced_issues(authored)
    return closes == {int(issue)}


def revision(pr: dict) -> tuple:
    head, base = pr.get("head") or {}, pr.get("base") or {}
    return (pr.get("number"), pr.get("state"), pr.get("draft"), pr.get("labels"),
            pr.get("title"), pr.get("body"), pr.get("updated_at"),
            (head.get("repo") or {}).get("full_name"), head.get("sha"), base.get("sha"), base.get("ref"))


def feature_title(ledger_dir: Path, kind: str) -> str:
    slug = re.sub(r"^(?:\d{8}-\d{6}|\d+)-", "", ledger_dir.name)
    scope = re.sub(r"[^a-z0-9]+", "-", slug.lower())[:64].strip("-") or "sdd"
    spec = ledger_dir / "spec.md"
    text = spec.read_text(encoding="utf-8") if spec.is_file() else ""
    heading = re.search(r"^#[ \t]+(.+)$", text, re.M)
    description = re.sub(r"^Feature Specification:\s*", "", heading[1], flags=re.I) if heading else ""
    description = re.sub(r"^\[(?:#\d+|Feature|Bug)\]:?\s*", "", description, flags=re.I)
    description = " ".join(description.split()) or scope.replace("-", " ")
    return f"{kind}({scope}): {description}"[:256].rstrip()


def new_body(issue: str, block: str) -> str:
    template = TEMPLATE.read_text(encoding="utf-8") if TEMPLATE.exists() else "## Summary"
    template = re.sub(r"\ACloses #[ \t]*(?:\n|$)", "", template).strip()
    if START in template or END in template:
        if not status_region(template):
            raise ValueError("ambiguous status markers in the PR template")
        template = replace_block(template, block) or template
    else:
        template += "\n\n" + block
    if REFS in template or sdd_gates.closing_issues(template):
        raise ValueError("conflicting issue metadata in the PR template")
    return f"Closes #{issue}\n\n{template}\n\n{REFS}\nRefs #{issue}"


def move_footer(body: str, issue: str) -> str:
    """Keep one marked, exact reference, at the end. Only those after the status block belong to us."""
    footer_re = re.compile(rf"^{re.escape(REFS)}(\r?\n)Refs #{issue}(?=\r?$)", re.M)
    first = footer = footer_re.search(body, body.index(END))
    if not first or not body[first.end():].strip():
        return body
    separator = first[1] * 2
    while footer:
        before, suffix = body[:footer.start()], body[footer.end():]
        if before.endswith(separator) and suffix.startswith(separator):
            before = before[:-len(separator)]
        body = before + suffix
        footer = footer_re.search(body, body.index(END))
    return body.rstrip("\r\n") + separator + first[0]


def build_block(ledger_dir: Path, snapshot: dict, repo: str, head_sha: str, base_sha: str, *,
                number: str = "", legacy: bool = False, offline: bool = False) -> str:
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    note = continuation_note(repo, number, ledger_dir, head_sha) if number else ""
    status_md = auto_continue.apply_note(gate_status(ledger_dir), note)
    paths, evidence, sources = None, "", []
    if snapshot["kind"] == "sdd":
        paths = changed_paths(base_sha, head_sha)
        evidence = check_evidence(server, repo, head_sha, offline=offline)
        if number and paths:
            sources = builds_on(paths, snapshot["issue"], repo, number, base_sha, head_sha)
    block = render(status_md, ledger_dir, f"{server}/{repo}/blob/{head_sha}", snapshot=snapshot,
                   paths=paths, note=note, pr_url=f"{server}/{repo}/pull/{number}" if number else "",
                   evidence=evidence, legacy=legacy, sources=sources)
    if not status_region(block) or REFS in block or sdd_gates.closing_issues(block):
        raise ValueError("the generated block contains conflicting metadata")
    return block


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--number")
    target.add_argument("--new", choices=("feat", "fix"), help="Print a new feature proposal as JSON; never write.")
    parser.add_argument("--preview", action="store_true", help="Print refreshed title and body as JSON without editing.")
    parser.add_argument("--offline", action="store_true", help="Skip GitHub reads for --new.")
    parser.add_argument("--ledger-dir", required=True)
    args = parser.parse_args(argv)
    if args.offline and not args.new:
        parser.error("--offline requires --new")
    if args.number is not None and not re.fullmatch(r"[1-9][0-9]*", args.number):
        parser.error("--number must be a positive PR number")
    repo = os.environ["GITHUB_REPOSITORY"]
    ledger_dir = Path(args.ledger_dir)
    head_sha = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"],
                                       text=True, encoding="utf-8").strip()
    if args.new:
        snapshot = json.loads(gate_status(ledger_dir, "--format", "json"))
        if snapshot["kind"] != "sdd" or not snapshot["issue"].isdecimal():
            parser.error("--new requires an issue-linked feature ledger")
        base_sha = os.environ.get("BASE_SHA") or subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "origin/HEAD"], capture_output=True, text=True).stdout.strip()
        try:
            block = build_block(ledger_dir, snapshot, repo, head_sha, base_sha, offline=args.offline)
            body = new_body(snapshot["issue"], block)
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps({"title": feature_title(ledger_dir, args.new), "body": body}))
        return 0
    endpoint = f"repos/{repo}/pulls/{args.number}"
    pr = json.loads(gh("api", endpoint))
    head = pr.get("head") or {}
    if head.get("sha") != head_sha:
        print(f"Skipping status refresh for #{args.number}: the pull request head changed.")
        return 0
    if pr.get("state") != "open" or (head.get("repo") or {}).get("full_name") != repo:
        print(f"Skipping #{args.number}: not an open pull request in this repository.")
        return 0
    body = pr.get("body") or ""
    snapshot = json.loads(gate_status(ledger_dir, "--format", "json"))
    if not status_region(body) or not matches_issue(body, snapshot):
        print(f"Skipping #{args.number}: missing or ambiguous status markers or issue association.")
        return 0
    managed = snapshot["kind"] == "sdd" and REFS in body
    try:
        proposal = move_footer(body, snapshot["issue"]) if managed else body
        block = build_block(ledger_dir, snapshot, repo, head_sha, current_base(pr["base"]),
                            number=args.number, legacy=not managed)
    except ValueError as error:
        print(f"Skipping #{args.number}: {error}.", file=sys.stderr)
        return 0
    updated = replace_block(proposal, block) or proposal
    if updated == body and not args.preview:
        print("The status block is current.")
        return 0
    # GitHub's PR edit API has no expected-body parameter. Recheck immediately
    # before publishing; never replay an old proposal over a detected edit.
    if revision(json.loads(gh("api", endpoint))) != revision(pr):
        print(f"Skipping #{args.number}: the pull request changed during refresh.")
        return 0
    if args.preview:
        print(json.dumps({"title": pr["title"], "body": updated}))
        return 0
    gh("api", "--method", "PATCH", endpoint, "-F", "body=@-", input_text=updated)
    print(f"Refreshed the status block of #{args.number} from {ledger_dir.as_posix()}/gates.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
