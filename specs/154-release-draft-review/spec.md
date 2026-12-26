# Feature Specification: Console v2 · Releases draft review and rollback

**Feature Branch**: `copilot/feature-console-v2-draft-review-rollback`

**Issue**: #154 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: Before publishing, an editor sees only a dialog with one or two
lines per change. Nobody else can read a draft, and going back to an earlier
revision means typing its values in again.

**Expected**: On the Releases page, editors review a draft change by change
against live, and load an earlier revision into their own draft to publish it.

```sdd-scope
{
  "repair": false,
  "expected": "Editors review drafts change by change on the Releases page, read colleagues' drafts, discard their own changes, and load an earlier revision into their own draft without changing the live revision.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #154 adds rows, a review card and an action that editors use."},
    "intentChanged": {"value": "yes", "fact": "Specification 129 keeps drafts private to their owner; the issue asks for colleagues' drafts to be readable."},
    "interaction": {"value": "yes", "fact": "New draft rows, step list, draft comparison, history, discard and load actions."},
    "interface": {"value": "yes", "fact": "New management operations to list and read drafts and to load a revision."},
    "data": {"value": "yes", "fact": "A draft has no author name today, and loading a revision is a new recorded action."},
    "access": {"value": "yes", "fact": "Editors would read other editors' drafts, which specification 129 FR-003 denies."},
    "security": {"value": "yes", "fact": "The server's ownership check would differ for reading and for changing a draft."},
    "privacy": {"value": "yes", "fact": "Unpublished prompts and author names become visible to other editors."},
    "breaking": {"value": "no", "fact": "Existing draft, revision and publish operations keep their behavior."},
    "destructive": {"value": "yes", "fact": "Discarding or replacing a draft permanently removes unpublished work, after confirmation."},
    "irreversible": {"value": "no", "fact": "The live revision never changes here, and the feature can be removed without converting published data."}
  }
}
```

Acceptance scenarios: review my draft; read a colleague's draft; discard one change or all; load an earlier revision with and without an existing draft; live moved on, overlapping, published, discarded, denied, empty and failed cases.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review my draft before publishing (Priority: P1)

An editor opens their draft on Releases, reads every change against live and
discards what they don't want.

**Independent Test**: Save a prompt edit and a changed setting, then open the draft.

1. **Given** a draft with two changes, **When** its author opens Releases,
   **Then** the draft is above the live revision, and selecting it lists both
   changes with kind, title and size.
2. **Given** the open draft, **When** the author selects a change, **Then** its
   lines appear, marked as added or removed against live.
3. **Given** the open draft, **When** the author discards one change and
   confirms, **Then** only that change disappears and live stays the same.
   Cancelling changes nothing.
4. **Given** the open draft, **When** the author discards the whole draft and
   confirms, **Then** its row disappears and the live revision is selected.

### User Story 2 - Go back to an earlier revision (Priority: P1)

After a bad publish, an editor loads the previous revision into their draft and
publishes it with today's action.

**Independent Test**: Publish two revisions, load the first and publish it.

1. **Given** no draft, **When** the editor chooses **Load into my draft** on an
   earlier revision, **Then** their draft holds that revision's content, opens
   for review, and live is unchanged.
2. **Given** a draft, **When** the editor loads a revision, **Then** the page
   asks before replacing the draft. Cancelling keeps it as it was.
3. **Given** a loaded revision, **When** the editor publishes the draft, **Then**
   today's validation and confirmations apply and a new revision is created.

### User Story 3 - Read a colleague's draft (Priority: P2)

An approver reads a colleague's draft without being able to change it.

**Independent Test**: Save a draft as one editor and open it as another.

1. **Given** a colleague's draft, **When** another editor opens Releases,
   **Then** its row names the author, and selecting it shows the changes without
   discard, load or publish actions for that draft.
2. **Given** that draft, **When** the other editor sends a change or discard
   request directly, **Then** the server refuses it and the draft is unchanged.
3. **Given** a tester without the editor role, **When** they request any draft,
   **Then** the server refuses and returns no draft data.

### Edge Cases

- Live moves on while a draft is open: the card says so.
- A colleague's draft changes the same item: the card says so on that item.
- The open draft is published or discarded elsewhere: the card says which, and
  no longer offers actions for it.
- The draft changed since the confirmation opened: refuse, and ask to review again.
- A discard that would leave an invalid configuration is refused with the reason.
- The earlier revision equals live: say there is nothing to load and keep any draft.
- Drafts can't be read but revisions can: the revision list still works and the
  drafts show a failure with **Retry**.
- A slow answer for an earlier selection never replaces the current one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Rows**: Show drafts above the live revision: the user's own first,
  then other users', marked read-only and with their author. Without a recorded
  name, say "Author not recorded"; never show an account ID.
- **FR-002 Review**: Selecting a draft shows its changes with kind, title and
  size, and a line-by-line view of the selected change against live. Reuse the
  change row and line comparison of #138.
- **FR-003 Access**: Check the editor role on the server for every draft call.
  Only the author can change, discard, load into or publish a draft. Reading a
  draft never allows changing it.
- **FR-004 Discard**: The author can discard one change or the whole draft,
  after confirmation, with #129's discard rules.
- **FR-005 Steps**: Show Changes, Validation, Quality, Approval and Publish.
  Steps that don't exist yet (Validation, Quality and Approval) say so and never
  look passed. Publish points the author to today's action.
- **FR-006 Load**: Offer **Load into my draft** on earlier revisions, not on
  live. It puts the whole content of that revision into the user's draft, based
  on the current live revision. Ask before replacing a draft; never merge. A
  replacement doesn't extend the draft's retention limit. Never change live.
- **FR-007 Publish checks**: A loaded revision passes the same validation and
  confirmations as any other draft before it can be published.
- **FR-008 Notices**: Say when live moved on, when a colleague's draft changes
  the same item, and when the open draft was published or discarded.
- **FR-009 History**: Show what #129 already records for the draft, newest 20
  entries first. Add no audit store.
- **FR-010 Privacy**: Never log or audit draft or revision content. Loading a
  revision is recorded like other draft actions, without content.
- **FR-011 States and reading**: Loading, empty and failure states are clear,
  with **Retry**. Everything works by keyboard and screen reader. Meet WCAG 2.2
  AA in both themes. Below 1180 px the cards stack.

### Key Entities

- **Draft**: One editor's unpublished configuration, based on a live revision,
  with an author, its changes and a retention limit.
- **Change**: One difference between the draft and live: its kind, title, size
  and lines.
- **History entry**: A recorded draft action with its time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every change in a draft can be read line by line before publishing.
- **SC-002**: An editor can bring back any earlier revision that passes
  validation without typing its values, and live changes only on publish.
- **SC-003**: Every attempt by a non-author to change a draft, and by a
  non-editor to read one, is refused by the server.
- **SC-004**: No draft or revision content appears in logs or audit records.
- **SC-005**: One keyboard-only journey through review, discard and load passes
  in both themes.

## Assumptions

- Out of scope, with owners: revision list, detail and comparison (#138); the
  draft model (#129); validation results, approval, release note and publish
  (#166); quality runs (#169).
- "Approver" means an editor who is not the author until #166 adds approval.
- The issue's defaults apply: replace after confirmation instead of merging,
  newest 20 history entries first, and no new audit store.
- The images guide layout and character, not sizes, wording or sample data.
  Their third column belongs to #166.
