"""Validate and atomically checkpoint management profile v1 without raw pytest data."""

import hashlib
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

_MODULE = re.compile(r"code/management/tests/(?:[a-z][a-z0-9_]*/)*test_[a-z0-9_]+\.py")
_TEST = r"(?:Test[A-Za-z0-9_]*::)*test_[A-Za-z0-9_]+"
_SAFE_TEST = re.compile(_TEST + r"(?:#[0-9a-f]{64})?")
_RUN_ID = re.compile(r"[1-9][0-9]{0,19}|local-[0-9a-f]{32}")
_KINDS = {
    (False, False): "cold",
    (True, True): "warm",
    (True, False): "mixed-dependency-only",
    (False, True): "mixed-frontend-only",
}
_OUTCOMES = {"passed", "failed", "error", "timeout", "skipped", "incomplete", "not_run"}
_HOST_PHASES = {"compile", "readiness", "browser_startup", "cleanup"}
_TEST_PHASES = ("setup", "call", "teardown")


class ProfileError(ValueError):
    """A fixed diagnostic category safe to report without any input values."""


def _require(condition: object) -> None:
    if not condition:
        raise ProfileError("invalid_profile")


def run_kind(dependency: bool | None, frontend: bool | None) -> str:
    """Classify verified cache hits and misses; never infer missing evidence."""
    if type(dependency) is not bool or type(frontend) is not bool:
        return "unknown"
    return _KINDS[dependency, frontend]


def safe_test_id(node_id: str) -> str:
    """Normalize the pytest path and replace any parameter label with a full-ID digest."""
    _require(isinstance(node_id, str))
    base, bracket, parameters = node_id.partition("[")
    module, _, name = base.partition("::")
    module = module.replace("\\", "/")
    if module.startswith("tests/"):
        module = "code/management/" + module
    _require(_MODULE.fullmatch(module) and re.fullmatch(_TEST, name))
    canonical = f"{module}::{name}"
    if not bracket:
        return canonical
    _require(parameters.endswith("]"))
    full_id = (canonical + bracket + parameters).encode("utf-8", errors="surrogatepass")
    return f"{canonical}#{hashlib.sha256(full_id).hexdigest()}"


def _fields(record: dict, *names: str) -> None:
    _require(isinstance(record, dict) and record.keys() == set(names))


def _seconds(value: float | None, *, optional: bool = False) -> None:
    if value is None:
        _require(optional)
        return
    _require(type(value) in (int, float) and 0 <= value <= sys.float_info.max)


def _measurement(record: dict) -> None:
    outcome = record["outcome"]
    _require(isinstance(outcome, str) and outcome in _OUTCOMES)
    if outcome == "not_run":
        _require(record["seconds"] is None)
    else:
        _seconds(record["seconds"], optional=outcome == "incomplete")


def _phases(phases: list, names: tuple | set, *, passed: bool) -> None:
    _require(isinstance(phases, list))
    for phase in phases:
        _fields(phase, "name", "seconds", "outcome")
        _require(isinstance(phase["name"], str) and phase["name"] in names)
        _measurement(phase)
        if passed:
            _require(phase["outcome"] == "passed")
    # Host spans can repeat; export and the three pytest slots are fixed.
    if isinstance(names, tuple):
        _require(tuple(phase["name"] for phase in phases) == names)


def _validate_module(module: dict, passed: bool) -> None:
    _fields(module, "module", "seconds", "tests", "phases")
    path = module["module"]
    _require(isinstance(path, str) and _MODULE.fullmatch(path))
    _seconds(module["seconds"], optional=not passed)
    _phases(module["phases"], _HOST_PHASES, passed=passed)
    _require(isinstance(module["tests"], list) and module["tests"])
    seen = set()
    for test in module["tests"]:
        _fields(test, "id", "seconds", "outcome", "phases")
        identifier = test["id"]
        _require(isinstance(identifier, str) and identifier not in seen)
        owner, _, name = identifier.partition("::")
        _require(owner == path and _SAFE_TEST.fullmatch(name))
        seen.add(identifier)
        _measurement(test)
        if passed:
            _require(test["outcome"] == "passed")
        _phases(test["phases"], _TEST_PHASES, passed=test["outcome"] == "passed")
        if test["outcome"] == "not_run":
            _require(all(phase["outcome"] == "not_run" for phase in test["phases"]))


