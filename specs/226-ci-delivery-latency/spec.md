# Feature Specification: CI delivery latency measurement and tiered draft validation

**Feature Branch**: `copilot/ci-measure-delivery-latency`

**Created**: 2026-12-16

**Issue**: #226

**Status**: Draft

**Input**: User description: "Issue #226: CI: measure delivery latency and tier draft validation without weakening merge checks"

## Context

Foundation CI runs application checks on every pull request revision,
merge-queue commit and push to `main`. `Project checks` aggregates the
mandatory candidate jobs, not the other top-level checks. Before this change, a newer
run on the same reference cancels the run in progress, even on `main`.

The issue's sample of 15–16 December 2026 (through 00:51 CET) holds 416
workflow runs: 344 cancelled, 38 successful, 26 failed and 8 unfinished.
Cancelled runs consumed about 54% of the observed runner time of finished
runs, although not all of it is recoverable. Across the 38 successes, the
median time from run creation to the `Project checks` result was 39 min 35 s.
Nobody can tell today how much of that time is spent waiting for a runner,
preparing environments, running tests, or recovering from failures, so adding
runner capacity or cutting work would be guesswork.

This feature first makes the delivery timeline measurable, then defines which
parts of the suite a change can affect and pilots targeted draft feedback in
shadow mode, while every merge candidate keeps receiving the complete
mandatory suite.

**Delivery boundary.** These stories describe the complete #226 outcome.
The revised proposal for #236 delivers disabled tools, offline tests and
documentation first. Exercise the reader, observations, policy and shadow
comparisons only in isolated offline verification. No live reads or
observation of normal commands, even on local opt-in. Existing CI remains
authoritative. Dedicated integrations must prove their own
live behavior after the tools land. Track completion across increments
under [#232](https://github.com/PerfectThymeTech/allegro/issues/232);
merging #236 neither completes the rollout nor authorizes activation.
CI maintainers must complete both [real-run proofs](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214)
before first activation. Offline replay cannot satisfy either proof.

## Scope record

```sdd-scope
{"repair": false,
 "expected": "Maintainers can replay saved CI history offline and see queue, phase, failure, cancellation and last-required-result timings, the predicted draft selection and the cancellation decision, while every existing check runs unchanged.",
 "source": null,
 "impact": {
  "internalOnly": {"value": "no", "fact": "Adds a maintainer-facing report, a command-line reader and a documented observation format."},
  "intentChanged": {"value": "yes", "fact": "Adds new delivery measurement, impact mapping and cancellation policy; it restores no approved behavior."},
  "interaction": {"value": "yes", "fact": "A maintainer decided the report's reading order and the documentation timeline in clarify round 1."},
  "interface": {"value": "yes", "fact": "Defines the delivery-v1 notice, the report JSON and the reader's command-line options in contracts/delivery.md."},
  "data": {"value": "yes", "fact": "Defines versioned timing, selection and sanitized slice records with keys, deduplication and expiry in data-model.md."},
  "access": {"value": "no", "fact": "Changes no workflow, token or permission; the tools have no live adapter and stop without an offline source."},
  "security": {"value": "yes", "fact": "Validates untrusted provider metadata, notices and archives and decides which runs could be cancelled."},
  "privacy": {"value": "no", "fact": "Keeps only numeric identifiers, counts, times and fixed codes; never logs, test names or caller data."},
  "breaking": {"value": "no", "fact": "Only adds isolated modules, tests and documentation; existing commands, checks and formats keep working."},
  "destructive": {"value": "no", "fact": "Deletes no stored data; the offline cancellation decision sends no request."},
  "irreversible": {"value": "no", "fact": "Removing the modules and their tests undoes the change; there is no migration or remote state."}}}
```

## Clarifications

### Session 2026-12-16

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7778232173)

- Q: Does this feature enforce draft selection? → A: No. Drafts run the full suite; #241 tracks enforcement after the shadow pilot.
- Q: Can a ready-for-review event reuse a pass for the same head? → A: No. Every transition starts a fresh full suite, even without a new commit.
- Q: Which runs should CI cancel? → A: Only superseded work on the same pull request. Preserve every `main` and merge-group run.
- Q: How do maintainers get the report? → A: On demand for a chosen period and automatically each week, plus a short summary when the run's producer executes.
- Q: What should readers see first? → A: Queue versus execution by event class, then phases by job and the shadow comparison. Show the measured intervals on a timeline in the testing documentation.

