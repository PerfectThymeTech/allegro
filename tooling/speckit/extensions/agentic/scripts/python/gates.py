#!/usr/bin/env python3
"""Gate ledger helper for the agentic SDD harness (stdlib only).

Every feature directory (specs/<NNN>-<slug>/) and every idea assessment
directory (.specify/assessments/<NNN>-<slug>/) carries a ``gates.md`` file
whose flat ``key: value`` front matter records the state of each human-gated
step. Agents update it through this script, and CI calls ``check`` to enforce
the process deterministically before merge.

Two ledger kinds exist. ``sdd`` (the default, and implied when ``kind`` is
absent) tracks a feature; ``assess`` tracks an idea assessment.

Usage:
  gates.py init     --feature-dir DIR [--issue N] [--kind sdd|assess]
  gates.py get      --feature-dir DIR [KEY]
  gates.py set      --feature-dir DIR KEY=VALUE [KEY=VALUE ...]
  gates.py log      --feature-dir DIR MESSAGE
  gates.py phase    --feature-dir DIR
  gates.py status   --feature-dir DIR [--format markdown|json]
  gates.py check    --feature-dir DIR [--require any|merge]
  gates.py progress --feature-dir DIR [--format text|json]
  gates.py converge-limit --feature-dir DIR
  gates.py budget   [--feature-dir DIR] [--reserve MIN] [--format text|json|hook]

``progress`` counts the tasks in ``tasks.md`` and names this session's scope:
the open tasks of the ``##`` section (phase) that holds the next open task, at
most MAX_SESSION_TASKS of them. ``budget`` reports the minutes left in a Copilot
cloud agent session on GitHub Actions. ``copilot-setup-steps.yml`` records the
session start in SDD_SESSION_START (epoch seconds) and, for hooks that don't
inherit GITHUB_ENV, in the gitignored ``.runtime/session-start`` next to the
extension and in ``/tmp/sdd-session-start``. Copilot sets the session limit in
COPILOT_AGENT_TIMEOUT_MIN (default 59). It exits 1 when fewer than
``--reserve`` minutes remain. Without a recorded start (a local or live
session), there's no time limit and it exits 0. ``--format hook`` backs the
agentic extension's ``post_tool_use`` event, so the check runs after every
tool call without the agent having to remember it: it reads the hook's JSON
payload on stdin, always exits 0, and prints Copilot hook output
(``{"additionalContext": ...}``) only when the session is under the reserve
(once per agent per minute left) or after a push (a tool whose name ends in
``report_progress``). Each hook run also appends one line (time, tool name,
working directory, where the session start came from; never other payload
content) to the gitignored ``.runtime/budget-hook.log``, kept to its last
HOOK_LOG_MAX_LINES lines.
``converge-limit`` exits 1 after five nonconverging passes without a new
human decision, regardless of how many sessions ran those passes.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

LEDGER = "gates.md"

SCHEMAS = {
    "sdd": {
        "allowed": {
            "awaiting": {"human", "agent", "none"},
            "clarify": {"pending", "in-progress", "passed"},
            "plan": {"pending", "done"},
            "tasks": {"pending", "done"},
            "analyze": {"pending", "in-progress", "passed"},
            "approval": {"pending", "approved"},
            "implement": {"pending", "in-progress", "done"},
            "converge": {"pending", "in-progress", "converged"},
        },
        "ints": {"clarify_rounds", "analyze_passes", "accepted_risks", "converge_passes",
                 "converge_gap_passes", "review_rounds"},
        "defaults": {
            "feature": "",
            "issue": "none",
            "awaiting": "agent",
            "clarify": "pending",
            "clarify_rounds": "0",
            "plan": "pending",
            "tasks": "pending",
            "analyze": "pending",
            "analyze_passes": "0",
            "accepted_risks": "0",
            "approval": "pending",
            "approved_by": "",
            "implement": "pending",
            "converge": "pending",
            "converge_passes": "0",
            "converge_gap_passes": "0",
            "review_rounds": "0",
            "updated": "",
        },
        "labels": {
            "specify": "sdd:specify",
            "clarify": "sdd:clarify",
            "plan": "sdd:plan",
            "analyze": "sdd:analyze",
            "approval": "sdd:approval",
            "implement": "sdd:implement",
            "review": "sdd:review",
        },
        "template": "gates-template.md",
        "name_key": "feature",
    },
    "assess": {
        "allowed": {
            "awaiting": {"human", "agent", "none"},
            "intake": {"pending", "done"},
            "research": {"pending", "done", "skipped"},
            "define": {"pending", "done"},
            "shape": {"pending", "done", "skipped"},
            "decide": {"pending", "done"},
            "verdict": {"pending", "go", "needs-clarification", "kill"},
            "approval": {"pending", "approved"},
        },
        "ints": {"clarify_rounds", "review_rounds"},
        "defaults": {
            "kind": "assess",
            "assessment": "",
            "issue": "none",
            "awaiting": "agent",
            "intake": "pending",
            "research": "pending",
            "define": "pending",
            "shape": "pending",
            "decide": "pending",
            "verdict": "pending",
            "clarify_rounds": "0",
            "approval": "pending",
            "approved_by": "",
            "review_rounds": "0",
            "updated": "",
        },
        "labels": {
            "running": "assess:running",
            "clarify": "assess:clarify",
            "approval": "assess:approval",
            "review": "assess:review",
        },
        "template": "assess-gates-template.md",
        "name_key": "assessment",
    },
}

# Backwards-compatible aliases for the SDD schema.
ALLOWED = SCHEMAS["sdd"]["allowed"]
DEFAULTS = SCHEMAS["sdd"]["defaults"]
PHASE_LABELS = SCHEMAS["sdd"]["labels"]

FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
LINE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$")
VERDICT_RE = re.compile(r"^\s*[-*]\s*\*\*Verdict\*\*\s*:\s*`?([a-z-]+)`?\s*$", re.MULTILINE)
TASK_RE = re.compile(r"^\s*- \[([ xX])\] (T\d+)\b")
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
HISTORY_ENTRY_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} — (.+)$", re.MULTILINE)

# A bounded implement session takes the open tasks of one tasks.md phase, at most this many.
MAX_SESSION_TASKS = 10
MAX_CONVERGE_GAP_PASSES = 5
SESSION_START_ENV = "SDD_SESSION_START"
SESSION_LIMIT_ENV = "COPILOT_AGENT_TIMEOUT_MIN"
DEFAULT_SESSION_MINUTES = 59
# Enough to merge the default branch, run the tests, push, and refresh the status block.
DEFAULT_RESERVE_MINUTES = 12
# Gitignored files in the checkout, next to the extension: the setup steps' copy of the session start and the
# budget hook's breadcrumb log.
RUNTIME_DIR = Path(__file__).resolve().parents[2] / ".runtime"
SESSION_START_FILE = "session-start"
SESSION_START_TMP_FILE = "sdd-session-start"
HOOK_LOG_FILE = "budget-hook.log"
HOOK_LOG_MAX_LINES = 200


def _today() -> str:
    return _dt.date.today().isoformat()


def kind_of(data: dict[str, str]) -> str:
    kind = data.get("kind", "sdd") or "sdd"
    if kind not in SCHEMAS:
        raise SystemExit(f"error: unknown ledger kind {kind!r} (allowed: {', '.join(SCHEMAS)})")
    return kind


def _schema(data: dict[str, str]) -> dict:
    return SCHEMAS[kind_of(data)]


def _template_path(kind: str) -> Path:
    # Installed layout: .specify/extensions/agentic/scripts/python/gates.py
    return Path(__file__).resolve().parents[2] / "templates" / SCHEMAS[kind]["template"]


def _read(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    match = FRONT_RE.match(text)
    if not match:
        raise SystemExit(f"error: {path} has no front matter block")
    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = LINE_RE.match(line)
        if not m:
            raise SystemExit(f"error: unparseable front matter line in {path}: {line!r}")
        value = m.group(2)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        data[m.group(1)] = value
    return data, text[match.end():]


def _write(path: Path, data: dict[str, str], body: str) -> None:
    defaults = _schema(data)["defaults"]
    order = list(defaults.keys())
    keys = order + sorted(k for k in data if k not in order)
    lines = [f"{k}: {data.get(k, defaults.get(k, ''))}".rstrip() for k in keys]
    path.write_text("---\n" + "\n".join(lines) + "\n---\n" + body, encoding="utf-8", newline="\n")


def _validate(data: dict[str, str]) -> list[str]:
    schema = _schema(data)
    errors = []
    for key, allowed in schema["allowed"].items():
        value = data.get(key, schema["defaults"][key])
        if value not in allowed:
            errors.append(f"{key}={value!r} (allowed: {', '.join(sorted(allowed))})")
    for key in schema["ints"]:
        value = data.get(key, schema["defaults"][key])
        if not value.isdigit():
            errors.append(f"{key}={value!r} must be a non-negative integer")
    return errors


def _ledger(feature_dir: str) -> Path:
    return Path(feature_dir) / LEDGER


def decision_verdict(feature_dir: Path) -> str:
    """The verdict recorded in decision.md, or "" when absent or unfilled."""
    decision = feature_dir / "decision.md"
    if not decision.exists():
        return ""
    match = VERDICT_RE.search(decision.read_text(encoding="utf-8"))
    return match.group(1) if match else ""


def _stages_done(data: dict[str, str]) -> bool:
    return (data.get("intake") == "done" and data.get("research") in ("done", "skipped")
            and data.get("define") == "done" and data.get("shape") in ("done", "skipped")
            and data.get("decide") == "done")


def compute_phase(feature_dir: Path, data: dict[str, str]) -> str:
    if kind_of(data) == "assess":
        if not _stages_done(data):
            return "running"
        if data.get("approval") == "approved":
            return "review"
        if data.get("verdict") in ("pending", "needs-clarification"):
            return "clarify"
        return "approval"
    if not (feature_dir / "spec.md").exists():
        return "specify"
    if data.get("clarify") != "passed":
        return "clarify"
    if data.get("plan") != "done" or data.get("tasks") != "done":
        return "plan"
    if data.get("analyze") != "passed":
        return "analyze"
    if data.get("approval") != "approved":
        return "approval"
    if data.get("implement") != "done" or data.get("converge") != "converged":
        return "implement"
    return "review"


def _open_questions(feature_dir: Path) -> int:
    qfile = feature_dir / "questions.md"
    if not qfile.exists():
        return 0
    text = qfile.read_text(encoding="utf-8")
    match = FRONT_RE.match(text)
    if match and re.search(r"^status:\s*open\s*$", match.group(1), re.MULTILINE):
        return len(re.findall(r"^## Q\d+", text, re.MULTILINE))
    return 0


def _assess_merge_problems(feature_dir: Path, data: dict[str, str]) -> list[str]:
    problems = []
    for key in ("intake", "define", "decide"):
        if data.get(key) != "done":
            problems.append(f"stage `{key}` is `{data.get(key)}` (needs `done`)")
    verdict = data.get("verdict")
    for key in ("research", "shape"):
        needed = ("done",) if verdict == "go" else ("done", "skipped")
        if data.get(key) not in needed:
            problems.append(f"stage `{key}` is `{data.get(key)}` (needs `{' or '.join(needed)}`"
                            f"{' for a go verdict' if verdict == 'go' else ''})")
    if verdict == "pending":
        problems.append("no verdict recorded")
    if data.get("approval") != "approved":
        problems.append(f"gate `approval` is `{data.get('approval')}` (needs `approved`)")
    recorded = decision_verdict(feature_dir)
    if not recorded:
        problems.append("decision.md is missing or has no filled-in `**Verdict**:` line")
    elif recorded != verdict:
        problems.append(f"decision.md says `{recorded}` but the ledger says `{verdict}`")
    return problems


def merge_problems(feature_dir: Path, data: dict[str, str]) -> list[str]:
    if kind_of(data) == "assess":
        problems = _assess_merge_problems(feature_dir, data)
    else:
        problems = []
        expectations = {
            "clarify": "passed",
            "plan": "done",
            "tasks": "done",
            "analyze": "passed",
            "approval": "approved",
            "implement": "done",
            "converge": "converged",
        }
        for key, expected in expectations.items():
            if data.get(key) != expected:
                problems.append(f"gate `{key}` is `{data.get(key)}` (needs `{expected}`)")
        spec = feature_dir / "spec.md"
        if spec.exists() and "[NEEDS CLARIFICATION" in spec.read_text(encoding="utf-8"):
            problems.append("spec.md still contains [NEEDS CLARIFICATION] markers")
        tasks = feature_dir / "tasks.md"
        if tasks.exists():
            unchecked = re.findall(r"^\s*- \[ \] (T\d+)", tasks.read_text(encoding="utf-8"), re.MULTILINE)
            if unchecked:
                problems.append(f"tasks.md has {len(unchecked)} unchecked task(s): {', '.join(unchecked[:10])}")
        else:
            problems.append("tasks.md is missing")
    if data.get("awaiting") == "human":
        problems.append("ledger says the item is still awaiting human input")
    if _open_questions(feature_dir):
        problems.append("questions.md still has open questions")
    return problems


def task_progress(feature_dir: Path) -> dict:
    """Tasks done and total, the next open task, its phase (the ``##`` section that holds it), and this
    session's scope: that phase's open tasks, at most MAX_SESSION_TASKS, in file order."""
    tasks = feature_dir / "tasks.md"
    result = {"exists": tasks.exists(), "done": 0, "total": 0, "next": "", "phase": "", "phase_open": 0, "scope": []}
    if not tasks.exists():
        return result
    section, sections = "", {}
    for line in tasks.read_text(encoding="utf-8").splitlines():
        heading = SECTION_RE.match(line)
        if heading:
            section = heading.group(1)
            continue
        task = TASK_RE.match(line)
        if not task:
            continue
        result["total"] += 1
        if task.group(1) != " ":
            result["done"] += 1
            continue
        if not result["next"]:
            result["next"], result["phase"] = task.group(2), section
        sections.setdefault(section, []).append(task.group(2))
    if result["next"]:
        phase_open = sections[result["phase"]]
        result["phase_open"] = len(phase_open)
        result["scope"] = phase_open[:MAX_SESSION_TASKS]
    return result


def session_start(environ: dict) -> tuple[str, str]:
    """The recorded session start (epoch seconds) and its source: ``env``, or the setup steps' copies for hooks
    that don't inherit GITHUB_ENV (``file`` in the checkout, ``tmp``). ``("", "none")`` without one."""
    value = str(environ.get(SESSION_START_ENV, "")).strip()
    if value.isdigit():
        return value, "env"
    for source, path in (("file", RUNTIME_DIR / SESSION_START_FILE),
                         ("tmp", Path(tempfile.gettempdir()) / SESSION_START_TMP_FILE)):
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value.isdigit():
            return value, source
    return "", "none"


def session_budget(environ: dict, now: float, reserve: int = DEFAULT_RESERVE_MINUTES) -> dict:
    """Minutes left in the cloud agent session, from the recorded start and Copilot's session limit."""
    try:
        start = int(environ.get(SESSION_START_ENV, ""))
    except ValueError:
        return {"limited": False, "reserve": reserve, "stop": False}
    try:
        limit = int(environ.get(SESSION_LIMIT_ENV, ""))
    except ValueError:
        limit = DEFAULT_SESSION_MINUTES
    if limit <= 0:
        limit = DEFAULT_SESSION_MINUTES
    left = max(0, math.floor((start + limit * 60 - now) / 60))
    return {"limited": True, "minutes_total": limit, "minutes_left": left, "reserve": reserve, "stop": left < reserve}


def hook_message(budget: dict, tool_name: str, last_stop: int | None) -> str:
    """What the post_tool_use hook adds to a tool's result: under the reserve, the stop notice, once per minute
    left (``last_stop`` is the minutes left it was last given at); otherwise the minutes left after each push."""
    if not budget["limited"]:
        return ""
    left, total, reserve = budget["minutes_left"], budget["minutes_total"], budget["reserve"]
    if budget["stop"]:
        if last_stop == left:
            return ""
        return (f"⏱️ Session time budget: {left} of {total} minutes left, under the {reserve}-minute reserve "
                "(checked automatically after each tool call). Don't start another task, round, or pass. Pause "
                "cleanly now as the active Spec Kit command describes: commit and push the finished work "
                "(`report_progress` in a cloud agent session), merge the default branch, log the pause with "
                "`gates.py log \"paused ...: session time budget\"`, push, refresh the status block with "
                "`/speckit-agentic-pr`, and end the session with **How to continue**. Outside SDD work, commit and "
                "push what you have now.")
    # The cloud agent may namespace its tools, for example `engine-tools-report_progress`.
    if tool_name.endswith("report_progress"):
        return f"Session time budget: {left} of {total} minutes left (reserve {reserve})."
    return ""


def _hook_breadcrumb(now: float, tool_name: str, source: str, budget: dict, said: str) -> None:
    """Append one line per hook run to the runtime log, so a session can show whether and how the hook ran."""
    name = re.sub(r"[^\w.:/-]", "?", tool_name)[:80] or "-"
    stamp = _dt.datetime.fromtimestamp(now, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = RUNTIME_DIR / HOOK_LOG_FILE
    try:
        line = (f"{stamp} tool={name} cwd={os.getcwd()} start={source} "
                f"left={budget.get('minutes_left', '-')} said={said}\n")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Keep the lock file stable and separate so readers can still open the log directly.
        with path.with_suffix(".log.lock").open("a+b") as lock:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                lines = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
                path.write_text("".join(lines[-(HOOK_LOG_MAX_LINES - 1):] + [line]), encoding="utf-8")
            finally:
                # Closing releases flock; Windows may release a byte-range lock late, so unlock it explicitly.
                if os.name == "nt":
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    except (OSError, ValueError):
        pass


def _hook_state(environ: dict, agent_id: str) -> Path | None:
    """Per-session stop notice state, with separate files for identified agents."""
    start = environ.get(SESSION_START_ENV, "")
    if not start.isdigit():
        return None
    # Use a fixed-length filename suffix even for IDs containing path separators.
    suffix = ""
    if agent_id:
        digest = hashlib.sha256(agent_id.encode("utf-8", errors="surrogatepass")).hexdigest()
        suffix = f"-agent-{digest}"
    return Path(tempfile.gettempdir()) / f"sdd-budget-{start}{suffix}"


def _hook_payload() -> dict:
    """Read the hook payload on stdin; missing or invalid input supplies no metadata."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        payload = json.loads(sys.stdin.read() or "{}")
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def last_history_entry(body: str) -> str:
    entries = HISTORY_ENTRY_RE.findall(body.split("## History", 1)[-1]) if "## History" in body else []
    return entries[-1].strip() if entries else ""


def paused_entry(data: dict[str, str], body: str) -> str:
    """The pause the ledger ends on (a session stopped cleanly with agent work left), or ''."""
    entry = last_history_entry(body)
    return entry if data.get("awaiting") == "agent" and entry.lower().startswith("paused") else ""


ICONS = {"passed": "✅", "done": "✅", "approved": "✅", "converged": "✅", "skipped": "➖",
         "in-progress": "🔄", "pending": "⏳", "go": "🟢", "kill": "🛑", "needs-clarification": "❓"}


def _approver(data: dict[str, str]) -> str:
    return f"@{data['approved_by'].lstrip('@')}" if data.get("approved_by") else ""


def render_status(feature_dir: Path, data: dict[str, str], body: str = "") -> str:
    phase = compute_phase(feature_dir, data)
    kind = kind_of(data)
    if kind == "assess":
        title = "Assessment"
        rows = [
            ("Intake", data.get("intake"), "intake.md"),
            ("Research", data.get("research"), "research.md"),
            ("Define", data.get("define"), "problem.md"),
            ("Shape", data.get("shape"), "concept.md"),
            ("Decide", data.get("decide"), "decision.md"),
            ("Verdict", data.get("verdict"), f"{data.get('clarify_rounds')} clarification round(s)"),
            ("Human approval of the verdict", data.get("approval"), _approver(data)),
        ]
    else:
        title = "Feature"
        rows = [
            ("Clarify loop", data.get("clarify"), f"{data.get('clarify_rounds')} round(s)"),
            ("Plan", data.get("plan"), ""),
            ("Tasks", data.get("tasks"), ""),
            ("Analyze loop", data.get("analyze"),
             f"{data.get('analyze_passes')} pass(es), {data.get('accepted_risks')} accepted risk(s)"),
            ("Approval to implement", data.get("approval"), _approver(data)),
            ("Implement", data.get("implement"), _progress_note(feature_dir)),
            ("Converge loop", data.get("converge"), f"{data.get('converge_passes')} pass(es)"),
        ]
    if data.get("review_rounds", "0") not in ("", "0"):
        rows.append(("Review triage", "", f"{data.get('review_rounds')} round(s); see the PR summary comments"))
    issue = data.get("issue", "none")
    name = data.get(SCHEMAS[kind]["name_key"]) or feature_dir.name
    out = [
        f"**{title}** `{name}` · "
        f"**Issue** {'#' + issue if issue.isdigit() else 'none'} · "
        f"**Phase** `{phase}` · **Waiting on** `{data.get('awaiting')}`",
        "",
        "| Gate | State | Notes |",
        "| --- | --- | --- |",
    ]
    for gate, state, note in rows:
        out.append(f"| {gate} | {ICONS.get(state or '', '•')} {state} | {note} |")
    open_q = _open_questions(feature_dir)
    if open_q:
        out += ["", f"❓ **{open_q} open question(s)** in `{feature_dir.as_posix()}/questions.md` — "
                "answer them in a PR comment that starts with `@copilot`."]
    paused = paused_entry(data, body) if kind == "sdd" else ""
    if paused:
        out += ["", f"⏸️ **Paused** {paused[len('paused'):].strip().rstrip('.')}. To continue, comment "
                "`@copilot continue` on the pull request (or run `/speckit-agentic-start` in a live session)."]
    return "\n".join(out)


def _progress_note(feature_dir: Path) -> str:
    progress = task_progress(feature_dir)
    if not progress["total"]:
        return ""
    note = f"{progress['done']}/{progress['total']} tasks"
    return note + (f"; next {progress['next']}" if progress["next"] else "")


def cmd_init(args: argparse.Namespace) -> int:
    feature_dir = Path(args.feature_dir)
    path = _ledger(args.feature_dir)
    if path.exists():
        print(f"exists: {path.as_posix()}")
        return 0
    feature_dir.mkdir(parents=True, exist_ok=True)
    schema = SCHEMAS[args.kind]
    template = _template_path(args.kind)
    body = "\n# Gate ledger\n\n## History\n\n"
    if template.exists():
        _, body = _read(template)
    data = dict(schema["defaults"])
    data[schema["name_key"]] = feature_dir.name
    issue = args.issue
    if not issue:
        m = re.match(r"^(\d{1,7})-", feature_dir.name)
        issue = str(int(m.group(1))) if m else "none"
    data["issue"] = issue
    data["updated"] = _today()
    body = body.replace("[FEATURE]", feature_dir.name)
    _write(path, data, body)
    print(f"created: {path.as_posix()}")
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    data, _ = _read(_ledger(args.feature_dir))
    if args.key:
        print(data.get(args.key, _schema(data)["defaults"].get(args.key, "")))
    else:
        print(json.dumps(data, indent=2))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    path = _ledger(args.feature_dir)
    data, body = _read(path)
    kind = kind_of(data)
    for pair in args.pairs:
        if "=" not in pair:
            raise SystemExit(f"error: expected KEY=VALUE, got {pair!r}")
        key, value = pair.split("=", 1)
        key, value = key.strip(), value.strip()
        if key == "kind" and value != kind:
            raise SystemExit("error: a ledger's kind can't change")
        foreign = {k for other, schema in SCHEMAS.items() if other != kind for k in schema["allowed"]}
        if key in foreign - set(SCHEMAS[kind]["allowed"]):
            raise SystemExit(f"error: `{key}` isn't a gate of a `{kind}` ledger")
        if key == "approved_by":
            # A leading "@" would make the front matter invalid YAML.
            value = value.lstrip("@")
        data[key] = value
    data["updated"] = _today()
    errors = _validate(data)
    if errors:
        raise SystemExit("error: invalid ledger values: " + "; ".join(errors))
    _write(path, data, body)
    print(json.dumps(data, indent=2))
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    path = _ledger(args.feature_dir)
    data, body = _read(path)
    entry = f"- {_today()} — {args.message.strip()}\n"
    if "## History" in body:
        trimmed = body.rstrip("\n")
        separator = "\n\n" if trimmed.endswith("## History") else "\n"
        body = trimmed + separator + entry
    else:
        body = body.rstrip("\n") + "\n\n## History\n\n" + entry
    data["updated"] = _today()
    _write(path, data, body)
    print(entry.strip())
    return 0


def cmd_phase(args: argparse.Namespace) -> int:
    feature_dir = Path(args.feature_dir)
    data, _ = _read(_ledger(args.feature_dir))
    schema = _schema(data)
    phase = compute_phase(feature_dir, data)
    print(json.dumps({
        "kind": kind_of(data),
        "phase": phase,
        "label": schema["labels"][phase],
        "phase_labels": sorted(schema["labels"].values()),
        "needs_input": data.get("awaiting") == "human",
    }))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    feature_dir = Path(args.feature_dir)
    data, body = _read(_ledger(args.feature_dir))
    if args.format == "json":
        payload = dict(data)
        payload["kind"] = kind_of(data)
        payload["phase"] = compute_phase(feature_dir, data)
        payload["open_questions"] = _open_questions(feature_dir)
        if payload["kind"] == "sdd":
            progress = task_progress(feature_dir)
            payload["tasks_done"], payload["tasks_total"] = progress["done"], progress["total"]
            payload["paused"] = paused_entry(data, body)
        print(json.dumps(payload, indent=2))
    else:
        print(render_status(feature_dir, data, body))
    return 0


def cmd_progress(args: argparse.Namespace) -> int:
    progress = task_progress(Path(args.feature_dir))
    if args.format == "json":
        print(json.dumps(progress))
        return 0
    if not progress["exists"]:
        print("tasks.md is missing")
    elif not progress["next"]:
        print(f"tasks: {progress['done']}/{progress['total']} done; none open")
    else:
        scope = progress["scope"]
        span = scope[0] if len(scope) == 1 else f"{scope[0]}–{scope[-1]}"
        print(f"tasks: {progress['done']}/{progress['total']} done\n"
              f"next: {progress['next']} in \"{progress['phase']}\"\n"
              f"session scope: {span} ({len(scope)} of {progress['phase_open']} open task(s) in this phase)")
    return 0


def cmd_converge_limit(args: argparse.Namespace) -> int:
    data, _ = _read(_ledger(args.feature_dir))
    if kind_of(data) != "sdd":
        print("error: converge-limit requires an SDD ledger", file=sys.stderr)
        return 2
    key = "converge_gap_passes"
    value = data.get(key, DEFAULTS[key])
    if not value.isdecimal():
        print(f"error: {key}={value!r} must be a non-negative integer", file=sys.stderr)
        return 2
    count = int(value)
    print(f"{count}/{MAX_CONVERGE_GAP_PASSES} nonconverging passes")
    return 1 if count >= MAX_CONVERGE_GAP_PASSES else 0


def cmd_budget(args: argparse.Namespace) -> int:
    start, source = session_start(os.environ)
    environ = {SESSION_START_ENV: start, SESSION_LIMIT_ENV: os.environ.get(SESSION_LIMIT_ENV, "")}
    now = time.time()
    budget = session_budget(environ, now, args.reserve)
    if args.format == "hook":
        # The post_tool_use hook: never fails, prints only what the model should see.
        payload = _hook_payload()
        tool_name = payload.get("toolName") or payload.get("tool_name")
        tool_name = tool_name if isinstance(tool_name, str) else ""
        message = ""
        if budget["limited"]:
            agent_id = payload.get("agentId") or payload.get("agent_id")
            state = _hook_state(environ, agent_id if isinstance(agent_id, str) else "")
            try:
                last = int(state.read_text(encoding="utf-8")) if state and state.exists() else None
            except (OSError, ValueError):
                last = None
            message = hook_message(budget, tool_name, last)
            if message and budget["stop"] and state:
                try:
                    state.write_text(str(budget["minutes_left"]), encoding="utf-8")
                except OSError:
                    pass
        _hook_breadcrumb(now, tool_name, source, budget,
                         "stop" if message and budget["stop"] else "note" if message else "none")
        if message:
            print(json.dumps({"additionalContext": message}))
        return 0
    if args.format == "json":
        print(json.dumps(budget))
    elif not budget["limited"]:
        print(f"no session time limit ({SESSION_START_ENV} isn't set); the session scope still applies")
    elif budget["stop"]:
        print(f"stop: {budget['minutes_left']} of {budget['minutes_total']} minutes left, under the "
              f"{budget['reserve']}-minute reserve. Pause cleanly now: merge the default branch, log the pause, "
              "push, and refresh the status block.")
    else:
        print(f"continue: {budget['minutes_left']} of {budget['minutes_total']} minutes left "
              f"(reserve {budget['reserve']})")
    return 1 if budget["stop"] else 0


def cmd_check(args: argparse.Namespace) -> int:
    feature_dir = Path(args.feature_dir)
    path = _ledger(args.feature_dir)
    if not path.exists():
        print(f"FAIL {feature_dir.as_posix()}: missing {LEDGER}")
        return 1
    data, _ = _read(path)
    problems = [f"invalid value {e}" for e in _validate(data)]
    if kind_of(data) == "sdd" and not (feature_dir / "spec.md").exists():
        problems.append("spec.md is missing")
    if args.require == "merge":
        problems += merge_problems(feature_dir, data)
    if problems:
        print(f"FAIL {feature_dir.as_posix()}:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"OK   {feature_dir.as_posix()} (phase: {compute_phase(feature_dir, data)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func) -> argparse.ArgumentParser:
        p = sub.add_parser(name)
        p.add_argument("--feature-dir", required=True)
        p.set_defaults(func=func)
        return p

    init = add("init", cmd_init)
    init.add_argument("--issue")
    init.add_argument("--kind", choices=sorted(SCHEMAS), default="sdd")
    add("get", cmd_get).add_argument("key", nargs="?")
    add("set", cmd_set).add_argument("pairs", nargs="+")
    add("log", cmd_log).add_argument("message")
    add("phase", cmd_phase)
    add("status", cmd_status).add_argument("--format", choices=["markdown", "json"], default="markdown")
    add("check", cmd_check).add_argument("--require", choices=["any", "merge"], default="any")
    add("progress", cmd_progress).add_argument("--format", choices=["text", "json"], default="text")
    add("converge-limit", cmd_converge_limit)
    budget = sub.add_parser("budget")
    # Accepted so every subcommand takes the same arguments; the budget doesn't depend on the feature.
    budget.add_argument("--feature-dir")
    budget.add_argument("--reserve", type=int, default=DEFAULT_RESERVE_MINUTES)
    budget.add_argument("--format", choices=["text", "json", "hook"], default="text")
    budget.set_defaults(func=cmd_budget)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
