# Tasks: Standalone offline management profiling tools

**Input:** [spec](spec.md), [plan](plan.md), [data model](data-model.md),
[profile contract](contracts/profile.md), [validation guide](quickstart.md).
Only T025 is proposed for renewed approval for [#269](https://github.com/PerfectThymeTech/allegro/issues/269)
on #238. T001-T012, T016-T020
and T024 describe previously approved work, not new pushes. Preserve their
tests; T025 supersedes their automatic recording and CI summary expectations.
T013-T015 and T021-T023 remain open under [#223](https://github.com/PerfectThymeTech/allegro/issues/223)
in the [parent register](plan.md#parent-register); do not tick or reuse their
IDs here. No integration, live evidence, workflow edits or activation.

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

**Independent check:** Use the existing isolation and command regressions
to verify unchanged coverage, assertions, timing limits and cleanup.

- [X] T011 [P] [US2] Extend `code/tools/tests/test_smoke.py` to guard distinct origins, fixture identities, mutable state, TLS, temporary roots, no overlapping heavy operations, cleanup after failure and compilation per origin. Exercise differing inputs before allowing any reuse (FR-006, FR-008).
- [X] T012 [P] [US2] Add regression checks in `code/tools/tests/test_management_profile.py` for the unchanged product export command, separation from the editor fixture and unchanged management invocation. Verify the actual product output after `ci.py frontend` excludes fixture routes and editor assets; exercise existing real browser and WCAG checks without editing assertions (FR-007, FR-009, SC-007).

## Phase 5: US3 - Supply parity evidence for a separate decision (P2)

**Independent check:** Offline paired profiles with any collection drift or
failure must fail comparison. A future split is not required to test this.

- [X] T016 [P] [US3] Add offline comparison cases in `code/tools/tests/test_management_profile.py` before implementation. Accept distinct workflow runs with the same tested SHA and workload. Reject wrong artifact identity or attempt, PR-head-only matches, ambiguous or missing witnesses, duplicate, renamed or empty inventories, outcome drift, platform-specific IDs, setup/startup errors, timeout, teardown failure, test failure and unexpected skip (FR-012 through FR-015).
- [X] T017 [US3] Implement `compare OBSERVATIONS_JSON` in `code/tools/scripts/management_profile.py` per [contract](contracts/profile.md) and [data-model.md](data-model.md) Manifest. Verify each source independently and match tested revision, workload, full tier and variant before comparing `Module.tests`, `Test.id`, `Test.outcome` and `Test.phases`. Reject invalid evidence and print only safe differences. Verify T016 and SC-004 without triggering CI work.
- [X] T018 [P] [US3] Document in `docs/testing.md` separate Ubuntu PR and nightly Windows clocks, the strict nightly p95 trigger and the separate decision required for a pilot. Preserve whole-module balancing, unknown durations, skew, nonempty exact union, whole Ubuntu and rollback criteria in [the contract](contracts/profile.md). Future partition failures must fail Windows validation, not create a Windows PR gate (FR-011 through FR-015, FR-018, SC-005).

## Phase 6: US4 - Produce comparable evidence (P2)

**Independent check:** Hand-calculated fixtures must confirm the exact median,
p95, queues, costs and threshold boundaries. Only organic data proves a gain.

- [X] T019 [US4] Write failing offline tests in `code/tools/tests/test_management_profile.py` for nine versus ten per exact cohort. Neither a manual run nor a former Windows PR may top up nine nightlies. Never pool Ubuntu main with PRs or six dependency-only and four frontend-only hits. Reject unknowns for timing but check their parity. Cover differing workloads, tiers, images, missing evidence, no cold cases, historical aggregates, retries, cancellations, failures, duplicate billing and unsafe inputs. Check 15% Windows, Ubuntu non-regression, 35 minutes, 180 seconds, p95, 10% cost and new flakes; a nightly endpoint cannot satisfy PR latency criteria (FR-010, FR-013, FR-016, FR-017).
- [X] T020 [US4] Implement offline `benchmark` in `code/tools/scripts/management_profile.py` per [data-model.md](data-model.md) Benchmark observation, Decision and `Run.kind` and the [contract](contracts/profile.md). Validate provenance, compare manifests via T017 before filtering, group separately by exact event and cohort, and report actual sample sizes, exclusions, gaps, distinct queue-inclusive endpoints, median, nearest-rank p95, runner-minutes and normalized cost. Verify T019 and aspirational medians. No benchmark execution or adoption on missing evidence (SC-003, SC-004, SC-006).

## Phase 7: US1 - Recognize the existing validation identities

**Check:** Identify the designated jobs and exclude unrelated events using
controlled inputs, independent of live reporting.

- [X] T024 [US1] After explicit approval, cover recognized and unrelated job, OS and event combinations in `code/tools/tests/test_management_profile.py` first. Extend `_profile_key` in `code/tools/scripts/ci.py` for the confirmed Windows validation identity without adding an invocation, changing tests under management or editing YAML. Verify v1 compatibility and report missing restore signals as unknown (FR-001 through FR-005, FR-021).

## Phase 8: US2 - Keep the increment inactive by default (P1)

**Prerequisites:** Renewed human approval, #235 landed and its workspace
behavior reconciled. Stop for reanalysis if the landed design changes the
contract. No waiting for #236, no parallel implementation and no live run.

- [X] T025 [US2] Make recording explicit-local-only and document that boundary in one push (FR-001 to FR-009, FR-019 to FR-021; SC-001, SC-002, SC-007).
  Write regressions first in `code/tools/tests/test_management_profile.py` and
  `code/management/tests/contract/test_profile_recorder.py`. Cover both T024
  identities, unrelated jobs, stale keys/checkpoints, invalid or absent input,
  upgrade, disabled paths, and one explicit simulated local invocation.
  In `code/tools/scripts/ci.py` separate recognition from activation, keep
  the local child scoped, and suppress automatic checkpoints and summary
  writes. Restore ordinary Playwright defaults in `code/management/pyproject.toml`;
  scope cleanup isolation to the recorded child and align the invocation
  guards in `code/management/tests/conftest.py` and `code/management/tests/profile_recorder.py`.
  Update `docs/testing.md` in the same push. Do not edit browser modules,
  workflow definitions, host lifetimes, test inventory or coverage policy.
  Verify with `uv run --project code/tools --locked pytest code/tools/tests/test_management_profile.py code/tools/tests/test_smoke.py`
  and `uv run --directory code/management --locked python -m pytest tests/contract/test_profile_recorder.py`
  plus the [quickstart checks](quickstart.md#focused-checks) from `code/tools/scripts/ci.py`.
  Expect passing offline tests, v1 compatibility, exact original commands and
  exits by default, unchanged locks and output paths, no automatic writes,
  and valid docs. Record observed results in ledger history, not this list.

T025 depends on the retained tooling, not on the deferred parent register.
Stop after verifying this increment. Qualification and activation are separate.

## Phase 9: Convergence

- [ ] T026 Verify the unrelated-job default path on Windows per SC-007 and T025 (partial, F1). Isolate `frontend_workspace_invalid` in `code/tools/scripts/ci.py` during `test_unrelated_validation_never_touches_evidence[changes6]` in `code/tools/tests/test_management_profile.py`. Distinguish a fixture or setup failure from a product defect without relaxing workspace checks, changing coverage, extending timeouts or retrying to green. Run the [offline checks](quickstart.md#focused-checks), including `uv run --project code/tools --locked pytest code/tools/tests/test_management_profile.py code/tools/tests/test_smoke.py` with the three scheduling and native command checks from `code/tools/tests/test_static_checks.py`. Expect the complete selection to pass with unchanged commands and untouched evidence for the images job. Record the cause and verification in ledger history; any implementation outside the approved scope requires a new decision.
