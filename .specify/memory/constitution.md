# Allegro Constitution

## Core Principles

### I. Azure-First Platform

Production hosting, identity, networking, storage, observability, and delivery tooling MUST use
Azure services and Azure-compatible tools by default. OpenAI realtime model integrations MUST
be designed for Azure-hosted operation. For changed model, region or capacity needs, verify
documented support and published limits before intent approval. Verify actual quota and
connectivity in the target environment before use. A non-Azure platform dependency MUST have a
documented capability gap, security and operational assessment, and maintainer approval before
adoption. This keeps platform operations and trust boundaries consistent.

### II. Security-First Engineering

Every feature MUST assess threats and protect caller data, call media, transcripts, credentials,
and model interactions. Services MUST enforce authentication, least-privilege authorization,
encrypted transport and storage, and isolation between customers where applicable. Azure managed
identities MUST be used where supported; remaining secrets MUST use an approved secret store
such as Azure Key Vault and MUST NOT appear in source control, logs, or model prompts.

Security defects MUST be triaged ahead of ordinary feature work. Critical and high-severity
security findings MUST block release of affected functionality until fixed or covered by an
explicitly approved, time-limited mitigation with an accountable owner. Active exploitation MUST
trigger incident response immediately. Caller input and model output MUST be treated as
untrusted; model-requested actions MUST pass server-side authorization and input validation.
These controls protect sensitive conversations and prevent models from becoming trust authorities.

An agent MAY use a tool that creates, changes, or deletes data (a write-capable tool) only when all
of these hold:

- **Caller confirmation:** before each write, the caller confirms the stated action and effect in
  the same conversation, enforced server-side and bound to that action and its inputs; a model
  can never confirm for the caller.
- **Security review:** the tool, and each change to its inputs, destination, or effect, passed a
  documented security review before assignment to an agent.
- **Audit trail:** every attempted, refused, and executed write is recorded with the
  conversation, agent, tool, confirmation, correlation identifiers, and outcome, keeping only the
  caller content the audit needs.
- **Role limits:** only editors assign such tools; testers use them only against non-production
  destinations.
- **Idempotency:** retried writes are idempotent.

### III. Documentation as a Deliverable

Document changed behavior, configuration, use, recovery and consequential decisions in the
same change. Update contracts for changed interfaces (purpose, inputs, outputs, failures and
security) and runbooks for changed setup, deployment, operations or rollback. Use Mermaid for
material changes to boundaries or flows and research unresolved feasibility or risk. Link
existing guidance instead of duplicating it. Omit irrelevant sections.

### IV. Bounded Services

The backend is organized around business capabilities. A capability MUST become a separate
service only when that brings independent change, fault isolation, or scaling. Each service MUST
have a documented responsibility, owner, and data boundary, and an independently testable and
deployable artifact. Services MUST communicate through documented, versioned contracts, MUST NOT
use another service's data store, and MUST plan migration for breaking changes.

### V. Python Backend and Reflex Frontends

Backend services, call orchestration, model integration, and workers MUST be written in Python.
Frontends MUST be written in Python with Reflex and use the documented contracts; generated
assets MAY use Reflex's output languages. Each application MUST declare its Python version and
reproducible dependencies and pass linting, type checking, and tests. Blocking I/O MUST NOT run
on realtime asynchronous paths.

### VI. Scalable Real-Time Call Handling

Call processing MUST scale horizontally with explicit session state. Before implementation,
reuse or update measurable capacity, latency, availability and recovery targets for affected
paths, covering telephony, realtime model sessions, quotas and cost per call. Autoscaling MUST
follow active sessions or load, not CPU alone. Queues, timeouts and retries MUST be bounded.
Overload MUST trigger backpressure, retried side effects MUST be idempotent, and session routing,
draining, and recovery MUST be documented. Before a call path is released to production, load
and failure tests MUST demonstrate its targets.

### VII. Structured Logging and Monitoring

Every application MUST emit structured logs in a documented schema shared across applications:
UTC timestamp, severity, service, environment, event name, outcome, and correlation and trace
identifiers where available, without secrets or sensitive call content. Every application MUST
expose health signals and monitor errors, latency, dependency failures, and saturation; call
handling also monitors active sessions, call and handover failures, and quotas. Alerts MUST have
thresholds, an owner, and a runbook. Tests MUST show event correlation and sensitive-data
exclusion, and for production call paths alert delivery, before release.

