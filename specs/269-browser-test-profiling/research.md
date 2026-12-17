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

## T026: Windows verification of F1 (2026-12-17)

**Scope.** [Diagnosis only](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7808783615)
at `487e1e6a`. The implementation and tests are unchanged from `d3475566`.
No workflow, real profile, browser suite or benchmark was started. The
original result remains a failure, not a retryable qualification sample.

**What failed originally.** `changes6` sets `GITHUB_JOB=images`. The test
checks that `_profile_key("frontend")` is `None` before invoking the ordinary
commands (`code/tools/tests/test_management_profile.py:511-521`).
The exception at `code/tools/scripts/ci.py:398` occurs only after the
ignore check and initial lock snapshot, during input copy or comparison of
the disposable lock with that snapshot, before yielding that workspace.
It is not a profile-key or evidence-write error. The handler replaces
`OSError`, `ValueError` and `SubprocessError` with the same fixed category
and suppresses the chain in terminal output. The original log retained
only that category and the temporary fixture was no longer present.
The evidence cannot distinguish a Git listing failure or timeout, a file
operation failure or a lock mismatch. No specific cause among those is proven.

**Controlled comparison.** Windows, CPython 3.14.10, pytest 9.2.0, Git
2.56.1.windows.1. Used the same pinned tools and ordinary pytest fixtures
with a temporary read-only observer for stage times and exception classes.
One invocation selected the failing node alone. One selected the complete
profile and smoke modules followed by the existing unprivileged-native,
Windows-validation and full-native-command tests. No retries, timeout
changes, fixture substitutions or changed assertions.

| Observation for the images case | Isolated | Combined |
| --- | --- | --- |
| Position and result | 1 of 1, passed | 98 of 272, passed |
| Frontend / test copy time, seconds | 0.750 / 0.431 | 0.384 / 0.333 |
| Commands, including lock checks | 8 | 8 |
| Input listing in both copies | Reviewed lock only | Reviewed lock only |
| Lock and sentinel profile unchanged, no summary, copies disposed | Yes | Yes |

All 32 input listings across the combined unrelated-job cases contained
only the synthetic reviewed lock. The longest observed Git listing there
was 1.30 seconds against the unchanged 30-second limit. There is no
reproduced ordering defect and no evidence supporting a profiling change.
These observations do not establish why the earlier transient failure occurred.

**Separate failure.** The combined selection finished **271 passed, 1 failed**.
`test_outer_timeout_reaps_nested_editor_group_before_disposal`
(`code/tools/tests/test_smoke.py:197-234`) intentionally times out. The
observed chain was `TimeoutExpired` followed by `ProcessLookupError` and
`psutil.NoSuchProcess` at `ci.py:538`. During cleanup `job.terminate()` is
followed by a poll and fallback kill. The process was already gone when
the kill ran, masking the expected timeout. This test, `WindowsJob`,
`owned_process`, `copy_inputs` and `management_workspace` have the same
definitions as in `255fbb9c` (#235). The later cleanup failure is not an
explanation for the earlier copy failure.

**Initial disposition.** T026 remained open; the full Windows selection did not pass.
No T025 fix is justified by F1 alone. Track the confirmed Windows cleanup
race as a separate supervisor fix with a deterministic regression, preserving
the original exception, process ownership, bounded cleanup and privacy checks.
Do not infer a pass from the isolated result or from Ubuntu CI.

### Verification after the separate supervisor fix

The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7809915834)
tracked the cleanup race in [#271](https://github.com/PerfectThymeTech/allegro/issues/271).
[PR #272](https://github.com/PerfectThymeTech/allegro/pull/272) landed as
`4ad90a1b48e5c0033089176bd205b80fab3c650e`. The fallback kill now tolerates
an already-gone process while retaining the bounded wait, reader, privacy and
handle checks. It does not change workspace copy or lock validation.

On Windows, with `b5f5561b` and that exact main revision integrated in a
private checkout, the original selection ran once, with the standard
fixtures, no diagnostic observer and unchanged timeouts. CPython 3.14.10,
pytest 9.2.0 and psutil 7.2.2: **277 passed, zero failed or skipped**
in 161.28 seconds. This is a test result, not performance evidence.

| Selection | Passed |
| --- | ---: |
| `test_management_profile.py`, including `changes6` (`images`) | 228 |
| `test_smoke.py`, including nested timeout and five new fallback cases | 46 |
| Unprivileged native jobs, independent Windows validation, full native commands | 3 |

All 277 node IDs were distinct. The original images assertion verified the
same commands and untouched sentinel. The nested timeout and new tests
covered process disappearance, genuine access failure, incomplete output
and privacy enforcement. The isolated recorder contract also passed with
reviewed locks unchanged. The precise underlying cause of the first copy
failure is still unknown; it did not recur. Only the separate cleanup race
is attributed to #272. No check was relaxed and no profiling run was used.
