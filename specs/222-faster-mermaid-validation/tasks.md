# Tasks: Faster Mermaid validation

**Input:** [Spec](spec.md), [plan](plan.md), [research](research.md), [model](data-model.md),
[contract](contracts/validation.md) and [quickstart](quickstart.md). Paths are repository-relative.
Start only after approval. Tests are required by FR-018 and constitution IX.

## Phase 1: Setup

**Checkpoint:** Reproducible starting point without changing required validation.

- [X] T001 Record the pre-switch revision, versions, discovery counts and current focused test results for `code/tools/scripts/verify_docs.py` in `specs/222-faster-mermaid-validation/research.md`. Distinguish local evidence from hosted results.

## Phase 2: Foundational prerequisites

**Checkpoint:** Both paths can use the same corpus, diagram identities and safe measurements.

- [X] T002 In `code/tools/tests/test_verify_docs.py` test discovery, single titles, local links, images and duplicate fragments, empty fences, duplicate diagrams, missing corpus and original fence lines across files. Preserve existing `code/tools/tests/test_static_checks.py` coverage (FR-011, FR-013, FR-018).
- [X] T003 Add `Document.references` and `Diagram.location` per [data-model.md](data-model.md) in `code/tools/scripts/verify_docs.py`. Preserve sorted full discovery and source identity before filtering; verify T002.

## Phase 3: US1 — Timed full validation (P1)

**Goal and independent test:** Run the instrumented existing path on two diagrams. Verify full
counts, non-overlapping browser lifetimes and actual startup timings, including interrupted phases.

- [X] T004 [P] [US1] Test timing events, phase ordering, missing readiness, stable summaries, split handoff and single preparation in `code/tools/tests/test_verify_docs.py` (FR-001, FR-008, FR-009).
- [X] T005 [P] [US1] Assert named, sequential prepare and verify steps after editor tests on both OSes, unchanged deadlines and full checks on all triggers in `code/tools/tests/test_static_checks.py` (FR-002, FR-013, FR-017).
- [X] T006 [US1] Implement `Observation.timing` and `Renderer.identity` from [data-model.md](data-model.md) in `code/tools/scripts/verify_docs.py` for no-argument and split modes. Measure the actual browser per diagram, launcher, documents, render totals and errors per [contract](contracts/validation.md); verify T004.
- [X] T007 [US1] Split the native documentation step in `.github/workflows/ci.yml` using the job-local handoff. Keep existing full rendering as default and preserve job limits and required checks; verify T005 on the workflow and inspect both native logs.

## Phase 4: US2 — Verified downloads and direct launch (P1)

**Goal and independent test:** Prepare twice in clean directories. Only cold preparation may
fetch packages. A warm install must succeed with the registry unreachable.

