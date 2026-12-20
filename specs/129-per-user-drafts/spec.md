# Feature Specification: Console v2 · Per-user drafts with change tracking

**Feature Branch**: `copilot/feature-console-v2-per-user-drafts`

**Issue**: #129

**Created**: 2026-12-20

**Status**: Draft

**Input**: [#129](https://github.com/PerfectThymeTech/allegro/issues/129), part of Console v2 (#176).
Editors need to resume work across devices and publish graph and settings edits together
without overwriting a colleague's work or losing their own.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Resume one personal draft (Priority: P1)

As an editor, I want saved Studio and Channels edits to follow me, not a browser tab.

**Why this priority**: Signing out currently loses work, and each page publishes separately.

**Independent Test**: Save on both pages at R13, end the session and reopen on another device.

**Acceptance Scenarios**:

1. **Given** no draft, **when** I save a Billing Desk voice addition and change the voice idle
   timeout from 30 to 45 seconds, **then** both appear in one draft based on R13. Live stays R13.
2. **Given** my session ends, **when** I sign back in, **then** both changes remain. A colleague
   or my account in another environment sees neither change in their personal count.
3. **Given** another tab saved first, **when** I save an older copy, **then** the save is refused,
   the latest draft loads and I see “Your draft changed in another tab. It was reloaded.”

---

### User Story 2 - Understand and undo changes (Priority: P1)

As an editor, I want to see what differs from my base and undo only what I choose.

**Why this priority**: Counts must reflect outstanding changes, not how often I saved.

**Independent Test**: Edit a timeout twice, restore its base value, then try both discard actions.

**Acceptance Scenarios**:

1. **Given** one changed timeout, **when** I save 60 seconds instead of 45, **then** the same
   record shows “30 s → 60 s” and “~1”. Saving 30 removes it and its marker.
2. **Given** two changes, **when** I confirm discarding one, **then** only that target returns
   to its base and the pill reads “Draft R14 · 1 change”. Canceling discard changes nothing.
3. **Given** four changes, **when** I confirm discarding the draft, **then** the entire draft
   disappears, including its pill, button and badge. Neither live nor another draft changes.

---

### User Story 3 - Reconcile concurrent edits (Priority: P1)

As an editor, I want to know about overlapping work and decide which conflicting values to keep.

**Why this priority**: Another publication must not force me to discard my edits.

**Independent Test**: Have two editors change the same agent, then publish one draft.

**Acceptance Scenarios**:

1. **Given** two drafts touching the same agent or setting, **when** either is read, **then**
   both owners see the other author and affected targets, without a publication block.
2. **Given** live advances to R14 with only unrelated edits, **when** I choose **Update draft**,
   **then** the base becomes R14, live edits are included and only my differences remain counted.
3. **Given** two conflicting fields, **when** I choose **Keep mine** for one and **Take R14**
   for the other, **then** only now can I apply. The retained edit remains against R14; the
   accepted live value no longer counts. Canceling leaves the old draft intact.

---

### User Story 4 - Review and publish together (Priority: P1)

As an editor, I want to publish exactly the saved changes I reviewed, from either page.

**Why this priority**: Editors need a safe publication path before Releases ships.

**Independent Test**: Review a draft containing graph and voice edits, cancel, then confirm.

**Acceptance Scenarios**:

1. **Given** live R13, **when** I review, **then** I see “Publishing creates revision R14.”,
   the change count, unreachable and invalid communities, and any overlap warnings.
2. **Given** changed voice instructions or platform rules, **when** I cancel the extra
   confirmation, **then** nothing is published and the saved draft remains.
3. **Given** a valid current draft and all confirmations, **when** I publish, **then** one
   revision contains both sets of edits. My draft clears; colleagues on R13 now see an
   update warning and a provisional R15, not a reserved R14.

---

### User Story 5 - Trace edits without exposing content (Priority: P1)

As an authorized auditor, I want to attribute saved actions even when a change is later undone.

**Why this priority**: Unpublished configurations contain sensitive instructions.

**Independent Test**: Compare the audit for repeated edits and a discard with the remaining changes.

**Acceptance Scenarios**:

1. **Given** I edit a field twice and discard it, **when** the draft audit is read, **then**
   each saved action remains attributable even though the field no longer counts as changed.
2. **Given** a different editor, **when** they inspect my draft, **then** they can read but
   cannot edit, discard, update or publish it. A tester without edit rights cannot read it.

### Edge Cases

- Concurrent first saves cannot create two personal drafts. A stale tab cannot recreate a
  discarded or published draft, or erase a newer edit by discarding an old copy.
- If live or the draft changes while choices or confirmation are open, reject the outdated
  action and show the new state. Never silently accept choices against different values.
- A deletion against an edit of the deleted item is a conflict, not an automatic deletion.
  Never silently discard dependent edits or publish broken references.
- A failed save must not claim success. If live already committed but audit recording is
  pending, report the committed revision rather than invite a second publication.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The first accepted edit on Community and Agent or Settings MUST create one
  durable draft per editor and environment based on the then-live revision. Both pages MUST
  use that draft instead of separate publish and destructive reload paths. Calls never use drafts.
- **FR-002**: Saved edits MUST survive sign-out, session expiry, restart and a device change.
  Session warnings and login MUST distinguish saved edits (“Your session ended. Your draft
  is saved.”) from unsaved input without revealing draft details before sign-in.
  [NEEDS CLARIFICATION: How long are drafts retained, including after loss of editor rights?]
- **FR-003**: Every draft operation MUST enforce current identity, environment, role,
  ownership rules and protection against forged requests. Only the owning editor may write.
  Other editors may inspect a draft and its audit; the environment's draft listing MUST
  contain metadata only. Deny unauthorized signed-in callers with 403, including tester-only
  users. [NEEDS CLARIFICATION: When does an approver without editor rights gain read access?]
- **FR-004**: Every mutation MUST reject stale draft versions. Refused stale saves MUST reload
  the current state with the notice in Story 1. Never overwrite another tab's accepted work.
- **FR-005**: Comparing any two configurations MUST identify additions, removals and changed
  fields consistently. A draft MUST show one record per changed target relative to its base,
  refresh it on re-edit and remove it on restoration. Never count a colleague's live edits.
- **FR-006**: Each record MUST identify kind, target, title, deterministic summary, difference
  statistic, last edit time and author. Examples: “Billing Desk · voice addition” with “Added”
  and “+2”, “Order Status → Tech Desk”, a replaced line “+1 −1”, or “Voice · idle timeout”
  with “30 s → 45 s” and “~1”. Kinds include Agent, Handover and Channel.
  [NEEDS CLARIFICATION: How should communities, tools and global voice instructions be classified?]
- **FR-007**: The signed-in editor's markers MUST identify changed agents, communities,
  handovers and settings with old and new values. Reading a colleague's draft MUST NOT
  replace personal markers or counts.
- **FR-008**: Refresh on page load and changes, not rapid polling. Only editors with personal
  changes MUST see the dashed **Draft R14 · 4 changes** pill, rocket **Review and publish**
  button and Releases **R14** badge. Use “1 change” for one. The number is always live plus
  one, shared provisionally across drafts, never allocated by saving.
- **FR-009**: Name the sidebar entry “Releases, draft R14, 4 changes” and hide the badge on
  the icon rail at widths ≤1180 px. Below 768 px shorten the pill to “Draft R14” and show
  the button icon only, retaining accessible names, count and update status.
- **FR-010**: Follow the [issue's visual examples](https://github.com/PerfectThymeTech/allegro/issues/129)
  in both themes. Place pill and button after search and before the separator and theme
  control in reading and Tab order. Support click, Enter and Space, visible focus and text
  alternatives to color. The pill opens Releases when available (#138), otherwise the
  interim dialog. The button opens that dialog until #166.
- **FR-011**: Confirm single-target restoration to base separately from whole-draft deletion.
  For the latter ask “Discard your draft? All 4 changes are removed. The live revision stays
  as it is.” with the actual count. Never change live or another draft on discard.
- **FR-012**: On reading either draft, warn of other owners' unpublished changes to the
  same agent or setting in this environment. Name each author and shared targets without
  showing their values in the warning. Clear obsolete warnings and never block on them.
- **FR-013**: If live differs from the base, show a warning dot and “Live revision changed.
  Update your draft.” Block publishing until **Update draft** succeeds, including if live
  changes between review and commit.
- **FR-014**: Updating MUST combine non-overlapping edits automatically. For each conflicting
  agent field, setting or other target, show both values and **Keep mine** / **Take R14**
  with the actual live number. Enable **Apply** only after every choice. Apply together,
  advance the base and recompute records and markers; never change live during update.
- **FR-015**: The interim dialog MUST show the summary in Story 4 and disable **Publish now**
  while stale. Preserve existing validation: invalid communities block, unreachable ones warn.
  No release note or approval is required in this interim flow.
- **FR-016**: For changed voice instructions or platform rules require “Publish changed
  platform rules?” and “This can break voice or text behavior. Publish anyway?” with **Cancel**
  and **Publish anyway**. Publication MUST require explicit confirmation for the reviewed changes.
- **FR-017**: Publish the complete reviewed configuration only if its base is still live.
  Assign the next revision exactly once at commit, remove only the published draft and
  show “Published revision 14” with the actual number and “audit pending” when applicable.
  A failed publication before commit MUST retain edits. Running conversations keep their revision.
- **FR-018**: Record one metadata-only audit entry per saved change, discard, update or
  publication, including author, time, action, draft, target and field as applicable. Provide
  draft-scoped history with “You” for the actor and their name for other authorized readers.
  Derive any descriptive values only from authorized configuration data, never from stored
  audit content. A retry MUST NOT duplicate an entry.
- **FR-019**: Keep drafts separate from live data and accessible only through management.
  Operational logs MUST use fixed events with outcome and correlation identifier, never
  prompts, setting text, change summaries, values or differences.
- **FR-020**: Document the draft → update → publish flow, permissions, retention, operational
  recovery and rollback in the configuration guide, management frontend, architecture,
  configuration runbook and security guidance. Include a flow diagram.

### Key Entities *(include if feature involves data)*

- **Draft**: One owner's working graph and settings in an environment, with a base revision,
  version and creation and last-edit times. Its provisional label is not its identity.
- **Revision**: A committed configuration. The live revision may advance independently of a draft.
- **Change record**: The current difference for a target, not the history of edits to it.
- **Overlap**: Concurrent unpublished work by different owners. A **conflict** instead compares
  the owner's edit with the change in live since the base.
- **Audit entry**: Attribution of one saved action, independent of the current change count.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Across two editors, two environments and two devices, every accepted change
  survives reauthentication with the correct owner, base, count and markers; no crossovers.
- **SC-002**: In the concurrent-edit scenarios, no stale action overwrites work, no unresolved
  conflict publishes, and each successful publication advances live by exactly one revision.
- **SC-003**: Every saved action is attributable; no unauthorized read or write succeeds and
  no sensitive test value appears in operational logs or audit records.
- **SC-004**: Draft and count reads each finish in under 300 ms at the 95th percentile under
  representative management usage, without rapid polling.
- **SC-005**: All review, discard and conflict journeys are keyboard-completable in both
  themes at desktop, rail and mobile widths. Meet WCAG 2.2 AA, including at least 4.5:1 text
  contrast and 3:1 for meaningful graphics.

## Assumptions

- The maintainer settled ownership, mandatory updates and advisory overlaps in #129.
  Label, empty state, audit frequency and proposed copy follow its acceptance examples
  pending clarification. Revision numbers, names and counts are illustrative.
- This increment of #176 depends on the shell (#127) and shared controls and layouts
  (#123, #124). Keep the new behavior inactive by default until separately authorized;
  absent or invalid activation settings and rollback preserve existing workflows without
  new access, provisioning, writes or costs.
- **Enhanced track**: persisting sensitive prompts and allowing cross-editor reads changes
  the privacy boundary. Planning must cover threats, failure, cost, retention and recovery,
  with independent domain review before intent approval. No review deferral is assumed.
- Excludes Releases history and rollback (#138), review, difference and audit lists (#154),
  final approval and publication workflow (#166), marker rendering (#136, #137, #150),
  Overview cards (#135, #173), draft testing (#142), search (#134) and notifications (#146).
