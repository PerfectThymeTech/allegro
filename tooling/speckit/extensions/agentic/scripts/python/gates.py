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
  gates.py check    --feature-dir DIR [--require any|merge] [--through STAGE]
  gates.py progress --feature-dir DIR [--format text|json]
  gates.py converge-limit --feature-dir DIR
  gates.py budget   [--feature-dir DIR] [--reserve MIN] [--format text|json|hook]

``progress`` counts the tasks in ``tasks.md`` and names the next open task and
the ``##`` section (phase) that holds it. ``budget`` reports the minutes left in a
Copilot cloud agent session on GitHub Actions. ``copilot-setup-steps.yml`` records the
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
from functools import lru_cache
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import types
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
                 "converge_gap_passes"},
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
        "ints": {"clarify_rounds"},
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

FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
LINE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$")
VERDICT_RE = re.compile(r"^\s*[-*]\s*\*\*Verdict\*\*\s*:\s*`?([a-z-]+)`?\s*$", re.MULTILINE)
TASK_RE = re.compile(r"^\s*- \[([ xX])\] (T\d+)\b")
TASK_LABELS_RE = re.compile(r"^(?:\s*\[(?:P|US\d+)\])+")
TEST_ID_RE = re.compile(
    r"(?:^|[\s`(])"
    r"((?!specs/)(?:[\w-]+/)*[\w.-]+\.\w+::"
    r"\w[\w-]*(?:(?:\.|::)\w[\w-]*)*(?:\[[^\]\s`]+\])?)"
    r"(?=[\s`,;)]|[.:](?:\s|$)|$)"
)
# The first repair task states its expected failure and names exactly one later fix task.
EXPECTED_FAILURE_RE = re.compile(
    r"\bexpect(?:s|ed(?:\s+(?:failure|mismatch|result))?)?\b\s*:?\s*([^;]*)", re.I)
FIX_TASK_RE = re.compile(r"\bfix(?:\s+task)?\s+(T\d+)\b", re.I)
# The linked task itself fixes or restores the behavior (not just a reference to a fix task) and reruns the test.
FIX_ACTION_RE = re.compile(r"\b(?:fix(?:es)?|restores?)\b(?!\s+(?:task\s+)?T\d+\b)", re.I)
RERUN_RE = re.compile(r"\bre-?runs?\b", re.I)
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
HISTORY_ENTRY_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} — (.+)$", re.MULTILINE)

MAX_CONVERGE_GAP_PASSES = 5
SESSION_START_ENV = "SDD_SESSION_START"
SESSION_LIMIT_ENV = "COPILOT_AGENT_TIMEOUT_MIN"
DEFAULT_SESSION_MINUTES = 59
# Enough to resolve a conflict with the default branch, push, and refresh the status block.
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


def _read(path: Path, *, trusted: bool = False) -> tuple[dict[str, str], str]:
    text = _regular_text(path, trusted=trusted)
    if not text:
        raise SystemExit(f"error: {path} must be a readable, nonempty regular file without symlinks")
    return _parse_ledger(text, path)


def _parse_ledger(text: str, path: Path) -> tuple[dict[str, str], str]:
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


HIGH_RISK = ("access", "security", "privacy", "breaking", "destructive", "irreversible")
IMPACTS = ("internalOnly", "intentChanged", "interaction", "interface", "data", *HIGH_RISK)
DESIGNS = ("research", "data model", "quickstart", "contract", "diagram")


# Secret scanners flag a quoted string of hex digits alone, so the documents label each full hash.
BARE_HASH_RE = re.compile(r'"([0-9a-f]{40}|[0-9a-f]{64})"')
HASH_LABEL_RE = re.compile(r"\A(?:commit:(?=[0-9a-f]{40}\Z)|sha256:(?=[0-9a-f]{64}\Z))")


def _label_hashes(message: str) -> str:
    return BARE_HASH_RE.sub(lambda m: f'"{"commit" if len(m[1]) == 40 else "sha256"}:{m[1]}"', message)


def _unique_fields(pairs: list[tuple]) -> dict:
    """Read a record from the documents, with its hashes unlabeled (older documents have no labels)."""
    fields = {key: HASH_LABEL_RE.sub("", value) if isinstance(value, str) else value for key, value in pairs}
    if len(fields) != len(pairs):
        raise ValueError("duplicate scope field")
    return fields


def _scope_record(feature_dir: Path) -> dict:
    return _parse_scope(_regular_text(feature_dir / "spec.md"))


def _parse_scope(text: str) -> dict:
    starts = list(re.finditer(r"(?m)^[ \t]*(?:`{3,}|~{3,})[ \t]*sdd-scope\b.*$", text))
    if len(starts) != 1 or starts[0].group().strip() != "```sdd-scope":
        raise ValueError("expected one sdd-scope fence")
    body = text[starts[0].end():]
    end = re.search(r"(?m)^ {0,3}```[ \t]*$", body)
    if not end:
        raise ValueError("unterminated sdd-scope")
    return _validate_scope(json.loads(body[:end.start()], object_pairs_hook=_unique_fields))


def _validate_scope(record: object) -> dict:
    if not isinstance(record, dict) or set(record) != {"repair", "expected", "source", "impact"}:
        raise ValueError("invalid scope fields")
    return record


def _substantive(value: object) -> bool:
    return (isinstance(value, str) and value.isprintable() and any(c.isalnum() for c in value)
            and not re.search(r"\[NEEDS CLARIFICATION|\b(?:TODO|TBD|TKTK)\b", value, re.I)
            and value.strip().lower() not in {"unknown", "n/a", "none", "placeholder"})


def _local_git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, capture_output=True,
                          check=True, encoding="utf-8", timeout=10,
                          env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}).stdout


def _pinned_document(root: Path, revision: str, name: str) -> str:
    """Read a regular file from local history only, never through a working-tree symlink."""
    path = root / name
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError("unsafe source path")
    return _historical_document(root, revision, name)


def _historical_document(root: Path, revision: str, name: str, *, allow_absent: bool = False) -> str:
    entry = _local_git(root, "ls-tree", revision, "--", name)
    if allow_absent and not entry:
        return ""
    if not entry.startswith(("100644 blob ", "100755 blob ")):
        raise ValueError("source is not a regular file")
    return _local_git(root, "cat-file", "blob", f"{revision}:{name}")


def _unquote(value: str) -> str:
    """Match _parse_ledger, which accepts single- or double-quoted values."""
    value = value.strip()
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'" else value


def _has_approval(text: str) -> bool:
    front = FRONT_RE.match(text)
    if not front or [_unquote(v) for v in re.findall(r"(?m)^approval:[ \t]*(.*)$", front[1])] != ["approved"]:
        return False
    approvers = [_unquote(v) for v in re.findall(r"(?m)^approved_by:[ \t]*(.*)$", front[1])]
    return (len(approvers) == 1 and _substantive(approvers[0])
            and re.fullmatch(r"@?[a-zA-Z0-9-]+", approvers[0]) is not None)


