"""Applies the Kusto query of a log alarm to log lines, for the tests of both apps."""

import json
import re
from pathlib import Path

MODULE = Path(__file__).parents[1] / "infra/terraform/modules/monitoring/main.tf"
HAS = re.compile(r"Log_s has '([^']+)'")
FIELD = re.compile(r"tostring\(entry\['(\w+)'\]\) (?:== |in \()'(.*?)'\)?")


def alert_query(name):
    """The query of one alarm, as the monitoring module deploys it."""
    found = re.search(
        rf'\b{name} = {{\s+query\s+= ("(?:[^"\\]|\\.)*")\n', MODULE.read_text()
    )
    if found is None:
        raise ValueError(f"unknown_alarm: {name}")
    return json.loads(found[1])


def count(query, lines):
    """The Count of the query for these lines; an unknown step is an error, never a match."""
    table, *steps, last = query.split(" | ")
    if table != "ContainerAppConsoleLogs_CL" or last != "summarize Count = count()":
        raise ValueError(f"unsupported_query: {query}")
    entries = None
    for step in steps:
        if step == "extend entry = parse_json(Log_s)":
            entries = {line: json.loads(line) for line in lines}
            continue
        if not step.startswith("where "):
            raise ValueError(f"unsupported_step: {step}")
        for condition in step.removeprefix("where ").split(" and "):
            if has := HAS.fullmatch(condition):
                # `has` ignores case and matches whole terms only.
                term = re.compile(
                    rf"(?<![a-z0-9]){re.escape(has[1])}(?![a-z0-9])", re.IGNORECASE
                )
                lines = [line for line in lines if term.search(line)]
            elif entries is not None and (field := FIELD.fullmatch(condition)):
                lines = [
                    line
                    for line in lines
                    if entries[line].get(field[1], "") in field[2].split("', '")
                ]
            else:
                raise ValueError(f"unsupported_condition: {condition}")
    return len(lines)
