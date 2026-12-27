# Feature Specification: Console v2 - Save test cases from Test Lab and conversations

**Feature Branch**: `copilot/feature-save-test-cases`

**Issue**: #158 · Parent #176 · Depends on #346, #143 and #130

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add **Save to dataset** in Test Lab and **Turn into test case** in the detail of a
conversation, so that real use becomes test cases without typing them again.

**Observed behavior**: A test session or conversation that showed a problem has to be typed
again on the Datasets page to become a test case.

**Expected behavior**: An editor saves it as a test case from the place where the problem was
seen, after checking what is saved.

```sdd-scope
{
  "repair": false,
  "expected": "Editors save the caller's turns of a test session, or a recorded conversation with turns they write themselves, as a text case in a dataset, after confirming that it contains no real personal data.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new button in Test Lab and one in the conversation detail, both with a dialog"},
    "intentChanged": {"value": "yes", "fact": "Until now cases are only typed or imported on the Datasets page"},
    "interaction": {"value": "yes", "fact": "Two buttons, one shared dialog and a new heading of the conversation detail"},
    "interface": {"value": "no", "fact": "Issue #158 rules out a new endpoint and a new field; the save of #119 is used as it is"},
    "data": {"value": "no", "fact": "Cases and datasets keep the format, limits and versions of #119; the first save creates one ordinary dataset"},
    "access": {"value": "no", "fact": "Editors can already add cases and testers can't; the same role check on the server applies"},
    "security": {"value": "no", "fact": "No new endpoint, role or credential; the turns use the page's existing connection and the checks of the existing save"},
    "privacy": {"value": "yes", "fact": "What a person said or typed in a test session is copied into a dataset, where it lasts and everyone who can read datasets can read it"},
    "breaking": {"value": "no", "fact": "Test Lab, conversations and datasets keep working as before, and the default console is unchanged"},
    "destructive": {"value": "no", "fact": "A save adds a version and keeps all earlier ones"},
    "irreversible": {"value": "no", "fact": "A case can be removed in a later version and the change can be reverted; earlier versions keep the text, as for every dataset"}
  }
}
```

Acceptance scenarios: US1 1-6, US2 1-4 and US3 1-7 below are new cases.

Visual decision: the issue's images. In Test Lab, **Save to dataset** stands between the voice choice and **New session**. In the conversation detail, **Turn into test case** stands left of **Copy id**. One dialog reads from top to bottom: where the case comes from, the caller's turns, what is expected, the dataset, who will see it with the confirmation, then the actions. At a glance, a reader sees the turns that will be saved.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

