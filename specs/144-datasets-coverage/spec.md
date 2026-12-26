# Feature Specification: Console v2 · Datasets: coverage

**Feature Branch**: `copilot/feature-console-v2-datasets-coverage`

**Issue**: #144 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Clarified

**Observed**: Every test case names a scenario, but nobody can see which scenarios
have few cases, or none from a certain source.

**Expected**: A **Coverage** card on the Datasets page shows the number of cases per
scenario and source and marks the gaps. The scenario field suggests existing scenarios.

```sdd-scope
{
  "repair": false,
  "expected": "The Datasets page shows how many cases each scenario has per source, marks and names the gaps, and suggests existing scenarios when an editor adds a case.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #144 adds a card and suggestions that editors and testers see."},
    "intentChanged": {"value": "yes", "fact": "specs/130-datasets-page/spec.md leaves coverage out and assigns it to #144."},
    "interaction": {"value": "yes", "fact": "A new card below the table and suggestions in the scenario field."},
    "interface": {"value": "no", "fact": "One more read inside the management app's evaluation module, which has no public API (docs/architecture.md)."},
    "data": {"value": "no", "fact": "Issue #144 uses the case format of #119 and rules out a new container or a stored list of scenarios."},
    "access": {"value": "no", "fact": "Editors and testers can already read every case on the Datasets page; the same role check applies."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary."},
    "privacy": {"value": "no", "fact": "Only counts and scenario names of made-up cases, which the same people can already read."},
    "breaking": {"value": "no", "fact": "The table, details and stored datasets keep working as in #130."},
    "destructive": {"value": "no", "fact": "The card only reads. Adding a case still saves a new version and keeps the earlier ones."},
    "irreversible": {"value": "no", "fact": "Nothing new is stored, and the v2 shell and evaluation setting stay off in every environment."}
  }
}
```

Acceptance scenarios: counts per scenario and source; what is left out; gaps; the filter; a changed case; suggestions and spelling; empty, slow and failed reads; more than 50 scenarios.

## Clarifications

### Session 2026-12-26

Answers to round 1 (`P144C1`), posted from @marvinbuss's account in [comment 8105676313](https://github.com/PerfectThymeTech/allegro/pull/412#issuecomment-8105676313).
Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal decision of his.

- Q: Where does the card sit, and what is the reading order (Q1)? → A: As in the image. Wide:
  Coverage below the table on the left, details on the right. Narrow: table, details, Coverage.
- Q: Does the documentation need a new diagram (Q2)? → A: No.
- Q: What does the sentence say with many gaps (Q3)? → A: Up to three scenarios per source, then
  the rest as a number.
- Q: Which spelling is saved (Q4)? → A: The existing one; the most common if stored cases
  differ, or the first alphabetically if tied. Cases that are already stored don't change.
- Q: May the shared heatmap show live numbers (Q5)? → A: Yes. Its look and existing use stay the same.

Settled by the agent after a fresh scan:

- Q: How many scenarios does the field suggest at once (Q6)? → A: Up to 50 that contain the typed
  text, so typing reaches every scenario and the list stays short. (agent decision Q6)
- Q: What is saved when the existing scenarios can't be read (Q7)? → A: The typed spelling. Adding
  a case keeps working, and the card still counts both spellings as one. (agent decision Q7)

Visual decision: table, then details, then Coverage; within the card title and number of gaps, grid, sentence; the gaps stand out first (Q1)
Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - See where test material is thin (Priority: P1)

A tester opens Datasets and sees which scenarios lack cases, and from which source.

**Why this priority**: This is the purpose of the feature.

**Independent Test**: Store datasets of all three sources and open the page as a tester.

**Acceptance Scenarios**:

1. **Given** datasets with cases, **then** a card below the table shows one row per
   scenario, one column each for *Synthetic*, *Simulated callers* and *Chats*, and the
   number of cases in the latest versions.
2. **Given** datasets that are used for judges or are archived, **then** their cases
   aren't counted.
3. **Given** a scenario without cases from a source, **then** its cell is marked as a
   gap, also for screen readers. The card shows the number of gaps and names them in
   one sentence.
4. **Given** the table's source filter changes, **then** the card stays the same.
5. **Given** an editor adds or removes a case, **then** the card shows the new numbers.
6. **Given** no cases to count, a slow read or a failed read, **then** the card says so,
   and the table and details keep working.

