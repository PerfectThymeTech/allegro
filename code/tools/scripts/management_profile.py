"""Validate, checkpoint and compare management profile v1 without raw pytest data."""

import hashlib
import json
import ntpath
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import NamedTuple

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


class MissingProfile(ProfileError):
    """A referenced profile was not collected."""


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


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    except OSError:
        raise ProfileError("profile_read_failed") from None
    except ValueError, RecursionError:
        raise ProfileError("invalid_profile") from None


def read_profile(path: Path, *, expected: tuple[str, int, str] | None = None) -> dict:
    """Read a validated profile, optionally matching the run, attempt and platform."""
    run = _read_json(path)
    if not isinstance(run, dict):
        raise ProfileError("invalid_profile")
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


_OBSERVATION_FIELDS = (
    "repository",
    "workflow",
    "event",
    "job",
    "run_id",
    "attempt",
    "revision",
    "workload",
    "tier",
    "image",
    "platform",
    "variant",
    "kind",
    "outcome",
    "suite_seconds",
    "created_at",
    "completed_at",
    "checks_completed_at",
    "jobs",
    "profile",
    "new_flake",
)
_SOURCES = {
    ("windows-validation.yml", "windows", "windows"): ("schedule", "workflow_dispatch"),
    ("ci.yml", "native", "ubuntu"): ("pull_request", "push", "merge_group", "workflow_dispatch"),
    ("ci.yml", "native", "windows"): ("pull_request", "push", "merge_group", "workflow_dispatch"),
}


def _match_key(row: dict) -> tuple[str, ...]:
    return tuple(row[key] for key in ("repository", "revision", "workload", "tier", "variant"))


