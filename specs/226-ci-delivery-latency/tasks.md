# Tasks: Foundation CI delivery latency and shadow validation

**Input:** [Spec](spec.md), [plan](plan.md), [contract](contracts/delivery.md),
[data model](data-model.md) and [quickstart](quickstart.md). T001–T012 record
work under the previous approval, not evidence for new workflow revisions.
Fresh human approval of this design and tasks is mandatory. It must
explicitly cover [all four deferrals](gates.md#proposed-review-deferrals)
unless the independent reviews are complete. T031 precedes T013.
Paths are repository-relative. Write failing tests before changing behavior;
keep existing commands and exit semantics.

**Tools first.** All tasks below belong to #236. No task edits workflows,
requires a downstream PR to land or authorizes activation. The
[integration register](plan.md#integration-register) defines dependencies,
accountable roles and acceptance criteria. Serialize shared CI edits across
W1, W3 and W5. Role confirmation does not assign individuals or replace
independent domain reviews in `gates.md`.

| Tools handoff | Accountable role and required integration evidence |
| --- | --- |
| T013–T015 → W1 [#263](https://github.com/PerfectThymeTech/allegro/issues/263) | CI integration maintainer: real producer summaries, notice round-trip and wired overhead. Coordinate #238 T024 recognition only; no profile upload. |
| T009–T010, T014 → W2 [#266](https://github.com/PerfectThymeTech/allegro/issues/266) | CI reporting maintainer: bounded scheduled collection, provenance and weekly parity using the reader and W1 observations. |
| T017, T019–T020 → W3 [#262](https://github.com/PerfectThymeTech/allegro/issues/262) | CI check-policy maintainer: live ready events, named receipts for the #253 inventory plus #235 when applicable, failure propagation and independent checks. |
| T016, T018 → W4 [#264](https://github.com/PerfectThymeTech/allegro/issues/264) | Actions security owner: trusted controller and safe rechecks after W3 isolation and the offline decision logic land. |
| T021–T028 → W5 [#265](https://github.com/PerfectThymeTech/allegro/issues/265) | CI integration maintainer with the [#230](https://github.com/PerfectThymeTech/allegro/issues/230) catalog owner: after W1, W3, the classifier and a timing baseline, compare shadow selections with full results. Enforcement stays in #241. |

These are handoffs, not completed integrations. Each owning PR must prove
the register's criteria in its own ledger. [#232](https://github.com/PerfectThymeTech/allegro/issues/232)
tracks their combined outcome separately.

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
- [X] T031 [US1] **First after renewed approval:** in `code/tools/tests/test_ci_delivery.py`, `test_ci_observe.py`, `test_image_scans.py` and `test_ci_policy.py` expose implicit network access and ambient observer activation with failing offline tests. Enforce the [disabled boundary](plan.md#disabled-increment-proposal-x-and-xi) in `code/tools/scripts/ci_delivery.py`, `ci_observe.py`, `ci.py`, `run_pester.py`, `test_images.py` and `verify_terraform.py`. Remove live defaults and normal producer wiring; retain all observer, isolation, failure and cleanup coverage through test-only injection. Update draft warnings in `docs/testing.md` to reflect the verified isolation (FR-004, FR-005, FR-013, FR-020).
- [X] T013 [US1] First extend `code/tools/tests/test_ci_delivery.py` for the [landed #253 and #235 identities and four inventory cases](contracts/delivery.md#candidate-inventory), wrong workflow/event, unknown blobs, retries and separate nightly/manual Windows. In `code/tools/scripts/ci_delivery.py` retain historical mappings and register verified landed blobs only per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Job.execution`. Keep the never-landed Windows plus history case synthetic (FR-001–FR-008).
- [X] T014 [US1] In `code/tools/tests/test_ci_observe.py` and `code/tools/tests/test_ci_policy.py` first cover the [inactivity matrix](quickstart.md#offline-checks-first), including clean installs, upgrades, rollback and absent, invalid and inherited valid settings across producers. Preserve commands, counts and exits without side effects. Test isolated summary/notice serialization, harness and probe counts, unknown cache state and isolation from [#238 T024](contracts/delivery.md#optional-producer-data). Address observer gaps in `code/tools/scripts/ci_observe.py` only. No workflow or profile wiring (FR-003–FR-005, FR-008, FR-020).

## Phase 4: US2 — Full validation for the current candidate (P1)

**Independent check:** replay two ready events without a push. Expect two
distinct full-run identities and no cancellation on uncertain ordering.
Reject invalid or missing evidence offline, without changing the live gate.

- [X] T016 [P] [US2] In `code/tools/tests/test_ci_policy.py` build paired metadata fixtures for the [offline controller cases](quickstart.md#offline-checks-first). Check the distinct run IDs, event order, exact field changes on recheck and unchanged controls. Include a proven older target, stale, repeated, ambiguous, changed-on-recheck, cross-PR and non-PR events, and queued and running ready runs. Do not import the future decision module (FR-009, FR-010; SC-006).
- [X] T017 [P] [US2] In `code/tools/tests/test_ci_delivery.py` build synthetic receipts for all four [inventories](contracts/delivery.md#candidate-inventory). Check named baseline membership and that each mutation creates the intended difference: empty, missing, duplicate, wrong-SHA, prior-attempt, draft-only, skipped, failed, timeout, cancelled, equal-count swaps, same-SHA Windows diagnostics, profiles, all-ref substitution and drafts missing applicable #235 evidence. Do not call the future evaluator (FR-011–FR-013).
- [X] T018 [US2] First replay every T016 pair in `code/tools/tests/test_ci_policy.py`: expect only the proven older ID after recheck, no target on uncertainty, protection of queued and running ready runs and no writes. Then implement the pure [rechecked cancellation decision](contracts/delivery.md#pr-cancellation) in `code/tools/scripts/ci_cancel.py` in the same push. No live adapter, credentials, network or workflow entry point (FR-009, FR-010, FR-020; SC-006).
- [X] T019 [US2] In `code/tools/tests/test_ci_delivery.py` first assert acceptance of each valid T017 set and rejection of every mutation with job/reason. Then implement offline evaluation of [distinct terminal receipts](contracts/delivery.md#candidate-inventory) against named membership in the same file and push. Bind checkout and event per [data-model.md](data-model.md#identity-and-lifecycle) `Run.candidate` and `Attempt.number`. Never mint receipts from observations or publish a gate result (FR-011–FR-013).
- [X] T020 [US2] Document candidate identity, retries, future controller trust, safe overlap, missing evidence and independent checks in `docs/testing.md`. Verify offline event cases and separate last-applicable signals; run existing `code/tools/tests/test_static_checks.py` checks against unchanged workflows. Distinguish proposed W3/W4 behavior from landed policy (FR-006, FR-009–FR-013; SC-006).

## Phase 5: US3 — Define impact without changing execution (P2)

**Independent check:** table-driven change sets produce expected buckets
and fixed reasons without network, checkout or workflow changes.

- [X] T021 [P] [US3] In `code/tools/tests/test_ci_impact.py` build cases for every mapped root and full fallback, including mixed changes, configuration inside mapped roots, deletes, renames, hostile paths and incomplete input. Check fixture coverage against the [impact table](contracts/delivery.md#draft-prediction), including both rename paths and deliberately missing sides, without importing the future classifier (FR-014, FR-015).
- [X] T022 [P] [US3] Document the bucket-to-command and fixture mapping, conservative exclusions and #230 catalog alignment in `docs/testing.md` using [the impact table](contracts/delivery.md#draft-prediction) (FR-014, FR-015).
- [X] T023 [US3] First assert expected buckets and fixed reasons for every T021 case in `code/tools/tests/test_ci_impact.py`, including full fallback taking precedence over positive matches. Then implement the versioned pure classifier in `code/tools/scripts/ci_impact.py` in the same push per [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection`; return only bounded identifiers (FR-014, FR-015).

## Phase 6: US4 — Compare shadow predictions (P3)

**Independent check:** replay a draft with failures inside and outside the
selection; report both and leave the same full result. No enforcement mode.

- [X] T024 [P] [US4] In `code/tools/tests/test_ci_impact.py` check supplied diff fixtures for page continuity, before/after base and head identities, changed bases, missing pages and fork restrictions without calling future snapshot validation. In `code/tools/tests/test_ci_policy.py` verify the absence of selection-driven skips or switches in the existing workflows (FR-015, FR-016).
- [X] T025 [P] [US4] In `code/tools/tests/test_ci_delivery.py` check fixture execution IDs, phase nesting, missing spans and independently calculated full-run totals across all inventories. Include mixed failures, historical Windows failures, docs-only drafts with applicable #235 cost and failures, separate Windows diagnostics, absent producers, missing required selections and indeterminate comparisons. Do not call the future comparison code (FR-016, FR-017; SC-007).
- [X] T026 [US4] After measurement tests and #230 alignment, first assert correct selection on complete T024 snapshots and full fallback on incomplete, changed or restricted snapshots in `code/tools/tests/test_ci_impact.py`. Then validate supplied snapshots offline in `code/tools/scripts/ci_impact.py` in the same push. Produce `Shadow.selection` per [data-model.md](data-model.md#identity-and-lifecycle). No network, producer wiring, paths in reports or execution changes (FR-015, FR-016, FR-020).
- [X] T027 [US4] First assert per-run and aggregate missed counts, actual vs projected minutes and time to first failure for every T025 case in `code/tools/tests/test_ci_delivery.py`. Retain historical Windows failures and mandatory #235 cost and failures even on docs-only drafts; exclude separate Windows diagnostics. Distinguish absent producers from missing required selections. Then implement comparisons after phase tables in `code/tools/scripts/ci_delivery.py` in the same push using [data-model.md](data-model.md#identity-and-lifecycle) `Shadow.selection` and `Phase.observation`. Use the same revision-specific inventory on both sides. Flag every known miss; report reasons and exclude unknown comparisons from estimates and agreement counts without dropping history (FR-017; SC-007).
- [X] T028 [US4] Extend `docs/testing.md` with pilot interpretation, #241 handoff and immediate return to full validation on missed failures or lost signals. Verify no enforcement path exists in `.github/workflows/ci.yml` (FR-016, FR-019; SC-007).

## Phase 7: Cross-cutting verification

- [X] T030 Document the #232 handoff in `docs/testing.md`: CI maintainers verify the live schedule, ≥30 comparable real runs per event class and matched pre/post-batching demand, coverage, misses and signal distributions before considering #241. Exercise the comparison on fixtures only for acceptance; never claim live results from simulations or dispatch benchmarks (FR-018, FR-019; SC-002, SC-004, SC-005).
- [X] T015 [US1] Verify offline reporting, `--windows` replay, retention, failure modes, rollback and the Mermaid timing sequence in `docs/testing.md`. Run the [delivery/observer pytest pair](quickstart.md#offline-checks-first) for cross-digest weekly/on-demand fixture parity under simulated quota, interrupted runs and visible queue, phase, outcome and exclusion fields. Verify [real isolated observer overhead](quickstart.md#pre-merge-evidence-after-approval) below 10 s per job on success and failure. Confirm both [#232 activation proofs](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214) remain tracked separately. Record samples and gaps apart from fixtures in `specs/226-ci-delivery-latency/gates.md` (FR-007, FR-008; SC-001–SC-003).
- [X] T029 Run the #236 [offline and pre-merge checks](quickstart.md#pre-merge-evidence-after-approval), workflow lint, pins and documentation validation. Require every environment's base/candidate configuration comparisons, inactivity, upgrade and rollback regressions, quota fixture parity, measured overhead and real full-suite evidence for this tools revision (applicable jobs, independent checks, counts and scans). Record digests, owners, environments, results and gaps in `specs/226-ci-delivery-latency/gates.md`; block merge on missing pre-merge proof. Never claim #232 activation or live W1–W5 evidence (FR-020; SC-001–SC-003, SC-006, SC-007).

## Dependencies and execution order

T001 → T002/T003 → T004 → T005 → US1 through T014 → US2 → US3 → US4 → T030 → T015 → T029.
T016–T028 and T030 use offline inputs and do not depend on T015 evidence.
T015 and then T029 remain mandatory before convergence and merge. Under
Q11, CI maintainers must complete the [two #232 proofs](quickstart.md#before-first-activation)
before first activation, not as tools merge checks: independent real-history
comparison for the same UTC window and cutoff, including separate scheduled
and manual Windows observations, and a timed maintainer diagnosis (≤120 s).
Missing proof blocks activation. No fixture or previous approval replaces it.

Follow listed order (T012 → T031 → T013) except for independent `[P]`
tasks within a phase: US1 T006/T007/T008, US2 T016/T017, US3 T021/T022,
US4 T024/T025. Never edit the same workflow concurrently or overlap heavy
browser workloads.

Each task is one independently passing push. Fixture checks verify the
inputs without the later implementation. In the paired behavior task,
write the assertions first, confirm failure locally, implement and rerun
the same checks before pushing. No skipped cases or placeholder passes.
Run the following [quickstart pytest commands](quickstart.md#offline-checks-first)
at **both** ends of each pair; all selected tests must pass at each push.

| Fixture → behavior | Required command at each push |
| --- | --- |
| T016 → T018 | `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_policy.py code/tools/tests/test_static_checks.py` |
| T017 → T019 and T025 → T027 | `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_delivery.py code/tools/tests/test_ci_observe.py` |
| T021 → T023 and T024 → T026 | `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_impact.py` |

T024 also runs the T016 policy and static checks for the unchanged workflows.

## Implementation strategy

The measurement-only MVP is phases 1–3. Preserve it if later work is
deferred. The live #232 baseline is not a prerequisite for offline replay:
no reduced execution in this issue, even after a successful comparison.
Keep real rollout evidence distinct from fixture tests. Do not claim
convergence with missing tools verification. Convergence here does not
close the integration register or constitute approval for any consumer.
