# Feature Specification: Console v2 · Releases history and compare

**Feature Branch**: `marvinbuss-138-console-v2-releases-history`

**Issue**: #138 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-25

**Status**: Draft

**Observed**: Every publication creates an immutable revision, but editors can
see only the live one.

**Expected**: In the v2 shell, editors list published revisions, see what each
one changed and compare any two. Nothing is written.

```sdd-scope
{
  "repair": false,
  "expected": "Editors using the v2 shell can list published revisions, see what each changed and compare any two, without writing anything.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #138 adds a page that editors use."},
    "intentChanged": {"value": "yes", "fact": "docs/configuration-guide.md says there is no history screen; this adds one."},
    "interaction": {"value": "yes", "fact": "New list, detail, line comparison and pickers."},
    "interface": {"value": "yes", "fact": "New read-only management endpoints, mounted only for the v2 shell."},
    "data": {"value": "no", "fact": "Reads stored revisions as they are; no schema, index or write changes."},
    "access": {"value": "yes", "fact": "Editors can read only the live revision today; the same role, still checked on the server for every call, can now also read past revisions."},
    "security": {"value": "no", "fact": "No boundary changes: same sign-in, session boundary and service identity as the configuration endpoints."},
    "privacy": {"value": "yes", "fact": "Editors can newly read past prompts and past publishers' names. Content is never logged."},
    "breaking": {"value": "no", "fact": "The legacy shell and existing endpoints do not change."},
    "destructive": {"value": "no", "fact": "Read-only."},
    "irreversible": {"value": "no", "fact": "The v2 shell is off by default and the page can be removed without data changes."}
  }
}
```

Acceptance scenarios: list and page through history; open a revision's changes; compare any two; denied, empty, failed and legacy-shell cases.

## Clarifications

### Session 2026-12-25

[Round 1 answers](https://github.com/PerfectThymeTech/allegro/pull/321#issuecomment-8075359439), given under @marvinbuss's standing delegation to take
the recommended options, and [confirmed by him](https://github.com/PerfectThymeTech/allegro/pull/321#issuecomment-8077642168)
later that day. They clarify the specification only.

- Q: How are the list, details and comparison arranged? → A: List left, one card right for either the selected revision or the comparison (Q1 A).
- Q: Does the feature need its own diagram? → A: No (Q2 B).
- Q: Where do titles come from? → A: The stored record of changed agents, otherwise "Configuration update" (Q3 A).
- Q: What appears when a revision has no recorded author name? → A: "Author not recorded", never an account ID (Q4 A).

### Session 2026-12-26

- Q: Is the wrong privacy statement corrected here or before activation? → A: Here, with the gates reopened once (agent decision Q6).
- Q: Does reading past revisions change access? → A: Yes. The role stays the same, but it can read more than the live revision (agent decision Q7).

Visual decision: list left, one card right that shows the selected revision or the comparison; read live revision, history, details, changes, then lines, and stack in that order (P138-C1 Q1 A)

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what is live and what came before (Priority: P1)

An editor opens Releases and sees the live revision and its history.

**Independent Test**: Seed more than one page of revisions and open the page.

1. **Given** 25 revisions, **When** an editor opens Releases, **Then** the live
   one is first, 19 earlier ones follow newest first, and **Load more** adds the
   other five without duplicates or gaps.
2. **Given** a tester without the editor role, **When** they open the page or
   call its endpoints, **Then** both refuse them and return no revision data.
3. **Given** the legacy shell, **When** anyone requests the page or its
   endpoints, **Then** neither exists.

### User Story 2 - See what a revision changed (Priority: P1)

An editor selects a revision to see who published it, when and what it changed.

**Independent Test**: Publish a prompt edit and a changed setting, then select it.

1. **Given** revision 12 changed one agent's prompt, **When** the editor selects
   it, **Then** they see its details, that change against revision 11, and the
   added and removed lines.
2. **Given** the first revision, **When** it is selected, **Then** the page says
   there is no earlier revision to compare with.

### User Story 3 - Compare any two revisions (Priority: P2)

After a bad publish, an editor compares two revisions to find the difference.

**Independent Test**: Compare revisions that are not next to each other.

1. **Given** at least two revisions, **When** the editor chooses **Compare
   revisions**, **Then** the previous revision and the live one are preselected
   and their differences appear.
2. **Given** the same revision in both pickers, **Then** the page asks for two
   different revisions and runs no comparison.

### Edge Cases

- One revision only: no comparison is possible, and the page says so.
- Two revisions with the same content: say that nothing changed.
- A revision published while the page is open must not duplicate or skip rows
  when more are loaded.
- A slow answer for an earlier selection must not replace the current one.
- A missing, invalid or unreadable revision, or an unavailable store, shows a
  failure with **Retry**, never a partial comparison.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Access**: Offer `/releases` only in the v2 shell and only to editors.
  Every data call checks the editor role on the server. The legacy shell has
  neither the page nor its endpoints.
- **FR-002 List**: Show the live revision first, then earlier ones newest first,
  20 at a time, each with number, title, date and author. The title names the
  agents the revision changed, from the record stored with it, such as "Billing
  Desk and 2 more"; without one it is "Configuration update". The first revision
  is "First revision". Without a recorded name, say "Author not recorded"; never
  show an account ID.
- **FR-003 Detail**: Selecting a revision shows its details, its changes against
  the previous revision and a line-by-line view of the selected change, in one
  card to the right of the list. The selection stays in the page, not in the URL.
- **FR-004 Compare**: **Compare revisions** opens with the previous revision and
  live in that same card, and compares any two. **Close** returns to the
  selected revision. For the same revision twice, explain what to do.
- **FR-005 Changes**: Compute differences on the server, for the selected pair
  only. Cover everything an editor can configure: agents, communities,
  handovers, tools and channel settings.
- **FR-006 Reading**: Distinguish added and removed lines without colour and
  announce them to screen readers. The list, pickers and comparison work by
  keyboard. Meet WCAG 2.2 AA in both themes. Below 1180 px the cards stack.
- **FR-007 States**: Loading, empty and failure states are clear, with **Retry**
  after a failure.
- **FR-008 Read-only and private**: Never write a revision or move the live
  pointer. Never log or audit prompt or comparison content.
- **FR-009 Reuse**: The change row and line comparison are shared components
  that #154 can use for draft review.

### Key Entities

- **Revision**: An immutable published configuration with a number, publication
  time and author. One revision is live.
- **Change**: One difference between two revisions: its kind, what changed, and
  the lines or values before and after.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor can page through every published revision and see what
  any of them changed without leaving the page.
- **SC-002**: Every edit an editor can publish today appears as a change when
  the two revisions are compared.
- **SC-003**: No request from a non-editor or in the legacy shell returns
  revision data, and no prompt text appears in logs or audit events.
- **SC-004**: One keyboard-only journey through the list, a change and a
  comparison passes in both themes.

## Assumptions

- Out of scope, with owners: draft rows, draft review and rollback (#154);
  validation, release notes, approval and publish (#166); quality (#169);
  search (#134).
- No runtime or configuration schema change. Merging activates nothing: the v2
  shell stays off by default, and its activation is tracked in #297.
- The issue's images guide layout and character, not measurements or wording.
