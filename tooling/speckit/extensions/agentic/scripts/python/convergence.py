"""Assess a convergence pass from verified inputs, from JSON stdin to stdout.

Every pass compares the whole feature. The caller authenticates approval and
lists all sources and checks independently of earlier passes.
"""

import json
import re
import sys
from pathlib import Path


INPUTS = {"spec", "plan", "tasks", "constitution"}
# Records from before #528 and #535 also have these. Nothing reads them.
OLD_INPUTS = {"implementation", "tests", "config"}
OLD_SELECTION = {"operation", "purpose", "inventory", "history", "impact"}
SOURCES = {
    "requirements": r"FR-[0-9]+",
    "acceptance": r"US[0-9]+/AC[0-9]+",
    "success": r"SC-[0-9]+",
    "plan": r"plan:\S+",
    "tasks": r"T[0-9]+",
    "constitution": r"constitution:\S+",
    "tests": r"test:\S+",
}
# A spec may have no buildable success criteria, and an unfilled constitution has no principles.
OPTIONAL_SOURCES = {"success", "constitution"}
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
OUTCOMES = ("success", "failure", "skipped", "cancelled", "pending", "unavailable")
LOCAL = {"environment": "local", "run": None, "attempt": None}
CHECK_ID = LOCAL.keys()
RULESET = "tooling/repo/rulesets/main.json"
WORKING_RULES = ".github/copilot-instructions.md"
HASH_LABEL_RE = re.compile(r"\A(?:commit:(?=[0-9a-f]{40}\Z)|sha256:(?=[0-9a-f]{64}\Z))")


def _record(value, fields, name, optional=()):
    if not isinstance(value, dict) or value.keys() - fields - set(optional):
        raise ValueError(f"invalid {name} fields")
    if fields - value.keys():
        raise ValueError(f"missing {name} fields")


def _text(value, name):
    if not isinstance(value, str) or not value or not value.isprintable() or value != value.strip():
        raise ValueError(f"invalid {name}")


def _references(values, name, *, required=False):
    if not isinstance(values, list) or (required and not values):
        raise ValueError(f"invalid {name} list")
    for value in values:
        _text(value, name)
    unique = set(values)
    if len(unique) != len(values):
        raise ValueError(f"duplicate {name}")
    return unique


def _snapshot(snapshot):
    revisions = {"approval", "head", "base", "tree"}
    _record(snapshot, revisions | {"feature", "inputs"}, "snapshot")
    _text(snapshot["feature"], "feature")
    _record(snapshot["inputs"], INPUTS, "snapshot input", optional=OLD_INPUTS)
    versions = [snapshot[key] for key in revisions]
    versions.extend(snapshot["inputs"].values())
    for revision in versions:
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
            raise ValueError("expected a full revision or content digest")


def _source_keys(sources):
    _record(sources, SOURCES.keys(), "source")
    keys = []
    for category, pattern in SOURCES.items():
        group = _references(sources[category], category,
                            required=category not in OPTIONAL_SOURCES)
        if any(not re.fullmatch(pattern, key) for key in group):
            raise ValueError(f"invalid {category} key")
        keys.extend(sources[category])
    return keys


def _by_gap(records, fields):
    if not isinstance(records, list):
        raise ValueError("expected gap records")
    indexed = {}
    for record in records:
        _record(record, {"source", "outcome"} | fields, "gap")
        _text(record["source"], "gap source")
        _text(record["outcome"], "unmet outcome")
        identity = (record["source"], record["outcome"])
        if identity in indexed:
            raise ValueError("duplicate gap identity")
        indexed[identity] = record
    return indexed


