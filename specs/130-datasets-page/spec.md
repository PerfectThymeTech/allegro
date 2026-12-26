# Feature Specification: Console v2 · Datasets page

**Feature Branch**: `copilot/feature-console-v2-datasets`

**Issue**: #130 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: Datasets can be stored since #119, but nobody can see or edit them.

**Expected**: In the v2 shell, editors and testers find a dataset and read its
cases in any version. Editors create datasets and add or remove text cases.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 shell, editors and testers can find a dataset and read its cases in any version, and editors can create datasets and add or remove made-up text cases, each change saving a new version.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #130 adds a page that editors and testers use."},
    "intentChanged": {"value": "yes", "fact": "docs/architecture.md says the evaluation module has no page; this adds the first one."},
    "interaction": {"value": "yes", "fact": "New table, filter, details, version list, forms and a confirmation."},
    "interface": {"value": "no", "fact": "The page calls the #119 module in the same app; issue #130 rules out a new API."},
    "data": {"value": "no", "fact": "Uses the documents, limits and versions of #119 as they are; no format or store changes."},
    "access": {"value": "yes", "fact": "The roles stay the same and are still checked by the #119 module, but this is the first way for editors and testers to reach stored datasets."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary; the page uses the existing sign-in and session."},
    "privacy": {"value": "yes", "fact": "Editors and testers can newly see the name of the editor who saved each version. Cases are made-up text only."},
    "breaking": {"value": "no", "fact": "The legacy shell and existing pages do not change."},
    "destructive": {"value": "no", "fact": "Removing a case saves a new version; earlier versions keep the case."},
    "irreversible": {"value": "no", "fact": "The v2 shell and the evaluation setting are off in every environment, and removing the page leaves stored datasets untouched."}
  }
}
```

Acceptance scenarios: list and filter; read a dataset and a case; create, add and remove; conflicting saves; older versions; denied, missing setting, empty and failed cases.

## Clarifications

### Session 2026-12-26

All answers: @marvinbuss, [comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018) on `P130-C1`.

- Q1: How should the page be laid out and read? → A: Table on the left, details on the right, below the table on a narrow screen. **Versions** opens a dialog. An older version replaces the details, with a read-only notice.
- Q2: Is a new diagram needed? → A: No. The existing Evaluation Module diagram names the Datasets page.
- Q3: How current must the navigation count be? → A: The last number the app read; absent until then.
- Q4: Must a dataset link survive signing in? → A: Yes. The browser tab remembers only the dataset's ID during sign-in.

Visual decision: table on the left, details on the right, an older version in place of the details; read the table first, then the details (Q1, option A)
Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - Find a dataset and read its cases (Priority: P1)

A tester opens Datasets, finds the right one and reads what each case expects.

**Why this priority**: Nobody can see the stored test cases today.

**Independent Test**: Store datasets from different sources and open the page as a tester.

**Acceptance Scenarios**:

1. **Given** stored datasets, **when** an editor or tester opens `/datasets`,
   **then** a table lists each one with source, number of cases, version, use and
   last change, and the first one is selected.
2. **Given** a source is chosen in the filter, **then** the table and the total
   show only that source.
3. **Given** a selected dataset, **then** its details show the source, "Made-up
   data", its use and its cases. A link to it opens the same dataset.
4. **Given** a case, **then** it shows its name, number of turns, first turn and
   expected outcome, and opens to show every turn.
5. **Given** a tester, **then** nothing on the page can change a dataset.
   **Given** a user with neither role, **then** the page and its data are refused.

### User Story 2 - Create a dataset and change its cases (Priority: P1)

An editor builds up a dataset. Each change is a new fixed version.

**Why this priority**: Without it, the table stays empty.

**Independent Test**: Create a dataset, add a case and remove it, then read all three versions.

**Acceptance Scenarios**:

1. **Given** an editor creates a dataset, **then** version 1 is saved, the new
   dataset is selected and a message names the version.
2. **Given** an editor adds a case, or removes one and confirms, **then** the next
   version is saved and a message names it. Cancelling changes nothing.
3. **Given** someone else saved in the meantime, **when** the editor saves,
   **then** nothing is saved, the page says so and keeps what was typed.
4. **Given** a value that isn't allowed, **then** nothing is saved, the field
   says why and the text stays.

### User Story 3 - Look at an older version (Priority: P2)

A tester opens an older version to understand a past result.

**Why this priority**: Results only make sense next to the version they used.

**Independent Test**: Save three versions and open the first.

**Acceptance Scenarios**:

1. **Given** **Versions** is opened, **then** each version is listed with date,
   author and number of cases, newest first.
2. **Given** an older version is opened, **then** its cases are shown, the page
   says that it isn't the latest one, offers the way back and allows no changes,
   also for editors. It takes the place of the details.

### Edge Cases

- No datasets: the page says so. Editors can create one; testers learn who can.
- No dataset from the chosen source: the page says so and offers to show all.
- A dataset without cases: the details say so and offer editors **Add case**.
- A link to a dataset that is unknown or archived: the page says so and shows the list.
- The evaluation setting is missing: the page says that datasets aren't set up
  here. There is no count, table or action.
- If it is unclear whether a save worked, the page says so and shows the latest
  version before another try. It never saves the same change twice.
- A slow answer for an earlier selection never replaces the current one.
- An expected agent that is no longer in the live revision keeps its stored name,
  with a note. If the live revision can't be read, the page doesn't claim that the
  agent is gone, and a case can still be added without an expected agent.

## Requirements

### Functional Requirements

- **FR-001 Access**: Offer `/datasets` only in the v2 shell and only to editors and
  testers. Every read and change is also checked against the roles of #119. The
  legacy shell doesn't have the page.
- **FR-002 Setting**: Without the evaluation setting, open no stored data and say
  that datasets aren't set up here. This feature sets it in no environment.
- **FR-003 Navigation**: Add a *Datasets* entry under *Test* that shows the number
  of datasets the app last read. It has no number until the app has read one, and
  opening or changing datasets updates it.
- **FR-004 List**: List all datasets that aren't archived, newest change first,
  with the columns of story 1 and a total of datasets and cases.
- **FR-005 Filter**: Offer *All*, *Synthetic*, *Simulated callers* and *Chats*. If
  the selected dataset is filtered out, select the first one that is left.
- **FR-006 Details**: Show the selected dataset as in story 1. Its address contains
  only the dataset's ID, never its name. If the user has to sign in first, the
  browser tab remembers only that ID, and the page then opens the dataset.
- **FR-007 Create**: Editors create a dataset with a name, source and use. It
  starts without cases and is always marked as made-up.
- **FR-008 Add a case**: Editors add a text case with a name, scenario, channel,
  one or more caller turns, expected outcome and, optionally, an expected agent
  picked from the live revision.
- **FR-009 Remove a case**: Editors remove one case after a confirmation that names it.
- **FR-010 Saving**: Every change starts from the version shown and saves exactly
  one new version. After a conflict, the editor can go on from the latest version
  without typing again. If the audit record of a change is still pending, say that
  the change is saved.
- **FR-011 Versions**: List and open versions as in story 3. Show author names, never IDs.
- **FR-012 States**: Loading, empty and failed states each say what happened and
  offer the next step, such as **Retry**.
- **FR-013 Private**: Never put names or text of datasets and cases into logs, audit
  records or addresses.
- **FR-014 Reading**: The page works by keyboard, in both themes and at 320 px
  width, and meets WCAG 2.2 AA.

### Key Entities

- **Dataset**: A named set of cases with a source and a use. It has numbered
  versions that never change.
- **Case**: A made-up conversation to test: the caller's turns and what should happen.

Fields and limits are those of [#119](../119-evaluation-foundation/spec.md#key-entities).

## Success Criteria

### Measurable Outcomes

- **SC-001**: A tester can read any case of any version without leaving the page.
- **SC-002**: Every create, add and remove saves exactly one new version, and all
  earlier versions read as before.
- **SC-003**: When two editors save from the same version, one succeeds and the
  other is told and loses no typed text.
- **SC-004**: No change by a tester, no request by a user with neither role and no
  request without the setting returns or changes a dataset.
- **SC-005**: One keyboard-only journey through finding a dataset, adding a case
  and opening an older version passes in both themes.

## Assumptions

- Out of scope, with owners: audio cases and playback (#318), import (#145),
  generated variants (#356), coverage (#144), ratings by people (#157), last result
  and "Run this case" (#169). The parts of the images that show them are left out,
  without empty places for them, and so is the "Illustrative data" chip (#176).
- Renaming or archiving a dataset and editing a case in place are also left out,
  because the issue doesn't list them. An editor corrects a case by removing it and
  adding a new one.
- Links open the latest version of a dataset, not an older one.
- Merging activates nothing. #297 covers the v2 shell, and #273 covers the setting and
  the privacy review of the stored author names. That review must be done before datasets are
  switched on.
- The images guide layout and character, not measurements, names or numbers.
