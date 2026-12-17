# Feature Specification: Profile management browser tests and pilot balanced Windows execution

**Feature Branch**: `copilot/ci-profile-management-browser-tests`

**Created**: 2026-12-16

**Issue**: #223

**Status**: Draft

**Input**: User description: "Issue #223: CI: profile management browser tests and pilot balanced Windows execution"

## Context

Windows was the last application job in all 38 sampled successful Foundation CI
runs on 2026-12-15 and 2026-12-16; 37 of them exceeded 30 minutes. The native
checks took 36:53 (median) on Windows and 15:28 on Ubuntu. In ten paired logs the
management test suite took 19:54 on Windows and 6:42 on Ubuntu. This identifies
the expensive suite, not its internal cause
([slow Windows example](https://github.com/PerfectThymeTech/allegro/actions/runs/49563443737)).
In that example the Windows job's test step (both applications) took 28:46 and
its documentation and Mermaid render step 8:28; on Ubuntu the same steps took
11:15 and 2:11. The render step is outside this feature's scope, but it counts
toward full Windows job time. Those observations predate the scheduling
change and are historical context, not a baseline for nightly runs.

Today every management browser module starts its own owned editor host: it
compiles a frontend for that host's origin, starts the host with its own TLS
certificate, fixture identities and state, waits for readiness, and removes
everything afterwards. A frontend compiled for one origin is never served by
another, and heavy work must not run alongside an editor host, because a build
or startup that exceeds its deadline fails the test (`docs/testing.md`).

## Clarifications

### Session 2026-12-16

- Q: Where should the CI workflow changes land? → A: Deliver reporting in this PR; if the optimized Windows native p95 remains above 35 minutes, use a separate dedicated PR for the extra lane. Coordinate with #236 and preserve required job names and coverage.
- Q: What determines whether the pilot lane is kept? → A: Use #232's criteria: at least three minutes' improvement in median time to `Project checks`, no worse `Project checks` p95, at most 10% more total runner cost per comparable green run, and no new flaky failures. Include queueing; otherwise revert. No new paid runner capacity.
- Q: How should the report and lane diagram be structured? → A: A header, module table ranked by elapsed time with phase breakdown, ten slowest tests, a matching machine-readable report, and a job flowchart into `Project checks`.
- Q: Where should reports be kept? → A: CI artifacts with default retention and run summaries; commit only non-sensitive module durations needed for balancing and the final benchmark summary.
- Q: How should benchmark runs be obtained? → A: Organic runs only: historical baseline and at least 10 comparable PR runs per variant and platform. Report naturally cold cases and sample sizes separately and honestly; no extra dispatches.
- Q: How should reporting workflow changes be delivered under the constitution's shared-asset rule? → A: Reuse the existing Foundation CI workflow and management test run. Keep profiling, report generation and optimization outside shared workflow files in this PR; make only necessary wiring changes, such as attaching reports, to the existing `ci.yml` in a dedicated PR coordinated with #236. No standalone browser workflow or extra benchmark runs. The conditional Windows lane remains a separate decision and PR.
- Q: How do partial or unknown cache restores affect comparisons? → A: Count verified partial cache hits only among identical restore patterns, with at least 10 runs per variant and platform for each pattern. Unknowns are ineligible for timing decisions; preserve every run for test parity.

### Session 2026-12-17

- Q: How should measurement continue without qualifying paired PR profiles? → A: [Maintainer decision on #238](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7789665545): use comparable Ubuntu observations and separately matched Windows nightlies. Never pool events, platforms, workloads or verified restore patterns. Retain all parity checks, report unknowns and gaps, and keep T013-T015 and adoption blocked. No test changes, gains claimed, new dispatch, benchmark run, sharding, Windows PR requirement or added capacity.

This supersedes the earlier assumption of two mandatory PR platforms.
Windows validation moves to nightly/manual through a separate scheduling PR.
Manual runs cannot supplement nightly samples. Earlier pilot criteria remain
constraints on a future decision, not permission to start a pilot.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See where management test time goes (Priority: P1)

A developer or maintainer opens the result of any CI run (or a local full run)
of the management suite and sees, per platform, how long each test module took
and how that time splits into per-test setup, call and teardown, and into the
host phases: production export, per-origin frontend compilation, server
readiness, browser startup and cleanup. Modules are ranked by elapsed time,
separately by cache restore pattern, including unknowns. The report contains
no caller data, fixture payloads, host URLs or credentials.

**Why this priority**: Every later optimization and any split must be chosen
from measured durations. Without this, a change cannot show that it saved time
or that it moved cost elsewhere.

**Independent Test**: Run the full management suite on one platform and confirm
the report lists every collected module with its phase durations, ranks them,
labels the restore pattern, and contains none of the excluded data, also when a
test fails, a host times out or teardown fails.

**Acceptance Scenarios**:

1. **Given** a CI run of the management suite, **When** it finishes (passed or
   failed), **Then** a timing report is available for that platform that ranks
   every collected module by elapsed time and splits it into the instrumented
   phases.
2. **Given** a cold run and a warm run on the same platform and commit, **When**
   both reports are compared, **Then** each report states its run kind and the
   module rankings can be compared side by side.
3. **Given** a host that fails to compile, to become ready, or to clean up,
   **When** the report is written, **Then** the failed phase is recorded with its
   duration and outcome, and the test outcome is unchanged by the instrumentation.
4. **Given** any report, **When** it is scanned for caller data, fixture
   payloads, host URLs (origins, ports), file system paths of temporary hosts,
   tokens, certificates or credentials, **Then** none is found.
5. **Given** six dependency-only hits, four frontend-only hits and one run
   with missing evidence, **When** the benchmark is prepared, **Then** neither
   pattern qualifies for a timing decision and all eleven runs undergo parity checks.

---

### User Story 2 - Faster management suite without weaker isolation (Priority: P1)

A developer pushes a change and gets management test results sooner because
repeated setup is done once where hosts are genuinely equivalent, while every
host keeps its own origin, identities, state, TLS and cleanup, the production
export is unchanged, and no frontend compiled for one origin is reused for
another.

**Why this priority**: The management suite is the measured bottleneck of the
slowest required job; shorter feedback on every pull request is the outcome the
issue asks for.

**Independent Test**: Benchmark the management suite before and after the
change on comparable runs of both platforms and confirm the suite-time
reduction, an unchanged collected test set and outcomes, and unchanged isolation
guarantees.

**Acceptance Scenarios**:

1. **Given** the baseline and optimized suites on comparable workloads, **When**
   suite time is compared, **Then** the optimized suite is at least 15% faster
   (target 15–25%) on comparable Windows nightlies, and not slower on
   comparable Ubuntu runs, evaluated separately.
2. **Given** two browser modules that need different origins, identities or
   state, **When** the suite runs, **Then** each gets its own host and its own
   per-origin frontend, and neither sees the other's sessions or state.
3. **Given** an editor host in use by a module, **When** the suite runs, **Then**
   no other heavy work (frontend compilation, another host's startup, the
   documentation render) runs against or alongside that host.
4. **Given** the optimized suite, **When** it runs, **Then** the browser
   assertion timeouts, real browser checks and WCAG checks are the same as
   before.

---

### User Story 3 - Inform a separate Windows lane pilot if still needed (Priority: P2)

If, after the optimization, the nightly Windows job's p95 still exceeds 35
minutes, the decision to pilot one extra Windows lane is made separately and any
pilot is delivered in a separate dedicated PR: the management test modules are
split into two partitions of whole modules, balanced by their measured durations.
Ubuntu stays a single lane. The pilot is compared with the existing single lane
on end-to-end time including queueing and runner cost; the unsplit path is
retained unless all keep criteria are met.

**Why this priority**: The split is conditional and costs runner minutes; it is
only worth doing when the cheaper optimization is not enough.

**Independent Test**: In the separate pilot, confirm that both partitions
together collect exactly the unsplit test set, that each partition is non-empty
and duplicate-free, that a failure or unexpected skip in either partition fails
the Windows validation run, and that the benchmark report compares the pilot
with the single lane.

**Acceptance Scenarios**:

1. **Given** the optimized suite and a Windows p95 at or below 35 minutes,
   **When** the decision is recorded, **Then** no extra lane is added.
2. **Given** a Windows p95 above 35 minutes, **When** the pilot runs, **Then**
   the management modules are assigned as whole modules to two Windows
   partitions balanced by measured duration, and Ubuntu runs the whole suite in
   one lane.
3. **Given** the pilot, **When** a test in either partition fails, errors in
   setup or teardown, times out during host startup, or is skipped, **Then**
   Windows validation fails without making Windows a required PR job.
4. **Given** the pilot, **When** a module is added, removed or renamed, **Then**
   the partitions still cover every collected test exactly once and no partition
   is empty; otherwise the run fails.

---

### User Story 4 - Evidence-based keep-or-revert decision (Priority: P2)

A maintainer reads a benchmark summary that reports, for each compared variant
(baseline, optimized single lane, and the pilot if later run), median and p95
job and event-specific end-to-end time, queue delay and runner-minutes for
comparable workloads, plus test parity between platforms, and decides whether
to keep the pilot.

**Why this priority**: The issue requires that the split be kept only when its
benefit outweighs contention, flakiness and cost; a person makes that call from
evidence.

**Independent Test**: Produce the summary from recorded CI runs and confirm it
contains each metric for each variant, the sample sizes, and the parity result.

**Acceptance Scenarios**:

1. **Given** recorded runs for each variant, **When** the summary is produced,
   **Then** it shows median and p95 job and end-to-end time by event,
   queue delay, runner-minutes and the number of runs behind each figure.
   Never present nightly completion as time to PR `Project checks`.
2. **Given** the summary, **When** the pilot misses any keep criterion,
   **Then** the unsplit path is retained.
3. **Given** the summary, **When** it reports the 20-minute Windows and
   10-minute Ubuntu native medians, **Then** they are shown as longer-term goals
   to evaluate, not as pass or fail gates.

### Edge Cases

- A PR head and a nightly build have similar dates but different tested
  revisions: do not pair them. Report missing parity evidence, not success.
- A manual Windows validation is available but the nightly cohort has nine
  qualifying runs: it remains at nine. Do not schedule another run.
- A module's measured duration is missing (new module): it is still assigned to
  exactly one partition, and the run reports the missing measurement.
- Measured durations change so much that one partition is far longer than the
  other: the balancing uses the latest measurements and the report shows the
  imbalance.
- A host fails during compilation, readiness or cleanup: the phase is still
  recorded, the failure is not retried, and the original error is preserved.
- A test is skipped unexpectedly on one platform only: parity fails and the run
  fails.
- The collected test IDs differ between platforms (for example a
  platform-specific parametrization): parity fails and names the differing IDs.
- The CI run is cancelled or hits its time limit: the partial report keeps what
  was measured and is marked incomplete.
- Two partitions would start their hosts on the same runner at the same time:
  not possible, because each partition runs on its own runner.
- Runner queues are congested: queue delay is reported separately from
  execution time so it does not hide or inflate execution changes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The management test run MUST record, for every collected test,
  the duration and outcome of its setup, call and teardown phases.
- **FR-002**: The management test run MUST record the duration and outcome of
  the production export, each per-origin frontend compilation, each host's
  server readiness, browser startup and each host's cleanup, attributed to the
  module that caused them.
- **FR-003**: The run MUST produce a per-platform timing report that ranks
  modules by elapsed time and identifies the cache restore pattern: cold, warm,
  mixed (dependency-only or frontend-only), or unknown. Rankings MUST be
  comparable side by side on the same platform. The run summary MUST show
  a header with platform, run kind, total suite time and outcome counts, a ranked
  module table with phase breakdown, and the ten slowest tests. A matching
  machine-readable report MUST be attached.
- **FR-004**: Timing reports MUST contain only test IDs, module names, phase
  names, durations, outcomes, platform, run kind and run identifiers. They MUST
  NOT contain caller data, fixture payloads, host URLs, origins or ports,
  temporary paths, tokens, certificates or credentials.
- **FR-005**: The timing report MUST be produced when tests fail, a host times
  out, teardown fails or the run is interrupted, and instrumentation MUST NOT
  change any test outcome or error.
- **FR-006**: Optimizations of repeated setup MUST apply only across hosts that
  are equivalent in origin, identities, state and TLS; every host MUST keep its
  own cleanup, and a frontend compiled for one origin MUST NOT be served for
  another.
- **FR-007**: The production export MUST remain the same as before the change,
  and fixture-only routes MUST stay out of it.
- **FR-008**: Heavy operations (frontend compilation, host startup, another
  suite or the documentation render) MUST NOT run concurrently on one editor
  host.
- **FR-009**: Tests MUST NOT be removed, skipped, weakened, marked expected to
  fail or retried; browser assertion timeouts, real browser checks and WCAG checks
  MUST stay as they are.
- **FR-010**: A benchmark MUST compare the management suite time of the baseline
  and the optimized suite on comparable workloads for both platforms, with a
  target reduction of 15–25% and a minimum of 15% on Windows. It MUST use
  organic full Ubuntu PR runs and separately matched scheduled Windows
  nightlies. Require at least 10 comparable runs per variant, platform, event,
  workload, runner image, validation tier and exact verified restore pattern
  used in a timing decision. Never pool cohorts, count unknowns, substitute
  manual runs or older Windows PR runs, or dispatch extra work. Naturally
  cold cases and their actual sample sizes MUST be reported separately; missing
  or insufficient evidence MUST NOT be presented as a completed benchmark.
- **FR-011**: If the nightly Windows job's p95 exceeds 35 minutes after the
  optimization, a separate decision may authorize a pilot of exactly one extra
  Windows lane in a dedicated PR, splitting management modules into two
  partitions of whole modules balanced by measured duration; Ubuntu MUST stay a
  single lane.
- **FR-012**: When partitioned, the union of the partitions' collected test IDs
  MUST equal the unpartitioned collection exactly, with no duplicates, no missing
  tests and no empty partition; any violation MUST fail the run.
- **FR-013**: Keep every run for parity regardless of cache evidence or sample
  size. Compare IDs, counts and outcomes within each workload and across
  variants. Match Windows (all partitions combined) with a full Ubuntu
  manifest for the same actual checkout revision, workload and variant,
  not by PR head, shared run number or time proximity. Differences MUST fail
  the offline comparison and name safe differing IDs. Missing or ambiguous
  evidence blocks a parity claim, never a PR waiting for Windows.
- **FR-014**: Every future partition MUST fail Windows validation when any test
  fails, errors in setup or teardown, times out, or is skipped. Today the
  management suite has no expected skips, so any skip is unexpected.
- **FR-015**: The blocking behavior MUST be demonstrated for startup failure,
  timeout, teardown failure and test failure cases in each partition.
- **FR-016**: The benchmark summary MUST report median and p95 job and
  end-to-end time including queueing (`Project checks` for Foundation CI,
  Windows validation completion for nightlies), queue delay and
  runner-minutes for each variant on comparable workloads, with the number of
  runs behind each figure. It MUST show the 20-minute Windows and 10-minute
  Ubuntu native medians as longer-term goals, not gates. Per-run reports MUST be
  CI artifacts with default retention and have run summaries; only non-sensitive
  module durations needed for balancing and the final benchmark summary are
  committed.
- **FR-017**: The separate pilot MUST be retained only if, compared with the
  unsplit lane on comparable green runs, median end-to-end time to `Project
  checks` improves by at least three minutes, its p95 is no worse, total runner
  cost per comparable green run increases by at most 10%, and there are no new
  flaky failures. Queueing MUST be included. Otherwise the unsplit single Windows
  lane MUST be restored. Nightly validation has no PR `Project checks`
  endpoint. Do not substitute a nightly duration or attribute an Ubuntu PR
  gain to Windows. Without comparable evidence for every criterion, retain
  unsplit; a different decision rule requires separate human approval.
- **FR-018**: The change MUST NOT add paid runner capacity.
- **FR-019**: Developers MUST be able to produce the same timing report locally
  with one documented command.
- **FR-020**: The testing documentation MUST describe the instrumentation, the
  report and its exclusions, the optimization's isolation rules, and (if
  piloted separately) the partitioning and parity checks. A Mermaid flowchart
  MUST show Ubuntu native and the other required jobs feeding `Project checks`
  separately from nightly/manual Windows validation. Label future partitions
  only if separately authorized.
- **FR-021**: Profiling, report generation and optimization MUST be delivered
  outside shared workflow files in this feature's PR. They MUST reuse the
  existing full management test invocation in Foundation CI and the separately
  scheduled Windows validation, without a standalone browser workflow or extra
  runs. Scheduling and necessary shared workflow wiring belong in dedicated
  PRs coordinated with #236. Preserve coverage without making Windows a PR
  requirement. A Windows split remains a separate decision and PR.

### Key Entities

- **Phase timing**: one measured phase (setup, call, teardown, export,
  compilation, readiness, browser startup, cleanup) with module, test ID where
  applicable, duration, outcome, platform and run kind.
- **Module ranking**: the modules of one run ordered by total elapsed time, with
  their phase breakdown.
- **Partition plan**: the assignment of whole modules to partitions, with the
  measured durations used and the expected partition totals.
- **Collection manifest**: the collected test IDs, counts and outcomes of one
  run or partition, used for coverage and platform parity checks.
- **Benchmark summary**: per variant, the median and p95 job time, queue delay,
  event-specific end-to-end time, runner-minutes and sample size, plus parity,
  exclusions and missing evidence for each cohort.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of collected management modules appear in every timing
  report, with all instrumented phases, on both platforms for every run kind.
- **SC-002**: 0 occurrences of caller data, fixture payloads, host URLs, ports,
  temporary paths, tokens, certificates or credentials in any timing report or
  benchmark summary.
- **SC-003**: The management suite is at least 15% faster on Windows (target
  15–25%) and not slower on Ubuntu, measured as medians within qualifying
  restore patterns under FR-010.
- **SC-004**: Collected test IDs, counts and outcomes match between the baseline
  and optimized suites and between Windows and Ubuntu in 100% of runs,
  including those ineligible for timing decisions.
- **SC-005**: When partitioned, 100% of collected tests run exactly once across
  partitions, no partition is empty, and every injected failure kind (startup,
  timeout, teardown, test failure, skip) in each partition fails Windows validation.
- **SC-006**: The benchmark summary states median and p95 job and end-to-end
  time, queue delay and runner-minutes for every compared variant and event,
  with sample sizes and explicit missing or non-applicable measures.
- **SC-007**: No test is retried, skipped or removed, and no assertion timeout is
  changed.

## Assumptions

- Timing comparisons across versions require unchanged test inventory, workload
  and runner conditions apart from the measured setup change. Cross-platform
  parity within a version requires the same actual checkout revision. A matching
  Ubuntu main run can supply parity but cannot augment an Ubuntu PR cohort.
- A verified miss for both dependency and frontend caches is cold; two hits
  are warm. A verified hit and miss are mixed, distinguished by which cache
  was restored. If either result is unverified the pattern is unknown.
  Report naturally cold cases separately, including when none are available.
- Queue delay is the time between a job's creation and its start; runner-minutes
  are the billed job minutes for the variant, with Windows minutes counted at
  their billing multiplier.
- Timing reports are attached to the CI run (and written locally to the ignored
  test-results directory), summarized on the run page, and kept for the default
  retention of CI artifacts.
- The existing hosted runners (`windows-2022`, `ubuntu-24.04`) are used; no
  larger or self-hosted runners.
- Optimizations concern test setup only; product code and the production
  export are not changed.
- Human usability evidence and screen reader checks that the testing
  documentation requires are out of scope and stay as they are.