def route_repairs(sources, gaps, matches, open_tasks):
    """Plan checkbox changes without editing tasks. Only an explicit empty match means new work."""
    keys = _source_keys(sources)
    tasks = sources["tasks"]
    known = set(tasks)
    opened = _references(open_tasks, "open task")
    if not opened <= known:
        raise ValueError("unknown open task")
    findings = _by_gap(gaps, {"severity", "evidence", "in_scope"})
    for gap in findings.values():
        _text(gap["evidence"], "gap evidence")
        if gap["source"] not in keys or gap["severity"] not in SEVERITIES or type(gap["in_scope"]) is not bool:
            raise ValueError("invalid gap")
    candidates = {identity: _references(record["tasks"], "task match")
                  for identity, record in _by_gap(matches, {"tasks"}).items()}

    if any(not gap["in_scope"] for gap in gaps):
        return {"action": "reopen_gates"}
    if findings.keys() != candidates.keys() or any(
        len(ids) > 1 or not ids <= known for ids in candidates.values()
    ):
        return {"action": "investigate"}
    if not findings:
        return {"action": "none"}

    existing = set()
    new = []
    for identity, gap in findings.items():
        if candidates[identity]:
            existing.update(candidates[identity])
        else:
            new.append(gap)
    principles = set(sources["constitution"])
    new.sort(key=lambda gap: (gap["source"] not in principles, SEVERITIES.index(gap["severity"])))
    maximum = max(int(task[1:]) for task in tasks)
    return {
        "action": "repair",
        "reopen": [task for task in tasks if task in existing and task not in opened],
        "keep_open": [task for task in tasks if task in existing and task in opened],
        "append": [{"task": f"T{number:03d}", "source": gap["source"], "outcome": gap["outcome"]}
                   for number, gap in enumerate(new, maximum + 1)],
    }


def _positive(value):
    return type(value) is int and value > 0


def _check_identity(record, awaited=False):
    # The merge waits for this check, so its run needn't exist yet: naming it would take a second push that cancels it.
    if awaited and record["environment"] == "merge" and record["run"] is None and record["attempt"] is None:
        return
    if record["environment"] in ("local", "restored"):
        if record["run"] is not None or record["attempt"] is not None:
            raise ValueError("unexpected remote check identity")
    elif record["environment"] in ("pr_head", "merge", "queue"):
        if not _positive(record["run"]) or not _positive(record["attempt"]):
            raise ValueError("invalid run or attempt")
    else:
        raise ValueError("invalid check environment")


def _check_outcomes(request, awaited):
    """Compare observations with the independently supplied current checks. A result names only what differs."""
    inputs = request["selection"]
    remote, results = request["applicable"], request["results"]
    _record(remote, set(), "applicable checks", optional=inputs["checks"])
    _record(results, set(), "results", optional=inputs["checks"])
    for identity in remote.values():
        _record(identity, {"environment"}, "check identity", optional=CHECK_ID)
    expected = {name: {**LOCAL, **remote.get(name, {})} for name in inputs["checks"]}
    pending = isinstance(results.get(awaited), dict) and results[awaited].get("outcome") == "pending"
    for name, identity in expected.items():
        _check_identity(identity, pending and name == awaited)

    outcomes = dict.fromkeys(inputs["checks"], "missing")
    for name, result in results.items():
        same = {**expected[name], "ordinal": request["ordinal"], "snapshot": inputs["snapshot"], "scope": "full"}
        # Older records also name a `reference`.
        _record(result, {"outcome"}, "result", optional=same.keys() | {"reference"})
        result = {**same, **result}
        _check_identity(result, pending and name == awaited)
        _snapshot(result["snapshot"])
        if not _positive(result["ordinal"]) or result["scope"] not in ("focused", "full"):
            raise ValueError("invalid pass or scope")
        if result["outcome"] not in OUTCOMES:
            raise ValueError("invalid check outcome")
        stale = (result["snapshot"] != inputs["snapshot"] or result["ordinal"] != request["ordinal"]
                 or any(result[field] != expected[name][field] for field in CHECK_ID) or result["scope"] != "full")
        outcomes[name] = "stale" if stale else result["outcome"]
    return outcomes


