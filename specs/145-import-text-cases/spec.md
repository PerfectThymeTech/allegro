# Feature Specification: Console v2 · Datasets: import text cases

**Feature Branch**: `copilot/feature-import-text-cases`

**Issue**: #145 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: On the Datasets page an editor adds one case at a time, but a useful
comparison needs dozens of cases.

**Expected**: An editor imports many made-up text cases from one file. The file is
checked first, and the chosen cases are saved together as one new version.

```sdd-scope
{
  "repair": false,
  "expected": "An editor imports made-up text cases from a file into a dataset, sees every problem by line before anything is saved, and saves the good cases together as one new version.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #145 adds an action and a dialog that editors use."},
    "intentChanged": {"value": "yes", "fact": "specs/130-datasets-page/spec.md leaves import out and assigns it to #145."},
    "interaction": {"value": "yes", "fact": "New Import button and dialog with a file choice, a check result and a confirmation."},
    "interface": {"value": "yes", "fact": "Editors write files in a documented format: JSON Lines with the case fields of #119. Issue #145 rules out a new API."},
    "data": {"value": "no", "fact": "Saves the case format, limits and versions of #119 unchanged; the file itself is never stored."},
    "access": {"value": "no", "fact": "Editors can already add the same cases one by one; the same role checks apply, and testers get nothing new."},
    "security": {"value": "yes", "fact": "The server starts to accept an untrusted file of up to 1 MB. Issue #145 rules out a new API and upload storage. The file uses the page's existing connection, whose origin and session checks run on every message; the editor role is checked before anything is decoded. Uploads through Reflex stay blocked."},
    "privacy": {"value": "no", "fact": "Only made-up text, readable by the same people as today; file content and case text stay out of logs."},
    "breaking": {"value": "no", "fact": "The Datasets page and stored datasets keep working as in #130 and #144."},
    "destructive": {"value": "no", "fact": "An import saves a new version and keeps all earlier ones."},
    "irreversible": {"value": "no", "fact": "Imported cases can be removed again in a later version, and the v2 shell and evaluation setting stay off in every environment."}
  }
}
```

Acceptance scenarios: check a file; problems by line; import all or only the good cases; duplicate names; unknown agent; refused files; conflicting save; template; tester and missing setting.

## Clarifications

Visual decision: a secondary **Import** button to the left of **New dataset**; the dialog reads top to bottom: dataset, file and template, number of ready cases, problems and warnings, actions; the number of ready cases stands out first
Diagram decision: not required

### Session 2026-12-27

