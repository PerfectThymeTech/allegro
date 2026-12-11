# Allegro Constitution

## Core Principles

### I. Azure-First Platform

Production hosting, identity, networking, storage, observability, and delivery tooling MUST use
Azure services and Azure-compatible tools by default. OpenAI realtime model integrations MUST
be designed for Azure-hosted operation, with model availability, regional support, and service
quotas verified before a design is approved. A non-Azure platform dependency MUST have a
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

Code, features, and designs MUST be documented in the same change that introduces or modifies
them: interfaces (purpose, inputs, outputs, failures, security assumptions), features (behavior,
configuration, usage, recovery), and services (setup, contracts, dependencies, deployment,
rollback, runbook). Architectural decisions MUST be recorded. Designs MUST be Markdown with
Mermaid diagrams of the affected boundaries, data flows, and sequences, updated with the design.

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
a committed lock file. Changes MUST pass formatting, validation, and security checks, have their plan
reviewed before apply, and document impact and recovery. State MUST use an access-controlled,
encrypted, locked remote backend; state and plan files MUST NOT be committed or logged. Another
IaC tool requires an amendment.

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
without the fix. Required tests MUST run in CI; missing, failing, skipped, or weakened tests block
merge and release. A feature is done when `/speckit-converge` reports `Converged`, all tasks are
checked, and CI is green.

### X. Specification Before Code

Every behavior change MUST trace back to a GitHub issue and a specification in
`specs/<NNN>-<slug>/`, where `NNN` is the zero-padded issue number. Specifications describe
**what** and **why**; plans describe **how**. Code that implements behavior missing from the spec
is a defect, even if it works. Changes that don't alter behavior (documentation, CI, dependency
bumps, and tooling, including the harness under `.github/` and `tooling/`) MAY skip the spec only
with the `sdd:exempt` label and a stated reason.

### XI. Humans Own Intent and Decisions

People decide what gets built and whether it ships; agents propose:

- A human answers every clarify question and analyze finding; agents MUST NOT answer their own
  questions or treat silence as consent.
- Clarify and analyze repeat until nothing remains open. CRITICAL and HIGH findings are fixed,
  never accepted.
- Implementation starts only after human approval recorded in `gates.md`; a human merges every
  pull request.
- An idea assessment's verdict takes effect only after a person accepts it.

### XII. Retired (merged into IX)

Since 3.0.0, test-first acceptance is part of Principle IX. The number stays reserved.

### XIII. One Issue, One Feature, One Branch, One Pull Request

- A feature's artifacts live only in its own `specs/<NNN>-<slug>/` directory; another feature's
  directory MUST NOT be edited.
- An idea assessment lives only in `.specify/assessments/<NNN>-<slug>/` and carries evidence only.
- Feature numbers come from issue numbers (or timestamps), never sequential counters.
- Shared assets (this constitution, `.specify/`, `tooling/`, `.github/`) change only in their own
  pull requests.
- Large features are split into independently merged sub-issues.

### XIV. Separation of Duties

The agent that implements a change MUST NOT review it. Every pull request gets Copilot code
review, the spec-conformance reviewer (checking `spec.md`, `plan.md`, `tasks.md`, and this
constitution), and the CI checks, including `SDD gates`. Findings are fixed, or a human dismisses
them with a reason.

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

Choose the simplest design that meets the spec, and record rejected alternatives with reasons in
`plan.md`. The commit that lands on the default branch MUST be a Conventional Commit ending with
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

Features follow the gated cycle in [`docs/process.md`](../../docs/process.md). Gate state lives in
`specs/<feature>/gates.md`; the `SDD gates` check blocks merge until every gate has passed.

1. Specifications MUST define behavior, data sensitivity, failure behavior, documentation
   deliverables, and measurable acceptance criteria, including capacity targets for call paths.
2. Plans MUST identify Azure dependencies and quotas, contracts, Terraform resources, threats and
   controls, Mermaid designs, and the tests that show compliance with these principles.
3. Before a production release, maintainers MUST verify security findings, runbooks, and rollback
   readiness. Missing evidence blocks release.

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

**Version**: 3.0.0 | **Ratified**: 2026-10-21 | **Last Amended**: 2026-12-11