def _without_code(lines: list[str]) -> list[str]:
    """The same lines with fenced code emptied: a `# comment` in it is no heading."""
    fence, kept = "", []
    for line in lines:
        mark = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            kept.append("")
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
        elif mark and not (mark[1][0] == "`" and "`" in mark[2]):
            kept.append("")
            fence = mark[1]
        else:
            kept.append(line)
    return kept


def _anchored_statement(text: str, anchor: str, spec: bool) -> str:
    """The text of a line range, numbered requirement or Markdown chapter with its sub-chapters. '' unless the anchor
    names exactly one that says something before its first sub-chapter. A whole spec is no statement."""
    lines = text.splitlines()
    plain = _without_code(lines)
    heading = re.compile(r"^#{1,6} ")
    marker = re.compile(r"^(?:#{1,6} |[-*] )\*{0,2}(FR-\d+)\b\*{0,2}:?\s*(.*)$")
    line_range = re.fullmatch(r"L([1-9]\d{0,8})(?:-L([1-9]\d{0,8}))?", anchor)
    if line_range:
        start, end = int(line_range[1]) - 1, int(line_range[2] or line_range[1])
        if not start < end <= len(lines):
            return ""
        matches = [i for i in range(start, end) if marker.match(plain[i])] if spec else [start]
    elif spec:
        matches = [i for i, line in enumerate(plain) if (found := marker.match(line)) and found[1].lower() == anchor.lower()]
    else:
        matches = [i for i, line in enumerate(plain) if heading.match(line)
                   and re.sub(r"[^\w -]", "", line.lower()).strip().replace(" ", "-") == anchor.lower()]
    if len(matches) != 1:
        return ""
    first = matches[0]
    if line_range:
        stop = end
    else:
        # A heading of the same or a higher level ends it, or any heading if it's a list item.
        level = re.match(r"#*", plain[first]).end() or 6
        start, end = first, next((i for i in range(first + 1, len(lines)) if re.match(rf"^#{{1,{level}}} ", plain[i])
                                  or spec and marker.match(plain[i])), len(lines))
        stop = next((i for i in range(first + 1, end) if heading.match(plain[i])), end)
    said = [marker.match(plain[first])[2], *lines[first + 1:stop]] if spec else lines[start:stop]
    if not _filled("\n".join(said)):
        return ""
    # A chapter added behind the last one separates it with a blank line.
    while end > start and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[start:end])


def _still_stated(cited: str, text: str, anchor: str, spec: bool) -> bool:
    """Whether `text` still says what was `cited`: at the anchor or, for a line range, word for word at one other place."""
    if _anchored_statement(text, anchor, spec) == cited:
        return True
    if not re.fullmatch(r"L\d+(?:-L\d+)?", anchor):
        return False
    lines, wanted = text.splitlines(), cited.splitlines()
    size = len(wanted)
    found = [i + 1 for i in range(len(lines) - size + 1) if lines[i:i + size] == wanted]
    return len(found) == 1 and _anchored_statement(text, f"L{found[0]}-L{found[0] + size - 1}", spec) == cited


def _source_verified(feature_dir: Path, source: object, at: str = "") -> bool:
    """Check the pinned citation as of `at` (a grant revision) or the working tree.

    Reviewers still verify intent and binding authority.
    """
    if not isinstance(source, dict) or set(source) != {"kind", "revision", "reference", "authority"}:
        return False
    if not all(_substantive(v) for v in source.values()):
        return False
    kind, revision = source["kind"], source["revision"]
    if kind not in ("spec", "contract", "manual") or not re.fullmatch(r"[0-9a-f]{40}", revision):
        return False
    name, _, anchor = source["reference"].partition("#")
    if (not re.fullmatch(r"(?:[\w-]+/)*[\w.-]+\.md", name)
            or not re.fullmatch(r"[\w-]+", anchor)
            or name.startswith(f"specs/{feature_dir.name}/")):
        return False
    is_spec = kind == "spec"
    if is_spec != bool(re.fullmatch(r"specs/\d{3,}-[a-z0-9-]+/spec\.md", name)):
        return False
    ledger = Path(name).with_name(LEDGER).as_posix()

    def current(path: str) -> str:
        return _historical_document(root, at, path) if at else _regular_text(root / path)

    try:
        root = _checkout_root(Path.cwd())
        if root is None or not feature_dir.resolve().is_relative_to(root):
            return False
        _local_git(root, "merge-base", "--is-ancestor", revision, at or _history())
        # Only the cited part counts: other pull requests change the rest of the document (#427), also above it (#524).
        cited = _anchored_statement((_historical_document if at else _pinned_document)(root, revision, name), anchor, is_spec)
        if not cited or not _still_stated(cited, current(name), anchor, is_spec):
            return False
        if is_spec:
            return (_has_approval(_historical_document(root, revision, ledger))
                    and _has_approval(current(ledger)))
        return True
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False


def _impact_values(impact: object, problems: list[str]) -> dict[str, str]:
    if not isinstance(impact, dict) or not impact or impact.keys() - set(IMPACTS):
        problems.append("Missing or invalid impact record")
        return dict.fromkeys(IMPACTS, "unknown")
    values = {}
    for key in IMPACTS:
        item = impact.get(key)
        if (isinstance(item, dict) and set(item) == {"value", "fact"} and _substantive(item["fact"])
                and item["value"] in ("yes", "no", "unknown")):
            values[key] = item["value"]
        else:
            values[key] = "unknown"
        if values[key] == "unknown":
            problems.append(f"Unresolved impact: {key}")
    return values


NO_SCOPE = "Missing, malformed or duplicate sdd-scope"
UNVERIFIED = "Unverified requirement source"


def classify_scope(feature_dir: Path) -> dict:
    """Select cumulative evidence by stage without advancing gates or trusting a requested track."""
    try:
        scope = _scope_record(feature_dir)
    except (OSError, ValueError, RecursionError):
        scope = {}
    return _classify(feature_dir, scope)


def _diagram_waived(feature_dir: Path, at: str = "") -> bool:
    """Only one `Diagram decision: not required` line waives the diagram (Q12)."""
    try:
        if at:
            text = _historical_document(feature_dir.parent.parent, at, f"specs/{feature_dir.name}/spec.md")
            text = re.sub(r"<!--.*?(?:-->|\Z)", "", text, flags=re.S)
        else:
            text = _document(feature_dir / "spec.md")
    except EVIDENCE_ERRORS:
        return False
    return _label(text, "Diagram decision").strip(" \t*`.").lower() == "not required"


