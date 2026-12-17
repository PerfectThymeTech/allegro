# Feature Specification: Standalone offline management profiling tools

**Issue**: #269 | **Parent**: [#223](https://github.com/PerfectThymeTech/allegro/issues/223) (open) | **Increment**: [#238](https://github.com/PerfectThymeTech/allegro/pull/238)
| **Branch**: `copilot/ci-profile-management-browser-tests` | **Revised**: 2026-12-17

## Scope

Developers need to inspect management test costs and detect missing coverage
without changing which tests run or waiting for CI reporting. This increment
delivers an explicit local profiling command and offline readers for existing
profiles. It is not a performance improvement, a reporting rollout or proof
that a new execution strategy is safe. The original [parent design](https://github.com/PerfectThymeTech/allegro/blob/6479855375e98b9539d024b51311be624424a0b2/specs/223-browser-test-profiling/spec.md)
remains the reference for deferred work.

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
- Q: What should this draft deliver before reporting integration? → A: Prepare a standalone offline tools increment. Preserve #253 and T024 recognition. Let #235 land first. Defer evidence collection, optimization, balanced execution, adoption, #236 integration, qualification and activation. Keep #223 open. Design only until renewed approval.
- Q: Which issue owns the standalone tools? → A: The maintainer selected A for A2: create one child under #223 and transfer the existing draft's tracking to it. [#269](https://github.com/PerfectThymeTech/allegro/issues/269) owns this increment only. This is not implementation approval.

The scope decision narrows delivery, not the safety or evidence standards.
Earlier references to mandatory Windows PR runs, uploads, optimization or
pilot acceptance are historical parent decisions, not increment requirements.

## User scenarios and independent acceptance

1. **US1 (P1), inspect costs.** Given an explicit local full invocation,
   a developer sees safe matching machine-readable and human-readable
   reports. A failed or interrupted run never looks like a successful one.
   Verify with a simulated command sequence and controlled phase failures.
2. **US2 (P1), preserve validation.** Given a normal checkout or an upgrade,
   ordinary tests and validation behave as before profiling. Neither recognized
   CI identity, stale output nor invalid configuration starts recording.
   Verify command, exit and file parity with profiling disabled.
3. **US3 (P1), compare coverage.** Given two supplied full manifests, a
   maintainer can distinguish exact parity from a mismatched tested revision,
   missing observation, duplicate ID, skip, error or changed outcome. Verify
   with matching and deliberately inconsistent offline fixtures.
4. **US4 (P2), inspect comparison readiness.** Given local observations,
   a maintainer sees separate cohorts, sample counts, timing and cost summaries
   or a reason evidence is insufficient. Verify with hand-calculated inputs
   only. No observation collection is required to accept the tools.

## Functional requirements

Stable identifiers below retain the relevant parts of the parent requirements.
FR-011, FR-012, FR-014 and FR-015 are parent-only execution requirements.

- **FR-001**, **FR-002**: On explicit local use record setup, call and teardown
  for every collected test, product export once, and module-attributed
  compilation, readiness, browser startup and cleanup. Distinguish missing
  measurements from zero; do not add nested work to elapsed time.
- **FR-003**, **FR-019**: One local command produces matching v1 JSON and
  Markdown with platform, restore pattern, suite time, outcome counts, ranked
  module phase table and up to ten slowest tests. No service is required.
- **FR-004**, **FR-005**: Use safe test identities and allowlisted fields.
  Exclude caller content, fixture values, raw parameters, host addresses,
  ports, temporary paths, credentials, certificates and raw errors. Preserve
  original failures and the last valid partial result; report invalid input
  or missing evidence explicitly.
- **FR-006**, **FR-007**, **FR-008**, **FR-009**: Preserve the full inventory,
  assertions, timeouts, accessibility checks, production export, serial
  execution and fresh per-origin hosts, state, identities, TLS and cleanup.
  No pooling, retries, new skips or test selection changes.
- **FR-010**, **FR-016**: Compute offline medians, nearest-rank p95, queue,
  event-specific elapsed, billed minutes and normalized costs. Compare only
  like workloads, images, tiers, events, platforms and verified patterns
  with ten or more distinct green first attempts per variant. Distinguish
  dependency-only from frontend-only restores. Count unknowns and missing
  observations separately. Never use manual Windows runs to fill nightlies.
- **FR-013**: Check identities, counts, test and phase outcomes before
  selecting timing samples, including unknowns. Bind each file to its own
  run, attempt and platform. Require the actual tested revision, repository,
  full workload and variant to match for cross-platform parity. Reject
  ambiguous or missing witnesses; never block a PR awaiting Windows.
- **FR-017**, **FR-018**: Retain the conservative offline decision rules.
  Nightly completion cannot establish a PR latency improvement. No decision
  changes execution, starts jobs, spends runner capacity or authorizes adoption.
- **FR-020**, **FR-021**: Document local commands, exclusions, failures and
  recovery. Keep ordinary validation inactive by default, including after
  upgrade. Preserve recognition of Ubuntu and separate scheduled/manual
  Windows identities without making that recognition an activation switch.
  No automatic measurement, summary, upload, scheduling or workflow changes.

## Success criteria

- **SC-001**, **SC-002**: Controlled full runs account for all collected
  modules, retain incomplete states and disclose none of the excluded values.
- **SC-003**, **SC-006**: Synthetic comparisons give the expected calculations,
  cohort boundaries, counts and incomplete results. The 15% Windows target and
  Ubuntu non-regression are calculation tests, not observed outcomes.
- **SC-004**: All seeded identity, inventory and outcome mismatches fail
  offline comparison, including those outside timing cohorts.
- **SC-007**: Default, invalid and upgrade cases cause no additional test
  invocation, profile write, summary, changed result or loss of coverage.
  SC-005 (live partition enforcement) remains with the parent.

## Outside this increment

The [parent register](plan.md#parent-register) retains T013-T015 and
T021-T023 with owners and prerequisites. No collection of live evidence,
optimization, integrated publication, split, qualification, activation,
rollout or performance claim is part of acceptance. The parent remains open
even if maintainers later merge the independently tested tools.
