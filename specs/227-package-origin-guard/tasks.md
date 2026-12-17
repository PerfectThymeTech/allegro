# Tasks: Package origin guard

Inputs: [spec](spec.md), [plan](plan.md), [contract](contracts/publication.md)
and [validation guide](quickstart.md). Paths are relative to the repository
root. All tasks await human implementation approval. Record failing tests
before their fixes; a fixture must never print its origin, even on failure.

## Phase 1: Setup

- [X] T001 Build local-only Git fixtures in `code/tools/tests/test_publication.py` with isolated configuration, disposable receiving repositories, synthetic origin fragments, clean controls and output assertions that cannot reveal matched values (FR-004, FR-011).

## Phase 2: Shared checks

- [X] T002 Add failing tests in `code/tools/tests/test_publication.py` for missing objects, shallow boundaries, malformed inputs, timeouts, noisy subprocess failures, binary blobs, unsafe filenames and redacted diagnostics (FR-003, FR-004, FR-011).
- [X] T003 Implement bounded captured Git reads, object validation, shared policy matching and fixed failure handling in `code/tools/scripts/check_publication.py` per [History](data-model.md). Preserve existing all-ref semantics and relocation tests in `code/tools/tests/test_static_checks.py` (FR-003, FR-004, FR-010).

## Phase 3: US1 — Stop publication before the first push (P1, MVP)

**Independent test:** Reject a hidden staged origin and a reverted outgoing
origin through both hook paths. Clean controls update only the intended ref.

- [X] T004 [P] [US1] Add real commit and local push regressions in `code/tools/tests/test_publication.py` for hidden/deleted working copies, alternate index, changed staging after success, introductions followed by reverts, merge resolutions, tags, multiple updates, deletions and incomplete ancestry. Test clean and reverted first pushes to an empty destination, including stale tracking refs and another remote containing the introducing commit. Assert unchanged receiver and fixed diagnostics on rejection (FR-001–FR-004, FR-011, FR-015, SC-001).
- [X] T005 [P] [US1] Add setup/configuration assertions in `code/tools/tests/test_static_checks.py` for the always-run `code/.pre-commit-config.yaml` guard, cloud installation, active redirection verification and preservation of existing hooks (FR-005).
- [X] T006 [US1] Implement `index` and `outbound` in `code/tools/scripts/check_publication.py` per [Staged snapshot and Push update](data-model.md). For each update exclude only verified destination history, never stale refs or other remotes. Scan the full new tip history without a verified baseline, including for empty destinations; reject missing ancestry. Include merge-only content, identify introducing SHA and recovery link, and rerun independently of #225/#226 (FR-001–FR-004, FR-015).
- [X] T007 [US1] Test double install, prior listeners receiving original stdin, existing hook failure, redirection and unsafe destinations in `code/tools/tests/test_publication.py`; then implement the guard-only installer and verification in `code/tools/scripts/publication_hooks.py` (FR-005).
- [X] T008 [US1] Wire `.github/workflows/copilot-setup-steps.yml` and `.github/hooks/publication.json` to install and verify after redirection, preserving the agent trailer and budget hooks. Document installation order and failure recovery in `docs/development-setup.md` and `docs/repository-layout.md` (FR-005, FR-013).

## Phase 4: US2 — Isolate lock writers (P1)

**Independent test:** At a synchronization barrier during each real entry
point's simulated write, the tracked and staged lock bytes remain unchanged.

