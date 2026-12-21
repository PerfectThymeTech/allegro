# Feature Specification: Offline rollout evidence for `int`

**Feature Branch**: `copilot/automate-azure-verification`

**Issue**: #229

**Created**: 2026-12-20

**Status**: Draft

**Track**: Compact (Constitution v7, X). This reversible, synthetic-only check
changes no live behavior, permissions or handling of real deployment data.

**Input**: [Revised issue #229](https://github.com/PerfectThymeTech/allegro/issues/229),
2026-12-20. A successful apply or matching template does not prove what serves
traffic. The first merge checks synthetic observations and produces a redacted
report a maintainer can interpret and an agent can cite. It cannot certify a live deployment.

## Clarifications

### Session 2026-12-20

- Q: How should the offline report highlight mismatches without hiding later failures? → A: [Option A](https://github.com/PerfectThymeTech/allegro/pull/292#issuecomment-7896975446): outcome and failures first, then a comparison table grouped by app with one row per recipient.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find a stale rollout (Priority: P1)

**Why this priority**: A maintainer needs to spot even one recipient serving an old image.

**Independent Test**: Replay synthetic runtime and management observations offline.

**Acceptance Scenarios**:

1. Both apps match, including split traffic across pages: show every recipient
   and a passing synthetic observation.
2. A later page shows 1% on an old image: fail if still stale at the deadline.
   Pass only on complete matching evidence within the shared window.
3. A failed pull, denied read or missing page: distinguish the cause and suggest
   the next check. Never report a configured image as proof of serving traffic.

---

### User Story 2 - Cite the right result safely (Priority: P1)

**Why this priority**: An agent must not disclose raw input or mistake a diagnostic match for deployment success.

**Independent Test**: Change only the candidate, run attempt or later check
outcome in a fixture. Include synthetic private markers on success and failure.

**Acceptance Scenarios**:

1. Identical pins on a different candidate or run do not make evidence transferable.
2. Matching images after a later deployment check failed: show the failure
   alongside the diagnostic match, never an overall success.
3. Complete serving data but no historical rows: show history as **unknown**,
   not zero. Label unperformed functional and private probes **not run**.

### Edge Cases

- A matching tag in a different repository fails. A reviewed digest must match in full.
- A second page is required even when the first accounts for 100%. Duplicate
  revisions, repeated or off-target page links and conflicting reads invalidate the evidence.
- A zero-weight row is not a recipient. A failed latest revision still matters
  to the separate latest-health check, even when it receives no traffic.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Bind each synthetic observation to the reviewed candidate revision,
  deployment run and attempt, observation time and expected image for each app.
  Missing, stale, mixed or conflicting bindings must never pass.
- **FR-002**: Use synthetic inputs only. Missing or invalid inputs must fail
  without live reads or fallback to deployment credentials. No workflow wiring,
  new identities, permissions, deployment, promotion or changes to Azure.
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
- **FR-005**: Lead with the synthetic outcome, any later deployment failures,
  candidate, deployment run and time. Group the comparison table by app, one
  row per recipient. Show the safe revision label, expected and serving images
  side by side, traffic share, activity and health. Follow
  with history, skipped probes, stable reason codes and diagnostic next steps.
  Distinguish absent history from an explicit zero and incomplete evidence from a mismatch.
- **FR-006**: Use validated public image references and safe labels for distinct
  revisions. Exclude settings, private plans, raw responses, environment IDs,
  credentials, caller data and free-form diagnostics from reports, logs and
  errors. Withhold unsafe values even when explaining a failure.
- **FR-007**: Document how to read and cite the report, trace differences to a
  recipient and act on each reason. Explain why simulated control-plane evidence
  describes routing and health, not a working user journey or private connectivity.

### Key Entities

- **Fixture**: Synthetic deployment record, expected images and paged app observations.
- **Report**: Redacted comparison for one fixture, separate from its deployment status.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Synthetic healthy and recovered rollouts verify both apps. No stale,
  failed-pull, partial-page, invalid-weight, conflicting, denied or wrongly bound
  case passes. Total rollout wait never exceeds five minutes.
- **SC-002**: All fixtures run offline with zero live calls and zero private
  test markers in any output, including errors.
- **SC-003**: For every sample, a reviewer using the guidance can identify the
  candidate and run, each app's result, unknown history, skipped probes and any
  later failure. Every failure has a stable reason and a safe next step.

## Assumptions

- [Terraform delivery](../../docs/runbooks/terraform-delivery.md) and its checks
  remain unchanged. Stop using or revert the offline report if it misleads or
  discloses unexpected data; no environment rollback is needed.
- **Follow-up only, not merge criteria**: Before operational use, CI and Azure
  owners separately address protected invocation and reader permissions, the
  independently evidenced [#195 history check](../../docs/runbooks/image-publishing.md#one-time-follow-up-historical-traffic-weights)
  and the authorized five-deployment pilot under [#229](https://github.com/PerfectThymeTech/allegro/issues/229).
  Synthetic results satisfy none of those live checks.
