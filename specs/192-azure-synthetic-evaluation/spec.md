# Feature Specification: Protected synthetic evaluations on Azure

**Feature Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75`

**Created**: 2026-12-15

**Issue**: #192

**Status**: Draft

**Input**: User description: "Issue #192: [Feature]: Run protected synthetic evaluations on Azure using the existing Terraform stack and GitHub-hosted runners"

## Context

Feature #119 (pull request #183) is blocked at task T033. T033 runs the live
de-identification evaluation (its FR-033 and SC-014) and needs a separate,
merged prerequisite that provides an isolated, protected evaluation path with a
synthetic model environment. The approved #119 plan names a VNet-connected CI
runner as the mechanism. This feature replaces that mechanism: the live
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
PR #193 implements issue #192; neither is a prerequisite for building the
other. Implementation approval covers building and testing a disabled path,
not publication, deployment, activation or a successful live result.

## Clarifications

### Session 2026-12-15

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
   workload, and changes no application resource owned by #119's T046.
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
9. **Given** a verdict but no proof of shutdown, **When** another revision
   requests a run, **Then** admission remains closed until termination is
   confirmed and no work remains pending. Confirmation does not change the verdict.
10. **Given** a competing, replayed, untrusted or mismatched claim or receipt,
    **When** it arrives, **Then** it authorizes no work or passing result.

---

### User Story 3 - Hand the prerequisite over to #183 (Priority: P2)

The #183 maintainer can reference the merged prerequisite pull request, the
evidence references and the reviewed-revision controls, so that T033's open
implementation question can be answered with the equivalent protected Azure
execution path.

**Why this priority**: it unblocks #183, but only after Stories 1 and 2 exist.

**Independent Test**: the runbook and handoff note name the merged pull
request, the non-sensitive evidence references, the protected workflow and the
reviewed-revision controls, and state the exact wording change #183 needs.

**Acceptance Scenarios**:

1. **Given** this feature is merged and verified, **When** the #183 maintainer
   reads the handoff, **Then** they find the merged pull request, the
   evidence references, the reviewed-revision controls and the replacement
   wording for the runner-specific text in #183's plan, task dependencies and
   implementation question.
2. **Given** the handoff, **When** #183 is updated, **Then** T033 stays open
   until the prerequisites are verified, and #119's FR-033, SC-014 and its
   release and privacy gates are unchanged.
3. **Given** the runbook's opening diagrams, **When** an operator traces a
   run, **Then** they can distinguish deployment and run control from the
   private model and Language calls and see what returns to GitHub.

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
- When T046 deploys the application, it consumes the existing evaluation
  outputs without duplicating resources or extending CI's data access.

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
- **FR-002**: The environment MUST reuse the existing network, private DNS,
  managed identity, model deployment and monitoring patterns, and MUST be
  deployable independently of #119's T046. This feature MUST be the sole
  owner of one dedicated evaluation model account, its deployment and one
  Language resource. T046 MUST reuse them via Terraform outputs and own
  only its application resources.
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
  owner MUST review resource limits, priced exposure including pending work,
  alert thresholds, recipients and escalation. Alerts are not a billing cap.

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
  evaluation services.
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
- **FR-017**: Pull requests and their checks MUST NOT receive Azure
  privileges or be able to start, change or read the evaluation workload.
- **FR-018**: Approvals, evidence references and results MUST be bound to the
  commit SHA and image digest they apply to. Run approval and the result
  MUST also identify the same unique request.

#### Bounds and outcomes

- **FR-019**: The workload MUST admit at most one run across all revisions,
  allow zero automatic retries and refuse model request 501 before sending.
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
- **FR-020**: Cancellation, timeout, failure, a missing or malformed result,
  and any revision, digest or model version mismatch MUST produce a failing
  outcome. Only a complete signed receipt from the authenticated claimant,
  jointly verified by the
  protected workflow and isolated application for that authorization and
  execution before the deadline MAY pass. A start, identifier or healthy
  workload is insufficient. Late results MUST NOT reverse failure. Expose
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
  suite.

#### Documentation and handoff

- **FR-023**: The runbook MUST open with a left-to-right Mermaid map
  (GitHub → Azure control plane → private workload) distinguishing deployment
  and control actions from private data paths. A top-to-bottom Mermaid
  sequence MUST follow, showing review, run start, observation and reporting
  in that order. The runbook MUST document operation, ownership, evidence,
  cost (including residual compute), uncertain shutdown, rollback and teardown.
- **FR-024**: The feature MUST provide a handoff for #183: the merged pull
  request, the non-sensitive evidence references, the reviewed-revision
  controls, and the replacement wording for the runner-specific text in
  #119's plan, task dependencies and implementation question. It MUST
  document which outputs T046 reuses, sizing for both workloads and the
  boundary that keeps CI out of application data. Before unblocking T033,
  #183 MUST record the merged prerequisite and actual protected deployment,
  connectivity and smoke results, not a separate certification. The live
  suite on #183's actual transformation
  and reviewed fixtures MUST pass before T046 and before #183 merges.
  The handoff MUST NOT change #119's
  FR-033, SC-014 or its release and privacy gates.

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
  cost controls prevent activation.
- **SC-002**: With any FR-004 item missing, stale or insufficient, 100 % of
  plans and applies fail before any evaluation resource changes. Otherwise
  valid evidence passes the age check at 30 days but fails at 31 days.
  Earlier expiry or changed assumptions override that window. Even with
  valid evidence, 0 applies proceed without plan review and platform-owner
  confirmation.
- **SC-003**: A reviewed, unmerged revision can run by verified digest.
  No unreviewed SHA is built. 100 % of requests with a changed SHA lacking
  fresh review, a mismatched digest, missing environment approval or an
  execution override or replay are refused before execution. Zero suite
  invocations occur on boot, deployment or restart.
- **SC-004**: Even with delayed start or runner loss, at 1,800 seconds from
  the original request 100 % of unfinished runs have failed permanently and
  revoked authorization durably. Zero expired starts, local evaluation work or
  provider sends at or after expiry; zero automatic retries or model sends beyond
  500. No overlap or subsequent admission before confirmed shutdown, including
  across revisions or with pending remote work. Stop targets the exact run
  on cancellation or expiry, or on first identification if later. Zero
  wrong-run cancellations and zero passes from start
  acknowledgements, limit violations, cancellation, failure, missing, malformed,
  unauthenticated, late or mismatched results.
- **SC-005**: The smoke fixture passes end to end for a reviewed revision.
  For both successful and failed runs, GitHub receives only FR-021 fields,
  no underlying results or Azure logs leave Sweden Central, and no sample
  content appears in any report or log.
- **SC-006**: Post-provisioning probes show 100 % of model and Language calls
  from the workload succeed privately and 100 % of calls from outside the
  private network are refused.
- **SC-007**: T046 can reference all three evaluation resources via outputs
  with 0 duplicate declarations and 0 CI grants to application data.
  Applying this feature changes 0 existing application resources.
- **SC-008**: The #183 maintainer can answer T033's open implementation
  question from the handoff alone, without asking for more references.

## Assumptions

- The environment is `int` only. Production activation, real caller data and
  the live T033 quality suite are out of scope; the T033 suite runs later on
  #183's reviewed revision through this path.
- This feature doesn't authorize provisioning, deployment, or bypassing
  review. Provisioning happens only after the evidence gate and plan review.
- The design relies on the reviewed configuration, isolated workload identity
  and authenticated messages, not a measurement of running image bytes.
- Constitution Principle XIII forbids editing #119's feature directory from
  this pull request. #119's artifacts are updated in pull request #183 by its
  own process, using this feature's handoff.
- Sizing for Sol (`gpt-6.2-sol`) and any comparison deployment are out of
  scope; #119 requires separate evidence for them.