### VIII. Terraform Infrastructure as Code

All infrastructure MUST be defined in Terraform, with pinned Terraform and provider versions and
a committed lock file. Changes MUST pass formatting, validation and security checks, document
impact and recovery, and receive independent plan review before apply except for the routine
development runs below. State MUST use an access-controlled, encrypted, locked remote backend;
state and plan files MUST NOT be committed or logged. Another IaC tool requires an amendment.

**Routine Azure development.** Reversible changes in designated non-production development
or integration environments MAY use one run for plan and apply. This includes private storage,
private networking and synthetic test resources within existing trust and privilege boundaries.
Require isolated state, only synthetic or non-personal test data, bounded cost and exposure,
and a rollback or cleanup plan. Production, sensitive activation, real data, irreversible
effects, expanded trust or privileges, unbounded shared exposure or uncertain isolation MUST
follow the independent review and separate authorization rules in the evidence matrix.

One deliberate invocation by an authorized maintainer for a reviewed target, scope and exact
commit authorizes **both plan and apply**, without another reviewer or approval step. Use
`main` or, before merge, an exact PR revision in an isolated development/test environment.
Trusted automation independent of the PR MUST enforce least privilege, check planned effects
and cost against that scope, apply only the verified saved plan bound to the run, commit,
inputs and target, and verify the result. Stop on failed checks or drift; changes require
a new invocation. Untrusted PR code MUST NOT direct privileged execution or receive delivery
credentials. Never extend privileges to forks or deploy on PR events or merge alone.

