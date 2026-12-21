# Tasks: Protected synthetic evaluations on Azure

Input: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths are repository-relative. `[P]`
marks independent work within a phase. Principle IX requires tests first:
observe each new failure before implementing its behavior. All tasks are
subject to human implementation approval and cover only the
[default-off path](plan.md#implementation-and-deployment-boundaries).

The [maintainer clarification](spec.md#session-2026-12-17) supersedes the
[original sequence](https://github.com/PerfectThymeTech/allegro/blob/af2daecbc38dec5987abadbabe7591e92e13cdab/specs/192-azure-synthetic-evaluation/tasks.md).
The #119/#183 foundation and #192 are independent. #252 consumes both.
Consumer T033 and T046 refer to historical model work, not this list's
telemetry and scanner tasks. Completed tasks record prior work only; the
new offline phases require fresh approval and are mandatory before merge.

**Enhanced, Constitution v7:** T001–T082 record earlier work. The
[pass 15 answer](spec.md#session-2026-12-21) is not approval to implement.
Fresh approval must cover the revised offline delta, T083–T089 and
[all three proposed review deferrals](gates.md#proposed-review-deferral)
or follow completed independent reviews. The proposal does not lift #250
or #251, change prior approvals, or authorize publication or live operations.
T087 must repeat [the full inactivity proof](quickstart.md#disabled-increment-proof)
before merge. Any active effect or uncertainty about isolation or reversibility
stops work and requires independent owner reviews before fresh approval.

## Phase 1: Setup

Goal: reproducible, unprivileged test inputs. Checkpoint: no tenant or network required.

- [X] T001 Establish the disabled baseline and isolated mock bootstrap, provider and identity fixtures in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` using `composition.tftest.hcl` as the reference (FR-001, SC-007).
- [X] T002 [P] Add synthetic-only test factories for a fixed clock, reviewed release, combined sizing, redaction sentinels and recorded-shape GitHub/ARM responses in `code/tools/tests/synthetic_fixtures.py`; prohibit external I/O and real evidence (FR-004, FR-018, FR-021).

## Phase 2: Foundational contracts

Goal: reject invalid inputs before any side effect. Checkpoint: fixture-only
validation distinguishes invalid structure, incomplete evidence and stale proof.

- [X] T003 [P] Add failing schema, duplicate/unknown field, unsafe reference, disabled, wrong environment and malformed identifier cases to `code/tools/tests/test_validate_environment.py` (FR-001, FR-004, FR-006, FR-018).
- [X] T004 [P] Add failing table tests for missing evidence, age and expiry boundaries, changed assumptions, catalogue-only proof, per-request limits, bursts, joint demand, headroom, queue and verification budgets, missing rates, unpriced abandoned calls, residual compute and invalid cost thresholds or escalation in `code/tools/tests/test_synthetic_evidence.py` (FR-004, FR-005, FR-008, FR-019, SC-002).
- [X] T005 Parse and structurally validate the optional record in `code/tools/scripts/validate_environment.py` and `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Environment.mode, Environment.region, Environment.names, Environment.language_tier, Environment.capacity, Environment.release, Environment.sizing, Environment.evidence, Evidence.category, Evidence.owner, Evidence.observed, Evidence.expiry, Evidence.value_or_ref](data-model.md#evaluation-environment-and-evidence); never commit enabled defaults (FR-001, FR-004).
- [X] T006 Implement freshness, deployment input coverage, binding, joint sizing and priced run and residual exposure checks with itemized safe errors in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Sizing.r, Sizing.k, Sizing.d, Sizing.p, Sizing.maxima, Sizing.concurrency, Sizing.time_budget, Sizing.sources, Sizing.reserve, Sizing.schedule, Sizing.prices, Sizing.cost_controls, Sizing.fingerprint](data-model.md#capacity-and-cost) (FR-004, FR-005, FR-008, FR-019).
- [X] T007 Validate release shape in `code/tools/scripts/synthetic_evidence.py` per [data-model.md: Release.repository_id, Release.source_sha, Release.digest, Release.pr, Release.review_id, Release.workflow, Release.control_sha, Release.run_id, Release.attempt, Release.artifact_id, Release.checksum, Release.fixture_hash, Release.expected_counts, Release.image, Release.scan, Release.model_version](data-model.md#reviewed-revision); structural validity alone never authorizes execution (FR-015, FR-018).

## Phase 3: User Story 1 – Review and deploy the isolated environment (P1, MVP)

Independent test: simulate both delivery gates and run mocked Terraform tests
without #119. Provisioning changes only reviewed evaluation resources.
Application-only preservation has its own proof and tests in Phase 13.
Default settings require no live inputs and create no grants or resources.

### Tests first

- [X] T008 [P] [US1] Extend `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` with failing assertions for exact allocation, no fallback, private DNS, independent identities and quotas, no store grants, regional monitoring, output reuse and unchanged application resources (FR-002, FR-006–FR-010, FR-012, SC-007).
- [X] T009 [P] [US1] Add failing plan/apply tests in `code/tools/tests/test_terraform_delivery.py` for stale inputs, changed release or plan, missing second-user review of actual controller code, digest promotion or permissions, missing owner confirmation, premature activation without cost review, unrelated drift, active work, dependent consumers and delete-only retirement. Test disabled delivery without any evaluation inputs (FR-001, FR-004, FR-005, FR-018, FR-023, SC-001, SC-002).
- [X] T010 [US1] Add failing digest, manual job, CPU/memory/replica bounds, alert routing, no evaluator ingress, zero retries, separate controller, private state, protected federation and exclusive launch assertions in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`; deny identity reuse, wildcard, stop-all, direct runner Start and unintended data grants (FR-005, FR-011, FR-012, FR-014, FR-016, FR-017, FR-019).

### Implementation

- [X] T011 [US1] Add optional type, static checks and blocking preconditions in `code/infra/terraform/app_environment/variables.tf` and `code/infra/terraform/app_environment/synthetic_evaluation.tf`; preserve the existing root and provider lock (FR-001, FR-004).
- [X] T012 [US1] Implement the pinned model account/deployment, English Language account, private endpoints, DNS, workload identity and restricted data roles in `code/infra/terraform/app_environment/synthetic_evaluation.tf`; expose only the agreed service contract for #252 in `code/infra/terraform/app_environment/outputs.tf` (FR-002, FR-006–FR-010, FR-012).
- [X] T013 [US1] Define the isolated digest-pinned manual job in `code/infra/terraform/app_environment/synthetic_app.tf` with dedicated identity, fixed supervisor, endpoint IPs, private connectivity, bounded CPU, memory and timeout, one replica and completion, zero retry, no app mounts, secrets, normal API or evaluation on boot; never use replica count as a lock (FR-005, FR-011, FR-012, FR-016, FR-019).
- [X] T014 [US1] Define the separately pinned, resource-limited controller, control-only HTTPS ingress, regional private Blob and DNS, narrowly scoped job actions and federation in `code/infra/terraform/app_environment/synthetic_control.tf`. Document tenant API setup per Principle VIII in `docs/runbooks/terraform-delivery.md`; default frozen (FR-005, FR-014, FR-016, FR-017, FR-019, FR-020).
- [X] T015 [US1] Add execution-scoped failure, latency, dependency, saturation, residual cost, quarantine and missing completion alerts to `code/infra/terraform/app_environment/synthetic_app.tf` using regional monitoring, configured thresholds and existing action group (FR-002, FR-005, FR-009, FR-021).
- [X] T016 [US1] Integrate pre-plan and saved-plan apply validation in `code/tools/scripts/terraform_delivery.py`: publication binding, independent controller release and authority review, owner confirmation, exact change allowlist, freeze and safe retirement. Require reviewed cost controls before unfreeze. Block changes during uncertain cleanup; preserve Blob locking, fingerprints, expiry, existing app checks and delete guards (FR-001, FR-003–FR-005, FR-018, FR-023).

## Phase 4: User Story 2 – Run one reviewed revision (P1)

Independent test: exercise a reviewed unmerged head end to end with doubles.
Invalid reviews never build, invalid bindings never start, and only a complete
matching smoke result passes. No live workflow invocation.

### Tests first

- [X] T017 [P] [US2] Add failing review, fork, pagination, changed head/fixture, artifact substitution, moved tag, digest verification, missing provenance and job privilege tests to `code/tools/tests/test_synthetic_publication.py` (FR-003, FR-014–FR-018, SC-003).
- [X] T018 [P] [US2] Add failing protected caller tests in `code/tools/tests/test_synthetic_control.py` for invalid dispatch, changed approval tuple, wrong workflow or audience, overrides, replay, queued expiry, stale cancellation, receipt substitution and lost or late confirmation. Reject start/ID-only success and non-allowlisted reports (FR-011, FR-014, FR-016–FR-021, SC-003, SC-004).
- [X] T019 [P] [US2] Add failing idle boot/restart, duplicate claim, private DNS, identity, network refusal, provider response shape, pre-send 500/501 and no-retry tests in `code/tools/tests/test_synthetic_worker.py`. Advance time before, at and after expiry during startup, paused final send, outstanding calls and hung scoring; require local cancellation, no late work or sends, rejection of partial results, redaction and event correlation (FR-006–FR-013, FR-019–FR-022, SC-004–SC-006).
- [X] T031 [P] [US2] Add failing controller tests in `code/tools/tests/test_synthetic_controller.py` for strict callers, fixed bodyless Start, wrong execution or digest, template drift, untrusted first claimant, competing and replayed claims, wrong keys, forged receipts and settlements. Race conditional writes, cancellation, expiry and late results with runner loss and delayed state writes. Require durable expiry across restart and named stop on identification. Block reuse across revisions and retirement on ambiguous launch, state loss, 202, missing or inconsistent terminal state/time/exits or pending calls after success or failure. Test cost-triggered freeze and cleanup without verdict change (FR-005, FR-011, FR-014, FR-016–FR-021, SC-003–SC-005).

### Implementation

- [X] T020 [P] [US2] Implement authenticated review checks and independent build-artifact, scan and registry proof verification in `code/tools/scripts/synthetic_publication.py`; share verification with `code/tools/scripts/terraform_delivery.py` and never run candidate code in privileged jobs (FR-003, FR-015, FR-018).
- [X] T021 [P] [US2] Implement independent smoke in `code/tools/synthetic_evaluation/fixture.json` and bounded private clients in `code/tools/synthetic_evaluation/worker.py`; enforce identity, storage, endpoint, retention, rate and cost policy, reserve [data-model.md: Execution.model_calls](data-model.md#execution-and-result) before send, recheck cancellation, time and fence at final write and sign operation settlements. Do not copy #252's transformation (FR-006–FR-013, FR-019, FR-022).
- [X] T022 [US2] Implement idle boot, one authenticated supervisor claim, child cutoff independent of GitHub, signed receipt and content-free telemetry in `code/tools/synthetic_evaluation/supervisor.py` per [data-model.md: Result.binding, Result.fixture_hash, Result.model_version, Result.counts, Result.checks, Result.complete, Result.verdict](data-model.md#execution-and-result); package the fixed smoke entry in `code/tools/synthetic_evaluation/Dockerfile` (FR-009, FR-011, FR-019–FR-022).
- [X] T023 [US2] Implement trusted review recheck, dispatch timestamp, one-use grant, authenticated submission, exact cancellation, observation, timely confirmation and strict summary projection in `code/tools/scripts/synthetic_control.py`. Never pass raw ARM tokens or accept a late pass (FR-011, FR-014–FR-021).
- [X] T032 [US2] Implement controller authentication, atomic cross-revision reservation with durable expiry and stop intent, maintenance and cost freezes, bodyless ARM launch, exact named template correlation, single challenge-bound job claim and pre-send accounting in `code/tools/synthetic_control/admission.py` per [data-model.md: Execution.app, Execution.name, Execution.dispatch, Execution.release, Execution.requested_at, Execution.deadline, Execution.nonce, Execution.fence, Execution.host_id, Execution.claim, Execution.model_calls, Execution.pending_calls](data-model.md#execution-and-result). Package trusted main separately in `code/tools/synthetic_control/Dockerfile` with independent scan and digest verification (FR-005, FR-011, FR-014–FR-019).
- [X] T024 [US2] Implement signed receipt verification, joint confirmation, irreversible revocation, independent local cancellation, named stop on identification, signed settlement and terminal status/time/exit reconciliation in `code/tools/synthetic_control/execution.py` per [data-model.md: Execution.status, Execution.decided_at, Execution.cleanup, Execution.terminated_at, Execution.pending_calls](data-model.md#execution-and-result). Quarantine unresolved work; never release by timer or retry on recovery (FR-019–FR-022).
- [X] T025 [US2] Test the caller contract offline with valid and invalid job fixtures in `code/tools/tests/test_static_checks.py`: trusted manual dispatch, exact unmerged SHA build without Azure, separate digest publication, protected grant and confirmation. Assert hosted runners, pinned actions, least privilege, scans, no runner job Start or PR access and unchanged Terraform and image paths. Actual wiring is tested in its separate PR (FR-001, FR-003, FR-011, FR-014–FR-018, SC-001, SC-003).

## Phase 5: User Story 3 – Hand off to #252 (P2)

Independent test: an operator can distinguish deployment from execution,
recover safely and identify all prerequisites and remaining blockers for T033.

- [X] T026 [US3] Add failing documentation contract checks in `code/tools/tests/test_static_checks.py` for diagram order, operational controls and complete handoff without unsupported success claims (FR-023, FR-024, SC-008).
- [X] T027 [P] [US3] Write `docs/runbooks/synthetic-evaluation.md` starting with the two views in `quickstart.md`, then owner duties, approval, hosted dependencies, private and external checks, residual cost, monitoring, exact cancellation, shutdown escalation, rollback and dependency-safe retirement (FR-003, FR-013, FR-023).
- [X] T028 [P] [US3] Document in `docs/testing.md` the independent synthetic/non-personal foundation and the later #252 handoff: live T033 on the exact reviewed transformation, fixtures, SHA and digest before #252 model integration and merge. Include shared outputs, separate grants, joint sizing, isolation, evidence and continued FR-033/SC-014, release and privacy gates (FR-002, FR-008, FR-024).

## Phase 6: Polish and cross-cutting validation

- [X] T029 Validate the offline journey in `code/tools/tests/test_synthetic_control.py` across publication, both delivery checks, joint proof and result filtering, including cancellation, expiry with runner loss, delayed cleanup and rollback; run existing Terraform checks, project checks and tests per `docs/testing.md` (SC-001–SC-007).
- [X] T030 Verify the protected delivery and handoff in `docs/runbooks/synthetic-evaluation.md` against `specs/192-azure-synthetic-evaluation/quickstart.md`; distinguish disabled implementation, activation, smoke and #252's actual suite. Neither smoke nor offline checks qualify the model or gate the foundation (SC-001–SC-008).

## Dependencies and execution order

Setup → foundational validation → US1 → US2 → US3 → final checks. Within
each phase do tests before implementation. Parallel examples: T008 with
T009 in US1; T017–T019 with T031 then T020 with T021 in US2; T027 with T028 after
T026 in US3. T016 tests with an injected verifier and refuses deployment
without it; T020 supplies the publication adapter. Follow document order
for added IDs: T031 before US2 implementation, T032 before T024. T025 tests
the interface without requiring a companion merge. Under Principle XIII
actual `.github/` wiring needs separate review before live use. No task
depends on #193 already being merged, tenant access, a real controller
digest, an independent deployment review or #252's qualification or integration.

## Implementation strategy

Deliver a default-off US1 planning MVP first. Integrate the trusted caller
and worker before any activation. Neither an offline test nor a checked
documentation task establishes a live success criterion. **Separate, explicit
authorization required** for hosted publication, provisioning and live execution:
use [normal delivery](quickstart.md#protected-deployment-and-operation)
to verify SC-001–SC-007, then #252 records actual merged PRs, evidence and
review references in its own process for SC-008. No live operations, changes
to #119 or #252, or completion of consumer T033 are authorized by this task list.

## Phase 7: Convergence

- [X] T033 CRITICAL: Test and implement the shared content-free event schema and health signals for the controller and supervisor. Connect real regional saturation, dependency, throttling, quarantine and duration signals to `synthetic_app.tf` (including the 25-minute threshold); verify correlation, alert inputs and redaction with doubles and update the runbook per Constitution VII, plan §7 and T015 (partial).
- [X] T034 CRITICAL: Exercise `synthetic_publication.verify_delivery` and `scripts.synthetic_control.dispatch` through mocked GitHub, registry, OIDC and controller HTTP boundaries, not injected approvals. Cover successful plan/apply and run, changed or unavailable review, artifact, publisher or registry proof, effective permissions and refusal before launch; document any required metadata reads for the separately reviewed caller per Constitution IX, T020, T023 and SC-003 (missing).
- [X] T035 CRITICAL: Test the deployed controller projection, authenticated `synthetic_control.azure.Service` routes and Blob/ARM adapters together with supervisor and worker transports offline. Cover valid exchanges, wrong principal or grant, stale conditional writes, private endpoint refusal, bodyless Start and exact named stop; use the locked runtime for runtime-only imports and keep checks runnable in CI per Constitution IX, T019, T031 and SC-004–SC-006 (missing).
- [X] T036 CRITICAL: Document why each OS package minimum is needed adjacent to the upgrade in both synthetic Dockerfiles. Add offline checks for pinned bases, bounded build inputs, non-root entry points and mandatory image scans for both targets without publishing per Constitution XV, T020, T022 and T032 (partial).
- [X] T037 Add failing plan and apply cases with a recomputed fingerprint but sizing dated before the relevant evidence, workload sources or prices. Reject the outdated calculation with a safe itemized reason in `synthetic_evidence.py`; accept same-day current inputs per FR-004, sizing edge case and SC-002 (partial).
- [X] T038 Test and enforce the reviewed `period_hours` in admission and cost alert accounting instead of accumulating all historical planned charges indefinitely. Preserve outstanding exposure and freezes across restarts and revisions; verify boundary times and owner escalation without treating estimates as a billing cap per FR-005, T015 and T032 (partial).
- [X] T039 Reproduce expiry during the final verdict write in `synthetic_control/execution.py`, not just the first confirmation write. Keep late or uncertain decisions from becoming durable passes on read or recovery; test runner loss, named stop, delayed cleanup and preservation of timely verdicts per FR-019, FR-020 and SC-004 (contradicts).
- [X] T040 Test repeated controller promotions from the same trusted source for different configurations. In `synthetic_publication.verify_delivery` resolve exactly one verified promotion matching the source, digest, configuration and independent review across complete results; refuse missing, ambiguous or stale proof and document re-promotion per FR-005, FR-018 and T020 (partial).

## Phase 8: Convergence

- [X] T041 CRITICAL: Exercise `synthetic_protocol.private_request` through the real HTTP framing with a fake TLS socket. Pause between header and body writes, expire or revoke the grant, and enforce the final deadline and fence before payload transmission, without a second reservation or retry. Test the supervisor cutoff on that path and preserve uncertain remote work per Constitution IX, FR-019, T019 and SC-004 (partial).
- [X] T042 CRITICAL: Reproduce cancellation reaching `synthetic_control.azure.Service` before a delayed submit reserves the slot. Authenticate the exact cancellation independently of an existing run, durably consume the cancelled binding through expiry and refuse its delayed launch across restart. Test competing ETags, in-flight Start, stale cancellation and no impact on unrelated executions; update the caller and runbook per FR-014, FR-019, US2/AC7–8 and SC-004 (contradicts).
- [X] T043 Test and connect the protected delivery helper's independent enablement check to `POST /v1/maintenance` for the state-derived controller. Verify the exact successfully applied plan and deployed configuration, fresh owner approval, cost controls, idle state and alert checks before unfreeze; fail closed on stale, missing or uncertain apply evidence. Keep plan/apply frozen and test with offline adapters only, without shared workflow edits or a run input per FR-005, T016 and US1/AC8 (partial).
- [X] T044 Test and account for residual exposure between the priced evaluation interval and the dispatch deadline, including early cancellation, delayed shutdown and pending work. Reconcile against the original reservation without double-counting. Verify the reviewed recipient and escalation routing against the existing action group before enablement and document how to resolve a mismatch per FR-005, T015, T038 and plan §7 (partial).
- [X] T045 Test and reject insufficient smoke sizing at plan and apply, not only at `worker.smoke_limit` after launch. Bind the reviewed smoke fixture's expected counts, call schedule and minimum request, token and document budgets to the verified promotion. Use safe itemized errors, no candidate code in privileged jobs, and preserve the distinct #252 suite handoff and general 500-call limit per FR-004, FR-022 and SC-002 (partial).

## Phase 9: Convergence

- [X] T046 CRITICAL: Reproduce the offline `check_secrets.py` failure on the literal public smoke SHA-256 in `code/tools/scripts/synthetic_evidence.py`. Derive the expected hash from the exact trusted main fixture bytes, never candidate code or a configurable path. Keep changed/unknown fixture and sizing rejection, rerun the unchanged scanner and `ci.py check`; no scanner exclusions per Constitution IX/XV and T045 (contradicts).
- [X] T047 CRITICAL: Race an unrelated dispatch cancellation against an already reserved ARM Start and active claim writes in `synthetic_control/admission.py`. The cancellation updates `used`, changing the shared ETag; the returning Start currently cancels its own unrelated job on conflict. Preserve both the tombstone and the unchanged active run without losing its exact host, stopping it or retrying Start. Test genuine same-run revocation still wins per FR-014, FR-019, US2/AC7 and T042 (contradicts).
- [X] T048 Test recovery with a valid but older idle record restored after admission or cancellation. `Controller.high_water` resets on restart and a fence alone cannot distinguish same-fence loss of `used`. Enforce continuity or close admission on uncertain recovery in the private state path; preserve legitimate recovery, exact named cleanup and the single global slot without a manual reset per FR-016, FR-019, T031–T032 and SC-004 (partial).
- [X] T049 Exercise delayed managed-identity acquisition and cancellation between the controller's live check and the actual bodyless ARM Start in `synthetic_control/azure.py`. Revalidate the exact reservation, fence and deadline after blocking preparation before transmitting Start. Test no expired launch or retry, distinguish definite non-launch from uncertainty, and retain named stop on late identification per FR-019, T032 and SC-004 (partial).
- [X] T050 Test conflicting duplicate JSON members at the real caller, controller and worker response/request boundaries, including nested counts, receipt checks and model identity. Reject ambiguous wire data before ordinary decoding can discard earlier values; no passing verdict, sample output or retry on malformed proof per FR-020, FR-022, T018–T024 and SC-004 (partial).

## Phase 10: Convergence

- [X] T051 CRITICAL: Restore all four `test_supervisor_fences_real_http_payload` cases on Windows, where [native checks](https://github.com/PerfectThymeTech/allegro/actions/runs/49784968784/job/153377713930) fail on missing `SIGALRM`. Use a scoped timer double where unavailable, retaining real Linux signal delivery, HTTP framing and all expiry, revocation, alarm and lost-response assertions. Do not skip cases or weaken the Linux job cutoff per Constitution IX and T041 (contradicts).
- [X] T052 CRITICAL: Test both synthetic archives with zero-exit but absent, malformed or incomplete scanner reports. In `synthetic_publication.scan_archive` verify actual analysis of the pinned Alpine image as in `test_images.scan_image`, not just exit status. Preserve independent secret and HIGH/CRITICAL checks on the verified bytes, bounded processing and no report contents in logs per Constitution XV, T020 and T036 (partial).
- [X] T053 CRITICAL: Race a same-run claim or provider reservation committing just before `execution.revoke` writes. `Controller.write_run` currently converts the rejected write to a digest mismatch, losing cancellation. Recompute revocation against the latest matching binding and fence on definite conditional rejection only. Preserve pending operations, unrelated markers and decided verdicts; deny further work and request the exact named stop once. Test both orderings, ambiguous writes and stale cancellation per FR-014, FR-019, US2/AC7–8 and T047 (contradicts).
- [X] T054 Test delayed alarm setup and interruption during scoring process startup in `synthetic_evaluation/supervisor.py`. Arm from the remaining conservative deadline, not the original interval; reject exhausted time and ensure a started child is stopped and reaped even when startup is interrupted. Verify no late scoring, receipt or provider send and no assumption of remote cancellation per FR-019, SC-004 and T019/T022 (partial).
- [X] T055 Test oversized and chunked responses through the protected caller, supervisor, managed identity and ARM HTTP adapters. Enforce byte limits during consumption rather than after full buffering, including a finite token-exchange limit. Close streams on refusal, preserve the final Start fence and uncertain work, and never retry or expose response contents per plan §4–6, the run-control contract and T021/T023/T035 (partial).

## Phase 11: Convergence

- [X] T056 CRITICAL: Reproduce a private HTTP response ending early after valid JSON using real HTTP framing over a fake TLS socket. In `synthetic_protocol.private_request` reject incomplete or inconsistent framing before accepting provider or Blob data. Preserve bounded reads, valid chunked replies and bodyless HEAD semantics. Verify no settlement, scoring, receipt, retry or payload logging on uncertain provider delivery per FR-020, US2/AC4, SC-004 and T019/T021 (contradicts).
- [X] T057 Test a signed receipt that blocks or returns just before, at and after the original dispatch deadline. In `synthetic_evaluation/supervisor.py` enforce the conservative cutoff through receipt transmission and acknowledgement, including identity and connection waits. Prevent late transmission, completion telemetry and zero exit on timeout without retrying or changing the controller's independent verdict and cleanup rules per FR-019, SC-004 and T022/T054 (partial).

## Phase 12: Convergence

- [X] T058 CRITICAL: Reproduce a valid planted email followed by a null or malformed PII entity scoring all three checks true. In `synthetic_evaluation/worker.py` validate the entire entity list before accepting the match. Test malformed entries before and after the match, no passing receipt or payload logging, and the valid fixture per FR-020, SC-004, US2/AC4, plan §6 and T019/T021 (contradicts).
- [X] T059 Test delayed admission with the existing 420-second queue fixture. In `synthetic_control/admission.py` and `synthetic_app.tf` anchor the execution-scoped missing-completion alert to original dispatch + 1,800 seconds, not admission + 1,800. Verify the threshold before and at expiry, controller-only completion correlation and content-free telemetry; update the runbook per FR-019, plan §7 and T015/T033 (partial).

## Phase 13: US1 – Validate account labels and prove application-only preservation (P1)

Independent test: a reviewed no-op and image-only application update succeed
against a frozen mock allocation. Invalid proof never reaches apply.
For both account types, preflight and the private client must agree at
63 and 64 characters. T070–T071 extend T005/T021; IDs preserve prior history.

- [X] T060 [P] [US1] Add failing plan and apply cases in `code/tools/tests/test_terraform_delivery.py` for both eligible apps, no-op, incomplete inventory, changed service output, protected network/DNS/monitoring drift, inherited access changes, grants, unknowns, moves, imports, mixed lifecycle, stale proof, swapped bytes, lost freeze and missing fresh whole-configuration approval (FR-001/002/004/005, SC-001/002/007).
- [X] T061 [P] [US1] Exercise a read-only same-root #252 consumer in `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`: all six fields match the sole allocation, no added grants or resources, absent when off. Preserve existing disabled and retirement tests (FR-002, SC-007).
- [X] T062 [US1] After T060, derive the closed preservation class in `code/tools/scripts/synthetic_plan.py` using [data-model.md: Plan.class, Plan.boundary_sha256](data-model.md#preservation-proof) and the [saved-plan rules](contracts/evaluation.md#preservation-only-saved-plans); compare complete authenticated observations and exact app image/manifest changes. Reject uncertain proof without fallback; preserve isolated lifecycle classes (FR-001/002/005, SC-007).
- [X] T063 [US1] After T062, bind that proof and class into the protected manifest in `code/tools/scripts/terraform_delivery.py`; revalidate identical saved bytes, fresh evidence, state, expiry, lock, idle, freeze and all approvals at apply. Use doubles for the positive proof source only; no live fallback. Update `docs/runbooks/terraform-delivery.md` with denial and recovery, retaining #251 (FR-001–FR-005, SC-001/002/007).
- [X] T070 [P] [US1] Add a failing parameterized regression in `code/tools/tests/test_validate_environment.py` and `code/tools/tests/test_synthetic_worker.py` for `names.model` and `names.language` independently. For each, a valid 63-character label must pass both configuration and private-host checks; 64 must fail both. Use matching private DNS doubles, check the exact field and `invalid_format` without echoing the label, and require rejection before provisioning (FR-001/010, US1/AC10, SC-001, T005/T021).
- [X] T071 [US1] After T070, cap the shared `ACCOUNT` full match in `code/tools/scripts/synthetic_evidence.py` at 63 total characters for model and Language per [data-model.md: Environment.names](data-model.md#evaluation-environment-and-evidence). Preserve existing syntax, uniqueness, other names and `code/tools/synthetic_protocol.py` hostname and address checks. Rerun both boundary pairs and the disabled-configuration cases (FR-001/010, US1/AC10, SC-001).

## Phase 14: US2 – Resolve one original Start offline (P1)

Independent test: one verified operation yields exactly one binding, revoked
results permit only named cleanup, and unknown starts cannot release the slot.

- [X] T064 [P] [US2] Add failing offline transport tests in `code/backend/tests/contract/test_synthetic_azure.py` for single authenticated Start, direct and pending-to-bound replies, invalid or substituted references, redirects, wrong scope/job, malformed or excessive waits and bodies, permission refusal, lost replies and no credential or handle disclosure (FR-011/016/021, SC-003/004).
- [X] T065 [P] [US2] Add failing fake-clock and conditional-store cases in `code/tools/tests/test_synthetic_controller.py` for claim before binding, duplicate and conflicting names, both cancellation orderings, expiry during reads, exhausted bounds, stale fence, restart with intact or uncertain state, named Stop and no slot release without exit proof (FR-016/019/020, SC-003/004).
- [X] T066 [US2] After T064–T065, implement the [original-operation interface](contracts/evaluation.md#original-operation-resolution) in `code/tools/synthetic_control/azure.py` and `admission.py`. Bind [data-model.md: Execution.operation, Execution.host_id, Execution.fence](data-model.md#execution-and-result) on conditional writes. Keep the existing live adapter closed on unsupported 202 and inject only an offline authenticated observer. No new permission, guessed provider schema or configurable live route (FR-011/016/019, SC-003/004).
- [X] T067 [US2] After T066, integrate bounded observation and pending reporting in `code/tools/synthetic_control/execution.py`; persist poll reservations, recheck the fence after I/O, quarantine uncertainty across restart and allow only named cleanup after revocation. Preserve [data-model.md: Release.profile, Release.expected_calls](data-model.md#reviewed-revision) through binding and verification of both profiles. Verify the protected caller and supervisor never claim early, relaunch or extend expiry. Update `docs/runbooks/synthetic-evaluation.md` with recovery and #250 evidence limits (FR-011/016/019–FR-021, SC-003/004).

## Phase 15: US3 – Guard the revised handoff (P2)

- [X] T068 [US3] Extend `code/tools/tests/test_static_checks.py` with in-memory mutations of the active spec (including FR-002/024 and SC-007/008), plan, tasks (T028/T030), contract, quickstart, runbook and `docs/testing.md`. Reject obsolete foundation coupling, inverted dependencies or missing exact-revision T033 before #252 integration and merge. Permit only explicitly historical statements; verify both activation holds and privacy/release gates (FR-023/024, SC-008).
- [X] T069 [US3] After T061, T063, T067, T068 and T071, prove the [disabled increment matrix](quickstart.md#disabled-increment-proof) offline. Compare every environment, workflow permission, trigger and image context against the current base in `code/tools/tests/test_static_checks.py`; exercise omitted, off, invalid, upgrade and rollback fixtures in `code/tools/tests/test_terraform_delivery.py` and `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`. In `code/tools/tests/test_synthetic_control.py` verify each hold independently, stale manifests, uncertain records, and separate smoke/suite paths. Require unchanged ordinary behavior and zero new live calls, privacy effects, grants, provisioning, publication, writes or cost. Run repository checks; link evidence, base/head and owner in `specs/192-azure-synthetic-evaluation/gates.md`, then reconverge and request independent code/spec review (FR-001, US1/AC11, SC-001–SC-008; Constitution X/XIII).

T060/T061/T070 and T064/T065 are parallel test groups within their phases. T068
can be verified with document fixtures alone. Complete one phase per session.
Do not implement any of T060–T071 before the revised design is approved.

## Phase 16: US1 – Verify first deployment and joint exposure (P1)

After renewed approval only. Execute T072–T077 in order, one green commit
per task, tests first within each task. No parallel pushes: the checks use
shared fixtures and integrated state. For each task run the applicable
[offline commands](quickstart.md#offline-after-implementation) named below;
record observed results in ledger history with `gates.py log`. No live
initialization, service call, build-record implementation, new permission,
workflow, publication or activation.

- [X] T072 [US1] Model the deployment-only conditional creation, infinite lease and readback in `code/backend/tests/contract/test_synthetic_azure.py` using the existing `code/tools/synthetic_control/azure.py` Blob adapter and a fake store. Verify [data-model.md: Execution.fence](data-model.md#execution-and-result) and the [deployment contract](contracts/evaluation.md#request-admission-and-observation). Update `docs/runbooks/terraform-delivery.md`. Run the quickstart backend pytest command: one fresh leased record works through rotation; absent lease, stale ETag, lost replies, restore and restart fail closed without boot creation, repair or reacquisition (FR-019, SC-004).
- [X] T073 [US1] Price [data-model.md: Sizing.k, Sizing.maxima, Sizing.schedule, Sizing.prices, Sizing.cost_controls, Sizing.fingerprint](data-model.md#capacity-and-cost) for both workloads in `code/tools/scripts/synthetic_evidence.py` and `code/infra/terraform/app_environment/variables.tf`. Pair `code/tools/tests/test_synthetic_evidence.py`, `synthetic_fixtures.py`, `test_terraform_delivery.py`, the root `tests/synthetic_evaluation.tftest.hcl` and `docs/runbooks/synthetic-evaluation.md`. Run the quickstart tools pytest and Terraform tests: asymmetric rates and maxima, abandoned calls and backlog count; exact joint floor passes, underpricing fails at both gates, residual cost remains separate, off stays unchanged (FR-004/005, SC-001/002).

## Phase 17: US2 – Authenticate promotion and prove success (P1)

- [X] T074 [US2] Keep [data-model.md: Release.control_sha](data-model.md#reviewed-revision) publisher-only. Bind [data-model.md: Promotion.run_control_sha](data-model.md#protected-promotion) via the protected promotion fixture in `code/tools/scripts/synthetic_control.py`, `synthetic_publication.py`, `synthetic_evidence.py`, `terraform_delivery.py`, `code/tools/synthetic_control/azure.py`, `code/tools/synthetic_protocol.py` and `code/infra/terraform/app_environment/{variables,synthetic_control}.tf`. Update `code/tools/tests/{synthetic_fixtures,test_synthetic_control,test_synthetic_publication,test_terraform_delivery}.py`, `code/backend/tests/contract/test_synthetic_azure.py`, root `tests/synthetic_evaluation.tftest.hcl` and `docs/runbooks/synthetic-evaluation.md` together. Run both quickstart pytest commands and Terraform tests: different explicitly approved revisions work, unapproved main drift, swaps, omission, zero and replay fail before credentials or work; no self-referential commit, provenance fallback or live wiring (FR-014–018, SC-003).
- [X] T075 [US2] In `code/tools/scripts/synthetic_control.py` verify [data-model.md: Promotion.manifest_sha256](data-model.md#protected-promotion) from independent protected deployment evidence before parsing supplied bytes or choosing an origin. Use only injected offline evidence, refusing absent authority. Pair `code/tools/tests/test_synthetic_control.py`, `synthetic_fixtures.py` and `docs/runbooks/terraform-delivery.md`. Run quickstart tools pytest: accept the exact approved manifest and origin, refuse swapped manifest plus matching caller hash, malformed, stale or cross-environment evidence with zero token requests or outbound control calls (FR-014/018, SC-003).
- [X] T076 [US2] In `code/tools/synthetic_control/{execution,admission}.py` require timely named success and consistent exit proof before projection and confirmation, preserving signed receipt, fence, commit timestamp and separate cleanup under [data-model.md: Execution.host_id, Execution.status, Execution.terminated_at, Execution.decided_at, Execution.pending_calls](data-model.md#execution-and-result). Pair `code/tools/tests/{test_synthetic_controller,test_synthetic_control,synthetic_fixtures}.py`, `code/backend/tests/contract/test_synthetic_azure.py` and `docs/runbooks/synthetic-evaluation.md` including the run sequence. Run both quickstart pytest commands: running then failed, missing receipt, nonzero, stale, contradictory, lost or late proof never pass; verified timely direct and async success passes exactly once, no early reuse or extra work after restart (FR-016/019/020, SC-003/004).

## Phase 18: US3 – Recheck the disabled handoff (P2)

- [X] T077 [US3] Repeat T068/T069 in `code/tools/tests/{test_static_checks,test_terraform_delivery,test_synthetic_control}.py` and the root `tests/synthetic_evaluation.tftest.hcl` for the final revision. Run all [quickstart offline commands](quickstart.md#offline-after-implementation) and compare the [disabled matrix](quickstart.md#disabled-increment-proof) to current main. Require unchanged ordinary behavior, no new live effects, independent #183, both holds and #252 exact-revision T033 intact. Link head, base, owner and results in `specs/192-azure-synthetic-evaluation/gates.md` via `gates.py log`; reconverge before independent review (FR-001/023/024, SC-001–008).

## Phase 19: Convergence

- [X] T078 [US1] Reproduce E4981008970 in `code/tools/tests/test_terraform_delivery.py` with distinct delivery and deployed dispatch revisions. In `code/tools/scripts/{terraform_delivery,synthetic_plan}.py` preserve the independently verified controller binding for no-op and application-only plans through locked apply; refuse missing, conflicting or changed proof without falling back to promotion. Retain checkout, review and saved-plan identity and test explicit promotion separately. Update `docs/runbooks/terraform-delivery.md` and record offline results in ledger history (FR-002/005/018, SC-007, T062/T063/T074; partial).

## Phase 20: Convergence

- [X] T079 [US1] Constrain explicit controller rotation in `code/tools/scripts/synthetic_plan.py` to an exact before-to-after controller delta. Permit only reviewed image, `RELEASE`, and `RUN_CONTROL_SHA` changes and preserve every other frozen controller field; add the failing and passing regressions to `code/tools/tests/test_terraform_delivery.py` for FR-002/005/018 and SC-007.
- [X] T080 [US1] Add explicit image-only promotion and preserved-deployment destroy regressions to `code/tools/tests/test_terraform_delivery.py`; image-only promotion must preserve all unrelated controller fields and reject mismatched prior or proposed revisions, while destroy must be refused before preservation evidence or apply (FR-002/005/018, SC-007).
- [X] T081 [US3] Repeat T068/T069/T077 on integrated head `08b32825ddbafb7068c7d57e4ddf39c38fb2abb8` against current base `a3345df247971d3419b83df2fd3cfd8fca61a356`. Run the quickstart offline matrix, Terraform mock state upgrade/off/rollback replay and workflow/image inventory; require unchanged ordinary behavior, no live effects, both holds and the #252 exact-revision T033 handoff, then log base, head, owner and results in `gates.md` per FR-001/023/024 and SC-001–SC-008.

## Phase 21: Convergence

- [X] T082 Reproduce and repair the approved offline batch: restrict rotation to exact reviewed template changes in `code/tools/scripts/synthetic_plan.py`, check profile invariants before archive acceptance, distinguish receipt time from expiry, retain the existing conditional freeze and definitive non-launch rules. Exercise delivery, publication, controller and backend ARM doubles at both boundaries, including negative cases. Record checks and separate material decisions in ledger history; no authority, pricing model, storage protocol or activation change (FR-002/005/015/016/019/020, SC-003/004/007).

## Phase 22: US1 – Price records and validate protected inputs (P1)

Only after renewed human approval. Follow phase order, not numeric order:
T083 → T088 → T089 → T084–T087 (stable IDs). Make one green
commit per task, regression first within each task. Shared fixtures and
recovery state preclude parallel pushes. Use the [offline commands](quickstart.md#offline-after-implementation)
and [pass 15 cases](quickstart.md#pass-15-regressions) below. For every
documentation change also run `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
from the native CI job; require valid links, titles and rendered diagrams.
Record observed evidence in ledger history or `research.md`, never here.

- [X] T083 [US1] First reproduce the four CI/backlog vectors and multi-document rounding in `code/tools/tests/{synthetic_fixtures,test_synthetic_evidence,test_terraform_delivery}.py` and `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`. Correct `code/tools/scripts/synthetic_evidence.py` and the root `synthetic_evaluation.tf` together per [data-model.md: Sizing.maxima, Sizing.prices, Sizing.prices.per_language_transaction, Sizing.schedule, Sizing.cost_controls, Sizing.fingerprint](data-model.md#capacity-and-cost); update `docs/runbooks/synthetic-evaluation.md`. Run quickstart tools pytest and mocked Terraform tests: exact 0.44/0.54/0.50/0.60 floors pass, each one millionth below fails; both delivery gates reject stale unit evidence, abandoned calls receive no discount and residual and call limits do not change (FR-004/005, US1/AC12, SC-002).

- [X] T088 [US1] After T083, reproduce identical substitutions across plan views and changes in `code/tools/tests/test_terraform_delivery.py`. Bind [data-model.md: Plan.root_data, Plan.class, Plan.boundary_sha256](data-model.md#preservation-proof) in `code/tools/scripts/{synthetic_plan,terraform_delivery}.py` and update `docs/runbooks/terraform-delivery.md`. Run quickstart tools pytest: verify exact independent observations at plan and saved-plan apply, reject all unbound or drifting data and retain authenticated no-op and pinned app-only updates without exposing state (FR-005, US1/AC13, SC-002).
- [X] T089 [US1] After T088, reproduce unknown and malformed nested members in both settings groups in `code/tools/tests/{test_validate_environment,test_synthetic_evidence}.py`. Enforce the [configuration contract](contracts/evaluation.md#configuration-validation) in `code/tools/scripts/{validate_environment,synthetic_evidence}.py`. Run quickstart tools pytest: assert rejection and recursive scan categories without echoing names or values in any output; preserve validated leaf exemptions and absent/off behavior (FR-005, US1/AC14, SC-001/002).

## Phase 23: US2 – Prove restart state and isolate cleanup (P1)

Requires all of Phase 22, including T088 and T089.

- [X] T084 [US2] After T083, reproduce same-fence cancellation rollback and visible-but-unacknowledged direct and async writes in `code/tools/tests/test_synthetic_controller.py` and `code/backend/tests/contract/test_synthetic_azure.py`. In `code/tools/synthetic_control/{admission,execution,azure}.py` enforce [data-model.md: Continuity.scope, Continuity.version, Continuity.state_digest, Continuity.freshness, Execution.operation_ack](data-model.md#restart-continuity) with an injected offline verifier only. Update `docs/runbooks/terraform-delivery.md`. Both quickstart pytest commands must show only independently current idle state reaches ordinary checks, no stale, lost or replayed proof permits admission, no recovered work or inferred non-launch, and only already-verified fenced named cleanup on uncertainty (FR-016/019/020, US2/AC12, SC-003/004).
- [X] T085 [US2] After T084, reproduce late conflicts with outstanding reads and interrupted Stop before, during and after handoff in `code/tools/tests/test_synthetic_controller.py` and `code/backend/tests/contract/test_synthetic_azure.py`. Update `code/tools/synthetic_control/{execution,admission,azure}.py`, `code/tools/synthetic_protocol.py` and `docs/runbooks/synthetic-evaluation.md` per [data-model.md: Execution.operation, Execution.host_id, Execution.fence, Execution.cleanup, Execution.stop_attempt, Execution.stop_delivery](data-model.md#execution-and-result). Both quickstart pytest commands must show only the matching read retires its marker, one fenced transmission for a provably unsent named Stop across restart and racing reconcilers, quarantine without resend on uncertainty, no stale or rival Stop, resumed claim or changed verdict (FR-016/019/020, US2/AC13–14, SC-004).
- [X] T086 [US2] After T085, add consistent suite and cross-target regressions in `code/tools/tests/{test_synthetic_evidence,test_synthetic_publication,test_synthetic_worker,test_synthetic_control,test_terraform_delivery}.py` and `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`. Require smoke only in `code/tools/scripts/{synthetic_publication,synthetic_evidence,terraform_delivery}.py`, `code/tools/synthetic_control/azure.py` and `code/infra/terraform/app_environment/synthetic_evaluation.tf` per [data-model.md: Release.profile, Release.source_sha, Release.digest, Release.fixture_hash, Release.expected_counts, Release.expected_calls](data-model.md#reviewed-revision); update `docs/runbooks/synthetic-evaluation.md`. Run quickstart tools pytest and mocked Terraform tests: refuse missing proof, substitutions and any suite at each configuration, publication, promotion, provisioning and dispatch gate. Retain smoke positives and isolated suite receipt doubles only. No real evaluator, provenance service or grant (FR-015/016/018/022/024, US2/AC15, SC-003/005/008).

## Phase 24: US3 – Recheck the disabled handoff (P2)

- [X] T087 [US3] After T086, repeat T068/T069/T077/T081 with `code/tools/tests/{test_static_checks,test_terraform_delivery,test_synthetic_control}.py`, `code/backend/tests/contract/test_synthetic_azure.py` and `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`. Run all quickstart offline commands and compare the integrated head to current main: unchanged defaults, invalid-input refusal, upgrade and rollback, no new live effects, #250/#251 holds and #183 independence with #252 live T033 intact. Link tested revisions, owner and evidence in `specs/192-azure-synthetic-evaluation/gates.md`; reconverge and obtain independent reviews. No publication or live verification (FR-001/023/024, SC-001–SC-008).

## Phase 25: Convergence

- [ ] T090 Correct the release-profile paragraph in `docs/runbooks/terraform-delivery.md` so plan, apply, promotion and dispatch admit only the reviewed `smoke` profile (trusted fixture hash, one case, three checks, one call per provider operation) and state that `suite` exists only as isolated receipt doubles and #252's separately reviewed future target that every gate refuses; check it against `release_profile_errors` in `code/tools/scripts/synthetic_evidence.py` and `docs/runbooks/synthetic-evaluation.md`, run `code/tools/tests/test_static_checks.py`, expect no runbook wording that admits a suite, and record the result with `gates.py log` per FR-022, data-model.md#reviewed-revision and Constitution III (contradicts)
- [ ] T091 Restrict the `synthetic_setting` redaction heads in `code/tools/scripts/validate_environment.py` to each group's declared containers (`release`, `evidence`, `names` and `sizing` for `synthetic_evaluation`; none for `synthetic_controller`) so a secret-like value under an unknown `controller`, `job`, `release` or `sizing` member is reported only at its settings group; first add a failing regression in `code/tools/tests/test_validate_environment.py` asserting the reported setting paths and that no value or unknown name appears, then run the quickstart tools selection with unchanged known-path exemptions and record the result with `gates.py log` per contracts/evaluation.md#configuration-validation and US1/AC14 (contradicts)
