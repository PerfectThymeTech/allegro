# Feature Specification: A revision published from a draft names its publisher

**Feature Branch**: `copilot/fix-author-not-recorded-issue`

**Issue**: #652

**Created**: 2026-12-30

**Status**: Draft

**Input**: [A revision that was published from a draft has no author](https://github.com/PerfectThymeTech/allegro/issues/652)

**Observed**: In `int`, revision R16 was published from a draft. Releases says
"Author not recorded", also after a reload. R14 and R15, which the same account
published without a draft, name it.

**Expected**: A revision published from a draft names the person who published
it, like one published without a draft.

```sdd-scope
{
  "repair": true,
  "expected": "A revision published from a draft shows the name of the person who published it on Releases, in the history of each changed agent and in Last published.",
  "source": {
    "kind": "spec",
    "revision": "commit:8ae2032a67010135f9b99db6e7fbd8a942edf879",
    "reference": "specs/138-releases-history/spec.md#FR-002",
    "authority": "Approved spec of the revision list: each revision shows its number, title, date and author."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see a name where they read Author not recorded today."},
    "intentChanged": {"value": "yes", "fact": "Q20 of specs/481-live-console-drafts decided that the publisher's name is not kept for these revisions. Issue 652 asks for the opposite."},
    "interaction": {"value": "no", "fact": "The same pages show the same fields. Only the value of the name changes."},
    "interface": {"value": "no", "fact": "No request, answer or field is added. The existing name field is filled instead of empty."},
    "data": {"value": "yes", "fact": "New revisions from drafts store the publisher's name in the existing fields of the revision and of its changed agents."},
    "access": {"value": "no", "fact": "Only editors read these fields, as today."},
    "security": {"value": "no", "fact": "The name comes from the signed-in session on the server, never from the request, and decides no access."},
    "privacy": {"value": "yes", "fact": "The sign-in name of the publisher stays with the revision without an end date. Today it is deleted with the draft."},
    "breaking": {"value": "no", "fact": "Existing revisions and readers stay valid, with and without a name."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "yes", "fact": "Published revisions are never changed, so a stored name can't be removed from them later."}
  }
}
```

**Restores**: [FR-002 of `specs/138-releases-history`](../138-releases-history/spec.md)
(each revision with its author) and
[FR-006 and FR-007 of `specs/150-studio-inspector-tabs`](../150-studio-inspector-tabs/spec.md)
(who published an agent).

Acceptance scenarios: new cases for publishing from a draft, a draft approved by somebody else, a loaded earlier revision and a sign-in without a name, listed below.

Visual decision: no new visuals. The existing places show the name instead of "Author not recorded".

Diagram decision: not required

## Clarifications

### Session 2026-12-30

- Q1: Should a revision published from a draft keep the publisher's name for good? → A: [Yes](https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238151269), as a publish without a draft does. This replaces Q20 of #481. The security document says that both ways are the same, that only editors can read the name and that it can't be removed later. The change stays small.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See who published a draft (Priority: P1)

An editor wants to know who published a revision, also if it came from a draft.

**Why this priority**: It is the reported fault. Every new revision in `int` comes from a draft.

**Independent Test**: Publish a draft that changes one agent and look at the three places.

**Acceptance Scenarios**:

1. **Given** a draft that changes an agent, **When** its editor publishes it,
   **Then** Releases, the history of this agent and "Last published" in Agent
   Studio show the name of this editor.
2. **Given** a draft that somebody else approved, **When** its editor publishes
   it, **Then** these places show the editor's name, not the approver's.
3. **Given** an agent that the draft doesn't change, **When** the draft is
   published, **Then** this agent keeps the name and revision it had.

### User Story 2 - Earlier names stay (Priority: P2)

An editor returns to earlier content without changing who published what before.

**Why this priority**: The history must stay true.

**Independent Test**: Load an earlier revision by another person, publish it and compare the list before and after.

**Acceptance Scenarios**:

1. **Given** revisions by other people, **When** an editor restores items of a
   draft or loads an earlier revision into it, **Then** every existing revision
   keeps its name.
2. **Given** an earlier revision loaded into a draft, **When** an editor
   publishes this draft, **Then** only the new revision and the agents it
   changes show this editor's name.

### Edge Cases

- The sign-in has no name: the revision says "Author not recorded", never an account ID.
- A name longer than 256 characters is cut, as without a draft.
- The answer of the store is lost although the revision was stored: the retry
  finds the same revision with the same name.
- Revisions that were published from a draft before this change, such as R16,
  keep "Author not recorded".

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A revision published from a draft MUST record the name of the
  signed-in person who publishes it, for the revision and for each agent it
  changes. It
  stays with the revision for good, as after a publish without a draft.
- **FR-002**: The name MUST come from the publisher's own sign-in, never from
  the request, the approver or the draft's content.
- **FR-003**: Publishing, restoring and loading MUST NOT change the name in any
  existing revision, or for an agent that the new revision doesn't change.
- **FR-004**: Without a name in the sign-in, Releases, the history of an agent
  and "Last published" MUST say that the author isn't recorded, as they do
  today, and MUST NOT show an account ID.
- **FR-005**: The name MUST NOT enter audit records, receipts, logs or the
  configuration that the call service receives.
- **FR-006**: The security document MUST say that publishing with and without a
  draft keeps the name in the same way, that only editors can read it in a
  revision, and that it can't be removed later. The other guides that say that
  the name is deleted with the draft MUST say that the revision keeps the
  publisher's name.

### Key Entities

- **Published revision**: unchangeable. Has the ID and the name of its
  publisher, and for each agent who last changed it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After publishing a draft, all three places show the publisher's name, in 100% of the tested cases with a name in the sign-in.
- **SC-002**: No existing revision differs after publishing, restoring or loading.
- **SC-003**: The name is found in no audit record, receipt, log entry or runtime configuration of the tests.

## Assumptions

- "Keep the names of the earlier revisions" in the issue means that existing
  revisions stay as they are. The new revision has its publisher's name, as the
  first criterion of the issue asks for every draft.
- "Only editors can read the name" is about the revision. The notification about
  a published revision shows the name to editors and testers for up to 30 days.
  It does so today, with and without a draft, and this feature doesn't change it.
- Publishing from a draft always needs a signed-in session, so no access token is involved.
- The privacy effect needs an independent review of the design before the
  implementation is approved (constitution, principle X).

## Out of Scope

- Adding a name to R16 or any other published revision.
- Changing how a publish without a draft records the name.
- Who can see names, and how long drafts are kept.
