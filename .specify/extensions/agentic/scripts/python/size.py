"""Measure a task plan or check a proposed split without changing gate state."""

import argparse
import json
import re
import sys
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from . import decisions
    from .gates import SECTION_RE, TASK_RE
else:
    import decisions
    from gates import SECTION_RE, TASK_RE


LIMITS = {"total": 40, "story_phases": 4, "largest": 15}
STORY = re.compile(r"\b(?:US|User\s+Stor(?:y|ies)\s+)[0-9]+\b", re.I)
SHARED = re.compile(r"^(?:Phase\s+\d+\s*[:–—-]\s*)?"
                    r"(?:Setup|Foundation(?:s|al)?|Polish|Convergence|Cross-cutting|Shared)\b", re.I)
SHARED_WORK = re.compile(r"\b(?:Verif(?:y|ication)|Docs|Documentation|Document|"
                         r"Integrat(?:e|ion)|Remediat(?:e|ion))\b", re.I)
NESTED = re.compile(r"^\s{0,3}#{3,}\s+(.+)")
TASK_STORY = re.compile(r"\[US\d+\]", re.I)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
TASK_LIKE = re.compile(r"^\s*[-+*]\s*\[(?:[ x]\](?:\s|$)|[^]]*\]\s*T\d)", re.I)


def visible_lines(lines):
    """Skip examples and HTML comments, retaining original heading locations."""
    fence = ""
    comment = False
    for number, line in enumerate(lines, 1):
        if fence:
            marker = line.strip()
            if marker.startswith(fence) and not marker.strip(fence[0]):
                fence = ""
            continue
        if not comment and (opening := FENCE.match(line)):
            fence = opening[1]
            continue

        parts = []
        while line:
            if comment:
                _, end, line = line.partition("-->")
                comment = not end
            else:
                text, start, line = line.partition("<!--")
                parts.append(text)
                comment = bool(start)
        yield number, "".join(parts)
    if fence or comment:
        raise ValueError("unclosed code fence" if fence else "unclosed HTML comment")


def is_story(title, number):
    """Return True for a story phase, False for shared work and None when unclear."""
    if SHARED.match(title):
        return False
    if STORY.search(title):
        return True
    if re.search(r"\b(?:User\s+Stor(?:y|ies)|US)\b", title, re.I):
        raise ValueError(f"line {number}: unclear story heading; use User Story 1 or US1")
    return False if SHARED_WORK.search(title) else None


def check_unclear(heading):
    """Reject a descriptive phase that holds story work instead of guessing it is shared."""
    if heading and heading["story"] is None and heading["marked"]:
        raise ValueError(
            f"line {heading['line']}: unclear phase {heading['title']!r} contains story headings "
            "or [USn] tasks; name the story in the ## heading (User Story 1 or US1) or use a "
            "shared phase title")


def location(heading):
    return {"title": heading["title"], "line": heading["line"]}


def measure(lines):
    """Count each nonempty section occurrence, including all completed tasks."""
    seen = set()
    heading = None
    stories = largest = 0
    largest_phases = []
    for number, line in visible_lines(lines):
        section = SECTION_RE.match(line)
        if section:
            check_unclear(heading)
            heading = {"title": section[1], "line": number, "story": False, "marked": False}
            count = 0
            continue
        task = TASK_RE.match(line)
        if not task:
            if TASK_LIKE.match(line):
                raise ValueError(f"line {number}: malformed task; expected - [ ] T001 description")
            nested = NESTED.match(line)
            if heading and nested and STORY.search(nested[1]):
                heading["marked"] = True
            continue
        if heading is None:
            raise ValueError(f"line {number}: task outside a ## phase")
        task_id = task[2]
        if task_id in seen:
            raise ValueError(f"line {number}: duplicate task {task_id}")
        seen.add(task_id)
        heading["marked"] = heading["marked"] or bool(TASK_STORY.search(line))
        if count == 0:
            heading["story"] = is_story(heading["title"], heading["line"])
            stories += bool(heading["story"])
        count += 1
        if count > largest:
            largest = count
            largest_phases = [location(heading)]
        elif count == largest:
            largest_phases.append(location(heading))

    check_unclear(heading)
    if not seen:
        raise ValueError("no tasks found; expected - [ ] T001 description under a ## phase")
    counts = {"total": len(seen), "story_phases": stories, "largest": largest}
    return {**counts, "largest_phases": largest_phases,
            "exceeded": [key for key, limit in LIMITS.items() if counts[key] > limit]}


