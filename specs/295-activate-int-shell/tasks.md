# Tasks: Preview Console v2 in int

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each behavior commit. Keep the reviewed `int` values
untouched. Record observations in ledger history or the PR, never here.

## Phase 1: Setup — one image

- [X] T001 Package clean legacy and v2 exports (FR-001, FR-005). First extend `code/tools/tests/test_management_image.py` and `code/management/tests/unit/test_start.py` for both route inventories, missing/mixed content, label-free files and compressed origin rewriting. In `code/management/Dockerfile` and `code/management/management_app/{management_app,start}.py` implement [export isolation](contracts/release.md) with build-only registry selection, private manifests and only legacy mounted by default. Preserve pre-start legacy metadata for offline checks, non-root operation and the audited `build` target. Update `docs/containers.md`.
  Check: `ci.py quick`, `test_images.py` and `audit_dependencies.py --images` (quickstart and CI images job) pass; both exports exist, no inactive files are served and legacy smoke still works.

## Phase 2: Foundation — matched release

- [X] T002 Wire [data-model.md](data-model.md) `application.management_shell` and `application.shell_v2` as one validated release (FR-001–002, FR-006). First extend `code/management/tests/{contract/test_entrypoint,unit/test_live_settings,unit/test_fingerprint}.py`, `code/tools/tests/{test_application_settings_contract,test_validate_environment,test_check_environment}.py` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl`. Implement [selection and review](contracts/release.md) in `code/management/management_app/{settings,start,management_app,live}.py`, `code/infra/terraform/app_environment/{variables,container_apps}.tf` and `code/tools/scripts/{validate_environment,check_environment}.py`. Match the selected tree to the factory registry before readiness. Keep explicit offline `--shell-v2` review and legacy hashes compatible. Update `docs/environments.md` with the separate selector and display inputs.
  Check: quickstart `ci.py quick`, tooling pytest, `validate_environment.py` and `verify_terraform.py check` pass. Require exact management-only projection, unselected upgrades, labels alone, invalid values, non-int and local refusals, display and selector drift, both fingerprint mismatch directions and no changed checked-in defaults.

## Phase 3: US1 — navigate the preview (P1)

- [ ] T003 [US1] Exercise the selected factory with synthetic `INT` settings and existing fake clients in `code/management/tests/integration/test_live_composition.py`; reuse and extend `code/management/tests/browser/test_frame.py` for gaps in FR-003–005. Cover all role combinations and tester-only policy, five destinations and bookmark forms, denial without data, exact login returns, Profile, sign-out, expiry, keyboard focus, themes and narrow header priorities. Check no display data on excluded surfaces and no request, role or fixture switch. Update the existing Mermaid flow in `docs/management-frontend.md` and coverage in `docs/testing.md`.
  Check: `ci.py test` (quickstart) satisfies SC-001 and the synthetic SC-003 journeys including 360 px; `verify_docs.py` (CI native job) resolves links and renders the updated diagram.

## Phase 4: US2 — protect the working release (P1)

- [ ] T004 [US2] In `code/tools/tests/test_management_image.py` run the [quickstart image matrix](quickstart.md) against one image using test-side doubles only. Exercise the packaged startup and factory, not an explicitly injected registry. Verify both active and inactive page, asset, metadata and compressed responses before and after sign-in, including aliases and direct URLs. Test swapped or damaged exports and bad reviews against a still-serving baseline. Reuse `code/management/tests/browser/test_frame.py` rollback coverage to recheck sign-in and routing after restoring the prior combination (FR-001–005).
  Check: `test_images.py` and `ci.py test` (quickstart) satisfy SC-002 with no inactive bytes, settings leaks or partial fallback; remove owned containers even on failure.

## Phase 5: Cross-cutting verification and handoff

- [ ] T005 Document [owner checkpoints](contracts/release.md#handoff) in `docs/runbooks/application-live-mode.md` and link from `docs/environments.md` (FR-006–007). Include the exact review CLI, image and settings checks, previous combination, separate audience authorization, serving revision, SC-003 redacted evidence and whole-release rollback. Flag the linked open activation issue and publisher checks as pre-merge requirements on PR #296; do not deploy or claim live verification.
  Check: `verify_docs.py`, `ci.py check` and `ci.py e2e` (CI native and e2e jobs) pass. Inspect the runbook against FR-007 and confirm the diff has no active environment edits. Require all Project checks, security scans and both independent reviews before merge.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005. US1 demonstrates the signed-in preview;
US2 proves isolation and recovery. Both are required for merge. No parallel
pushes: the stories share the release and browser fixtures. Within US1 compare
roles independently; within US2 use separate containers for each selection.
