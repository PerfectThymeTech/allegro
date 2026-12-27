# Feature Specification: Console v2 · Releases check, release note and publish

**Feature Branch**: `copilot/feature-console-v2-releases-check-publish`

**Issue**: #166 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: An editor publishes a draft from a small dialog. It shows internal
names such as `agents[3].prompt: enabled_prompt`, never says which checks passed,
and keeps no reason for the release.

**Expected**: On the Releases page, a card says in plain words what is fine, what
to look at and what to fix, takes a release note and publishes the draft. It
replaces the dialog.

```sdd-scope
{
  "repair": false,
  "expected": "Editors check, describe and publish their own draft from a card on the Releases page, and colleagues read the release note in the revision history.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #166 adds a card that editors use and removes the dialog."},
    "intentChanged": {"value": "yes", "fact": "Publishing moves from the dialog to the Releases page, and a release can carry a note."},
    "interaction": {"value": "yes", "fact": "New checks, note field, update choices, confirmation and publish result on the page."},
    "interface": {"value": "yes", "fact": "The publish action accepts an optional note, and revision answers and the configuration schema gain it."},
    "data": {"value": "yes", "fact": "The publication record gains an optional release note."},
    "access": {"value": "no", "fact": "The existing roles stay: only the author publishes a draft, and only editors read the publication record."},
    "security": {"value": "yes", "fact": "The server must refuse a note that contains a secret and must check the draft again when publishing."},
    "privacy": {"value": "yes", "fact": "The note is free text that must stay out of logs, audit records and the configuration that the runtime reads."},
    "breaking": {"value": "yes", "fact": "The configuration model refuses unknown fields, so an older console can't read a revision that has a note."},
    "destructive": {"value": "no", "fact": "Publishing adds a revision and deletes none; updating a draft keeps today's explicit choices."},
    "irreversible": {"value": "yes", "fact": "Published revisions don't change, so a note can't be edited or removed after publishing."}
  }
}
```

Acceptance scenarios: publish with and without a note; blocked, warned and passed drafts; live moved on; note refused; sensitive change confirmed; draft or live changed in between; unknown result; non-editor refused; revision list not readable after a discard.

Visual decision: While the user's own draft is selected, Releases has three columns: revision list, review, and this card on the right. The card reads from top to bottom: result, problems, warnings, passed checks, update or confirmation, release note, publish button with its first reason. On narrow windows the card moves below the review ([P166-C1 Q1 A](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637)).
Diagram decision: required

## Clarifications

### Session 2026-12-26

[Answers P166-C1](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637), decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). They were posted from @marvinbuss's account and are not
his personal decisions.

- Q1: Where is the card and how does it read? → A: third column on the right, as
  in the image; below the review when the window is too narrow.
- Q2: Is a diagram needed? → A: yes, update the existing draft flow in the
  configuration guide. No second diagram.
- Q3: Where does it work after the merge? → A: only in the test host. The
  independent security and privacy reviews of the note and the publish path move
  to #298 and must be finished before drafts are switched on.
- Q4: Do refused discards and loads use the same sentences? → A: yes.
- Q5: What is missing in an older console after going back? → A: the details of
  revisions with a note and comparisons with them, because both read the note's
  revision (agent decision Q5).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what to fix and publish (Priority: P1)

An editor opens their draft on Releases, sees what is fine, what to look at and
what to fix, and publishes it.

**Independent Test**: Open a draft with a missing routing description, fix it and publish.

1. **Given** the editor's own draft is selected, **When** the page shows it,
   **Then** the card **Ready to publish?** appears with the review. It doesn't
   appear for a colleague's draft or a published revision.
2. **Given** a draft without problems or warnings, **When** the check finishes,
   **Then** the card says "Passed" and lists three checks: every community has a
   routing description, only reviewed tools are used, and every community can be
   reached.
3. **Given** a problem that stops publishing, **When** the check finishes,
   **Then** the card names the item and says what to fix, without an internal
   rule name or the refused text, and the first reason is next to **Publish R14**.
4. **Given** an unreachable community or a colleague's draft that changes the
   same item, **When** the check finishes, **Then** the card shows a warning and
   publishing stays possible.
5. **Given** changed voice instructions or platform rules, **When** the editor
   hasn't confirmed them, **Then** publishing isn't possible.
6. **Given** a successful publish, **When** the answer arrives, **Then** the page
   selects the new live revision and says that new conversations use it and
   running ones keep the previous one.

### User Story 2 - Say why a revision was published (Priority: P1)

An editor writes one or two sentences, and colleagues find them later.

**Independent Test**: Publish with a two-line note and open the revision as another editor.

1. **Given** a note, **When** the draft is published, **Then** its first line is
   the title in the revision list and the whole note is in the revision's detail.
2. **Given** no note, **When** the draft is published, **Then** the automatic
   title stays.
3. **Given** a note that contains a secret or is longer than 1,000 characters,
   **When** the editor publishes, **Then** nothing is published, the card says
   why and the typed note stays.

### User Story 3 - Update an outdated draft and publish it (Priority: P2)

