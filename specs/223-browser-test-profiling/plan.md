# Implementation Plan: Profile management browser tests

**Branch**: `copilot/ci-profile-management-browser-tests` | **Date**: 2026-12-16 |
**Spec**: [#223](spec.md) | **Destination**: [#238](https://github.com/PerfectThymeTech/allegro/pull/238)

## Summary

Compare full Ubuntu PR runs with like Ubuntu PR runs, and scheduled Windows
validation with like Windows nightlies. Compare manifests across platforms
for parity, not elapsed time. At `5894e5cb` no qualifying profiles were
available. The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7789665545)
is not a T013 proceed signal. No performance result is established.

T001-T012 remain completed. The approved comparator assumed one shared run;
the revised inputs and dependency order require fresh approval. The next
scope is offline comparison, not setup changes. Keep T013-T015 and adoption
blocked until qualifying evidence and a separate explicit proceed decision.

## Technical context

- Management tests: Python 3.15, locked pytest, pytest-playwright, Chromium and
  Reflex. Tools: Python 3.14, existing uv environment and standard library.
  No new package, platform, service, infrastructure or paid capacity.
- Target schedule (separate PR): Foundation CI `native` on `ubuntu-24.04`;
  Windows validation `windows` on `windows-2022` nightly or manual. One serial
  management suite per job. No Windows prerequisite for PRs.
  Local files under ignored `code/management/test-results/`; CI artifacts at
  default retention. No service storage or network requests by the profiler.
- Target: reduce median Windows management time by 15-25% (minimum 15%),
  no Ubuntu slowdown, identical coverage and outcomes. Native medians of
  20 and 10 minutes respectively are aspirations. Measure native elapsed time
  including documentation, not just pytest, for the strict 35-minute p95 trigger.

## Constitution check

| Principles | Before research and after design |
| --- | --- |
| I, IV-VI, VIII, XVIII | Test tooling only. No production, agent, call, Azure quota, service contract, Terraform or model changes. Keep the two locked Python environments. |
| II, VII, XV | Treat IDs and imported artifacts as untrusted. Project only allowlisted fields, exclude raw errors and host details, test hostile inputs and preserve existing security checks and permissions. |
| III, IX, XVII | Document the interface, recovery and job graph in `docs/testing.md` with the implementation. Write negative and positive tests first. Keep real browser, WCAG and human evidence intact. |
| X, XI, XIII, XIV, XVI | One feature directory and original PR. Human decisions in [questions](questions.md); analysis and approval before code, independent reviews before human merge. Shared assets remain separate. |

No exception proposed. Post-design scope check: only the test producer,
offline tools, tests and documentation belong to this feature. Publication and
cross-job enforcement depend on coordinated wiring, not on an optional
telemetry reader. Verify those dependencies before claiming end-to-end success.

## Project structure

- Design: [research](research.md), [data model](data-model.md),
  [contract](contracts/profile.md), [quickstart](quickstart.md), then `tasks.md`.
- `code/tools/scripts/ci.py`: time the existing product export and management
  subprocess, carry run identity, finalize the report and write the step summary.
  Keep lock restoration in `finally`. Add one local orchestration command
  `profile` composing existing frontend and full-test operations once, not a CI job.
  Its current `_profile_key` accepts `native` only. A later approved integration
  must recognize the scheduled Windows validation job, not just assume files
  exist. Keep legacy native output readable but never count Windows PR timings
  toward nightlies. Manual output is diagnostic only.
- `code/management/tests/conftest.py` and `tests/profile_recorder.py`: enable
  only for the designated full run. Capture final collection, pytest phase
  outcomes and the existing browser fixture setup. Pass a narrow span callback
  to `code/tools/scripts/smoke.py` for both owned editor and shell lifecycles.
  No raw fixture or subprocess output crosses that callback.
- `code/tools/scripts/management_profile.py`: shared standard-library projection,
  validation, rendering, comparison and offline aggregation. Load from management
  tests by the existing tools-file import convention, without installing tools
  into management. Tests live in `code/tools/tests/` and
  `code/management/tests/contract/`. Keep all new coverage in the baseline
  before timing the optimization; never drop existing tests to align manifests.
