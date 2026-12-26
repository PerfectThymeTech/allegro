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

Visual decision: The revision list stays on the left with drafts above live. One card on the right shows, in reading order, steps, changes, the selected change's lines and history; cards stack in that order ([P154-C1 Q1 A](https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8085369829)).
Diagram decision: required

## Clarifications

### Session 2026-12-26

[Answers P154-C1](https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8085369829), posted by the Copilot app from @marvinbuss's account
under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q1: How is the review arranged? → A: list on the left with drafts on top, one
  card on the right. The image's third column belongs to #166.
- Q2: Is a diagram needed? → A: yes, one flow for loading and publishing, added
  to the existing draft flow in the configuration guide.
- Q3: May every editor read other editors' drafts? → A: yes, read-only. The
  author's sign-in name is stored with the draft and deleted with it, and
  **Save draft** says that other editors can read it. **Copilot decided this
  under the standing instruction; @marvinbuss has not confirmed it himself.** It
  replaces his [owner-only choice of 20 December](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436)
  for #129. See [Replaced rules](#replaced-rules).
- Q4: What does the history show? → A: recorded actions with their time, for
  everyone who can read the draft. No item names.
- Q5: Where does it work after merge? → A: only in the disposable test host.
  #298 activates drafts and this review together, after its privacy and
  security review.
- Q6: What do the changes show after live moved on? → A: only the items this
  draft changed, each compared with live now, plus the notice.
- Q7: What if an earlier revision fails today's validation? → A: refuse to load
  it, say why and keep the current draft.
- Q8: When do an open draft's notices refresh? → When the draft is selected,
  after each action and with **Refresh**; no polling, as in 129 FR-006 (agent
  decision Q8).
- Q9: How are history entries beyond 20 reached? → With **Show more** (agent
  decision Q9).
- Q10: What if an editor page has unsaved edits when a revision is loaded? →
  Refuse and ask to save or reload them first, as discarding does today (agent
  decision Q10).

### Replaced rules

This specification replaces two rules of
[specification 129](../129-per-user-drafts/spec.md), whose directory another
feature can't edit (constitution XIII):

- **129 FR-003**: "Only the owning editor may read" and "No peer access to draft
  content, differences or audit". Every editor may now read a draft and its
  recorded actions. Changing, discarding, updating and publishing stay with the
  owner.
- **129 FR-007**: "Reveal no other editor's identity". The draft list now names
  authors. The overlap warning itself still names nobody and shows no values.

Everything else in specification 129 stays in force.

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
- An editor page holds unsaved edits: refuse to load or discard, and ask to save
  or reload them first.
- An earlier revision that fails today's validation is not loaded; the page says
  why and keeps any draft.
- The earlier revision equals live: say there is nothing to load and keep any draft.
- Drafts can't be read but revisions can: the revision list still works and the
  drafts show a failure with **Retry**.
- A slow answer for an earlier selection never replaces the current one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Rows**: Show drafts above the live revision: the user's own first,
  then other users', marked read-only and with their author. Without a recorded
  name, say "Author not recorded"; never show an account ID. The name is the
  sign-in name, stored with the draft and deleted with it.
- **FR-002 Review**: Selecting a draft shows its changes with kind, title and
  size, and a line-by-line view of the selected change against live. Reuse the
  change row and line comparison of #138. Show only the items this draft
  changed, each compared with live now, even after live moved on.
- **FR-003 Access**: Check the editor role on the server for every draft call.
  Only the author can change, discard, load into or publish a draft. Reading a
  draft never allows changing it. Every editor may read every draft in the same
  environment. **Save draft** says that other editors can read it.
- **FR-004 Discard**: The author can discard one change or the whole draft,
  after confirmation, with #129's discard rules.
- **FR-005 Steps**: Show Changes, Validation, Quality, Approval and Publish.
  Steps that don't exist yet (Validation, Quality and Approval) say so and never
  look passed. Publish points the author to today's action.
- **FR-006 Load**: Offer **Load into my draft** on earlier revisions, not on
  live. It puts the whole content of that revision into the user's draft, based
  on the current live revision. Ask before replacing a draft; never merge. A
  replacement doesn't extend the draft's retention limit. Refuse a revision that
  fails today's validation, say why and keep the current draft. Never change live.
- **FR-007 Publish checks**: A loaded revision passes the same validation and
  confirmations as any other draft before it can be published. Problems that only
  block publishing don't stop loading; they show at publish.
- **FR-008 Notices**: Say when live moved on, when a colleague's draft changes
  the same item, and when the open draft was published or discarded. Never name
  the colleague in the overlap notice. Refresh when a draft is selected, after
  each action and with **Refresh**.
- **FR-009 History**: Show the draft's recorded actions with their time, newest 20
  entries first with **Show more** for older ones, to everyone who can read the draft. Name no items. Add no
  audit store.
- **FR-010 Privacy**: Never log or audit draft or revision content. Loading a
  revision is recorded like other draft actions, without content.
- **FR-011 States and reading**: Loading, empty and failure states are clear,
  with **Retry**. Everything works by keyboard and screen reader. Meet WCAG 2.2
  AA in both themes. Below 1180 px the cards stack.
- **FR-012 Reach**: Work only in the disposable test host. Every deployed
  environment keeps today's Releases page and serves no draft operation until
  #298 activates drafts and this review together.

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
  draft model (#129); validation results, release note and publish (#166);
  approval by a second person (#355); quality runs (#169).
- "Approver" means an editor who is not the author until #355 adds approval.
- The issue's defaults apply: replace after confirmation instead of merging,
  newest 20 history entries first, and no new audit store.
- The images guide layout and character, not sizes, wording or sample data.
  Their third column belongs to #166.
