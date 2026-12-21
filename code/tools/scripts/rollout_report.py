"""Replay fixed synthetic int rollout observations without accessing a deployment."""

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
        self.failures: dict[str, str] = {}
        self.seconds = 0.0
        self.seen: dict[tuple[str, str], dict[str, Any]] = {}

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
            for field in ("healthState", "runningState", "active", "trafficWeight")
            if field in state
        }
        if (
            ("active" in fields and type(fields["active"]) is not bool)
            or ("trafficWeight" in fields and type(fields["trafficWeight"]) is not int)
            or (
                "healthState" in fields
                and fields["healthState"] not in ("Healthy", "Unhealthy", "Unknown", "None")
            )
            or ("runningState" in fields and not isinstance(fields["runningState"], str))
            or (checker.revision_reason(state) and checker.revision_health(state)[0])
        ):
            raise ValueError
        if not checker.image_omitted(state):
            image = checker.template_image(state)
            if not image:
                raise ValueError
            registry, _, reference = image.partition("/")
            fields["image"] = f"{registry.lower()}/{reference}"
        prior = self.seen.setdefault((key, name), {})
        if any(prior[field] != value for field, value in fields.items() if field in prior):
            raise ValueError
        prior.update(fields)

    def check_read(self, key: str, path: str, body: dict[str, Any]) -> None:
        app = APPS[key]
        if path == app:
            properties = checker.object_at(body, "properties")
            latest = properties.get("latestRevisionName")
            if (
                not isinstance(latest, str)
                or not latest.startswith(key + "--")
                or not checker.REVISION_NAME.fullmatch(latest)
                or checker.template_image(properties) is None
            ):
                raise ValueError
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
        return Result(None, None, None, False, False, capture, {"case": "binding_invalid"})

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
    for key, evidence in capture.images.items():
        if key in replay.failures:
            capture.images[key] = checker.ImageEvidence()
            continue
        if evidence.template_matches is None or (
            evidence.template_matches and not evidence.recipients
        ):
            replay.failures[key] = "invalid_evidence"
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
        health.status == "pass",
        images.status == "pass",
        capture,
        replay.failures,
    )
