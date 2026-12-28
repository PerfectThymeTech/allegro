# Feature Specification: Console v2 · Quality: run a single case

**Feature Branch**: `copilot/feature-console-v2-run-single-case`

**Issue**: #368

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Quality: run a single case](https://github.com/PerfectThymeTech/allegro/issues/368): an editor changes the draft after a test case failed and wants to know if this one case works now, without running everything again.

Today a case runs only together with all others from the Quality page. The page of a dataset can't start anything.

```sdd-scope
{
  "repair": false,
  "expected": "Editors can run one text case of a dataset against their own draft or the live version and see in a dialog whether it passed, with the conversation and each judge's result, without changing the result on the Quality page",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new button and dialog on the Datasets page"},
    "intentChanged": {"value": "yes", "fact": "Runs on the Quality page always hold every case; now a run can hold one case that the editor chose"},
    "interaction": {"value": "yes", "fact": "Adds a button to each text case and the states of a single run to the existing conversation dialog"},
    "interface": {"value": "no", "fact": "The run uses the existing engine, start permit and scoring; no request between services changes"},
    "data": {"value": "yes", "fact": "A stored run gets a mark that sets a single case apart, and can then hold a draft's copy without being a Quality run"},
    "access": {"value": "yes", "fact": "The roles stay the same, but editors can start a new kind of run, and the owner rule for drafts from #169 has to cover it"},
    "security": {"value": "yes", "fact": "A frozen copy of a draft, used only by Quality runs and Test Lab until now, is also used by a run with a single case"},
    "privacy": {"value": "yes", "fact": "A conversation with an unpublished draft is stored with the name and ID of the editor who started it, as for a Quality run"},
    "breaking": {"value": "no", "fact": "Runs stored before stay readable and keep their form"},
    "destructive": {"value": "no", "fact": "Only the frozen copy made for the run is deleted when it ends"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing starts or is stored, and reverting the change removes the button"}
  }
}
```

Acceptance scenarios: new cases for one case on a draft and on the live version, passed and failed results, an error with a retry, closing the dialog, an unchanged gate, a second run, another person's draft and the tester role, listed under the user stories below.

Visual decision: a small button with the test icon in each text case of a dataset opens the existing conversation dialog with the case name as its title. From top to bottom: the choice between "Draft R14" and "Live R13" (without a draft just the name of the live version), the button that starts the run and names its target, then the state. After the run, "Passed", "Failed" or "No verdict" comes first with the tested target and the time, then the conversation, then each judge with its result and reason. Opened again, it shows the run that is going on or the last single result of this case in the same place. The case row shows no result. On a narrow screen everything is below each other.

Diagram decision: not required

The existing diagrams of the run engine and of Quality runs already show this path. Only their text changes.

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/471#issuecomment-8133569577). They aren't personal decisions of the maintainer.

- Q: Where does an editor find the result of a single run after closing the dialog? → A: **Run this case** on the same case shows the run that is going on or the editor's last single result, with its target and time, and offers to run it again. The case row shows nothing, so nobody takes it for the result of the Quality page (Q1, FR-006)
- Q: What does the dialog say when no judge that can block a release applies? → A: "No verdict", with the reason, the conversation and the results of the other judges. The dialog and the Quality page give the same answer about the same conversation (Q2, FR-009)

Settled after round 1:

- Q: Can single runs of others keep a run from being started? → A: Only through the limit for open runs that all runs share today. Single runs get no limit of their own beside "one per person" (FR-005, FR-012) (agent decision Q3)
- Q: On which target does **Retry** run when the dialog was closed after the error? → A: On the chosen one, which the button names. The choice stays while the dialog is open and starts with the draft each time it opens, as the issue asks (FR-002, FR-011) (agent decision Q4)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Check a fix in the draft (Priority: P1)

An editor runs one case against their draft and sees if it passes now.

**Why this priority**: This is the reason for the feature.

**Independent Test**: Run one case on a draft with stand-ins for the models, once with a passing and once with a failing judge, and read the dialog.

**Acceptance Scenarios**:

1. **Given** a text case and a draft, **When** the editor uses **Run this case**, **Then** a dialog opens with the case name, and the draft is chosen.
2. **Given** the run has started, **When** the editor looks at the dialog, **Then** it says that the case runs or, behind another run, that it waits, and updates without a reload.
3. **Given** the conversation ended and is scored, **When** the dialog updates, **Then** it shows "Passed" or "Failed", the conversation, and each judge with its result and reason.
4. **Given** an error, **When** the dialog updates, **Then** it says so without "Passed" or "Failed" and offers **Retry**.
5. **Given** a draft with problems, **When** the editor starts the run, **Then** it doesn't start, and the dialog lists what is wrong.
6. **Given** the case runs, **When** the editor closes the dialog, **Then** the run goes on, and **Run this case** on the same case shows it or its result, with target and time.
7. **Given** the conversation ended and no judge that can block a release applies, **When** the dialog updates, **Then** it shows "No verdict" with the reason, the conversation and the results of the other judges.

### User Story 2 - Compare with the live version (Priority: P2)

An editor runs the same case against the live version to see if the problem is new.

**Why this priority**: It explains a failure, but the check of the draft works without it.

**Independent Test**: Run one case on the live version, once with a draft and once without one.

**Acceptance Scenarios**:

1. **Given** a draft, **When** the editor chooses the live version and starts, **Then** the run tests the live version, and the dialog names it.
2. **Given** no draft, **When** the dialog opens, **Then** it names the live version and offers no choice.

### User Story 3 - Keep the Quality result and drafts safe (Priority: P1)

A single run changes nothing for anyone else.

**Why this priority**: A single passing case must never look like a passed gate.

**Independent Test**: Finish a Quality run, run one of its cases alone with the opposite result, and compare the Quality page before and after.

**Acceptance Scenarios**:

1. **Given** a finished Quality run, **When** a single case passes, fails or ends with an error, **Then** the gate, the pass rate and the last result of the dataset stay the same.
2. **Given** an editor's single run waits or is going on, **When** they start another one, also in a second window, **Then** it is refused with a clear message.
3. **Given** a tester, **When** they open a dataset, **Then** there is no **Run this case**, and the server refuses a start.
4. **Given** another person's draft, **When** an editor asks the server to run a case on it or to read such a run, **Then** it is refused, and the answer doesn't say whether it exists.

### Edge Cases

- An audio case, a case of an older dataset version or of an archived dataset has no button, and the server refuses it.
- The dataset was changed since the page was read: the run doesn't start, and the dialog says that the case has changed.
- The draft is changed or discarded during the run: the run still uses its frozen copy.
- The draft or the live version changed between opening the dialog and starting: the run doesn't start, and the dialog shows the target of now.
- Another version goes live during a run on the live version: the run stops, as today, and the dialog says why and offers **Retry**.
- A long run goes on: the single run waits for its turn, and the dialog says so.
- The draft has changed since the last single result: the dialog still shows the result and says that the draft has changed.
- The dataset has a new version: results of the version before aren't shown any more.
- The queue is full: the run is refused with the reason.
- The conversation ended, but scores are missing: the dialog says that scoring goes on and gives no answer yet.
- A judge that can block a release can't give a result: the answer is an error, unless another such judge failed the case. An advisory judge without a result is shown as an error and changes nothing.

## Requirements *(mandatory)*

### Functional Requirements

**Run**

- **FR-001 Button**: Editors have **Run this case** on every text case in the latest version of a dataset that isn't archived.
- **FR-002 Target**: With a draft, the dialog offers the editor's own draft and the live version, and starts with the draft each time it opens. Without one it names the live version. The server offers and accepts no other target.
- **FR-003 One case**: The run holds exactly this case of this dataset version, once, and goes through the same queue and scoring as every other run.
- **FR-004 Draft**: A run on a draft is checked, frozen, limited in its tools and recorded like a Quality run on a draft ([#169](https://github.com/PerfectThymeTech/allegro/issues/169), FR-005 to FR-007). The copy is deleted when the run ends, and after 24 hours at the latest.
- **FR-005 Second run**: While a person's single run waits or is going on, the server refuses another single run of the same person. Runs of others and the Quality page aren't refused because of it. The limit for all open runs stays as it is.
- **FR-006 Closing**: Closing the dialog doesn't end the run, and its result is kept. **Run this case** on the same case shows the editor's run that is going on, or else their last single result for this version of the dataset, with its target and time, and offers to run it again. If the draft has changed since, the dialog says so. The case row shows no result.
- **FR-007 Cancel**: While the run waits or is going on, the editor can cancel it, with the existing question.

**Result**

- **FR-008 States**: The dialog says whether the run waits, is going on, is being scored, passed, failed, has no verdict, was cancelled, stopped or had an error.
- **FR-009 Answer**: "Passed" and "Failed" follow the shared rules of the Quality page for one conversation: a judge that can block a release decides, and others are only shown. If none applies, the dialog says "No verdict" with the reason.
- **FR-010 Details**: The result shows the target, the conversation, and each judge with its result and reason.
- **FR-011 Errors**: An error is never shown as passed or failed. **Retry** starts a new run of the case on the chosen target, with its content of now, and names that target. While the dialog is open, this stays the target of the run that had the error.
- **FR-012 Quality stays**: A single run never counts for the gate, the pass rate, the last result of a dataset or the Simulated callers page, and never counts as the one long run that can be open at a time.

**Operation**

- **FR-013 Roles**: Only editors start and cancel single runs. The server refuses everyone else.
- **FR-014 Draft results**: Only the owner of a draft can read or cancel a single run on it. The one existing place that checks this for every page checks single runs too.
- **FR-015 No content in logs**: Logs, traces and audit records hold no configuration text, conversation text or reasons.
- **FR-016 Availability**: The button exists only in v2 and only with the evaluation setting. Without it nothing starts or is read.
- **FR-017 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. The button's name includes the case, focus returns to it when the dialog closes, and results never rely on color alone.
- **FR-018 Documentation**: The maintained documentation describes the single run and how it differs from a Quality run.

### Key Entities

- **Single run**: A run of the existing kind with one case. A mark sets it apart from Quality runs. It tests the live version or a frozen copy of the owner's draft.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: From a dataset case, an editor starts the run on their draft with two activations: open and start.
- **SC-002**: In every test, the Quality page shows exactly the same result before and after a single run.
- **SC-003**: No tested error, missing score or cancelled run is shown as passed or failed.
- **SC-004**: Every attempt to start without the editor role, to use, read or cancel a run on another person's draft, or to start a second single run is refused by the server.
- **SC-005**: Known test text from drafts, conversations and reasons appears in no log, trace or audit record.
- **SC-006**: One journey with the keyboard alone starts a run, closes and opens the dialog, and reads the result.

## Assumptions

- Cancel is part of the dialog, because the issue names it among the parts of #169 to use. Without it, a run that waits behind a long one would block the editor's next single run.
- "Earlier versions" in the issue's non-goals covers earlier revisions of the configuration and older versions of a dataset.
- A single run on the live version can be read like every other run on it: by editors and testers, for example as a conversation to try a judge on. The dialog shows only the editor's own runs.
- All datasets have the button, whatever they are used for.
- The live app has no drafts yet, so it offers only the live version. Everything about drafts is proven in the test host, as for #169.
- The evaluation setting stays off in every environment. Switching it on, how long conversations are kept, and the reviews this needs belong to [#273](https://github.com/PerfectThymeTech/allegro/issues/273).

### Out of scope

- Earlier versions, audio cases, several cases at once and changing the case in the dialog.
- A list of earlier single runs, and comparing two results ([#159](https://github.com/PerfectThymeTech/allegro/issues/159)).