def _classify(feature_dir: Path, scope: dict, *, prior: bool = False,
              approved_impacts: set[str] | None = None, approved_repair: bool = False, at: str = "",
              approved_diagram: bool = False) -> dict:
    problems = [] if scope else [NO_SCOPE]

    repair = scope.get("repair")
    if scope and (not isinstance(repair, bool) or not _substantive(scope["expected"])):
        problems.append("Invalid repair flag or expected outcome")
    source = scope.get("source")
    proven = source is not None and _source_verified(feature_dir, source, at)
    if source is not None and not proven:
        reference = str(source.get("reference")) if isinstance(source, dict) else ""
        problems.append(f"{UNVERIFIED}: {reference}" if re.fullmatch(r"[\w./#-]+", reference) else UNVERIFIED)
    values = _impact_values(scope["impact"], problems) if scope else dict.fromkeys(IMPACTS, "unknown")

    # Uncertainty can add evidence, never remove it. Breaking interfaces and
    # destructive writes need their designs even if another flag denies them.
    possible = {key for key in IMPACTS[1:] if values[key] != "no"}
    if values["internalOnly"] == "yes" and any(values[key] == "yes" for key in possible):
        problems.append("Internal-only claim conflicts with other impacts")
    possible.update(approved_impacts or ())
    for trigger, design in (("breaking", "interface"), ("destructive", "data")):
        if trigger in possible:
            possible.add(design)
            if values[trigger] == "yes" and values[design] == "no":
                problems.append(f"{trigger} conflicts with {design}=no")

    # Only an approved spec is independently binding; a manual or contract
    # citation is a valid requirement link but its authority is self-asserted.
    binding = proven and source["kind"] == "spec"
    if possible.intersection(HIGH_RISK) or "high-risk" in possible:
        track = "high-risk"
    elif not prior and repair is True and binding and values["internalOnly"] == "yes" and not possible and not problems:
        track = "lightweight"
    else:
        track = "standard"
    if not scope:
        reason = problems[0]
    elif possible:
        reasons = [key + (" unknown" if values[key] == "unknown" else "")
                   for key in IMPACTS if key in possible]
        if "high-risk" in possible:
            reasons.append("previously approved high-risk evidence")
        reason = ", ".join(reasons)
    elif track == "lightweight":
        reason = "Internal repair of one documented requirement"
    elif prior and repair is True and proven and values["internalOnly"] == "yes":
        reason = "Previously approved full design"
    elif repair is True and proven and not binding:
        reason = f"No independent binding proof for the {source['kind']} source; only an approved spec selects lightweight"
    else:
        reason = problems[0] if problems else "No proven internal repair"

    due = _obligations(track, possible, approved_repair or repair is not False)
    # Missing, duplicate, unknown or unreadable decisions keep the diagram; an approved one stays.
    if "interaction" in possible and (approved_diagram or not _diagram_waived(feature_dir, at)):
        due["plan"].extend(["diagram", "diagram index"])
    required = [item for stage in due.values() for item in stage]
    return {"track": track, "reason": reason, "due": due, "required": required,
            "omitted": [item for item in DESIGNS if item not in required], "problems": problems}


def _obligations(track: str, possible: set[str], repair: bool) -> dict[str, list[str]]:
    clarify = ["spec", "ledger", "scope", "expected outcome"]
    plan = ["plan", "rationale", "checks"]
    due = {"clarify": clarify, "plan": plan, "tasks": ["tasks"]}
    if repair:
        clarify.append("requirement link")
        due["tasks"].append("reproducer and linked fix")
        due["first task"] = ["failed reproduction"]
    if track != "lightweight":
        plan.extend(["research", "data model", "quickstart"])
    if "interaction" in possible:
        clarify.append("visual decision")
        plan.extend(["flow", "layout", "reading order", "accessible use"])
    if "interface" in possible:
        plan.extend(["contract", "compatibility"])
    if "data" in possible:
        plan.extend(["integrity", "transition"])
    if "intentChanged" in possible:
        clarify.append("acceptance scenarios")
    if track == "high-risk":
        plan.extend(["impact", "rollout", "success and failure checks", "recovery"])
    due["completion"] = ["passing regression", "current scope"] if repair else ["current scope"]
    return due


STAGES = ("clarify", "plan", "tasks", "first task", "implementation", "completion")
EVIDENCE_ERRORS = (OSError, ValueError, RuntimeError, RecursionError, subprocess.SubprocessError)
ARTIFACTS = {"spec": "spec.md", "plan": "plan.md", "tasks": "tasks.md", "ledger": LEDGER,
             "research": "research.md", "data model": "data-model.md", "quickstart": "quickstart.md"}


@lru_cache(maxsize=32)
def _checkout_root(cwd: Path) -> Path | None:
    try:
        result = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True,
                                check=True, encoding="utf-8", timeout=10,
                                env={key: value for key, value in os.environ.items()
                                     if not key.startswith("GIT_")})
        return Path(result.stdout.strip()).resolve()
    except (OSError, subprocess.SubprocessError):
        return None


def _regular_text(path: Path, *, trusted: bool = False) -> str:
    try:
        resolved = path.resolve()
        root = _checkout_root(Path.cwd())
        inside_checkout = root is not None and resolved.is_relative_to(root)
        if path.absolute() == resolved and (trusted or inside_checkout) and resolved.is_file():
            return resolved.read_text(encoding="utf-8")
    except EVIDENCE_ERRORS:
        pass
    return ""


def _document(path: Path) -> str:
    return re.sub(r"<!--.*?(?:-->|\Z)", "", _regular_text(path), flags=re.S)


def _entries(body: str, name: str) -> list[str]:
    return [entry[len(name) + 1:] for entry in HISTORY_ENTRY_RE.findall(body.partition("## History")[2])
            if entry.startswith(name + " ")]


def _history() -> str:
    ref = os.environ.get("APPROVAL_HISTORY") or "HEAD"
    if ref != "HEAD" and not re.fullmatch("[0-9a-f]{40}", ref):
        raise ValueError("Invalid PR history")
    return ref


def _snapshot(feature: Path, revision: str = "") -> str:
    """Identify checked code before the task/ledger commit, excluding the feature's own evidence."""
    root = feature.parent.parent
    exclude = f":(exclude){feature.parent.name}/{feature.name}/"
    if revision:
        files = _local_git(root, "ls-tree", "-r", "--format=%(objectmode) %(objectname) %(path)", revision)
    else:
        _local_git(root, "diff", "--quiet", "--", ".", exclude)
        if _local_git(root, "ls-files", "--others", "--exclude-standard", "--", ".", exclude):
            raise ValueError("Unstaged files")
        head = _history()
        if head != "HEAD":
            # CI independently verifies the exact union of disjoint member changes.
            # Never use that exception for a different checkout or a changed index.
            group = os.environ.get("SDD_QUEUE_HEAD")
            if group:
                if _local_git(root, "rev-parse", "HEAD").strip() != group:
                    raise ValueError("stale queue checkout")
                _local_git(root, "diff", "--cached", "--quiet", group, "--")
            else:
                _local_git(root, "diff", "--cached", "--quiet", head, "--", ".", ":(exclude)specs/")
            return _snapshot(feature, head)
        files = _local_git(root, "ls-files", "--format=%(objectmode) %(objectname) %(path)")
    prefix = f"{feature.parent.name}/{feature.name}/"
    records = [line for line in files.splitlines() if not line.split(" ", 2)[2].startswith(prefix)]
    return "snapshot:" + hashlib.sha256("\n".join(records).encode()).hexdigest()


