# Tasks: Evaluation foundation (#119)

Inputs: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [HTTP contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths start at the repository root.
Implementation requires fresh recorded human approval. It does not authorize
publication, provisioning, activation or live calls. No UI, run execution,
real-data activation, provider dependency or protected runner.

**Scope revision, 2026-12-16.** Checked items record retained work at
[c9164011](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/tasks.md),
not verification of the inactive revision. T050 started the prior corrective work.
The [handoff](research.md#scope-and-downstream-handoff) retires T028,
T031, T049 and the enrichment part of T032 from this checklist. Their
offline history is not acceptance under #252. T033 is **not passed**;
its live qualification moves to #252, not a #119 dependency. Do not
reuse these IDs or count transferred work as complete.
Write failing tests before behavior; include tests with any additional executable
changes. `[P]` means independent within the indicated group after prerequisites.

## Phase 1: Setup

- [X] T001 Scaffold the Python service with uv in `code/evaluation/pyproject.toml`, `code/evaluation/src/evaluation/__init__.py` and `code/evaluation/uv.lock`; match the backend Python, lint, type and pytest settings and review dependency pins (FR-022).
- [X] T002 [P] Define version 1.0.0 schemas with explicit case UTF-8 byte limits, origin variants, endpoints including `POST /drafts/{draftId}/cases`, assertions, ETags, idempotency, refusal bodies, pagination and examples in `code/contracts/evaluation.openapi.json` per `contracts/evaluation.md`; add schema and example validation in `code/evaluation/tests/contract/test_schema.py` (FR-009–010, FR-021).
- [X] T003 [P] Add isolated identity, fake clock, Cosmos, Blob and audit fixtures with failure injection in `code/evaluation/tests/conftest.py` and `code/evaluation/tests/doubles.py`.
- [X] T004 Test project discovery in `code/tools/tests/test_evaluation_project.py` and include evaluation in `code/tools/scripts/ci.py`, `code/tools/scripts/check_publication.py` and `code/tools/scripts/audit_dependencies.py` for prepare, check, test, lock and dependency scans (FR-022).

## Phase 2: Shared foundation

- [X] T005 [P] Test identity verification, expired and replayed assertions, app-only denial, owner isolation, real-off default, combined roles and non-echoing validation in `code/evaluation/tests/unit/test_policy.py` (FR-010, FR-013–016, FR-026, FR-028).
- [X] T006 [P] Test concurrent saves, quotas, draft conflicts, stale reads, retry after unknown commit, staging failure, reclamation and audit replay in `code/evaluation/tests/integration/test_publication.py` (FR-006–009, FR-018–019, FR-027).
- [X] T007 [P] Test correlation, alert signals, dependency failures and exclusion of sentinel content across logs, traces, errors and audit in `code/evaluation/tests/integration/test_observability.py` (FR-019, FR-024, FR-026).
- [X] T008 Implement settings, signed request verification and default-deny policy in `code/evaluation/src/evaluation/settings.py` and `code/evaluation/src/evaluation/policy.py`; enforce `data-model.md` `Asset.policy` on every operation (T005).
- [X] T009 Add strict UTF-8, name, byte-limit and fixed-path error mapping, health probes and service composition in `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/validation.py` (T005, T007).
- [X] T010 Implement durable event intents, unique audit projection, safe structured telemetry and dependency metrics in `code/evaluation/src/evaluation/audit.py` and `code/evaluation/src/evaluation/observability.py` per `data-model.md` visibility and recovery (T006–T007).
- [X] T011 Implement conditional Cosmos publication, fenced cleanup, quotas, idempotency and immutable pin reads in `code/evaluation/src/evaluation/store.py` per `data-model.md` `Asset.id`, `Asset.version`, `Asset.latest`, `Asset.etag`, `Tombstone.id`, `Tombstone.version`, `Tombstone.deletedAt`, `Tombstone.counts` (T006, T010).
- [X] T012 Implement common create, version, latest, delete, immutable-edit refusal and draft routes in `code/evaluation/src/evaluation/assets.py` and `code/evaluation/src/evaluation/drafts.py` per `data-model.md` `Draft.owner`, `Draft.kind`, `Draft.assetId`, `Draft.baseVersion`, `Draft.baseEtag`, `Draft.etag`, `Draft.changes`, `Draft.staging`; test all kinds in `code/evaluation/tests/contract/test_assets.py` (T008–T011).

Checkpoint: no domain route can bypass authorization, conditional publication or audit.

## Phase 3: US1 — Versioned simulated callers (P1, MVP)

**Test independently:** publish three versions using a fixture judge, read the original,
resume a private draft and race two saves. Only one wins (SC-001–003, SC-011, SC-016).

- [X] T013 [P] [US1] Add limits, hostile text, origin and pinned-judge tests in `code/evaluation/tests/unit/test_callers.py` (FR-001, FR-009–010, FR-026, FR-028).
- [X] T014 [P] [US1] Test the caller lifecycle, stale and cross-owner drafts, sign-out, discard, delete and tombstones in `code/evaluation/tests/contract/test_callers.py` (FR-006–008, FR-027).
- [X] T015 [US1] Implement caller schemas in `code/evaluation/src/evaluation/callers.py` per `data-model.md` `Caller.name`, `Caller.summary`, `Caller.channelPlan`, `Caller.instructions`, `Caller.persona`, `Caller.minutes`, `Caller.turns`, `Caller.criteria`, `Caller.judges`, `Caller.reviewState`.
- [X] T016 [US1] Bind caller routes, review-state policy and exact judge references to shared storage in `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/callers.py`; verify no tool or conversation dispatch (FR-028–029).

## Phase 4: US2 — Dataset versions and media (P1)

**Test independently:** save a mixed dataset, carry forward audio, remove one
version then the last reference. Verify bytes, counts and atomic rejection
(SC-001–003, SC-006, SC-010–013, SC-016). Use synthetic fixtures only.

- [X] T017 [P] [US2] Test owner-only case allocation and replay, stale ETags, unknown scenario codes and target IDs including draft promotion, text/audio unions, incomplete publication and resubmission, draft staging and hostile WAV, encoding, paths and lengths in `code/evaluation/tests/contract/test_datasets.py`. Exercise multibyte case names and results one byte below, at and above each limit on draft writes and publication with full turns or transcript. Assert exact round trips, independent limits, atomic `422 limit_exceeded` with field path, no echo or truncation (FR-002–003, FR-006, FR-009–011, FR-026).
- [X] T018 [P] [US2] Test maximal manifests, one-version batch edits, unchanged audio sharing, stream failure, interrupted promotion and deletion races in `code/evaluation/tests/integration/test_media.py` (FR-006, FR-012, FR-015, FR-018, FR-027).
- [X] T019 [US2] Define all three origin variants, enforce independent UTF-8 byte limits on supplied draft fields and at publication, and validate scenario codes and typed target IDs against reviewed reference sets at save, including draft promotion, in `code/evaluation/src/evaluation/datasets.py` per `data-model.md` `Dataset.name`, `Dataset.source`, `Dataset.classification`, `Dataset.use`, `Dataset.cases`, `Case.id`, `Case.origin`, `Case.scenarioTag`, `Case.channel`, `Case.expectedTarget`, `Case.name`, `Case.expectedResult`, `Case.turns`, `Case.transcript`.
- [X] T020 [US2] Implement bounded WAV validation, draft staging, private Blob promotion and authorized PCM serving in `code/evaluation/src/evaluation/media.py` per `data-model.md` `Case.duration`, `Case.audioRef`, `Case.firstStoredAt` and `contracts/evaluation.md`.
- [X] T021 [US2] Wire dataset, draft case and audio routes, immutable manifests, copy provenance, reference-aware discard and deletion in `code/evaluation/src/evaluation/datasets.py` and `code/evaluation/src/evaluation/api.py`. Allocate `Case.id` per `data-model.md` via idempotent draft POST with `If-Match`, returning ID and updated ETag before staging; check completeness at publication.

## Phase 5: US3 — Versioned judges (P1)

**Test independently:** save all types, change a rubric and retrieve both versions;
reject out-of-range thresholds and wrong model references (SC-001–003, SC-010–011).

- [X] T022 [P] [US3] Test scales, gating boundaries, byte limits, inputs, hostile rubrics and pinned models in `code/evaluation/tests/unit/test_judges.py` (FR-004, FR-009–010, FR-026).
- [X] T023 [P] [US3] Exercise drafts, immutable judge routes, scope, caller pins and deleted references in `code/evaluation/tests/contract/test_judges.py` (FR-006–008, FR-027).
- [X] T024 [US3] Implement `code/evaluation/src/evaluation/judges.py` per `data-model.md` `Judge.name`, `Judge.type`, `Judge.scale`, `Judge.rubric`, `Judge.model`, `Judge.inputs`, `Judge.scope`, `Judge.channels`, `Judge.gating`, `Judge.gateThreshold`, `Judge.unsureToHuman`.
- [X] T025 [US3] Bind judge routes to version storage in `code/evaluation/src/evaluation/api.py` and verify caller-to-judge references in `code/evaluation/tests/integration/test_judge_pins.py`; no execution or judge provisioning.

## Phase 6: US5 — Personal data, retention and audit (P1)

**Test independently:** with synthetic fixtures and a moved clock prove
unconditional denial, cleanup without reads, exact audit, verified removal
across copies and non-pinnable structured expiry with no AI dependencies
(SC-004–007, SC-009–012, SC-015–016).

- [X] T026 [P] [US5] Test disabled-policy deletion, recorded calls misclassified as non-real, missing or mismatched attestations and downgrade/copy denials in `code/evaluation/tests/contract/test_personal_data.py` (FR-013–017, FR-032).
- [X] T027 [P] [US5] Test source clocks, day-89 cutoff, purge with the primary down, failure escalation, day-90 absence, restart and audit counts in `code/evaluation/tests/integration/test_retention.py` (FR-017–019, FR-027).
- [X] T029 [US5] Enforce recorded calls as real, verify pinned copies or owner attestations binding content, original time and classification, reject unverifiable inputs and audit access in `code/evaluation/src/evaluation/policy.py` and `code/evaluation/src/evaluation/datasets.py` per `data-model.md` `Dataset.classification`, `Case.origin`, `Case.firstStoredAt`, `Case.expiresAt` (T026).
- [X] T030 [US5] Implement durable due-work discovery, idempotent verified deletion shared with the independent scheduled purge, immediate escalation, expiry projections and pin/save refusals in `code/evaluation/src/evaluation/retention.py` and `code/evaluation/src/evaluation/drafts.py` per `data-model.md` `Case.expiresAt`; retain no draft originals (T027).
- [X] T032 [US5] Retained slice only: connect restartable retention scheduling to `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/maintenance.py` with independent purge coverage in `code/evaluation/tests/integration/test_maintenance.py`. Separation from enrichment remains open below.

### After renewed approval: restore the foundation boundary

- [X] T050 [P] [US5] Add failing role, stale-setting, replay and provenance tests in `code/evaluation/tests/unit/test_policy.py`, `code/evaluation/tests/contract/test_personal_data.py`, `test_callers.py` and `test_datasets.py` in that contract directory. Cover all role combinations, recordings, mislabelling, historical and draft access, copies, staging, promotion and deletion/discard without reading or persisting restricted payloads. Assert exact audit and eligible non-personal success (FR-013–019, FR-028, FR-032).
- [X] T051 [P] [US5] In `code/evaluation/tests/conftest.py` and `code/evaluation/tests/doubles.py` seed synthetic restricted states directly without an enablement switch. Adapt `code/evaluation/tests/integration/test_retention.py`, `test_maintenance.py` and `test_observability.py` in that directory. Prove structured-only expiry, purge deadlines under outage across shared versions, copies, legacy results and drafts, recovery without duplicate audit or resurrection, no provider calls and no leaked text (FR-017–019, FR-024, FR-027).
- [X] T052 [US5] First reject checked text/status and extra fields in `code/evaluation/tests/contract/test_schema.py`; align unreleased `code/contracts/evaluation.openapi.json` and `code/contracts/README.md` with `contracts/evaluation.md`. Remove Checked/CheckedField and active/expired checked outputs; keep judge references, structured expiry, fixed denials and availability (FR-004, FR-014–017, FR-021, FR-027).
- [X] T053 [US5] Remove the real-data switch and grant bypasses from `code/evaluation/src/evaluation/settings.py` and `policy.py`. Enforce rejection before payload use across `store.py`, `assets.py`, `callers.py`, `drafts.py`, `datasets.py`, `cases.py` and `media.py` in that package, preserving owner discard and editor deletion by ID. Recheck provenance and policy on retries and history per `data-model.md` `Asset.policy`, `Dataset.source`, `Dataset.classification`, `Case.origin`, `Case.firstStoredAt` (T050–T052).
- [X] T054 [US5] Split T032: remove processor injection, scheduling and check events from `code/evaluation/src/evaluation/api.py`, `maintenance.py`, `retention.py`, `audit.py`, `observability.py` and `store.py` in that package. Keep restartable primary and independently callable purge, durable cleanup of legacy state without dispatch or content reads, and metadata-only auditing. Project only `data-model.md` `Case.id`, `Case.scenarioTag`, `Case.channel`, `Case.duration`, `Case.expectedTarget`, `Case.expiresAt` on expiry. Reject pins and carry-forward; exercise T051 under clock advance and stalled primary (FR-017–019, FR-024, FR-027, FR-029).
- [X] T055 [US5] Retire T028/T031/T049 together: remove `code/evaluation/src/evaluation/deidentification.py`, `code/evaluation/tests/evaluation/v1.json`, `code/evaluation/tests/unit/test_deidentification.py` and model-only doubles/dependencies in `code/evaluation/tests/doubles.py`, `code/evaluation/pyproject.toml` and `code/evaluation/uv.lock`. Preserve maximum-size, hostile text and storage tests. Replace the synthetic stage and fixture allowlist in `code/evaluation/Dockerfile` and `code/evaluation/.dockerignore` with locked application packaging. First update `code/tools/tests/test_image_scans.py` and `test_static_checks.py` alongside it, then retarget `code/tools/scripts/test_images.py` and `audit_dependencies.py` there to the actual app image; retain hardening, lock audits and scans, reject model artifacts or boot-time AI calls. Correct `docs/containers.md` and `docs/testing.md` (FR-022–024, FR-026, FR-029).

## Phase 7: US4 — Human ratings (P2)

**Test independently:** rate a case, correct it and read both; reject scale and
permission mismatches with one event per attempt (SC-003, SC-005, SC-017).

- [X] T034 [P] [US4] Test scale and correction invariants in `code/evaluation/tests/unit/test_ratings.py` (FR-005).
- [X] T035 [P] [US4] Test editor/tester access to eligible targets and denial of reader-only, unresolved and real targets even with combined grants, including corrections, reads, counts, trusted run-item doubles and exact audit in `code/evaluation/tests/contract/test_ratings.py` (FR-013–014, FR-016, FR-019, SC-017).
- [X] T036 [US4] Implement `code/evaluation/src/evaluation/ratings.py` per `data-model.md` `Rating.id`, `Rating.rater`, `Rating.time`, `Rating.judgeId`, `Rating.judgeVersion`, `Rating.criterion`, `Rating.target`, `Rating.verdict`, `Rating.score`, `Rating.supersedes`.
- [X] T037 [US4] Persist and expose rating chains in `code/evaluation/src/evaluation/store.py` and `code/evaluation/src/evaluation/api.py`; test concurrent corrections and fail-closed unresolved targets in `code/evaluation/tests/integration/test_ratings.py`.

## Phase 8: US6 — Tester visibility and management consumption (P2)

**Test independently:** page as tester, verify visible counts and full permitted
content, deny draft and asset mutations and exclude protected records (SC-007–008).

- [X] T038 [P] [US6] Test role-filtered pages, counts, cursor boundaries, protected references and full caller/judge reads in `code/evaluation/tests/contract/test_lists.py` (FR-013–014, FR-020).
- [X] T039 [P] [US6] Test every client operation including idempotent case allocation and returned ID/ETag use before upload, signed human context, errors, no-content handling and contract drift in `code/management/tests/contract/test_evaluation.py` against `code/contracts/evaluation.openapi.json` (FR-021–022, FR-024).
- [X] T040 [US6] Implement all list filters, counts and bounded cursors in `code/evaluation/src/evaluation/lists.py` and `code/evaluation/src/evaluation/api.py`; compare provider routes and schemas to the contract in `code/evaluation/tests/contract/test_provider.py` (FR-009, FR-020–021).
- [X] T041 [US6] Implement the server-only adapter in `code/management/management_app/adapters/evaluation.py`, configure signing and endpoint in `code/management/management_app/settings.py` and `code/management/management_app/composition.py`; exercise both services in `code/e2e/tests/test_evaluation.py` without UI, runtime or model access. Reject real sources, expose no enablement option and enforce filtered counts and availability (FR-014, FR-016, FR-021–022).

## Phase 9: Infrastructure, delivery and documentation

- [X] T042 [P] Test preview, idempotence, explicit designated user and absence of default reader grants in `code/infra/scripts/identity/tests/Evaluation.Tests.ps1`, then extend `code/infra/scripts/identity/Initialize-Identity.ps1` and record directory owner and rollback in `docs/runbooks/terraform-delivery.md` (FR-030).
- [X] T043 [P] Test the application plan with no provider outputs or AI configuration in `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl` and `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl`. Assert regional private stores, identities, no keys/public endpoints, backup exclusions, lifecycle, independent purge, alerts, no inference or CI data grants and no real enablement (FR-016–017, FR-022–024, SC-009).
- [X] T044 [P] Finish application entry points in `code/evaluation/src/evaluation/main.py` and `code/evaluation/Dockerfile` for the internal API and separate purge invocation. First test startup, shutdown, required storage and signing configuration, probes, isolation, no provider/network dependency for offline smoke and purge restart in `code/evaluation/tests/integration/test_startup.py` and `code/tools/scripts/test_images.py`; verify both modes in the scanned T055 image (FR-017, FR-022–024).
- [X] T045 Implement scoped Cosmos containers in `code/infra/terraform/modules/data-store/main.tf` and `code/infra/terraform/app_environment/data_store.tf`; add regional private Blob storage for text and audio, tagging, lifecycle and backup restrictions in `code/infra/terraform/modules/evaluation-storage/main.tf` (T043, FR-012, FR-017, FR-023, SC-009).
- [X] T046 Compose private endpoints, DNS, distinct app and purge identities, scoped storage RBAC, signing references, internal app, independent five-minute purge job and alerts in `code/infra/terraform/app_environment/evaluation.tf`, `container_apps.tf`, `monitoring.tf` and `variables.tf` there. Verify locked Terraform providers, regional application sizing, Sweden Central and private-only inputs in `code/infra/environments/int/int.tfvars.json` and `code/tools/scripts/validate_environment.py`. No model resources, AI grants or protected workflow inputs (FR-016–017, FR-023–024).
- [X] T047 Document ownership and all three diagrams in `docs/architecture.md`, classification, refusal and residency in `docs/security.md`, role restrictions in `docs/configuration-guide.md`, application settings in `docs/environments.md`, migration in `code/contracts/README.md` and setup in `docs/development-setup.md` (FR-025).
- [X] T048 Document thresholds, owners, plan review, deletion evidence, outage recovery, deployment and rollback in `docs/runbooks/evaluation.md` and procedures in `docs/testing.md`. Run the offline [validation guide](quickstart.md) for service, client, images, contracts, documentation, Terraform and identity tests with no AI bindings; verify synthetic purge, audit, storage and independence. Record separately authorized release checks for private connectivity, throughput, recovery and reviewed Terraform plan; do not provision or run live operations here (FR-016–019, FR-021–025, SC-004–009, SC-012, SC-015).

## Dependencies and execution order

Setup → shared foundation → US1, US2 and US3 → US5 after US2 →
US4 after US3 and US5 → US6 after all API operations → delivery verification.
Use fixture references for isolated stories; serialize edits to shared routers.
After renewed approval, T050/T051 may run together. T052 precedes T053,
then T054 and T055. These corrections supersede prior conditional grants
and model test assumptions, including T002–005, T008, T021 and T026–032.
Complete US5 before T034/T035; implement T036 then T037. T038/T039
precede T040 then T041. T042–T044 may run together after US6; T045
requires T043. T046 requires T042–T045; T047 and T048 closed the original
delivery phase, not Phase 10. No dependency on #192, #193, #252 or model
evidence. All applicable operational evidence is still required under #273.
AI-specific parts of T043–T048 are mapped in the handoff, not waived.

## Parallel examples and implementation strategy

After T001 run T002/T003 together; after setup run T005–T007 together.
Story test groups use separate files: US1 T013/T014, US2 T017/T018,
US3 T022/T023, US5 T050/T051, US4 T034/T035 and US6 T038/T039.
Start with the US1 synthetic caller slice as the internal MVP. Validate each
subsequent phase against its independent test before integrating. No partial
slice is permission to process real recordings or release without all gates.

## Phase 10: Convergence

**Proposed, blocked on the [combined decision](questions.md#q1-purge-only-access-boundary).**
T056–T061 remain open. No permission to exercise a live path. Checked
T042–T048 describe the prior scope, not evidence of inactivity. Preserve
their safety checks; T062 replaces the former default storage expectation.
Stable IDs, execution in file order. Write tests first and ship each change
with its passing companion checks, validation rules and affected docs.

- [ ] T062 [US5] Gate the entire foundation before changing cleanup. In `code/infra/environments/int/int.tfvars.json` remove the default block; in `code/infra/terraform/app_environment/` reconcile `variables.tf`, `evaluation.tf`, `data_store.tf`, `container_apps.tf`, `monitoring.tf`, `outputs.tf` and `tests/evaluation.tftest.hcl` with the [inactive boundary](plan.md#inactive-delivery-boundary). In `code/infra/terraform/modules/data-store/` gate evaluation containers, role definitions and assignments in `main.tf` and `variables.tf` with matching `tests/data_store.tftest.hcl`. Keep all deployed roots disconnected, no hidden test override. Verify baseline and unsafe prior-state refusal, independent #193 settings and no new effects per SC-018. Update `code/tools/scripts/validate_environment.py`, `code/tools/tests/test_validate_environment.py`, `test_cosmos_contract.py` and `test_application_settings_contract.py` in that test directory together, using explicit fixtures instead of assuming `int` has evaluation settings. Gate `code/infra/scripts/identity/Initialize-Identity.ps1` with fake CLI tests in `tests/Evaluation.Tests.ps1` there. Keep `code/management/management_app/settings.py`, `live.py`, `composition.py` and `fingerprint.py` inert under old, absent or invalid inputs; check `code/management/tests/contract/test_evaluation.py`. Update `docs/environments.md`, `docs/configuration-guide.md` and module READMEs with these defaults. No shared workflow or synthetic-runner changes (FR-023/030/034).
- [ ] T063 [US5] After T062, test the isolated future topology and old/new inventory fixtures in `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl`, `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl`, `code/infra/terraform/modules/evaluation-storage/tests/storage.tftest.hcl` and `code/evaluation/tests/doubles.py`. Model only the proposed access matrix, with negative permissions and migration/rollback fixtures. Preserve the current denial reproducer and never connect new grants to deployed roots. Test that the base remains unchanged and an unsafe transition blocks, not destroys. Keep application-only contracts and module READMEs aligned in the same change (FR-034/035, SC-018/019).
- [ ] T056 [US5] CRITICAL After T063, implement [Option A](plan.md#option-a-independent-cleanup-without-content-authority) only in the inactive increment. First extend `code/evaluation/tests/integration/test_startup.py` with permission-aware success and forbidden operations alongside existing denials. Split cleanup chunks and receipts in `code/evaluation/src/evaluation/` (`main.py`, `store.py`, `manifests.py`, `retention.py`, `media.py`, `audit.py`), preserving control commits, immutable bodies, original membership, ratings and append-only audit. Align dormant `code/infra/terraform/app_environment/evaluation.tf`, `code/infra/terraform/modules/data-store/main.tf`, `code/infra/terraform/modules/evaluation-storage/main.tf` and their native tests, `code/tools/tests/test_cosmos_contract.py` and `docs/runbooks/evaluation.md`. Use dedicated restricted tag scope and conditional cleanup replacement, no general records mutation, content grants or bypass. Prove independent physical and reference cleanup, failure alerts, durable retries and no false heartbeat with API down. Stop on any wider access requirement or uncertain isolation (FR-017–019, FR-023, FR-035; SC-012/019).
- [ ] T057 Inject a failed whole-asset deletion sweep in `code/evaluation/tests/integration/test_maintenance.py`. Propagate unsuccessful `_sweep` results from `Store.recover` to `purge` so failed cleanup raises the purge alert, suppresses the healthy heartbeat and retries durably without duplicate audit (FR-017/018/024, SC-012; partial).
- [ ] T058 Exercise internal version resolution through `code/evaluation/src/evaluation/store.py` with mixed deadlines and stalled maintenance. Connect `retention.projection` to the actual manifest and effective policy; verify next expiry, all expired IDs and times, fixed reason and non-pinnability before and after cleanup. Keep restricted public reads and carry-forward denied (FR-014/017/027, US5 scenario 9, SC-015; partial).
- [ ] T059 Test sign-out and owner resume with staged text exceeding the management client's 4 MB response ceiling. Bound draft retrieval in `code/evaluation/src/evaluation/store.py` and `code/management/management_app/adapters/evaluation.py` per `contracts/evaluation.md`. Ship `code/contracts/evaluation.openapi.json`, provider and management contract tests, route changes and interface documentation together. Verify all 2,000 cases can be recovered without truncation, stale/cross-owner disclosure or unbounded buffering (FR-006/009/021, SC-016; partial).
- [ ] T060 Test trusted non-personal source attestations through isolated host startup, not just injected settings. Connect optional reviewed source-owner issuers and verification keys to `trust()` in `code/evaluation/src/evaluation/main.py` and dormant application configuration only. Include `code/evaluation/tests/integration/test_startup.py`, corresponding `code/tools/scripts/validate_environment.py` checks, their tests and `docs/environments.md` together. Prove no live trust or fallback, refusal of shared keys, unknown or restricted sources and unchanged operation with no owners configured (FR-016/017/034, T029; partial).
- [ ] T061 Test eligible pinned copies from 99 distinct source datasets in one publication using a Cosmos double enforcing the 100-operation batch ceiling. Bound source fencing and the final control transaction in `code/evaluation/src/evaluation/store.py` while preserving policy checks, conflict handling, one visible version and exactly-once audit (FR-006/008/009/017, SC-001; partial).
- [ ] T064 After T056–T063, verify every row of the [proof matrix](quickstart.md#inactive-increment-proof-matrix) against the current base, configuration, upgrade, rollback and combined application fixtures. Recheck `docs/architecture.md`, `docs/security.md`, `docs/environments.md` and `docs/runbooks/evaluation.md` against the final graph. Keep release checks pending under #273. Require independent reviews and all original CI gates; block merge on missing proof, unresolved findings, unintended effects or a closing association that would close #119 (FR-025/034/035, SC-018/019).

**Per-change checks:** T062 covers FR-034 and SC-018. T063/T056 cover
FR-035 and SC-019. T062/T063/T056 run the applicable mock Terraform,
fake identity and configuration tests; T056–T061 run the affected unit,
contract and integration suites, including client and end-to-end checks
where applicable. Use [the validation commands and observable outcomes](quickstart.md)
for every affected surface, including documentation and image isolation.
Before each push ensure required companion changes are present, no widened
authority and no enabled root. Record results only in ledger history or PR
evidence. No parallel work on the same files or cross-PR changes.
