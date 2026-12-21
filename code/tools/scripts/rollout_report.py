"""Replay fixed synthetic int rollout observations without accessing a deployment."""

import sys
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import check_environment as checker

CASES = (
    "healthy",
    "recovered",
    "no-history",
    "stale",
    "pull-failed",
    "partial",
    "denied",
    "wrong-run",
    "later-failure",
)
APP_ROOT = "/subscriptions/synthetic/resourceGroups/fixture/providers/Microsoft.App/containerApps"
APPS = {key: f"{APP_ROOT}/{key}" for key in ("runtime", "management")}
VERSION = checker.API_VERSIONS["microsoft.app/containerapps"]
PAGE_TWO = APPS["runtime"] + "/revisions?next=2"
WINDOW = 300
REPOSITORY = "ghcr.io/perfectthymetech/allegro"
OLD_IMAGE = f"{REPOSITORY}/runtime:v1.0.0"
ACTIONS = {
    "binding_invalid": "Compare the candidate, run, attempt, pins and observation times.",
    "image_mismatch": "Compare the full reviewed pin with the template and affected traffic share.",
    "pull_failed": "Check the simulated pull failure against the reviewed image pin.",
    "incomplete": "Check for missing pages or named revision reads before retrying.",
    "denied": "Check which simulated read was denied. Do not change Azure permissions.",
    "invalid_evidence": "Check the fixture for malformed or conflicting revision data and weights.",
    "unhealthy": "Inspect the simulated health and running state of the affected revision.",
    "inactive": "Check why the simulated traffic split includes an inactive revision.",
    "later_failure": "Investigate the later check. Matching images cannot clear its failure.",
}


@dataclass(frozen=True)
class Binding:
    name: str
    candidate: str = "a" * 40
    run: int = 229
    attempt: int = 2
    start: datetime = datetime(2026, 1, 1, tzinfo=UTC)
    runtime: str = f"{REPOSITORY}/runtime:v2.0.0"
    management: str = f"{REPOSITORY}/management@sha256:" + "b" * 64

    def matches(self, reviewed: Binding) -> bool:
        return (
            self == reviewed
            and type(self.run) is int
            and type(self.attempt) is int
            and self.start.tzinfo is UTC
        )


@dataclass(frozen=True)
class Sample:
    binding: Binding
    observed: datetime
    path: str
    body: dict[str, Any] | None  # None models an explicitly denied read.


@dataclass(frozen=True)
class Case:
    binding: Binding
    later_failure: bool
    samples: dict[tuple[int, str], Sample]


def revision(name: str, image: str, weight: int) -> dict[str, Any]:
    return {
        "name": name,
        "properties": {
            "active": True,
            "healthState": "Healthy",
            "runningState": "Running",
            "trafficWeight": weight,
            "template": {"containers": [{"image": image}]},
        },
    }


def observations(binding: Binding, seconds: int) -> dict[str, dict[str, Any] | None]:
    reads: dict[str, dict[str, Any] | None] = {}
    for key, path in APPS.items():
        image = binding.runtime if key == "runtime" else binding.management
        collection = path + "/revisions"
        latest = revision(f"{key}--1", image, 99 if key == "runtime" else 100)
        if key == "runtime" and binding.name == "pull-failed":
            latest["properties"].update(
                healthState="Unhealthy", runningState="Failed", runningStateDetails="ErrImagePull"
            )
        reads[path] = {
            "properties": {
                "latestRevisionName": latest["name"],
                "template": deepcopy(latest["properties"]["template"]),
            }
        }
        rows = [latest]
        if binding.name != "no-history":
            rows.append(revision(f"{key}--0", image, 0))
        page: dict[str, Any] = {"value": rows}
        reads[collection] = page
        if key == "runtime":
            stale = binding.name == "stale" or (binding.name == "recovered" and seconds < WINDOW)
            split = revision("runtime--2", OLD_IMAGE if stale else image, 1)
            page["nextLink"] = checker.ARM + PAGE_TWO
            if binding.name != "partial":
                reads[PAGE_TWO] = None if binding.name == "denied" else {"value": [split]}
            reads[collection + "/" + split["name"]] = deepcopy(split)
        for row in rows:
            reads[collection + "/" + row["name"]] = deepcopy(row)
    return reads


def make_case(name: str) -> Case:
    if name not in CASES:
        raise ValueError("binding_invalid")
    binding = Binding(name)
    observed = replace(binding, run=228) if name == "wrong-run" else binding
    samples = {}
    # Supply snapshots at the checker's polling instants, including the deadline.
    for seconds in range(0, WINDOW + 1, 10):
        instant = binding.start + timedelta(seconds=seconds)
        for path, body in observations(binding, seconds).items():
            samples[seconds, path] = Sample(observed, instant, path, body)
    return Case(binding, name == "later-failure", samples)


