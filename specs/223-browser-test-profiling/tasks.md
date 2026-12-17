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
- [X] T010 [US1] Integrate export and management elapsed timing, invocation matching, safe summary and one local `profile` command into `code/tools/scripts/ci.py`. Preserve `frontend`, `test`, `quick`, timeout and lock restoration behavior. Verify T006 and the [quickstart](quickstart.md) on the unsplit path (FR-019, FR-021).

## Phase 4: US2 - Guard setup isolation (P1)

**Independent check:** Compare like-for-like instrumented unsplit runs on
both platforms. Verify isolation and the same assertions, timing limits and
manifest across the change. A missing comparison is not a passing result.

- [X] T011 [P] [US2] Extend `code/tools/tests/test_smoke.py` to guard distinct origins, fixture identities, mutable state, TLS, temporary roots, no overlapping heavy operations, cleanup after failure and compilation per origin. Exercise differing inputs before allowing any reuse (FR-006, FR-008).
- [X] T012 [P] [US2] Add regression checks in `code/tools/tests/test_management_profile.py` for the unchanged product export command, separation from the editor fixture and unchanged management invocation. Verify the actual product output after `ci.py frontend` excludes fixture routes and editor assets; exercise existing real browser and WCAG checks without editing assertions (FR-007, FR-009, SC-007).

T013-T015 keep their IDs and move after the independent offline phases.
The [evidence decision](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7789665545)
does not authorize them. T001-T012 retain their original completion record.

## Phase 5: US3 - Supply parity evidence for a separate decision (P2)

**Independent check:** Offline paired profiles with any collection drift or
failure must fail comparison. A future split is not required to test this.

- [X] T016 [P] [US3] Add offline comparison cases in `code/tools/tests/test_management_profile.py` before implementation. Accept distinct workflow runs with the same tested SHA and workload. Reject wrong artifact identity or attempt, PR-head-only matches, ambiguous or missing witnesses, duplicate, renamed or empty inventories, outcome drift, platform-specific IDs, setup/startup errors, timeout, teardown failure, test failure and unexpected skip (FR-012 through FR-015).
- [X] T017 [US3] Implement `compare OBSERVATIONS_JSON` in `code/tools/scripts/management_profile.py` per [contract](contracts/profile.md) and [data-model.md](data-model.md) Manifest. Verify each source independently and match tested revision, workload, full tier and variant before comparing `Module.tests`, `Test.id`, `Test.outcome` and `Test.phases`. Reject invalid evidence and print only safe differences. Verify T016 and SC-004 without triggering CI work.
- [ ] T018 [P] [US3] Document in `docs/testing.md` separate Ubuntu PR and nightly Windows clocks, the strict nightly p95 trigger and the separate decision required for a pilot. Preserve whole-module balancing, unknown durations, skew, nonempty exact union, whole Ubuntu and rollback criteria in [the contract](contracts/profile.md). Future partition failures must fail Windows validation, not create a Windows PR gate (FR-011 through FR-015, FR-018, SC-005).

## Phase 6: US4 - Produce comparable evidence (P2)

**Independent check:** Hand-calculated fixtures must confirm the exact median,
p95, queues, costs and threshold boundaries. Only organic data proves a gain.

- [ ] T019 [US4] Write failing offline tests in `code/tools/tests/test_management_profile.py` for nine versus ten per exact cohort. Neither a manual run nor a former Windows PR may top up nine nightlies. Never pool Ubuntu main with PRs or six dependency-only and four frontend-only hits. Reject unknowns for timing but check their parity. Cover differing workloads, tiers, images, missing evidence, no cold cases, historical aggregates, retries, cancellations, failures, duplicate billing and unsafe inputs. Check 15% Windows, Ubuntu non-regression, 35 minutes, 180 seconds, p95, 10% cost and new flakes; a nightly endpoint cannot satisfy PR latency criteria (FR-010, FR-013, FR-016, FR-017).
- [ ] T020 [US4] Implement offline `benchmark` in `code/tools/scripts/management_profile.py` per [data-model.md](data-model.md) Benchmark observation, Decision and `Run.kind` and the [contract](contracts/profile.md). Validate provenance, compare manifests via T017 before filtering, group separately by exact event and cohort, and report actual sample sizes, exclusions, gaps, distinct queue-inclusive endpoints, median, nearest-rank p95, runner-minutes and normalized cost. Verify T019 and aspirational medians. No benchmark execution or adoption on missing evidence (SC-003, SC-004, SC-006).