def _approvals(feature: Path, data: dict) -> list[dict]:
    """Collect actual grants, not later commits that merely carried the approved flag."""
    root, name = feature.parent.parent, f"specs/{feature.name}"
    ref = _history()
    approved = data.get("approval") == "approved"
    if not approved and ref == "HEAD":
        if not (root / ".git").exists() or not _local_git(root, "rev-parse", "--revs-only", ref):
            return []
    history = _local_git(root, "log", "--reverse", "--format=%H", ref, "--", f"{name}/{LEDGER}")
    if history and _local_git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("shallow approval history")
    grants = []
    records = {}
    active = None
    for commit in history.splitlines():
        text = _pinned_document(root, commit, f"{name}/{LEDGER}")
        try:
            fields, body = _parse_ledger(text, feature / LEDGER)
        except SystemExit as exc:
            raise ValueError("invalid historical ledger") from exc
        # A missing historical scope can be verified during a reset. Retain
        # the first recording revision even if a later ledger drops the line.
        for entry in _entries(body, "reassessment"):
            records.setdefault(entry, commit)
        if fields.get("approval") != "approved":
            if grants:
                grants[-1]["resets"].append((commit, fields))
            active = None
            continue
        if not active:
            active = {"revision": commit, "by": fields.get("approved_by"), "records": records, "resets": []}
            grants.append(active)
        if not active["by"] or active["by"] != fields.get("approved_by"):
            raise ValueError("unverified approver")
    if approved and (not active or data.get("approved_by") != active["by"]):
        raise ValueError("missing grant")
    return grants


def _plan_matches(plan: str, decision: dict) -> bool:
    try:
        inputs = json.loads(_label(plan, "Evidence"), object_pairs_hook=_unique_fields)
        return inputs == {key: decision[key] for key in ("track", "reason", "required")}
    except EVIDENCE_ERRORS:
        return False


def _declared_floor(plan: str) -> set[str]:
    """Recover recognizable obligations even if a declaration disagrees with the spec."""
    items = set()
    for line in re.findall(r"(?im)^Evidence:[ \t]*(.*)$", plan):
        try:
            claim = json.loads(line, object_pairs_hook=_unique_fields)
        except (ValueError, RecursionError):
            continue
        if not isinstance(claim, dict):
            continue
        if claim.get("track") in ("standard", "high-risk"):
            items.add(claim["track"])
        required = claim.get("required")
        if isinstance(required, list):
            items.update(item for item in required if isinstance(item, str))
    return items


def _design_lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.replace("\r\n", "\n").strip("\n").split("\n")]


def _task_text(text: str) -> tuple[dict[str, list[str]], set[str]]:
    """Match CI's task blocks and list-wide lines, ignoring checkbox state."""
    tasks = {}
    other = set()
    current = None
    for line in _design_lines(text):
        line = re.sub(r"^(\s*[-*] )\[[ xX]\] ", r"\1", line)
        if not line:
            continue
        match = re.match(r"^\s*[-*] (T\d+)\b", line)
        if match:
            current = tasks.setdefault(match[1], [])
            current.append(line)
        elif current is not None and line[0].isspace():
            current.append(line)
        else:
            current = None
            other.add(line)
    return tasks, other


RESET_STAGES = ("clarify", "plan", "tasks", "analyze", "approval", "implement", "converge")


def _design_change(before: dict, after: dict) -> str:
    if _design_lines(before["spec"]) != _design_lines(after["spec"]):
        return "clarify"
    approved, constraints = _task_text(before["tasks"])
    current, remaining = _task_text(after["tasks"])
    if _design_lines(before["plan"]) != _design_lines(after["plan"]) or not constraints <= remaining:
        return "tasks"
    if any(current.get(key) != block for key, block in approved.items()):
        return "analyze"
    return ""


def _pending_from(stage: str, fields: dict) -> bool:
    return bool(stage and not fields.get("approved_by")
                and all(fields.get(key) == "pending" for key in RESET_STAGES[RESET_STAGES.index(stage):]))


def _advance_reset(outstanding: str, before: dict, after: dict, fields: dict) -> str:
    # Only a pending row on the edited design or a later revision can clear it.
    change = _design_change(before, after)
    required = min(filter(None, (outstanding, change)), key=RESET_STAGES.index, default="")
    return "" if _pending_from(required, fields) else required


def _prior_scopes(feature: Path, grant: dict, body: str, active: bool) -> tuple[list[dict], dict]:
    """Only genuine pre-scope approvals can use reassessments instead of an approved fence."""
    root, revision = feature.parent.parent, grant["revision"]
    installed = ".specify/extensions/agentic/scripts/python/gates.py"
    if ("sdd-scope" in _local_git(root, "cat-file", "blob", f"{revision}:{installed}")
            or _local_git(root, "log", "-G", "sdd-scope", "--format=%H", _history() if active else revision,
                          "--", f"specs/{feature.name}/spec.md")):
        raise ValueError("missing approved scope")
    scopes = []
    verified = False
    for entry, commit in grant["records"].items():
        record = json.loads(entry, object_pairs_hook=_unique_fields)
        if isinstance(record, dict) and record.get("approval") == revision:
            # A pre-task comparison can share a commit with a later, changed
            # snapshot. Retain every impact, but require a verified comparison.
            if not verified and _substantive(record.get("changes")):
                verified = record.get("snapshot") == _snapshot(feature, commit)
            scopes.append(_validate_scope(record.get("scope")))
    if not active:
        return (scopes if verified else []), {}
    entries = _entries(body, "reassessment")
    record = json.loads(entries[-1], object_pairs_hook=_unique_fields) if entries else {}
    if (not isinstance(record, dict) or record.get("approval") != revision
            or not _substantive(record.get("changes")) or record.get("snapshot") != _snapshot(feature)):
        raise ValueError("unverified reassessment")
    scopes.append(_validate_scope(record.get("scope")))
    return scopes, record