class Replay:
    """Time-indexed synthetic responses. A failed read cannot be cleared by a retry."""

    def __init__(self, case: Case):
        binding = case.binding
        if (
            not isinstance(binding, Binding)
            or binding.name not in CASES
            or not binding.matches(Binding(binding.name))
            or case.later_failure is not (binding.name == "later-failure")
            or not isinstance(case.samples, dict)
            or not case.samples
        ):
            raise ValueError("binding_invalid")
        for (seconds, path), sample in case.samples.items():
            if (
                type(seconds) is not int
                or not 0 <= seconds <= WINDOW
                or not isinstance(sample, Sample)
                or not isinstance(sample.binding, Binding)
                or not sample.binding.matches(binding)
                or sample.path != path
                or sample.observed != binding.start + timedelta(seconds=seconds)
                or sample.observed.tzinfo is not UTC
            ):
                raise ValueError("binding_invalid")
        self.samples = deepcopy(case.samples)
        self.expected = {"runtime": binding.runtime, "management": binding.management}
        self.failures: dict[str, str] = {}
        self.seconds = 0.0
        self.seen: dict[tuple[str, str], dict[str, Any]] = {}
        self.latest: dict[str, str] = {}
        self.latest_health: set[str] = set()
        self.wrong_template: set[str] = set()

    def clock(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        if not 0 <= seconds <= WINDOW - self.seconds:
            raise ValueError("binding_invalid")
        self.seconds += seconds
        if seconds:
            self.seen.clear()

    def check_revision(self, key: str, row: object, named: str | None = None) -> None:
        """Cross-check overlapping facts, leaving traffic selection to the checker."""
        name = checker.object_at(row).get("name")
        state = checker.object_at(row, "properties")
        if not isinstance(name, str) or not name.startswith(key + "--") or not state:
            raise ValueError
        if named is not None and (name != named or "healthState" not in state):
            raise ValueError
        fields = {
            field: state[field]
            for field in (
                "healthState",
                "runningState",
                "runningStateDetails",
                "active",
                "trafficWeight",
            )
            if field in state
        }
        weight = fields.get("trafficWeight")
        if (
            ("active" in fields and type(fields["active"]) is not bool)
            or ("trafficWeight" in fields and (type(weight) is not int or not 0 <= weight <= 100))
            or (
                "healthState" in fields
                and fields["healthState"] not in ("Healthy", "Unhealthy", "Unknown", "None")
            )
            or (
                "runningState" in fields
                and fields["runningState"] not in checker.SUPPORTED_RUNNING_STATES
            )
            or (checker.revision_reason(state) and checker.revision_health(state)[0])
        ):
            raise ValueError
        if not checker.image_omitted(state):
            image = checker.template_image(state)
            if not image:
                raise ValueError
            registry, _, reference = image.partition("/")
            fields["image"] = f"{registry.lower()}/{reference}"
        if name == self.latest.get(key) and "healthState" in fields:
            self.latest_health.add(key)
        prior = self.seen.setdefault((key, name), {})
        if any(prior[field] != value for field, value in fields.items() if field in prior):
            raise ValueError
        prior.update(fields)

    def check_read(self, key: str, path: str, body: dict[str, Any]) -> None:
        app = APPS[key]
        if path == app:
            properties = checker.object_at(body, "properties")
            latest = properties.get("latestRevisionName")
            image = checker.template_image(properties)
            if (
                not isinstance(latest, str)
                or not latest.startswith(key + "--")
                or not checker.REVISION_NAME.fullmatch(latest)
                or image is None
            ):
                raise ValueError
            # Compare every app read, including health polls: a wrong template is not lag.
            if not checker.image_matches(self.expected[key], image):
                self.wrong_template.add(key)
        elif path.startswith(app + "/revisions/"):
            self.check_revision(key, body, path.rsplit("/", 1)[1])
        else:
            rows = checker.object_at(body).get("value")
            if not isinstance(rows, list):
                raise ValueError
            for row in rows:
                self.check_revision(key, row)

    def arm(self, path: str, api_version: str) -> dict[str, Any]:
        if api_version != VERSION:
            raise LookupError("invalid_evidence")
        for key, app in APPS.items():
            if path == app or path.startswith(app + "/revisions"):
                if key in self.failures:
                    raise LookupError(self.failures[key])
                sample = (
                    self.samples.get((int(self.seconds), path))
                    if self.seconds.is_integer()
                    else None
                )
                if sample is not None and sample.body is not None:
                    try:
                        self.check_read(key, path, sample.body)
                    except ValueError:
                        reason = "invalid_evidence"
                    else:
                        if path == app:
                            self.latest[key] = sample.body["properties"]["latestRevisionName"]
                            self.latest_health.discard(key)
                        return deepcopy(sample.body)
                else:
                    reason = "incomplete" if sample is None else "denied"
                self.failures[key] = reason
                raise LookupError(reason)
        raise LookupError("invalid_evidence")

    def arm_post(self, path: str, api_version: str, body: dict[str, Any]) -> int:
        raise NotImplementedError

    def graph(self, path: str) -> dict[str, Any]:
        raise NotImplementedError

    def token(self, resource: str) -> str:
        raise NotImplementedError


@dataclass
class Result:
    binding: Binding | None
    observed: datetime | None
    later_failure: bool | None
    health_ok: bool
    images_ok: bool
    capture: checker.RolloutCapture
    failures: dict[str, str]

    @classmethod
    def unavailable(cls, reason: str) -> Result:
        return cls(None, None, None, False, False, checker.RolloutCapture(), {"case": reason})

    @property
    def passed(self) -> bool:
        return (
            self.health_ok and self.images_ok and not self.failures and self.later_failure is False
        )


def pin(image: str) -> dict[str, str]:
    if "@" in image:
        repository, digest = image.split("@")
        return {"repository": repository, "digest": digest}
    repository, tag = image.rsplit(":", 1)
    return {"repository": repository, "tag": tag}


def evaluate(case: Case) -> Result:
    """Run just the two delivery rollout checks; never expose their diagnostic text."""
    capture = checker.RolloutCapture()
    try:
        replay = Replay(case)
    except ValueError:
        return Result.unavailable("binding_invalid")

    binding = case.binding
    apps = {key: {"name": key, "id": path} for key, path in APPS.items()}
    expected = {"runtime": binding.runtime, "management": binding.management}
    pins = {key: {"image": pin(image)} for key, image in expected.items()}
    context = checker.Context(
        environment="int",
        manifest={"container_apps": apps},
        files={"app_environment": {"container_apps": pins}},
        access=replay,
        clock=replay.clock,
        sleep=replay.sleep,
        wait_seconds=WINDOW,
        capture=capture,
    )
    health = checker.revisions_healthy(context)
    images = checker.images_running(context)
    health_ok = health.status == "pass"
    images_ok = images.status == "pass"
    for key, evidence in capture.images.items():
        if key in replay.failures:
            capture.images[key] = checker.ImageEvidence()
            continue
        if evidence.latest_diagnostic is not None and not evidence.latest_diagnostic.healthy:
            health_ok = False
        if key not in replay.latest_health:
            # The final snapshot must list the latest revision with explicit health.
            replay.failures[key] = "invalid_evidence"
        if evidence.template_matches is None or (
            evidence.template_matches and not evidence.recipients
        ):
            replay.failures[key] = "invalid_evidence"
        if key in replay.wrong_template:
            # A later matching sample cannot supply recipients after a wrong template.
            capture.images[key] = checker.ImageEvidence(
                template_matches=False, latest_diagnostic=evidence.latest_diagnostic
            )
            images_ok = False
            continue
        allowed = {expected[key]}
        if key == "runtime":
            allowed.add(OLD_IMAGE)
        for index, row in enumerate(evidence.recipients):
            public = next(
                (pin for pin in allowed if row.image and checker.image_matches(pin, row.image)),
                None,
            )
            evidence.recipients[index] = replace(row, image=public)
    return Result(
        binding,
        binding.start + timedelta(seconds=replay.clock()),
        case.later_failure,
        health_ok,
        images_ok,
        capture,
        replay.failures,
    )


def state_label(value: bool | None, positive: str, negative: str) -> str:
    if type(value) is not bool:
        return "unavailable"
    return positive if value else negative


def recipient_row(
    app: str, label: str, expected: str, row: checker.RecipientEvidence
) -> tuple[str, list[str]]:
    codes = [code for code in ("inactive", "unhealthy", "image_mismatch") if code in row.reasons]
    if "ErrImagePull" in row.reasons or "ImagePullBackOff" in row.reasons:
        codes.append("pull_failed")
    if "revisions_unreadable" in row.reasons or (row.reasons and not codes):
        codes.append("invalid_evidence")
    allowed = (expected, OLD_IMAGE) if app == "runtime" else (expected,)
    image = f"`{row.image}`" if row.image in allowed else "unavailable"
    valid_weight = type(row.weight) is int and 1 <= row.weight <= 100
    share = f"{row.weight}%" if valid_weight else "unavailable"
    active = state_label(row.active, "yes", "no")
    health = state_label(row.healthy, "healthy", "unhealthy")
    if not codes and (
        not valid_weight
        or row.image != expected
        or row.active is not True
        or row.healthy is not True
    ):
        codes.append("invalid_evidence")
    return (
        f"| {app} | {label} | `{expected}` | {image} | {share} | {active} | {health} |",
        codes,
    )


def render(name: str, result: Result) -> tuple[str, int]:
    """Project only reviewed metadata, fixed messages and validated recipient fields."""
    if name not in CASES:
        raise ValueError("binding_invalid")
    binding = Binding(name)
    observed = result.observed
    bound = (
        isinstance(result.binding, Binding)
        and result.binding.matches(binding)
        and type(observed) is datetime
        and observed.tzinfo is UTC
        and binding.start <= observed <= binding.start + timedelta(seconds=WINDOW)
        and result.later_failure is (name == "later-failure")
    )
    issues: list[tuple[str, str]] = []
    if not bound:
        invalid = result.failures.get("case") == "invalid_evidence"
        issues.append(("case", "invalid_evidence" if invalid else "binding_invalid"))
    elif result.later_failure:
        issues.append(("deployment", "later_failure"))

    rows = []
    missing = []
    history = []
    apps = (("runtime", "R", binding.runtime), ("management", "M", binding.management))
    for app, prefix, pin in apps:
        evidence = result.capture.images.get(app) if bound and app not in result.failures else None
        latest = result.capture.latest.get(app) if bound else None
        zeros = evidence.zero_weight_count if evidence else None
        historical = "unknown"
        if zeros is not None:
            if type(zeros) is not int or zeros < 0:
                issues.append((app, "invalid_evidence"))
            elif zeros > 0:
                historical = "0% (explicit zero-weight revision observed)"
        history.append(f"- {app}: {historical}")
        if not evidence or not evidence.recipients:
            expected = f"`{pin}`" if bound else "unavailable"
            missing.append(f"- {app}: expected {expected}; serving unavailable")
        if not bound:
            continue
        if app in result.failures:
            reason = result.failures[app]
            issues.append((app, reason if reason in ACTIONS else "invalid_evidence"))
            continue
        if latest is None or evidence is None:
            issues.append((app, "incomplete"))
            continue
        for state in (latest, evidence.latest_diagnostic):
            if state is not None and state.healthy is not True:
                pull = state.reason in ("ImagePullBackOff", "ErrImagePull")
                issues.append((f"{app} latest", "pull_failed" if pull else "unhealthy"))
        if evidence.template_matches is False:
            issues.append((f"{app} template", "image_mismatch"))
        elif not evidence.recipients or evidence.template_matches is not True or zeros is None:
            issues.append((app, "incomplete"))
        for index, row in enumerate(evidence.recipients, 1):
            label = f"{prefix}{index}"
            line, codes = recipient_row(app, label, pin, row)
            rows.append(line)
            issues.extend((f"{app} {label}", code) for code in codes)

    if not result.passed and not issues:
        issues.append(("case", "invalid_evidence"))
    later = "FAILED" if result.later_failure else "no failure"
    candidate = f"`{binding.candidate}`" if bound else "unavailable"
    run = f"{binding.run} (attempt {binding.attempt})" if bound else "unavailable"
    time = observed.strftime("%Y-%m-%dT%H:%M:%SZ") if bound else "unavailable"
    lines = [
        f"# Synthetic rollout: {'FAIL' if issues else 'PASS'}",
        "",
        f"- Later check: {later if bound else 'unavailable'}",
        f"- Case: `{name}`",
        f"- Candidate: {candidate}",
        f"- Run: {run}",
        f"- Observed: {time}",
        "",
        "| App | Revision | Expected image | Serving image | Traffic | Active | Health |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *rows,
        "",
        *missing,
        *([""] if missing else []),
        "## History",
        "",
        *history,
        "",
        "## Skipped probes",
        "",
        "- Functional checks: not run",
        "- Private probes: not run",
        "",
        "## Reason codes",
        "",
    ]
    lines.extend(f"- {scope}: `{code}`" for scope, code in dict.fromkeys(issues))
    if not issues:
        lines.append("None.")
    lines.extend(["", "## Next steps", ""])
    for code in dict.fromkeys(code for _, code in issues):
        lines.append(f"- `{code}`: {ACTIONS[code]}")
    if not issues:
        lines.append("Cite only as a synthetic observation, not proof of a live deployment.")
    return "\n".join(lines), int(bool(issues))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] != "--case" or args[1] not in CASES:
        print("Usage: rollout_report.py --case NAME", file=sys.stderr)
        return 2
    name = args[1]
    try:
        text, status = render(name, evaluate(make_case(name)))
    except Exception:
        # Never emit exception text or a partially rendered report.
        text, status = render(name, Result.unavailable("invalid_evidence"))
    print(text)
    return status


if __name__ == "__main__":
    sys.exit(main())