def _ids(values, name, inventory=None, *, allow_empty=False):
    if not decisions._array(values, name) and not allow_empty:
        raise ValueError(f"{name} must not be empty")
    seen = set()
    for value in values:
        decisions._identifier(value, r"#?[A-Za-z0-9][A-Za-z0-9_.:#/-]*", name)
        if value in seen:
            raise ValueError(f"duplicate {name}: {value}")
        if inventory is not None and value not in inventory:
            raise ValueError(f"unknown {name}: {value}")
        seen.add(value)
    return seen


def _inventory(parent):
    decisions._record(parent, "parent", ("issue", "spec", "requirements", "criteria", "decisions"))
    issue = parent["issue"]
    if type(issue) is not int or issue < 1:
        raise ValueError("parent.issue must be a positive issue number")
    decisions._link(parent["spec"])
    spec = urlsplit(parent["spec"])
    if spec.scheme != "https" or not re.fullmatch(
        rf"/[^/]+/[^/]+/blob/[0-9a-fA-F]{{40}}/specs/{issue:03d}-[\w.-]+/spec\.md", spec.path
    ):
        raise ValueError("parent.spec must link to the issue's spec.md at a pinned commit")
    _ids(parent["decisions"], "shared decision", allow_empty=True)
    requirements = _ids(parent["requirements"], "parent requirement")
    _ids(parent["criteria"], "parent criterion")
    coverage = {key: {"owner": None, "checks": []} for key in parent["criteria"]}
    return requirements, coverage


def _parallel_groups(dependencies):
    graph = TopologicalSorter(dependencies)
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError(f"dependency cycle: {' -> '.join(exc.args[1])}") from exc
    groups = []
    while graph.is_active():
        ready = sorted(graph.get_ready())
        groups.append(ready)
        graph.done(*ready)
    return groups


def check_proposal(data):
    """Check structural coverage against the original inventory, not the proposed rows."""
    decisions._record(data, "proposal", ("parent", "slices"))
    requirements, coverage = _inventory(data["parent"])
    rows = decisions._array(data["slices"], "slices")
    if len(rows) < 2:
        raise ValueError("a split requires at least two slices")
    fields = ("id", "title", "scope", "requirements", "owns", "depends_on", "checks")
    for row in rows:
        decisions._record(row, "slice", fields)
    ids = _ids([row["id"] for row in rows], "slice ID")

    dependencies = {}
    missing_checks = []
    for row in sorted(rows, key=lambda item: item["id"]):
        key = row["id"]
        for field in ("title", "scope"):
            decisions._text(row[field], f"{key} {field}")
        _ids(row["requirements"], f"{key} requirement", requirements)
        dependencies[key] = _ids(row["depends_on"], f"{key} dependency", ids, allow_empty=True)
        if not isinstance(row["owns"], dict) or not row["owns"]:
            raise ValueError(f"{key} must own at least one criterion with an expected result")
        for criterion in _ids(list(row["owns"]), f"{key} criterion", coverage):
            decisions._text(row["owns"][criterion], f"{key} expected result for {criterion}")
            if coverage[criterion]["owner"] is not None:
                raise ValueError(f"conflicting owners for {criterion}")
            coverage[criterion]["owner"] = key

        checks = decisions._array(row["checks"], f"{key} checks")
        if not checks:
            missing_checks.append(key)
        checked = set()
        for check in checks:
            decisions._record(check, f"{key} check", ("criteria", "action", "result"))
            decisions._text(check["action"], f"{key} check action")
            decisions._text(check["result"], f"{key} check result")
            checked.update(_ids(check["criteria"], f"{key} check criterion", coverage))
        for criterion in checked:
            coverage[criterion]["checks"].append(key)

    uncovered = [key for key, item in coverage.items() if not item["owner"] and not item["checks"]]
    if uncovered:
        raise ValueError(f"uncovered parent criteria: {', '.join(uncovered)}")
    if missing_checks:
        raise ValueError(f"missing integration checks for: {', '.join(missing_checks)}")
    return {"groups": _parallel_groups(dependencies), "coverage": coverage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("measure", help="measure all tasks in a feature")
    command.add_argument("--feature-dir", type=Path, required=True)
    command.add_argument("--compare", action="store_true",
                         help="report limits added since the answered JSON array on stdin")
    commands.add_parser("check-proposal", help="check a JSON split proposal from stdin")
    args = parser.parse_args()
    source = "tasks.md" if args.command == "measure" else "proposal"
    try:
        if args.command == "measure":
            with (args.feature_dir / "tasks.md").open(encoding="utf-8-sig") as tasks:
                result = measure(tasks)
            if args.compare:
                source = "--compare"
                answered = _ids(json.load(sys.stdin.buffer), "answered limit", LIMITS, allow_empty=True)
                result["added"] = [key for key in result["exceeded"] if key not in answered]
        else:
            result = check_proposal(json.load(sys.stdin.buffer, object_pairs_hook=decisions._unique_object))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(f"{source}: {exc}")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