def _approved_evidence(feature: Path, data: dict, body: str) -> tuple[dict, dict, dict, str]:
    """Replay the cumulative minimum through resets, using the PR history even in a queue."""
    root = feature.parent.parent
    name = f"specs/{feature.name}"
    grants = _approvals(feature, data)
    impacts = set()
    full = repair = diagram = False
    prior = {}
    unresolved = []
    previous, resets = None, []
    outstanding = ""
    invalid_metadata = ""
    approved_plan = None

    def design_at(revision: str) -> dict:
        # Only a successful tree lookup proving absence can enter plan recovery.
        return {"spec": _local_git(root, "cat-file", "blob", f"{revision}:{name}/spec.md"),
                "plan": _historical_document(root, revision, f"{name}/plan.md", allow_absent=True),
                "tasks": _local_git(root, "cat-file", "blob", f"{revision}:{name}/tasks.md")}

    def replay(before: dict, after: dict, fields: dict) -> str:
        pending = outstanding
        for commit, row in resets:
            interim = design_at(commit)
            pending = _advance_reset(pending, before, interim, row)
            before = interim
        return _advance_reset(pending, before, after, fields)

    def keep_reason(result: dict, plan: str, scope: dict) -> None:
        # An approval changes the reason the classifier gives, not the one in the plan it approved.
        if approved_plan and approved_plan[:2] == (plan, scope):
            result["reason"] = approved_plan[2]

    for grant in grants:
        revision = grant["revision"]
        design = design_at(revision)
        if previous:
            outstanding = replay(previous, design, {})
            if not outstanding:
                invalid_metadata = ""
        previous, resets = design, grant["resets"]
        has_scope = re.search(r"(?m)^[ \t]*(`{3,}|~{3,})[ \t]*sdd-scope\b", design["spec"])
        original = None
        if has_scope:
            try:
                original = _parse_scope(design["spec"])
            except (ValueError, RecursionError):
                pass
        if has_scope and original is None:
            # An invalid approved record keeps every plausible obligation and replay
            # continues; only a complete reset and fresh valid approval clear it.
            full = repair = True
            impacts.update(IMPACTS[1:])
            diagram |= bool(_declared_floor(design["plan"]) & {"diagram", "diagram index"})
            outstanding = "clarify"
            invalid_metadata = f"sdd-scope at {revision}"
            scopes = []
        elif has_scope:
            # Judge each grant by its own revision; the current scope is checked against today below.
            approved = _classify(feature, original, prior=full, approved_impacts=impacts,
                                 approved_repair=repair, at=revision, approved_diagram=diagram)
            diagram |= "diagram" in approved["required"]
            full = approved["track"] != "lightweight"
            keep_reason(approved, design["plan"], original)
            matches = _plan_matches(design["plan"], approved)
            approved_plan = (design["plan"], original, approved["reason"]) if matches else None
            if not matches:
                # Keep the obligations derived from the actual approved scope.
                # A later full reset can repair the metadata, not erase that scope.
                outstanding = "clarify"
                invalid_metadata = f"Evidence: at {revision}"
                declared = _declared_floor(design["plan"])
                full |= bool(declared & {"standard", "research", "data model", "quickstart"})
                repair |= bool(declared & {"requirement link", "reproducer and linked fix",
                                           "failed reproduction", "passing regression"})
                diagram |= bool(declared & {"diagram", "diagram index"})
                for impact, items in {
                    "interaction": {"visual decision", "flow", "layout", "reading order", "accessible use"},
                    "interface": {"contract", "compatibility"},
                    "data": {"integrity", "transition"},
                    "intentChanged": {"acceptance scenarios"},
                    "high-risk": {"high-risk", "impact", "rollout", "success and failure checks", "recovery"},
                }.items():
                    if declared & items:
                        impacts.add(impact)
            scopes = [original]
        else:
            full = True
            if not design["plan"].strip():
                outstanding = "clarify"
                invalid_metadata = f"Evidence: at {revision}"
            scopes, prior = _prior_scopes(feature, grant, body, not resets and data.get("approval") == "approved")
            if not scopes:
                impacts.update(IMPACTS[1:])
                repair = True
                unresolved.append(revision)
            if prior and any(old != prior["scope"] for old in scopes):
                outstanding = "clarify"
        for old in scopes:
            values = _impact_values(old["impact"], [])
            impacts.update(key for key in IMPACTS[1:] if values[key] != "no")
            repair |= old["repair"] is not False
        diagram |= "interaction" in impacts and not _diagram_waived(feature, revision)
    if previous:
        current = {key: _regular_text(feature / f"{key}.md") for key in previous}
        outstanding = replay(previous, current, data)
    scope = prior["scope"] if prior else _scope_record(feature)
    decision = _classify(feature, scope, prior=full, approved_impacts=impacts,
                         approved_repair=repair, approved_diagram=diagram)
    if previous:
        keep_reason(decision, current["plan"], scope)
    for revision in unresolved:
        decision["problems"].append(f"Unverified historical scope for {revision}")
    if outstanding:
        if invalid_metadata:
            decision["problems"].append(f"Unverified approval history: invalid {invalid_metadata}")
        keys = RESET_STAGES[RESET_STAGES.index(outstanding):]
        reset = " ".join(f"{key}=pending" for key in keys) + " approved_by="
        decision["reopen"] = reset
        decision["problems"].append("Stale approval history; reopen " + reset)
    if grants and data.get("approval") == "pending":
        decision["reopened"] = True
    return decision, scope, prior, grants[-1]["revision"] if grants else ""


def _label(text: str, name: str) -> str:
    matches = re.findall(rf"(?im)^{re.escape(name)}:[ \t]*(.*)$", text)
    return matches[0].strip() if len(matches) == 1 else ""


def _filled(text: str) -> bool:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.lstrip().startswith(("#", "```", "~~~")):
            continue
        # A table's header names the fields; only its data rows supply evidence.
        if "|" in line and index + 1 < len(lines):
            cells = lines[index + 1].strip().strip("|").split("|")
            if "|" in lines[index + 1] and all(re.fullmatch(r":?-+:?", cell.strip()) for cell in cells):
                continue
        value = line.strip(" \t*-`")
        if _substantive(value) and not value.endswith(":"):
            return True
    return False


def _observation_revision(feature: Path, observation: dict, entry: str) -> str:
    root = feature.parent.parent
    revision = observation["revision"]
    if re.fullmatch("[0-9a-f]{40}", revision):
        _local_git(root, "merge-base", "--is-ancestor", revision, _history())
        return revision
    if not re.fullmatch("snapshot:[0-9a-f]{64}", revision):
        raise ValueError("Invalid checked revision")
    # Before the task push this is the index. Afterwards verify the tree of the newest commit that recorded the
    # entry. Read what each commit changed in the ledger, because `git log -S` misses some entries (#419).
    commit = ""
    for change in _local_git(root, "log", "--format=%x00%H", "-p", "--text", "--no-color", "--no-ext-diff", "--no-textconv",
                             _history(), "--", f"specs/{feature.name}/{LEDGER}").split("\0")[1:]:
        candidate, *lines = change.split("\n")
        signs = [line[0] for line in lines if entry in line]
        if signs.count("+") > signs.count("-"):
            commit = candidate
            break
    if revision != _snapshot(feature, commit):
        raise ValueError("Stale checked revision")
    return commit


