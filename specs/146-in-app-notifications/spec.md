# Feature Specification: Console v2 · In-app notifications

**Feature Branch**: `copilot/feature-console-v2-in-app-notifications`

**Issue**: #146 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: People only learn that something happened in the console when they
open the right page or a colleague tells them. The top bar has a free place for
notifications.

**Expected**: A bell in the top bar shows recent events, each person has their
own reading state, and later features add an event with one call. The first
event is "a revision was published".

```sdd-scope
{
  "repair": false,
  "expected": "A bell in the v2 top bar lists recent events for the signed-in person's roles, with separate reading state for each person. Publishing a revision sends the first event.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #146 adds a bell and a panel that every console user sees."},
    "intentChanged": {"value": "yes", "fact": "The console gains a new capability: it tells people about events."},
    "interaction": {"value": "yes", "fact": "New bell, panel, rows, Mark all read and Retry; Releases opens with a given revision selected."},
    "interface": {"value": "yes", "fact": "The console needs new requests to list notifications and to mark them as read, and a function that sends an event."},
    "data": {"value": "yes", "fact": "Issue #146 decides on a new container with a 30-day expiry, for events and one reading record per person."},
    "access": {"value": "yes", "fact": "Testers would learn who published which revision, and the console needs access to the new container."},
    "security": {"value": "yes", "fact": "The server must filter by role and by person, and protect the changing requests."},
    "privacy": {"value": "yes", "fact": "An event holds a colleague's name, and the reading record says what a person has read."},
    "breaking": {"value": "no", "fact": "Without the setting nothing changes, and existing requests keep their behavior."},
    "destructive": {"value": "no", "fact": "Only notifications expire; no existing data is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Removing the setting hides the bell, and the stored records expire by themselves."}
  }
}
```

Acceptance scenarios: see and open a published revision; mark one or all as read with a second person unaffected; keyboard and screen reader; lost role, double event, failed write, expiry; empty, slow, failed and switched-off cases.

Visual decision: The bell follows Help in the top bar, as in the issue's images. Its panel is the existing popover, aligned to the bell: a heading with **Mark all read**, then rows with icon tile, title, detail and time, and a dot on unread rows. On a narrow screen the panel fits the width and scrolls inside.
Diagram decision: required

## Clarifications

### Session 2026-12-27

[Answers P146-C1](https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109597664), posted from @marvinbuss's account. **Copilot decided them under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); they are not his personal decisions.**

- Q1: Where do testers land? → A: on the Overview. Editors land on Releases with
  the revision selected. Nobody gets access to another page.
- Q2: Which publishes count? → A: every publish by a signed-in person, drafts
  included, but not the script that applies the default prompts.
- Q3: May it merge switched off, with the reviews deferred? → A: yes. The
  independent security and privacy reviews move to #297 and must be finished
  before any environment turns it on. @marvinbuss owns them and names other
  people as reviewers.
- The same comment limits reading to once a minute. A page change therefore
  updates the number only when the last read is at least a minute old. This
  narrows the issue's "and when the page changes". **Retry** and marking as read
  are the person's own actions and don't wait.
- Q4: Where does someone with both roles land? → On Releases, like every editor
  (agent decision Q4).
- Q5: What happens when the revision is no longer live? → The notification stays
  as it was. Editors open that revision, now an earlier one; testers see on the
  Overview what is live now (agent decision Q5).

- Q6: Does opening a row ask about unsaved work? → No, it does what the sidebar
  links do (agent decision Q6). An earlier version of this spec said that other
  links ask first. They don't.
- Q7: What if the person has no display name, or publishes with an access token,
  where the console doesn't read the name? → The notification is sent and says
  "Published by a colleague" (agent decision Q7).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Learn that a revision was published (Priority: P1)

An editor or tester sees that a colleague published a revision and opens the
page behind it.

**Independent Test**: Publish as one editor, then open the bell as another.

1. **Given** a colleague published revision 13, **When** an editor looks at the
   top bar, **Then** the bell has a red dot and is named "Notifications, 1 new".
2. **Given** the open panel, **When** the editor reads the newest row, **Then**
   it says "R13 published", names the colleague and shows the time.
3. **Given** that row, **When** the editor opens it, **Then** Releases opens with
   revision 13 selected, the row is read for this editor and the panel closes.
   For a tester without the editor role, the Overview opens instead.
4. **Given** the notification can't be stored, **When** an editor publishes,
   **Then** the publish succeeds as before.

### User Story 2 - Keep my own list tidy (Priority: P2)

Any user marks notifications as read without changing a colleague's list.

**Independent Test**: Mark all as read as one person and compare with a second.

1. **Given** two people with the same three unread notifications, **When** one
   chooses **Mark all read**, **Then** their dot disappears and the other person
   still has three new ones.