An editor whose draft is based on an older revision updates it on the same page.

**Independent Test**: Publish as one editor while another has a draft of the same item.

1. **Given** live has moved on, **When** the editor opens their draft, **Then**
   the card says so and offers **Update draft**, with today's choices between
   "mine" and "live" for each conflict.
2. **Given** the draft was updated, **When** changes remain, **Then** the card
   checks again and the editor can publish.

### Edge Cases

- The draft or live changes after the check: nothing is published, the typed note
  stays and the card checks again. A changed check needs a new confirmation.
- The result of a publish is unknown: the card says so and doesn't publish again
  by itself. The page reads what is live: a published draft shows its revision, and
  an open draft is checked again.
- The editor loses the role after the check: the server refuses the publish and
  nothing is published.
- The check can't be read: the card says so, offers **Retry** and doesn't look passed.
- Overlapping drafts can't be checked: a warning, as today.
- A note with only spaces or blank lines counts as no note.
- An editor page holds unsaved edits: ask to save or reload them first, as today.
- After a discard, the revision list can't be read: the page says so and offers
  **Retry**, and selects live only once the list was read again (#395).
- A slow answer for an earlier selection never replaces the current one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Card**: Show **Ready to publish?** only for the user's own draft on
  Releases, as a third column to the right of the review of #154, or below it on
  narrow windows. Leave out quality gate and approval. The
  steps Validation and Publish no longer say that they aren't available here.
- **FR-002 Checks**: Show one overall result, then problems, warnings and passed
  checks. The result says "Passed", or counts the warnings or problems. List only
  the three passed checks of User Story 1, each only if it holds. Other rules
  appear only when they fail.
- **FR-003 Wording**: One place turns every validation issue into a sentence that
  names the item and says what to fix. Rules without their own sentence get a
  general one that still names the item. Never show rule names, paths, internal
  IDs or refused text. Refused discards and loads on Releases use the same sentences.
- **FR-004 When to check**: Check when the draft is opened and after each change
  on the page. The server checks everything again when it publishes; the card is
  only a preview. Add no validation rules.
- **FR-005 Update**: If live moved on, offer **Update draft** with today's choices
  and rules instead of publishing.
- **FR-006 Note**: Take an optional note of up to 1,000 characters on the card and
  send it with the publish action. It isn't stored in the draft and is lost when
  the page is left. The server refuses a note that is too long or contains a
  secret, says which, and never repeats the refused text.
- **FR-007 Note in the history**: Save the note with the published revision, only
  when there is one. Its first line is the title in the revision list; the detail
  shows the whole note as plain text. Only editors can read it.
- **FR-008 Note privacy**: The note never appears in logs, audit records or the
  configuration that the runtime reads, and changes neither configuration hash.
- **FR-009 Publish**: Publish only the draft and live versions that were checked.
  The server checks role, draft version and live version again at that moment;
  what the browser shows is never the reason to allow it.
  Require today's confirmation for voice instructions and platform rules. If the
  button can't be used, show the first reason next to it. After an
  unknown result, never publish again by itself: read what is live and say so.
- **FR-010 After publishing**: Select the new live revision, say which
  conversations use it, and say when the audit record is still pending.
- **FR-011 Entry**: **Review and publish** and the draft pill in the top bar open
  Releases with the user's draft selected. Remove the dialog.
- **FR-012 Access**: The server refuses the check and the publish for anyone who
  isn't an editor, and the publish of a colleague's draft.
- **FR-013 After a discard**: Select live only once the revision list was read
  again; otherwise say so and offer **Retry** (#395).
- **FR-014 Use and reading**: Only in v2. Everything works by keyboard and screen
  reader, in both themes and on narrow screens, and meets WCAG 2.2 AA. Color is
  never the only signal.
- **FR-015 Older and newer revisions**: Revisions without a note stay readable. The
  documentation says what to do before returning to an older console, which can't
  read a revision that has a note. Followed, it keeps the older console's
  Releases page usable; only the details of revisions with a note, and
  comparisons with them, are missing.

### Key Entities

- **Release note**: Optional text of up to 1,000 characters in a revision's
  publication record. It can't change after publishing.
- **Check result**: The problems, warnings, passed checks and confirmations for
  one version of the draft against one live revision. It isn't stored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every validation rule gives a sentence that names the item and
  contains no internal name.
- **SC-002**: A published note is readable in the revision's detail, and appears
  in no log, audit record or runtime configuration.
- **SC-003**: No draft is published with an unresolved problem, a missing
  confirmation, a refused note or an outdated check.
- **SC-004**: Every check or publish by a non-editor is refused by the server.
- **SC-005**: One keyboard-only journey through check, note and publish passes in
  both themes.

## Assumptions

- #154 is merged. This feature uses its review, step list and test host.
- Only the test host serves personal drafts, so every environment keeps today's
  Releases page until #298 switches drafts on.
- The issue already decided to reuse the existing review, publish and update
  operations, without a new endpoint or a second validation.
- Out of scope, with owners: approval by a second person (#355), quality gate
  (#169), reviewing and discarding changes (#154) and notifications (#146).
