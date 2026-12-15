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
private connectivity, while the GitHub-hosted runner only deploys it and starts
and observes it through Azure Resource Manager (ARM). No special,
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
2. **Given** a reviewed plan, **When** the protected apply is approved,
   **Then** the evaluation environment exists in Sweden Central with no public
   inference or Language endpoint.
3. **Given** missing, undated, expired or insufficient evidence (including a
   public catalogue listing alone), **When** anyone plans or applies the
   evaluation environment, **Then** the run fails with a reason that names the
   missing evidence item, and no evaluation resource is created or changed.
4. **Given** the evaluation environment is deployed, **When** the synthetic
   connectivity probes run, **Then** they show that the workload reaches the
   model and Language services privately and that the services refuse access
   from outside the private network.

---

### User Story 2 - Run a bounded evaluation for an exact reviewed revision (Priority: P1)

A maintainer selects an exact reviewed commit for evaluation. A protected
workflow verifies that the commit was reviewed, that its image was built from
that commit and has the expected immutable digest, starts one bounded run of
the Azure workload, waits for it to finish, and records a content-free result.

**Why this priority**: this is the protected path T033 needs; without it the
environment has no safe way to be used.

**Independent Test**: start the protected workflow for a reviewed revision
with the reviewed synthetic smoke fixture and see a passing, content-free
result; start it for an unreviewed, changed or mismatched revision and see it
refused without any Azure execution.

**Acceptance Scenarios**:

1. **Given** a commit whose review approval and image digest match, **When** a
   maintainer starts the protected workflow for it, **Then** exactly one
   bounded workload run starts, and the workflow reports its status, revision,
   image digest, model version, execution reference and aggregate results.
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

### Edge Cases

- The evidence covers the model but not the Language checks, or covers
  inference geography but not retention: the gate refuses, naming each
  missing item.
- Evidence exists but its sizing is older than the evidence or doesn't cover
  the evaluation's planned request volume: the gate refuses.
- The pinned model version is retired, unavailable or out of quota: the run
  fails; no other model or version is deployed or used automatically.
- The workload is started twice for the same revision at the same time: only
  one run proceeds; the other is refused, never run in parallel beyond the
  bound.
- A run exceeds its time limit: it is stopped, and the result is a failure.
- The workflow loses contact with Azure while observing a run: the result is
  a failure; a later observation can't turn it into a pass.
- The image tag is moved to a different digest after review: the run uses
  only the reviewed digest, or refuses.
- The smoke fixture changes: the changed fixture needs a fresh review like
  any other revision.
- Teardown is requested while a run is in progress: the run is stopped and
  reported as cancelled (a failure) before the resources are removed.
- #119's T046 later deploys application evaluation resources: they don't
  collide with or take ownership of this feature's resources.

## Requirements *(mandatory)*

### Functional Requirements

#### Infrastructure and delivery

- **FR-001**: The synthetic evaluation environment MUST be declared in the
  existing `app_environment` Terraform root and planned, reviewed and applied
  with the existing infrastructure workflow on GitHub-hosted runners. It MUST
  NOT need new runner labels, a runner fleet, or a self-hosted or
  VNet-injected runner.