- [X] T009 [P] [US2] Extend `code/tools/tests/test_static_checks.py` to observe and stage the tracked lock during disposable frontend and management writes, not just after restore. Exercise overlapping runs, failure, interruption, fallback package manager, unsafe paths, concurrent edits and additions/deletions, mirror precedence, hash pins and redaction (FR-004, FR-006–FR-008, FR-011, FR-012, SC-002, SC-003).
- [X] T010 [P] [US2] Extend `code/tools/tests/test_smoke.py` for direct smoke/editor and nested runs: verify separate working roots, prepared interpreter selection, fixed conflicts, child shutdown and no tracked restore (FR-007, FR-008).
- [X] T011 [US2] Implement [Generation ownership](data-model.md#workspace-boundaries) in `code/tools/scripts/ci.py` for frontend, management test and quick paths. Carry working inputs, per-project environments, private resolution and reviewed hashes forward; compare original bytes without writing, handle conflicts and clean only owned outputs (FR-006–FR-008).
- [X] T012 [US2] Use the same boundary in `code/tools/scripts/smoke.py` and bind the prepared backend interpreter in `code/management/tests/editor_app.py`. Keep port-specific builds, isolate logs, remove automatic tracked restore and verify nested hosts and direct runs (FR-004, FR-007, FR-008).
- [X] T013 [US2] Replace unsafe direct generation instructions in `docs/development-setup.md` and `docs/testing.md` with supported isolated entry points. Verify normal, failure and concurrent cases on native Windows and Linux per `specs/227-package-origin-guard/quickstart.md` (FR-006, FR-012, SC-002, SC-003).

## Phase 5: US3 — Require complete candidate history (P2)

**Independent test:** Draft and ready checks reject introduction then revert
with the introducing SHA. Unrelated contamination fails only the wider scan.

- [X] T014 [P] [US3] Add Git fixtures in `code/tools/tests/test_publication.py` for clean and contaminated PR ranges, side parents, merge-only contamination, stale parents, incomplete history and unrelated refs. Assert distinct results for the same repository, recovery link and non-disclosure (FR-003, FR-004, FR-009–FR-011, SC-001, SC-005).
- [X] T015 [P] [US3] Extend workflow assertions in `code/tools/tests/test_static_checks.py` for draft/ready, dispatch, merge group and main, full single-ref ancestry, separate all-ref reporting, read-only checkout and required aggregation on skipped/failed/cancelled work. Retain all four existing application checks (FR-009, FR-010, FR-015).
- [X] T016 [US3] Implement `candidate` validation and complete-history preflight in `code/tools/scripts/check_publication.py` per [Candidate and Repository scan](data-model.md). Run the PR range and unchanged `check` independently; never substitute the merge tip or cached success (FR-003, FR-004, FR-009, FR-010, FR-015).
- [X] T017 [US3] Add the early required candidate job and independent dispatch all-ref report in `.github/workflows/ci.yml`. Validate event identities, fetch only full candidate ancestry in the required job and all branches/tags in the separate report. Require candidate success in `Project checks` without draft or phase-reuse exceptions (FR-009, FR-010, FR-015, SC-005).

## Phase 6: US4 — Explain checks and recovery (P3)

**Independent test:** A maintainer can interpret each verdict and rehearse
recovery on an isolated fixture without touching published refs.

- [X] T018 [US4] Add a recovery rehearsal in `code/tools/tests/test_publication.py` comparing recorded head, published SHA inventory, matching and mismatched final trees, head drift and fresh verification against fixture-only histories (FR-014, SC-004).
- [X] T019 [P] [US4] Document `Package origin recovery` in `docs/security.md`: stop publication, record exact head and published SHAs, require maintainer coordination, reject drift or tree mismatch and verify from fresh complete history. No automatic rewrite, blanket exception or force push (FR-014, SC-004).
- [X] T020 [P] [US4] Add the [approved flow](plan.md#summary), entry-point matrix and local/shallow/candidate/all-ref limitations to `docs/development-setup.md`; explain separate reporting and link recovery from `docs/testing.md` (FR-013).

## Phase 7: Cross-cutting verification

- [X] T021 Run `code/tools/scripts/verify_docs.py` and the [quickstart](quickstart.md) on both supported platforms. Verify real hosted checkpoint hook execution without publishing synthetic content, full candidate and separate all-ref outcomes, existing locked checks and unchanged audited locks. Record sanitized evidence and any blockers in `specs/227-package-origin-guard/quickstart.md` (FR-001–FR-015, SC-001–SC-005).

## Dependencies and implementation strategy

T001 → T002 → T003 precede the stories. Deliver US1 first as the local MVP.
US2 can then be verified independently; US3 reuses US1's history reader.
Complete US4 against the final interfaces before T021. All stories are
required to ship. Run each story's tests before its implementation and
repeat after integration. Parallel pairs in distinct files: US1 T004/T005,
US2 T009/T010, US3 T014/T015, US4 T019/T020 after T018.

## Phase 8: Convergence

- [X] T022 **CRITICAL** Verify a fresh hosted in-process journey and required `Project checks` result after the `WebSocketDisconnect` in run 49927559246. Record the tested SHA and sanitized results in `quickstart.md`. If it recurs, investigate whether #227 caused it and escalate unrelated failures rather than weakening mandatory checks or changing unrelated application behavior per Constitution IX, T021 (partial).
- [ ] T023 Add failing disposable Git regressions in `code/tools/tests/test_publication.py` for an unrelated ref with an origin only in a merge resolution or binary blob and a clean final tree. Supplement `check --require-complete` in `code/tools/scripts/check_publication.py` to reject those histories without replacing the existing full guard, disclosing content or changing the isolated clean candidate verdict per FR-004, FR-010, SC-005 (partial).
