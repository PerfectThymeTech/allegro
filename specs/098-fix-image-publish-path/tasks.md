---

description: "Tasks for the image path fix"
---

# Tasks: Publish images under the PerfectThymeTech organization

**Input**: Design documents from `specs/098-fix-image-publish-path/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/published-image-reference.md)

**Tests**: Required. This is a bug fix (constitution IX, XII): the first task writes regression tests that fail without the fix.

**Organization**: Tasks are grouped by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 publish, US2 int, US3 docs and examples

## Phase 1: Setup

No new dependencies. The administrator script and tests use existing tooling.

## Phase 2: Foundational

- [X] T001 Write failing regression tests in code/tools/tests/test_verify_published_images.py for the new verifier allow-list, old-path rejection and workflow `IMAGE` (contracts/published-image-reference.md; data-model.md `Image path.owner`, `Image path.repository`, `Image path.image`). For this migration only, verify the int file changes both repositories to the new path while retaining `sha-3d585e3ad303d7553d425da22de721312fb3670e` (FR-005), without permanently pinning live tfvars in CI. Keep standing reference-contract tests accepting a later tag, digest pin and reviewed historical rollback reference.

**Checkpoint**: The regression tests fail on the current code.

## Phase 3: User Story 1 - Images publish again after a merge to main (Priority: P1) 🎯 MVP

**Goal**: Publish Images pushes both images to the organization-owned path (FR-001 to FR-004).

**Independent Test**: The verifier and workflow tests from T001 pass; after merge, both Publish Images jobs succeed (SC-001).

- [X] T002 [P] [US1] Change the allow-list to `ghcr\.io/perfectthymetech/allegro/(runtime|management)` in code/tools/scripts/verify_published_images.py (data-model.md `Image path.registry`, `Image path.owner`, `Image path.repository`, `Image path.image`)
- [X] T003 [P] [US1] Change `env.IMAGE` to `ghcr.io/perfectthymetech/allegro/${{ matrix.image }}` in .github/workflows/images.yml; leave the guard, permissions and steps unchanged (data-model.md `Image path.registry`, `Published image.path`)

**Checkpoint**: Verifier and workflow regression tests pass.

## Phase 4: User Story 2 - int keeps deploying from published images (Priority: P2)

**Goal**: int names images under the new path with the same pinned tag (FR-005).

**Independent Test**: The migration-only comparison from T001 and standing reference-contract tests pass.

- [X] T004 [P] [US2] Change `app_environment.container_apps.runtime.image.repository` and `...management.image.repository` to the new path in code/infra/environments/int/int.tfvars.json; keep both tags unchanged (data-model.md `Published image.path`, `Published image.tag`)

**Checkpoint**: int regression test and environment validation pass.

## Phase 5: User Story 3 - Docs and examples point to the new path (Priority: P3)

**Goal**: No maintained file names the old path except the one-time copy source (FR-006, FR-007, FR-010).

**Independent Test**: The quickstart search finds the old path only where expected (SC-003).

- [X] T005 [P] [US3] Replace the image repositories with the new path in code/infra/terraform/app_environment/tests/composition.tftest.hcl
- [X] T006 [P] [US3] Replace the image repository and expected image reference with the new path in code/infra/terraform/modules/container-app/tests/container_app.tftest.hcl, and the description example in code/infra/terraform/modules/container-app/variables.tf
- [X] T007 [P] [US3] Update the published images section of docs/containers.md: new path, and why it moved from the former owner's account (organization ownership); the images stay public (data-model.md `Published image.visibility`)
- [X] T008 [US3] Update docs/runbooks/image-publishing.md: new addresses and why they moved; document first-publication steps and the one-time copy (data-model.md `Published image.visibility`, `Published image.digest`) (FR-010). The review revision replaces the original manual copy procedure with T013 and T014.
- [X] T009 [US3] Update docs/runbooks/terraform-delivery.md: the renaming section names the new image path and the move to `PerfectThymeTech`, the verify step names the new path, and the administrative steps table lists the one-time copy with its owner and a link to image-publishing.md; leave the federation commands unchanged (FR-009)

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T010 Run `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `... ci.py test`, plus `terraform test` in code/infra/terraform/app_environment and code/infra/terraform/modules/container-app where Terraform is available; fix any failure. After T013 and T014, validate touched tests locally and rely on CI for the full suites.
- [X] T011 Run the quickstart search for `ghcr.io/marvinbuss/caller-ai` and confirm only the expected matches remain (SC-003); confirm the out-of-scope files listed in plan.md are unchanged (FR-008, FR-009)

## Dependencies & Execution Order

- T001 first (tests must fail first).
- T002, T003, T004 depend on T001 and can run in parallel.
- T005 to T007 can run in parallel with each other and with Phase 3 and 4; T008 before T009 (T009 links the new section).
- Repeat T010 and T011 validation after T013 and T014; run the touched tests locally and leave full-suite validation to CI for this revision.

## Parallel Example

```text
After T001: T002, T003, T004, T005, T006, T007 together; then T008, T009; then T010, T011. After T013 and T014, repeat their validation as specified above.
```

## Implementation Strategy

MVP is US1 (T001 to T003): publication works again. US2 and US3 complete the path move in the same pull request, as
the issue requires.

## Phase 7: Convergence

- [X] T012 Restore code/management/reflex.lock/bun.lock to its state on the base branch; a local test run rewrote it and nothing in the spec, plan or tasks calls for changing it per FR-009 and plan: scope (unrequested)

## Phase 8: Review revision

- [X] T013 [US2] Add a preview-by-default, idempotent administrator script in code/tools/scripts/copy_int_images.py and tests in code/tools/tests/test_copy_int_images.py: preflight both images and stop without writes on conflicts or inconclusive lookups, recheck each destination before creation, skip matches, copy by digest preserving manifest format, verify destination digests and anonymous pulls, and stop further writes on failure while safely resuming partial copies (FR-010; data-model.md `Published image.digest`, `Published image.visibility`).
- [X] T014 [US3] Update the image publishing runbook and Terraform delivery administrative steps table for script rights, inputs, preview/apply, output, failure and recovery; require exclusive control of both pinned destination tags throughout the copy, stopping if it cannot be ensured, require anonymous digest-checked pulls before int and record both serving references after deployment (FR-007, FR-010).

## Phase 9: Review convergence

- [X] T015 [US2] Fail closed when the destination tag listing contradicts a missing manifest or Buildx inspection, and test that preview and apply stop before either copy (FR-010; T013).
