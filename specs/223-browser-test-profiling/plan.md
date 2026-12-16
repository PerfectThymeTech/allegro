# Implementation Plan: Profile management browser tests

**Branch**: `copilot/ci-profile-management-browser-tests` | **Date**: 2026-12-16 |
**Spec**: [#223](spec.md) | **Destination**: [#238](https://github.com/PerfectThymeTech/allegro/pull/238)

## Summary

Measure the full management run once on each existing Foundation CI native
runner. Use those measurements to remove redundant setup inside equivalent
isolated hosts. Compare unsplit runs before considering a separate Windows
pilot. This plan authorizes neither implementation nor a workflow change.

## Technical context

- Management tests: Python 3.15, locked pytest, pytest-playwright, Chromium and
  Reflex. Tools: Python 3.14, existing uv environment and standard library.
  No new package, platform, service, infrastructure or paid capacity.
- Existing `windows-2022` and `ubuntu-24.04` native jobs, one serial suite each.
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
  W[Windows native] --> P
  O[Images, Terraform, e2e] --> P
  U --> A[Ubuntu profile]
  W --> B[Windows profile]
  A --> C[Offline parity comparison]
  B --> C
  C -. Dedicated wiring only .-> P
  A --> D[Optional delivery metrics]
  B --> D
```

```mermaid
sequenceDiagram
  participant CI as Existing native runner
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
2. **Measure then optimize (US2).** Collect comparable instrumented unsplit
   observations before modifying setup. Check every manifest before filtering
   on cache evidence. For each timing decision compare the same verified
   dependency and frontend restore pattern across variants, with at least ten
   organic runs per variant and platform for that pattern. Separate the two
   mixed patterns and exclude unknowns from timing decisions, not parity.
   Rank by elapsed time, identify a repeated
   operation and prove identity, state, origin, TLS and lifetime equivalence.
   Prefer eliminating duplicate work inside one ownership interval; never extend
   that interval or reuse a compiled frontend across origins. Test a differing
   input for every reuse condition. If no safe candidate or a missed target,
   keep the original setup, report the gap and stop for a decision. Do not
   replace measured evidence with estimates or assume a guaranteed saving.
3. **Compare and hand off (US3, US4).** Supply offline parity and benchmark
   commands, not another scheduler. The dedicated reporting PR coordinated with
   [#236](https://github.com/PerfectThymeTech/allegro/pull/236) owns any
   `.github/workflows/ci.yml` attachment, paired cache signals and required comparison
   wiring. Preserve existing job names, coverage, permissions and `Project checks`.
   Verify the wiring on natural runs; never claim artifact delivery or parity
   enforcement from a local test alone.
4. **Conditional future work only.** Above 35 minutes, present evidence for a
   separate decision. If authorized elsewhere, use two nonempty whole-module
   Windows partitions and a whole Ubuntu lane. The [contract](contracts/profile.md)
   specifies the handoff and rollback tests. Neither that split nor any workflow
   edit is an implementation task here.

## Alternatives and recovery

Do not pool distinct hosts, parallelize heavy work, change export, extend
timeouts or rerun failures. Those approaches invalidate comparisons or isolation.
Do not infer missing observations, relax thresholds or add dispatches to obtain
samples. [Research](research.md) records the evidence and alternatives. Roll
back only the measured setup change if parity or performance regresses; retain
the instrumented unsplit path. A broken report is diagnosed and corrected,
not a reason to suppress a failing test.
