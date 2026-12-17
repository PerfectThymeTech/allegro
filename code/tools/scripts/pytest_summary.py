"""Send bounded failure locations to the management supervisor, never pytest node IDs."""

import json
from pathlib import Path

import pytest

FAILURES = pytest.StashKey[list[dict[str, str]]]()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    report = yield
    failures = item.config.stash.setdefault(FAILURES, [])
    if report.failed and isinstance(item, pytest.Function) and len(failures) < 8:
        root = Path.cwd()
        if item.path.is_relative_to(root) and item.originalname:
            failure = {
                "path": "code/management/" + item.path.relative_to(root).as_posix(),
                "function": item.originalname,
                "outcome": "failed",
            }
            if call.excinfo is not None:
                failure["exception"] = call.excinfo.type.__name__
            if failure not in failures:
                failures.append(failure)
    return report


def pytest_terminal_summary(terminalreporter, config):
    for failure in config.stash.get(FAILURES, []):
        terminalreporter.write_line(json.dumps({"pytest_failure": failure}))
