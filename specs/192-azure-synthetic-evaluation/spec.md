# Feature Specification: Protected synthetic evaluations on Azure

**Feature Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75`

**Created**: 2026-12-15

**Issue**: #192

**Status**: Draft

**Input**: User description: "Issue #192: [Feature]: Run protected synthetic evaluations on Azure using the existing Terraform stack and GitHub-hosted runners"

## Context

The synthetic/non-personal foundation (#119, PR #183) and this default-off
infrastructure (#192, PR #193) are independent. Neither waits for the other.
The foundation needs no evaluation outputs, AI grants, protected runner or
live qualification to build, validate, merge or operate. It retains private
storage, expiry, deletion and recovery without enabling model processing or
real-data ingestion.

The later [model increment #252](https://github.com/PerfectThymeTech/allegro/issues/252)
depends on both. It owns the actual de-identification suite (historical
consumer task T033) and only the AI integration and grants formerly in T046.
This feature replaces the proposed VNet-connected CI runner: the live
synthetic evaluation runs **inside Azure**, as an on-demand workload with
private connectivity. The GitHub-hosted workflow deploys, starts and observes
the workload through Azure Resource Manager (ARM) and verifies the run
together with the isolated application. No special,
self-hosted or VNet-injected runner is needed.

Deployment and evaluation are different operations. ARM provisions the model
account, the model deployment and the workload, and starts the workload, but
it doesn't proxy inference or Language requests. Only the Azure workload needs
private connectivity to those services. The hosted runner already reaches
Terraform state and saved plans through the authenticated Blob endpoint
([Terraform state](../../docs/runbooks/terraform-state.md)).

This feature delivers the infrastructure, the protected orchestration, the
reviewed image handoff, a synthetic smoke fixture, and the runbook. It
doesn't run the T033 suite and doesn't authorize provisioning by itself:
provisioning still waits for the evidence gate (FR-004) and a reviewed plan.
The revised design requires fresh implementation approval for disabled code
and offline tests only. No publication, deployment, permission expansion,
activation or live result is authorized.

This is a reversible pre-production increment, not a rollout. Under
[Constitution X and XI](../../.specify/memory/constitution.md#x-specification-before-code)
only a human may approve moving the three Enhanced domain design reviews
past implementation and merge. See the [proposed record](gates.md#proposed-review-deferral).
Every deferred owner must review the resulting revision and resolve findings
before first activation **or any affected live operation, whichever is earlier**.
That includes publication, live planning, provisioning, deployment and
qualification. Each action still needs separate authorization.

## Clarifications

### Session 2026-12-21

[Pass 15, Q1 A for both](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897123265)
at `637b070a` refines the following commitments. The
[continuation](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897448995)
requires a revised proposal, not implementation.

- Q: What is a billable Language unit? → A: Each started 1,000-character
  text record **within each document**, separately for detection and PII,
  for both CI and backlog. Include abandoned calls. Preserve call limits.
- Q: What permits restart admission? → A: Independent authenticated proof
  that the protected state is current. Otherwise quarantine, allowing only
  already-verified named cleanup. No new access or recovery by assumption.
- Q: Which runs may this worker accept? → A: Smoke only. The real suite
  belongs to #252; a simulated suite is not deployment evidence.
- Q: What anchors the inputs to an application-only change? → A: Compare
  all relevant data reads with the independently authenticated baseline
  again at both gates, not just with each other.
- Q: How should unknown settings be handled? → A: Reject them and check
  their contents for sensitive material without disclosing keys or values.
- Q: When may interrupted cleanup continue? → A: Only for a verified
  named Stop proven never sent. Quarantine possible delivery. Keep
  permissions unchanged pending independent provider and owner evidence.

### Session 2026-12-18

Maintainer decisions for the disabled revision, subject to fresh design
approval. The stricter success criterion supersedes the earlier timing answer
for passing runs; failed runs can still require cleanup after expiry.

- Q: Who establishes the first admission lock? → A: Only separately authorized deployment, never the controller on startup or recovery.
- Q: When can a passing result be proposed? → A: Only after verified successful termination of the exact execution with matching end time and exit code zero, before the original deadline.
- Q: Which demand must the estimate cover? → A: Both the application backlog and CI, including abandoned calls.
- Q: Which control revision authorizes a run? → A: The exact revision independently approved at promotion, separate from the publisher revision.
- Q: What authenticates the deployed destination? → A: A deployment manifest hash authenticated independently of the caller and manifest.

### Session 2026-12-17

[Maintainer direction](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7789665595)
after [independent review](https://github.com/PerfectThymeTech/allegro/pull/193#pullrequestreview-6382370138):

- Q: Which increment consumes this path? → A: [#252 depends on #119 and #192](https://github.com/PerfectThymeTech/allegro/issues/192#issuecomment-7788079552).
  Live T033 on its exact reviewed revision precedes #252 model integration
  and merge, not the [foundation](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7788079656).
- Q: Which fixes must be demonstrated before merge? → A: Both original-operation
  resolution with fenced cleanup and protected application-only preservation,
  offline. Retain the entire configuration review, frozen admission and
  [#250](https://github.com/PerfectThymeTech/allegro/issues/250) and
  [#251](https://github.com/PerfectThymeTech/allegro/issues/251) activation holds.
  No assumed Azure semantics, new permissions or real consumer grants.
- Q: Which account names must preflight accept? → A: Apply the
  [private-client limit](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4955301816)
  to both model and Language account labels. Include the 63/64 boundary
  regression in the design for independent review, not implementation approval.
- Q: Does applying constitution v5 approve deferral? → A: No. The maintainer
  requested an eligibility assessment and a single proposal for human decision
  on the revised design, tasks and three specific deferrals. Preserve all
  previously approved controls, both activation holds and #252 qualification.

### Session 2026-12-15

**Historical answers.** The 2026-12-17 decision supersedes the #183 consumer
and sequencing references below. The controls and evidence remain required.

[Round 1 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7719184202)
for `18b64ae` clarify requirements only. They are neither evidence nor approval
to implement or deploy. T033 remains blocked pending verification.

- Q: Who owns the evaluation services? → A: Q1 A. #192 owns one model account,
  deployment and Language resource. T046 reuses their outputs and owns only
  application resources. Size for both workloads, separate from runtime
  allocations, without giving CI access to application data.
- Q: What gates provisioning? → A: Q2 C. Validate a reviewed, non-sensitive
  repository record at plan time and require platform-owner confirmation
  at protected apply. Neither check replaces the other.
- Q: Who controls runs? → A: Q3 A. The protected `int-evaluation` environment
  requires reviewers. Its dedicated federated identity can only start, stop
  and read the one synthetic workload, not change infrastructure or override reviewed inputs.
- Q: How are unmerged revisions evaluated? → A: Q4 A. Verify review of the
  exact SHA before building it without Azure credentials. A separate job
  publishes the image and binds its immutable digest to that SHA. A changed
  revision needs fresh review.
- Q: What limits apply? → A: Q5 A. One concurrent run, at most 30 minutes
  and 500 model requests per run, zero automatic retries. Exceeding any
  bound fails the run.

[Round 2 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7727891449)
for `0b6bd73` clarify requirements only. The maintainer retains model
selection and approval. T033 remains blocked until prerequisites are verified.

- Q: When is evidence stale? → A: Q1 A. Check at plan and again at apply.
  Reject items older than 30 days or past an earlier stated expiry. Changed
  capacity, terms or workload assumptions require new evidence and sizing
  immediately.
- Q: What may GitHub report outside Sweden Central? → A: Q2 A. Only status,
  commit SHA, image digest, model version, a non-sensitive execution reference
  and aggregate counts. Underlying results and Azure logs stay in Sweden
  Central. No reports or logs may contain sample content. The processing
  boundary is unchanged.
- Q: How should the runbook open? → A: Q3 A. First show deployment and
  data paths from left to right across GitHub, the Azure control plane and
  the private workload. Then show review, run start, observation and
  reporting from top to bottom.

[Analysis pass 1 answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731692895)
on `bf2d2db` refine the requirements, not implementation approval.

- Q: What runs? → A: App. Only a synthetic entry point, never the normal API,
  stores or boot path. Reuse #183's actual transformation and reviewed fixtures
  for T033. One authorization per exact binding.
- Q: What safeguard should be assessed? → A: Guard. Assess native guarantees
  first; any additional safeguard needs separate review before adoption.
- Q: What delivery changes are in scope? → A: Gap. Preserve hosted deployment;
  specify only missing trusted dispatch, build, publication and run boundaries.
- Q: Who records the handoff? → A: #183's maintainer records the merged
  prerequisite and deployment references. Pass 5 replaces the earlier
  [separate qualification procedure](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949).

[Revised pass 3 answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7743647847)
supersede the evidence hold on `37181bd`, not the provisioning gates.

- Q: Who proves the run? → A: The protected workflow and isolated application
  may jointly prove one reviewed SHA, digest, authorization, execution and
  verified summary. ARM alone need not supply this proof.
- Q: What must finish within 30 minutes? → A: Evaluation work and verdict,
  including queueing and startup in the budget. Request termination on expiry;
  confirm actual shutdown separately before admitting any subsequent run.

[Pass 5 decisions on `c236f1a`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7751694124)
replace the platform-proof holds, not the normal provisioning checks.

- Q: When is controller review required? → A: Before deployment, on the
  actual code, promotion and permissions. No separate platform certification.
- Q: What identifies a run? → A: Q2 A. Dedicated identity, reviewed source and
  pinned image, exact execution, one authenticated claim and signed receipt,
  not measured-instance attestation.
- Q: What expires? → A: Q3 A. Cancel locally and durably revoke by the
  dispatch deadline. Stop the named execution as soon as identifiable;
  pending remote work prevents reuse, not implementation.
- Q: What allows reuse and controls cost? → A: Q4 B. Corroborated terminal
  status and no pending work; bounded resources and owner-reviewed priced
  exposure, alerts and escalation, not a guaranteed final bill.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review and deploy the isolated evaluation environment (Priority: P1)

A platform owner records dated evidence for the selected model, Language
capacity, private access, data handling, geography and retention. Then they
plan the synthetic evaluation environment for `int` with the existing
infrastructure workflow on a GitHub-hosted runner, review the saved plan, and
approve the protected apply. No new runner is operated.

**Why this priority**: nothing else can run until the environment exists, and
nothing may exist until the evidence is recorded and the plan reviewed.

**Independent Test**: with complete evidence, the existing workflow produces a
reviewable plan on a hosted runner that adds only the evaluation resources,
then applies it after protected approval. With missing or insufficient
evidence, the plan or apply is refused before any resource is created.

**Acceptance Scenarios**:

1. **Given** complete, dated platform-owner evidence and recalculated sizing,
   **When** the platform owner runs the existing infrastructure workflow for
   `int` on a GitHub-hosted runner, **Then** a saved plan is produced that
   adds the evaluation allocation, the Language checks and the evaluation
   workload, and changes no existing application resources or consumer grants.
2. **Given** a reviewed plan, **When** the platform owner confirms the
   evidence and sizing at protected apply and the apply is approved,
   **Then** the evaluation environment exists in Sweden Central with no public
   inference or Language endpoint.
3. **Given** missing, undated, stale or insufficient evidence (including a
   public catalogue listing alone), **When** anyone plans or applies the
   evaluation environment, **Then** the run fails with a reason that names the
   invalid or missing item, and no evaluation resource is created or changed.
4. **Given** the evaluation environment is deployed, **When** the synthetic
   connectivity probes run, **Then** they show that the workload reaches the
   model and Language services privately and that the services refuse access
   from outside the private network.
5. **Given** a valid record and reviewed plan, **When** the platform owner
   has not confirmed the evidence at protected apply, **Then** apply is blocked.
6. **Given** evidence valid at plan time, **When** an item passes its age
   limit or expiry before apply, **Then** apply fails without changing resources.
   A change in capacity, terms or workload assumptions has the same effect
   even if the evidence is only a day old.
7. **Given** default settings and no deployed images or subscription inputs,
   **When** contributors build and test offline, **Then** the existing
   environment is unchanged, no evaluation is enabled and no live calls occur.
8. **Given** missing independent controller review, **When** deployment is
   requested, **Then** it is refused. Missing owner-reviewed cost controls
   prevent enabling runs even after deployment.
9. **Given** an existing frozen, idle allocation, **When** an independently
   reviewed application-only update preserves every protected dependency,
   output and effective permission, **Then** protected delivery accepts the
   exact saved plan only after repeating the proof at apply. Missing proof,
   drift, unknown effects, grants or mixed lifecycle changes block both stages.
10. **Given** an otherwise valid enabled configuration, **When** either the
    model or Language account label is 63 characters long, **Then** it passes
    the name check. At 64 characters, reject that field before provisioning,
    without truncating it, echoing its value or relaxing the private client.
11. **Given** the reviewed baseline and every environment, **When** this
    increment is installed, upgraded or rolled back with absent, off or
    invalid settings, **Then** existing service behavior and access remain
    intact. Invalid input fails before effects. No new live processing,
    disclosure, permissions, infrastructure, publication, writes or charges
    result. Uncertainty about isolation or reversibility blocks deferral.
12. **Given** independent CI and backlog document bounds, **When** either
    crosses 1,000 characters, **Then** its Language record count increases
    for every affected document and operation. Plan and saved-plan apply
    reject any estimate below the recomputed joint minimum.
13. **Given** an application-only change, **When** the same substituted
    input appears before and after the change, **Then** both gates refuse
    it unless the complete inputs match independent current evidence.
14. **Given** an unknown member in either evaluation or controller settings,
    **When** validation runs, **Then** reject it, check nested contents for
    sensitive material and report only safe categories and known locations.

---

### User Story 2 - Run a bounded evaluation for an exact reviewed revision (Priority: P1)

A maintainer selects an exact reviewed commit, including an unmerged pull
request revision. The protected workflow verifies the review, builds and
publishes the image in separate jobs, and verifies its immutable digest
against that commit. It starts one bounded Azure run, waits for it to
finish, and records a content-free result.

**Why this priority**: this is the protected path T033 needs; without it the
environment has no safe way to be used.

**Independent Test**: start the protected workflow for a reviewed revision
with the reviewed synthetic smoke fixture and see a passing, content-free
result; start it for an unreviewed, changed or mismatched revision and see it
refused without any Azure execution.

**Acceptance Scenarios**:

1. **Given** an approved, unmerged SHA, **When** a maintainer dispatches
   the workflow and reviewers approve the verified SHA and digest, **Then**
   exactly one bounded run starts. GitHub receives only the content-free
   summary defined in FR-021.
2. **Given** a commit without a recorded review approval for that exact
   commit, or an image whose digest differs from the one built from that
   commit, **When** anyone starts the workflow, **Then** it refuses before
   starting any Azure execution.
3. **Given** a reviewed commit followed by a new commit on the same pull
   request, **When** the new commit is selected, **Then** the workflow refuses
   until the new commit is reviewed.
4. **Given** a run that times out, is cancelled, fails, produces no result, or
   reports a revision or digest other than the one requested, **When** the
   workflow finishes, **Then** the outcome is a failure, never a pass.
5. **Given** a pull request from an untrusted source, **When** its checks run,
   **Then** they have no Azure privileges and can't start or change the
   evaluation workload.
6. **Given** a reviewed revision, **When** required environment approval is
   missing or the request overrides reviewed inputs, **Then** no run starts.
7. **Given** a consumed authorization, **When** it is replayed or a cancellation
   for an older run arrives, **Then** no new evaluation starts and the wrong
   execution is never stopped.
8. **Given** a queued start or an outstanding call when time expires, **When**
   GitHub is unavailable, **Then** the application refuses expired work,
   cancels local operations, durably revokes access and permanently fails
   the unfinished run. It requests named stop as soon as possible and
   tracks outstanding remote work separately.
9. **Given** a failed verdict but no proof of shutdown, **When** another revision
   requests a run, **Then** admission remains closed until termination is
   confirmed and no work remains pending. Confirmation does not change the verdict.
10. **Given** a competing, replayed, untrusted or mismatched claim or receipt,
    **When** it arrives, **Then** it authorizes no work or passing result.
11. **Given** one Start accepted asynchronously, **When** only its authenticated
    operation proves one execution within bounds, **Then** bind once and allow
    the usual checks only while live. After revocation use the name only to
    stop and reconcile. Ambiguity or lost continuity closes admission across
    restarts without relaunch, enumeration, inferred identity or late success.
12. **Given** a restarted controller and an apparently idle slot, **When**
    the snapshot is stale even at the same fence, or independent proof is
    unavailable, **Then** no new run, work, unfreeze or reuse is permitted.
    A fresh verified idle state permits only the usual admission checks.
13. **Given** a verified execution and a conflicting late reply, **When**
    the matching observation completes, **Then** never replace the name,
    grant work or clear quarantine. Request cleanup only for the original
    verified execution, never a rival or a replacement.
14. **Given** an interrupted named Stop, **When** cleanup resumes, **Then**
    only durable proof of non-transmission and current target ownership
    permit sending it. Possible delivery stays quarantined without resend.
15. **Given** even a correctly described suite, **When** selected for this
    worker, **Then** refuse it before publication, provisioning or dispatch.

---

### User Story 3 - Hand the prerequisite over to #252 (Priority: P2)

The #252 maintainer can reference the merged prerequisite pull requests, the
evidence references and the reviewed-revision controls, so that T033's open
implementation question can be answered with the equivalent protected Azure
execution path.

**Why this priority**: model qualification needs Stories 1 and 2, but the
synthetic-only foundation does not.

**Independent Test**: the runbook and handoff note name the merged pull
request, the non-sensitive evidence references, the protected workflow and the
reviewed-revision controls, and distinguish the consumer from the foundation.

**Acceptance Scenarios**:

1. **Given** this feature is merged and verified, **When** the #252 maintainer
   reads the handoff, **Then** they find the merged pull request, the
   evidence references, the reviewed-revision controls and the replacement
   wording for the protected path in #252's plan, task dependencies and
   implementation question.
2. **Given** the handoff, **When** #252 prepares its model release, **Then**
   T033 stays open until the actual suite passes on that reviewed revision
   before integration and merge. Preserve FR-033, SC-014, privacy and release
   controls. No result or approval transfers from a smoke fixture or earlier SHA.
3. **Given** the runbook's opening diagrams, **When** an operator traces a
   run, **Then** they can distinguish deployment and run control from the
   private model and Language calls and see what returns to GitHub.
4. **Given** no AI services, **When** the foundation ships independently,
   **Then** it needs no T033 evidence, consumer binding or evaluation privilege.

### Edge Cases

- The evidence covers the model but not the Language checks, or covers
  inference geography but not retention: the gate refuses, naming each
  missing item.
- Sizing predates the evidence or covers only one of synthetic CI and the
  evaluation application: the gate refuses.
- The pinned model version is retired, unavailable or out of quota: the run
  fails; no other model or version is deployed or used automatically.
- A second start while a run is active fails, even for a different revision.
- Deployment, restart, scaling or replay starts no evaluation. A delayed
  request cannot acquire a fresh time budget or run after cancellation.
- A response arriving at or after expiry cannot be scored. Neither a late
  result nor cleanup can rescue a timeout. Request 500 is allowed within
  budget; attempting request 501 fails the run before sending it.
- The workflow loses contact with Azure while observing a run: the result is
  a failure; a later observation can't turn it into a pass.
- The image tag is moved to a different digest after review: the run uses
  only the reviewed digest, or refuses.
- The smoke fixture changes: the changed fixture needs a fresh review like
  any other revision.
- Teardown during a run requires cancellation (failure) and confirmed
  termination before removal. Uncertain shutdown blocks removal.
- #252 consumes existing outputs without duplicating resources or extending
  CI access. A requested grant is not an application-only update. Turning
  evaluation off to remove a prior allocation is not preservation.

## Requirements *(mandatory)*

### Functional Requirements

#### Infrastructure and delivery

- **FR-001**: The synthetic evaluation environment MUST be declared in the
  existing `app_environment` Terraform root and planned, reviewed and applied
  with the existing infrastructure workflow on GitHub-hosted runners. It MUST
  NOT need new runner labels, a runner fleet, or a self-hosted or
  VNet-injected runner. The path MUST default off: no evaluation resources,
  grants or live calls on a fresh disabled configuration. Building and
  automated offline testing MUST NOT require live credentials, deployed
  artifacts, tenant evidence or a separate platform review.
  Model and Language account names MUST each fit one DNS label of at most
  63 ASCII characters. Reject longer names during configuration validation
  before plan or apply, preserving the existing syntax and uniqueness rules.
  The disabled increment MUST stay inactive in every environment, including
  upgrades and rollback. Before merge, tests and configuration comparisons
  MUST prove unchanged ordinary behavior and no new live effects. A flag,
  missing workflow or reviewer assertion alone is insufficient.
- **FR-002**: The environment MUST reuse the existing network, private DNS,
  managed identity, model deployment and monitoring patterns, and MUST be
  deployable independently of both foundation and model consumer. #192 is the sole
  owner of one dedicated evaluation model account, its deployment and one
  Language resource. #252 MUST reuse their outputs with its separately
  reviewed identity and grants. A protected application-only plan MUST prove
  at plan and apply that evaluation inventory, outputs, isolation, routing,
  endpoints, DNS, monitoring, identities and effective access remain complete,
  unchanged and drift-free. Reject unknown, deferred, mixed or unowned
  changes. Keep provisioning, rotation and retirement separate.
- **FR-003**: Every dependency of the delivery path that doesn't go through
  ARM (Terraform state, saved plans, image publishing and digest lookup) MUST
  be identified, and each MUST be shown to work from the current
  GitHub-hosted runner without private network access.

#### Evidence gate

- **FR-004**: Before any provisioning of evaluation resources, including the
  synthetic CI environment, the delivery path MUST verify dated platform-owner
  evidence for: model eligibility and applicable limits for the selected
  Global Standard model and version; usable TPM/RPM for the evaluation;
  English Language detection and PII capacity; private endpoint and managed
  identity support for both services; data handling; processing and storage
  geography; and monitoring, retention and deletion terms. Sizing MUST be
  recalculated from verified model and Language capacity for the combined
  demand of synthetic CI and the evaluation application. Plan and apply MUST
  validate a reviewed, non-sensitive repository record with each item's
  name, value or reference, owner and date. At plan and again at apply,
  reject each item older than 30 days or past its stated expiry, whichever
  comes first. Any change in capacity, terms or workload assumptions MUST
  require new evidence and recalculated sizing even within that window.
  Missing, unreviewed, undated, stale or insufficient evidence, or sizing
  not derived from it, MUST fail both checks and identify each deficient
  item. A public catalogue listing alone MUST NOT count as evidence.
- **FR-005**: Every apply MUST require both review of the Terraform plan
  and platform-owner confirmation of the evidence and recalculated sizing
  at protected apply. Before deploying the control service a second authorized
  user MUST independently review its actual code, separate promotion of the
  pinned image and narrowly scoped authority. Before enabling any runs the
  owner MUST review resource limits, priced exposure for both CI and the
  application backlog including abandoned calls and pending work,
  alert thresholds, recipients and escalation. Alerts are not a billing cap.
  Count started 1,000-character records **per document**, independently for
  each Language operation and workload. Never pool documents or refund
  abandoned work. Revalidate the dated unit price, sizing and joint floor
  at both protected gates. Request limits and residual charges are unchanged.
  Application-only delivery MUST retain whole-configuration review, owner
  approval, exact saved-plan identity, lock, expiry, freeze and positive idle
  checks. At plan and apply, all relevant data reads MUST match the reviewed
  baseline and fresh independent observations. Matching plan views alone
  are insufficient. Unknown evaluation or controller members MUST fail
  validation and undergo sensitive-content checks without revealing their
  names or values, even when nested. Neither fix lifts #250 or #251. Activation and new admission
  MUST remain blocked until both have reviewed implementation and evidence.

#### Model and Language allocation

- **FR-006**: The environment MUST provide a dedicated evaluation
  model allocation in Sweden Central: Global Standard, `gpt-6-luna` version
  `2026-09-22`, with automatic version upgrades disabled. No fallback model or
  other version MUST be deployed or used automatically.
- **FR-007**: The environment MUST provide independent English Azure AI
  Language detection and text PII checks in Sweden Central, separate from the
  model.
- **FR-008**: Both evaluation workloads MUST use allocations and quotas
  separate from the runtime. Sharing the evaluation services MUST NOT give
  synthetic CI or its Azure workload access to application data, stores or
  credentials. Production data MUST NOT be used.
- **FR-009**: Only model inference MAY be processed globally. The workload,
  Language checks, underlying results and Azure logs MUST stay in Sweden
  Central. Reporting the FR-021 summary on GitHub outside Sweden Central
  MUST NOT extend where evaluation data may be processed.
- **FR-010**: The model and Language services MUST have public network access
  disabled and be reachable only through private endpoints and private DNS.

#### Evaluation workload

- **FR-011**: The evaluation MUST run as an on-demand Azure workload with
  private connectivity, started and observed by a protected workflow through
  ARM. Lifecycle observations MAY be supplemented by authenticated application
  proof (FR-020). Only the isolated synthetic application entry point in Azure MAY call
  the evaluation services for CI. It MUST NOT run the suite on boot or use
  the normal API, store or maintenance paths. The runner MUST NOT call the
  evaluation services. For asynchronous Start the controller MUST observe
  only the authenticated operation returned by that single request within
  fixed time and request limits. No second Start or execution listing.
- **FR-012**: The workload MUST run under a dedicated managed identity with
  only the permissions it needs to call the evaluation model and Language
  checks, pull its image and authenticate its run messages. It MUST have
  no provisioned secrets, long-lived keys or production credentials.
- **FR-013**: After provisioning, synthetic probes MUST verify that the
  workload reaches the model and Language checks privately and that access
  from outside the private network is refused.

#### Reviewed revision control

- **FR-014**: A maintainer MUST manually dispatch the workflow from the
  default branch on standard GitHub-hosted runners for one exact commit SHA.
  Run control MUST require reviewer approval in the separate protected
  `int-evaluation` GitHub environment. Under existing Azure OIDC conventions,
  its dedicated federated identity MUST be limited to starting, stopping and
  reading runs of the one synthetic workload. Cancellation MUST target only
  the authorized execution. The identity MUST NOT change infrastructure,
  control other workloads or assume the workload identity (FR-012).
  Before requesting credentials, verify the deployment manifest against a
  hash authenticated independently of the supplied manifest and dispatch.
  Never send credentials to a destination derived from unverified input.
- **FR-015**: Before building, the workflow MUST verify an approving review
  by someone other than the author for the exact selected SHA, including
  unmerged revisions. It MUST build from that SHA without Azure credentials.
  A separate job MUST publish the resulting image and bind its immutable
  digest to that SHA. Execution MUST be refused unless that binding is
  verified. Approval MUST NOT transfer to a changed revision.
- **FR-016**: The execution MUST use the image by its immutable digest, never
  by a mutable tag. Before work begins the protected workflow and application
  MUST establish and consume a single-use authorization bound to the exact
  reviewed SHA, verified digest and unique run. No start may replay it or override the
  reviewed image, command, arguments, environment or fixture. The service
  MUST correlate the reviewed configuration with the exact ARM execution
  and accept one authenticated claim by the dedicated job identity. Reject
  untrusted, mismatched, competing or repeated claims before granting work.
  Direct and asynchronous responses MUST each prove a single write-once
  execution binding to that job, reservation and fence. No claim on a pending,
  unverifiable, conflicting or revoked binding.
- **FR-017**: Pull requests and their checks MUST NOT receive Azure
  privileges or be able to start, change or read the evaluation workload.
- **FR-018**: Approvals, evidence references and results MUST be bound to the
  commit SHA and image digest they apply to. Run approval and the result
  MUST also identify the same unique request. Preserve the publisher revision
  separately. Promotion MUST independently approve one exact run-control
  revision; neither a newer default branch nor a publisher approval substitutes.

#### Bounds and outcomes

- **FR-019**: The workload MUST admit at most one run across all revisions,
  allow zero automatic retries and refuse model request 501 before sending.
  Only deployment may establish the initial non-expiring admission lock
  on new, unused state. Missing or uncertain ownership MUST block admission;
  never initialize or reacquire the lock on startup or recovery.
  Before restart admission require independent authenticated evidence that
  the exact state version and contents are current, including same-fence
  cancellations. Lost continuity means quarantine even for apparent idle
  state. Permit only already-verified, still-fenced named cleanup. An
  acknowledgement never transfers authority to run or resume work. Missing
  execution identity is not proof that launch did not occur.
  The deadline is 1,800 seconds from the original run request, including
  queueing and startup, independent of GitHub availability. Expired starts
  MUST be refused. By expiry the application MUST permanently fail unfinished
  runs, cancel local work and durably revoke authorization. No provider send
  is allowed at or after expiry. Request stop on cancellation or timeout
  as soon as the exact execution is identifiable. Any bound violation MUST
  fail the run. Track outstanding remote operations separately without
  assuming a provider cutoff. Even after success, require matching terminal
  state, end time, expected exits and no pending work before reuse. A stop
  acknowledgement or uncertainty about launch or cleanup MUST keep admission closed.
  An unresolved operation MUST remain quarantined across restart. Resolution
  after cancellation, expiry or recovery permits only named cleanup; it
  MUST NOT renew the run, authorize work or revise a verdict.
  Recover an interrupted named Stop only with positive proof that the exact
  attempt sent nothing, after rechecking ownership and the original target.
  Any possible transmission MUST prevent resend and keep admission closed
  until independently reconciled. This does not permit retry of any request.
- **FR-020**: Cancellation, timeout, failure, a missing or malformed result,
  and any revision, digest or model version mismatch MUST produce a failing
  outcome. Only a complete signed receipt from the authenticated claimant,
  jointly verified by the
  protected workflow and isolated application for that authorization and
  execution before the deadline MAY pass. Before proposing or confirming a
  pass, verify that exact execution ended successfully, with a consistent end
  time and matching zero exit code before expiry. A running workload cannot
  pass, even with a receipt. Late results MUST NOT reverse failure. Expose
  only the verified content-free summary (FR-021).

#### Reporting and smoke fixture

- **FR-021**: GitHub evaluation reports MUST contain only status, commit SHA,
  image digest, model version, a non-sensitive execution reference and
  aggregate counts. Sample content, including inputs, prompts, model output
  and Language findings, MUST NOT appear in any report or log, including
  workflow logs, job summaries, pull request comments and Azure logs.
- **FR-022**: This feature MUST include a reviewed synthetic smoke fixture,
  independent of #119, that exercises one inference call and one Language
  detection and PII check through the full path, and reports a pass or fail.
  It MUST contain no real caller data. It MUST NOT stand in for the T033
  suite. This worker MUST admit only smoke, including during configuration,
  publication, promotion, provisioning and dispatch. #252 owns real suite
  execution and its separate review.

#### Documentation and handoff

- **FR-023**: The runbook MUST open with a left-to-right Mermaid map
  (GitHub → Azure control plane → private workload) distinguishing deployment
  and control actions from private data paths. A top-to-bottom Mermaid
  sequence MUST follow, showing review, run start, observation and reporting
  in that order. The runbook MUST document operation, ownership, evidence,
  cost (including residual compute), uncertain shutdown, rollback and teardown.
- **FR-024**: The handoff MUST identify #252 as the consumer of #119 and
  #192, never make #183 depend on AI or live T033, and document protected
  execution, shared outputs, joint sizing, separate grants and zero CI access
  to application data. #252 MUST record non-sensitive references to both
  prerequisite merges, trusted workflow, reviews, actual deployment, isolation
  and smoke checks before live qualification. T033 MUST pass on #252's actual
  transformation and reviewed fixtures, bound to the exact independently
  reviewed SHA and immutable digest, before model integration and before
  #252 merges. Any change requires fresh review, binding and qualification.
  Preserve the original FR-033, SC-014, privacy, deletion and release gates.
  Smoke and mocks never qualify. Real data remains off pending separate approval.

### Key Entities

- **Evidence record**: reviewed, non-sensitive repository record listing
  each FR-004 item, its value or reference, owner, date and any stated expiry,
  together with the sizing recalculated for both workloads.
- **Evaluation environment**: the dedicated model allocation, the Language
  checks, the workload, its identity, its private endpoints and DNS records,
  and its monitoring, all in `int`.
- **Reviewed revision**: a commit SHA with an approving review for that SHA,
  and the image digest built from it.
- **Execution**: one bounded run of the workload for one reviewed revision,
  with a unique authorization, execution reference, original request time,
  deadline, verdict and independent shutdown status.
  A pending Start operation is not an execution or a work grant.
- **Evaluation result**: the underlying outcome kept in Sweden Central
  (FR-009), distinct from its content-free GitHub summary (FR-021).
- **Smoke fixture**: the reviewed synthetic case set used to demonstrate the
  path.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Verify the controls offline with test inputs and simulated dependencies
in #193. Live outcomes below apply only to separately authorized deployment
and operation. Never report them from offline tests or require them to build.

- **SC-001**: The evaluation environment is planned and applied for `int` with
  the existing workflow on GitHub-hosted runners only, with 0 new runner
  labels or runners. Default-off tests produce zero new resources, permissions
  or provider calls. Unreviewed controller releases cannot deploy, and missing
  cost controls prevent activation. For each account type, offline checks
  accept a valid 63-character label and reject a 64-character label in
  both configuration validation and private hostname validation.
  For every environment and the absent/off, invalid, upgrade and rollback
  cases, compare with the reviewed baseline: zero new effective privileges,
  synthetic publications, provider calls, resources, live writes, privacy
  changes or cost. Missing evidence blocks merge; any new effect or uncertain
  isolation requires independent domain reviews before renewed approval.
- **SC-002**: With any FR-004 item missing, stale or insufficient, 100 % of
  plans and applies fail before any evaluation resource changes. Otherwise
  valid evidence passes the age check at 30 days but fails at 31 days.
  Earlier expiry or changed assumptions override that window. Even with
  valid evidence, 0 applies proceed without plan review and platform-owner
  confirmation.
  Under the two-workload fixture the exact floors at CI/backlog lengths
  1,000/1,000, 1,001/1,000, 1,000/1,001 and 1,001/1,001 are respectively
  0.44, 0.54, 0.50 and 0.60. Accept equality and reject each floor less
  0.000001 at both gates. These are offline test amounts, not actual prices.
  Zero unverified or substituted data reads pass either preservation check.
  Reject every unknown member in both settings groups; disclose zero test
  markers in diagnostics, even on malformed input.
- **SC-003**: A reviewed, unmerged revision can run by verified digest.
  No unreviewed SHA is built. 100 % of requests with a changed SHA lacking
  fresh review, a mismatched digest, missing environment approval or an
  execution override or replay are refused before execution. Zero suite
  invocations occur on boot, deployment or restart. Zero suite configurations
  pass this worker's gates, including with internally consistent evidence.
  Offline direct and resolvable asynchronous cases each bind exactly one
  execution from one Start; 0 unresolved or mismatched operations grant work.
  Zero dispatches with a substituted control revision or unauthenticated
  deployment manifest obtain credentials.
- **SC-004**: Even with delayed start or runner loss, at 1,800 seconds from
  the original request 100 % of unfinished runs have failed permanently and
  revoked authorization durably. Zero expired starts, local evaluation work or
  provider sends at or after expiry; zero automatic retries or model sends beyond
  500. No overlap or subsequent admission before confirmed shutdown, including
  across revisions or with pending remote work. Stop targets the exact run
  on cancellation or expiry, or on first identification if later. Zero
  wrong-run cancellations and zero passes from start
  acknowledgements, limit violations, cancellation, failure, missing, malformed,
  unauthenticated, late or mismatched results. Zero passing projections or
  decisions without timely verified successful exit and a matching receipt.
  Offline cancellation, expiry and restart cases permit 0 additional Starts
  and 0 new claims; late identification targets only the bound execution for
  cleanup. Unresolved cases permit 0 slot reuse. A provably unsent Stop
  remains eligible for one fenced transmission; ambiguous cases permit zero
  further sends, including after restart.
  Zero admissions from unverified restart state, including same-fence
  rollback. A matching completed observation with a conflicting name must
  not strand the verified Stop intent or cause a second Stop transmission.
- **SC-005**: The smoke fixture passes end to end for a reviewed revision.
  For both successful and failed runs, GitHub receives only FR-021 fields,
  no underlying results or Azure logs leave Sweden Central, and no sample
  content appears in any report or log.
- **SC-006**: Post-provisioning probes show 100 % of model and Language calls
  from the workload succeed privately and 100 % of calls from outside the
  private network are refused.
- **SC-007**: A mock #252 consumer can reference all three evaluation
  resources via outputs with 0 duplicates and 0 CI grants. Provisioning
  evaluation changes 0 application resources. A reviewed application-only
  update and a no-op preserve 100% of the protected boundary. Both stages
  reject every tested drift, mixed, unknown, ambiguous or grant change.
- **SC-008**: The #252 maintainer can identify every prerequisite, review
  and live T033 gate from the handoff. Active requirements, plan, tasks and
  guidance contain 0 dependencies of #183 on AI services or qualification.

## Assumptions

- The environment is `int` only. Production activation, real caller data and
  the live T033 quality suite are out of scope; the T033 suite runs later on
  #252's reviewed revision through this path.
- This feature doesn't authorize provisioning, deployment, or bypassing
  review. Provisioning happens only after the evidence gate and plan review.
- The design relies on the reviewed configuration, isolated workload identity
  and authenticated messages, not a measurement of running image bytes.
- Constitution Principle XIII forbids editing other feature directories.
  #252 owns its separate design approval and live evidence.
- Sizing for Sol (`gpt-6.2-sol`) and any comparison deployment are out of
  scope; comparisons require separate evidence.