def awaited_check(ruleset, instructions):
    """Only the declared full suite can be deferred, and only when required for the default branch."""
    text = re.sub(r"<!--.*?(?:-->|\Z)", "", instructions, flags=re.S)
    text = re.sub(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[~`]*[ \t]*$|\Z)",
                  "", text, flags=re.M | re.S)
    sections = re.split(r"(?m)^[ \t]{0,3}#{1,2}[ \t]+", text)
    working = [section for section in sections[1:] if section.split("\n", 1)[0].rstrip() ==
               "This project's working rules"]
    if len(working) != 1:
        return None
    names = re.findall(r"(?m)^(?:[-*] )?Full suite: the check `([^`\r\n]+)`\.?[ \t]*$", working[0])
    if len(names) != 1 or names[0] == "SDD gates":
        return None
    name = names[0]
    try:
        policy = json.loads(ruleset, object_pairs_hook=_unique_object)
        target = {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}}
        if (policy["target"] != "branch" or policy["enforcement"] != "active"
                or policy["conditions"] != target):
            return None
        matching = [check for rule in policy["rules"] if rule["type"] == "required_status_checks"
                    for check in rule["parameters"]["required_status_checks"] if check["context"] == name]
    except (ValueError, KeyError, TypeError):
        return None
    # Pending evidence names the check, not the GitHub App.
    return name if matching and not any("integration_id" in check for check in matching) else None


def assess(request, awaited=None):
    """Judge one comparison of the whole feature. Eligibility is not approval or a substitute for CI."""
    _record(request, {"selection", "ordinal", "open_tasks", "gaps", "matches", "applicable", "results"},
            "assessment", optional={"operation", "current", "checked"})
    if request.get("operation", "assess") != "assess" or not _positive(request["ordinal"]):
        raise ValueError("invalid assessment")
    inputs = request["selection"]
    _record(inputs, {"snapshot", "sources", "checks"}, "selection", optional=OLD_SELECTION)
    _snapshot(inputs["snapshot"])
    keys = _source_keys(inputs["sources"])
    _references(inputs["checks"], "check", required=True)
    current = request.get("current", inputs["snapshot"])
    _snapshot(current)
    checked = _references(request.get("checked", keys), "checked key")
    if not checked <= set(keys):
        raise ValueError("unknown checked key")
    missing = [key for key in keys if key not in checked]
    outcomes = _check_outcomes(request, awaited)
    failed = [name for name, outcome in outcomes.items() if outcome == "failure"]
    unproven = [name for name, outcome in outcomes.items() if outcome != "success" and not (
        outcome == "pending" and name == awaited and request["applicable"].get(name, LOCAL)["environment"] == "merge")]
    repairs = route_repairs(inputs["sources"], request["gaps"], request["matches"], request["open_tasks"])

    if repairs["action"] == "reopen_gates":
        step = "reopen_gates"
    elif current != inputs["snapshot"]:
        step = "restart"
        repairs = {"action": "none"}
    elif repairs["action"] != "none":
        step = repairs["action"]
    elif failed:
        step = "investigate"
    elif missing or unproven:
        step = "collect_evidence"
    elif request["open_tasks"]:
        step = "implement"
    else:
        step = "eligible"

    return {
        "checked": [key for key in keys if key in checked], "missing": missing,
        "checks": outcomes, "failed": failed, "repairs": repairs,
        "next": step, "eligible": step == "eligible",
    }


def _unique_object(pairs):
    # History comes from the ledger, where gates.py labels each full hash.
    result = {key: HASH_LABEL_RE.sub("", value) if isinstance(value, str) else value for key, value in pairs}
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def _local_configuration(name):
    path = Path(name)
    return path.read_text(encoding="utf-8") if path.resolve() == path.absolute() and path.is_file() else ""


def main():
    try:
        request = json.load(sys.stdin.buffer, object_pairs_hook=_unique_object)
        result = assess(request, awaited_check(_local_configuration(RULESET), _local_configuration(WORKING_RULES)))
    except (OSError, ValueError, RuntimeError):
        print("Invalid convergence request or unreadable convergence configuration", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