def _observations(path: Path) -> list[dict]:
    _require(not path.as_posix().startswith("//") and not path.is_symlink() and path.is_file())
    rows = _read_json(path)
    if not isinstance(rows, list) or not rows:
        raise ProfileError("missing_observations")
    seen = set()
    sources = {}
    attempts = {}
    for row in rows:
        _fields(row, *_OBSERVATION_FIELDS)
        for key in (
            "repository",
            "workflow",
            "event",
            "job",
            "platform",
            "run_id",
            "revision",
            "workload",
            "image",
            "profile",
        ):
            _require(isinstance(row[key], str))
        _require(re.fullmatch(r"[\w-]+/[\w-][\w.-]*", row["repository"], re.ASCII))
        _require(re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", row["revision"]))
        _require(row["revision"].strip("0"))
        _require(re.fullmatch(r"[1-9][0-9]{0,19}", row["run_id"]))
        _require(type(row["attempt"]) is int and 0 < row["attempt"] <= 2**63 - 1)
        _require(row["tier"] == "full" and row["variant"] in ("baseline", "optimized", "pilot"))
        _require(row["workload"].strip() and row["image"].strip())
        _require(row["kind"] == "unknown" or row["kind"] in _KINDS.values())
        _require(row["outcome"] in ("passed", "failed", "incomplete", "cancelled"))
        _require(isinstance(row["jobs"], list))
        _require(row["new_flake"] is None or type(row["new_flake"]) is bool)
        source = row["workflow"], row["job"], row["platform"]
        _require(row["event"] in _SOURCES.get(source, ()))
        identity = (row["repository"], row["run_id"], row["attempt"], *source)
        if identity in seen:
            raise ProfileError("duplicate_observation")
        seen.add(identity)
        # Reruns and matrix legs cannot change the checkout or workflow of a run.
        key = row["repository"], row["run_id"]
        origin = (row["workflow"], row["event"], _match_key(row), row["created_at"])
        _require(sources.setdefault(key, origin) == origin)
        attempt = (*key, row["attempt"])
        billing = row["completed_at"], row["checks_completed_at"], row["jobs"]
        _require(attempts.setdefault(attempt, billing) == billing)
    return rows


def _bound_profile(directory: Path, row: dict) -> dict:
    name = row["profile"]
    _require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*\.json", name))
    path = directory / name
    try:
        _require(not ntpath.isreserved(name) and not path.is_symlink())
        if not path.is_file():
            raise MissingProfile("profile_unavailable")
        _require(path.resolve().parent == directory.resolve())
    except OSError:
        raise ProfileError("profile_unavailable") from None
    run = read_profile(path, expected=(row["run_id"], row["attempt"], row["platform"]))
    _seconds(row["suite_seconds"], optional=True)
    expected = "incomplete" if row["outcome"] == "cancelled" else row["outcome"]
    if run["outcome"] != expected or any(run[k] != row[k] for k in ("kind", "suite_seconds")):
        raise ProfileError("profile_mismatch")
    return run


def _manifest(run: dict) -> dict[str, tuple[str, ...]]:
    # validate() has already rejected duplicate modules and duplicate IDs within a module.
    return {
        test["id"]: (test["outcome"], *(phase["outcome"] for phase in test["phases"]))
        for module in run["modules"]
        for test in module["tests"]
    }


def _differing_ids(left: dict, right: dict) -> set[str]:
    return {key for key in left.keys() | right.keys() if left.get(key) != right.get(key)}


def compare(path: Path) -> int:
    rows = _observations(path)
    if len(rows) != 2 or {row["platform"] for row in rows} != {"ubuntu", "windows"}:
        raise ProfileError("expected_one_profile_per_platform")
    if _match_key(rows[0]) != _match_key(rows[1]):
        raise ProfileError("unmatched_checkout_or_workload")
    left, right = (_bound_profile(path.parent, row) for row in rows)
    manifest = _manifest(left)
    differing = _differing_ids(manifest, _manifest(right))
    if differing:
        raise ProfileError("parity_mismatch: " + ", ".join(sorted(differing)))
    if left["outcome"] != "passed" or right["outcome"] != "passed":
        raise ProfileError("profile_not_passed")
    return len(manifest)


def _utc(value: str) -> datetime:
    _require(isinstance(value, str))
    try:
        instant = datetime.fromisoformat(value)
    except ValueError:
        raise ProfileError("invalid_timestamp") from None
    _require(instant.utcoffset() == timedelta(0))
    return instant


def _timings(row: dict, rates: dict) -> dict:
    created, completed = _utc(row["created_at"]), _utc(row["completed_at"])
    if row["workflow"] == "ci.yml":
        endpoint = _utc(row["checks_completed_at"])
    else:
        _require(row["checks_completed_at"] is None)
        endpoint = completed
    _require(created <= endpoint <= completed)
    seen = set()
    minutes = Counter()
    cost = Decimal(0)
    times = {}
    for job in row["jobs"]:
        _fields(
            job,
            "job_id",
            "runner",
            "created_at",
            "started_at",
            "completed_at",
            "billed_minutes",
            "unit_rate",
        )
        name, runner = job["job_id"], job["runner"]
        _require(isinstance(name, str) and name.strip() and name not in seen)
        seen.add(name)
        _require(runner in ("windows", "ubuntu"))
        queued, start, end = (_utc(job[k]) for k in ("created_at", "started_at", "completed_at"))
        _require(created <= queued <= start <= end <= completed)
        if name == row["job"]:
            _require(runner == row["platform"] and end <= endpoint)
            times = {
                "queue_seconds": (start - queued).total_seconds(),
                "job_seconds": (end - start).total_seconds(),
            }
        billed, rate = job["billed_minutes"], job["unit_rate"]
        _seconds(billed)
        _seconds(rate)
        _require(rate > 0 and rates.setdefault(runner, rate) == rate)
        _require(billed > 0 or start == end)
        minutes[runner] += billed
        _seconds(minutes[runner])
        cost += Decimal(str(billed)) * Decimal(str(rate))
    _require(times and 0 < row["suite_seconds"] <= times["job_seconds"])
    _require(0 < cost <= sys.float_info.max)
    return {
        **times,
        "elapsed_seconds": (endpoint - created).total_seconds(),
        "suite_seconds": row["suite_seconds"],
        "minutes": minutes,
        "cost": cost,
    }


def _distribution(values: list[float]) -> dict:
    values.sort()
    return {"median": median(values), "p95": values[(95 * len(values) - 1) // 100]}


def _summarize(samples: list[dict]) -> dict:
    minutes = Counter()
    for sample in samples:
        minutes.update(sample["minutes"])
    for total in minutes.values():
        _seconds(total)
    return {
        "count": len(samples),
        "sufficient": len(samples) >= 10,
        "runner_minutes": dict(minutes),
        "cost_per_run": float(sum(s["cost"] for s in samples) / len(samples)),
        **{
            key: _distribution([s[key] for s in samples])
            for key in ("suite_seconds", "job_seconds", "queue_seconds", "elapsed_seconds")
        },
    }


class _Cohort(NamedTuple):
    repository: str
    workflow: str
    event: str
    job: str
    platform: str
    workload: str
    tier: str
    image: str
    kind: str


def _eligible_source(row: dict) -> bool:
    return (row["platform"], row["event"]) in {("ubuntu", "pull_request"), ("windows", "schedule")}


def _decisions(variants: dict, windows: bool, no_flakes: bool) -> None:
    baseline, optimized = variants["baseline"], variants["optimized"]
    limit = Decimal("0.85") if windows else Decimal(1)
    optimized["target_met"] = Decimal(str(optimized["suite_seconds"]["median"])) <= (
        Decimal(str(baseline["suite_seconds"]["median"])) * limit
    )
    if windows:
        optimized["above_35_minutes"] = optimized["job_seconds"]["p95"] > 35 * 60
    pilot = variants.get("pilot")
    if not pilot or not pilot["sufficient"]:
        return
    pilot["within_cost_limit"] = Decimal(str(pilot["cost_per_run"])) <= (
        Decimal(str(optimized["cost_per_run"])) * Decimal("1.10")
    )
    pilot["no_new_flakes"] = no_flakes
    before, after = optimized["elapsed_seconds"], pilot["elapsed_seconds"]
    pilot["pr_latency"] = (
        "not_applicable"
        if windows
        else (before["median"] - after["median"] >= 180 and after["p95"] <= before["p95"])
    )


def _check_population(directory: Path, rows: list[dict], counts: Counter) -> list[dict]:
    """Check all inventories before any eligibility filter, including unknown cache states."""
    inventories = {}
    witnesses = Counter()
    validated = []
    differences = set()
    for row in rows:
        counts[row["kind"]] += 1
        if row["outcome"] != "passed":
            counts[row["outcome"]] += 1
        if row["attempt"] != 1:
            counts["reruns"] += 1
        if not _eligible_source(row):
            counts["other_sources"] += 1
        if row["new_flake"] is not False:
            counts["new_flakes" if row["new_flake"] else "unknown_flakes"] += 1
        try:
            run = _bound_profile(directory, row)
        except MissingProfile:
            counts["missing"] += 1
            continue
        inventory = _manifest(run)
        key = row["repository"], row["workload"]
        reference = inventories.setdefault(key, inventory)
        differences.update(_differing_ids(reference, inventory))
        if run["outcome"] != "passed":
            continue
        validated.append(row)
        if (
            row["platform"] == "ubuntu"
            and row["event"] in ("pull_request", "push")
            and row["attempt"] == 1
        ):
            witnesses[_match_key(row)] += 1

    matched = []
    for row in validated:
        if row["event"] == "schedule":
            matches = witnesses[_match_key(row)]
            if matches != 1:
                counts["unmatched" if not matches else "ambiguous"] += 1
                continue
        matched.append(row)
    if differences:
        counts["parity_differences"] = len(differences)
        print("parity_mismatch: " + ", ".join(sorted(differences)), file=sys.stderr)
    return matched


def benchmark(path: Path) -> dict:
    """Compare local evidence only. No nightly result can authorize a PR-latency pilot."""
    rows = _observations(path)
    gaps = (
        "missing",
        "unmatched",
        "ambiguous",
        "failed",
        "cancelled",
        "incomplete",
        "parity_differences",
    )
    counts = Counter(
        dict.fromkeys(
            (
                *gaps,
                *_KINDS.values(),
                "unknown",
                "reruns",
                "other_sources",
                "new_flakes",
                "unknown_flakes",
            ),
            0,
        )
    )
    groups = defaultdict(list)
    rates = {}
    for row in _check_population(path.parent, rows, counts):
        if not _eligible_source(row) or row["attempt"] != 1 or row["kind"] == "unknown":
            continue
        key = _Cohort(*(row[k] for k in _Cohort._fields))
        groups[key, row["variant"]].append(_timings(row, rates))

    comparisons = defaultdict(dict)
    cohorts = []
    for (key, variant), samples in sorted(groups.items()):
        summary = {
            "cohort": hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16],
            "platform": key.platform,
            "event": key.event,
            "variant": variant,
            "kind": key.kind,
            "aspirational_minutes": 20 if key.platform == "windows" else 10,
            **_summarize(samples),
        }
        cohorts.append(summary)
        comparisons[key][variant] = summary

    qualified = {
        key: variants
        for key, variants in comparisons.items()
        if all(variants.get(v, {}).get("sufficient") for v in ("baseline", "optimized"))
    }
    coverage = defaultdict(set)
    for key in qualified:
        coverage[key.repository, key.workload].add(key.platform)
    complete = not any(counts[k] for k in gaps) and any(
        len(os_set) == 2 for os_set in coverage.values()
    )
    if complete:
        for key, variants in qualified.items():
            if len(coverage[key.repository, key.workload]) == 2:
                _decisions(
                    variants,
                    key.platform == "windows",
                    not counts["new_flakes"] and not counts["unknown_flakes"],
                )
    return {
        "complete": complete,
        "counts": dict(counts),
        "cohorts": cohorts,
        "decision": "retain_unsplit" if complete else "incomplete",
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("compare", "benchmark"):
        print("usage: management_profile.py {compare,benchmark} OBSERVATIONS_JSON", file=sys.stderr)
        return 2
    try:
        if argv[0] == "benchmark":
            result = benchmark(Path(argv[1]))
            print(json.dumps(result, allow_nan=False, sort_keys=True))
            return 0 if result["complete"] else 1
        print(f"parity: {compare(Path(argv[1]))} tests matched")
    except ProfileError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
