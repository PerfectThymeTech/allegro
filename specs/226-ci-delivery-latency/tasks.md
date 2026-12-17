# Tasks: Foundation CI delivery latency and shadow validation

**Input:** [Spec](spec.md), [plan](plan.md), [contract](contracts/delivery.md),
[data model](data-model.md) and [quickstart](quickstart.md). T001–T012 record
work under the previous approval, not evidence for new workflow revisions.
Resume only after independent domain review and renewed human approval.
Paths are repository-relative. Write failing tests before changing behavior;
keep existing commands and exit semantics.

**Workflow dependencies:** follow the [ownership boundary](plan.md#constitution-check).
CI owners implement workflow changes in dedicated PRs, not #236. For T013,
T014, T018, T019 and T026 link the separately reviewed revision and verify
the stated result in `specs/226-ci-delivery-latency/gates.md`. Do not tick
an integration task on a proposal, fixture or handoff alone.

## Phase 1: Setup

- [X] T001 Capture minimal synthetic Foundation run, job, step, annotation and independent check responses in `code/tools/tests/fixtures/ci_delivery/` for the two pre-#253 [candidate inventories](contracts/delivery.md#candidate-inventory), including same-head events, two native OS legs, group, main, partial retry and early cancellation. Use the Ubuntu interval from `research.md` as a numeric oracle, no real payloads.

## Phase 2: Foundation

- [X] T002 [P] Test attempt identity, time ordering, missing/duplicate jobs, PR merge vs head SHA, non-PR events and unknown steps in `code/tools/tests/test_ci_delivery.py`. Distinguish pre-#235 history absence from missing mandatory history after integration. Retain zero-job and interrupted runs with available clocks, outcome and explicit unavailable fields (FR-001, FR-002).
- [X] T003 [P] Test malformed, oversized, duplicate, mismatched and sensitive notices, invalid counters and write failures in `code/tools/tests/test_ci_observe.py` (FR-003–FR-005).
- [X] T004 Normalize run history and existing step clocks in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate`, `Attempt.number`, `Job.execution` and `Phase.observation`. Resolve expected jobs by workflow version and event, including #235 timings and outcome once per applicable execution. Retain partial records and deduplicate executions (FR-001–FR-003).
- [X] T005 Implement the bounded v1 encoder/validator and fault-isolated clock and count collection in `code/tools/scripts/ci_observe.py`; join only matching observations in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Job.execution` and `Phase.observation` (FR-003–FR-005).

## Phase 3: US1 — Measure delivery (P1, MVP)

**Independent check:** replay the Ubuntu example and 29/30-run boundary,
then compare CLI and weekly output from identical input without any selector.

- [X] T006 [P] [US1] Replay the [quota-limited week](quickstart.md#offline-checks-first) in `code/tools/tests/test_ci_delivery.py`: pagination, split windows, rejected slices, overlaps, late retries, exhaustion and gap recovery. Assert CLI/weekly parity, independent signal applicability and staleness, percentiles, failure latency, cancellation, Markdown/JSON drill-down, denominators and before/after windows (FR-006–FR-008, FR-018; SC-001–SC-005).
- [X] T007 [P] [US1] Test phase counts, nested timings, cache evidence, absent or overlapping #223 profiles and unchanged process exits in `code/tools/tests/test_ci_observe.py`. On Windows and Ubuntu distinguish interrupted cleanup from a producer that ran but omitted its summary (FR-001–FR-005, FR-008).
- [X] T008 [P] [US1] Assert collector and weekly schedule boundaries, read permissions, artifact origin/expiry, pins and time bounds in `code/tools/tests/test_ci_policy.py`. Preserve Foundation permissions, non-blocking summaries, one management invocation and native diagnostic ban (FR-004, FR-005, FR-008, FR-013).
- [X] T009 [US1] Implement [bounded retrieval and slice validation](contracts/delivery.md#incremental-collection) for history, annotations and independent checks in `code/tools/scripts/ci_delivery.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate`, `Attempt.number`, `Job.execution` and `Signal.result`. Reconcile overlaps, late attempts and gaps by workflow version; distinguish Project latency from the last applicable result per event (FR-001, FR-006, FR-008).
- [X] T010 [US1] Implement shared weekly/CLI reduction, statistics, sample thresholds, queue-first tables, phase drill-down, demand comparison and typed JSON in `code/tools/scripts/ci_delivery.py` following [data-model.md](data-model.md#cohorts-and-calculations) and [the contract](contracts/delivery.md#maintainer-reader). Show incomplete windows and exclusions explicitly (FR-006–FR-008, FR-018; SC-001, SC-002, SC-004, SC-005).
- [X] T011 [US1] Record disjoint outcomes and timings from existing tools, backend, management and journey pytest invocations in `code/tools/scripts/ci.py` and `code/tools/scripts/ci_observe.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Phase.observation`. Keep #223 detail optional; verify the producer agreement with #238/#242, no duplicate profiling (FR-002–FR-005).
- [X] T012 [US1] Instrument existing image build, scan, smoke and test boundaries in `code/tools/scripts/test_images.py`, Terraform summaries in `code/tools/scripts/verify_terraform.py` and Pester results in `code/tools/scripts/run_pester.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Phase.observation`; preserve failure and cleanup paths (FR-002–FR-005).
- [ ] T013 [US1] First extend `code/tools/tests/test_ci_delivery.py` for all four [inventory cases](contracts/delivery.md#candidate-inventory), both landing orders, unknown digests, retries and separate nightly/manual Windows cohorts. In `code/tools/scripts/ci_delivery.py` retain historical mappings and register only verified landed workflow blobs by event per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Job.execution`. Verify the dedicated `.github/workflows/ci.yml` integration with `code/tools/scripts/ci_observe.py`: event/checkout identity, cache outputs, harness counts, summary and notice per executing producer including the failure probe. No extra tests in CI, raw output or status dependency (FR-001–FR-008).
- [ ] T014 [US1] Verify the dedicated `.github/workflows/ci-delivery.yml` default-branch hourly collection and weekly reduction per [the slice contract](contracts/delivery.md#incremental-collection). Test parity across digest boundaries, artifact retention, pins, summary limits, unchanged Foundation permissions and no dispatch or test triggers in `code/tools/tests/test_ci_policy.py` and `code/tools/tests/test_ci_delivery.py` (FR-007, FR-008).
- [ ] T015 [US1] Document reporting, `--windows`, retention, failure modes and Mermaid timing sequence in `docs/testing.md`. Confirm the [#238 handoff](contracts/delivery.md#optional-producer-data) before profile wiring; test absent, duplicate and mismatched inputs, cache separation and distinct endpoints without double counting in `code/tools/tests/test_ci_observe.py`. Follow [pre-merge checks](quickstart.md#pre-merge-evidence-after-approval) for organic history, interrupted runs, notice round-trip, two-minute diagnosis and overhead under 10 s per job. Record actual samples and gaps separately from fixtures in `specs/226-ci-delivery-latency/gates.md` (SC-001–SC-003).

## Phase 4: US2 — Full validation for the current candidate (P1)

**Independent check:** replay ready twice without a push. Both events start
full runs; uncertain ordering prevents cancellation, not validation. Invalid
or missing mandatory evidence must still block the aggregate.

- [ ] T016 [P] [US2] In `code/tools/tests/test_ci_policy.py` replay the [offline controller cases](quickstart.md#offline-checks-first) with fake GitHub reads and writes. Assert the exact older ID only after recheck for new revisions and same-SHA ready events. Cover stale, repeated, ambiguous, changed-on-recheck, cross-PR and non-PR events, and protect queued and running ready runs. Assert isolated permissions, trusted checkout only, no artifacts and fresh validation without the controller (FR-009, FR-010; SC-006).
- [ ] T017 [P] [US2] Extend `code/tools/tests/test_static_checks.py` to assert exact dependencies for all four [inventories](contracts/delivery.md#candidate-inventory). Exercise valid, empty, missing, duplicate, wrong-SHA, prior-attempt, draft-only, skipped, failed, timeout and cancelled evidence. Swap equal-count sets and substitute same-SHA nightly/manual Windows, profiles or all-ref reports: reject all. Test drafts missing #235 result or receipt after integration, no duplicate scans and no Windows dependency after #253. Preserve Ubuntu commands, scans, pins, permissions, timeouts, names and four independent checks (FR-011–FR-013).
- [ ] T018 [US2] Implement the [rechecked cancellation contract](contracts/delivery.md#pr-cancellation) in `code/tools/scripts/ci_cancel.py`. Verify separate `.github/workflows/ci.yml` and `.github/workflows/ci-cancel.yml` integration isolates runs and starts fresh full validation on every ready transition. Only the trusted default-branch controller may cancel; no PR checkout or artifact use. Preserve Foundation and reporter permissions. Leave uncertain cases running (FR-009, FR-010; SC-006).
- [ ] T019 [US2] Verify the dedicated `.github/workflows/ci.yml` reducer requires named successes and [distinct terminal receipts](contracts/delivery.md#candidate-inventory) in `Project checks` on `always()`, naming every offending job/reason. Require Ubuntu native, images, Terraform and journey; native Windows only before #253; #235's single `candidate-history` from integration even on drafts. Verify actual checkout and event binding independently of telemetry per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Attempt.number` (FR-011–FR-013).
- [ ] T020 [US2] Document candidate identity, reruns, controller trust and ordering checks, safe overlap, disabling cancellation, missing evidence and independent checks in `docs/testing.md`; verify the event matrix, reducer cases and separate last-applicable signal per event from `specs/226-ci-delivery-latency/quickstart.md` (FR-006, FR-009–FR-012; SC-006).

## Phase 5: US3 — Define impact without changing execution (P2)

**Independent check:** table-driven change sets produce expected buckets
and fixed reasons without network, checkout or workflow changes.

- [ ] T021 [P] [US3] Test every mapped root and full fallback, including mixed changes, configuration inside mapped roots, deletes, renames, hostile paths and incomplete input in `code/tools/tests/test_ci_impact.py` (FR-014, FR-015).
- [ ] T022 [P] [US3] Document the bucket-to-command and fixture mapping, conservative exclusions and #230 catalog alignment in `docs/testing.md` using [the impact table](contracts/delivery.md#draft-prediction) (FR-014, FR-015).
- [ ] T023 [US3] Implement a versioned pure classifier and full-first reason precedence in `code/tools/scripts/ci_impact.py` per [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection`; return only bounded identifiers (FR-014, FR-015).

## Phase 6: US4 — Compare shadow predictions (P3)

**Independent check:** replay a draft with failures inside and outside the
selection; report both and leave the same full result. No enforcement mode.

- [ ] T024 [P] [US4] Test event-pinned diff retrieval, pagination, changed bases, fork restrictions and conservative fallback in `code/tools/tests/test_ci_impact.py`; test the absence of selection-driven skips or switches in `code/tools/tests/test_ci_policy.py` (FR-015, FR-016).
- [ ] T025 [P] [US4] Test mixed failures, nested/absent spans, missed counts, actual vs projected minutes and time to first failure in `code/tools/tests/test_ci_delivery.py` across all inventories. Keep historical Windows failures and applicable #235 cost and failures even on docs-only drafts; exclude separate Windows diagnostics. Distinguish absent producers from missing required selections and exclude unknown comparisons without dropping history (FR-016, FR-017; SC-007).
- [ ] T026 [US4] Obtain the draft snapshot with bounded read-only access in `code/tools/scripts/ci_impact.py` after measurement tests and #230 coordination. Verify each executing draft producer in the dedicated `.github/workflows/ci.yml` integration emits `Shadow.selection` per [data-model.md](data-model.md#identity-and-lifecycle), including full fallback. No paths in reports or execution changes (FR-015, FR-016).
- [ ] T027 [US4] Add per-run and aggregate comparisons after phase tables in `code/tools/scripts/ci_delivery.py`, using [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection` and `Phase.observation`. Use the same revision-specific Foundation inventory on both sides, keeping applicable history fixed. Flag every known miss; report reasons and exclude unknown comparisons from estimates and agreement counts (FR-017; SC-007).
- [ ] T028 [US4] Extend `docs/testing.md` with pilot interpretation, #241 handoff and immediate return to full validation on missed failures or lost signals. Verify no enforcement path exists in `.github/workflows/ci.yml` (FR-016, FR-019; SC-007).

## Phase 7: Cross-cutting verification

- [ ] T029 Run the offline and pre-merge [quickstart](quickstart.md) checks, workflow lint, action pin and documentation validation. Require quota fixture parity separately from available organic history, measured overhead and real full-suite evidence (applicable inventory, independent checks, counts and scans). Recheck mappings after every integration and record landed revisions, digests, results and gaps in `specs/226-ci-delivery-latency/gates.md` (SC-001–SC-003, SC-006, SC-007).
- [ ] T030 Document the #232 handoff in `docs/testing.md`: CI maintainers verify the live schedule, ≥30 comparable real runs per event class and matched pre/post-batching demand, coverage, misses and signal distributions before considering #241. Exercise the comparison on fixtures only for acceptance; never claim live results from simulations or dispatch benchmarks (FR-018, FR-019; SC-002, SC-004, SC-005).

## Dependencies and execution order

T001 → T002/T003 → T004 → T005 → US1 → US2 → US3 → US4 → final checks.
Within each story run the tests first, confirm failure and then follow ID
order. Parallel examples after prerequisites: US1 T006/T007/T008, US2
T016/T017, US3 T021/T022, US4 T024/T025. Never edit the same workflow
concurrently or overlap heavy browser workloads.

## Implementation strategy

The measurement-only MVP is phases 1–3. Preserve it if later work is
deferred. The live #232 baseline is not a prerequisite for shadow work:
no reduced execution in this issue, even after a successful comparison.
Keep real rollout evidence distinct from fixture tests. Do not claim
convergence with missing required verification.
