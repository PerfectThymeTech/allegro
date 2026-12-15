# Tasks: Protected synthetic evaluations on Azure

Input: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths are repository-relative. `[P]`
marks independent work within a phase. Principle IX requires tests first:
observe each new failure before implementing its behavior. All tasks are
pending analysis and subsequent human implementation approval.

## Phase 1: Setup

Goal: reproducible, unprivileged test inputs. Checkpoint: no tenant or network required.

- [ ] T001 Establish the disabled baseline and isolated mock bootstrap, provider and identity fixtures in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` using `composition.tftest.hcl` as the reference (FR-001, SC-007).
- [ ] T002 [P] Add synthetic-only test factories for a fixed clock, reviewed release, combined sizing, redaction sentinels and recorded-shape GitHub/ARM responses in `code/tools/tests/synthetic_fixtures.py`; prohibit external I/O and real evidence (FR-004, FR-018, FR-021).

## Phase 2: Foundational contracts

Goal: reject invalid inputs before any side effect. Checkpoint: fixture-only
validation distinguishes invalid structure, incomplete evidence and stale proof.

- [ ] T003 [P] Add failing schema, duplicate/unknown field, unsafe reference, disabled, wrong environment and malformed identifier cases to `code/tools/tests/test_validate_environment.py` (FR-001, FR-004, FR-006, FR-018).
- [ ] T004 [P] Add failing table tests for every missing evidence category, age and expiry boundaries, changed assumptions, catalogue-only proof, per-request limits, bursts, joint demand, headroom, price and deadline in `code/tools/tests/test_synthetic_evidence.py` (FR-004, FR-008, FR-019, SC-002).
- [ ] T005 Parse and structurally validate the optional record in `code/tools/scripts/validate_environment.py` and `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Environment.mode, Environment.region, Environment.names, Environment.language_tier, Environment.capacity, Environment.release, Environment.sizing, Environment.evidence, Evidence.category, Evidence.owner, Evidence.observed, Evidence.expiry, Evidence.value_or_ref](data-model.md#evaluation-environment-and-evidence); never commit enabled defaults (FR-001, FR-004).
- [ ] T006 Implement freshness, owner evidence coverage, input binding and combined sizing with itemized safe errors in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Sizing.r, Sizing.k, Sizing.d, Sizing.p, Sizing.maxima, Sizing.concurrency, Sizing.time_budget, Sizing.sources, Sizing.reserve, Sizing.schedule, Sizing.prices, Sizing.cost_ceiling, Sizing.fingerprint](data-model.md#capacity-and-cost) (FR-004, FR-008, FR-019).
- [ ] T007 Validate release shape in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Release.repository_id, Release.source_sha, Release.digest, Release.pr, Release.review_id, Release.workflow, Release.control_sha, Release.run_id, Release.attempt, Release.artifact_id, Release.checksum, Release.fixture_hash, Release.expected_counts, Release.image, Release.scan, Release.model_version](data-model.md#reviewed-revision); structural validity alone never authorizes execution (FR-015, FR-018).

## Phase 3: User Story 1 – Review and deploy the isolated environment (P1, MVP)

Independent test: simulate both delivery gates and run mocked Terraform tests
without #119. Only the enabled, reviewed evaluation resources may change.
Hosted apply and private connectivity require separate qualification below.

### Tests first

- [ ] T008 [P] [US1] Extend `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` with failing assertions for exact allocation, no fallback, private DNS, independent identities and quotas, no store grants, regional monitoring, output reuse and unchanged application resources (FR-002, FR-006–FR-010, FR-012, SC-007).
- [ ] T009 [P] [US1] Add failing plan/apply tests in `code/tools/tests/test_terraform_delivery.py` for missing/stale proof at either step, changed release or plan, missing independent review or owner confirmation, unrelated drift, active work, dependent consumers and delete-only retirement (FR-001, FR-004, FR-005, FR-018, FR-023, SC-001, SC-002).
- [ ] T010 [US1] Add failing manual-job, digest pin, immutable start, controller scope, federation and concurrency assertions to `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` including negative permission checks against the human-resolved start design (FR-011, FR-012, FR-014, FR-016, FR-017, FR-019).

### Implementation

- [ ] T011 [US1] Add optional type, static checks and blocking preconditions in `code/infra/terraform/app_environment/variables.tf` and `code/infra/terraform/app_environment/synthetic_evaluation.tf`; preserve the existing root and provider lock (FR-001, FR-004).
- [ ] T012 [US1] Implement the pinned model account/deployment, English Language account, private endpoints, DNS, workload identity and restricted data roles in `code/infra/terraform/app_environment/synthetic_evaluation.tf`; expose only the agreed T046 service contract in `code/infra/terraform/app_environment/outputs.tf` (FR-002, FR-006–FR-010, FR-012).
- [ ] T013 [US1] Define the digest-pinned manual job with fixed inputs, endpoint IPs, replica limits and no app mounts or secrets in `code/infra/terraform/app_environment/synthetic_job.tf` (FR-011, FR-012, FR-016, FR-019).
- [ ] T014 [US1] Implement only the human-resolved start boundary and dedicated protected federation in `code/infra/terraform/app_environment/synthetic_control.tf`; prove exclusive, serialized, non-overridable admission or keep disabled (FR-014, FR-016, FR-017, FR-019).
- [ ] T015 [US1] Add job-scoped failure, latency, dependency, saturation and missing completion alerts to `code/infra/terraform/app_environment/synthetic_job.tf` using regional monitoring and existing action group (FR-002, FR-009, FR-021).
- [ ] T016 [US1] Integrate evidence and publication proof checks before plan and saved-plan apply, owner confirmation, exact change allowlist and safe retirement in `code/tools/scripts/terraform_delivery.py`; preserve Blob locking, fingerprints, expiry, existing application checks and normal delete guards (FR-001, FR-003–FR-005, FR-018, FR-023).

## Phase 4: User Story 2 – Run one reviewed revision (P1)

Independent test: exercise a reviewed unmerged head end to end with doubles.
Invalid reviews never build, invalid bindings never start, and only a complete
matching smoke result passes. Use the real workflow only under qualification.

### Tests first

- [ ] T017 [P] [US2] Add failing review, fork, pagination, changed head/fixture, artifact substitution, moved tag, digest verification, missing provenance and job privilege tests to `code/tools/tests/test_synthetic_publication.py` (FR-003, FR-014–FR-018, SC-003).
- [ ] T018 [P] [US2] Add failing ARM tests for invalid dispatch, approval, overrides, simultaneous requests, delayed starts, correlation, lost observation, cancellation, timeout, mismatched templates, missing details and report allowlisting in `code/tools/tests/test_synthetic_control.py` (FR-011, FR-014, FR-016–FR-021, SC-003, SC-004).
- [ ] T019 [P] [US2] Add failing private DNS, identity, network denial classification, model and Language response, request 500/501, no retry, time, partial result, sentinel redaction and event correlation tests in `code/tools/tests/test_synthetic_worker.py` (FR-006–FR-013, FR-019–FR-022, SC-004–SC-006).

### Implementation

- [ ] T020 [P] [US2] Implement authenticated review checks and independent build-artifact, scan and registry proof verification in `code/tools/scripts/synthetic_publication.py`; share verification with `code/tools/scripts/terraform_delivery.py` and never run candidate code in privileged jobs (FR-003, FR-015, FR-018).
- [ ] T021 [P] [US2] Implement the versioned synthetic case in `code/tools/synthetic_evaluation/fixture.json` and bounded private service clients in `code/tools/synthetic_evaluation/worker.py`; enforce endpoint, managed identity, storage, time, rate, cost and attempt policy before sending (FR-006–FR-013, FR-019, FR-022).
- [ ] T022 [US2] Implement fail-closed result supervision and regional content-free telemetry in `code/tools/synthetic_evaluation/supervisor.py` per [data-model.md: Result.binding, Result.fixture_hash, Result.model_version, Result.counts, Result.checks, Result.complete, Result.verdict](data-model.md#execution-and-result); package the fixed entry point in `code/tools/synthetic_evaluation/Dockerfile` and prove nonzero exit on missing result in `code/tools/tests/test_synthetic_worker.py` (FR-009, FR-020–FR-022).
- [ ] T023 [US2] Implement protected preflight, binding recheck and admission in `code/tools/scripts/synthetic_control.py` per [data-model.md: Execution.job, Execution.name, Execution.dispatch, Execution.release, Execution.status, Execution.deadline](data-model.md#execution-and-result); enforce the resolved authorization boundary before a single start (FR-011, FR-014–FR-019).
- [ ] T024 [US2] Implement bounded ARM observation, cleanup, ambiguous-start reconciliation and strict summary rendering in `code/tools/scripts/synthetic_control.py`; test late success cannot reverse failure in `code/tools/tests/test_synthetic_control.py` (FR-019–FR-022).
- [ ] T025 [US2] Verify the merged companion caller and deployment integration with offline workflow contract assertions in `code/tools/tests/test_static_checks.py` covering pinned actions, hosted jobs, separate build/publisher, environment protections, credentials, concurrency and scans; PR checks get no Azure access (FR-001, FR-003, FR-011, FR-014–FR-018, SC-001, SC-003).

## Phase 5: User Story 3 – Hand off to #183 (P2)

Independent test: an operator can distinguish deployment from execution,
recover safely and identify all prerequisites and remaining blockers for T033.

- [ ] T026 [US3] Add failing documentation contract checks in `code/tools/tests/test_static_checks.py` for diagram order, operational controls and complete handoff without unsupported success claims (FR-023, FR-024, SC-008).
- [ ] T027 [P] [US3] Write `docs/runbooks/synthetic-evaluation.md` starting with the two views in `quickstart.md`, then owner duties, approval, hosted dependencies, private and external checks, cost, monitoring, cancellation, rollback and dependency-safe retirement (FR-003, FR-013, FR-023).
- [ ] T028 [P] [US3] Document the #183 handoff in `docs/testing.md` including replacement plan, dependency and question text, T046 outputs, joint sizing, isolation, proof checklist and explicit blocked status until verified; preserve FR-033/SC-014 and all release/privacy gates (FR-002, FR-008, FR-024).

## Phase 6: Polish and cross-cutting validation

- [ ] T029 Validate the offline journey in `code/tools/tests/test_synthetic_control.py` across publication, both delivery checks, ARM observation and result filtering, including cancellation and rollback; run existing Terraform checks, project checks and tests per `docs/testing.md` (SC-001–SC-007).
- [ ] T030 Verify the protected qualification and handoff procedure in `docs/runbooks/synthetic-evaluation.md` against `specs/192-azure-synthetic-evaluation/quickstart.md`; record any unverified dependencies as blocked, never as live proof (SC-001–SC-008).

## Dependencies and execution order

Setup → foundational validation → US1 → US2 → US3 → final checks. Within
each phase do tests before implementation. Parallel examples: T008 with
T009 in US1; T017–T019 then T020 with T021 in US2; T027 with T028 after
T026 in US3. Run control requires service outputs and the approved authority
design. T016 must refuse publication without proof; T020 supplies the live
adapter. T025 depends on an independently reviewed, merged shared-assets
PR for `.github/workflows/` (Principle XIII), not edits here.

## Implementation strategy

Deliver a default-off US1 planning MVP first. Integrate the trusted caller
and worker before any activation. Neither an offline test nor a checked
documentation task establishes a live success criterion. **Separate, explicit
authorization required** for hosted publication, provisioning and qualification:
the platform owner follows [protected qualification](quickstart.md#protected-qualification-separately-authorized)
to verify SC-001–SC-007, then #183 records actual merged PRs, evidence and
review references in its own process for SC-008. No live operations, changes
to #119, or completion of T033 are authorized by this task list.
