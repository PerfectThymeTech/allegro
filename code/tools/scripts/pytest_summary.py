"""Send bounded failure locations to the management supervisor, never pytest node IDs."""

import inspect
import json
import traceback

import pytest

FAILURES = pytest.StashKey[list[dict[str, str | int]]]()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    report = yield
    failures = item.config.stash.setdefault(FAILURES, [])
    if report.failed and isinstance(item, pytest.Function) and len(failures) < 8:
        # Not the current directory, which the failed test may have changed.
        root = item.config.invocation_params.dir
        if item.path.is_relative_to(root) and item.originalname:
            failure: dict[str, str | int] = {
                "path": "code/management/" + item.path.relative_to(root).as_posix(),
                "function": item.originalname,
                "outcome": "failed",
            }
            if call.excinfo is not None:
                failure["exception"] = call.excinfo.type.__name__
                code = getattr(inspect.unwrap(item.function), "__code__", None)
                for frame, line in traceback.walk_tb(call.excinfo.tb):
                    if frame.f_code is code:
                        failure["line"] = line
            if failure not in failures:
                failures.append(failure)
    return report


def pytest_terminal_summary(terminalreporter, config):
    for failure in config.stash.get(FAILURES, []):
        terminalreporter.write_line(json.dumps({"pytest_failure": failure}))
