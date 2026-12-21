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

    def clock(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        if not 0 <= seconds <= WINDOW - self.seconds:
            raise ValueError("binding_invalid")
        self.seconds += seconds

    def arm(self, path: str, api_version: str) -> dict[str, Any]:
        if api_version != VERSION:
            raise LookupError("invalid_evidence")
        for key, app in APPS.items():
            if path == app or path.startswith(app + "/revisions"):
                sample = (
                    self.samples.get((int(self.seconds), path))
                    if self.seconds.is_integer()
                    else None
                )
                if sample is not None and sample.body is not None:
                    return deepcopy(sample.body)
                reason = "incomplete" if sample is None else "denied"
                self.failures.setdefault(key, reason)
                raise LookupError(reason)
        raise LookupError("invalid_evidence")
