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

### Session 2026-12-21

[Owner design direction](https://github.com/PerfectThymeTech/allegro/pull/290#discussion_r5000020231)
for review comment r4998881802, as relayed for this revision. Design inputs only;
not implementation approval, a security review or an accepted risk.

- Q: Who attributes a committed action when its owner is revoked or never reads again? → A: The synthetic host, on its own schedule and independent of anyone reading. Ordinary requests never deliver another owner's attribution. Revoked sessions stay invalid and are never revived. Recovery handles metadata only and never accesses draft content.
- Q: When and within what bounds does the host retry? → A: At host start, every five minutes and at teardown. Each complete attempt has two seconds. Each pass has 60 seconds, including 12 seconds reserved for work other than delivery. One failing item never stops the others.
- Q: How much attribution may be pending at once? → A: At most 24 per disposable store. At that limit, refuse every new save, discard, update or publication with "temporarily unavailable" before anything is committed. A retry of an already committed action is never refused for capacity and never applied twice (see the clarification below).
- Q: What happens at teardown while attribution is pending? → A: Fail the test and alert if the pending count is nonzero or cannot be read, then dispose of the synthetic data anyway. (Refined by analyze pass 6, Q6, below.)
- Q: What if attribution can't be delivered before its deadline? → A: Keep the existing expiry. Alert while attribution is at risk or the pending list is unavailable, and never claim proof after the records are deleted. Add no live worker, endpoint, grant or retention extension.

[Maintainer answer to analyze pass 4, Q7](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7913126359) — clarification only.

- Q: What does "retries of committed actions keep their recorded outcome" mean? → A: A retry of a committed action is never refused for capacity and never applied twice. In-request reconciliation returns the committed result, and a stale client retry gets today's conflict and reloads the committed state.

[Maintainer answer to analyze pass 6, Q6](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919638217) — clarification only.

- Q: Does a test that deliberately leaves attribution pending fail at teardown? → A: No, if the test declares that it expects attribution to remain pending. Every other pending count fails the test, an unknown count always fails, and teardown alerts and disposes of the synthetic data in every case.

## Scope and impact

```sdd-scope
{
 "repair": false,
 "expected": "In the synthetic test host, an editor resumes one private saved draft across both pages, undoes chosen changes, and reviews and publishes it together; every committed action is attributed even if the editor loses access. Shipped entry points behave exactly as before.",
 "source": null,
 "impact": {
  "internalOnly": {
   "value": "no",
   "fact": "Adds an owner-visible draft journey, a draft contract and stored records, exercised only by the synthetic test host."
  },
  "intentChanged": {
   "value": "yes",
   "fact": "Issue 129 replaces two tab-local drafts with one saved draft per editor and environment."
  },
  "interaction": {
   "value": "yes",
   "fact": "The shell shows a draft pill and one shared review dialog, and both editors show change markers."
  },
  "interface": {
   "value": "yes",
   "fact": "Adds the internal /draft/v1 contract; no deployed route registers it."
  },
  "data": {
   "value": "yes",
   "fact": "Adds draft, publication marker and command receipt records to the synthetic partition only."
  },
  "access": {
   "value": "yes",
   "fact": "Adds owner-only draft authorization with immediate revocation in the synthetic authority; grants no new access."
  },
  "security": {
   "value": "yes",
   "fact": "Ownership, session, CSRF and host recovery boundaries protect the draft path."
  },
  "privacy": {
   "value": "yes",
   "fact": "Drafts hold prompts and settings; audit, alerts and logs carry metadata only."
  },
  "breaking": {
   "value": "no",
   "fact": "Existing routes, publication and shell are unchanged when drafts are not composed, which is every shipped entry point."
  },
  "destructive": {
   "value": "no",
   "fact": "Discard and publish delete only the owner's confirmed synthetic draft; no live or existing record is overwritten or removed."
  },
  "irreversible": {
   "value": "no",
   "fact": "Nothing is written to live stores, so reverting the merge needs no migration or cleanup."
  }
 }
}
```

Visual decision: one provisional status pill, then **Review and publish**; either opens the same small dialog, read top to bottom as summary, warnings, any required update, then publish ([maintainer answer Q3 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436)).

Acceptance scenarios: user stories 1 to 3 below state them for resuming, publishing and attribution.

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
3. Given my committed save is still unattributed when I lose the editor role and nobody
   reads drafts again, the synthetic host attributes it to me once after the audit store
   recovers. My old session stays denied and no draft content is read.
4. Given 24 actions awaiting attribution, any editor's new save is refused as temporarily
   unavailable and changes nothing. A retry of my already committed save is never refused
   for capacity and never applied twice: it returns the committed result, or a conflict
   that asks me to reload the saved state. New saves succeed again once attribution catches up.

### Edge Cases

- Concurrent first saves cannot create duplicates. A stale tab cannot resurrect a discarded
  or published draft. A failed save must not be reported as saved.
- An edit against a live deletion requires a choice. If live or the draft changes during
  resolution or review, refuse the stale action and let the editor refresh before retrying.
- A committed revision with audit pending is a success. Recovery must not republish it,
  duplicate its audit entry or delete newer work.
- Pending attribution must not depend on its owner returning, and it must never revive a revoked
  session. One permanently failing item cannot block the others. An outage that lasts until the
  deadline raises warnings, not a retention extension. Once a record expires, no proof of
  attribution or loss is claimed.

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
  In the synthetic host, complete committed attribution without relying on its owner:
  - **Who:** the host retries pending attribution independently of readers, at host start,
    every five minutes and at teardown. Ordinary requests never deliver another owner's
    attribution. Recovery uses metadata only: no draft content, session or access
    decision, and a revoked session stays invalid.
  - **Bounds:** at most 24 actions may await attribution per disposable store. Give each
    complete attempt two seconds and each pass 60 seconds, including 12 seconds for
    non-delivery work. Count an action as attributed only when it is recorded and confirmed
    within its attempt. Failures of one action never stop the others.
  - **Capacity:** at the limit, refuse every new save, discard, update or publication as
    temporarily unavailable before commit, whoever its owner is, without revealing whose
    work is pending or how much. A retry of a committed action is never refused for capacity
    and never applied twice: reconciliation returns the committed result, and a stale client
    retry gets the existing conflict and reloads the committed state.
  - **Expiry and evidence:** keep existing deadlines. Never start an attempt that can't finish
    before the deadline, and alert while attribution is at risk or the pending list is
    unreadable. After deletion, claim neither attribution nor loss.
  - **Teardown:** fail the test and alert when attribution remains pending, unless the test
    declares that it expects attribution to remain pending. Always fail when the count is
    unknown. Alert and dispose of the synthetic data in every case.
  - **Scope:** add no live worker, endpoint, grant, role or retention change. Shipped
    composition gains no recovery or capacity limit.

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
- **SC-006**: Before merge, focused synthetic tests on a controlled clock cover attribution
  recovery. Under the plan's stated scheduling and availability conditions they show:
  - with no readers and a revoked owner, each pending action is attempted at least every six
    minutes and at least nine times before a one-hour deadline;
  - attribution completes within six minutes once the audit store is available;
  - never more than 24 actions await attribution;
  - a failing action never blocks the others;
  - at-risk or unavailable warnings fire before expiry;
  - teardown fails on a pending count unless the test declares it, always fails on an unknown
    count, and still alerts and disposes of the data;
  - shipped composition is unchanged.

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
