# Tasks: Foundation CI delivery latency and shadow validation

**Input:** [Spec](spec.md), [plan](plan.md), [contract](contracts/delivery.md),
[data model](data-model.md) and [quickstart](quickstart.md). All work below
is pending explicit approval. Paths are repository-relative. Write failing
tests before changing behavior; keep existing commands and exit semantics.

## Phase 1: Setup

- [ ] T001 Capture minimal synthetic Foundation run, job, step, annotation and independent check responses in `code/tools/tests/fixtures/ci_delivery/` including same-head events, two native OS legs, group, main, partial retry and early cancellation. Use the Ubuntu interval from `research.md` as a numeric oracle, no real payloads.

## Phase 2: Foundation

- [ ] T002 [P] Test attempt identity, time ordering, missing and duplicated jobs, PR merge vs head SHA, non-PR events, unknown steps and incomplete history in `code/tools/tests/test_ci_delivery.py` (FR-001, FR-002).
- [ ] T003 [P] Test malformed, oversized, duplicate, mismatched and sensitive notices, invalid counters and write failures in `code/tools/tests/test_ci_observe.py` (FR-003–FR-005).
- [ ] T004 Normalize run history and existing step clocks in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate`, `Attempt.number`, `Job.execution` and `Phase.observation`. Retain partial records and deduplicate executions (FR-001–FR-003).
- [ ] T005 Implement the bounded v1 encoder/validator and fault-isolated clock and count collection in `code/tools/scripts/ci_observe.py`; join only matching observations in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Job.execution` and `Phase.observation` (FR-003–FR-005).

## Phase 3: US1 — Measure delivery (P1, MVP)

**Independent check:** replay the Ubuntu example and 29/30-run boundary,
then compare CLI and weekly output from identical input without any selector.

- [ ] T006 [P] Exercise pagination, time-window splitting, rate limits, stale/missing independent signals, percentile boundaries, failure latency, cancellation and retries in `code/tools/tests/test_ci_delivery.py`; compare Markdown/JSON, drill-down, denominators and before/after windows (FR-006–FR-008, FR-018; SC-001–SC-005).
- [ ] T007 [P] Test phase counts, nested timings, cache evidence, absent or overlapping #223 profiles, interruption and unchanged process exits in `code/tools/tests/test_ci_observe.py`; include Windows and Ubuntu fixtures (FR-001–FR-005).
- [ ] T008 [P] Assert weekly-only read permissions, pins, bounded time, non-blocking local summaries, one management invocation and unchanged native diagnostic ban in `code/tools/tests/test_ci_policy.py` (FR-004, FR-005, FR-008, FR-013).
- [ ] T009 Implement bounded read-only history and annotation retrieval, workflow version cohorts and applicable check joins in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Signal.result`. Report ambiguous or exhausted windows as incomplete (FR-001, FR-006).
- [ ] T010 Implement the CLI, statistics, sample thresholds, queue-first tables, phase drill-down, demand comparison and typed JSON in `code/tools/scripts/ci_delivery.py` following [data-model.md](data-model.md#cohorts-and-calculations) and [the contract](contracts/delivery.md#maintainer-reader) (FR-006–FR-008, FR-018; SC-001, SC-002, SC-004, SC-005).
- [ ] T011 Record disjoint outcomes and timings from existing tools, backend, management and journey pytest invocations in `code/tools/scripts/ci.py` and `code/tools/scripts/ci_observe.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Phase.observation`. Keep #223 detail optional; verify the producer agreement with #238/#242, no duplicate profiling (FR-002–FR-005).
- [ ] T012 Instrument existing image build, scan, smoke and test boundaries in `code/tools/scripts/test_images.py`, Terraform summaries in `code/tools/scripts/verify_terraform.py` and Pester results in `code/tools/scripts/run_pester.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Phase.observation`; preserve failure and cleanup paths (FR-002–FR-005).
- [ ] T013 Wire event/checkout identity, cache outputs, harness test counts, summary and notice emission to existing jobs in `.github/workflows/ci.yml` using `code/tools/scripts/ci_observe.py`. Prove no extra test invocation, status dependency or raw output, including the deliberate failure probe (FR-001–FR-005, FR-008).
- [ ] T014 Schedule the same reader in `.github/workflows/ci-delivery.yml` on the default branch for the previous UTC week. Verify permissions, release pins, summary limits and no dispatch or validation triggers (FR-008).
- [ ] T015 Document reporting, retention, failure modes and Mermaid timing sequence in `docs/testing.md`; follow `specs/226-ci-delivery-latency/quickstart.md` to verify organic notice round-trip, two-minute diagnosis, per-job overhead under 10 s and distinct-run baseline per class. Record actual samples and gaps in `specs/226-ci-delivery-latency/gates.md` (SC-001–SC-003).

## Phase 4: US2 — Full validation for the current candidate (P1)

**Independent check:** replay ready twice without a push and execute the
aggregate with each invalid or missing input. Every invalid case must block.

- [ ] T016 [P] Add event and concurrency cases in `code/tools/tests/test_ci_policy.py`: unchanged ready, re-draft, new head, unrelated PR, three rapid main pushes, rebuilt groups, validated dispatch and out-of-order events (FR-009, FR-010; SC-006).
- [ ] T017 [P] Extend `code/tools/tests/test_static_checks.py` to execute the reducer against valid, empty, missing-leg, wrong-SHA, prior-attempt, draft-only, skipped, failed, timeout and cancelled results. Preserve existing checks for all commands, scans, pins, permissions, timeouts, names and required dependencies (FR-011–FR-013).
- [ ] T018 Update `.github/workflows/ci.yml` event types and concurrency so each ready transition starts fresh, only superseded PR work is replaced and no group/main runs share a replacement key (FR-009, FR-010).
- [ ] T019 Bind five unique application receipts to actual checkout and terminal work; validate named needs and receipts in the always-running `Project checks` in `.github/workflows/ci.yml`, identifying every offending job/reason. Keep mandatory results independent of telemetry per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Attempt.number` (FR-011–FR-013).
- [ ] T020 Document candidate identity, reruns, missing evidence and independent check boundaries in `docs/testing.md`; verify the event matrix and actual green/negative reducer cases from `specs/226-ci-delivery-latency/quickstart.md` (SC-006).

