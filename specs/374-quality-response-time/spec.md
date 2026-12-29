# Feature Specification: Console v2 · Quality: response time and trend

**Feature Branch**: `copilot/feature-console-v2-response-time`

**Issue**: #374

**Created**: 2026-12-29

**Status**: Draft

**Input**: [Console v2 · Quality: response time and trend](https://github.com/PerfectThymeTech/allegro/issues/374): the Quality page also shows how long callers wait for an answer, and a small line of the last runs.

```sdd-scope
{
  "repair": false,
  "expected": "The Quality page shows the response time of a run with calls next to that of the live version, says in words whether the draft is better or worse, and shows the pass rate and the response time of the last eight finished runs as small lines",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Everyone who can open the Quality page sees the new number, the words and the lines"},
    "intentChanged": {"value": "yes", "fact": "The page shows only the pass rate of one run and of the live version today"},
    "interaction": {"value": "yes", "fact": "The result gets one more number with a short explanation below it, words for the difference and two small lines"},
    "interface": {"value": "no", "fact": "Nothing changes between the console and the runtime; the times of a call are already stored"},
    "data": {"value": "yes", "fact": "A finished run also keeps its response time, its number of voice turns and its pass rate"},
    "access": {"value": "no", "fact": "The roles and the rules for who may read a run stay as they are, and the lines follow them"},
    "security": {"value": "no", "fact": "No new permission, connection or input is added"},
    "privacy": {"value": "no", "fact": "Only numbers about a whole run are added; they contain no words and expire with the run"},
    "breaking": {"value": "no", "fact": "Older runs stay readable and are only left out of the lines"},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Nothing stored is lost. An older version can't read runs that already have the numbers, so its Quality page and the Quality step of a release wait for a run without them or for the newer version"}
  }
}
```

Acceptance scenarios: new cases for the calculation, too few voice turns, missing numbers, nothing to compare with, the lines and the words for a difference, listed under the user stories below.

Visual decision: the numbers of the result stay where they are and keep their reading order. **Response time** follows the pass rate, and the response time of the live version follows its pass rate. The words for a difference stand beside the draft's value, and the small line of the Overview stands below it.

Diagram decision: not required

## Clarifications

### Session 2026-12-29

- Q: Which finished runs should the small line join when the page shows your draft? → A: Runs on all published versions and on your own drafts, up to the run that the page shows. For the live version, only runs on published versions. The line reads only the stored numbers. (Q1, covers FR-005 and FR-006; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8172640362))
- Q: Which voice turns count when the caller and the agent interrupt each other or a call breaks off? → A: Every turn where the agent is heard after the caller has stopped, also if the caller then cuts in. A turn without an answer, or where the agent starts before the caller has stopped, doesn't count. Calls that end as errors don't count at all. The same rule holds for the draft and the live version, and the explanation on the page says it in one sentence. (Q2, covers FR-002, FR-003 and FR-008; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8172640362))
- Q: What does the page say for a run with calls that was finished before this feature, and for a live run without calls? → A: "Not measured" and "No calls", without a comparison. (Covers FR-001 and FR-007; agent decision)
- Q: What about a voice turn whose first answer was sound without understood words? → A: A call stores times only for understood parts, and the issue takes the times from there. Such a turn counts with the next stored part, or not at all. (Q3, covers FR-002; agent decision Q3)
- Q: How does the page explain the response time, when a tooltip closes as soon as the page scrolls? → A: With a short line of text below **Response time**. It is always readable, also for a screen reader and on a phone, and a tester sees no button in **Result**. (Covers FR-008; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Notice a slower draft (Priority: P1)

An editor sees before publishing that the draft answers more slowly than the live version.

**Why this priority**: Callers notice a slow answer at once, and nothing on the page shows it today.

**Independent Test**: Finish a run with calls on the live version and one on a draft whose agent answers later, then open the Quality page.

**Acceptance Scenarios**:

1. **Given** a finished run on a draft with at least 20 voice turns, and one on the live version, **When** an editor opens the page, **Then** it shows the response time of both.
2. **Given** a draft that answers more slowly, **When** the page shows both values, **Then** words say by how much and that this is worse. For a higher pass rate, they say that it is better.
3. **Given** two values that look the same on the page, **When** it compares them, **Then** it says "No change".
4. **Given** a finished run with calls but fewer than 20 voice turns, **When** the page shows it, **Then** it says "Too few voice turns" instead of a value, and compares nothing.
5. **Given** a run with calls, **When** the page shows **Response time**, **Then** a short text below it, always visible and so also with the pointer or the focus there, says that the time runs from the end of the caller's turn until the agent is heard, that 95 % of the voice turns are faster, and which voice turns count.

---

### User Story 2 - See the trend (Priority: P2)

An editor sees over the last runs whether results get better or worse.

**Why this priority**: A slow decline over several versions doesn't show in a comparison of two runs.

**Independent Test**: Store nine finished runs with known numbers and compare the lines and their text with them.

**Acceptance Scenarios**:

1. **Given** at least two finished runs with calls, **When** the page opens, **Then** the pass rate and the response time each have a small line of the last eight finished runs, oldest first.
2. **Given** a single finished run, **When** the page opens, **Then** there is no line.
3. **Given** older runs without the stored numbers, **When** the page opens, **Then** the lines leave them out.
4. **Given** a screen reader, **When** it reads the numbers, **Then** it reads the value, the difference and the line as text.

### Edge Cases

- A run has no calls: the page doesn't show **Response time** for it, and the line of the response time leaves it out. Its pass rate is in the other line.
- A run has too few voice turns: the line of the response time leaves it out.
- The latest run of the live version has no calls, too few voice turns or no stored numbers: the page says so instead of a value and compares nothing with it.
- The live version was never tested, or the page shows the live version itself: there is nothing to compare with, and no words for a difference appear.
- Fewer than two runs have a value: that number has no line.
- A run was cancelled or stopped: it isn't finished and has no place in a line.
- The other runs can't be read: the page still shows the result, without the lines.
- Someone else has a run on their own draft: neither the lines nor their text show that it exists.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Response time**: For a finished run with calls, the page shows **Response time**: the time from the end of the caller's turn until the agent is heard, which 95 % of the run's voice turns stay below. Next to it is that of the latest finished run of the live version, or "No calls" if that run has none. A run with calls but without stored numbers says "Not measured".
- **FR-002 Voice turns that count**: A voice turn has a caller's turn and the agent's answer to it. The greeting isn't one. It counts if the agent is heard after the caller has stopped, also if the caller then cuts in. It doesn't count without an answer, or if the agent starts before the caller has stopped. Calls that end as errors don't count at all. The rule is the same for the draft and the live version.
- **FR-003 Too few turns**: With fewer than 20 voice turns that count, the page says "Too few voice turns" instead of a value. This holds for both sides.
- **FR-004 Difference**: If both sides have a value, words say how much higher or lower the draft's pass rate and response time are and whether that is better or worse. The color is never the only sign. If both look the same on the page, it says "No change".
- **FR-005 Lines**: The pass rate and the response time each have a small line of the last eight finished runs of the Quality page that have the number, oldest first. It needs at least two. For a draft these are runs on all published versions and on the person's own drafts, up to the run that the page shows. For the live version they are only runs on published versions.
- **FR-006 Who sees what**: The lines contain only runs that the person may read. A run on somebody else's draft never shows, not even as a gap or in a count.
- **FR-007 Calculated once**: The numbers are calculated once when a run has finished and all its results exist, and are stored with it. The page doesn't read the conversations of older runs for the lines. Runs without the numbers are left out and not calculated later.
- **FR-008 Explanation**: A short text below **Response time**, always visible, explains how it is calculated, and says in one sentence which voice turns count.
- **FR-009 Accessibility**: The new parts work with the keyboard, in both themes and at 320 px. A screen reader reads the value, the difference and each line as text.
- **FR-010 Logs**: Logs hold only numbers about this, no words of a call.
- **FR-011 Availability**: All of this exists only in v2 and only with the evaluation setting.
- **FR-012 Documentation**: The maintained documentation of the Quality page describes the number, the lines and what is left out.

### Key Entities

- **Finished run**: As today, and it also keeps its pass rate, its number of voice turns and, with enough of them, its response time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For runs with known times, the response time on the page matches the one calculated by hand in every test.
- **SC-002**: With 19 voice turns the page never shows a value, and with 20 it always does.
- **SC-003**: Opening the page reads no conversation of a run that only appears in a line.
- **SC-004**: No test finds a trace of another person's draft run in the lines or their text.
- **SC-005**: Every run from before this feature opens with the same result as before.

## Assumptions

- The times that a call stores with each part (#363) say when each side could be heard. A longer pause splits a turn into several parts: the caller's turn ends with the last one, and the answer starts with the agent's first one.
- Seconds have one decimal, and the words for a difference follow the Overview (#149).
- The pass rate stays the one that the page shows today.
- The tests of two runs can differ, because datasets and callers change. The lines show the runs as they were.
- #513 has merged.

### Out of scope

- Comparing single conversations (#172), a number for speech (#373), numbers of real calls (#148, #149), goals and alarms, and choosing another version to compare with.