- **FR-002**: The environment MUST reuse the existing network, private DNS,
  managed identity, model deployment and monitoring patterns, and MUST be
  deployable independently of #119's T046 application deployment, with no
  resource owned by both. [NEEDS CLARIFICATION: which feature owns the
  dedicated evaluation model and Language resources long term — this feature
  only, with T046 reusing them, or this feature for synthetic CI only and T046
  for the application's own?]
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
  recalculated from the verified capacity. Missing, undated or insufficient
  evidence, or sizing not derived from it, MUST block the plan and the apply
  and name each missing item. A public catalogue listing alone MUST NOT count
  as evidence. [NEEDS CLARIFICATION: where and in what form is the evidence
  recorded so that the delivery path can verify it — a reviewed, non-sensitive
  evidence record in the repository, an approval on the protected deployment
  environment, or both?]
- **FR-005**: The Terraform plan MUST be reviewed before every apply, as for
  every other change to the root.

#### Model and Language allocation

- **FR-006**: The environment MUST provide a dedicated synthetic evaluation
  model allocation in Sweden Central: Global Standard, `gpt-6-luna` version
  `2026-09-22`, with automatic version upgrades disabled. No fallback model or
  other version MUST be deployed or used automatically.
- **FR-007**: The environment MUST provide independent English Azure AI
  Language detection and text PII checks in Sweden Central, separate from the
  model.
- **FR-008**: The evaluation allocation and Language checks MUST be separate
  from the production runtime's model deployments and quotas, so that an
  evaluation can't consume runtime capacity, and MUST NOT have access to
  production data, application stores or application credentials.
- **FR-009**: Only model inference MAY be processed globally. Everything else
  (Language checks, workload, logs, results) MUST stay in the environment's
  region.
- **FR-010**: The model and Language services MUST have public network access
  disabled and be reachable only through private endpoints and private DNS
  from the evaluation workload.

#### Evaluation workload

- **FR-011**: The evaluation MUST run as an on-demand Azure workload with
  private connectivity, started and observed by a protected workflow through
  ARM. The workload MUST be the only caller of the evaluation model and
  Language checks; the GitHub runner MUST NOT call them.
- **FR-012**: The workload MUST run under a dedicated managed identity with
  only the permissions it needs to call the evaluation model and Language
  checks and to pull its image. It MUST hold no secrets, keys or production
  credentials.
- **FR-013**: After provisioning, synthetic probes MUST verify that the
  workload reaches the model and Language checks privately and that access
  from outside the private network is refused.

#### Reviewed revision control

- **FR-014**: The protected workflow MUST run only from the default branch,
  under the existing Azure OIDC conventions and a protected deployment
  environment, and MUST be started manually by a maintainer for one exact
  commit SHA.
- **FR-015**: The workflow MUST refuse to start an execution unless the
  commit has an approving review by someone other than its author for that
  exact SHA, and the image digest to run was built from that SHA by the
  existing image workflow and is verified against it. A new commit MUST need
  a new review.
- **FR-016**: The execution MUST use the image by its immutable digest, never
  by a mutable tag, and MUST accept no execution overrides (image, command,
  arguments, environment or fixture) other than the reviewed inputs.
- **FR-017**: Pull requests and their checks MUST NOT receive Azure
  privileges or be able to start, change or read the evaluation workload.
- **FR-018**: Approvals, evidence references and results MUST be bound to the
  commit SHA and image digest they apply to.

#### Bounds and outcomes

- **FR-019**: Each execution MUST be bounded: at most one concurrent
  execution, a maximum execution time, a bounded number of attempts and a
  bounded request volume per run, so that the cost of a run has a known
  ceiling. [NEEDS CLARIFICATION: what are the bounds — maximum execution
  time, automatic retries, and cost ceiling per run?]
- **FR-020**: Cancellation, timeout, failure, a missing or malformed result,
  and any revision, digest or model version mismatch MUST produce a failing
  outcome. Only a complete, matching result MAY pass.

#### Reporting and smoke fixture

- **FR-021**: Results MUST report only content-free fields: status, commit
  SHA, image digest, model and version, execution reference and aggregate
  results (counts and pass or fail). Sample inputs, prompts, model output and
  Language findings MUST NOT appear in workflow logs, job summaries, pull
  request comments, or Azure logs.
- **FR-022**: This feature MUST include a reviewed synthetic smoke fixture,
  independent of #119, that exercises one inference call and one Language
  detection and PII check through the full path, and reports a pass or fail.
  It MUST contain no real caller data. It MUST NOT stand in for the T033
  suite.

#### Documentation and handoff

- **FR-023**: A runbook MUST document operation, ownership, evidence,
  cost, rollback and teardown, with Mermaid diagrams of the boundaries, the
  data flow and the start-and-observe sequence.
- **FR-024**: The feature MUST provide a handoff for #183: the merged pull
  request, the non-sensitive evidence references, the reviewed-revision
  controls, and the replacement wording for the runner-specific text in
  #119's plan, task dependencies and implementation question. It MUST keep
  T033 open until the prerequisites are verified and MUST NOT change #119's
  FR-033, SC-014 or its release and privacy gates.

### Key Entities

- **Evidence record**: dated platform-owner statements, with non-sensitive
  references, for each FR-004 item and the recalculated sizing; it names its
  owner and date and gates provisioning.
- **Evaluation environment**: the dedicated model allocation, the Language
  checks, the workload, its identity, its private endpoints and DNS records,
  and its monitoring, all in `int`.
- **Reviewed revision**: a commit SHA with an approving review for that SHA,
  and the image digest built from it.
- **Execution**: one bounded run of the workload for one reviewed revision,
  with an execution reference, a status and a time limit.
- **Evaluation result**: the content-free report of one execution (FR-021).
- **Smoke fixture**: the reviewed synthetic case set used to demonstrate the
  path.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The evaluation environment is planned and applied for `int` with
  the existing workflow on GitHub-hosted runners only, with 0 new runner
  labels or runners.
- **SC-002**: With any one FR-004 evidence item missing or insufficient, 100 %
  of plan and apply attempts are refused before creating or changing an
  evaluation resource.
- **SC-003**: 100 % of start attempts for an unreviewed commit, a changed
  commit, or a mismatched image digest are refused before an Azure execution
  starts.
- **SC-004**: 100 % of cancelled, timed-out, failed, result-less or mismatched
  executions report a failure; 0 report a pass.
- **SC-005**: The smoke fixture passes end to end for a reviewed revision, and
  its report contains only the FR-021 fields: 0 sample content in logs,
  summaries or comments.
- **SC-006**: Post-provisioning probes show 100 % of model and Language calls
  from the workload succeed privately and 100 % of calls from outside the
  private network are refused.
- **SC-007**: 0 resources are declared by both this feature and #119's T046,
  and applying this feature changes 0 existing application resources.
- **SC-008**: The #183 maintainer can answer T033's open implementation
  question from the handoff alone, without asking for more references.

## Assumptions

- The environment is `int` only. Production activation, real caller data and
  the live T033 quality suite are out of scope; the T033 suite runs later on
  #183's reviewed revision through this path.
- This feature doesn't authorize provisioning, deployment, or bypassing
  review. Provisioning happens only after the evidence gate and plan review.
- The proposed workload is a manually triggered job in the existing
  VNet-integrated Container Apps environment; the plan confirms the
  mechanism.
- The existing image workflow publishes images with immutable digests from
  the default branch or reviewed commits; the plan confirms how a digest is
  tied to a commit.
- Constitution Principle XIII forbids editing #119's feature directory from
  this pull request. #119's artifacts are updated in pull request #183 by its
  own process, using this feature's handoff.
- Sizing for Sol (`gpt-6.2-sol`) and any comparison deployment are out of
  scope; #119 requires separate evidence for them.
