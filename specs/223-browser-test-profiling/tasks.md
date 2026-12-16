# Tasks: Profile management browser tests

**Input:** [spec](spec.md), [plan](plan.md), [data model](data-model.md),
[profile contract](contracts/profile.md), [validation guide](quickstart.md).
Tasks are for #238 after explicit implementation approval. None changes shared
assets, dispatches a workflow, buys capacity or enables a lane.

## Phase 1: Setup

- [X] T001 Establish deterministic fake-clock and paired synthetic run fixtures in `code/tools/tests/test_management_profile.py` for both hosted platforms, warm and cold runs, nested spans and interrupted work. Keep sample data synthetic and separate from benchmark evidence.

## Phase 2: Foundational

- [X] T002 Write failing schema and disclosure tests in `code/tools/tests/test_management_profile.py` for duplicate or malformed fields, invalid times, unsafe IDs, hostile Markdown, parameterized payloads, paths, URLs, ports, certificates, tokens and credentials in every output (FR-004, SC-002).
- [X] T003 Implement the closed v1 schema, deterministic safe IDs, validation and atomic checkpoint writer in `code/tools/scripts/management_profile.py` per [data-model.md](data-model.md): `Run.run_id`, `Run.attempt`, `Run.platform`, `Run.kind` (use the dependency/frontend restore table), `Run.outcome`, `Run.suite_seconds`, `Run.phases`, `Run.modules`, `Module.module`, `Module.seconds`, `Module.tests`, `Module.phases`, `Test.id`, `Test.seconds`, `Test.outcome`, `Test.phases`, `Phase.name`, `Phase.seconds`, `Phase.outcome`. Prove T002 passes.

## Phase 3: US1 - See where time goes (P1, MVP)

**Independent check:** One full local invocation yields safe, matching ranked
files, including a valid incomplete snapshot on induced interruption.

- [X] T004 [P] [US1] Write failing lifecycle tests in `code/management/tests/contract/test_profile_recorder.py` for final collection, non-browser host users, repeated fixtures, startup once, setup/call/teardown outcomes, skipped calls, interrupted collection, primary errors and unchanged quick selection (FR-001, FR-005).
- [X] T005 [P] [US1] Extend `code/tools/tests/test_smoke.py` with failing owned-editor and shell span tests for success, compile failure, readiness timeout, early exit, cleanup failure and attribution across multiple hosts; assert unmodified errors, deadlines, ownership checks and cleanup (FR-002, FR-005).
- [X] T006 [P] [US1] Add failing `code/tools/tests/test_management_profile.py` cases for matching JSON and header labels across all hit/miss/unknown pairs, including both mixed directions. Cover one product export outside pytest, failed export, stale checkpoints, summary parity, stable ties, fewer than ten tests, checkpoint write failure and nonzero child exit (FR-003, FR-005, FR-019).
- [X] T007 [US1] Implement the recorder hooks in `code/management/tests/profile_recorder.py` and `code/management/tests/conftest.py` for the full management invocation, including collection checkpoints, protocol timing, real browser startup and triggering-module ownership. Preserve order, original errors and partial results (T004).
- [X] T008 [US1] Pass the optional phase callback from `code/management/tests/conftest.py` into `code/tools/scripts/smoke.py` around each compile, readiness and full cleanup interval, including exceptions and timeouts. Exercise T005 without collecting host values.
- [X] T009 [US1] Render the outcome header, separate export, ranked phase table and slowest ten from the validated JSON in `code/tools/scripts/management_profile.py`. Prove all modules appear without counting nested spans twice, including incomplete runs (FR-003, SC-001).
- [ ] T010 [US1] Integrate export and management elapsed timing, invocation matching, safe summary and one local `profile` command into `code/tools/scripts/ci.py`. Preserve `frontend`, `test`, `quick`, timeout and lock restoration behavior. Verify T006 and the [quickstart](quickstart.md) on the unsplit path (FR-019, FR-021).

## Phase 4: US2 - Reduce setup without weakening isolation (P1)

**Independent check:** Compare like-for-like instrumented unsplit runs on
both platforms. Verify isolation and the same assertions, timing limits and
manifest across the change. A missing comparison is not a passing result.

- [ ] T011 [P] [US2] Extend `code/tools/tests/test_smoke.py` to guard distinct origins, fixture identities, mutable state, TLS, temporary roots, no overlapping heavy operations, cleanup after failure and compilation per origin. Exercise differing inputs before allowing any reuse (FR-006, FR-008).
- [ ] T012 [P] [US2] Add regression checks in `code/tools/tests/test_management_profile.py` for the unchanged product export command, separation from the editor fixture and unchanged management invocation. Verify the actual product output after `ci.py frontend` excludes fixture routes and editor assets; exercise existing real browser and WCAG checks without editing assertions (FR-007, FR-009, SC-007).
- [ ] T013 [US2] Use `code/management/test-results/management-profile-v1.json` from comparable organic unsplit runs to identify repeated work in `code/management/tests/conftest.py`, `code/management/tests/editor_app.py`, `code/management/tests/browser/` or `code/tools/scripts/smoke.py`. Record the selected operation and equivalence proof in `docs/testing.md`, not raw timings. If none is safe, stop and report the gap.
- [ ] T014 [US2] Freeze the management collection and capture the qualifying green pre-change baseline from T013 before changing setup. Write a failing operation-count regression for that measured candidate in `code/tools/tests/test_smoke.py`, including a non-equivalent input that still needs independent preparation. Keep the benchmarked management inventory unchanged.
- [ ] T015 [US2] Eliminate only the proven duplicate within its ownership interval in the T013-selected file under `code/management/tests/` or `code/tools/scripts/smoke.py`. Verify T011-T014, unchanged product export and serial host lifecycles. Compare organic cohorts with T020-T021 before retaining the optimization (FR-006 through FR-010).