def _converged_head(data: dict, body: str) -> str:
    """The commit that the finished pass tested, or an empty string while the current code still counts."""
    try:
        record = json.loads(_entries(body, "final-reassessment")[-1], object_pairs_hook=_unique_fields)
        head = record["request"]["selection"]["snapshot"]["head"]
        return head if data.get("converge") == "converged" and re.fullmatch("[0-9a-f]{40}", head) else ""
    except (*EVIDENCE_ERRORS, KeyError, TypeError, IndexError):
        return ""


def _observations(feature: Path, body: str, scope: dict, test_id: str, at: str = "") -> tuple[bool, bool]:
    """Judge the observations by the code and test now, or `at` the commit that the finished pass tested."""
    root = feature.parent.parent
    file = test_id.partition("::")[0]
    red = None
    passed = False
    entries = HISTORY_ENTRY_RE.findall(body.partition("## History")[2])
    if at:
        # Records from after the finished pass don't undo what it checked.
        entries = entries[:max(i for i, entry in enumerate(entries) if entry.startswith("final-reassessment "))]
    for entry in entries:
        name, _, payload = entry.partition(" ")
        if name not in ("reproduction", "regression"):
            continue
        passed = False
        failing = name == "reproduction"
        if failing:
            red = None
        try:
            obs = json.loads(payload, object_pairs_hook=_unique_fields)
            if (not isinstance(obs, dict) or set(obs) != {"requirement", "test", "revision", "expected",
                                                         "actual", "result"}
                    or not all(_substantive(value) for value in obs.values())
                    or obs["requirement"] != scope["source"]["reference"] or obs["expected"] != scope["expected"]
                    or obs["result"] != ("fail" if failing else "pass")
                    or (obs["actual"] == obs["expected"]) == failing
                    or obs["test"] != test_id):
                continue
            revision = _observation_revision(feature, obs, entry)
            test = _pinned_document(root, at, file) if at else _regular_text(root / file)
            if not test.strip() or (revision and _pinned_document(root, revision, file) != test):
                continue
            # Restoring only the working copy must not hide a different staged module.
            if revision and not at:
                _local_git(root, "--literal-pathspecs", "diff", "--cached", "--quiet", revision, "--", file)
            elif not revision:
                _local_git(root, "--literal-pathspecs", "ls-files", "--error-unmatch", "--", file)
            if failing:
                red = revision
            elif red and red != revision:
                if revision:
                    _local_git(root, "merge-base", "--is-ancestor", red, revision)
                passed = _snapshot(feature, revision) == _snapshot(feature, at)
        except EVIDENCE_ERRORS:
            continue
    return red is not None, passed


def _task_blocks(text: str) -> dict[str, str]:
    """Each task's checkbox line with its indented lines, by task ID."""
    blocks, current = {}, None
    for line in text.splitlines():
        match = TASK_RE.match(line)
        if match:
            current = match[2]
            blocks[current] = line
        elif current and line[:1].isspace() and line.strip():
            blocks[current] += "\n" + line
        else:
            current = None
    return blocks


def _due_stage(data: dict, tasks: list[str], through: str) -> int:
    stage = STAGES.index(through) + 1 if through else 0
    if data.get("clarify") == "passed":
        stage = max(stage, 1)
    if data.get("plan") == "done":
        stage = max(stage, 2)
    if (data.get("tasks") == "done" or data.get("analyze") == "passed"
            or data.get("approval") == "approved" or data.get("implement") != "pending"):
        stage = max(stage, 3)
    if any(TASK_RE.match(line)[1].lower() == "x" for line in tasks):
        stage = max(stage, 4)
    if data.get("implement") == "done":
        stage = max(stage, 5)
    if data.get("converge") == "converged":
        stage = 6
    return stage


# convergence.py's assess result. Only an eligible full pass with complete coverage,
# no repairs and every applicable check successful can back the final proof. A check that the
# merge waits for may still be pending; convergence.py decides that.
PASS_RESULT_FIELDS = {"type", "reason", "checked", "omitted", "missing", "checks", "failed", "repairs",
                      "next", "eligible"}


def _eligible_pass(result) -> bool:
    return (isinstance(result, dict) and set(result) == PASS_RESULT_FIELDS
            and result["type"] == "full" and result["next"] == "eligible" and result["eligible"] is True
            and isinstance(result["checked"], list) and bool(result["checked"])
            and all(_substantive(key) for key in result["checked"])
            and result["omitted"] == [] and result["missing"] == [] and result["failed"] == []
            and isinstance(result["checks"], dict) and bool(result["checks"])
            and all(outcome in ("success", "pending") for outcome in result["checks"].values())
            and result["repairs"] == {"action": "none"})


def _convergence() -> types.ModuleType:
    """convergence.py from this extension, so proof is recomputed rather than copied (no bytecode cache)."""
    path = Path(__file__).with_name("convergence.py")
    module = types.ModuleType("sdd_convergence")
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    return module


def _digest(path: Path) -> str:
    if path.is_symlink() or path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("unsafe pass input")
    return hashlib.sha256(path.read_bytes()).hexdigest()


SPEC_KEYS = {"requirements": re.compile(r"\*\*(FR-\d+)\*\*"), "success": re.compile(r"\*\*(SC-\d+)\*\*")}


def _branch_changed_constitution(root: Path, tested: str, history: str, name: str) -> bool:
    base = os.environ.get("BASE_SHA", "")
    if base and not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("Invalid base revision")
    if not base:
        for ref in ("refs/remotes/origin/HEAD", "refs/remotes/origin/main"):
            try:
                base = _local_git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()
                break
            except subprocess.CalledProcessError:
                continue
    # Walk all PR-owned parents: inherited edits are seen at their origin, while combined diffs detect
    # edits made by the merge itself. Only the verified base history is excluded.
    exclude = [f"^{base}^{{commit}}"] if base else []
    return bool(_local_git(root, "log", "--full-history", "--diff-merges=combined", "--no-renames",
                           "--name-only", "--format=", f"{tested}..{history}", *exclude, "--", name).strip())


