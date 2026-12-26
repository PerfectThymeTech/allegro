# Feature Specification: Private evaluation AI services on Azure (#192, increment 1)

**Feature Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75`

**Created**: 2026-12-15 (reduced to increment 1 on 2026-12-22)

**Issue**: #310, a sub-issue of #192 (this increment does not complete #192)

**Status**: Draft

**Input**: User description: "Issue #192: [Feature]: Run protected synthetic evaluations on Azure using the existing Terraform stack and GitHub-hosted runners"

## Context

On 2026-12-22 the user reduced this pull request to its first independently
usable increment: "I just want the necessary Azure Services to be added in
TF" and "complete the Azure work asap". The increment declares the private
Azure AI services that a synthetic evaluation of #192 needs in the existing
`app_environment` Terraform root. The existing reviewed saved-plan delivery
([Terraform delivery](../../docs/runbooks/terraform-delivery.md)) provisions
and removes them.

The increment adds one dedicated model account with one pinned model
deployment and one separate Language account. Both are reachable only
through the existing private endpoint subnet and private DNS zones. Absent
configuration changes nothing. The increment creates no identity, grant,
key, workload, storage, monitoring, image or workflow, and makes no model or
Language call.

#192 stays open for the full outcome. The protected execution designed
earlier is deferred, not rejected. That design covers the on-demand Azure
workload, controller, dispatch identities, result storage, execution
monitoring, image publication, workflow wiring and runbook. Its
specification, design, tasks and code are preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/tree/97b17a90/specs/192-azure-synthetic-evaluation)
and summarized under [Deferred scope](#deferred-scope). A later increment
designs and approves it separately.

The [model increment #252](https://github.com/PerfectThymeTech/allegro/issues/252)
consumes these services. It adds its own separately reviewed identity and
grants. The activation holds #250, #251 and #300 are unchanged. Merging
this increment authorizes no apply.

Provisioning is a live operation. On 2026-12-21 the maintainer deferred
three domain design reviews: Azure platform and identity, Terraform delivery
and networking, and evaluation and privacy. Under that decision, each review
must cover the resulting revision, and its findings must be resolved, before
the first apply ([deferral record](gates.md#proposed-review-deferral)).
Each apply still needs its own authorization.

## Evidence scope

These facts select the evidence for this increment
([evidence by scope](../../docs/process.md#evidence-by-scope)).

```sdd-scope
{"repair": false,
 "expected": "With a valid synthetic_evaluation object the int plan adds exactly the six private evaluation resources; without it nothing changes, and removing it plans the deletion of exactly those six.",
 "source": null,
 "impact": {
  "internalOnly": {"value": "no", "fact": "Adds an optional Terraform input, an output for #252 and Azure resources."},
  "intentChanged": {"value": "yes", "fact": "FR-001 to FR-025 of this spec add behavior that main doesn't have."},
  "interaction": {"value": "no", "fact": "No UI, prompt or call path changes."},
  "interface": {"value": "yes", "fact": "New optional app_environment.synthetic_evaluation input, evaluation_services output and one more accepted plan shape in the delivery."},
  "data": {"value": "yes", "fact": "Enabling adds six addresses to the Terraform state and removing the object deletes them. No application data is read or stored."},
  "access": {"value": "no", "fact": "No identity, role assignment, key or secret is created. #252 adds its own access."},
  "security": {"value": "yes", "fact": "Adds two network-isolated accounts with private endpoints and a narrow exception to the delivery's deletion guard."},
  "privacy": {"value": "no", "fact": "No caller, evaluation or personal data is processed, and the increment makes no model or Language call."},
  "breaking": {"value": "no", "fact": "The input is optional and absent in every environment, and existing plans and outputs are unchanged."},
  "destructive": {"value": "yes", "fact": "Removing the object deletes both accounts, the deployment, both endpoints and the evidence record in a reviewed plan."},
  "irreversible": {"value": "no", "fact": "The accounts hold no data in this increment, and adding the object again with current evidence creates the services anew."}}}