[Answers P158-C1](https://github.com/PerfectThymeTech/allegro/pull/451#issuecomment-8122433313),
decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
They were posted from @marvinbuss's account and are not his personal decisions.

- Q1: Which expected agent do both dialogs start with? → B: "Any agent". The agent that answered
  last is named next to the field. (FR-005)
- Q2: How do a case's name and scenario get filled? → A: the editor enters both. They start
  empty, and known scenarios are suggested as on the Datasets page. (FR-004)
- Q3: May the independent privacy and security review wait until the evaluation setting is first
  switched on? → A: yes, it moves to #273 and must be finished before that. (FR-007)
- Q: What does the dialog of a conversation say about the words? → They aren't in its record. The
  runtime keeps the history of a text conversation for a short time, so "never stored" would be
  wrong there. (FR-003) (agent decision Q6)
- Q: Which agent does the dialog of a conversation name? → The last one in its record, called "Last
  agent". The record doesn't say whether that agent still answered. (FR-005) (agent decision Q7)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Save a test session (Priority: P1)

As an editor, I save the test session I just had as a test case and correct its turns first.

**Why this priority**: The turns are already there, so this saves the most typing.

**Independent Test**: Have a test session, save it, and find the case in the dataset.

**Acceptance Scenarios**:

1. **Given** a test session with typed and spoken turns, **When** an editor chooses **Save to
   dataset**, **Then** the dialog shows all the caller's turns in order, spoken ones as the text
   that was understood. The expected agent is "Any agent" with the last answering agent named
   next to it, and the expected outcome, the name and the scenario are empty.
2. **Given** the open dialog, **When** the editor changes one turn and removes another, **Then**
   the saved case has exactly the remaining turns as shown.
3. **Given** a session without a caller turn, **Then** the button is off and says why.
4. **Given** replies, handovers and tool results in the session, **When** it is saved, **Then**
   none of them is part of the case.
5. **Given** the open dialog, **When** the session goes on or ends, **Then** the dialog keeps
   the turns it was opened with and the editor's changes.
6. **Given** a person without the editor role, or no evaluation setting, **Then** the button is
   missing.

---

### User Story 2 - Turn a conversation into a test case (Priority: P2)

As an editor, I turn a conversation that went wrong into a test case. I write the caller's words
myself, because they aren't in its record.

**Why this priority**: It needs more typing than a test session, but covers real use.

**Independent Test**: Select a recorded conversation, write its turns, save, and find the case.

**Acceptance Scenarios**:

1. **Given** a conversation in the detail panel, **When** an editor chooses **Turn into test
   case**, **Then** the dialog shows its agents, tools and outcome, says that the words weren't
   stored in the record, and has room for the caller's turns. It names the last agent of the record
   next to the expected agent.
2. **Given** the open dialog, **When** the editor adds, changes and removes turns, **Then** the
   saved case has exactly the turns as shown, and the agents, tools and recorded outcome aren't
   saved with it.
3. **Given** a person without the editor role, or no evaluation setting, **Then** the button is
   missing.
4. **Given** any conversation in the panel, **Then** its heading contains no time, and the line
   below names the time zone, the start and the duration.

---

### User Story 3 - Save safely (Priority: P1)

As an editor, I know where the case goes and who will read it, and I lose nothing if saving fails.

**Why this priority**: Both dialogs depend on it, and a wrong save would spread personal data.

**Independent Test**: Save while another person changes the dataset, and save without confirming.

**Acceptance Scenarios**:

1. **Given** no dataset "Test Lab saves", **When** the first case is saved to it, **Then** it is
   created with this case.
2. **Given** two editors who make the first save at the same time, **Then** there is one dataset
   "Test Lab saves" with both cases.
3. **Given** someone else changed the chosen dataset while the dialog was open, **When** the
   editor saves, **Then** the new version has both changes.
4. **Given** the editor hasn't confirmed that the case contains no real personal data, **When**
   they save, **Then** nothing is saved and the dialog asks for it.
5. **Given** a missing turn, outcome, name or scenario, a full dataset or an error, **When** the editor saves,
   **Then** the dialog says so and keeps everything that was entered.
6. **Given** a successful save, **Then** the page says so and links to the dataset.
7. **Given** a person without the editor role who sends a save anyway, or an editor who lost the
   role, **Then** the server refuses it and nothing is saved.

### Edge Cases

- It is unclear whether a save arrived: the dialog says so. Trying again finds the saved case and
  doesn't add it twice.
- No agent answered yet: the dialog names none next to the expected agent.
- The caller said several things before an answer: all of it is kept.
- A session has more turns, or a longer turn, than a case may have: the dialog says so at the
  turns, and nothing is cut off silently.
- The name of the case exists in the dataset, also because someone else just added it: the dialog
  asks for another name.
- The chosen dataset was archived in the meantime: the dialog says so and lets the editor choose
  another one.
- A text looks like a credential: the save is refused as on the Datasets page.
- The conversation is still running: its flow so far is shown.
- The list of datasets or agents can't be read: the dialog says so and offers to try again.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Test Lab MUST offer editors **Save to dataset**. Without a caller turn it MUST be
  off and say why.
- **FR-002**: Its dialog MUST start with all the caller's turns of the session shown on the page,
  in order, which the editor can change and remove.
- **FR-003**: The conversation detail MUST offer editors **Turn into test case**. Its dialog MUST
  show the agents, tools and outcome of the loaded record, say that the words weren't stored in it, and
  let the editor add, change and remove turns.
- **FR-004**: Both dialogs MUST let the editor enter everything a case needs: turns, expected
  agent, expected outcome, name and scenario. Name and scenario MUST start empty, and known
  scenarios MUST be suggested, as on the Datasets page.
- **FR-005**: Both dialogs MUST start with "Any agent", which checks no agent, and name next
  to the field the agent that answered last, or the last agent in the record of a conversation. The
  editor can choose another agent.
- **FR-006**: Both dialogs MUST let the editor pick a dataset and start with "Test Lab saves",
  which the first save creates as a dataset from chats for exploratory use. Simultaneous first
  saves MUST end in one dataset with all cases.
- **FR-007**: Both dialogs MUST say that everyone who can read datasets will see the case. They
  MUST NOT save until the editor confirms that it contains no real personal data.
- **FR-008**: A save MUST add the case to the latest version of the dataset and keep changes that
  others made meanwhile. Trying again after an unclear save MUST NOT add the case twice.
- **FR-009**: After a refusal or an error, the dialog MUST say what is wrong and keep what was
  entered. After a save, the page MUST link to the dataset.
- **FR-010**: Only the caller's turns and what the editor entered MUST be saved, as a text case.
- **FR-011**: The text of a case MUST NOT appear in logs or audit records.
- **FR-012**: Both buttons MUST be missing without the editor role, without the evaluation
  setting and outside Console v2. The server MUST refuse a save by anyone who isn't an editor.
- **FR-013**: The heading of the conversation detail MUST contain no time. The line below MUST
  name the time zone, the start and the duration.
- **FR-014**: Buttons and dialog MUST work with the keyboard, in both themes and on a narrow
  screen.

### Key Entities

- **Test case**: the caller's turns with the expected agent and outcome, a name and a scenario.
- **"Test Lab saves"**: an ordinary dataset that the first save from either place creates.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor saves a test session without typing any of its turns again.
- **SC-002**: When two editors save at the same time, both cases are in the dataset, every time.
- **SC-003**: No save without the confirmation or the editor role succeeds.
- **SC-004**: No log or audit record of a save contains text of the case.

## Assumptions

- A session can be saved while it runs or after it ended, until a new session replaces it.
- The expected outcome starts empty. The recorded outcome says what happened, not what should
  have happened.
- Datasets can't be renamed or archived on the Datasets page (#130 left that out), so "Test Lab
  saves" keeps its name and stays available.
- Another dataset that someone named "Test Lab saves" by hand is an ordinary choice in the list.
- The heading of the conversation detail is "Conversation"; its channel stays next to it.
- Merging activates nothing. #297 covers the v2 shell and #273 the evaluation setting. The
  independent privacy and security review of this feature must be finished before that setting is
  first switched on. #273 lists it, and @marvinbuss is responsible for it.

## Scope

- **Out**: saving audio (#318), a simulated caller that plays the conversation (#160), running
  the case (#368), and saving by testers who aren't editors.
- #159 changes Test Lab at the same time, so changes to its files stay small.
