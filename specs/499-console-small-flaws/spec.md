# Feature Specification: Correct seven small flaws in Console v2

**Issue**: [#499](https://github.com/PerfectThymeTech/allegro/issues/499)

**Observed behavior**: The first test of all pages in `int` found seven small
flaws: a missing date, titles that don't line up, a notification list that is up
to a minute old, a text field that looks ready after the session ended, a wrong
period of 30 days, a community that nobody can see, and a logo off center.

**Expected behavior**: The console shows the date, lines up its titles, reads the
notifications when the bell is opened, turns the field off after a session, says
only what is true for every setting, offers only real communities and centers its
logo.

```sdd-scope
{
  "repair": true,
  "expected": "Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.",
  "source": {
    "kind": "spec",
    "revision": "commit:1c8f62e6cb38883c5bca554073e5ebef839e538c",
    "reference": "specs/138-releases-history/spec.md#FR-003",
    "authority": "Approved and merged spec of issue 138: selecting a revision shows its details. Issue 499 decides how this and the six other flaws are corrected."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see all seven corrections."},
    "intentChanged": {"value": "no", "fact": "The pages keep their purpose. Issue 499 asks for small changes in look and texts, without new state, settings or routes."},
    "interaction": {"value": "yes", "fact": "Opening the bell reads the list at once, and the message field is off after a session has ended."},
    "interface": {"value": "no", "fact": "No request, answer, setting or route changes; the bell uses its existing read."},
    "data": {"value": "no", "fact": "No stored field, format or retention period changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and ownership checks stay the same."},
    "security": {"value": "no", "fact": "No trust boundary changes; every read is authorized as before."},
    "privacy": {"value": "no", "fact": "Test conversations are stored, shown and deleted as before. Only the sentence about them changes, and it still names the owner and the deletion."},
    "breaking": {"value": "no", "fact": "Nothing outside the console depends on these texts or this layout."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-console-v2-flaws` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Bug]: Console v2 · Seven small flaws from the first test in int"

**Restores**: FR-003 of [`specs/138-releases-history`](../138-releases-history/spec.md)
(details of a revision) and FR-007 of
[`specs/132-test-lab-conversation`](../132-test-lab-conversation/spec.md) (an ended
session can only be read). The other corrections follow the issue.

Visual decision: No new element. The issue names the look of each correction: the date as in the inspector of Agent Studio, one start for all titles, a field that is off, and a centered logo.
Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - See what is true now (Priority: P1)

As an editor or tester, I want dates, lists, fields and texts that match what
really happened.

**Independent Test**: Select a revision, publish a change and open the bell within a
minute, then end a text session in Test Lab.

**Acceptance Scenarios**:

1. **Given** any revision is selected, **When** its details appear, **Then** they say
   the day, the time and the time zone, for example "Published 7 Dec, 02:07 CET".
2. **Given** the list was read less than a minute ago and a change was published since,
   **When** the person opens the bell, **Then** the new notification appears.
3. **Given** the bell stays closed, **When** the timer runs or a new page opens within a
   minute of the last read, **Then** the list isn't read.
4. **Given** a text session has ended, **When** the person looks at the message field,
   **Then** it is off and says "This session ended. Start a new session."
5. **Given** an ended session, **When** a new text session starts, **Then** the field
   is ready again, with its usual text.
6. **Given** any retention setting, **When** a person reads about test conversations on
   Conversations or in Test Lab, **Then** the text names the owner and the automatic
   deletion, and no period.

### User Story 2 - Pages that look finished (Priority: P2)

As an editor, I want pages that line up and offer only what exists.

**Independent Test**: Look at the list of revisions with one-digit and two-digit
numbers, the field **Community** of a specialist and the sign-in page.

**Acceptance Scenarios**:

1. **Given** revisions with one, two or three digits, **When** the list is shown,
   **Then** all titles start at the same place.
2. **Given** a specialist, **When** the field **Community** is opened, **Then** it
   lists the communities of the configuration and not "Lifecycle".
3. **Given** an agent that belongs to Lifecycle, **When** it is shown, **Then** the
   field says "Lifecycle" and stays off, as today.
4. **Given** the sign-in page, **When** it is shown in either theme, **Then** the
   logo is centered like the text and the button.

### Edge Cases

- A session ended because of a time limit or a failure: if a new session is needed
  before anything can be written, the field is off and says so. If the person can
  write at once, for example after the microphone was refused, it stays ready.
- The session ended, but its cleanup isn't confirmed: the page already asks for a
  reload, so the field can't be written in and doesn't suggest a new session.
- The session ends while the person is in the field: the focus moves to
  **New session**, so that it isn't lost.
- Reading fails when the bell is opened: the panel keeps the rows it has and offers
  **Retry**, as today.

## Requirements

### Functional Requirements

- **FR-001**: The details of a revision MUST show the day, time and time zone of its
  publication, in the form that the inspector of Agent Studio uses.
- **FR-002**: The titles in the list of revisions MUST start at the same place for
  numbers with one to three digits.
- **FR-003**: Opening the bell MUST read the list at once. The timer and new pages MUST
  still read at most once a minute, and closing the bell MUST NOT read.
- **FR-004**: After a session has ended and until a new one starts, the message field
  in Test Lab MUST be off and say "This session ended. Start a new session." The
  keyboard focus MUST NOT be lost.
- **FR-005**: Texts about the storage of test conversations MUST say that only their
  owner can see them and that they are deleted automatically. They MUST NOT name a
  period.
- **FR-006**: "Lifecycle" MUST be offered as a community only for an agent that
  belongs there already.
- **FR-007**: The logo on the sign-in page MUST be centered in its card.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test each for the date, the bell and the message field fails without
  the correction and passes with it.
- **SC-002**: A publish is in the list when the bell is opened, also within a minute of
  the last read.
- **SC-003**: The titles of R9 and R10 start at the same pixel, and the middle of the
  logo is at most 2 px from the middle of its card.

## Assumptions

- The issue counts two sentences in Test Lab that name 30 days. The confirmation of a
  replay names them as well and is wrong for the same reason, so it changes too.
- The texts about voice recordings keep their 30 days: recordings have a fixed
  deadline of their own.
- Opening the bell is an action of the person. FR-011 of
  [`specs/146-in-app-notifications`](../146-in-app-notifications/spec.md) limits only
  what an open tab reads by itself.
- Out of scope: new state, settings, routes or periods, and passing the period to
  the console.