2. **Given** a person who no longer has a role, **When** they open the bell,
   **Then** nothing that was sent only to that role is listed or counted.

### User Story 3 - Use it with keyboard and screen reader (Priority: P2)

A person without a mouse hears how many notifications are new and opens one.

**Independent Test**: Open the bell, reach a row, open it, and close the panel,
with the keyboard only.

1. **Given** three unread notifications, **When** the bell gets the focus,
   **Then** its name says "Notifications, 3 new".
2. **Given** the open panel, **When** the person moves through it, **Then** each
   unread row includes the text "Unread", and Escape returns to the bell.

### Edge Cases

- The same event is sent twice, also at the same time: one notification.
- A person marks rows in two tabs at once: neither change is lost.
- The linked revision isn't on the first page of Releases, or can't be read:
  it is still selected, or the page says that it isn't available.
- The revision is no longer live: its notification still opens it for editors.
- The page has unsaved work: opening a row does what the sidebar links do. The
  bell adds no question of its own.
- The sign-in has ended: the bell stops asking, and the usual sign-in message
  appears.
- Marking as read fails: the panel says so and the row stays unread.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 top bar MUST show a bell after Help for everyone with access
  to the console. With unread notifications it MUST show a red dot and say how
  many are new in its name. Without unread ones there MUST be no dot.
- **FR-002**: The panel MUST list notifications from newest to oldest, each with
  title, one line of detail, time and, while unread, the text "Unread" for
  screen readers.
- **FR-003**: Opening a row MUST open its page, mark it as read for this person
  only and close the panel.
- **FR-004**: **Mark all read** MUST mark all of this person's notifications as
  read and nobody else's.
- **FR-005**: After a successful publish by a signed-in person, also of a
  personal draft, every editor and tester MUST get "R<number> published" with
  the name of the person who published, or "a colleague" if the console doesn't
  know the name. The script that applies the default
  prompts MUST NOT send it.
- **FR-006**: Opening that notification MUST open Releases with this revision
  selected for editors, and the Overview for testers who aren't editors. It MUST
  NOT give anyone access to another page.
- **FR-007**: One event MUST give at most one notification, however often it is
  sent. A notification that can't be stored MUST NOT fail, undo or noticeably
  delay the action that caused it. The failure MUST be logged without content.
- **FR-008**: The server MUST decide from the signed-in person's current roles
  what they can list, count and mark. Requests that change something MUST have
  the same protection as the console's other changes.
- **FR-009**: A notification MUST be gone 30 days after its event. A person MUST
  see, and have counted, at most the newest 100.
- **FR-010**: The panel MUST say when there is nothing to show, when it is
  loading and when loading failed, and offer **Retry** after a failure.
- **FR-011**: The number MUST be updated about every minute, but not while the
  browser tab is hidden. When the page changes or the tab is shown again, it
  MUST be updated if the last read is at least a minute old. An open tab MUST NOT
  read more often by itself. The update MUST NOT be announced and MUST NOT
  prolong the sign-in.
- **FR-012**: A notification MUST hold only its type, labels, counts, the
  colleague's name and the target page, never prompts, conversations or data
  about callers. Names MUST NOT appear in logs.
- **FR-013**: Another feature MUST be able to send an event to a role with one
  call. The texts are fixed templates, not part of the stored event.
- **FR-014**: Without the setting for the storage, and in the older console,
  there MUST be no bell, no notification requests and no stored event. No
  environment sets it, and nothing is created for it, until the independent
  security and privacy reviews in #297 are finished.
- **FR-015**: The bell and the panel MUST work with the keyboard, in both themes
  and on a screen 320 px wide.

### Key Entities

- **Event**: what happened, stored once for all its roles: type, labels, person's
  name and time. The type decides the target page. Expires after 30 days.
- **Reading record**: one small record per person that says which events they
  have read. Only that person can read or change it.

## Success Criteria *(mandatory)*

- **SC-001**: A colleague who has the console open sees a new publish within
  about one minute, without reloading.
- **SC-002**: In a test with two people, no action of one changes what the other
  sees as unread.
- **SC-003**: With the notification storage failing, 100% of otherwise valid
  publishes succeed.
- **SC-004**: A person opens a notification with the keyboard only, in both
  themes and at 320 px.

## Assumptions

- The person who published gets the notification too, because the issue says
  "every editor and tester".
- Roles count at the time of reading. Someone who gets a role later sees what was
  sent to it in the last 30 days.
- A person with both roles sees one notification for a publish.
- Someone without any console role sees no bell.

## Out of Scope

Teams and e-mail, notification settings, "review requested" (#355), "run
finished" (#167, #169), "model not used for days" (#173), and switching the
bell on in an environment.

## Dependencies

- #134 (top bar with Help), already merged.
- #138 (Releases history), already merged. FR-006 extends it with a link to one
  revision.