def _pass_proof(feature: Path, request, ordinal: int, approval: str, code: str = "") -> bool:
    """Recompute the pass from its assess request and bind it to this feature, approval and design, and to the
    `code` it was recorded for: by default the code checked now."""
    root = feature.parent.parent
    try:
        if not isinstance(request, dict) or type(request.get("ordinal")) is not int or request["ordinal"] != ordinal:
            return False
        convergence, selection = _convergence(), request["selection"]
        snapshot, sources = selection["snapshot"], selection["sources"]
        convergence._snapshot(snapshot)
        files = {"spec": feature / "spec.md", "plan": feature / "plan.md", "tasks": feature / "tasks.md"}
        if (snapshot["feature"] != feature.name or snapshot["approval"] != approval
                or any(snapshot["inputs"][key] != _digest(path) for key, path in files.items())):
            return False
        # The tested commit is in this history and its code (outside the feature's evidence) is the expected code.
        head = snapshot["head"]
        history = _history()
        _local_git(root, "merge-base", "--is-ancestor", head, history)
        _local_git(root, "rev-parse", "--verify", "--quiet", snapshot["base"] + "^{commit}")
        if (_local_git(root, "rev-parse", "--verify", "--quiet", head + "^{tree}").strip() != snapshot["tree"]
                or _snapshot(feature, head) != (code or _snapshot(feature))):
            return False
        awaited = None
        if any(result["outcome"] == "pending" for result in request["results"].values()):
            # Pending evidence is governed by the configuration of the tested commit, not the checkout.
            awaited = convergence.awaited_check(
                _historical_document(root, head, convergence.RULESET, allow_absent=True),
                _historical_document(root, head, convergence.WORKING_RULES, allow_absent=True),
            )
        if not _eligible_pass(convergence.assess(request, awaited)):
            return False
        # The pass used the tested commit's constitution. Later changes from the default branch don't undo it;
        # the pull request's own changes do.
        name = ".specify/memory/constitution.md"
        constitution = _historical_document(root, head, name).encode()
        if (snapshot["inputs"]["constitution"] != hashlib.sha256(constitution).hexdigest()
                or _branch_changed_constitution(root, head, history, name)):
            return False
        spec = _document(feature / "spec.md")
        tasks = {TASK_RE.match(line)[2] for line in _document(feature / "tasks.md").splitlines()
                 if TASK_RE.match(line)}
        return (set(sources["tasks"]) == tasks
                and all(set(pattern.findall(spec)) <= set(sources[key]) for key, pattern in SPEC_KEYS.items()))
    except (KeyError, TypeError, AttributeError, IndexError):
        return False


def _final_proof(feature: Path, data: dict, body: str, approval: str) -> bool:
    entries = _entries(body, "final-reassessment")
    if (not entries or not approval or data.get("approval") != "approved"
            or data.get("implement") != "done" or data.get("converge") not in ("in-progress", "converged")):
        return False
    try:
        record = json.loads(entries[-1], object_pairs_hook=_unique_fields)
        if not isinstance(record, dict):
            return False
        # The prospective check runs before the loop commits the new ordinal.
        ordinal = int(data.get("converge_passes", "0")) + (data["converge"] == "in-progress")
        # A finished pass stays valid for the code it checked: review fixes afterwards need no new pass.
        code = record.get("snapshot") if data["converge"] == "converged" else _snapshot(feature)
        return (record.get("type") == "full"
                and type(record.get("pass")) is int and record["pass"] == ordinal > 0
                and record.get("approval") == approval and _substantive(record.get("changes"))
                and bool(code) and record.get("snapshot") == code
                and _pass_proof(feature, record.get("request"), ordinal, approval, code))
    except EVIDENCE_ERRORS:
        return False


def _design_evidence(docs: dict, decision: dict, prior: dict, contracts: list[str] = ()) -> dict:
    plan = docs["plan"]
    valid = {key: _filled(value) for key, value in docs.items()}
    valid["contract"] = bool(contracts) and all(_filled(text) for text in contracts)
    if not prior:
        valid["plan"] &= _plan_matches(plan, decision)
    locations = {"visual decision": "spec", "acceptance scenarios": "spec", "compatibility": "contract",
                 "integrity": "data model", "transition": "data model"}
    excerpts = prior.get("excerpts", {})
    for item in decision["due"]["plan"] + ["visual decision", "acceptance scenarios"]:
        if item in ARTIFACTS or item == "contract":
            continue
        location = locations.get(item, "plan")
        texts = contracts if location == "contract" else [docs.get(location, "")]
        excerpt = excerpts.get(item) if isinstance(excerpts, dict) else None
        # Older designs may supply an exact excerpt, but only for the document it came from.
        valid[item] = bool(texts) and all(
            _filled(_label(text, item)) or (
                isinstance(excerpt, str) and _filled(excerpt) and excerpt in " ".join(text.split())
            )
            for text in texts
        )
    return valid