```

## Clarifications

### Session 2026-12-22

User decisions relayed by the project coordinator after comparing #192 with
`main`:

- Q: What does this pull request deliver? → A: Only the necessary Azure
  services in Terraform, as the smallest independently usable, inactive
  increment. Keep #192 open and unchanged for the full outcome. Exclude
  the job, controller, dispatch identities, storage, execution monitoring,
  publishing and workflow wiring. Preserve them in history.
- Q: Which services? → A: Keep the dedicated evaluation AI Services account
  with the pinned model deployment and the separate Azure AI Language
  account. Reuse the existing private endpoint and DNS pattern, not runtime
  quota. Preserve the existing pre-provisioning evidence and hold
  requirements without building a new system.
- Q: How is the evidence gate enforced? → A: Q1 A. Terraform preconditions
  evaluated at plan and again at saved-plan apply, together with the
  existing reviewed plan. Add no new delivery tooling.
- Q: How is the increment retired? → A: Q3 A. Normal reviewed Terraform
  teardown: removing the configuration plans the deletion, which is
  reviewed and applied like any plan. No retire mode.

The sessions below record decisions for the full #192 scope. They still bind
the requirements kept here. Answers about deferred requirements apply when a
later increment takes them up.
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

Acceptance scenarios: US1 1-6, US2 1-6 and US3 1-3 below cover every changed behavior.

### User Story 1 - Provision the private evaluation services (Priority: P1)

A platform owner adds a reviewed `synthetic_evaluation` object with current
evidence to the `int` configuration. The existing delivery plans and applies
only the evaluation services. A later consumer can then reach them privately.

**Why this priority**: It is the usable outcome of this increment: the
services exist, privately, with their own quota.

**Independent Test**: Offline Terraform tests with mocked providers plan and
apply the configuration with and without the object.

**Acceptance Scenarios**:

1. **Given** the object is absent, **When** the environment is planned,
   **Then** no evaluation resource is planned, `evaluation_services` is null,
   and existing resources are unchanged.
2. **Given** a valid object and current evidence, **When** the environment is
   planned, **Then** exactly one model account, one Language account, one
   model deployment, two private endpoints and the evidence check are added.
   No other resource changes.
3. **Given** the planned accounts, **Then** each has public network access
   disabled, a default-deny network rule set, local key authentication
   disabled, a custom subdomain equal to its name, and a location of Sweden
   Central.
4. **Given** the planned deployment, **Then** it is `gpt-6-luna` version
   `2026-09-22`, Global Standard, with the configured capacity and automatic
   version upgrades disabled.
5. **Given** names that are not one lowercase DNS label of at most 63
   characters, are equal to each other or reuse the runtime model account
   name, or a fractional capacity, a tier other than S or S0, or an
   environment other than `int` in Sweden Central, **When** the configuration
   is validated, **Then** it is rejected before any plan. A 63-character
   label is accepted and a 64-character label is rejected.
6. **Given** an object or evidence item with a missing, unknown or wrongly
   typed attribute, **When** the configuration is validated, **Then** it is
   rejected instead of the attribute being dropped or converted.

### User Story 2 - Block provisioning without current evidence (Priority: P1)

The platform owner cannot create the services unless current, reviewed
evidence shows that the model, Language limits, private networking, data
handling and sizing cover the combined demand.

**Why this priority**: It preserves the existing pre-provisioning evidence
requirement (FR-004) without a new system.

**Independent Test**: Offline Terraform tests that change one evidence item
at a time.

**Acceptance Scenarios**:

1. **Given** an item observed more than 30 days ago, past its expiry, or dated
   in the future, **When** the environment is planned, **Then** the plan fails
   before any evaluation resource and names the freshness rule.
2. **Given** a placeholder or catalogue reference or owner, **Then** the plan
   fails.
3. **Given** sizing older than any other item, **Then** the plan fails.
4. **Given** evidence for another subscription, model, version or SKU, a
   different Language tier or language, processing outside Sweden Central, or
   global processing beyond inference, **Then** the plan fails.
5. **Given** capacity or quota that doesn't cover the recalculated combined
   RPM and TPM, or Language limits below the combined detection or PII
   demand, **Then** the plan fails.
6. **Given** a saved plan whose evidence became stale or expired before
   apply, **When** it is applied, **Then** the apply fails before any
   evaluation resource is created.

### User Story 3 - Hand over and remove the services (Priority: P2)

#252 references the services through outputs and adds its own access. When
the services are no longer needed, the owner removes the object, and a
reviewed plan deletes only the evaluation services.

**Why this priority**: The handoff and ordinary teardown make the increment
usable and reversible. They aren't needed for provisioning itself.

**Independent Test**: An offline apply, then the same configuration without
the object, and inspection of the outputs and the delivery's deletion guard.

**Acceptance Scenarios**:

1. **Given** provisioned services, **Then** `evaluation_services` gives both
   account IDs and endpoints and the deployment name and version, and the
   environment manifest lists both private endpoints. No identity or role
   assignment is created.
2. **Given** provisioned services, **When** the object is removed and the
   environment is planned, **Then** the plan deletes exactly the evaluation
   resources and changes no other resource. The delivery accepts that
   deletion without a destroy plan. It still blocks the deletion of any other
   resource.
3. **Given** a plan that deletes only some evaluation resources, replaces one,
   or combines their deletion with any other resource change, **Then** the
   delivery blocks it.

### Edge Cases

- While the object is present, the preconditions run on every plan of the
  environment. Stale evidence blocks every plan, including unrelated
  changes, until it is refreshed. Removing the object instead plans the
  teardown.
- Evidence that expires between plan and apply fails the apply. Refresh it
  and plan again.
- Changing an account name replaces the account. The delivery blocks the
  replacement as a destructive plan: remove the object, apply, then add the
  new name.
- Changing capacity, tier or sizing is checked against the evidence values
  in the same plan. Reviewers confirm in plan review that the evidence was
  refreshed for the change.

## Requirements *(mandatory)*

### Functional Requirements

Numbers are kept from the full #192 specification. Requirements marked
*deferred* belong to a later increment of #192 and aren't built here.

- **FR-001**: The evaluation services MUST be declared in the existing
  `app_environment` Terraform root as the optional object
  `app_environment.synthetic_evaluation`. They are planned, reviewed and
  applied with the existing delivery on GitHub-hosted runners, with no new
  runner. Absent, the object MUST add no resource or output value and MUST
  leave every existing resource unchanged, including on upgrade. It MUST be
  accepted only for `int` in Sweden Central. Model and Language account names
  MUST each be one lowercase DNS label of at most 63 characters, distinct from
  each other and from the runtime model account, and MUST be rejected during
  configuration validation, before any plan. A missing, unknown or wrongly
  typed attribute, at any level, MUST be rejected the same way
  ([decision](#session-2026-12-21)). Building and offline testing MUST NOT
  need credentials or Azure access.
- **FR-002**: The services MUST reuse the existing resource group, private
  endpoint subnet, private DNS zones and private endpoint module. This
  increment is the sole owner of the two accounts and the deployment. It
  MUST create no managed identity, role assignment, key or secret. A
  consumer adds its own reviewed access. Its private endpoints MUST be
  listed in the environment manifest so the existing post-apply check covers
  them.
- **FR-003**: *Deferred.* Delivery dependencies outside ARM (image
  publishing and digest lookup).
- **FR-004**: Before any evaluation resource is created, the Terraform
  configuration MUST validate a reviewed, non-sensitive evidence record
  held in the configuration. The record has five items:
  - **model**: subscription, model `gpt-6-luna`, version `2026-09-22`, SKU
    Global Standard, requests and tokens per minute per capacity unit, and
    usable quota.
  - **language**: tier, English, and the detection and PII limits per minute.
  - **network**: private endpoint and managed identity support for both
    services, by reference.
  - **handling**: processing region Sweden Central, global processing for
    inference only, and the data use, monitoring, retention and deletion
    terms, by reference.
  - **sizing**: the recalculated combined peak demand of synthetic CI and the
    evaluation application.

  Each item MUST carry an owner, a reference, an observed date and an expiry.
  A placeholder or catalogue-only reference or owner MUST fail. At plan and
  again at apply, the check MUST fail any item that is observed more than 30
  days earlier, dated in the future or past its expiry. Sizing MUST be at
  least as recent as every other item. Capacity times the per-unit limits,
  usable quota and Language limits MUST cover the sizing. Any failure MUST
  stop the plan or apply before an evaluation resource is created, with a
  message naming the failed rule.
- **FR-005**: Every apply, including teardown, MUST use the existing
  reviewed saved-plan delivery. The plan reviewer and the platform owner
  confirm in that review that the evidence and sizing are current for the
  planned change. No new approval tooling is added. Before the first apply,
  the three deferred domain design reviews MUST cover the applied revision
  and their findings MUST be resolved (2026-12-21 decision). #250, #251 and
  #300 remain in force.
- **FR-006**: The environment MUST provide a dedicated evaluation model
  account in Sweden Central, separate from the runtime model account. It
  MUST hold one deployment of `gpt-6-luna` version `2026-09-22`, Global
  Standard, with the configured capacity and automatic version upgrades
  disabled. No fallback model or other version is deployed.
- **FR-007**: The environment MUST provide a separate English Azure AI
  Language account in Sweden Central at tier S or S0.
- **FR-008**: The evaluation services MUST use accounts and quota separate
  from the runtime. This increment grants no workload, pipeline or person
  data-plane access. Production data MUST NOT be used.
- **FR-009**: The accounts MUST be in Sweden Central. Only model inference
  MAY be processed globally, as the handling evidence confirms. The
  requirements for workload results and logs are *deferred*.
- **FR-010**: Both accounts MUST have public network access disabled, a
  default-deny network rule set and local key authentication disabled. They
  MUST be reachable only through private endpoints in the existing private
  endpoint subnet with the existing private DNS zones: OpenAI, Cognitive
  Services and AI Services for the model, and Cognitive Services for
  Language.
- **FR-011 to FR-023**: *Deferred.* The on-demand workload and its
  identity, private probes, dispatch, review binding, digest use, admission,
  cancellation and cleanup, reporting, smoke fixture and runbook.
- **FR-024**: The `evaluation_services` output MUST give the model and
  Language account IDs and endpoints and the deployment name and version,
  and MUST be null when the object is absent. The documentation MUST name
  #252 as the consumer that adds its own identity and grants. It MUST state
  that the protected execution and #252's live T033 qualification remain
  open under #192 and #252.
- **FR-025**: Removing the object MUST plan the deletion of exactly the
  evaluation resources and nothing else. The existing delivery MUST accept
  such a plan without a destroy plan, after the same review and protected
  apply. It MUST keep blocking every other deletion, including a plan that
  deletes only some of them, replaces one or combines the deletion with any
  other resource change
  ([decision](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7931007308)).
  No retire mode is added.

### Key Entities

- **Evaluation configuration**: the optional `synthetic_evaluation` object
  with the two account names, model capacity, Language tier and the
  evidence record.
- **Evidence record**: the five reviewed, non-sensitive items of FR-004,
  each with an owner, reference, observed date and expiry.
- **Evaluation services**: the model account and deployment, the Language
  account and their private endpoints.
- **Evaluation outputs**: the `evaluation_services` output for a consumer.

## Success Criteria *(mandatory)*

### Measurable Outcomes

The criteria are verified offline with mocked providers. Live outcomes
apply only to a separately authorized apply.

- **SC-001**: With the object absent, a plan adds 0 evaluation resources
  and the outputs equal `main`'s. Applying the increment to state created
  without it, and then removing it, changes 0 existing resources. Every
  resource the increment adds is conditional on the object.
- **SC-002**: Every tested evidence deficiency fails the plan, with 0
  evaluation resources created. At least one test covers each rule of US2
  scenarios 1 to 5.
- **SC-003**: A valid configuration plans exactly the evaluation resources
  of US1 and changes 0 existing resources. All of them satisfy FR-006,
  FR-007 and FR-010.
- **SC-004**: Removing the object plans the deletion of exactly those
  resources. The delivery accepts that plan and blocks 100 % of tested
  plans that delete any other resource.
- **SC-005**: Every validation boundary of US1 scenarios 5 and 6 is covered by a
  test that accepts the valid case and rejects the invalid one.
- **SC-006**: The repository checks and the Terraform tests pass without
  credentials or network access to Azure.

## Deferred scope

These parts of #192 aren't in this increment. #192 stays open for them.
They're preserved in the full specification, plan, tasks and code at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/tree/97b17a90/specs/192-azure-synthetic-evaluation):

- FR-003 and FR-011 to FR-023: the on-demand Azure workload and its managed
  identity, the controller and dispatch identities, result storage,
  execution monitoring and alerts, image publication and promotion, workflow
  wiring, the smoke fixture, and the runbook.
- The extended evidence parts of FR-004 and FR-005 that need those parts:
  priced exposure, alert thresholds and escalation, controller review and
  admission.
- The protected application-only preservation and offline validator records
  of FR-002 and FR-005.
- The former success criteria SC-003 to SC-008 at that revision.

A later increment specifies them again against this increment's outputs,
under its own approval.

## Assumptions

- The environment is `int` only. Production use, real caller data and the
  live T033 suite are out of scope.
- This increment doesn't authorize an apply. An apply needs the evidence,
  the reviewed plan, the domain reviews (FR-005) and its own authorization.
- The existing private DNS zones for OpenAI, Cognitive Services and AI
  Services exist in the environment, as on `main`.
- The subscription has quota for the configured capacity. The evidence
  records it, and Terraform cannot verify it offline.
- Constitution Principle XIII forbids editing other feature directories.
  #252 owns its own design approval and live evidence.
- Sizing for Sol (`gpt-6.2-sol`) and any comparison deployment are out of
  scope.
