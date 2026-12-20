# Feature Specification: Console v2 · Per-user drafts with change tracking

**Feature Branch**: `copilot/feature-console-v2-per-user-drafts`

**Issue**: #129

**Created**: 2026-12-20

**Status**: Draft

**Input**: [#129](https://github.com/PerfectThymeTech/allegro/issues/129), revised 2026-12-20,
part of Console v2 (#176). The first merge replaces two tab-local drafts with one
management-owned draft per editor and environment. Editors can resume saved work
and publish it together through the existing Console without building Releases.

## Clarifications

### Session 2026-12-20

[Maintainer answers for the rewritten specification](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436) — clarification only.

- Q: What may an editor see about overlapping work? → A: Only their own draft content and which of their own targets overlap, never the other editor's identity or values.
- Q: How long is the draft recoverable? → A: Revoke access immediately on role loss. Retain until publish, discard or the approved retention limit, whichever comes first, without extra inactivity expiry.
- Q: How do the two shell controls lead to review? → A: The provisional status pill followed by **Review and publish** opens the same small dialog from either control, with any required update before publication.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Resume and undo work (Priority: P1)

As an editor, I want to resume both sets of edits and undo just the changes I choose.

**Why this priority**: Signing out currently loses work, and each page publishes separately.

**Independent Test**: Save an agent edit and a channel setting at R13, sign out and
resume on another device. Try reverting, discarding and saving from a stale tab.

**Acceptance Scenarios**:

1. Given both saves, when I sign back in, I see two changes against R13. My other
   environment and another editor's personal summary show neither.
2. Given a timeout changed from 30 to 45 seconds, saving 60 updates the same
   change. Restoring 30 clears its marker. Discarding the remaining edit leaves live at R13.
3. Given a newer save elsewhere, my stale save fails with guidance to reload the
   current draft. The accepted edits survive.
4. Losing the editor role immediately denies access even in an open session.
   Regaining it restores access to the same draft only if it is still retained.

### User Story 2 - Reconcile and publish together (Priority: P1)

As an editor, I want to review my saved changes without overwriting a colleague's work.

**Why this priority**: Unpublished overlap is advisory, but publishing against an old base is unsafe.

**Independent Test**: Start two drafts at R13, publish one, then update and publish the other.

**Acceptance Scenarios**:

1. While both drafts change the same agent or setting, each owner sees only their
   overlapping targets, without names or values in the warning.
   Once a colleague publishes R14, my provisional label advances to R15 and publication is blocked.
2. Opening either control leads to the same review dialog, with the required update
   before publish. Updating brings in unrelated live edits automatically. If two fields conflict,
   choosing mine for one and live for the other keeps only my outstanding difference.
3. Canceling confirmation leaves the draft intact. A successful review and publish
   commits graph and settings together and clears only the published draft.

### User Story 3 - Attribute saved actions safely (Priority: P1)

As an authorized auditor, I need to trace saved actions even after an edit is undone.

**Why this priority**: Accountability must not expose prompts or settings.

**Independent Test**: Compare permitted audit metadata with the change count after a revert.

**Acceptance Scenarios**:

1. Saving a change and restoring its base leaves no outstanding change, but both
   actions remain attributable without recording either value.
2. A non-owner cannot read, change or publish my draft. A tester cannot retrieve draft prompts.

### Edge Cases

- Concurrent first saves cannot create duplicates. A stale tab cannot resurrect a discarded
  or published draft. A failed save must not be reported as saved.
- An edit against a live deletion requires a choice. If live or the draft changes during
  resolution or review, refuse the stale action and let the editor refresh before retrying.
- A committed revision with audit pending is a success. Recovery must not republish it,
  duplicate its audit entry or delete newer work.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The first accepted save in Agent Studio (Community and Agent) or Channels
  (Settings) starts one durable draft against the exact live revision. Both editors
  restore the owner's saved work after sign-out, session expiry or a device change.
- **FR-002**: Protect drafts as sensitive management data under current access and storage
  rules. Never give the runtime draft access. Revoke access immediately on role loss
  without deleting the draft. Retain it only until publication, whole-draft discard
  or the approved retention limit, whichever comes first. No extra inactivity expiry
  or extension of draft or audit retention is authorized.
- **FR-003**: Enforce identity, editor role, ownership, environment and cross-site
  request forgery (CSRF) checks on the server. Only the owning editor may read, change,
  discard, update or publish a draft. Deny tester-only accounts access to prompts.
  No peer access to draft content, differences or audit is granted.
- **FR-004**: Reject stale writes with reload guidance. Require confirmation to restore
  one target to base or discard the entire draft. Cancellation changes nothing;
  neither discard changes live or another owner's work.
- **FR-005**: Compare configurations consistently for additions, removals and edits.
  Summarize each changed target once by kind, change, author and last edit time.
  Recompute against the base on every save; remove reverted differences. The marker
  contract supplies the owner's changed targets, before/after values and accessible text.
- **FR-006**: Use the existing shell slots only for a nonempty personal draft. Show a
  provisional next-revision and count pill followed by **Review and publish**.
  Both controls open the same interim review dialog. Shorten the pill on
  narrow screens without losing the accessible count or action. Show a badge only
  when Releases exists. Refresh on load and change, not rapid polling.
- **FR-007**: Warn each owner only about their own overlapping targets in the same
  environment. Reveal no other editor's identity or values and never block publication
  on unpublished overlap. When live advances, announce that an update is required and
  block publishing. On update, merge independent edits automatically. For each conflict
  show mine and live; apply only after every explicit choice. Cancel preserves the draft.
  On success advance the base and recompute changes without modifying live.
- **FR-008**: A small interim dialog summarizes the draft, provisional revision, warnings
  and blockers. Present any required update before the publish action.
  Preserve existing validation (unreachable communities warn, invalid
  ones block) and explicit confirmation for changed voice instructions or platform rules.
  Recheck the reviewed draft and exact live version at publication. Assign the revision
  atomically, report the committed number and any pending audit, and remove the published
  draft only after success. Retain work on rejection or failure before commit.
- **FR-009**: Attribute saves, discards, updates and publication using existing audit
  protections. Record action, actor, time, outcome and relevant identifiers only.
  Neither audit nor logs may contain prompts, settings, summaries, differences or other content.

### Key Entities *(include if feature involves data)*

- **Draft**: The owner's versioned graph and settings in one environment, distinct from
  its committed base and today's live revision. Its provisional number reserves nothing.
- **Change**: A target's current difference from base, distinct from the audit of saved actions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Focused tests across two owners and environments show correct restoration,
  counts and markers, zero unauthorized operations and no content in logs or audit.
- **SC-002**: Focused tests of concurrent saves, conflict resolution, discard, failed
  publication and recovery show no lost accepted edits, no unresolved conflict
  published and exactly one revision per successful publish.
- **SC-003**: Meet WCAG 2.2 AA. Demonstrate a representative keyboard-only journey from
  draft status through update and review in both themes, with visible focus and announced state.
- **SC-004**: Before activation, the feature owner qualifies reads and counts against the
  proposed 300 ms p95 target under representative use. Live benchmarks are not a merge gate.
- **SC-005**: Before merge, tests and configuration comparisons prove the feature is off
  by default and in every environment. Absent or invalid settings, upgrade and rollback
  preserve the current shell and publication path without new access, provisioning, writes or cost.

## Assumptions

- **Settled in #129**: one draft per owner and environment, mandatory update on a stale
  base and advisory unpublished overlaps. Reuse the shell and shared components (#127, #123, #124).
- **Proposed defaults, not approvals**: Agent, Handover, Channel, Community and Tool,
  with shared voice edits under Channel; one audit entry per accepted save including
  a return to base. “Draft R14 · 4 changes”, wording and dimensions are illustrative.
- **Enhanced track (v7)**: durable sensitive data requires threat, failure, cost and
  recovery analysis. Identify any new storage or permissions and obtain applicable
  independent domain reviews before intent approval. No deferral, activation or rollout
  is authorized. Update affected behavior, data contracts and recovery guidance together.
- Keep the comparison reusable by #138. Releases history (#138), full review UI (#154),
  new validation and approval (#166), page-specific markers (#136, #137, #150), draft
  testing (#142), search (#134) and notifications (#146) remain separate.