Copilot answered under the standing instruction in
[#176](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not
@marvinbuss personally: [P145C1 answers](https://github.com/PerfectThymeTech/allegro/pull/422#issuecomment-8110628738).

- Q1: What happens when the dataset has no room for all good cases of the file? → A: Refuse
  the import and say how many cases still fit (FR-006).
- Q2: Do two case names that differ only in upper and lower case count as the same name? → A:
  Yes, they are duplicates (FR-005).

## User Scenarios & Testing

### User Story 1 - Import many cases at once (Priority: P1)

An editor imports 50 made-up cases and sees problems before anything is saved.

**Why this priority**: This is the purpose of the feature.

**Independent Test**: Import a file with good and bad lines into a dataset, then read
the new version.

**Acceptance Scenarios**:

1. **Given** an editor chooses **Import**, **then** a dialog asks for the dataset, with
   the selected one as default, and for a file, and says that only made-up data is allowed.
2. **Given** a file is chosen, **then** it is checked, and the dialog shows how many
   cases are ready and lists each problem with its line and reason. Nothing is saved.
3. **Given** there are problems, **then** the editor can fix the file and choose it
   again, or import only the good cases.
4. **Given** the editor confirms, **then** all good cases are added in one new version,
   and a message names it.
5. **Given** a case name that the dataset or an earlier line already has, **then** this
   line is a problem.
6. **Given** an expected agent that isn't in the live revision, **then** the case is
   ready, with a warning.
7. **Given** a file that is too large, isn't UTF-8 or has too many cases, **then** it is
   refused, and the message names the limit.
8. **Given** someone else saved in the meantime, **when** the editor confirms, **then**
   nothing is saved, the dialog says so, keeps the checked file and shows its result for
   the latest version.
9. **Given** a tester, **then** there is no import, and the server refuses one too.

### User Story 2 - Learn the format (Priority: P2)

An editor downloads a template and fills it in.

**Why this priority**: Without it, the first file is guesswork.

**Independent Test**: Download the template and check it unchanged: it has no problems.

**Acceptance Scenarios**:

1. **Given** the dialog is open, **then** it offers a template with made-up example
   cases, one with a single turn and one with several turns.
2. **Given** the unchanged template, **when** it is checked against an empty dataset,
   **then** every case is ready.

### Edge Cases

- An empty file, or one without good cases: the dialog says so, and nothing can be imported.
- Empty lines are skipped. Line numbers still match those in the file.
- A line that isn't valid, has an unknown or repeated field, or has text that looks like
  a secret: this line is a problem, and the other lines are still checked.
- Another dataset is chosen after the check: the file is checked again for that dataset.
- The dataset has no room for all good cases: nothing can be imported, and the dialog says
  how many still fit. The editor shortens the file or chooses another dataset.
- An older version is open: the import adds to the latest version.
- There is no dataset yet: there is no **Import**, because there is nothing to add to.
- The live revision can't be read: the dialog says that the agents weren't checked and
  doesn't claim that one is missing.
- It is unclear whether a save worked: as in
  [#130](../130-datasets-page/spec.md), the same import is never saved twice.
- The dialog is closed before confirming: nothing is saved, and the file's content is dropped.

## Requirements

### Functional Requirements

- **FR-001 Access**: Offer the import only on the Datasets page of the v2 shell, with the
  evaluation setting, and only to editors. The server checks the role again for the check
  and for the save.
- **FR-002 Dialog**: Ask for the dataset and one file. List every dataset that isn't
  archived, with the selected one as default. Say that only made-up data is allowed.
- **FR-003 Format**: Accept UTF-8 text with one case per line (JSON Lines), with the field
  names and limits of the case format of [#119](../119-evaluation-foundation/spec.md#key-entities).
- **FR-004 Check**: Check the whole file before anything is saved. Show the number of ready
  cases and list each problem with its line, field and reason, in the order of the file.
  Apply every rule that saving applies, including the one for text that looks like a secret.
- **FR-005 Names**: A case name that the dataset or an earlier good line already has is a
  problem. Names that differ only in upper and lower case, or in the spaces around them,
  are the same.
- **FR-006 Limits**: Refuse a file of more than 1 MB, one that isn't UTF-8 and one with more
  than 200 cases, and name the limit. A dataset holds at most 200 cases and 1 MB per version.
  If the good cases don't all fit, the import is refused, and the dialog says how many of
  them, counted from the top of the file, still fit.
- **FR-007 Agents**: An expected agent that isn't in the live revision is a warning, not a problem.
- **FR-008 Save**: After the editor confirms, add all good cases in the order of the file as
  exactly one new version, and name that version in a message. The button says how many
  cases it adds.
- **FR-009 Conflict**: If the dataset changed since the check, save nothing, say so and keep
  the checked cases. Check them again against the latest version, show the new result, and
  save only after the editor confirms again.
- **FR-010 Scenarios**: Save a scenario that already exists in its known spelling, as
  FR-009 of [#144](../144-datasets-coverage/spec.md) does when a case is added.
- **FR-011 Template**: Offer a template in the same format to download.
- **FR-012 Private**: Treat the file only as data. Never store the file, and never put its
  name or content into logs, audit records or addresses. Messages about problems name the
  line, field and reason, never the submitted text.
- **FR-013 Reading**: The dialog works by keyboard, in both themes and at 320 px width,
  tells screen readers the result of the check, and meets WCAG 2.2 AA.

### Key Entities

- **Import file**: Text cases, one per line. It is only read, never stored.
- **Check result**: The ready cases, plus problems and warnings by line, for one dataset
  version. It lasts only while the dialog is open.

## Success Criteria

### Measurable Outcomes

- **SC-001**: An editor imports 50 good cases with one file choice and one confirmation,
  which adds exactly one version.
- **SC-002**: For a file with several bad lines, one check lists all of them, each with the
  right line number.
- **SC-003**: No refused, cancelled or conflicting import changes a dataset.
- **SC-004**: No import by a tester, or without the evaluation setting, returns or changes data.
- **SC-005**: One keyboard-only journey from **Import** to the saved version passes in both themes.

## Assumptions

- Out of scope, with owners: creating datasets (#130), audio clips (#318), generated speech
  and variants (#356), recorded calls and real personal data (#273). Exporting cases and
  changing existing ones by import are also left out.
- After the import, the page shows the dataset that received the cases.
- "Text cases" means cases with written turns. Every channel of the case format is accepted.
- The import adds to any dataset an editor can add a case to, whatever its source or use.
- Adding a single case keeps its current rules. It doesn't get a check for duplicate names,
  because the issue asks for one only on import.
- Merging activates nothing. #297 covers the v2 shell, and #273 covers the evaluation
  setting and its privacy and security reviews.
- The image guides placement and character, not measurements, names or numbers.