## Phase 7: US1 - Scheduled producer integration (separate from offline work)

**Check:** Identify the existing scheduled job without changing its workload.
Requires the reviewed scheduling and metadata handoff. Stop if unavailable.

- [ ] T024 [US1] After explicit approval, cover recognized and unrelated job, OS and event combinations in `code/tools/tests/test_management_profile.py` first. Extend `_profile_key` in `code/tools/scripts/ci.py` for the confirmed Windows validation identity without adding an invocation, changing tests under management or editing YAML. Verify v1 compatibility and report missing restore signals as unknown (FR-001 through FR-005, FR-021).

## Phase 8: US2 - Measured setup work (blocked)

**Stop before T013.** Require qualifying unsplit baselines for both cohorts,
matched manifests, and explicit human direction to proceed. Reapproval of
offline work is not that direction. Preserve browser setup and test inventory.

- [ ] T013 [US2] Use `code/management/test-results/management-profile-v1.json` from qualifying Ubuntu PR and separately matched Windows nightly baselines to identify repeated work in `code/management/tests/conftest.py`, `code/management/tests/editor_app.py`, `code/management/tests/browser/` or `code/tools/scripts/smoke.py`. Record the selected operation and equivalence proof in `docs/testing.md`, not raw timings. Stop on missing evidence or if none is safe.
- [ ] T014 [US2] Freeze the management collection and capture the qualifying green pre-change baseline from T013 before changing setup. Write a failing operation-count regression for that measured candidate in `code/tools/tests/test_smoke.py`, including a non-equivalent input that still needs independent preparation. Keep the benchmarked management inventory unchanged.
- [ ] T015 [US2] Eliminate only the proven duplicate within its ownership interval in the T013-selected file under `code/management/tests/` or `code/tools/scripts/smoke.py`. Verify T011-T014, unchanged product export and serial host lifecycles. Compare organic cohorts with T020-T021 before retaining the optimization (FR-006 through FR-010).

## Phase 9: US4 - Measured adoption (blocked)

**Check:** Both event-specific comparisons and full parity must support the result.

- [ ] T021 [US4] Only after T015 and T020, use `code/tools/scripts/management_profile.py` on at least ten comparable organic runs per variant and exact cohort under FR-010. Keep Ubuntu PR and Windows schedule separate. Report natural cold, unknown, missing and insufficient counts. Publish only the sanitized final summary in `docs/testing.md` and, if needed, module names and seconds in `specs/223-browser-test-profiling/module-durations.json`. Leave incomplete without evidence or if targets are missed. Retain unsplit; never manufacture runs (FR-010, FR-016 through FR-018).

## Phase 10: Documentation and verification

- [ ] T022 Complete `docs/testing.md` with the local command, phase meanings, exclusions, default retention, failure recovery, optimization rollback and a Mermaid job graph separating Foundation `Project checks` from Windows nightly/manual validation. Distinguish conditional future labelled partitions. Verify through the existing docs checks (FR-020).
- [ ] T023 Verify `specs/223-browser-test-profiling/quickstart.md` against the two validation sources and reporting integration coordinated with #236. Confirm attachment, summaries, job identities, coverage and offline parity failures without a Windows PR gate, extra invocation, dispatch or capacity. Do not sign off external wiring until observed (FR-003, FR-013, FR-016, FR-021).

## Dependencies and implementation strategy

```mermaid
flowchart LR
  S[Setup] --> F[Schema]
  F --> A[US1 profiling MVP]
  A --> I[US2 isolation guards]
  A --> C[US3 parity and handoff]
  C --> D[US4 offline benchmark]
  D --> H[Scheduled producer and reporting handoff]
  I --> G[Matched baselines and explicit proceed]
  H --> G
  G --> B[US2 isolated optimization]
  B --> E[Organic evidence]
  E --> V[Docs and verification]
```

T001-T003 precede all stories. Within US1, T004-T006 can proceed independently;
then integrate in order. Within US2, T011 and T012 can proceed separately.
Collect unoptimized evidence before applying T015. US3 can start after US1:
T016 and T018 use separate files. T019-T020 require T017 and can proceed while
waiting for evidence, not concurrently editing the same tests. T024 is a
separate integration phase, not an offline prerequisite. T021 requires
both T015 and T020; T022-T023 require the measured outcome and integration.
Never parallelize heavy browser activity on one host. Independent reviews,
human approval and convergence remain required. Only the separate pilot PR,
if authorized, may demonstrate live partition-specific SC-005.
