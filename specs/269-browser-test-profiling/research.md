# Research: measuring the existing management run

Decisions inherited by [#269](https://github.com/PerfectThymeTech/allegro/issues/269)
from [#223](https://github.com/PerfectThymeTech/allegro/issues/223),
2026-12-16. The [first answer](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7778368235)
sets the benchmark and keep criteria. The [second answer](https://github.com/PerfectThymeTech/allegro/pull/242#issuecomment-7778750375)
refines delivery of shared wiring, not the thresholds.

## Revised increment decision (2026-12-17)

**Decision:** Keep the existing offline tools and explicit local command.
Separate recognized CI identity from permission to record. Reuse the v1
schema and accepted test inventory; no new workflow, service or activation
flag is needed. The sections below retain parent research, not a requirement
to collect profiles or optimize in #238.

**Evidence:** At `1686b8bf`, `code/tools/scripts/ci.py:387-418,474-524`
turns recognized jobs into recording keys and appends summaries even though
artifact wiring is absent. `code/management/pyproject.toml:47` changes the
default Playwright output for all tests. The recorder inspects an inherited
key and a fixed checkpoint (`code/management/tests/profile_recorder.py:22-40`).
Hiding an upload alone would therefore not make this increment inactive.
The normal path must leave these outputs alone; an explicitly profiled child
still needs isolation from Playwright cleanup. T025 must prove both.

**Alternatives rejected:** Removing T024 loses the tested Windows identity
boundary. Treating job identity as consent introduces side effects on upgrade.
Waiting for #236 would couple a local reader to an independent delivery project.
[#263](https://github.com/PerfectThymeTech/allegro/issues/263) covers Foundation
timings, not profile upload. Doing that integration here would change shared
assets. [#235](https://github.com/PerfectThymeTech/allegro/pull/235) goes first
because its isolated management workspace affects paths, child environment
and cleanup; use its landed design rather than anticipating its final code.

## Where time belongs

**Decision:** Measure the existing `ci.py frontend` production export separately
from `ci.py test` management pytest. Join by invocation, not file age. Use
pytest reports for individual phases and monotonic spans for nested work.

**Evidence:** `code/tools/scripts/ci.py:420-466` initializes, exports and installs
Chromium before the separate backend and management test invocations.
`code/management/tests/conftest.py:197-205,258-274` loads smoke helpers;
`code/tools/scripts/smoke.py:217-385` owns the compile subprocess, readiness
poll, process tree, lock restoration and temporary directory. The editor export
in `code/management/tests/editor_app.py:581-596` is **not** the product export.
`test_shell.py` uses the separate `shell_url` path. The browser fixture is
session-scoped in pytest-playwright; attribute startup once, not per page.

**Rejected:** Adding host spans to pytest durations double-counts setup and
teardown. Charging product export to the first module distorts rankings. Log
scraping misses failed phases and risks disclosing fixture values. A second
profiling invocation would measure a different workload.

## Where reuse is safe

**Decision:** Measure first. Investigate redundant work within one existing
owned host, such as repeated preparation of identical immutable test inputs.
Require a measured saving and tests proving equivalence before retaining a change.

**Evidence:** `smoke.py:217-315` allocates fresh ports, instance, fixture, web
directory and server per invocation. `tests/browser/test_configuration_editor.py`
also calls the factory outside the ordinary module fixture. `docs/testing.md`
explains why compiled origins and editor deadlines matter. Existing
`code/tools/tests/test_smoke.py` already exercises ownership and failure paths.
Neither the [example run](https://github.com/PerfectThymeTech/allegro/actions/runs/49563443737)
nor the issue's ten paired suite timings identify a reusable phase.

**Rejected:** Sharing a server across superficially similar modules, replacing
origins in built assets, or running builds concurrently violates isolation or
timing guarantees. Changing the documentation render could change native p95
but would not demonstrate a management improvement.

## Evidence and delivery

**Decision:** Produce a versioned profile locally and keep offline parity
independent of telemetry collection. Compare full Ubuntu PR observations
and Windows nightlies in distinct first-attempt cohorts. Report sample
gaps instead of inferring cache state or parity from job success. The
[maintainer's A1 decision](questions.md#q1-cache-evidence-for-comparable-runs)
keeps verified partial restores usable without treating a dependency hit as
equivalent to a frontend hit. Unverified restores do not support timing
decisions; test parity still covers every run.

**Historical evidence at 5894e5cb:** `.github/workflows/ci.yml:157-194,281-295` enables uv caching,
disables setup-node package caching, and aggregates native, images, Terraform
and e2e. It does not currently supply both cache restore results to pytest or
attach a management profile. The proposed [#236 delivery contract](https://github.com/PerfectThymeTech/allegro/pull/236)
places browser timing inside management execution; its optional telemetry
consumer must not become a required test or a second source of job costs.
Coordinate the artifact version, cache signals and name before wiring.

**Schedule transition:** The [maintainer's evidence decision](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7789665545)
replaces the paired-PR assumption. The scheduling owner identified
`windows-validation.yml` / `windows` for scheduled and manual validation,
distinct from `ci.yml` / `native`. At the checkpoint,
`code/tools/scripts/ci.py:387-398` returned no profile key outside `native`.
[#253](https://github.com/PerfectThymeTech/allegro/pull/253) subsequently
landed and T024 added the separate identity checks. Keep that recognition
without enabling collection.
The [#236 handoff](https://github.com/PerfectThymeTech/allegro/blob/b990561b0f16d4e82b98e6c6b85d2bbc529bfefb/specs/226-ci-delivery-latency/contracts/delivery.md)
already separates tested SHA from head. Retain that distinction for the
two event sources. Do not infer a matching checkout from timestamps or
attach a prior run's profile. These are proposed integration requirements,
not evidence of deployed wiring or a speedup.

**Rejected:** Treating every PR run as warm, treating absent timings as zero,
comparing different validation tiers, or dropping failed attempts from the
flake review biases the decision. Dispatching extra runs, adding paid runners
or changing shared YAML here contradicts the maintainer answers. A historical
aggregate is useful context, not proof of exact collection parity.
