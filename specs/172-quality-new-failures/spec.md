# Feature Specification: Console v2 · Quality: what got worse in your draft

**Feature Branch**: `copilot/feature-console-v2-quality-update`

**Issue**: #172

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Quality: what got worse in your draft](https://github.com/PerfectThymeTech/allegro/issues/172): the Quality page lists the failed conversations of the last run, but doesn't say whether a failure is new in the draft or also happens on the live version.

Today an editor has to test both and compare by hand.

```sdd-scope
{
  "repair": false,
  "expected": "On the Quality page, each failed conversation of a draft says whether it is new in the draft, also fails live or wasn't compared, new failures come first, the live version's pass rate is shown beside the draft's, an editor with a draft can choose whether the page shows and runs the draft or the live version, and the dialog of a failed conversation shows what was expected and links to its dataset or caller",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see new labels, another order and a second pass rate on the Quality page"},
    "intentChanged": {"value": "yes", "fact": "The page shows the result of one run today; now it also compares it with a run of the live version"},
    "interaction": {"value": "yes", "fact": "Adds the choice between draft and live version, a label to each failed conversation, a sentence about the comparison, and the expected outcome with a link to the dialog"},
    "interface": {"value": "no", "fact": "No route, setting or request between services changes"},
    "data": {"value": "no", "fact": "The comparison is worked out from two stored runs, and nothing new is stored"},
    "access": {"value": "no", "fact": "Editors may already run everything on the live version when they have no draft, and editors and testers may already read those runs; now a draft no longer hides that choice. No role gets more, and drafts stay with their owner"},
    "security": {"value": "no", "fact": "The only new input is the wish for the draft or the live version; the server finds the target itself and checks role and target at the start as today"},
    "privacy": {"value": "no", "fact": "Shows only stored results and dataset content that the same people can open today, and logs none of it"},
    "breaking": {"value": "no", "fact": "Stored runs keep their form, and without a run of the live version the list stays as it is"},
    "destructive": {"value": "no", "fact": "The comparison only reads"},
    "irreversible": {"value": "no", "fact": "Nothing is stored, so reverting the change restores today's page"}
  }
}
```

Acceptance scenarios: new cases for new, old and not compared failures, their order, the live pass rate, a missing live run, the live version itself, the choice between draft and live version, and the dialog for a case and a caller, listed under the user stories below.

Visual decision: today's list and dialog stay. An editor with a draft gets the same choice as in **Run this case**, "Draft R14" or "Live R13", above the run button. Each row of a draft's failed conversations gets one small label: "New in your draft" stands out, "Not compared" and "Also fails live" are neutral. The live version's pass rate and the time of its test are next to the draft's numbers at the top. Without a run to compare with, one sentence above the list replaces the labels. In the dialog, the expected outcome and the link are above the conversation. On a narrow screen the label moves below the name. The table in the issue's image shows only the idea.

Diagram decision: not required

The page reads one more stored run through the path that the existing diagrams show.

## Clarifications

### Session 2026-12-28

Copilot decided the answer to Q1 in the maintainer's local Allegro Project, under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). His account
posted it in [this comment](https://github.com/PerfectThymeTech/allegro/pull/475#issuecomment-8137325301). It isn't a
personal decision of the maintainer.

- Q: How does an editor who has a draft test the live version, so that there is something to compare with? → A: The Quality page gets the same choice as **Run this case**, "Draft R14" or "Live R13". It decides whose result the page shows and what the button runs. The page starts with the draft each time it opens. Without a draft there is no choice. (Q1, FR-007, FR-008)
- Q: Does the sentence about the comparison also show when no conversation failed? → A: No. It belongs to the list of failures, and without a failure there is nothing to compare. (agent decision Q2)
- Q: Can the editor choose while a run goes on? → A: No. As in **Run this case**, the choice comes back when the run has ended. (agent decision Q3)
- Q: Do failures get labels while the draft's run is still being scored? → A: Yes, as soon as the list shows them. The live version's numbers wait until the draft has its own. (agent decision Q4)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what my change broke (Priority: P1)

An editor changes a prompt, runs everything and sees first what fails now and passed on the live version.

**Why this priority**: This is the reason for the feature.

**Independent Test**: Store a finished run of a draft and one of the live version with stand-ins for the models, open the Quality page and read the labels, their order and the numbers.

**Acceptance Scenarios**:

1. **Given** a finished run of the draft and one of the current live version, **When** the editor opens the page, **Then** a failed conversation says "New in your draft" if the same judge passed it there, and "Also fails live" if that judge failed it there.
2. **Given** both runs, **When** the case or caller wasn't in the live run, had another version, was judged by another version of the judge or got no clear result there, **Then** it says "Not compared".
3. **Given** failures of all three kinds, **When** the editor reads the list, **Then** new failures come first, then those not compared, then those that also fail live.
4. **Given** both runs, **When** the editor reads the numbers at the top, **Then** they also show the pass rate of the live version and when it was tested.

### User Story 2 - Get the comparison (Priority: P2)

An editor whose live version wasn't tested yet learns how to get the comparison, and gets it on the same page.

**Why this priority**: After each publication there is a new live version without a run, so the comparison starts empty.

**Independent Test**: Open the page with a finished run of a draft, first without and then with a finished run of the live version.

**Acceptance Scenarios**:

1. **Given** no finished run of the current live version, **When** the editor opens the page, **Then** the list is as today, without labels, and one sentence says to choose the live version and run everything once.
2. **Given** an editor with a draft, **When** they choose the live version, **Then** the page shows its result and the button runs everything on it.
3. **Given** that run has finished, **When** the editor chooses the draft again, **Then** its result is compared.
4. **Given** the page shows the live version itself, **When** an editor or a tester reads it, **Then** nothing is compared, and there is no such sentence.

### User Story 3 - Understand one failure (Priority: P2)

An editor opens a failed conversation and sees what was expected and where the case comes from.

**Why this priority**: It saves a search, but the comparison works without it.

**Independent Test**: Open one failed dataset case and one failed simulated caller from the list and follow both links.

**Acceptance Scenarios**:

1. **Given** a failed conversation from a dataset, **When** it is opened, **Then** the dialog also shows what was expected and a link to the dataset.
2. **Given** a failed conversation with a simulated caller, **When** it is opened, **Then** the dialog has a link to the caller.

### Edge Cases

- A conversation that ended with an error in the live run is "Not compared". One that ended with an error in the draft's run isn't in the list of failures, as today.
- Several judges failed the conversation: only the judge that the row names is compared.
- The newest run of the live version is going on, was cancelled or stopped: the newest finished one before it is used.
- The live run has ended but isn't fully scored: there are no labels yet, and the sentence says that the comparison follows when it is scored.
- The draft's run has ended but isn't fully scored: the failures found so far have their labels, and the numbers of both follow when it is scored.
- The live run can't be read: the page works as without a live run.
- Another version goes live: only runs of the new version count from then on.
- The draft has changed since its run: the labels stay, and the page says as today that the result is of an earlier state of the draft.
- The draft is gone while the page is open: the page shows the live version without a choice, as today.
- The draft or the live version changes between the choice and the start: nothing starts, and the page shows what is there now, as today.
- The answer for the earlier choice arrives late: it is never shown under the other name.
- A run goes on: there is nothing to choose until it has ended.
- The two runs hold different cases: each pass rate covers its own run.
- The dataset has changed since the run: the dialog shows what was expected in the tested version.

## Requirements *(mandatory)*

### Functional Requirements

**Comparison**

- **FR-001 Live side**: The result of a draft is compared with the newest finished Quality run of the version that is live now, whoever started it. Runs with a single case or of the Simulated callers page don't count.
- **FR-002 Same conversation**: Two conversations are the same if they come from the same case in the same version of the same dataset, or from the same version of the same caller. Contents aren't compared.
- **FR-003 Label**: Each failed conversation of the draft has exactly one label. It depends on the judge that the row names, in the same version: "New in your draft" if that judge passed the same conversation in the live run, "Also fails live" if it failed it there, and "Not compared" in every other case, including an error.
- **FR-004 Order**: New failures come first, then those not compared, then those that also fail live. Within each group today's order stays. The short list and **Show all** follow this order.
- **FR-005 Live numbers**: With both runs fully scored, the numbers at the top also show the pass rate of the live version, counted by the same rules, and when it was tested.
- **FR-006 No live run**: Without a finished run that can be read, the list has no labels and keeps today's order. If a conversation failed, one sentence says how to get the comparison: choose the live version and run everything once.
- **FR-007 Live version**: When the page shows the live version, nothing is compared.
- **FR-008 Choice**: An editor with a draft chooses between it and the live version. The choice decides whose result the page shows and what the button runs. It is the control of **Run this case**, starts with the draft each time the page opens, and isn't there without a draft or for a tester. The server checks the chosen target at the start as today.

**Dialog**

- **FR-009 Expected**: The dialog of a failed conversation from a dataset shows the expected outcome, and the expected agent if the case names one, from the tested version of the dataset, with a link to the dataset.
- **FR-010 Caller**: The dialog of a failed conversation with a simulated caller has a link to the caller.
- **FR-011 Other pages**: The lists and dialogs of the Simulated callers page and of single runs stay as they are.

**Operation**

- **FR-012 Reading**: The live run is read once for each pair of the shown result and the live version, not again on every update. It is read again only while there is no finished run or while that run is still being scored. If reading fails, the rest of the page still works.
- **FR-013 Availability**: All of this exists only in v2 and only with the evaluation setting. It adds no route or setting and stores nothing.
- **FR-014 No content in logs**: Logs, traces and audit records hold no conversation text, expected outcomes or reasons.
- **FR-015 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. The labels are text and never rely on color alone.
- **FR-016 Documentation**: The maintained documentation describes what is compared and when.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With both runs, an editor sees the first new failure on opening the page, without another activation.
- **SC-002**: In every tested combination of the two results, each failed conversation has the one label that FR-003 names.
- **SC-003**: No tested error, missing score or other version is shown as "New in your draft" or "Also fails live".
- **SC-004**: Without a live run, or when it can't be read, the list is exactly today's list plus one sentence.
- **SC-005**: One journey with the keyboard alone uses the choice, reads the labels, opens a failure and reaches its link, in both themes.
- **SC-006**: An editor with a draft gets from the sentence to a compared result without leaving the page.

## Assumptions

- "The same case ID" in the issue means the place of the case in one version of a dataset. A version never changes, so the place identifies the case.
- A dataset case and its expected outcome can already be read by everyone who can read the Quality page.
- The live app has no drafts yet. The comparison is proven in the test host, as for [#169](https://github.com/PerfectThymeTech/allegro/issues/169).
- The parts of [#368](https://github.com/PerfectThymeTech/allegro/issues/368) that this page shares are in the branch before the first code change.
- The evaluation setting stays off in every environment. Switching it on belongs to [#273](https://github.com/PerfectThymeTech/allegro/issues/273).

### Out of scope

- A table, a new panel or a card for the judges.
- Comparing with an older version, and choosing what to compare with.
- Number cards and trends ([#374](https://github.com/PerfectThymeTech/allegro/issues/374)), and checks by other people ([#157](https://github.com/PerfectThymeTech/allegro/issues/157), [#175](https://github.com/PerfectThymeTech/allegro/issues/175)).
