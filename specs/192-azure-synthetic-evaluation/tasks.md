# Tasks: Protected synthetic evaluations on Azure

Input: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths are repository-relative. `[P]`
marks independent work within a phase. Principle IX requires tests first:
observe each new failure before implementing its behavior. All tasks are
pending analysis and subsequent human implementation approval. The
[pass 4 evidence holds](plan.md#pass-4-evidence-checklist)
must be resolved first. Job and controller tasks describe a candidate, not adoption.

## Phase 1: Setup

Goal: reproducible, unprivileged test inputs. Checkpoint: no tenant or network required.

- [ ] T001 Establish the disabled baseline and isolated mock bootstrap, provider and identity fixtures in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` using `composition.tftest.hcl` as the reference (FR-001, SC-007).
- [ ] T002 [P] Add synthetic-only test factories for a fixed clock, reviewed release, combined sizing, redaction sentinels and recorded-shape GitHub/ARM responses in `code/tools/tests/synthetic_fixtures.py`; prohibit external I/O and real evidence (FR-004, FR-018, FR-021).

## Phase 2: Foundational contracts

Goal: reject invalid inputs before any side effect. Checkpoint: fixture-only
validation distinguishes invalid structure, incomplete evidence and stale proof.

- [ ] T003 [P] Add failing schema, duplicate/unknown field, unsafe reference, disabled, wrong environment and malformed identifier cases to `code/tools/tests/test_validate_environment.py` (FR-001, FR-004, FR-006, FR-018).
- [ ] T004 [P] Add failing table tests for every missing evidence category, age and expiry boundaries, changed assumptions, catalogue-only proof, per-request limits, bursts, joint demand, headroom, queue and verification budgets, residual compute, abandoned calls and unknown cleanup cost in `code/tools/tests/test_synthetic_evidence.py` (FR-004, FR-008, FR-019, SC-002).
- [ ] T005 Parse and structurally validate the optional record in `code/tools/scripts/validate_environment.py` and `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Environment.mode, Environment.region, Environment.names, Environment.language_tier, Environment.capacity, Environment.release, Environment.sizing, Environment.evidence, Evidence.category, Evidence.owner, Evidence.observed, Evidence.expiry, Evidence.value_or_ref](data-model.md#evaluation-environment-and-evidence); never commit enabled defaults (FR-001, FR-004).
- [ ] T006 Implement freshness, owner evidence coverage, input binding, combined sizing and separate work and cleanup cost checks with itemized safe errors in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Sizing.r, Sizing.k, Sizing.d, Sizing.p, Sizing.maxima, Sizing.concurrency, Sizing.time_budget, Sizing.sources, Sizing.reserve, Sizing.schedule, Sizing.prices, Sizing.cost_ceiling, Sizing.fingerprint](data-model.md#capacity-and-cost) (FR-004, FR-008, FR-019).
- [ ] T007 Validate release shape in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Release.repository_id, Release.source_sha, Release.digest, Release.pr, Release.review_id, Release.workflow, Release.control_sha, Release.run_id, Release.attempt, Release.artifact_id, Release.checksum, Release.fixture_hash, Release.expected_counts, Release.image, Release.scan, Release.model_version](data-model.md#reviewed-revision); structural validity alone never authorizes execution (FR-015, FR-018).

## Phase 3: User Story 1 – Review and deploy the isolated environment (P1, MVP)

Independent test: simulate both delivery gates and run mocked Terraform tests
without #119. Only the enabled, reviewed evaluation resources may change.
Hosted apply and private connectivity require separate qualification below.

### Tests first

- [ ] T008 [P] [US1] Extend `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` with failing assertions for exact allocation, no fallback, private DNS, independent identities and quotas, no store grants, regional monitoring, output reuse and unchanged application resources (FR-002, FR-006–FR-010, FR-012, SC-007).
- [ ] T009 [P] [US1] Add failing plan/apply tests in `code/tools/tests/test_terraform_delivery.py` for missing/stale proof at either step, changed release or plan, missing independent review or owner confirmation, unrelated drift, active work, dependent consumers and delete-only retirement (FR-001, FR-004, FR-005, FR-018, FR-023, SC-001, SC-002).
- [ ] T010 [US1] Add failing digest, manual job, no evaluator ingress, zero retries, separate controller, private state, protected federation and exclusive launch assertions in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`; deny wildcard, stop-all, direct runner Start and unintended data grants (FR-011, FR-012, FR-014, FR-016, FR-017, FR-019).

### Implementation

- [ ] T011 [US1] Add optional type, static checks and blocking preconditions in `code/infra/terraform/app_environment/variables.tf` and `code/infra/terraform/app_environment/synthetic_evaluation.tf`; preserve the existing root and provider lock (FR-001, FR-004).
- [ ] T012 [US1] Implement the pinned model account/deployment, English Language account, private endpoints, DNS, workload identity and restricted data roles in `code/infra/terraform/app_environment/synthetic_evaluation.tf`; expose only the agreed T046 service contract in `code/infra/terraform/app_environment/outputs.tf` (FR-002, FR-006–FR-010, FR-012).
- [ ] T013 [US1] Define the isolated digest-pinned manual job in `code/infra/terraform/app_environment/synthetic_app.tf` with fixed supervisor, endpoint IPs, private connectivity, finite timeout, one replica and completion, zero retry, no app mounts, secrets, normal API or evaluation on boot; never use replica count as a lock (FR-011, FR-012, FR-016, FR-019).
- [ ] T014 [US1] Only after design resolution, define the separately pinned controller, reviewed control-only HTTPS ingress, regional private Blob and DNS, narrowly scoped job actions and federation in `code/infra/terraform/app_environment/synthetic_control.tf`. Verify the tenant API prerequisite per Principle VIII in `docs/runbooks/terraform-delivery.md`; default frozen (FR-014, FR-016, FR-017, FR-019, FR-020).
- [ ] T015 [US1] Add execution-scoped failure, latency, dependency, saturation, residual cost, quarantine and missing completion alerts to `code/infra/terraform/app_environment/synthetic_app.tf` using regional monitoring and existing action group (FR-002, FR-009, FR-021).
- [ ] T016 [US1] Integrate evidence and publication proof checks before plan and saved-plan apply, owner confirmation, exact change allowlist, admission freeze and safe retirement in `code/tools/scripts/terraform_delivery.py`; block changes during uncertain cleanup and preserve Blob locking, fingerprints, expiry, existing application checks and normal delete guards (FR-001, FR-003–FR-005, FR-018, FR-023).

## Phase 4: User Story 2 – Run one reviewed revision (P1)

Independent test: exercise a reviewed unmerged head end to end with doubles.
Invalid reviews never build, invalid bindings never start, and only a complete
matching smoke result passes. Use the real workflow only under qualification.

### Tests first

- [ ] T017 [P] [US2] Add failing review, fork, pagination, changed head/fixture, artifact substitution, moved tag, digest verification, missing provenance and job privilege tests to `code/tools/tests/test_synthetic_publication.py` (FR-003, FR-014–FR-018, SC-003).
- [ ] T018 [P] [US2] Add failing protected caller tests in `code/tools/tests/test_synthetic_control.py` for invalid dispatch, changed approval tuple, wrong workflow or audience, overrides, replay, queued expiry, stale cancellation, receipt substitution and lost or late confirmation. Reject start/ID-only success and non-allowlisted reports (FR-011, FR-014, FR-016–FR-021, SC-003, SC-004).
- [ ] T019 [P] [US2] Add failing idle boot/restart, duplicate claim, private DNS, identity, network refusal, provider response shape, pre-send 500/501 and no-retry tests in `code/tools/tests/test_synthetic_worker.py`. Advance time before, at and after expiry during startup, reserved send, outstanding calls and scoring; check abort, no late work, partial results, redaction and event correlation (FR-006–FR-013, FR-019–FR-022, SC-004–SC-006).
- [ ] T031 [P] [US2] Once supported, add failing Azure control tests in `code/tools/tests/test_synthetic_controller.py`: wrong principal, instance key or measured image, competing first claim, forged receipt, malformed grants, template drift, competing conditional writes, ambiguous Start, forged or stale claims, insufficient stop margin, expiry races, runner loss, exact cancellation before and after claim, hung worker and delayed receipts. Simulate lost state, recovery and incomplete exit evidence after success and failure; block reuse across revisions and retirement until confirmed (FR-011, FR-014, FR-016–FR-021, SC-003–SC-005).

### Implementation

- [ ] T020 [P] [US2] Implement authenticated review checks and independent build-artifact, scan and registry proof verification in `code/tools/scripts/synthetic_publication.py`; share verification with `code/tools/scripts/terraform_delivery.py` and never run candidate code in privileged jobs (FR-003, FR-015, FR-018).
- [ ] T021 [P] [US2] Implement independent smoke in `code/tools/synthetic_evaluation/fixture.json` and bounded private clients in `code/tools/synthetic_evaluation/worker.py`; enforce identity, storage, endpoint, retention, fence, time, rate and cost policy and reserve [data-model.md: Execution.model_calls](data-model.md#execution-and-result) before send. Do not copy #183's transformation (FR-006–FR-013, FR-019, FR-022).
- [ ] T022 [US2] Implement idle boot, one authenticated supervisor claim, child cutoff independent of GitHub, signed receipt and content-free telemetry in `code/tools/synthetic_evaluation/supervisor.py` per [data-model.md: Result.binding, Result.fixture_hash, Result.model_version, Result.counts, Result.checks, Result.complete, Result.verdict](data-model.md#execution-and-result); package the fixed smoke entry in `code/tools/synthetic_evaluation/Dockerfile` (FR-009, FR-011, FR-019–FR-022).
- [ ] T023 [US2] Implement trusted review recheck, dispatch timestamp, one-use grant, authenticated submission, exact cancellation, observation, timely confirmation and strict summary projection in `code/tools/scripts/synthetic_control.py`. Never pass raw ARM tokens or accept a late pass (FR-011, FR-014–FR-021).
- [ ] T032 [US2] Implement controller authentication, atomic reservation across revisions, maintenance freeze, fixed ARM launch, named template check, one instance claim and pre-send budgeting in `code/tools/synthetic_control/admission.py` per [data-model.md: Execution.app, Execution.name, Execution.dispatch, Execution.release, Execution.requested_at, Execution.deadline, Execution.nonce, Execution.fence, Execution.host_id, Execution.claim, Execution.model_calls](data-model.md#execution-and-result). Package trusted main separately in `code/tools/synthetic_control/Dockerfile` with independent scan and digest verification (FR-011, FR-014–FR-019).
- [ ] T024 [US2] Implement signed receipt verification, joint confirmation, irreversible expiry, independent work cutoff, named stop and separate exit reconciliation in `code/tools/synthetic_control/execution.py` per [data-model.md: Execution.status, Execution.decided_at, Execution.cleanup, Execution.terminated_at](data-model.md#execution-and-result). Quarantine until affirmative proof, never release by timer or retry on recovery (FR-019–FR-022).
- [ ] T025 [US2] Verify separately reviewed workflow wiring with contract assertions in `code/tools/tests/test_static_checks.py` for trusted manual dispatch, exact unmerged SHA build without Azure, separate digest publication and protected grant and confirmation via the control API. Assert hosted runners, pinned actions, least privilege, scans, no direct runner job Start and no PR access; preserve normal Terraform and image paths (FR-001, FR-003, FR-011, FR-014–FR-018, SC-001, SC-003).

## Phase 5: User Story 3 – Hand off to #183 (P2)

Independent test: an operator can distinguish deployment from execution,
recover safely and identify all prerequisites and remaining blockers for T033.

- [ ] T026 [US3] Add failing documentation contract checks in `code/tools/tests/test_static_checks.py` for diagram order, operational controls and complete handoff without unsupported success claims (FR-023, FR-024, SC-008).
- [ ] T027 [P] [US3] Write `docs/runbooks/synthetic-evaluation.md` starting with the two views in `quickstart.md`, then owner duties, approval, hosted dependencies, private and external checks, residual cost, monitoring, exact cancellation, shutdown escalation, rollback and dependency-safe retirement (FR-003, FR-013, FR-023).
- [ ] T028 [P] [US3] Document the proposed #183 wording in `docs/testing.md`: only T044 synthetic packaging and checks early after T031; T033 runs #183's actual transformation and reviewed fixtures before T046 and merge. Include T046 outputs, joint sizing, isolation, evidence and continued FR-033/SC-014, release and privacy gates. No #183 edits (FR-002, FR-008, FR-024).

## Phase 6: Polish and cross-cutting validation

- [ ] T029 Validate the offline journey in `code/tools/tests/test_synthetic_control.py` across publication, both delivery checks, joint proof and result filtering, including cancellation, expiry with runner loss, delayed cleanup and rollback; run existing Terraform checks, project checks and tests per `docs/testing.md` (SC-001–SC-007).
- [ ] T030 Verify the protected qualification and handoff procedure in `docs/runbooks/synthetic-evaluation.md` against `specs/192-azure-synthetic-evaluation/quickstart.md`; record any unverified dependencies as blocked, never as live proof (SC-001–SC-008).

## Dependencies and execution order

Setup → foundational validation → US1 → US2 → US3 → final checks. Within
each phase do tests before implementation. Parallel examples: T008 with
T009 in US1; T017–T019 with T031 then T020 with T021 in US2; T027 with T028 after
T026 in US3. Run control requires service outputs and the approved authority
design. T016 must refuse deployment without publication proof; T020 supplies
the verification adapter. Follow document order for added IDs: T031 before
implementation, T032 before T024. T013–T014 and US2 depend on resolving
the proposed trust boundary, instance proof, work cutoff and positive cleanup
evidence. No host or guard can be inferred from a test double. T025 requires
verified wiring under Principle XIII, not `.github/` edits here.

## Implementation strategy

Deliver a default-off US1 planning MVP first. Integrate the trusted caller
and worker before any activation. Neither an offline test nor a checked
documentation task establishes a live success criterion. **Separate, explicit
authorization required** for hosted publication, provisioning and qualification:
the platform owner follows [LQ1–LQ6](quickstart.md#live-qualification-checklist)
to verify SC-001–SC-007, then #183 records actual merged PRs, evidence and
review references in its own process for SC-008. No live operations, changes
to #119, or completion of T033 are authorized by this task list.