def evidence(feature: Path, data: dict, body: str, through: str = "") -> dict:
    """Report obligations for generation, but enforce only claimed or prospective stages."""
    feature = feature.absolute()
    docs = {key: _document(feature / name) for key, name in ARTIFACTS.items()}
    try:
        decision, scope, prior, approval = _approved_evidence(feature, data, body)
    except EVIDENCE_ERRORS:
        scope, prior, approval = {}, {}, ""
        decision = _classify(feature, scope)
        if data.get("approval") == "approved":
            decision["problems"].append("Unverified approval history; reopen clarify=pending and downstream gates")
    files = [name for key, name in ARTIFACTS.items() if docs[key]]
    contracts = feature / "contracts"
    contract_texts = []
    if not contracts.is_symlink() and contracts.is_dir():
        for path in sorted(contracts.glob("*.md")):
            text = _document(path) if re.fullmatch(r"[\w.-]+\.md", path.name) else ""
            contract_texts.append(text)
            if _filled(text):
                files.append("contracts/" + path.name)
    tasks = [line for line in docs["tasks"].splitlines() if TASK_RE.match(line)]
    first = tasks[0] if tasks else ""
    # Old ticks are not claims about the new design while its gates are reopened.
    stage = _due_stage(data, [] if decision.get("reopened") else tasks, through)

    valid = _design_evidence(docs, decision, prior, contract_texts)
    valid["scope"] = valid["current scope"] = not decision["problems"]
    if stage == len(STAGES):
        valid["current scope"] = valid["current scope"] and _final_proof(feature, data, body, approval)
    valid["expected outcome"] = _substantive(scope.get("expected"))
    source = scope.get("source")
    valid["requirement link"] = bool(source) and not any(p.startswith(UNVERIFIED) for p in decision["problems"])
    # Unlike an empty label, a task may end in a colon that introduces its indented details.
    texts = [TASK_LABELS_RE.sub("", line[TASK_RE.match(line).end():]) for line in tasks]
    valid["tasks"] = bool(tasks) and all(_substantive(text.strip(" \t*-`:")) for text in texts)
    if valid["requirement link"]:
        anchor = source["reference"].split("#")[1]
        test_ids = set(TEST_ID_RE.findall(first))
        test_id = test_ids.pop() if len(test_ids) == 1 else ""
        fixes = set(FIX_TASK_RE.findall(first))
        later = {TASK_RE.match(line)[2] for line in tasks[1:]}
        names_anchor = re.compile(rf"(?<!\w){re.escape(anchor)}(?!\w)", re.I)
        # The linked task plans the fix for the same requirement and reruns the same complete test.
        blocks = _task_blocks(docs["tasks"])
        fix = blocks.get(next(iter(fixes)), "") if len(fixes) == 1 else ""
        valid["reproducer and linked fix"] = bool(
            test_id and re.search(r"\b(reproduce|reproducer|failing test)\b", first, re.I)
            and names_anchor.search(first)
            and any(_substantive(match.strip().rstrip(".").strip())
                    for match in EXPECTED_FAILURE_RE.findall(first))
            and len(fixes) == 1 and fixes <= later
            and names_anchor.search(fix) and FIX_ACTION_RE.search(fix)
            and any(test_id in TEST_ID_RE.findall(line[rerun.end():])
                    for line in fix.splitlines() for rerun in RERUN_RE.finditer(line)))
        # Approved repair obligations persist after a reset to repair=false, so check them whenever due.
        if stage >= 4 and "failed reproduction" in decision["required"] and test_id:
            valid["failed reproduction"], valid["passing regression"] = _observations(
                feature, body, scope, test_id, _converged_head(data, body))

    # Both stages check the existing completion items. Only the final check
    # strengthens "current scope" to require proof from a full pass.
    due = STAGES if stage >= STAGES.index("implementation") + 1 else STAGES[:stage]
    decision["missing"] = [item for key in due for item in decision["due"].get(key, [])
                           if not valid.get(item)]
    # Without the block every impact counts as unknown, so the rest of the list says nothing yet.
    if NO_SCOPE in decision["problems"] and "scope" in decision["missing"]:
        try:
            _scope_record(feature)
        except EVIDENCE_ERRORS:
            decision["missing"] = [item for item in decision["missing"] if item in ("spec", "scope")]
            decision["problems"][decision["problems"].index(NO_SCOPE)] = (
                "spec.md needs exactly one valid `sdd-scope` block, as step 6 of `/speckit-specify` describes. "
                "The other evidence is checked after that")
    decision["links"] = [f"specs/{feature.name}/{name}" for name in files]
    return decision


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
        if "[NEEDS CLARIFICATION" in _regular_text(spec):
            problems.append("spec.md still contains [NEEDS CLARIFICATION] markers")
        tasks = feature_dir / "tasks.md"
        if tasks.exists():
            unchecked = re.findall(r"^\s*- \[ \] (T\d+)", _regular_text(tasks), re.MULTILINE)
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
    """Tasks done and total, the next open task, its phase (the ``##`` section that holds it), and how many
    tasks are open in that phase."""
    tasks = feature_dir / "tasks.md"
    result = {"exists": tasks.exists(), "done": 0, "total": 0, "next": "", "phase": "", "phase_open": 0}
    if not tasks.exists():
        return result
    section, open_tasks = "", {}
    for line in _regular_text(tasks).splitlines():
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
        open_tasks[section] = open_tasks.get(section, 0) + 1
    result["phase_open"] = open_tasks.get(result["phase"], 0)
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
                "cleanly now as the active Spec Kit command describes: log the pause with "
                "`gates.py log \"paused ...: session time budget\"`, commit everything, push once "
                "(`report_progress` in a cloud agent session), refresh the status block with "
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
    if kind == "sdd":
        decision = evidence(feature_dir, data, body)
        gaps = "missing: " + ", ".join(decision["missing"]) if decision["missing"] else "none due"
        out.append(f"| **Evidence** | {decision['track']} — {decision['reason']}; {gaps} | |")
    open_q = _open_questions(feature_dir)
    if open_q:
        directory = f"specs/{feature_dir.name}" if kind == "sdd" else feature_dir.as_posix()
        out += ["", f"❓ **{open_q} open question(s)** in `{directory}/questions.md` — "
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
        _, body = _read(template, trusted=True)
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
    message = args.message.strip()
    name, _, payload = message.partition(" ")
    if kind_of(data) == "sdd" and name == "final-reassessment":
        if data.get("approval") != "approved" or data.get("implement") != "done" or data.get("converge") != "in-progress":
            raise SystemExit("error: final proof requires approved, completed implementation and an active pass")
        feature = path.absolute().parent
        try:
            record = json.loads(payload, object_pairs_hook=_unique_fields)
            if (not isinstance(record, dict) or set(record) != {"type", "changes", "request"}
                    or record["type"] != "full" or not _substantive(record["changes"])):
                raise ValueError("expected a full comparison, its changes and the pass's assess request")
            grant = _approvals(feature, data)[-1]
            ordinal = int(data.get("converge_passes", "0")) + 1
            if not _pass_proof(feature, record["request"], ordinal, grant["revision"]):
                raise ValueError("the assess request is not an eligible full pass of this feature, "
                                 "approval, ordinal and checked code")
            record.update(approval=grant["revision"], snapshot=_snapshot(feature))
            record["pass"] = ordinal
            message = name + " " + json.dumps(record, separators=(",", ":"))
        except EVIDENCE_ERRORS as exc:
            raise SystemExit(f"error: cannot record final proof: {exc}") from exc
    if (kind_of(data) == "sdd" and name in ("reassessment", "reproduction", "regression")
            and payload.startswith("{")):
        try:
            record = json.loads(payload, object_pairs_hook=_unique_fields)
            if name == "reassessment" or record.get("revision") == "staged":
                key = "snapshot" if name == "reassessment" else "revision"
                record[key] = _snapshot(path.absolute().parent)
                message = name + " " + json.dumps(record, separators=(",", ":"))
        except EVIDENCE_ERRORS:
            raise SystemExit("error: invalid evidence JSON or unstaged changes outside the feature")
    entry = f"- {_today()} — {_label_hashes(message)}\n"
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
            payload["evidence"] = evidence(feature_dir, data, body)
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
        print(f"tasks: {progress['done']}/{progress['total']} done\n"
              f"next: {progress['next']} in \"{progress['phase']}\" ({progress['phase_open']} open task(s) in this phase)")
    return 0


def cmd_converge_limit(args: argparse.Namespace) -> int:
    data, _ = _read(_ledger(args.feature_dir))
    if kind_of(data) != "sdd":
        print("error: converge-limit requires an SDD ledger", file=sys.stderr)
        return 2
    key = "converge_gap_passes"
    value = data.get(key, _schema(data)["defaults"][key])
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
        print(f"no session time limit ({SESSION_START_ENV} isn't set)")
    elif budget["stop"]:
        print(f"stop: {budget['minutes_left']} of {budget['minutes_total']} minutes left, under the "
              f"{budget['reserve']}-minute reserve. Pause cleanly now: log the pause, push once, and refresh the "
              "status block.")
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
    data, body = _read(path)
    problems = [f"invalid value {e}" for e in _validate(data)]
    if kind_of(data) == "sdd":
        spec = feature_dir / "spec.md"
        if not spec.exists():
            problems.append("spec.md is missing")
        elif not _regular_text(spec):
            problems.append("spec.md must be a readable, nonempty regular file without symlinks")
        result = evidence(feature_dir, data, body, "completion" if args.require == "merge" else args.through)
        problems.extend(f"missing evidence: {item}" for item in result["missing"])
        if "scope" in result["missing"] or result.get("reopen"):
            problems.extend(result["problems"])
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
    check = add("check", cmd_check)
    check.add_argument("--require", choices=["any", "merge"], default="any")
    check.add_argument("--through", choices=STAGES, default="")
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
