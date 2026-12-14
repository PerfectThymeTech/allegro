# Tasks: Evaluation foundation (#119)

Inputs: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [HTTP contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths start at the repository root.
Implementation requires recorded human approval. Separately, **block any
deployment**, including protected CI, until the dated FR-023
[platform-owner evidence](research.md#evidence-by-decision-point) and
[sizing recomputed from verified capacity](research.md#sizing-by-model)
are complete. The maintainer confirmed Luna availability only.
Use Global Standard `gpt-6-luna` (`2026-09-22`) first. Consider
`gpt-6.2-sol` (`2026-11-17`) only through the reviewed T033 quality comparison
and equivalent evidence. No automatic substitution or runtime coupling.
No new screens or execution.
Write failing tests before behavior; include tests with any additional executable
changes. `[P]` means independent within the indicated group after prerequisites.

## Phase 1: Setup

- [X] T001 Scaffold the Python service with uv in `code/evaluation/pyproject.toml`, `code/evaluation/src/evaluation/__init__.py` and `code/evaluation/uv.lock`; match the backend Python, lint, type and pytest settings and review dependency pins (FR-022).
- [X] T002 [P] Define version 1.0.0 schemas with explicit case UTF-8 byte limits, origin variants, endpoints including `POST /drafts/{draftId}/cases`, assertions, ETags, idempotency, refusal bodies, pagination and examples in `code/contracts/evaluation.openapi.json` per `contracts/evaluation.md`; add schema and example validation in `code/evaluation/tests/contract/test_schema.py` (FR-009–010, FR-021).
- [X] T003 [P] Add isolated identity, fake clock, Cosmos, Blob, model and audit fixtures with failure injection in `code/evaluation/tests/conftest.py` and `code/evaluation/tests/doubles.py`.
- [X] T004 Test project discovery in `code/tools/tests/test_evaluation_project.py` and include evaluation in `code/tools/scripts/ci.py`, `code/tools/scripts/check_publication.py` and `code/tools/scripts/audit_dependencies.py` for prepare, check, test, lock and dependency scans (FR-022).

## Phase 2: Shared foundation

- [X] T005 [P] Test identity verification, expired and replayed assertions, app-only denial, owner isolation, real-off default, combined roles and non-echoing validation in `code/evaluation/tests/unit/test_policy.py` (FR-010, FR-013–016, FR-026, FR-028).
- [X] T006 [P] Test concurrent saves, quotas, draft conflicts, stale reads, retry after unknown commit, staging failure, reclamation and audit replay in `code/evaluation/tests/integration/test_publication.py` (FR-006–009, FR-018–019, FR-027).
- [X] T007 [P] Test correlation, alert signals, dependency failures and exclusion of sentinel content across logs, traces, errors and audit in `code/evaluation/tests/integration/test_observability.py` (FR-019, FR-024, FR-026).
- [X] T008 Implement settings, signed request verification and default-deny policy in `code/evaluation/src/evaluation/settings.py` and `code/evaluation/src/evaluation/policy.py`; enforce `data-model.md` `Asset.policy` on every operation (T005).
- [ ] T009 Add strict UTF-8, name, byte-limit and fixed-path error mapping, health probes and service composition in `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/validation.py` (T005, T007).
- [ ] T010 Implement durable event intents, unique audit projection, safe structured telemetry and dependency metrics in `code/evaluation/src/evaluation/audit.py` and `code/evaluation/src/evaluation/observability.py` per `data-model.md` visibility and recovery (T006–T007).
- [ ] T011 Implement conditional Cosmos publication, fenced cleanup, quotas, idempotency and immutable pin reads in `code/evaluation/src/evaluation/store.py` per `data-model.md` `Asset.id`, `Asset.version`, `Asset.latest`, `Asset.etag`, `Tombstone.id`, `Tombstone.version`, `Tombstone.deletedAt`, `Tombstone.counts` (T006, T010).
- [ ] T012 Implement common create, version, latest, delete, immutable-edit refusal and draft routes in `code/evaluation/src/evaluation/assets.py` and `code/evaluation/src/evaluation/drafts.py` per `data-model.md` `Draft.owner`, `Draft.kind`, `Draft.assetId`, `Draft.baseVersion`, `Draft.baseEtag`, `Draft.etag`, `Draft.changes`, `Draft.staging`; test all kinds in `code/evaluation/tests/contract/test_assets.py` (T008–T011).

Checkpoint: no domain route can bypass authorization, conditional publication or audit.

## Phase 3: US1 — Versioned simulated callers (P1, MVP)

**Test independently:** publish three versions using a fixture judge, read the original,
resume a private draft and race two saves. Only one wins (SC-001–003, SC-011, SC-016).

- [ ] T013 [P] [US1] Add limits, hostile text, origin and pinned-judge tests in `code/evaluation/tests/unit/test_callers.py` (FR-001, FR-009–010, FR-026, FR-028).
- [ ] T014 [P] [US1] Test the caller lifecycle, stale and cross-owner drafts, sign-out, discard, delete and tombstones in `code/evaluation/tests/contract/test_callers.py` (FR-006–008, FR-027).
- [ ] T015 [US1] Implement caller schemas in `code/evaluation/src/evaluation/callers.py` per `data-model.md` `Caller.name`, `Caller.summary`, `Caller.channelPlan`, `Caller.instructions`, `Caller.persona`, `Caller.minutes`, `Caller.turns`, `Caller.criteria`, `Caller.judges`, `Caller.reviewState`.
- [ ] T016 [US1] Bind caller routes, review-state policy and exact judge references to shared storage in `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/callers.py`; verify no tool or conversation dispatch (FR-028–029).

## Phase 4: US2 — Dataset versions and media (P1)

**Test independently:** save a mixed dataset, carry forward audio, remove one
version then the last reference. Verify bytes, counts and atomic rejection
(SC-001–003, SC-006, SC-010–013, SC-016). Use synthetic fixtures only.

- [ ] T017 [P] [US2] Test owner-only case allocation and replay, stale ETags, unknown scenario codes and target IDs including draft promotion, text/audio unions, incomplete publication and resubmission, draft staging and hostile WAV, encoding, paths and lengths in `code/evaluation/tests/contract/test_datasets.py`. Exercise multibyte case names and results one byte below, at and above each limit on draft writes and publication with full turns or transcript. Assert exact round trips, independent limits, atomic `422 limit_exceeded` with field path, no echo or truncation (FR-002–003, FR-006, FR-009–011, FR-026).
- [ ] T018 [P] [US2] Test maximal manifests, one-version batch edits, unchanged audio sharing, stream failure, interrupted promotion and deletion races in `code/evaluation/tests/integration/test_media.py` (FR-006, FR-012, FR-015, FR-018, FR-027).
- [ ] T019 [US2] Define all three origin variants, enforce independent UTF-8 byte limits on supplied draft fields and at publication, and validate scenario codes and typed target IDs against reviewed reference sets at save, including draft promotion, in `code/evaluation/src/evaluation/datasets.py` per `data-model.md` `Dataset.name`, `Dataset.source`, `Dataset.classification`, `Dataset.use`, `Dataset.cases`, `Case.id`, `Case.origin`, `Case.scenarioTag`, `Case.channel`, `Case.expectedTarget`, `Case.name`, `Case.expectedResult`, `Case.turns`, `Case.transcript`.
- [ ] T020 [US2] Implement bounded WAV validation, draft staging, private Blob promotion and authorized PCM serving in `code/evaluation/src/evaluation/media.py` per `data-model.md` `Case.duration`, `Case.audioRef`, `Case.firstStoredAt` and `contracts/evaluation.md`.
- [ ] T021 [US2] Wire dataset, draft case and audio routes, immutable manifests, copy provenance, reference-aware discard and deletion in `code/evaluation/src/evaluation/datasets.py` and `code/evaluation/src/evaluation/api.py`. Allocate `Case.id` per `data-model.md` via idempotent draft POST with `If-Match`, returning ID and updated ETag before staging; check completeness at publication. Keep real ingestion off pending removal and recovery evidence.

## Phase 5: US3 — Versioned judges (P1)

**Test independently:** save all types, change a rubric and retrieve both versions;
reject out-of-range thresholds and wrong model references (SC-001–003, SC-010–011).

- [ ] T022 [P] [US3] Test scales, gating boundaries, byte limits, inputs, hostile rubrics and pinned models in `code/evaluation/tests/unit/test_judges.py` (FR-004, FR-009–010, FR-026).
- [ ] T023 [P] [US3] Exercise drafts, immutable judge routes, scope, caller pins and deleted references in `code/evaluation/tests/contract/test_judges.py` (FR-006–008, FR-027).
- [ ] T024 [US3] Implement `code/evaluation/src/evaluation/judges.py` per `data-model.md` `Judge.name`, `Judge.type`, `Judge.scale`, `Judge.rubric`, `Judge.model`, `Judge.inputs`, `Judge.scope`, `Judge.channels`, `Judge.gating`, `Judge.gateThreshold`, `Judge.unsureToHuman`.
- [ ] T025 [US3] Bind judge routes to version storage in `code/evaluation/src/evaluation/api.py` and verify caller-to-judge references in `code/evaluation/tests/integration/test_judge_pins.py`; no execution or judge provisioning.

## Phase 6: US5 — Personal data, retention and audit (P1)

**Test independently:** with a moved clock and synthetic identifiers, prove default
denial, authorized and denied audit, removal across copies, partial field survival
and blocked pins even when inference fails (SC-004–007, SC-009–012, SC-014–016).

- [ ] T026 [P] [US5] Test real-data roles, disabled-environment deletion, recorded calls misclassified as non-real, each origin and missing or mismatched attestation bindings, classification raises and downgrade/copy denials across history, drafts and staging in `code/evaluation/tests/contract/test_personal_data.py` (FR-013–017, FR-032).
- [ ] T027 [P] [US5] Test source clocks, day-89 read cutoff, independent scheduled purge with the primary down, immediate failure escalation, verified day-90 absence, restart, late replies and exact audit counts in `code/evaluation/tests/integration/test_retention.py` (FR-017–019, FR-027).
- [ ] T028 [P] [US5] Version synthetic English chats and transcripts with simultaneous maximum-size name, result and conversation fixtures per [sizing](research.md#sizing-by-model), expected field decisions, required/forbidden facts, clean controls, each identifier category and injection cases in `code/evaluation/tests/evaluation/v1.json`. Test serialized token and Language bounds, logging opt-out, remaining lifetime, independent checks, malformed output, mixed/unsupported languages and no second model on failure or throttling in `code/evaluation/tests/unit/test_deidentification.py` (FR-009, FR-023, FR-026, FR-028–029, FR-031, FR-033).
- [ ] T029 [US5] Enforce recorded calls as real, verify pinned copies or owner attestations binding content, original time and classification, reject unverifiable inputs and audit access in `code/evaluation/src/evaluation/policy.py` and `code/evaluation/src/evaluation/datasets.py` per `data-model.md` `Dataset.classification`, `Case.origin`, `Case.firstStoredAt`, `Case.expiresAt` (T026).
- [ ] T030 [US5] Implement durable due-work discovery, idempotent verified deletion shared with the independent scheduled purge, immediate escalation, expiry projections and pin/save refusals in `code/evaluation/src/evaluation/retention.py` and `code/evaluation/src/evaluation/drafts.py` per `data-model.md` `Case.expiresAt`; retain no draft originals (T027).
- [ ] T031 [US5] Implement the fixed prompt, bounded stateless Azure OpenAI v1 inference on one pinned Global Standard deployment (Luna first, no fallback), remaining-lifetime checks, disabled storage, independent English Azure AI Language detection and PII with logging opt-out and deterministic local rules in `code/evaluation/src/evaluation/deidentification.py` per `data-model.md` `Checked.name`, `Checked.expectedResult`, `Checked.summary`, `Checked.status` (T028).
- [ ] T032 [US5] Connect restartable, fenced enrichment and independent retention scheduling to `code/evaluation/src/evaluation/api.py` and `code/evaluation/src/evaluation/maintenance.py`; verify nonblocking saves, per-field audit and backlog/late alerts in `code/evaluation/tests/integration/test_maintenance.py` (FR-019, FR-024, FR-031).
- [ ] T033 [US5] After the separate protected CI prerequisite below, add `code/evaluation/tests/evaluation/test_release.py` for live pinned inference and independent checks on the exact reviewed revision. Require zero kept identifiers, expected safe fields, faithful outcomes and summaries, and no missing results or regression. Only for demonstrated Luna quality insufficiency compare Sol under identical conditions per [quality comparison](research.md#quality-comparison); record content-free PR results and require reviewed evidence before a switch (FR-033, SC-014).

## Phase 7: US4 — Human ratings (P2)

**Test independently:** rate a case, correct it and read both; reject scale and
permission mismatches with one event per attempt (SC-003, SC-005, SC-017).

- [ ] T034 [P] [US4] Test scale and correction invariants in `code/evaluation/tests/unit/test_ratings.py` (FR-005).
- [ ] T035 [P] [US4] Test editor/tester, reader-only and denied rating scenarios including trusted run-item doubles in `code/evaluation/tests/contract/test_ratings.py` (FR-013–014, FR-019).
- [ ] T036 [US4] Implement `code/evaluation/src/evaluation/ratings.py` per `data-model.md` `Rating.id`, `Rating.rater`, `Rating.time`, `Rating.judgeId`, `Rating.judgeVersion`, `Rating.criterion`, `Rating.target`, `Rating.verdict`, `Rating.score`, `Rating.supersedes`.
- [ ] T037 [US4] Persist and expose rating chains in `code/evaluation/src/evaluation/store.py` and `code/evaluation/src/evaluation/api.py`; test concurrent corrections and fail-closed unresolved targets in `code/evaluation/tests/integration/test_ratings.py`.

## Phase 8: US6 — Tester visibility and management consumption (P2)

**Test independently:** page as tester, verify visible counts and full permitted
content, deny draft and asset mutations and exclude protected records (SC-007–008).

- [ ] T038 [P] [US6] Test role-filtered pages, counts, cursor boundaries, protected references and full caller/judge reads in `code/evaluation/tests/contract/test_lists.py` (FR-013–014, FR-020).
- [ ] T039 [P] [US6] Test every client operation including idempotent case allocation and returned ID/ETag use before upload, signed human context, errors, no-content handling and contract drift in `code/management/tests/contract/test_evaluation.py` against `code/contracts/evaluation.openapi.json` (FR-021–022, FR-024).
- [ ] T040 [US6] Implement all list filters, counts and bounded cursors in `code/evaluation/src/evaluation/lists.py` and `code/evaluation/src/evaluation/api.py`; compare provider routes and schemas to the contract in `code/evaluation/tests/contract/test_provider.py` (FR-009, FR-020–021).
- [ ] T041 [US6] Implement the server-only adapter in `code/management/management_app/adapters/evaluation.py`, configure signing and endpoint in `code/management/management_app/settings.py` and `code/management/management_app/composition.py`; exercise the two services in `code/e2e/tests/test_evaluation.py` without UI or runtime access.

## Phase 9: Infrastructure, delivery and documentation

- [ ] T042 [P] Test preview, idempotence, explicit designated user and absence of default reader grants in `code/infra/scripts/identity/tests/Evaluation.Tests.ps1`, then extend `code/infra/scripts/identity/Initialize-Identity.ps1` and record directory owner and rollback in `docs/runbooks/terraform-delivery.md` (FR-030).
- [ ] T043 [P] Test `int` Sweden Central resources, regional storage, one pinned Global Standard deployment independent of runtime, rejection of automatic upgrades/fallback, independent purge schedule and alerting, network, identity, retention, policy and backup restrictions in `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl` and update `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl` (FR-016–017, FR-022–023).
- [ ] T044 [P] Build `code/evaluation/Dockerfile` and extend `code/tools/scripts/test_images.py` and `code/tools/scripts/audit_dependencies.py` to smoke, isolate and scan the actual image and its dependencies (FR-022, FR-024).
- [ ] T045 Implement scoped Cosmos containers in `code/infra/terraform/modules/data-store/main.tf` and `code/infra/terraform/app_environment/data_store.tf`; add regional private storage, tagging and lifecycle in `code/infra/terraform/modules/evaluation-storage/main.tf` (T043, SC-009).
- [ ] T046 Compose private endpoints, DNS, managed identity, RBAC, dedicated `GlobalStandard` model pin per T033 and independent regional English Language checks, signing references, internal app, independent scheduled purge job and immediate failure alerts in `code/infra/terraform/app_environment/evaluation.tf`, `container_apps.tf`, `monitoring.tf` and `variables.tf` in that directory; verify locked providers, Sweden Central location and default-deny environment inputs in `code/infra/environments/int/int.tfvars.json` and `code/tools/scripts/validate_environment.py` (FR-016–017, FR-023–024).
- [ ] T047 Document ownership with all three diagrams in `docs/architecture.md`, access, global inference versus storage geography and provider handling in `docs/security.md`, roles in `docs/configuration-guide.md`, settings in `docs/environments.md`, interface migration in `code/contracts/README.md` and service setup in `docs/development-setup.md` (FR-025).
- [ ] T048 Document thresholds, owner, pre-deployment evidence and sizing checks, deletion, recovery, deployment and rollback in `docs/runbooks/evaluation.md` and test procedures in `docs/testing.md`; execute `specs/119-evaluation-foundation/quickstart.md` including rejection of missing or insufficient FR-023 evidence or sizing, CI evidence, Terraform checks, private synthetic throughput and capacity verification. Require provider and jurisdictional review and removal drills before real ingestion or production (FR-016, FR-023–025, FR-033).

## Dependencies and execution order

Setup → shared foundation → US1, US2 and US3 → US5 after US2 →
US4 after US3 and US5 → US6 after all API operations → delivery verification.
Use fixture references for isolated stories; serialize edits to shared routers.
T042–T044 can start independently once the service shape is fixed. T046 needs
T033 and T042–T045. **Before T033** require a separate merged prerequisite PR providing
an isolated protected VNet runner and synthetic model environment independent
of T046. Verify that PR required FR-023 evidence and sizing **before**
provisioning, not first at T033. Require them separately for Sol before
deploying it for comparison. Record the PR and evidence references and
verify only reviewed revisions can run. That PR
owns shared workflow and publishing changes, not #119. No provisioning here.

## Parallel examples and implementation strategy

After T001 run T002/T003 together; after setup run T005–T007 together.
Story test groups use separate files: US1 T013/T014, US2 T017/T018,
US3 T022/T023, US5 T026–T028, US4 T034/T035 and US6 T038/T039.
Start with the US1 synthetic caller slice as the internal MVP. Validate each
subsequent phase against its independent test before integrating. No partial
slice is permission to process real recordings or release without all gates.