An administrative prerequisite Terraform cannot or should not perform MAY run as a reviewed,
idempotent script with a preview mode, and a one-time manual data-plane rollback step MAY follow
its runbook. Neither may manage Terraform-managed infrastructure; each MUST meet the checklist in
[Administrative steps](../../docs/runbooks/terraform-delivery.md#administrative-steps) and be
listed there with its owner.

### IX. Test-First Verification

Every functional requirement MUST have testable acceptance criteria, encoded in tests written
before or with the implementation that fail without it. New or changed executable behavior MUST
have automated tests in the same change, with meaningful assertions on normal, boundary, and
failure paths in proportion to risk, and contract, integration, or end-to-end tests where
interactions or critical journeys change. Every bug fix MUST include a regression test that fails
without the fix; write that test first. Before merge, CI MUST prove intended behavior and
run relevant regressions, including any integration or failure cases needed to prove safety
or correctness. Missing, failing, skipped or weakened required tests block the action they
protect. Broader qualification follows the evidence matrix; it cannot replace merge tests.
`Converged`, completed tasks and green CI do not authorize activation or release.

### X. Specification Before Code

Every change MUST link a GitHub issue. Behavior changes require a spec (**what** and **why**)
in `specs/<NNN>-<slug>/` using the zero-padded issue number. Unspecified behavior is a defect.
Only a demonstrated absence of behavior change permits skipping the spec, with `sdd:exempt` and
a recorded reason. File names, tooling (including the harness), CI and dependency changes
confer no automatic exemption.

Before implementation, record the track and why it fits. Keep the plan and tasks as short as
the change allows; link requirements to tests. For bugs, cite the expected behavior and
reproduction.

- **Compact** is the default for small, reversible pre-production changes without Enhanced
  risks. A short `spec.md` covers the outcome, scope limits, acceptance examples, risks,
  tests and rollback. Include the approach and tasks inline where the harness permits.
- **Standard** covers other changes without Enhanced risks. Use `spec.md`, `plan.md` and
  `tasks.md` to explain the design, dependencies and delivery steps.
- **Enhanced** takes precedence for changed trust or permissions, sensitive data handling,
  irreversible effects, material cost or infrastructure outside VIII's routine limits. Add
  threat, failure, cost and recovery analysis to Standard. Each affected domain owner MUST
  independently review the design before intent approval, except as below. Routine VIII
  infrastructure alone needs no domain sign-off; other risks still apply.

**Disabled increment exception.** Only for a reversible pre-production increment, a human MAY
explicitly defer Enhanced domain design reviews with intent approval (XI). Explain how it
stays inactive everywhere and how to undo it. Record the rationale, planned proof, deferred
reviews, owners and linked activation issue in `gates.md`. This never defers PR reviews.

Before merge, tests and configuration comparisons MUST prove the feature is off by default
and in every environment, that absent or invalid settings, upgrades and rollback preserve
existing behavior, and that there are no new live effects, including changes to privacy,
access grants, provisioning, writes or cost. A flag alone is not proof. Routine publication
(XV) is not a live effect. An isolated VIII test MUST stay outside the deferred capability,
leave it off and demonstrate cleanup before claiming inactivity. Each affected owner MUST
complete any deferred independent review of the resulting design and record the decision
against the revision before first activation or any affected live operation, whichever comes first.

Reassess on new evidence. If uncertain, use the higher track. Active effects of the deferred
capability or uncertain isolation or reversibility rule out deferral. Stop affected work on
escalation until required reviews, evidence and renewed approval cover the change.

### XI. Humans Own Intent and Decisions

Before implementation, obtain **one explicit human intent approval per bounded feature**:
outcome, scope and exclusions, acceptance criteria, material design constraints, risks and
planned deferrals. Record the approved revision, decisions and approver in `gates.md`. Batch
material clarification and analysis questions with recommendations; a person MAY answer and
approve the resulting intent in one response. A person MUST answer every question in the first
clarification round and decide every CRITICAL and HIGH analysis finding and how to deliver a
plan that is too large for one review. Apart from the agent and delegated decisions below, agents
MUST NOT answer for people, approve or infer consent. Before approval, resolve blocking ambiguity
and fix CRITICAL and HIGH analysis findings. Only a person may accept a LOW or MEDIUM risk, with a
reason. Apply XIV to other nonblocking findings.

**Agent decisions.** After the first clarification round, an agent MAY settle a remaining
question, or fix any other LOW or MEDIUM analysis finding, with its own recommendation, recorded
as an agent decision. It MUST ask a person instead when the choice would change the agreed scope
or outcome, contradict a person's answer, or weaken security or privacy; when it has no
recommendation it can defend; or when a finding comes back after its fix. The approval request
MUST list every agent decision. Approving confirms them, and the person can overturn any of them
instead.

**Delegated decisions.** A maintainer MAY give a written standing instruction that lets Copilot
take its recommended option in a person's place. It can cover clarification answers, intent and
plan approvals, decisions on analysis and review findings (including escalated threads),
assessment verdicts, lifting holds, and merging. The instruction MUST be linkable and name what it
covers. The maintainer can revoke it, or overturn any single decision, at any time. A decision it
covers meets the rules here that require a person's decision. Record it as decided by Copilot under
that instruction, with the link, never as made by the person. An instruction never covers live
operations (planning, provisioning, deployment, qualification, activation or release, in Azure or
elsewhere), or skipping required checks or independent reviews. Without an instruction, the other
rules apply unchanged.

Reuse approval for implementation details, technical corrections, task sequencing and
editorial fixes within those bounds. Cite the decision and relevant evidence, not another
sign-off. Changes to approved intent, risk acceptance, privacy, privileges, safety, material
cost or external commitments MUST return to a human before affected work proceeds. Reopen
only those decisions and their dependencies. Only a human, or Copilot under a
standing instruction, may accept an assessment verdict or merge a PR. Intent approval does not
authorize deployment, activation or release.

### XII. Retired (merged into IX)

Since 3.0.0, test-first acceptance is part of Principle IX. The number stays reserved.

### XIII. One Issue, One Feature, One Branch, One Pull Request

- A feature's artifacts live only in its own `specs/<NNN>-<slug>/` directory; another feature's
  directory MUST NOT be edited.
- An idea assessment lives only in `.specify/assessments/<NNN>-<slug>/` and carries evidence only.
- Feature numbers come from issue numbers (or timestamps), never sequential counters.
- Shared assets (this constitution, `.specify/`, `tooling/`, `.github/`) change only in their own
  pull requests.
- Split large features into independently testable and mergeable sub-issues, each with its own
  branch, PR and ledger. Cite the parent revision, owner, acceptance criteria, dependencies,
  remaining work and activation owner. Reuse applicable evidence. Reuse the parent decision
  only for increments explicitly covered by the same bounded approval (XI).
  Each increment MUST work independently with its new capability off by default.
  Prove absent or invalid configuration and upgrades preserve existing behavior
  without new side effects. An isolated development test (VIII) does not replace this proof.
  Block merge without it. Activation is a separate human decision; merging a part does not
  complete the parent.

### XIV. Separation of Duties

Implementers MUST NOT review their own work. Every PR requires independent Copilot code and
spec-conformance reviews against this constitution and the applicable artifacts, and CI including
`SDD gates`. Block merge for incorrect behavior, failed required checks, missing merge evidence,
unresolved material risk or critical security or safety issues. Fix blockers with evidence or
demonstrate why they do not apply. Escalate disputes and risk decisions to a human.

For nonblocking analysis or review findings, record the reason and either the resolution
or a linked follow-up with owner and checkpoint. Do not repeat approval or review just to
revisit a disposition. After its second batch of fixes, review triage MAY instead record an agent
reviewer's finding as a follow-up. The pull request MUST list that finding, so the person who
merges sees it. This never covers a person's comment, or a finding that reports a wrong result
(including a wrong merge or review decision), a security hole or a broken main flow.
No disposition waives a control. Independent reviewers MUST recheck
material changes, affected dependencies and related findings; reuse unaffected evidence.
Repeat full review if impact is uncertain. Required CI still runs.
Invoking a routine development run (VIII) is authorization, not self-review; neither that
run nor routine publication (XV) replaces or relaxes PR review.

### XV. Secure Supply Chain and Agent Credentials

Agent sessions use Agents secrets and workflows use Actions secrets, each least-privilege.
Dependencies are pinned to released versions and GitHub Actions to full commit SHAs, changed only
through reviewed pull requests. Every change MUST pass secret and dependency vulnerability scans in
CI before merge. Code that handles untrusted input, including text agents read,
gets tests for invalid and hostile input.

Operating-system packages layered on a base image pinned by digest MAY use a minimum-version
constraint, because distribution indexes keep only the latest release. This holds only while
every image build in CI and every publication scans the built image and fails on any HIGH or
CRITICAL finding. The minimum MUST change only through a reviewed pull request, with an adjacent
comment saying why it exists.

**Routine publication.** Building, scanning, publishing source or infrastructure as code and
publishing immutable commit-addressed images or artifacts, including on a `main` push with
a feature disabled, require no extra human or domain approval. Distribution alone is not
deployment, activation, release or an affected live operation. Trusted publishers MUST enforce
required scans, verify integrity and source provenance, prevent artifact overwrites and
conflicting writes, and respect incident and operational holds. Stop if controls are unverified.
Promotion, release tags, registry repairs and automatic deployment are not authorized by this
rule. If merging to `main` triggers publication, verify the publisher's controls and holds
**before merge**; enforce artifact checks before the write. Block the trigger unless unsafe
writes are prevented. Any accompanying operational effect requires its own evidence and
authorization before the trigger, even for a documentation-only change.

### XVI. Simplicity and Traceability

Choose the simplest design that meets the spec. Prefer existing facilities. A new service,
store, abstraction or orchestration layer MUST trace to a concrete requirement or measured need
that existing facilities cannot meet. Explain material trade-offs once; track speculative
improvements separately.

The commit that lands on the default branch MUST be a Conventional Commit ending with
`Refs #<issue>`. With squash merges, that is the pull request's title and body; branch commits
aren't kept and aren't bound by this rule. The final line of a managed SDD pull request body MUST
be `Refs #<issue>`. On its squash commit, only GitHub-generated co-author attribution and its
separator may follow that line.

### XVII. Accessible Frontends

Every frontend MUST conform to WCAG 2.2 Level AA, checked for new and changed user journeys
before release.

### XVIII. Evaluated Agent Behavior

A change to model or agent behavior (prompts, instructions, tools, or routing) MUST pass an
evaluation before release: versioned representative conversations with pass criteria, run against
the change, with recorded results. A regression blocks release. Until that evaluation suite exists
(#119, #126), record a manual Test Lab check instead: link scenarios and results from the PR
or release record before release, or earlier if needed for safe activation.

## Architecture and Operational Constraints

Allegro is an Azure-based call center in which agents and OpenAI realtime models handle phone
calls. Designs MUST document call ownership, model and agent responsibilities, handoffs, and the
response to telephony, service, or model failure. Audio, recordings, transcripts, prompts, and
model outputs MUST have documented collection, access, retention, deletion, and residency rules,
and a jurisdictional recording and disclosure review, before production use. Logs and telemetry
MUST exclude raw sensitive call content unless a security-approved exception sets access and
retention controls.

## Development Workflow and Quality Gates

Follow [`docs/process.md`](../../docs/process.md). Link evidence once from `gates.md` or the
PR, with owner, revision and target where applicable. Missing evidence blocks the action it
protects. Meet **all** applicable conditions before the earliest trigger, including merge.

Run full integration suites and historical analysis on `main` or `int` when not needed for
merge. Complete performance qualification and live checks before the activation or release
they protect. Track optional polish separately. Defer only if correctness is proven and delay
cannot expose sensitive data, expand live access or cause an unsafe or irreversible effect.
If safety is uncertain, block merge until verified. Prove any claimed inactivity (X).
Record pending work, owner and due checkpoint; never count simulations as live results.
On failure, stop affected promotion, fix or roll back and reverify. Live work requires its
own authorization.

Target **under 15 minutes** for ordinary required PR CI, not a timeout or merge condition.
Do not pause solely for a phase boundary or repeat unchanged paperwork. Mandatory checks,
human decisions and execution limits still apply.

| Before | Required evidence and decision |
| --- | --- |
| Implementation | Approve bounded intent once (XI). Cover applicable feasibility, call targets, contracts, risks, tests and recovery at the depth required by X. Complete domain reviews or explicitly approve X's limited deferral. |
| Routine publication | Enforce XV's scans, provenance, integrity, immutable artifact writes and holds. No additional approval, including for a disabled increment. |
| Merge | Prove correctness, regression coverage, safe defaults and any claimed inactivity (IX, X, XIII). Pass affected builds, type checks and lint, security, secret and dependency scans, applicable policy and Terraform checks, all required CI including `SDD gates`, and independent code and spec reviews (XIV). Clear blockers and check publication triggers (XV). Merging MUST NOT activate unqualified behavior. |
| Routine development plan / apply | One authorized maintainer invocation under VIII covers both steps, including isolated pre-merge PR testing. Bind the plan to the target and revision; record the result and any recovery or cleanup afterward. |
| All other Terraform plan / apply | An environment reviewer other than the run author approves planning, then reviews the exact plan, impact, cost and recovery before separately approving apply. Apply only that verified plan; changes require fresh review. Verify deployed state afterward. |
| First activation or affected live operation, whichever comes first | For a deferral (X), complete all deferred reviews and resolve findings before activating or undertaking affected live planning, provisioning, deployment or qualification. Obtain separate human authorization for the action. Neither distribution alone (XV) nor an isolated test outside the deferred capability (X) triggers this gate. |
| Activation | Verify actual quota, connectivity, access, privacy, monitoring, rollback and applicable accessibility and behavior checks. Require explicit human authorization for the environment and audience. Restrict live qualification to approved tests; disable or roll back on failure. |
| Production release | Before exposure, a maintainer MUST verify applicable live results, security dispositions (II), privacy and jurisdictional obligations, load and failure targets (VI), alerts (VII), WCAG 2.2 AA (XVII), agent evaluations or the XVIII transition check, runbooks and rollback, then explicitly approve release. |

## Governance

This constitution takes precedence over conflicting practices, templates and plans. At each
review, record evidence or gaps for the current decision and identify pending later checks.

Amendments MUST use a dedicated pull request that runs `/speckit-constitution`, carries the
`constitution` label, states rationale, impact, and migration actions with owners, and has
maintainer approval. They update the version (MAJOR for incompatible removals or redefinitions,
MINOR for new or expanded guidance, PATCH for clarifications) and the last-amended date, never the
ratification date. Follow-ups to dependent guidance go in separate pull requests; retired numbers
aren't reused. Deviations outside a principle's own exception path require an amendment.

After adoption, feature owners MUST retain existing commitments until reconciled. Reuse valid
approvals and evidence; do not rewrite plans just to change format. For a changed commitment
(including moving a promised merge check), present one delta: what moves, why it is safe,
who owns it and when it is due. Update affected artifacts and the ledger, and obtain human
approval of the delta and dependent decisions (XI). Deferral is not completion.

This amendment grants no retroactive waiver or operational permission. Only hold owners, or
Copilot under a standing instruction (XI), may lift explicit holds. Until separately changed,
comply with all existing harness, artifact, gate reset, review, CI, GitHub and environment
requirements, even where stricter. Where they ask for a person's decision, a delegated decision
(XI) meets them. A check that does not accept delegated decisions yet still blocks.

**Version**: 9.0.0 | **Ratified**: 2026-10-21 | **Last Amended**: 2026-12-25