## Phase 5: US3 - Supply parity evidence for a separate decision (P2)

**Independent check:** Offline paired profiles with any collection drift or
failure must fail comparison. A future split is not required to test this.

- [ ] T016 [P] [US3] Add failing comparison tests in `code/tools/tests/test_management_profile.py` for missing, duplicate, renamed and empty inventories, inconsistent outcomes, mismatched attempts, platform-specific IDs, setup/startup failures, timeout, teardown failure, test failure and unexpected skip on either side (FR-012 through FR-015).
- [ ] T017 [US3] Implement `compare` in `code/tools/scripts/management_profile.py` from [data-model.md](data-model.md) Manifest, deriving multiplicities and outcomes from `Module.tests`, `Test.id`, `Test.outcome` and `Test.phases`. Reject invalid evidence and print only safe differing IDs. Verify T016 and SC-004.
- [ ] T018 [P] [US3] Document the conditional handoff in `docs/testing.md`: strict native p95 trigger, measured whole-module balancing, unknown durations, skew, exact nonempty union, whole Ubuntu, dedicated decision and rollback. Specify future per-lane `Project checks` failure demonstrations from [the contract](contracts/profile.md); do not implement or assert delivery of that separate pilot (FR-011 through FR-015, FR-018, SC-005).

## Phase 6: US4 - Produce comparable evidence (P2)

**Independent check:** Hand-calculated fixtures must confirm the exact median,
p95, queues, costs and threshold boundaries. Only organic data proves a gain.

- [ ] T019 [US4] Write failing offline benchmark tests in `code/tools/tests/test_management_profile.py` for nine versus ten runs per pattern, variant and platform. Six dependency-only and four frontend-only restores must not qualify together. Unknowns must never affect timing decisions but a manifest mismatch in one must fail parity. Cover mixed workloads and images, missing evidence, no cold cases, historical aggregates, duplicate attempts, cancelled or failed runs, duplicate job billing and unsafe observations. Test both sides of 15% Windows, Ubuntu non-regression, 35 minutes, 180 seconds, unchanged p95, 10% cost and new flakes (FR-010, FR-013, FR-016, FR-017).
- [ ] T020 [US4] Implement `benchmark` in `code/tools/scripts/management_profile.py` per [data-model.md](data-model.md) Benchmark observation, Decision and `Run.kind` and the [observation contract](contracts/profile.md). Validate input, join once per run and attempt, compare every manifest via T017 before filtering, exclude unknowns from timing decisions and group by exact verified pattern. Report actual sample sizes, queue-inclusive elapsed, nearest-rank p95, runner-minutes and total normalized cost. Verify T019, including all keep/revert conditions and aspirational medians (SC-003, SC-004, SC-006).
- [ ] T021 [US4] Use `code/tools/scripts/management_profile.py` to compare historical context and at least ten comparable organic PR runs per variant and platform for each verified pattern used in a decision. Report naturally cold, insufficient and unknown counts separately. Publish only the sanitized final benchmark in `docs/testing.md` and, only if needed for balancing, module names and seconds in `specs/223-browser-test-profiling/module-durations.json`. Leave incomplete if insufficient or targets missed; report the gap, retain unsplit and never manufacture runs (FR-010, FR-016 through FR-018).

## Phase 7: Documentation and verification

- [ ] T022 Complete `docs/testing.md` with the local command, phase meanings, exclusions, default retention, failure recovery, optimization rollback and a Mermaid job graph into `Project checks`. Distinguish the current unsplit graph from conditional future labelled partitions. Verify the diagram through the existing docs checks (FR-020).
- [ ] T023 Verify `specs/223-browser-test-profiling/quickstart.md` against both existing native paths and the dedicated reporting integration coordinated with #236. Confirm validated artifact attachment, run summaries, preserved required job names, coverage and parity failure blocking without a new workflow, dispatch or capacity. Do not sign off external wiring until observed (FR-003, FR-013, FR-016, FR-021).

## Dependencies and implementation strategy

```mermaid
flowchart LR
  S[Setup] --> F[Schema]
  F --> A[US1 profiling MVP]
  A --> B[US2 isolated optimization]
  A --> C[US3 parity and handoff]
  C --> D[US4 offline benchmark]
  B --> E[Organic evidence]
  D --> E
  E --> V[Docs and verification]
```

T001-T003 precede all stories. Within US1, T004-T006 can proceed independently;
then integrate in order. Within US2, T011 and T012 can proceed separately.
Collect unoptimized evidence before applying T015. US3 can start after US1:
T016 and T018 use separate files. T019-T020 require T017 and can proceed while
US2 gathers evidence, not concurrently editing the same tests. T021 requires
both T015 and T020; T022-T023 require the measured outcome and integration.
Never parallelize heavy browser activity on one host. Independent reviews,
human approval and convergence remain required. Only the separate pilot PR,
if authorized, may demonstrate live partition-specific SC-005.
