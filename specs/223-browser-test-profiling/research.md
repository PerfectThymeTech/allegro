# Research: measuring the existing management run

Decisions for [#223](https://github.com/PerfectThymeTech/allegro/issues/223),
2026-12-16. The [first answer](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7778368235)
sets the benchmark and keep criteria. The [second answer](https://github.com/PerfectThymeTech/allegro/pull/242#issuecomment-7778750375)
refines delivery of shared wiring, not the thresholds.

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

**Decision:** Produce a versioned profile locally, expose it to the existing
native job, and keep offline parity checks independent of telemetry collection.
Use first-attempt organic PR observations with matching workloads. Report sample
gaps instead of inferring cache state or parity from job success. The
[maintainer's A1 decision](questions.md#q1-cache-evidence-for-comparable-runs)
keeps verified partial restores usable without treating a dependency hit as
equivalent to a frontend hit. Unverified restores do not support timing
decisions; test parity still covers every run.

**Evidence:** `.github/workflows/ci.yml:157-194,281-295` enables uv caching,
disables setup-node package caching, and aggregates native, images, Terraform
and e2e. It does not currently supply both cache restore results to pytest or
attach a management profile. The proposed [#236 delivery contract](https://github.com/PerfectThymeTech/allegro/pull/236)
places browser timing inside management execution; its optional telemetry
consumer must not become a required test or a second source of job costs.
Coordinate the artifact version, cache signals and name before wiring.

**Rejected:** Treating every PR run as warm, treating absent timings as zero,
comparing different validation tiers, or dropping failed attempts from the
flake review biases the decision. Dispatching extra runs, adding paid runners
or changing shared YAML here contradicts the maintainer answers. A historical
aggregate is useful context, not proof of exact collection parity.