### User Story 2 - Reuse an existing scenario (Priority: P2)

An editor picks an existing scenario instead of spelling it in a second way.

**Why this priority**: It keeps the rows of the card meaningful as cases are added.

**Independent Test**: Store a case for "Billing dispute", then add one for "billing dispute".

**Acceptance Scenarios**:

1. **Given** an editor adds a case, **then** the scenario field suggests the existing
   scenarios, and a new one can still be typed.
2. **Given** names that differ only in upper and lower case, **then** they count as one
   scenario, in one row and one suggestion.
3. **Given** "Billing dispute" exists and an editor types "billing dispute", **then** the case
   is saved as "Billing dispute".

### Edge Cases

- No gaps: the card says so instead of showing a number and a list.
- More than 50 scenarios: see FR-006.
- An older version is open in the details: the card still counts the latest versions.
- The scenarios can't be read: the scenario field works without suggestions, and the case is
  saved as typed.
- No datasets at all, or no evaluation setting: the page's existing message is enough,
  and there is no card.
- A slow answer from before a change never replaces the newer numbers.

## Requirements

### Functional Requirements

- **FR-001 Access**: Show the card only on the Datasets page of the v2 shell, with the
  evaluation setting, to editors and testers. Each read checks the role again.
- **FR-002 Counting**: Count each case once, under its scenario and the source of its
  dataset. Use only the latest version of datasets that aren't archived and aren't used
  for judges. The source filter has no effect.
- **FR-003 Place**: On a wide screen, put the card below the table, with the details beside
  both. On a narrow screen, the order is table, details, Coverage. Keyboards and screen
  readers always follow the narrow order.
- **FR-004 Gaps**: Mark a count of zero as a gap by more than color, and tell screen
  readers. Show the number of gaps.
- **FR-005 Sentence**: Name the gaps in one sentence, grouped by source. Name up to three
  scenarios per source, in alphabetical order, then give the rest as a number.
- **FR-006 Order**: List scenarios alphabetically. With more than 50, show the 50 with the
  most gaps, still alphabetically, and say how many more there are. The number of gaps
  and the sentence cover all scenarios.
- **FR-007 Current**: Read the numbers when the page opens and again after each change
  made there. Offer **Retry** after a failed read.
- **FR-008 Suggestions**: Suggest the scenarios found in the latest versions of datasets that
  aren't archived, once each, and accept a new one. Show up to 50 that contain the typed text.
- **FR-009 Spelling**: Ignore upper and lower case when comparing scenarios. Show the most
  common spelling, or the first alphabetically if tied, and save a new case with it. Never
  change cases that are already stored.
- **FR-010 Private**: The card's read returns counts and scenario names only, never the
  text of cases. Scenario names never reach logs, audit records or addresses.
- **FR-011 Reading**: The card and the suggestions work by keyboard, in both themes and at
  320 px width, and meet WCAG 2.2 AA.

### Key Entities

- **Scenario**: The topic that a case names, such as "Billing dispute". It is part of the
  case ([#119](../119-evaluation-foundation/spec.md#key-entities)) and isn't stored separately.
- **Gap**: A scenario without counted cases from one of the three sources.

## Success Criteria

### Measurable Outcomes

- **SC-001**: For any stored datasets, every number equals the cases found by opening the
  latest versions that count.
- **SC-002**: A tester can name every scenario without chats from the card alone, when it
  shows all scenarios.
- **SC-003**: After an editor adds or removes a case, the card is right without reloading
  the page.
- **SC-004**: Adding a case for a scenario that differs only in upper and lower case adds no row.
- **SC-005**: While the card's read is slow or fails, a tester can still filter the table and
  open a dataset.

## Assumptions

- Datasets marked *Exploratory* count, because the issue leaves out only judges and archived ones.
- Changes by other people appear when the page is opened again.
- Out of scope: renaming or merging stored scenarios, filling gaps, links from gaps, results
  per scenario (#169) and recorded calls (#273). The image's hint on how to fill gaps is
  therefore left out too.
- The images guide layout and character, not measurements, names or numbers.
- Merging activates nothing. #297 covers the v2 shell, and #273 covers the evaluation setting.