## Phase 5: US3 — Define impact without changing execution (P2)

**Independent check:** table-driven change sets produce expected buckets
and fixed reasons without network, checkout or workflow changes.

- [ ] T021 [P] Test every mapped root and full fallback, including mixed changes, configuration inside mapped roots, deletes, renames, hostile paths and incomplete input in `code/tools/tests/test_ci_impact.py` (FR-014, FR-015).
- [ ] T022 [P] Document the bucket-to-command and fixture mapping, conservative exclusions and #230 catalog alignment in `docs/testing.md` using [the impact table](contracts/delivery.md#draft-prediction) (FR-014, FR-015).
- [ ] T023 Implement a versioned pure classifier and full-first reason precedence in `code/tools/scripts/ci_impact.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection`; return only bounded identifiers (FR-014, FR-015).

## Phase 6: US4 — Compare shadow predictions (P3)

**Independent check:** replay a draft with failures inside and outside the
selection; report both and leave the same full result. No enforcement mode.

- [ ] T024 [P] Test event-pinned diff retrieval, pagination, changed bases, fork restrictions and conservative fallback in `code/tools/tests/test_ci_impact.py`; test the absence of selection-driven skips or switches in `code/tools/tests/test_ci_policy.py` (FR-015, FR-016).
- [ ] T025 [P] Cover mixed failures, nested or absent spans, interrupted validation, missed counts, actual vs projected minutes and time to first failure in `code/tools/tests/test_ci_delivery.py` (FR-017; SC-007).
- [ ] T026 Obtain the complete draft snapshot with bounded read-only access in `code/tools/scripts/ci_impact.py` and emit `Shadow.selection` per [data-model.md](data-model.md#identity-and-lifecycle) through `.github/workflows/ci.yml` after baseline/catalog coordination. No path data in reports or change to what runs (FR-015, FR-016).
- [ ] T027 Add per-run and aggregate comparisons after phase tables in `code/tools/scripts/ci_delivery.py`, using [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection` and `Phase.observation`. Flag every missed failure and unknown estimate without claiming measured savings (FR-017; SC-007).
- [ ] T028 Extend `docs/testing.md` with pilot interpretation, #241 handoff and immediate return to full validation on missed failures or lost signals. Verify no enforcement path exists in `.github/workflows/ci.yml` (FR-016, FR-019; SC-007).

## Phase 7: Cross-cutting verification

- [ ] T029 Run `specs/226-ci-delivery-latency/quickstart.md` checks, workflow lint, action pin and documentation validation; verify real Foundation evidence, independent checks, unchanged matrix, test counts and scans. Record results and unresolved gaps in `specs/226-ci-delivery-latency/gates.md` (SC-001–SC-003, SC-006, SC-007).
- [ ] T030 Compare matched organic periods around confirmed #232 checkpoint adoption with `code/tools/scripts/ci_delivery.py`; document sample sizes, workload, starts, queue, execution, cancellation, runner-minutes, coverage, misses and signal distributions in `docs/testing.md`. Label unavailable periods explicitly, never dispatch benchmarks or make targets gates (FR-018, FR-019; SC-004, SC-005).

## Dependencies and execution order

T001 → T002/T003 → T004 → T005 → US1 → US2 → US3 → US4 → final checks.
Within each story run the tests first, confirm failure and then follow ID
order. Parallel examples after prerequisites: US1 T006/T007/T008, US2
T016/T017, US3 T021/T022, US4 T024/T025. Never edit the same workflow
concurrently or overlap heavy browser workloads.

## Implementation strategy

The measurement-only MVP is phases 1–3. Preserve it if later work is
deferred. Treat baseline and catalog readiness separately from enforcement:
no reduced execution in this issue, even after a successful comparison.
Keep real rollout evidence distinct from fixture tests. Do not claim
convergence with missing required verification.