- Consider changes only to measured setup in the above fixtures, `smoke.py`,
  `code/management/tests/editor_app.py` and affected `tests/browser/` modules.
  Document the evidence and rollback in `docs/testing.md`.

## Execution and ownership

```mermaid
flowchart LR
  U[Ubuntu native] --> P[Project checks]
  W[Windows nightly or manual] --> V[Windows validation result]
  O[Images, Terraform, e2e] --> P
  U --> A[Ubuntu profile]
  W --> B[Windows profile]
  A --> C[Offline parity comparison]
  B --> C
  C --> E[Evidence or explicit gaps]
  A --> D[Optional delivery metrics]
  B --> D
```

```mermaid
sequenceDiagram
  participant CI as Existing validation job
  participant R as Profile writer
  participant T as Management pytest
  participant H as Owned host
  CI->>R: Start incomplete run and time product export
  CI->>T: Run full suite once after backend
  T->>R: Checkpoint collection and test phases
  T->>H: Compile for fresh origin and wait for ownership
  H-->>R: Report spans even on error
  T->>H: Stop and remove owned resources
  T->>R: Finalize outcomes or mark interruption
  CI->>R: Record suite elapsed and render safe summary
```

1. **Profile first (US1).** Preserve `quick`, test order, readiness and assertion
   deadlines. Start an incomplete checkpoint before risky work. Collect pytest
   reports even for setup failures, and time the browser fixture only on real
   setup. Record host cleanup through process stop, lock restoration and directory
   removal. Separate outer elapsed from nested spans. See the contract for failure
   precedence and cancellation limits.
2. **Offline comparison first (US3, US4).** Bind each profile to its own
   workflow, job, event, run, attempt, OS and actual checkout SHA using trusted
   metadata. Validate every manifest before timing selection. Allow distinct
   workflow IDs and run numbers across platforms; never join by PR head alone.
   Compare individual test and phase outcomes at the same tested revision
   and workload. A matching Ubuntu main manifest may witness parity without
   becoming an Ubuntu PR timing sample. Missing profiles cannot prove parity.
   A failure blocks evidence, not a PR waiting for overnight Windows.
3. **Measure then optimize (US2, blocked).** Require at least ten organic
   first-attempt green observations per variant within each exact workflow,
   event, job, platform, workload, full tier, image and verified cache pattern
   used for timing. Retain unknowns and exclusions for parity and disclosure.
   Verify both baselines before identifying a candidate. Rank by elapsed time,
   identify a repeated operation and prove identity, state, origin, TLS
   and lifetime equivalence.
   Prefer eliminating duplicate work inside one ownership interval; never extend
   that interval or reuse a compiled frontend across origins. Test a differing
   input for every reuse condition. If no safe candidate or a missed target,
   keep the original setup, report the gap and stop for a decision. Do not
   replace measured evidence with estimates or assume a guaranteed saving.
   The [contract](contracts/profile.md) defines comparison keys, exclusions
   and event-specific clocks. No synthetic, local or manual result qualifies.
4. **Conditional future work only.** Above 35 minutes, present evidence for a
   separate decision. If authorized elsewhere, use two nonempty whole-module
   Windows partitions and a whole Ubuntu lane. The earlier PR latency criterion
   cannot be established by the separate nightly clock. Keep unsplit absent
   all required evidence and independent authorization.

## Shared CI boundary

The scheduling owner changes the Windows trigger, not artifact wiring.
The dedicated reporting change coordinated with
[#236](https://github.com/PerfectThymeTech/allegro/pull/236) owns publication,
verified restore inputs and tested-revision metadata for `ci.yml` and
`windows-validation.yml`. This feature owns the producer and offline reader
outside YAML. Never add another test invocation or treat the optional delivery
reader as enforcement. Verify on organic runs after integration. Preserve
all existing test coverage, locks, timeouts and job permissions. Approval
of this plan is not evidence that wiring exists.

## Alternatives and recovery

Do not pool distinct hosts, parallelize heavy work, change export, extend
timeouts or rerun failures. Those approaches invalidate comparisons or isolation.
Do not infer missing observations, relax thresholds or add dispatches to obtain
samples. [Research](research.md) records the evidence and alternatives. Roll
back only the measured setup change if parity or performance regresses; retain
the instrumented unsplit path. A broken report is diagnosed and corrected,
not a reason to suppress a failing test.
