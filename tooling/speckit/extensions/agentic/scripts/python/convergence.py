"""Select and assess convergence work from verified inputs, from JSON stdin to stdout.

The caller authenticates approval and inventories sources independently of
their impact relationships. Selection is not evidence that any check ran.
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path


INPUTS = {"spec", "plan", "tasks", "constitution", "implementation", "tests", "config"}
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
CHECK_ID = {"environment", "run", "attempt"}
RULESET = "tooling/repo/rulesets/main.json"
WORKING_RULES = ".github/copilot-instructions.md"
HASH_LABEL_RE = re.compile(r"\A(?:commit:(?=[0-9a-f]{40}\Z)|sha256:(?=[0-9a-f]{64}\Z))")


class _Incomplete(ValueError):
    """Missing context can broaden selection, but missing current inputs must stop it."""


def _record(value, fields, name, optional=()):
    if not isinstance(value, dict) or value.keys() - fields - set(optional):
        raise ValueError(f"invalid {name} fields")
    if fields - value.keys():
        raise _Incomplete(f"missing {name} fields")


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
    _record(snapshot["inputs"], INPUTS, "snapshot input")
    versions = [snapshot[key] for key in revisions]
    versions.extend(snapshot["inputs"].values())
    for revision in versions:
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
            raise ValueError("expected a full revision or content digest")


def _source_keys(sources):
    _record(sources, SOURCES.keys(), "source")
    keys = set()
    for category, pattern in SOURCES.items():
        group = _references(sources[category], category,
                            required=category not in OPTIONAL_SOURCES)
        if any(not re.fullmatch(pattern, key) for key in group):
            raise ValueError(f"invalid {category} key")
        keys.update(group)
    return keys


def _inventory(sources, inventory, checks):
    keys = _source_keys(sources)
    _record(inventory, keys, "inventory")
    tests = set(sources["tests"])
    for key, item in inventory.items():
        _record(item, {"inputs", "dependents", "checks"}, "obligation")
        _references(item["inputs"], "input", required=True)
        if not _references(item["dependents"], "dependent") <= keys:
            raise _Incomplete("unknown dependent")
        related = _references(item["checks"], "related check", required=key in tests)
        if not related <= checks:
            raise _Incomplete("unknown check")


def _validate_inputs(record):
    _snapshot(record["snapshot"])
    checks = _references(record["checks"], "check", required=True)
    _inventory(record["sources"], record["inventory"], checks)


def _full(request, reason):
    return {
        "type": "full", "reason": reason,
        "selected": list(request["inventory"]), "omitted": [], "checks": request["checks"],
    }


def _closure(records, seeds, changed):
    """Union earlier and current edges so deletions and reversions retain their consumers."""
    consumers = defaultdict(set)
    related = defaultdict(set)
    tests = defaultdict(set)
    unmapped = changed.copy()
    for record in records:
        for key, item in record["inventory"].items():
            for source in item["inputs"]:
                if source in changed:
                    seeds.add(key)
                    unmapped.discard(source)
            consumers[key].update(item["dependents"])
            related[key].update(item["checks"])
        for key in record["sources"]["tests"]:
            for check in record["inventory"][key]["checks"]:
                tests[check].add(key)

    selected, checks = set(), set()
    pending = list(seeds)
    while pending:
        key = pending.pop()
        if key in selected:
            continue
        selected.add(key)
        pending.extend(consumers[key])
        for check in related[key] - checks:
            checks.add(check)
            pending.extend(tests[check])
    return selected, checks, unmapped


def _outstanding(history, current):
    unresolved = set()
    for index, record in enumerate(history):
        _record(record, {"ordinal", "type", "snapshot", "sources", "inventory", "checks",
                         "checked", "unresolved"}, "pass")
        _validate_inputs(record)
        if type(record["ordinal"]) is not int or record["ordinal"] < 1 or record["type"] not in ("full", "focused"):
            raise ValueError("invalid comparison identity")
        if index and record["ordinal"] != history[index - 1]["ordinal"] + 1:
            raise _Incomplete("missing intervening comparison")
        if not index and record["type"] != "full":
            raise _Incomplete("missing full baseline")
        if any(record["snapshot"][field] != current[field] for field in ("feature", "approval")):
            raise _Incomplete("unrelated baseline")
        checked = _references(record["checked"], "checked key")
        gaps = _references(record["unresolved"], "unresolved key")
        keys = record["inventory"].keys()
        if not checked or not checked <= keys or not gaps <= keys or (record["type"] == "full" and checked != keys):
            raise _Incomplete("incomplete baseline or intervening coverage")
        unresolved.difference_update(checked)
        unresolved.update(gaps)
    return unresolved


def _intermediate(request):
    history = request.get("history", [])
    impact = request.get("impact", {})
    if not isinstance(history, list) or not isinstance(impact, dict):
        raise ValueError("invalid comparison context")
    if not history or not impact:
        return _full(request, "missing baseline or impact evidence")

    _record(impact, {"from", "scope", "reason", "changed", "affected", "regressions"},
            "impact", optional={"bookkeeping"})
    _text(impact["scope"], "impact scope")
    if impact["scope"] != "bounded" or impact["reason"] == "":
        return _full(request, "broad or uncertain impact")
    _text(impact["reason"], "impact reason")
    if "bookkeeping" in impact:
        _text(impact["bookkeeping"], "bookkeeping evidence")
    current = request["snapshot"]
    seeds = _outstanding(history, current)
    seeds.update(_references(impact["affected"], "affected use"))
    seeds.update(_references(impact["regressions"], "risk"))
    previous = history[-1]
    _snapshot(impact["from"])
    if impact["from"] != previous["snapshot"]:
        return _full(request, "stale change comparison")
    changes = impact["changed"]
    if not isinstance(changes, dict) or changes.keys() - INPUTS:
        raise ValueError("invalid change inventory")
    changed = set()
    for refs in changes.values():
        changed.update(_references(refs, "changed input", required=True))
    before = previous["snapshot"]
    if any(before["inputs"][key] != current["inputs"][key] for key in INPUTS - changes.keys()):
        return _full(request, "unexplained input changes")
    if before != current and not changed and "bookkeeping" not in impact:
        return _full(request, "unexplained revision change")

    inventory = request["inventory"]
    if previous["inventory"].keys() - inventory.keys() or set(previous["checks"]) != set(request["checks"]):
        return _full(request, "removed obligations or changed validation scope")
    seeds.update(key for key, item in inventory.items() if previous["inventory"].get(key) != item)
    selected, checks, unmapped = _closure([*history, request], seeds, changed)
    if unmapped or not selected <= inventory.keys() or not checks <= set(request["checks"]):
        return _full(request, "incomplete impact relationships")
    if not selected:
        return _full(request, "no focused work; verify the whole feature")
    return {
        "type": "focused", "reason": "bounded impact and outstanding findings",
        "selected": [key for key in inventory if key in selected],
        "omitted": [key for key in inventory if key not in selected],
        "checks": [check for check in request["checks"] if check in checks],
    }


def select(request):
    """Return required coverage, never a verdict on the supplied feature."""
    _record(request, {"operation", "purpose", "snapshot", "sources", "inventory", "checks"},
            "request", optional={"history", "impact"})
    if request["operation"] != "select" or request["purpose"] not in ("initial", "intermediate", "final"):
        raise ValueError("unsupported operation or purpose")
    _validate_inputs(request)
    if request["purpose"] == "intermediate":
        try:
            return _intermediate(request)
        except _Incomplete as exc:
            return _full(request, str(exc))
    return _full(request, f"{request['purpose']} comparison")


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


def _check_outcomes(request, selection, awaited):
    """Compare observations with the independently supplied current check inventory."""
    inputs = request["selection"]
    expected, results = request["applicable"], request["results"]
    _record(expected, set(inputs["checks"]), "applicable checks")
    _record(results, set(), "results", optional=expected)
    pending = isinstance(results.get(awaited), dict) and results[awaited].get("outcome") == "pending"
    for name, identity in expected.items():
        _record(identity, CHECK_ID, "check identity")
        _check_identity(identity, pending and name == awaited)

    outcomes = dict.fromkeys(selection["checks"], "missing")
    for name, result in results.items():
        _record(result, CHECK_ID | {"ordinal", "snapshot", "scope", "outcome", "reference"}, "result")
        _check_identity(result, pending and name == awaited)
        _snapshot(result["snapshot"])
        _text(result["reference"], "evidence reference")
        if not _positive(result["ordinal"]) or result["scope"] not in ("focused", "full"):
            raise ValueError("invalid pass or scope")
        if result["outcome"] not in OUTCOMES:
            raise ValueError("invalid check outcome")
        stale = (result["snapshot"] != inputs["snapshot"] or result["ordinal"] != request["ordinal"]
                 or any(result[field] != expected[name][field] for field in CHECK_ID)
                 or (selection["type"] == "full" and result["scope"] != "full"))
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
    """Recompute required coverage. Eligibility is not approval or a substitute for CI."""
    _record(request, {"operation", "selection", "ordinal", "current", "checked", "open_tasks",
                      "gaps", "matches", "applicable", "results"}, "assessment")
    if request["operation"] != "assess" or not _positive(request["ordinal"]):
        raise ValueError("invalid assessment")
    inputs = request["selection"]
    selection = select(inputs)
    history = inputs.get("history", [])
    if not isinstance(history, list):
        raise ValueError("invalid comparison history")
    if history:
        last = history[-1]
        if not isinstance(last, dict) or not _positive(last.get("ordinal")) or request["ordinal"] <= last["ordinal"]:
            raise ValueError("invalid or reused comparison ordinal")
        if request["ordinal"] != last["ordinal"] + 1 and selection["type"] == "focused":
            selection = _full(inputs, "missing intervening comparison")
    _snapshot(request["current"])
    checked = _references(request["checked"], "checked key")
    if not checked <= inputs["inventory"].keys():
        raise ValueError("unknown checked key")
    missing = [key for key in selection["selected"] if key not in checked]
    omitted = [key for key in inputs["inventory"] if key not in checked]
    outcomes = _check_outcomes(request, selection, awaited)
    failed = [name for name, outcome in outcomes.items() if outcome == "failure"]
    unproven = [name for name, outcome in outcomes.items() if outcome != "success" and not (
        outcome == "pending" and name == awaited and request["applicable"][name]["environment"] == "merge")]
    repairs = route_repairs(inputs["sources"], request["gaps"], request["matches"], request["open_tasks"])

    if repairs["action"] == "reopen_gates":
        step = "reopen_gates"
    elif request["current"] != inputs["snapshot"]:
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
    elif selection["type"] == "focused":
        step = "final"
    else:
        step = "eligible"

    return {
        "type": selection["type"], "reason": selection["reason"],
        "checked": request["checked"], "omitted": omitted, "missing": missing,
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
        if isinstance(request, dict) and request.get("operation") == "assess":
            result = assess(request, awaited_check(_local_configuration(RULESET), _local_configuration(WORKING_RULES)))
        else:
            result = select(request)
    except (OSError, ValueError, RuntimeError):
        print("Invalid convergence request or unreadable convergence configuration", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