- [X] T008 [P] [US2] Test missing and wrong hashes, origins, nested and optional packages, invalid advisory results, mirror use, complete npm coverage and unchanged Bun audit in `code/tools/tests/test_static_checks.py` (FR-003, FR-019, FR-020).
- [X] T009 [P] [US2] Cover cold, warm, partial, corrupt, unavailable, wrong-platform, wrong-architecture, changed-Node and changed-lock downloads, no workspace reuse, CLI mismatch and Windows paths with spaces in `code/tools/tests/test_verify_docs.py` (FR-004–008, FR-018, SC-005).
- [X] T010 [US2] Generate `code/tools/mermaid/package.json` and `code/tools/mermaid/package-lock.json` for the exact CLI using npm through the approved feed. Enforce `Package.identity` from [data-model.md](data-model.md) and extend `code/tools/scripts/audit_dependencies.py` to audit all locked coordinates. Verify T008 and dependency review.
- [X] T011 [US2] Implement clean candidate preparation and direct Node launch in `code/tools/scripts/verify_docs.py` per [data-model.md](data-model.md) `Downloads.key` and `Renderer.identity`. Prove offline installation from verified bytes alone, bounded cold recovery and no package resolution during renders. Verify T009 without changing defaults.
- [X] T012 [US2] In `code/tools/tests/test_static_checks.py` test the [temporary job](plan.md#temporary-hosted-benchmark) guard, batch limits, isolated exact keys, download-only restore/save and unchanged required checks. Stage the job in `.github/workflows/ci.yml` disabled until T017. Pin actions by verified full SHA with release comments, keep permissions read-only and run `tooling/ci/check_action_pins.py` (FR-004–006, FR-019).

## Phase 5: US3 — Located failures and cleanup (P1)

**Goal and independent test:** Each injected failure fails the run with a safe category,
source location when applicable and no remaining owned processes.

- [X] T013 [P] [US3] Exercise nonzero exits, bounded diagnostics, hostile filenames, both timeout types and cancellation before and after launch in `code/tools/tests/test_static_checks.py` (FR-010, FR-011, SC-004).
- [X] T014 [P] [US3] Exercise malformed Mermaid, invalid references, offline resource requests, missing or stale output, invalid SVG root, nonpositive view box and too few elements in `code/tools/tests/test_verify_docs.py` (FR-007, FR-012, FR-018).
- [X] T015 [US3] Apply sandboxed sequential rendering, outbound request blocking, deadlines, location-aware errors, fresh SVG checks and process-tree cleanup to both paths in `code/tools/scripts/verify_docs.py`. Verify T013–T014, including real valid and broken isolated fixtures on both native runners (FR-009–012, FR-017, SC-004–005).

## Phase 6: US5 — Qualify each platform independently (P2)

**Goal and independent test:** A cold p95 tie or warm mismatch blocks that platform only.
Confirm all four independent comparisons are reproducible before changing either default.

- [ ] T016 [US5] In `code/tools/tests/test_verify_docs.py` test pairing, sample counts, percentile boundaries, incomparable versions, missing data, cross-state and cross-platform pooling, mismatches, ties, smaller gains and one-platform-only adoption against [the decision rule](contracts/validation.md#platform-decision) (SC-001–003).
- [ ] T017 [US5] Wire the default-off manual job in `.github/workflows/ci.yml` to paired reporting in `code/tools/scripts/verify_docs.py` using [data-model.md](data-model.md) `Run.identity` and `Comparison.pairs`. Test [sanitized evidence and actual restore/save timings](contracts/validation.md#hosted-benchmark-evidence), missing transfers, full scope and resource costs in `code/tools/tests/test_verify_docs.py`. Verify T012 and T016 without dispatching (FR-015, SC-007).
- [ ] T018 [US5] Only with separate dispatch authorization, follow the [bounded batches](quickstart.md#comparison-before-switching) outside editor suites. Collect at least 20 successful pairs per [group](contracts/validation.md#platform-decision) on matching revisions. Record sanitized pairs, failures, counts, per-location parity, transfer and phase timings, total statistics, hypotheses, cost and each platform verdict in `specs/222-faster-mermaid-validation/research.md`. Leave open without authorization or evidence (FR-015–017, SC-001–003, SC-007).
- [ ] T019 [US5] After measurement remove the temporary job, input and benchmark cache steps from `.github/workflows/ci.yml` and comparison switches from `code/tools/scripts/verify_docs.py`. Apply only evidenced platform decisions, retiring the old path only where qualified. In `code/tools/tests/test_static_checks.py` verify removal, full required checks and no automatic fallback or cached verdict. Preserve decision tests and reproducible evidence at the measured revision (FR-016).

## Phase 7: US4 — Limited local feedback (P3)

**Goal and independent test:** A local opt-in edit renders only affected diagrams; an unrelated
broken link still fails. Any CI invocation remains full.

- [ ] T020 [P] [US4] Test opt-in selection across tracked, untracked, renamed and removed files, reverse references, no changes, shared inputs, changed browser and unknown base in `code/tools/tests/test_verify_docs.py` (FR-014, SC-006).
- [ ] T021 [P] [US4] Assert CI ignores narrowing requests, local defaults stay full and limited summaries cannot claim full verification in `code/tools/tests/test_static_checks.py` (FR-013).
- [ ] T022 [US4] Add `--affected BASE` to `code/tools/scripts/verify_docs.py` per [contract](contracts/validation.md#commands). Check every document, expand dependencies conservatively, select all on uncertainty and preserve original indices. Verify T020–T021.

## Phase 8: Documentation and final verification

- [ ] T023 Update `docs/development-setup.md` for actual platform outcomes, timing, download integrity, network boundaries, limited selection, failure recovery and reviewed rollback. Include one top-to-bottom Mermaid flowchart and verify its rendered SVG (FR-021).
- [ ] T024 Run [quickstart](quickstart.md), `code/tools/scripts/ci.py check` and full `code/tools/scripts/verify_docs.py` separately from owned-host suites. Confirm both native gates and audits, current corpus counts and no weakened tests. Record evidence in `specs/222-faster-mermaid-validation/research.md`.

## Dependencies and implementation strategy

Setup → foundation → US1 → US2 → US3 → US5 → US4 → final verification. The first
independently useful increment is US1: expose costs without changing the renderer default.
Use test-first increments and keep required validation full throughout. US5 needs both
paths and failure tests; US4 uses the shared validator but not benchmark results.

Parallel examples within a phase: US1 T004/T005, US2 T008/T009, US3 T013/T014 and US4
T020/T021 touch separate test files. US5 can collect Windows and Ubuntu evidence on separate
hosts after T017, never overlapping paired legs on one host. Serialize edits to shared files.
