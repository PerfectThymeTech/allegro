---
feature: 269-browser-test-profiling
gate: converge
round: 1
status: answered
---

# Answered: convergence pass 1 verification hold

### Q1: Separate Windows cleanup failure

**Question:** Should the Windows process-cleanup race be tracked separately while this draft stays paused?

**Answer:** [@marvinbuss directed separate tracking in #271](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7809915834)
and a hold pending that fix and subsequent Windows verification. The
[supervisor fix](https://github.com/PerfectThymeTech/allegro/pull/272)
landed on main at `4ad90a1b48e5c0033089176bd205b80fab3c650e`.
Resume only T026's unchanged offline selection. No SC-007 waiver, retry,
profiling change, parent work or activation is authorized.

**Recommended:** Track a separate supervisor fix. The images case passed in both selections. The original workspace
failure was not reproduced, and a different cleanup failure prevented
the combined selection from passing. No implementation change is authorized.

See the [T026 evidence](research.md#t026-windows-verification-of-f1-2026-12-17).

## Answered: scope after T025

### Q1: Windows verification

**Question:** Authorize T026 for offline diagnosis and verification only, or leave the draft paused?

**Answer:** [@marvinbuss selected A](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7808783615)
at `487e1e6a` for offline diagnosis and verification only. This does not
authorize fixes, retries, weakened checks, profiling or parent work.

**Recommended:** Authorize diagnosis only. Determine why the Windows
unrelated-job case failed during workspace preparation before treating
SC-007 as verified. Do not change implementation, add retries or lower checks.

The original T025 approval is answered below. At `d3475566`, the combined
selection had 271 passes and one `frontend_workspace_invalid` failure in
`test_unrelated_validation_never_touches_evidence[changes6]`. The isolated
case passed, but the original cause remains unknown. This is not a request
to approve T025 again, run profiling, activate anything or start parent work.

| Option | Decision |
| --- | --- |
| A | Authorize offline diagnosis and verification of F1 only. |
| B | Keep the draft paused. |

## Answered: approval after analysis pass 5

### Q1: Offline tools only

**Question:** Do you approve the child spec, plan and T025 only, with implementation held until #235 has landed and its workspace behavior has been checked?

**Answer:** [@marvinbuss approved T025 only](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7805909026)
at `8d9bc8f1f847c24355ca8c12811a73331644d36b`, conditional on the landed
workspace review. [#235](https://github.com/PerfectThymeTech/allegro/pull/235)
landed as `255fbb9c`. The disposable workspace can contain the recorder
and return only validated local v1 data. No parent work, qualification,
activation or merge is authorized.

| Option | Decision |
| --- | --- |
| A | Approve T025 only after the #235 prerequisite. Reopen the design if reconciliation changes it materially. |
| B | Request changes or keep the draft paused. |

T025 would make profiling explicit-local-only, keep T024 recognition, restore
ordinary output defaults and prove those properties with offline regressions.
Approval does not release parent tasks, reporting, qualification, activation
or merge. Before landing, remove any separate Development link that still
closes #223. The only closing association should be the tools child.

Pass 5 resolved A2. No outstanding design findings, accepted risks or
unchecked checklist items. The coverage below is unchanged: 23 active
requirements and criteria, 18 inherited task ticks and one proposed push.

## Answered: analysis pass 4, independent increment tracking

### Q1: Issue ownership for the offline increment

**Question:** Which dedicated child issue of #223 should own the offline tools on #238 while #223 stays open? (A2, HIGH)

**Answer:** The maintainer selected A via the project on 2026-12-17.
The sole [tools child](https://github.com/PerfectThymeTech/allegro/issues/269)
owns this draft and ledger. The native parent relationship is independent
of the PR's Development links. Keep #223 open and check for any manual
closing association before merge. No implementation approval was given.

**Recommended:** Authorize a single SDD child issue for the tools, or supply
its number. Keep this draft and branch. After explicit authorization, bind
the increment to that child's own feature directory and ledger, close only
the child from the PR and retain a non-closing reference to #223. Preserve
the parent design and task history; verify the transfer before proceeding.

Why it matters: [Constitution XIII](../../.specify/memory/constitution.md#xiii-one-issue-one-feature-one-branch-one-pull-request)
requires separately tracked increments. At preparation time #223 had no
child issue. `tooling/ci/status_block.py:295-305,412-414` requires a closing
reference to the ledger issue for automatic SDD refresh. Using `Refs #223`
keeps the parent open but cannot provide that association. Do not reinstate
a closing reference to the parent or change shared automation here.

| Option | Resolution |
| --- | --- |
| A | Authorize creating and linking one tools-only child and preparing the ownership transfer on #238. |
| B | Supply an existing eligible child issue number for that transfer. |
| C | Keep the draft on hold without changing ownership. |

This is not an implementation, qualification, activation or merge decision.
Recheck analysis after resolving ownership. T025 still requires renewed
approval and #235 must land first.

## Pass 4 coverage

One tracking finding, no accepted risks. The single proposed push T025
includes its regression tests, command guards, output isolation and guide.
The 18 retained tasks keep their original IDs and checkmarks. All 19 named
profile fields remain mapped to T003; the schema is unchanged.

| Increment scope | Coverage |
| --- | --- |
| FR-001 to FR-005, FR-019; SC-001/002 | T001-T010, T024, T025: explicit local reports, safe failures and dormant CI identities |
| FR-006 to FR-009; SC-007 | T011-T012, T025: unchanged default commands, coverage, output and isolation |
| FR-010, FR-013, FR-016 to FR-018; SC-003/004/006 | T016-T020: deterministic offline comparison only |
| FR-020/021 | T010, T018, T024, T025: local guide and activation boundary |

All 17 active requirements and six criteria are covered. The six open
parent tasks, including live enforcement and reporting, remain in the
[parent register](plan.md#parent-register). No qualification result is implied.

## Answered: scope after T024

### Q1: Evidence and scope after producer recognition

**Question:** Should #238 remain paused, or is there a new explicit decision supported by qualifying evidence for the remaining work?

**Answer:** On 2026-12-17 the maintainer chose "Prepare both narrower scopes
now; defer qualification and activation" in the coordinating project. For
#238 prepare only the standalone offline tooling design, after #235, without
waiting for #236. Preserve #253, T024 recognition and browser coverage. This
does not grant implementation approval or release the parent evidence hold.

For the parent only, the next dependency is dedicated reporting wiring coordinated with #236,
then qualifying organic full Ubuntu PR and separately matched scheduled
Windows evidence under the [comparison contract](contracts/profile.md).
Do not dispatch runs to fill gaps. T013 requires qualifying baselines and
explicit human direction; a continuation alone is not approval.

## Answered: scope after T020

### Q1: Scope after offline tooling

**Question:** Should #238 remain paused, or is there a new, explicitly scoped decision for further work after T020?

**Answer:** [@marvinbuss approved conflict resolution and T024 only](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7799807769)
at `00dd42c9ca2e0ccd70e1d979850248e5597fa1ab`. Recognize the Windows validation
workflow and job introduced by [#253](https://github.com/PerfectThymeTech/allegro/pull/253)
without changing invocations, workflow wiring or browser coverage. Stop after T024.
T013-T015 and T021-T023 remain blocked.

## Scoped approval: analysis pass 3

### Q1: Revised measurement plan

**Question:** Do you approve the revised spec, plan and tasks for #238, starting with offline comparison T016-T020 and leaving T013-T015 and adoption blocked?

**Answer:** [@marvinbuss approved T016-T020 only](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7790231883)
at `6479855375e98b9539d024b51311be624424a0b2`. Stop after T020. T013-T015
and T021-T024 remain unauthorized. No producer, workflow or browser changes,
dispatches, extra runners, scheduling, sharding, adoption or gain claims.

Approval resumes at T016, not T013. The [new contract](contracts/profile.md)
uses separate Ubuntu PR and scheduled Windows timing cohorts, with at least
ten runs per variant in each exact cohort. Cross-platform parity matches
actual tested revisions, not PR heads or timestamps. No Windows PR check,
extra runs, capacity or split is authorized. T024 depends on a confirmed
producer handoff; browser setup and measured adoption require qualifying
evidence and a separate explicit proceed decision.

| Option | Decision |
| --- | --- |
| A | Approve the revised design and resume the scoped offline work. |
| B | Request changes before implementation resumes. |

Pass 3: no unresolved findings or accepted risks. All 16 checklist items
remain checked. The 21 requirements and seven success criteria map to 24
tasks. T001-T012 remain complete; T016-T020 cover offline parity and
comparison, T024 addresses the native-only producer, and T023 verifies
dedicated wiring with #236. No measurement result is available.

## Answered: evidence for T013

### Q1: Comparable unsplit profiles

**Question:** Where can we retrieve paired Windows and Ubuntu `management-profile-v1.json` artifacts from organic unsplit PR runs with verified dependency and frontend restore results?

**Answer:** [Maintainer decision at 5894e5cb](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7789665545):
no qualifying paired profiles. This is **not** permission to proceed with
T013. Keep T013-T015 and adoption blocked. Separate comparable Ubuntu and
nightly Windows evidence, preserve inventory and parity, and seek approval
for the revised comparison design. No extra runs, capacity or split.

No paired profiles were available after T012. A job summary lacks the full
manifest, and local or `unknown` timings cannot support a timing decision.
The [comparison contract](contracts/profile.md) requires ten comparable
runs per variant and platform for each verified pattern used. Do not
dispatch extra runs or post raw logs or fixture data.

## Answered questions: implementation approval, analysis pass 2

### Q1: Approval to implement

**Question:** Do you approve the spec, plan and 23 tasks for implementation on #238?

**Answer:** A. @marvinbuss [approved implementation on #238](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7786607303) on 2026-12-16.

Why it matters: approval starts implementation. The cache decision below
was design input only. Shared workflow wiring, dispatches, paid capacity
and a Windows split are not part of this approval.

| Option | Decision |
| --- | --- |
| A | Approve implementation of the scoped plan and tasks. |
| B | Request changes; describe the revisions needed. |

Pass 2 found no remaining findings, accepted risks, unmapped tasks or
constitution conflicts. All 16 checklist items are checked. The mapping
below still covers all 28 requirements and success criteria. T003 and T006
cover both partial restore patterns and unknowns; T019-T021 require parity
before timing selection and ten comparable runs per variant, platform and
verified pattern. No implementation tasks had started at the time of analysis.

## Answered questions: analysis pass 1

### Q1: Cache evidence for comparable runs

**Question:** When only one cache was restored, or restore evidence is missing, how should the profile label the run and should it count toward the ten comparable runs? (A1, HIGH; FR-003, FR-010, SC-001, SC-003)

**Answer:** A, from the maintainer in the project session for #238 on
2026-12-16. Count verified partial cache hits only among identical restore
patterns, with at least 10 runs per variant and platform for each pattern.
Unknowns are ineligible for timing decisions; preserve every run for test parity.
This resolves A1 without approving implementation or dispatch.

Why it mattered: FR-003 originally required cold or warm, leaving partial
restores unclassified.
[Foundation CI](../../.github/workflows/ci.yml#L170-L188) enables uv caching,
disables setup-node package caching and passes no paired restore signals.
A dependency-only hit could therefore be neither cold nor warm. Excluding
all such observations could prevent an organic benchmark; guessing could
misrepresent a speedup. An unknown cache state is not a failed test.

**Recommended:** Option A: record `mixed` separately for a verified single-cache hit, compare only identical restore patterns, and exclude `unknown` from performance decisions. Preserve every run for test parity and report actual counts.

| Option | Resolution |
| --- | --- |
| A | Amend FR-003, FR-010 and the assumptions to allow mixed and unknown labels. Count verified mixed runs only within like-for-like cohorts of at least ten per variant and platform. Never pool different restore patterns or count unknowns. |
| B | Keep only fully cold or fully warm runs eligible. Mark mixed or unknown evidence unclassified, show it separately and leave the benchmark incomplete until enough qualifying organic runs exist. |
| Short | Supply another classification and eligibility rule. |

## Pass 1 coverage

All 21 requirements and seven success criteria map to the 23 unchecked tasks.
One ambiguity (A1), no duplicates, no critical or constitutional conflicts,
no unmapped tasks and no accepted risks. Coverage means a planned check, not
proof of implementation.

| Scope | Tasks | Notes |
| --- | --- | --- |
| FR-001 to FR-005, FR-019; SC-001, SC-002 | T001-T010 | Collection, timing, safe local and CI output; A1 affects run kind. |
| FR-006 to FR-010; SC-003, SC-007 | T011-T015, T019-T021 | Isolation and performance; A1 affects eligible cohorts. |
| FR-011 to FR-015, FR-018; SC-004, SC-005 | T016-T018, T020, T023 | Parity here; live partition checks only in a separately authorized pilot. |
| FR-016, FR-017; SC-006 | T019-T021, T023 | Cost, queue and threshold tests; separate publication wiring. |
| FR-020, FR-021 | T010, T022-T023 | Documentation and coordinated integration evidence. |

T003 cites all 19 named fields across Run, Module, Test and Phase in
[data-model.md](data-model.md); no unresolved citations. T017 derives the
manifest. T020 applies the benchmark observation and decision contract.

## Answered questions: clarify round 2

Answered by @marvinbuss in [PR #242](https://github.com/PerfectThymeTech/allegro/pull/242#issuecomment-7778750375): Q1 A, with the additional constraints recorded in the specification's Clarifications section.

Round 1 was answered by @marvinbuss in [PR #238](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7778368235). The complete answers are recorded in the specification's Clarifications section.

### Q1: Compliant delivery of reporting workflow changes

**Question:** How should the reporting workflow changes be delivered given that the constitution requires shared `.github/` assets to change only in dedicated pull requests? (FR-021)

Why it matters: The requested reporting changes in this feature PR conflict with Constitution XIII, which takes precedence over the shared-file guidance in `docs/process.md`.

**Recommended:** Option A: retain reporting and optimization in this feature while a coordinated dedicated PR delivers the workflow change without weakening required checks.

| Option | Description |
| --- | --- |
| A | Deliver the reporting workflow changes in a separate dedicated PR, coordinated with #236; this feature PR delivers the reporting and optimization outside shared assets |
| B | Pursue a separate constitution amendment first; only if it is ratified and permits the change, put the reporting workflow change in this feature PR |
| Short | Provide another constitution-compliant delivery route |

The separate Windows lane PR remains as already answered. No implementation or workflow dispatch is authorized by answering this question.

## Round 1: answered

### Q1: Delivering the CI workflow change

**Question:** Should the changes to `.github/workflows/ci.yml` that this feature needs (publishing the timing report and, if piloted, the extra Windows lane wired into `Project checks`) land in this feature's pull request? (FR-021)

Why it matters: `.github/` is a shared asset (Constitution XIII), so the answer decides whether this pull request can deliver the reporting and pilot end to end or must wait for a separate one.

**Recommended:** Option A: `docs/process.md` ("Features that change the harness") allows a feature to change a shared file when its approved plan and tasks name it, and feature #124 (PR #188) already changed `ci.yml` that way; the lane change is the feature itself.

| Option | Description |
| --- | --- |
| A | In this pull request: the plan and tasks name `ci.yml`, and review covers it with the rest of the feature |
| B | Separate dedicated pull request: this one delivers instrumentation, report, optimization and the partitioning tooling; a follow-up PR wires them into `ci.yml` |
| C | Reporting in this pull request, the pilot lane in a separate dedicated pull request |
| Short | Provide a different short answer (<=5 words) |

### Q2: Rule for keeping or reverting the pilot lane

**Question:** Which measurable rule should decide whether the extra Windows lane is kept after the pilot, rather than restoring the single Windows lane? (FR-017)

Why it matters: The issue says to retain the unsplit path "if contention, flakiness or cost offsets the gain"; without numbers, the keep-or-revert outcome can't be tested or agreed in advance.

**Recommended:** Option B: a 20% gain in queue-adjusted p95 is clearly beyond run-to-run noise on these runners, the 1.5× cap reflects that a two-lane split repeats setup on both runners, and zero tolerance for new flaky failures follows the issue's "no retry-to-green".

| Option | Description |
| --- | --- |
| A | Keep if queue-adjusted Windows p95 improves by at least 10%, Windows runner-minutes grow by at most 1.25×, and no partition shows a failure that passes on rerun of the same commit |
| B | Keep if queue-adjusted Windows p95 improves by at least 20%, Windows runner-minutes grow by at most 1.5×, and no partition shows a failure that passes on rerun of the same commit |
| C | Keep only if queue-adjusted Windows p95 falls to 35 minutes or less, with no limit on runner-minutes, and no flaky partition failures |
| D | No fixed rule: the agent reports the figures and a maintainer decides in the pull request |
| Short | Provide a different short answer (<=5 words) |

### Q3: What the timing report shows first

**Question:** How should the timing report and the testing documentation's CI lane diagram be structured, and what should a reader see at a glance? (FR-003, FR-020)

Why it matters: The report is read in the CI run summary on any device and drives the module balancing, and the diagram documents which lanes block `Project checks`; their layout decides whether the slowest work is obvious without opening raw data.

**Recommended:** Option A: the issue asks to rank modules, so a ranked module table with the phase breakdown answers "where does the time go" immediately, while the machine-readable file serves balancing and comparison.

| Option | Description |
| --- | --- |
| A | Run summary: one header line (platform, run kind cold/warm, total suite time, outcome counts), then modules ranked by elapsed time with columns for compilation, readiness, browser startup, test setup, call, teardown and cleanup, then the ten slowest tests; a machine-readable file with the same data is attached. Diagram: a flowchart of jobs (Ubuntu native, Windows lane or lanes, other jobs) with arrows into `Project checks`, partitions labelled with their modules |
| B | Run summary: totals per phase across the whole suite first, then the ranked module table; same file and diagram as A |
| C | Machine-readable file only, no run summary; diagram as A |
| Short | Provide a different short answer (<=5 words) |

### Q4: Where reports are kept

**Question:** Where should timing reports and the benchmark summary be kept, and for how long? (FR-003, FR-016)

Why it matters: Module balancing and the keep-or-revert decision need earlier measurements, and committed data must stay free of sensitive values and reviewable.

**Recommended:** Option A: CI artifacts keep each run's data without growing the repository, while the one committed duration table (module names and seconds only) makes partition changes reviewable and reproducible.

| Option | Description |
| --- | --- |
| A | Each run attaches its report as a CI artifact (default retention) and writes the summary to the run page; the measured module durations used for balancing and the final benchmark summary are committed in this feature's directory and the docs |
| B | CI artifacts and run summaries only; balancing reads durations from recent artifacts at run time |
| C | Committed only: reports are copied into the repository after each benchmark |
| Short | Provide a different short answer (<=5 words) |

### Q5: How benchmark runs are obtained

**Question:** How should the runs behind the medians and p95 figures be collected for each variant (baseline, optimized, and the pilot if run), cold and warm? (FR-010, FR-016)

Why it matters: A Windows native run costs about 37 minutes at the Windows billing rate, so the number and kind of runs set both the confidence in the figures and the extra runner cost.

**Recommended:** Option A: ten dispatched runs per variant give a usable p95 at a bounded, known cost, and dispatching on the same commits keeps workloads comparable; cold runs are a few deliberate cache-less runs because every normal run is warm.

| Option | Description |
| --- | --- |
| A | Dispatched runs on the pull request: 10 warm and 3 cold runs per variant and platform, on commits that do not change the management suite; the 38 sampled Dec 15–16 runs serve as the historical baseline check |
| B | Organic runs only: use the existing sampled runs as baseline and the next 10 or more pull request runs per variant after each change, with no extra dispatches; cold runs only when caches miss naturally |
| C | Dispatched runs with 20 warm and 5 cold per variant and platform for tighter p95 figures, accepting roughly twice the runner cost of A |
| Short | Provide a different short answer (<=5 words) |