[Analysis pass 1 answers](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7780326441)

- Q: What does `Project checks` aggregate? → A: All mandatory candidate jobs and legs. The five application legs were the original baseline, not a cap. Once integrated, [#235's candidate-history job](https://github.com/PerfectThymeTech/allegro/pull/235) is also required, including on drafts ([Q1 addendum](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7780424374)). The four top-level checks block independently; report the last applicable result by event.
- Q: Does a ready transition supersede an active same-head draft? → A: Yes. Start fresh full validation and protect the newest ready run from delayed older events.
- Q: What must be verified before merge? → A: Fixture parity, available organic history, overhead and full-suite evidence. #232 verifies live scheduling, cohorts and rollout comparisons before #241. **Timing revised by Q11 below for organic history and diagnosis only.**
- Q: How should weekly collection stay within quota? → A: Collect bounded slices of short-lived validated, sanitized records, deduplicate, reconcile late retries and recover gaps without more Foundation permissions or test runs.
- Q: What if a producer never runs? → A: Keep the run, available clocks and outcome. Mark missing observations unavailable and exclude unknown comparisons.

[Analysis pass 3 answer](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7786846334)

- Q: Who may cancel earlier PR work? → A: Only a separate trusted controller, after rechecking that the target is an older Foundation CI run on the same PR. Leave ambiguous runs alone. Fresh full ready validation never depends on cancellation.

### Session 2026-12-17

- Q: Reconcile the design now or after the Windows change lands? → A: [Reconcile now](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7791638437). Preserve historical requirements by landed workflow digest. [#253](https://github.com/PerfectThymeTech/allegro/pull/253) separates Windows validation; #235 independently adds mandatory candidate history. Keep [#238](https://github.com/PerfectThymeTech/allegro/pull/238) profiling separate, all four checks independent and draft selection shadow-only. Independent review and renewed approval precede conflicting implementation.
- Q: Which change delivers the tools first? → A: [Pass 5 Q2: A](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7799807813). #236 proves safe defaults, regression, overhead and the full existing suite. Separate workflow PRs prove notice delivery, receipts and shadow results. Link their issues, owners and acceptance criteria before approval. #253 has landed; #238's new approval is producer recognition only.
- Q: What scope does the disabled increment cover? → A: [Round 4 Q5: A](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7810292458). Offline only at `66a9afdf`, removing live reads and automatic producer hooks first. Approval of the design, tasks and four review deferrals is conditional on unchanged revalidation with no new findings. No operational authority.

### Session 2026-12-18

- Q: When must real-history comparison and timed diagnosis be complete? → A: Q11, @marvinbuss: narrow #236 to offline tooling and require both proofs under [#232](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214) before activation. Both remain outstanding. No other acceptance deadline changes.

## User Scenarios & Testing *(mandatory)*

Acceptance scenarios: User Stories 1 to 4 below give Given/When/Then scenarios for reports, merge candidates, the impact map and shadow comparison. US1 scenarios 5 to 8 and US2 scenarios 6 to 10 cover recovery, isolation and rollback, ambiguous cancellation evidence and changed inventories.

Visual decision: In [clarify round 1, Q5](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7778232173), @marvinbuss chose a table per event class comparing queue and execution time first, then phases by job, then the shadow comparison. The testing documentation adds a timeline of the measured intervals.

### User Story 1 - See where CI time goes (Priority: P1)

A maintainer opens the delivery report for a period and sees, separately for
pull request, merge-queue and `main` runs, how long jobs waited for a runner,
how long each expensive phase took, how many runs were cancelled or failed or
retried, and how long it took until the last required result arrived. The
report shows median and 95th-percentile durations alongside runner minutes.

**Why this priority**: The issue asks to distinguish queueing from execution
before adding capacity. Every later decision (selection, capacity, batching)
depends on this baseline, and it stays useful even if draft selection is
deferred.

**Independent Test**: Before merge, compare reports with known fixture
totals and verify the 30-run threshold, field visibility and exclusions.
Before activation, reconcile real runs independently and time a maintainer
using the report. Never present fixtures as a live baseline.

**Acceptance Scenarios**:

1. **Given** a completed Foundation CI run, **When** its jobs finish, **Then**
   a sanitized timing record exists for the run with, per job, its creation,
   start and completion times, each expensive phase's duration, the event,
   the tested commit, the attempt number, the conclusion, test counts and
   cache status.
2. **Given** at least 30 comparable completed runs, **When** a maintainer
   requests the report, **Then** it shows median and 95th-percentile queue
   time, execution time, phase durations and time to the last required
   result, plus runner minutes, separately for pull request, merge-queue and
   `main` runs, and counts cancelled, failed and retried runs and their
   runner minutes separately.
3. **Given** a cancelled run, **When** the report is produced, **Then** the
   run's consumed runner minutes count as cancelled time and it is excluded
   from the time-to-required-result figures instead of being dropped
   silently.
4. **Given** the instrumentation is active, **When** any job runs, **Then**
   recording its timings adds less than 10 seconds to that job.
5. **Given** overlapping slices, a missing interval and a late retry under
   a simulated quota, **When** collection recovers, **Then** the weekly
   report matches the on-demand report for the same period and cutoff.
6. **Given** a run interrupted before its producer starts, **When** the
   report is read, **Then** it retains the outcome and available clocks,
   identifies unavailable detail and omits unknown comparisons.
7. **Given** runs spanning either policy change, **When** comparing them,
   **Then** retain each original inventory and separate event, platform and
   workflow cohorts. Unknown revisions cannot establish a baseline. Neither
   nightly nor manual Windows observations add to routine demand or latency.
8. **Given** a clean install, upgrade or rollback with absent, invalid or
   previously valid settings, **When** existing checks succeed, fail or
   are interrupted, **Then** the commands, test selection, counts, cleanup
   and exits are unchanged. No delivery files, network calls, notices,
   cancellations or other live effects result in any environment.

---

### User Story 2 - Merge candidates always get the full suite (Priority: P1)

A reviewer looking at a pull request that is ready for review, a merge-queue
commit or a `main` commit can trust that the complete mandatory suite ran on
exactly that commit and passed. A draft's results never stand in for that
evidence.

**Why this priority**: The issue's central constraint is not to weaken merge
checks. It must hold before any draft tiering can be piloted.

**Independent Test**: Mark a draft pull request ready for review without
pushing, and check that a complete suite runs for that head. Simulate a
missing, skipped, cancelled or older-commit mandatory job and check that the
aggregated required check fails.

**Acceptance Scenarios**:

1. **Given** a draft whose full suite passed, **When** it is marked ready
   for review without a new commit, **Then** a distinct full run starts
   for that head and the earlier pass cannot satisfy it.
2. **Given** a ready-for-review pull request, **When** a new revision is
   pushed, **Then** the complete mandatory suite runs for the new head.
3. **Given** pending or running checks for `main` or a merge group, **When**
   more pushes or merge groups arrive, **Then** each retains its own full
   run without cancelling or replacing earlier work.
4. **Given** a mandatory candidate job or leg is missing, skipped,
   cancelled or reports a result for a different commit, **When** `Project
   checks` aggregates, **Then** it fails with a message that names the job
   and the reason.
5. **Given** this feature is merged, **When** the required checks are
   listed, **Then** `Project checks`, `Harness checks`, `SDD gates`,
   `Dependency review` and the independently required scans still exist and
   still cover all existing events, with no blanket trigger or path skips and no
   fixed delay before CI starts.
6. **Given** an active pull request run, **When** a newer revision on that
   PR is confirmed immediately before cancellation, **Then** only the
   proven older run is targeted.
7. **Given** a draft run still in progress, **When** the same head becomes
   ready, **Then** a fresh full suite starts even if both runs overlap.
   A delayed older event cannot cancel, displace or satisfy the ready run.
8. **Given** a draft using the integrated #235 workflow, **When** all other
   applicable legs pass but candidate history fails or lacks a receipt,
   **Then** `Project checks` fails and names the history job and reason.
   The report shows the gap or failure even for a docs-only selection.
9. **Given** a delayed or repeated event, **When** run identity or ordering
   is uncertain or changes on recheck, **Then** no cancellation is requested
   and the newest ready run remains protected.
10. **Given** a candidate after #253, **When** Ubuntu native, images,
    Terraform, journey and, if integrated, candidate history all succeed
    with matching receipts, **Then** `Project checks` needs no Windows result.
    A green Windows run on the same commit cannot replace any missing receipt.

---

### User Story 3 - Know what a change can affect (Priority: P2)

A maintainer can look up, for any changed file, which parts of the suite it
can affect: the quick tier (`ci.py quick`), the browser fixtures, the
application contracts, the in-process journey, Terraform, the images, and the
documentation checks. Anything not clearly mapped selects the full suite.

**Why this priority**: The impact map is the prerequisite for any targeted
feedback, and it is reviewable on its own.

**Independent Test**: Feed representative change sets (backend-only,
management-only, Terraform-only, documentation-only, dependency lock,
workflow, shared tooling, unknown path, mixed) to the selection and compare
the selected parts with the expected ones.

**Acceptance Scenarios**:

1. **Given** a change set limited to one mapped area, **When** the selection
   runs, **Then** it selects that area's parts and records why.
2. **Given** a change set that touches an unknown path, a shared or
   cross-cutting input, a dependency manifest or lock, a workflow or other
   CI control-plane file, or more than one area in a way the map doesn't
   cover, **When** the selection runs, **Then** it selects the full suite and
   records which input forced it.

---

### User Story 4 - Pilot targeted draft feedback in shadow mode (Priority: P3)

For draft pull requests, the selection is computed and recorded next to the
full results, without changing what runs or what passes. Over the pilot,
maintainers compare the selection with the full results to see how much time
it would save and whether it would have missed any failure.

**Why this priority**: Enforcement is only safe once the comparison shows no
missed failures; the pilot produces that evidence.

**Independent Test**: For drafts reaching the producer, verify the recorded
selection and compare it with full results. Check that omitted failures
are listed and incomplete comparisons are excluded, not counted as matches.

**Acceptance Scenarios**:

1. **Given** a draft pull request revision, **When** its selection producer runs,
   **Then** the selection is recorded and the full suite runs and decides
   the result exactly as before.
2. **Given** shadow-mode records for a period, **When** the report is
   produced, **Then** it shows, per run, the selected parts, the estimated
   runner minutes and time to first failure under the selection, and any
   failure the selection would have missed.

### Edge Cases

- A job is re-run (a new attempt): each attempt is recorded, the report
  counts retries, and only the latest attempt decides the run's result.
- A run is cancelled before any job starts: keep the run even with no job
  records. Distinguish not-started from interrupted work. Count observed
  minutes of cancelled runs, never an invented duration or test count.
- A job fails before its phases emit timings (for example during checkout):
  the record still carries the job's creation, start and completion times
  and the phases it reached.
- The timing record cannot be written or uploaded: the job's own result is
  unaffected and the report marks the run as incomplete telemetry.
- A pull request is converted back to draft and later marked ready again
  with the same head: the ready event runs the complete suite again.
- A merge group is rebuilt: CI preserves both runs and reports their actual
  outcomes. A replacement group alone does not imply cancellation.
- A change touches both a mapped area and an unmapped path: the selection is
  the full suite.
- Runs from before the instrumentation existed: the report can still compute
  job-level queue, execution and conclusion figures from the run history, and
  marks phase, test-count and cache figures as unavailable for them.

## Requirements *(mandatory)*

### Functional Requirements

#### Delivery telemetry

- **FR-001**: History MUST include every Foundation CI run, including
  interrupted and never-started runs, with its outcome and available clocks.
  For each job attempt the report MUST record the
  run and job identity, attempt number, event class (pull request draft,
  pull request ready, merge queue, `main`, manual), tested commit, job
  creation, start and completion times, conclusion (success, failure,
  cancelled, skipped), and the duration of each expensive phase. Mark
  unavailable fields explicitly, including missing producer observations.
- **FR-002**: The expensive phases MUST at least cover environment
  preparation, source and tooling checks, frontend and browser preparation,
  application tests, the in-process journey, image build and smoke, image and
  dependency audits, Terraform checks and documentation checks.
- **FR-003**: When the producer runs, timing records MUST include the number
  of tests that passed, failed and were skipped for each test phase, and
  whether the dependency cache was restored (hit, partial or miss) for
  each job that uses it.
- **FR-004**: Timing records MUST be sanitized: they contain only
  identifiers, commit hashes, event classes, job and phase names, times,
  durations, counts, conclusions and cache status, and never log text,
  secrets, tokens, environment values or file contents.
- **FR-005**: Recording timings MUST add less than 10 seconds of wall-clock
  time to any job, and a failure to record MUST NOT change the job's result.
- **FR-006**: The delivery report MUST compute, separately for pull request,
  merge-queue and `main` runs, the median and 95th percentile of queue time
  (job creation to start), execution time (start to completion), each phase
  duration, and time from run creation to the last applicable required
  result for that event, separately from `Project checks` latency; and the
  runner minutes of successful, failed and cancelled runs and the number of
  retried jobs.
- **FR-007**: The report MUST state the number of runs each figure is based
  on and flag any figure based on fewer than 30 comparable runs as not yet a
  baseline. Classify by actual landed workflow digest and event, preserving
  earlier inventories. Unrecognized revisions MUST remain visible but outside
  baselines and coverage claims. Report separate Windows validation by event
  (nightly or manual), never as routine candidate time or cost.
- **FR-008**: Maintainers MUST be able to run a command for a chosen period.
  A scheduled workflow MUST publish the report weekly. It MUST collect
  bounded slices within the available quota, validate and retain only
  short-lived sanitized records, deduplicate
  overlaps, incorporate late retries and recover gaps. Unrecovered gaps
  MUST be visible. Reporting MUST NOT expand Foundation CI permissions or
  start extra tests. Each producer that runs MUST emit a short, sanitized
  timing summary.
  Both reports MUST lead with one table per event class (pull request,
  merge queue, `main`) comparing median and p95 queue time, execution time
  and time to the last required result, alongside runner minutes and the
  cancelled share. Phase tables by job MUST follow, then the shadow
  comparison. Testing documentation MUST show a Mermaid timeline from run
  creation through queueing and execution phases to `Project checks`.

#### Full-suite policy for merge candidates

- **FR-009**: Foundation CI MUST run the complete mandatory suite for every
  ready-for-review pull request head, every new revision of a
  ready-for-review pull request, every merge-queue commit and every push to
  `main`. Only a newer revision or ready transition for the same PR
  supersedes earlier validation, including a draft on the same SHA.
  The trusted controller alone MUST request cancellation of proven older
  Foundation CI runs. It MUST recheck both run identities, the same PR
  and revision or ready-event order immediately before acting. If proof
  is missing, ambiguous or stale, leave both runs alone. Never displace
  the newest ready run, other PRs, `main`, merge groups or manual runs.
  Foundation CI and reporting MUST NOT gain cancellation authority.
- **FR-010**: Every `ready_for_review` event MUST trigger a fresh complete
  mandatory suite for the current head, even if the commit is unchanged.
  A previous run for that commit MUST NOT substitute for the new run.
- **FR-011**: `Project checks` MUST require success from every mandatory
  candidate job and leg for the workflow revision and event, including on
  drafts. Always require native Ubuntu, images, Terraform and the in-process
  journey. Native Windows is additionally required only on pre-#253 revisions.
  From #235 independently require its single candidate-history job, including
  on drafts. Each required job MUST supply distinct proof of full
  completion for this candidate, event, run and attempt. `Project checks`
  MUST fail and name the job and reason for missing,
  skipped, cancelled, failed or stale work. It MUST NOT aggregate the
  other independent top-level checks.
- **FR-012**: No draft-only, partial or shadow result, separate nightly or
  manual Windows run, browser profile or all-ref report MAY satisfy a
  candidate receipt or any required check, even on an identical commit.
- **FR-013**: `Project checks`, `Harness checks`, `SDD gates`,
  `Dependency review` and every independently required scan MUST keep their
  names, existing triggers and pass conditions; the feature MUST NOT add blanket
  trigger or path filters or a fixed delay before CI starts, and MUST NOT
  raise timeouts or remove tests.

#### Impact map and shadow selection

- **FR-014**: The repository MUST define an Allegro impact map that assigns
  changed paths to the suite parts they can affect: the quick tier, the
  browser fixtures, the application contracts, the in-process journey,
  Terraform, the images and the documentation checks.
- **FR-015**: Unknown paths, shared or cross-cutting inputs, dependency
  manifests and locks, workflow and other CI control-plane files, and mixed
  change sets the map does not cover MUST select the full suite, and the
  selection MUST record which input forced it.
- **FR-016**: Whenever the draft producer runs, it MUST record the
  selection in shadow mode only. The full suite MUST run and alone decide
  the result. This feature MUST NOT include an enforcement switch.
- **FR-017**: The report MUST compare each shadow selection with the full
  results: selected parts, estimated runner minutes and time to first
  failure under the selection, and every failure outside the selected parts
  (a missed failure). Omit unknown comparisons from estimates and parity
  counts, retaining the run and the reason for exclusion. Where applicable,
  candidate history MUST remain mandatory in both actual and projected
  coverage. Its cost is never a potential saving. Compare against the full
  inventory for that revision only. Exclude separate Windows validation
  from both sides, never as saved work or a missed candidate failure.

#### Targets and rollback

- **FR-018**: The report MUST show the cancelled share of runner time and the
  median time to the last required result per event class, so that the
  targets in SC-004 and SC-005 can be tracked before and after the upstream
  checkpoint batching lands.
- **FR-019**: Maintenance documentation MUST state that any future
  enforcement of draft selection is rolled back to full execution when a
  required signal is lost or a missed failure is found.
- **FR-020**: The tools increment MUST work independently and stay off by
  default and in every environment. Neither settings nor direct invocation
  may activate it. Absence, invalid values, inherited settings, upgrade and
  rollback MUST preserve existing behavior. Outside isolated offline tests
  there MUST be no new collection, disclosure, access, provisioning, writes,
  runner demand or API usage. Activation requires separate approval.

### Key Entities

- **Timing record**: One per job attempt. Run and job identity, attempt,
  event class, tested commit, creation, start and completion times,
  conclusion, phase durations, test counts and cache status.
- **Phase**: A named expensive step inside a job, with start, end and
  outcome.
- **Impact map**: Rules that assign changed paths to suite parts, with the
  full-suite fallbacks.
- **Selection**: For one revision, the suite parts the impact map selects
  and the reason for each, or the input that forced the full suite.
- **Delivery report**: Aggregates of timing records and selections for a
  period, per event class.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Within 2 minutes a maintainer can locate any completed run's
  outcome, available queue and phase timings, and which jobs never started
  or lost observations through interruption. Verify the fields offline in
  #236. Before first activation, record a timed diagnosis on a recent
  completed real run under #232 (at most 120 seconds from opening the report).
- **SC-002**: Before #236 merges, demonstrate weekly/on-demand fixture parity
  under simulated quota, configuration comparisons, inactivity, upgrade and
  rollback regressions, real isolated overhead (SC-003) and full existing
  candidate-suite evidence. Before first activation, CI maintainers must
  record under #232 both SC-001's timed result and a comparison of real
  sanitized history against independent provider evidence for the same UTC
  window and cutoff. Separate post-#253 scheduled and manual Windows runs
  from Foundation. Missing or failed proof blocks activation.
  Before each integration merges, require
  its applicable producer notice round-trip, candidate receipts and fresh
  validation (SC-006), or observed shadow results (SC-007), plus regression
  and overhead checks. Simulations never count as live evidence.
  After the integrations land, #232 verifies weekly execution,
  FR-006 baselines of at least 30 comparable real runs per event class and
  before/after rollout comparisons before any enforcement decision in #241.
- **SC-003**: Recording timings adds less than 10 seconds to every job.
- **SC-004**: After the upstream checkpoint batching, cancelled runs account
  for less than 15% of runner time (initial target, tracked, not a merge
  condition).
- **SC-005**: After the upstream checkpoint batching, the median time to the
  last required result is below 30 minutes (initial target, tracked, not a
  merge condition).
- **SC-006**: In 100% of ready-for-review heads, new ready revisions,
  merge-queue commits and `main` pushes, the complete mandatory suite ran on
  the tested commit before its required checks passed.
- **SC-007**: Across the shadow pilot, the report shows the selection's
  coverage and time to first failure next to the full results, and lists
  every missed failure. No draft skips work based on the selection.

## Assumptions

- The harness-owned checks (`Harness checks`, `Dependency review`,
  `SDD gates`) and shared SDD defaults stay unchanged. Foundation already
  triggers on ready transitions; no workflow changes belong to #236.
  Review and merge authority do not change.
- Queue, start and completion times of jobs come from the run history that
  GitHub already keeps; in-job instrumentation adds only phase durations,
  test counts and cache status.
- The upstream checkpoint batching and validation work is out of scope; this
  feature measures demand before and after it lands and only coordinates.
- Comparable runs share the same workflow and landed definition, event
  class, platform, suite variant and cache conditions. Manual dispatches
  cannot fill a cohort. #238 owns profile parity and benchmark decisions;
  neither profile availability nor parity controls delivery measurements.
