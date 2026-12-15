# Tasks: int copy runbook and Buildx preflight

**Input:** [Spec](spec.md), [plan](plan.md), [research](research.md), [session model](data-model.md),
[CLI contract](contracts/copy-cli.md) and [validation guide](quickstart.md). Paths below are repository-relative.
Start only after recorded approval. Use existing tools tests; never perform a live copy.

## Phase 1: Setup — reproduce the reported bug

- [X] T001 Add failing `test_int_copy_*` regressions in `code/tools/tests/test_static_checks.py` scoped to the one-time copy section of `docs/runbooks/image-publishing.md`: require the mirror bootstrap before a no-sync preview and a temporary-session Buildx check before preview. Confirm the current locked-only commands and missing check fail independently.

## Phase 2: Foundation — protect the existing copy behavior

- [ ] T002 Adapt the `Registry` double in `code/tools/tests/test_copy_int_images.py` to handle the exact version command separately from image operations. Preserve the four-inspection ordering assertion, make verification failure depend on the actual copy rather than probe-inclusive command count, and make the source failure stub fail only inspection. Run the existing suite and confirm it still exercises each original failure.

## Phase 3: US1 — mirror and public commands (P1)

**Goal and independent test:** A prepared mirror uses the lock without resyncing. Check both command
pairs and the CLI help against the contract, without accessing a registry.

- [ ] T003 [US1] Extend the `int_copy` tests in `code/tools/tests/test_static_checks.py` for both preview/apply pairs, the ignored feed-file prerequisite, CI/public qualification, no package pins or unlocked alternatives, and matching script usage (FR-001, FR-002, FR-007; SC-002).
- [ ] T004 [P] [US1] Document `Tools.invocation` from [data-model.md](data-model.md#tools-environment) in `docs/runbooks/image-publishing.md`: link feed setup, give the no-project `ci.py prepare` bootstrap, platform limits and stop conditions, then the two command pairs. Keep real apply gated on preview, rights and exclusive control.
- [ ] T005 [P] [US1] Update the usage docstring in `code/tools/scripts/copy_int_images.py` with both environments and the canonical runbook reference. Verify `--help` needs no Docker or registry and rerun the US1 tests.

## Phase 4: US2 — temporary sign-in (P1)

**Goal and independent test:** In both shell recipes the original context and Buildx remain available,
and the signed session is removed on success or failure. Check the session contract before any live use.

- [ ] T006 [US2] Add failing `int_copy` tests in `code/tools/tests/test_static_checks.py` scoped to the PowerShell and Bash instructions: context and plugin preservation, storage selection and fallback prevention, shared sign-out warning, Buildx check and recovery before preview, logout and safe cleanup on failure (FR-003, FR-004).
- [ ] T007 [US2] Write the shared session setup and signed steps in `docs/runbooks/image-publishing.md` for Windows, macOS, Linux and WSL using `Session.context`, `Session.mode` and `Session.cleanup` in [data-model.md](data-model.md#temporary-docker-session). Include storage/helper checks, protected input, stop and retry instructions, link-safe teardown and restoration. Rerun US2 tests and both T001 regressions.

## Phase 5: US3 — fail before lookup (P2)

**Goal and independent test:** Simulate missing Docker, a broken plugin and a registry inspection failure
in both modes. Only the former two are unavailable; check exact JSON, exit status and recorded effects.

- [ ] T008 [US3] First add failing parametrized tests in `code/tools/tests/test_copy_int_images.py` for nonzero probe, missing executable and timeout in preview and apply. Assert one bounded probe, no inspect, HTTP or writes, exit 2, fixed JSON and no diagnostic leakage. Prove probe success precedes lookup and inconclusive inspections retain their reason (FR-005, FR-008; SC-003, SC-004).
- [ ] T009 [US3] Implement the [CLI contract](contracts/copy-cli.md) in `code/tools/scripts/copy_int_images.py` with the injected runner inside the existing cleanup boundary. Scope error translation to the version command. Run all copy tests, including skip, conflict, partial failure, verification and retry.

## Phase 6: US4 — anonymous checks and rollback (P2)

**Goal and independent test:** Both final verification and rollback select the same credential-free
procedure, not the same image source. Check the links, rights and digest rules without deploying.

- [ ] T010 [US4] Add failing `int_copy` checks in `code/tools/tests/test_static_checks.py` for both call sites, anonymous helper isolation, both references, digest verification and administrative row consistency with the usage text (FR-006, FR-007; SC-005).
- [ ] T011 [P] [US4] In `docs/runbooks/image-publishing.md` use a fresh anonymous `Session.mode` with `Session.context` and `Session.cleanup` from [data-model.md](data-model.md#temporary-docker-session) for both pulls. Preserve the final clean-engine check, known-good rollback selection, digest comparisons and failure stops. Explain the two script failure reasons and separate the read-only verification from future apply.
- [ ] T012 [P] [US4] Align the `copy_int_images.py` row in `docs/runbooks/terraform-delivery.md` with the canonical runbook, including preparation, temporary Buildx session, owner and read-only versus actual copy rights. Retain the existing link and timing.

## Phase 7: Cross-cutting verification

- [ ] T013 Run the automated checks in `specs/113-fix-int-copy-runbook/quickstart.md`, the tools lint/type checks and documentation verification. Check both runbooks and help together, confirm locks are unchanged and record results in the PR (SC-002–SC-005).
- [ ] T014 Obtain the maintainer's pre-merge PR confirmation for SC-001 per `specs/113-fix-int-copy-runbook/quickstart.md`: mirror preparation, temporary login, Buildx, preview only, logout and cleanup, both credential-free pulls and digest matches. Record the successful comment reference via `gates.py log` in `specs/113-fix-int-copy-runbook/gates.md`. Leave unchecked and request evidence if missing or unsuccessful; no `--apply` rerun.

## Dependencies and delivery

T001 → T002 → US1 → US2 → US4. US3 needs T002 and follows the US1 docstring change in the
same script. All stories → T013 → T014. Within each story run its failing tests before changing behavior.
Use US1 as the first independently testable increment; both P1 stories are needed to unblock the workstation.

Parallel examples once prerequisites pass: T004 and T005 touch different files; US2's shell checks and
US3's stub scenarios can be validated independently. T011 and T012 can use the existing stable copy anchor
in parallel. Serialize edits to the same file and rerun the combined checks after parallel work.