def validate(run: dict) -> None:
    """Enforce the closed schema before writing or consuming any profile."""
    _fields(
        run,
        "run_id",
        "attempt",
        "platform",
        "kind",
        "outcome",
        "suite_seconds",
        "phases",
        "modules",
    )
    _require(isinstance(run["run_id"], str) and _RUN_ID.fullmatch(run["run_id"]))
    _require(type(run["attempt"]) is int and 0 < run["attempt"] <= 2**63 - 1)
    _require(run["platform"] in ("windows", "ubuntu", "local"))
    _require(run["kind"] == "unknown" or run["kind"] in _KINDS.values())
    _require(run["outcome"] in ("incomplete", "passed", "failed"))
    passed = run["outcome"] == "passed"
    _seconds(run["suite_seconds"], optional=not passed)
    _phases(run["phases"], ("export",), passed=passed)
    _require(isinstance(run["modules"], list) and (run["modules"] or not passed))
    seen = set()
    for module in run["modules"]:
        _validate_module(module, passed)
        _require(module["module"] not in seen)
        seen.add(module["module"])


def _unique_keys(pairs: list[tuple]) -> dict:
    record = dict(pairs)
    _require(len(record) == len(pairs))
    return record


def read_profile(path: Path, *, expected: tuple[str, int, str] | None = None) -> dict:
    """Read a validated profile, optionally matching the run, attempt and platform."""
    try:
        run = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    except OSError:
        raise ProfileError("profile_read_failed") from None
    except ValueError, RecursionError:
        raise ProfileError("invalid_profile") from None
    validate(run)
    if expected is not None and expected != (run["run_id"], run["attempt"], run["platform"]):
        raise ProfileError("profile_mismatch")
    return run


def write_checkpoint(path: Path, run: dict) -> None:
    """Replace only after validation and a complete write in the destination directory."""
    validate(run)
    _replace(path, json.dumps(run, allow_nan=False, separators=(",", ":")))


def _replace(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete_on_close=False
        ) as stream:
            stream.write(text)
            stream.close()
            Path(stream.name).replace(path)
    except OSError:
        raise ProfileError("profile_write_failed") from None


def _duration(seconds: float | None) -> str:
    return "—" if seconds is None else f"{seconds:.3f}"


def ranked_modules(run: dict) -> list[dict]:
    """Order measured modules first without confusing unstarted work with zero."""
    return sorted(
        run["modules"],
        key=lambda m: (m["seconds"] is None, -(m["seconds"] or 0), m["module"]),
    )


def render(run: dict) -> str:
    """Render the same validated snapshot for the local file and Actions summary."""
    validate(run)
    tests = [test for module in run["modules"] for test in module["tests"]]
    counts = Counter(test["outcome"] for test in tests)
    outcomes = ", ".join(f"{counts[key]} {key}" for key in sorted(counts)) or "0 tests"
    export = run["phases"][0]
    lines = [
        f"### Management · {run['platform']} · {run['kind']} · {run['outcome']} · "
        f"{_duration(run['suite_seconds'])} s · {outcomes}",
        "",
        f"Product export: {_duration(export['seconds'])} s ({export['outcome']}). "
        "All times in seconds. Host spans overlap pytest phases; do not add them to elapsed.",
        "",
        "| Module | Elapsed | Setup | Call | Teardown | Compile | Readiness | "
        "Browser startup | Cleanup |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    columns = (*_TEST_PHASES, "compile", "readiness", "browser_startup", "cleanup")
    for module in ranked_modules(run):
        totals: dict[str, float] = {}
        for record in [module, *module["tests"]]:
            for phase in record["phases"]:
                if phase["seconds"] is not None:
                    name = phase["name"]
                    totals[name] = totals.get(name, 0.0) + phase["seconds"]
        cells = [_duration(module["seconds"]), *(_duration(totals.get(k)) for k in columns)]
        lines.append(f"| `{module['module']}` | " + " | ".join(cells) + " |")

    lines.extend(["", "#### Slowest tests", ""])
    measured = [test for test in tests if test["seconds"] is not None]
    for test in sorted(measured, key=lambda t: (-t["seconds"], t["id"]))[:10]:
        lines.append(f"- `{test['id']}` · {_duration(test['seconds'])} s · {test['outcome']}")
    if not measured:
        lines.append("No measured tests.")
    return "\n".join(lines) + "\n"


def publish(path: Path, run: dict, summary: str | None) -> None:
    validate(run)
    run["modules"] = ranked_modules(run)
    write_checkpoint(path, run)
    text = render(run)
    _replace(path.with_suffix(".md"), text)
    if summary:
        try:
            with Path(summary).open("a", encoding="utf-8") as stream:
                stream.write(text)
        except OSError:
            raise ProfileError("profile_summary_failed") from None
