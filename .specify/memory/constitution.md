# Allegro Constitution

> **Draft for [#224](https://github.com/PerfectThymeTech/allegro/issues/224), not adopted.**
> Version 3.0.0 remains in force. The version and amendment date below are proposed.

## Core Principles

### I. Azure-First Platform

Production hosting, identity, networking, storage, observability, and delivery tooling MUST use
Azure services and Azure-compatible tools by default. OpenAI realtime model integrations MUST
be designed for Azure-hosted operation. Before design approval, verify documented model and
region support and compare required capacity with published limits. Verify actual quota and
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

Document affected behavior, configuration, use, recovery and architectural decisions in the
same change. Markdown designs MUST include Mermaid diagrams for changed boundaries, flows
or sequences; contracts for changed interfaces (purpose, inputs, outputs, failures and security);
research for unresolved feasibility or risk; and runbooks for changed setup, dependencies,
deployment, operations or rollback.
Link unchanged material and explain omissions, regardless of track.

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

Call processing MUST scale horizontally with explicit session state. Each call-handling feature
MUST set measurable capacity, latency, availability, and recovery targets before implementation,
covering telephony, realtime model sessions, quotas, and cost per call. Autoscaling MUST follow
active sessions or load, not CPU alone. Queues, timeouts, and retries MUST be bounded, overload
MUST trigger backpressure, retried side effects MUST be idempotent, and session routing,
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
impact and recovery, and receive independent plan review before apply. State MUST use an
access-controlled, encrypted, locked remote backend; state and plan files MUST NOT be committed
or logged. Another IaC tool requires an amendment.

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
without the fix. Every track MUST run correctness and regression tests in CI before merge.
Missing, failing, skipped or weakened required tests block merge and release. Live qualification
is additional evidence, not a substitute. `Converged` from `/speckit-converge`, completed tasks
and green CI establish implementation completion, not permission to activate or release.

### X. Specification Before Code

Every change MUST link a GitHub issue. Behavior changes require a spec (**what** and **why**)
in `specs/<NNN>-<slug>/` using the zero-padded issue number. Unspecified behavior is a defect.
Only a demonstrated absence of behavior change permits skipping the spec, with `sdd:exempt` and
a recorded reason. File names, tooling (including the harness), CI and dependency changes
confer no automatic exemption.

Record the highest applicable track and rationale before implementation:

- **Enhanced** for changes to trust boundaries, sensitive data handling, infrastructure,
  irreversible writes or material cost. Add threat, failure, cost and recovery analysis and
  require independent review by each affected domain owner before approving the design.
- **Compact** only for a localized restoration of an existing requirement without enhanced
  risk or a new commitment. A short `spec.md` MAY include the plan and tasks inline. Cite the
  requirement, reproduction, expected result and bounded fix. Write the failing regression first.
- **Standard** otherwise. Standard and enhanced changes require `spec.md`, `plan.md` (**how**)
  and `tasks.md` with requirement-to-test traceability.

Reassess on new evidence or changed scope. If uncertain, use the higher track. Stop affected
work until missing evidence and renewed human approval cover any escalation.

### XI. Humans Own Intent and Decisions

Implementation MUST wait for explicit human approval of the design and tasks recorded with
scope, decisions and approver in `gates.md`. A human MAY resolve related clarification and
analysis questions and approve the resulting proposal in one response. Repeat both checks
until nothing remains open. Agents MUST NOT approve, answer for people or infer consent
from silence.

Implementers MAY fix a technical defect within approved scope without renewed approval or
acknowledgment. Cite the decision and regression evidence. Ambiguity, risk acceptance or changes
to scope, acceptance criteria, design decisions, privacy, security, safety, cost or external
commitments MUST return to a human. Reopen affected gates and dependent decisions and obtain
fresh approval before proceeding. CRITICAL and HIGH analysis findings MUST be fixed, never
accepted. Only a human may accept an assessment verdict or merge a PR.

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
  branch, PR and ledger. Cite the approved parent design revision and name the increment owner,
  acceptance criteria, dependencies, remaining work and activation owner. Reuse unchanged design
  evidence, not blanket approval. Each increment MUST work independently with its new capability
  off by default. Prove absent or invalid configuration and upgrades preserve existing behavior
  without new side effects. Otherwise block merge. Activation is a separate human decision;
  merging a part does not complete the parent.

### XIV. Separation of Duties

Implementers MUST NOT review their own work. Every PR requires independent Copilot code and
spec-conformance reviews against this constitution and the applicable artifacts, and CI including
`SDD gates`. Record each disposition with a fix and test evidence, proof a finding is inapplicable,
or an explicit human rationale for a permitted dismissal. Escalate disputes to a human.
Unresolved findings block merge. No disposition may waive a mandatory control.

Independent reviewers MUST recheck changed behavior, affected dependencies and related findings.
Reuse unaffected evidence; repeat full review if impact is uncertain. Required CI still runs.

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

### XVI. Simplicity and Traceability

Choose the simplest design that meets the spec. Prefer existing facilities. A new service,
store, abstraction or orchestration layer MUST trace to a concrete requirement or measured need
that existing facilities cannot meet. Record rejected alternatives and reasons in the plan;
track speculative improvements separately.

The commit that lands on the default branch MUST be a Conventional Commit ending with
`Refs #<issue>`. With squash merges, that is the pull request's title and body; branch commits
aren't kept and aren't bound by this rule.

### XVII. Accessible Frontends

Every frontend MUST conform to WCAG 2.2 Level AA, checked for new and changed user journeys
before release.

### XVIII. Evaluated Agent Behavior

A change to model or agent behavior (prompts, instructions, tools, or routing) MUST pass an
evaluation before release: versioned representative conversations with pass criteria, run against
the change, with recorded results. A regression blocks release. Until that evaluation suite exists
(#119, #126), such a change MUST instead record a manual Test Lab (today's Test page) check in its
pull request: the scenarios tried and their results.

## Architecture and Operational Constraints

Allegro is an Azure-based call center in which agents and OpenAI realtime models handle phone
calls. Designs MUST document call ownership, model and agent responsibilities, handoffs, and the
response to telephony, service, or model failure. Audio, recordings, transcripts, prompts, and
model outputs MUST have documented collection, access, retention, deletion, and residency rules,
and a jurisdictional recording and disclosure review, before production use. Logs and telemetry
MUST exclude raw sensitive call content unless a security-approved exception sets access and
retention controls.

## Development Workflow and Quality Gates

Follow [`docs/process.md`](../../docs/process.md). Link evidence, owner, revision and target
environment where applicable from `specs/<feature>/gates.md`. Missing evidence blocks the
corresponding action. Record outstanding live checks and their owners as pending, never passed
from simulations. If one action crosses several boundaries, meet **all** of them first.

| Before | Required evidence and decision |
| --- | --- |
| Design approval | Spec: behavior, sensitivity, failures, measurable acceptance and documentation. Plan: track, Azure feasibility (I), call targets (VI), affected contracts, Terraform, threats, controls, tests and rollback. Complete applicable independent review (X). |
| Merge | Prove correctness, regression coverage and safe defaults (IX, XIII). Pass CI, secret and dependency scans (XV), policy and Terraform checks as applicable, independent reviews and `SDD gates`. Human merge MUST NOT activate unqualified behavior. |
| Terraform plan / apply | An environment reviewer other than the run author approves planning, then reviews the exact plan, impact, cost and recovery before separately approving apply. Apply only that verified plan; changes require fresh review. Verify deployed state afterward. |
| Activation | Verify actual quota, connectivity, access, privacy, monitoring, rollback and applicable accessibility and behavior checks. Require explicit human authorization for the environment and audience. Restrict live qualification to approved tests; disable or roll back on failure. |
| Production release | Before exposure, a maintainer MUST verify applicable live results, security dispositions (II), privacy and jurisdictional obligations, load and failure targets (VI), alerts (VII), WCAG 2.2 AA (XVII), agent evaluations or the XVIII transition check, runbooks and rollback, then explicitly approve release. |

## Governance

This constitution takes precedence over conflicting practices, templates, and plans. Reviews in
specification, planning, code review, and release MUST record compliance evidence or a blocking
gap.

Amendments MUST use a dedicated pull request that runs `/speckit-constitution`, carries the
`constitution` label, states rationale, impact, and migration actions with owners, and has
maintainer approval. They update the version (MAJOR for incompatible removals or redefinitions,
MINOR for new or expanded guidance, PATCH for clarifications) and the last-amended date, never the
ratification date. Follow-ups to dependent guidance go in separate pull requests; retired numbers
aren't reused. Deviations outside a principle's own exception path require an amendment.

Approved work retains its criteria, evidence deadlines and controls. This amendment grants no
waiver or operational authorization. Until separately adopted procedures enforce a new track
or delegation, maintainers MUST keep the existing gates and artifact requirements.

### Amendment review notes (not policy)

**Why 4.0.0.** Delegated corrections, compact artifacts and moving live evidence out of design
redefine 3.0.0 gates. The aim is fewer repeat decisions, not fewer checks. Move these notes to
the dedicated `constitution` PR for explicit maintainer approval of the wording. XVI's landing
rule stays unchanged (#112). Nothing here changes production recording consent, disclosure or
jurisdictional review; #198 is independent.

**Walkthroughs under the proposal** (not reclassifications or approvals):

- [#104](https://github.com/PerfectThymeTech/allegro/issues/104) **Compact** for the read-only
  restoration of 004 FR-028/037. Approve a short spec citing both, update the image runbook
  and test wrong repository, stale serving revision and correct tag/digest. Keep the shared
  rollout deadline, post-apply check and deployment maintainer's pending historical-weight
  observation. New permissions or infrastructure changes require enhanced review and reapproval.
- [#123](https://github.com/PerfectThymeTech/allegro/issues/123) **Standard**: spec, plan, tasks,
  control contract and gallery docs. Agree keyboard and toast behavior together; recheck fixes
  against consumers. Test both themes, focus, announcements and UTF-8 limits, retaining manual
  speech checks. The gallery stays fixture-only. Adopting controls on product pages requires
  separate scope approval and WCAG evidence for those journeys.
- [#122](https://github.com/PerfectThymeTech/allegro/issues/122) **Enhanced**: add privacy and
  threat review, recording flow, API contracts, retention and rollback runbooks. Test default
  denial, per-session opt-in, roles, expiry and storage failure. Preserve explicit `int`-only
  Terraform configuration. If apply enables recording, obtain both independent plan approval
  and test activation authorization first. Access, alerts, expiry and SC-003/004 playback and
  five-call capacity checks remain pending authorized deployment.
  Changed retention needs renewed approval; production, customer and telephony capture stay out.

**Migration.** Allegro maintainers own requesting shared changes in
`PerfectThymeTech/agentic-engineering`, then separately adopting the released harness and
aligning process and reviewer guidance. Platform and release owners must map live checks to
environment approvals and rollback before use. Feature owners keep existing commitments.

**Pilot pending.** Maintainers will compare a similar standard change with
[PR #189](https://github.com/PerfectThymeTech/allegro/pull/189): 44 h 16 min open to merge
(including waits). Five routine decision points covered nine answers (two clarification
rounds and one analysis response), approval and merge. Count distinct decisions and grouped
points separately; report material escalations separately, excluding retries and automated
acknowledgments. Target one or two routine points, never cap legitimate decisions.

**Version**: 4.0.0 | **Ratified**: 2026-10-21 | **Last Amended**: 2026-12-16
