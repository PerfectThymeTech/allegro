# Feature Specification: Read-only evidence for an `int` rollout

**Feature Branch**: `copilot/automate-azure-verification`

**Issue**: #229

**Created**: 2026-12-20

**Status**: Draft

**Track**: Enhanced. A separate reader and a trusted request path change the access boundary.

**Input**: [Issue #229](https://github.com/PerfectThymeTech/allegro/issues/229).
A successful plan or a matching app template does not prove which images receive traffic.
Maintainers need evidence they can cite without giving an agent access to Azure.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Verify both serving images (Priority: P1)

An integration maintainer compares a reviewed deployment with what runtime and
management actually serve, without repeating the deployment.

**Why this priority**: A healthy latest revision can coexist with stale traffic.

**Independent Test**: Replay synthetic observations for both apps, changing only
the recipient on the last page and the time at which traffic moves.

**Acceptance Scenarios**:

1. **Given** healthy latest revisions and matching templates, **when** all traffic
   goes to active, healthy revisions with the reviewed images, **then** report
   both apps verified and account for each recipient, including split traffic.
2. **Given** 1% still goes to a previous image on a later page, **when** it
   remains there at the shared deadline, **then** fail the rollout even if the
   other app passed. A fresh complete match within the window can pass.
3. **Given** a failed image pull, a denied read or an unreadable second page,
   **when** verification ends, **then** distinguish the failure from an observed
   mismatch and never substitute the configured image for a serving image.

---

### User Story 2 - Request and cite safe evidence (Priority: P1)

A trusted agent requests a fixed observation for a reviewed deployment. A
reviewer can tell what was observed, when, and what remains untested.

**Why this priority**: A request must not confer deployment rights or reveal private settings.

**Independent Test**: Exercise approved and rejected requests with synthetic
deployment records and private test markers in both successful and failed reads.

**Acceptance Scenarios**:

1. **Given** an authorized request, **when** a reviewer follows its citation,
   **then** the report identifies the candidate and deployment run, shows each
   app's outcome, and labels functional and private probes as not run.
2. **Given** a fork, unreviewed revision, wrong run, custom target or command,
   **when** requested, **then** refuse before obtaining Azure access.
3. **Given** an unexpected private image or diagnostic, **when** the read fails
   validation, **then** publish a fixed reason and safe next step, not the input.

---

### User Story 3 - Check historical weights once (Priority: P1)

The deployment maintainer closes the outstanding #195 observation only when a
normal authorized rollout provides independent evidence of revision roles.

**Why this priority**: Seeing only a serving revision says nothing about how
Azure represents the weight of a historical revision.

**Independent Test**: Compare synthetic routing and deployment records with
complete revision lists, with and without historical rows.

**Acceptance Scenarios**:

1. **Given** independently known roles, **when** every historical weight is
   explicitly zero and every serving weight positive, **then** record the
   observation by role without exposing names.
2. **Given** no historical rows, **when** routine checks pass, **then** report
   the rollout result separately and leave history unknown, not verified zero.
3. **Given** a historical row with a missing or contradictory weight, **when**
   checked, **then** flag the discrepancy for investigation and keep the follow-up open.

---

### Edge Cases

- A matching tag in a different repository fails. A reviewed digest must match in full.
- A second page is required even when the first accounts for 100%. Duplicate
  revisions, repeated or off-target page links and conflicting reads invalidate the evidence.
- A superseding deployment can use identical images. An older report cannot verify the new run.
- A zero-weight row is not a recipient. A failed latest revision still matters
  to the separate latest-health check, even when it receives no traffic.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Accept only protected dispatch or a trusted post-apply handoff
  from this repository's trusted `main`. Bind the request and result to the
  exact reviewed candidate, both expected images and the corresponding `int`
  deployment run and attempt. Reject untrusted, missing, mismatched or superseded
  provenance. Never run caller code or accept arbitrary commands, targets or image overrides.
- **FR-002**: Limit a separate short-lived OIDC reader on a hosted runner to
  fixed control-plane reads of the two reviewed apps, their routing and revisions.
  No deployment credentials, state, plans, secrets, Graph, provider administration,
  application data, write privileges or private endpoint exposure. Neither the
  requesting agent nor a pull request receives credentials or raw results.
- **FR-003**: Reuse the [environment checker's rollout checks](../../docs/environments.md#image-rollout-checks)
  from #104 / #195 without a second selector. Require healthy latest revisions
  and compare each app's full reviewed registry, repository and tag or digest
  with its template and **every** positive-weight recipient. All recipients must
  be active and healthy. Require complete pagination, integer weights in 0–100,
  at least one recipient and exactly 100% total per app.
- **FR-004**: Share one five-minute rollout wait across both apps, health and
  traffic retries. Never restart it per check, page or app. Fail on persistent
  stale traffic, failed rollout, denied or incomplete reads, malformed or
  contradictory evidence. Do not retry a wrong template as rollout lag.
- **FR-005**: Provide a citable, timestamped control-plane result for the bound
  deployment. Show expected versus observed state per logical app, using only
  validated public image references and review-safe revision labels that
  distinguish recipients without exposing resource names. Distinguish verified,
  failed, unavailable and not-run outcomes. Never imply functional or private
  data-plane success. Map stable reason codes to fixed next steps such as
  checking the reviewed pin, escalating denied access or investigating a failed pull.
- **FR-006**: Apply the same disclosure limits on success and failure across
  logs, summaries, artifacts and citations. Exclude raw responses, free-form
  diagnostics, environment identifiers, settings, caller data, tokens and private
  plans. Withhold unsafe values rather than echoing them in errors.
- **FR-007**: Follow the [one-time history check](../../docs/runbooks/image-publishing.md#one-time-follow-up-historical-traffic-weights)
  after a normal authorized rollout stabilizes. Determine roles from routing and
  deployment records, never age or the weights under test. Check every unfiltered
  page and report only field presence and integer values by role. Require explicit
  zero for each historical row and positive weights for serving rows. Absent
  history or uncertain roles leave the observation pending; never create revisions
  or move traffic for proof.
- **FR-008**: Keep verification inactive until a maintainer approves the access
  boundary and separately authorizes live use. Any new identity or federation
  requires reviewed Terraform and separate approval. No apply, promotion, live
  journey, general command interface or automatic remediation.
- **FR-009**: For five authorized deployments, run in shadow mode
  without changing deployment decisions. For each run the maintainer compares
  the report with independent deployment evidence and records any false pass
  and whether a portal lookup was needed. Flag disagreements for investigation;
  unverified comparisons cannot count as successful pilot evidence.

### Key Entities

- **Deployment**: Reviewed candidate and run attempt with an expected image per app.
- **Observation**: Time-bound evidence for that deployment, including recipient
  state by app, reason codes and a separate history finding.
- **Pilot record**: A citation to the observation and the maintainer's comparison and lookup outcome.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Synthetic healthy and recovered rollouts verify both apps. No stale,
  failed-pull, partial-page, invalid-weight, conflicting, denied or wrongly bound
  case passes. Total rollout wait never exceeds five minutes.
- **SC-002**: All rejected requests cause zero Azure reads. Across all synthetic
  outcomes there are zero writes and zero private test markers in published output.
- **SC-003**: Reviewers can distinguish skipped probes and missing history from
  successful checks in every sample. Only independently verified history closes #195's follow-up.
- **SC-004**: Across five authorized shadow deployments, zero false passes and
  at least four decisions without portal lookup. Synthetic results do not count.

## Assumptions

- The [Terraform delivery runbook](../../docs/runbooks/terraform-delivery.md)
  remains authoritative for apply and its existing checks. This report neither
  replaces those checks nor certifies a release.
- Shared workflow changes require a dedicated PR under Constitution XIII.
  Independent domain review and human intent approval precede implementation.
  Neither this draft nor merge grants live access. If verification is disabled,
  operators retain the existing deployment and manual evidence process.
