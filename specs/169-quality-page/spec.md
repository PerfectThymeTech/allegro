# Feature Specification: Console v2 · Quality: run everything and see if it passes

**Feature Branch**: `copilot/console-v2-quality-page`

**Issue**: #169

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Quality: run everything and see if it passes](https://github.com/PerfectThymeTech/allegro/issues/169): one click runs all test cases and simulated callers against the draft and answers one question: is it good enough to publish?

```sdd-scope
{
  "repair": false,
  "expected": "Editors can run all test cases and text callers against their own draft or the live version with one click, and see on the Quality page whether it passes the gate and which conversations failed",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers get a new page in the console"},
    "intentChanged": {"value": "yes", "fact": "Runs only test the live version today; now they can also test the editor's own draft, and one run answers whether it is good enough"},
    "interaction": {"value": "yes", "fact": "Adds the Quality page with its banner, dialog, progress, two source cards and failed conversations"},
    "interface": {"value": "yes", "fact": "The stored format of a run and the start permit are extended, so that a run can name a frozen copy; today a permit with both a run and a copy is refused"},
    "data": {"value": "yes", "fact": "Runs can store a draft's copy, its fingerprint and conversations with a draft"},
    "access": {"value": "yes", "fact": "The roles stay the same, but only the owner of a draft can read and cancel a run on it (Q1)"},
    "security": {"value": "yes", "fact": "A frozen copy, limited to one session and 15 minutes until now, is used by up to 200 conversations of one run, for at most 24 hours (Q4)"},
    "privacy": {"value": "yes", "fact": "Conversations with an unpublished draft are stored with the name and ID of the editor who started the run"},
    "breaking": {"value": "no", "fact": "Stored runs stay readable, and permits without a run and a copy together stay as they are"},
    "destructive": {"value": "no", "fact": "Only copies made for a run are deleted; drafts, revisions, runs and results stay"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing starts or is stored, and reverting the change removes the page"}
  }
}
```

Acceptance scenarios: new cases for a run with both kinds on a draft and on the live version, a changed draft, another person's draft, a second run, passed and failed results, cancelling, the 200 limit, roles and the missing setting, listed under the user stories below.

Visual decision: one page as in the issue's images, without the parts of other issues. At the top the gate banner: shield, "Draft R14 passes the gate" and one sentence, then **Pass rate**, **Judges below threshold** and **Last run**, and the run button. During a run the progress and **Cancel run** take the place of the numbers. Below it the two source cards side by side, Datasets and Simulated callers, each with "120 of 120 passed", a bar and its link. Below them the failed conversations as a list; each opens its transcript in a dialog, as on the Simulated callers page. On a narrow screen everything is below each other.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8128383535). They aren't personal decisions of the maintainer.

- Q: Who can see the result and the conversations of a run on a draft, and cancel that run? → A: Only the owner of the draft. The one place that reads a run checks it, so every page follows it (Q1, FR-017, FR-019).
- Q: May a Quality run wait or go on while there is another run with callers? → A: No. While a run with callers or a Quality run waits or goes on, no other one starts, and the page says which one is going on. The Simulated callers page still shows only its own runs, so its **Latest run** never becomes a Quality run (Q2, option B with this change, FR-008).
- Q: What should a run on a draft do when another version goes live before it ends? → A: It goes on with its frozen copy, and the result counts (Q3, FR-009).
- Q: How long may the frozen copy of a run exist? → A: Until the run ends, at most 24 hours. One fixed expiry in the storage does this even after a crash (Q4, FR-005).

Settled after round 1:

- Q: What does another editor learn while a run on someone's draft goes on? → A: Only that another Quality run is going on, so theirs can't start. Not whose it is, what it tests or how far it is, and no **Cancel run** (FR-008, FR-017) (agent decision Q5).
- Q: What does the page do without the evaluation setting? → A: It says that it isn't set up here, like the three other evaluation pages. It has no button and reads nothing (FR-021) (agent decision Q6).
- Q: Does the Conversations page still list the conversations of a run on a draft? → A: No, for nobody. Q1 gives them to the owner alone, and the owner reads them on the Quality page. Only the total above the list still counts them (FR-017) (agent decision Q7).
- Q: What happens to a conversation when the frozen copy can't be read? → A: Before its start it waits, as when the runtime is out of reach, and the run stops if none can start. While it goes on, it is an error (edge cases) (agent decision Q11).

The same comment moves the label of the publish button (formerly FR-023) to #465.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run everything (Priority: P1)

An editor runs all test cases and text callers against their draft with one click.

**Why this priority**: Without a run there is no answer.

**Independent Test**: Start a run on a draft with stand-ins for the models, change the draft, and follow the run to its end.

**Acceptance Scenarios**:

1. **Given** an editor with a draft, **When** they open the page, **Then** the button says "Run all on Draft R14". Without a draft it says "Run all on R13".
2. **Given** the button is used, **When** the dialog opens, **Then** it says how many conversations run and about how long that takes, and the run starts only after a confirmation.
3. **Given** a run on a draft, **When** the draft is changed or discarded, **Then** all conversations of the run still use the same frozen copy.
4. **Given** a draft with problems, **When** the editor starts the run, **Then** it doesn't start, and the page lists what is wrong.
5. **Given** more than 200 conversations or nothing to run, **When** the dialog opens, **Then** it says so and offers no start, and the server refuses the start too.
6. **Given** a Quality run or a run with callers waits or is going on, **When** someone starts another one on this page or on the Simulated callers page, **Then** it is refused, and the page says which one is going on.
7. **Given** another person's draft, **When** an editor asks the server to run it, **Then** it is refused, and the answer doesn't say whether that draft exists.

### User Story 2 - See if it passes (Priority: P1)

An editor sees at a glance whether their draft is good enough to publish. A tester sees the same for the live version.

**Why this priority**: This is the question the page answers.

**Independent Test**: Finish a run with one blocking judge below its threshold and one that only advises, and read the banner.

**Acceptance Scenarios**:

1. **Given** a finished run, **When** every judge that can block a release reached its threshold, **Then** the banner says "passes the gate", otherwise "fails the gate", with the pass rate, the number of judges below their threshold and the time.
2. **Given** a judge that can't block a release is below its threshold, **When** the result is shown, **Then** it doesn't change the answer.
3. **Given** a result for a draft, **When** the content of the draft has changed since, **Then** the banner says "Out of date".
4. **Given** no run, or a newest run that was cancelled, **When** someone opens the page, **Then** the banner says "Not run".
5. **Given** the two source cards, **When** someone reads them, **Then** each shows how many conversations passed and links to its page, or says that there is nothing to run.

### User Story 3 - Find out why (Priority: P1)

An editor opens the conversations that failed.

**Why this priority**: A "fails the gate" without a reason doesn't help anyone.

**Independent Test**: Finish a run with one failed case and one failed caller and open both.

**Acceptance Scenarios**:

1. **Given** failed conversations, **When** someone reads the list, **Then** each has its test case or caller, the judge and the reason, and opens the transcript with all results.
2. **Given** a conversation with an error, **When** the result is shown, **Then** it is counted as an error and never as passed.

### User Story 4 - Cancel a run (Priority: P2)

An editor stops a run that isn't needed any more.

**Why this priority**: A long run uses the shared places and causes cost.

**Independent Test**: Cancel a run while one conversation is finished, one is going on and one is waiting.

**Acceptance Scenarios**:

1. **Given** a run is going on, **When** someone looks at the banner, **Then** it shows the progress, for example "42 of 180 done", and updates without a reload.
2. **Given** a run is going on, **When** the editor chooses **Cancel run** and confirms, **Then** no further conversation starts and the banner says "Not run".
3. **Given** a tester, **When** they open the page, **Then** they can read the results of the live version but can't start or cancel, also not directly on the server.
4. **Given** a run on a draft, **When** anyone but the owner asks for the run, its result or its conversations, or cancels it, **Then** the answer is the same as for a run that doesn't exist.

### Edge Cases

- A dataset or caller changes or is archived during the run: the run keeps the versions it started with.
- A dataset for the quality gate is empty or has only audio cases: it is left out and named in the dialog, and the others still run.
- Another version goes live during a run on the live version: the run stops, as today, and the new version is "Not run".
- Another version goes live during a run on a draft: the run goes on, and its result counts.
- A run on a draft isn't through after 24 hours: it stops, and the banner says "Not run" with the reason.
- The draft is published or discarded: the page then shows the live version.
- The app restarts during the run: conversations that never started continue, and started ones are errors, as today.
- All conversations are done, but scores are missing: the banner says that scoring goes on and gives no answer yet.
- The frozen copy can't be read: a conversation that hasn't started waits, as when the runtime is out of reach, and if none can start the run stops. One that is going on is an error. None of them passes or uses the live version instead (agent decision Q11).
- No conversation has a judge that can block a release: the banner says "No verdict", not "passes the gate".

## Requirements *(mandatory)*

### Functional Requirements

**Run**

- **FR-001 Target**: The button runs against the editor's own draft, or against the live version when they have none, and names it. The server offers and accepts no other target.
- **FR-002 What runs**: The current version of every dataset meant for the quality gate, with its text cases, and every text caller once. Archived ones are left out.
- **FR-003 Dialog**: Before the start, a dialog says how many conversations run, about how long they take and what is left out. The run starts only after a confirmation. If the number changed since, it doesn't start and the dialog shows the new one.
- **FR-004 Limit**: With more than 200 conversations or with nothing to run, no run starts, and the dialog says why. The server checks the same.
- **FR-005 Frozen copy**: A run on a draft checks it with the rules of a publish, as the Test Lab does, and freezes one copy. All conversations of the run use this copy, and only they can. It can't be published. It is deleted when the run ends and expires after 24 hours at the latest, also after a crash. A run that isn't through by then stops.
- **FR-006 Tools**: A run on a draft uses a tool only if the live version allows it too, as in the Test Lab. When the draft allows more, the dialog names these tools.
- **FR-007 Audit**: The start of a run on a draft is recorded with the person, the copy, the time and the outcome, before anything starts. If that isn't possible, the run doesn't start.
- **FR-008 Second run**: While a Quality run or a run with callers waits or is going on, no other one starts, whoever started it, and the page says which one it is. The Simulated callers page shows only its own runs, also as **Latest run**, and the Quality page shows only Quality runs.
- **FR-009 Live version changes**: A run on the live version stops when another one goes live, as today. A run on a draft goes on with its frozen copy, and its result counts.
- **FR-010 Progress and cancel**: During a run the banner shows how many conversations are done, updates every few seconds and offers **Cancel run** with a confirmation. The run goes on without the page. Waiting conversations never start after a cancel, and running ones end after their current turn.

**Result**

- **FR-011 Answer**: A finished run passes when every judge that can block a release reached its threshold. Other judges never change this. Errors never count as passed. The rules are those of [#167](https://github.com/PerfectThymeTech/allegro/issues/167), decided in one place for both pages, with "No verdict" when no such judge counted a conversation.
- **FR-012 Banner**: It names the draft or version and says "passes the gate" or "fails the gate", with the share of conversations that passed, the number of blocking judges below their threshold and the time the run ended.
- **FR-013 Newest run**: The banner shows the newest run for the target. "Out of date" when the draft's content isn't what was tested. "Not run" when there is none, or when it was cancelled or stopped before its end, with the reason.
- **FR-014 Same content**: Content is the same when its fingerprint is the same. A draft that was changed and changed back isn't out of date.
- **FR-015 Source cards**: Datasets and Simulated callers each show how many of their conversations passed in that run and link to their page. With nothing to run, the card says so.
- **FR-016 Failed conversations**: The list has the test case or caller, the judge and the reason. Each entry opens the transcript with the results of all judges. Errors are shown apart from failures.
- **FR-017 Draft results**: Only the owner of a draft can read a run on it, its result and its conversations, and cancel it. An editor who can't start because of such a run learns only that another Quality run is going on. One place on the server checks this for every page that reads a run, the Judges page included. The Conversations page reads other records, so it leaves these conversations out, also when someone asks for one by its ID. For everyone else the page shows the live version.
- **FR-018 States**: Loading, slow and failed requests each have a message and a next step.

**Operation**

- **FR-019 Roles**: Editors start runs, and cancel runs on the live version. Editors and testers read results of the live version. For runs on a draft FR-017 applies too. Everyone else is refused on the server.
- **FR-020 No content in logs**: Logs, traces and audit records hold no configuration text, conversation text or reasons.
- **FR-021 Availability**: The page exists only in v2 and works only with the evaluation setting. Without it the page says that it isn't set up here, like the Datasets, Judges and Simulated callers pages, and nothing starts or is read.
- **FR-022 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. Results never rely on color alone.
- **FR-024 Documentation**: The maintained documentation describes the page, a run on a draft and what counts as passed, with a diagram.

### Key Entities

- **Quality run**: A run of the existing kind with cases and callers together. It has a mark that sets it apart from runs of the Simulated callers page, tests the live version or a frozen copy, and keeps the fingerprint of what it tested.
- **Frozen copy of a run**: The unchanging copy of one draft for the conversations of one run. It is gone when the run ends, after 24 hours at the latest.
- **Gate result**: What the page says about the target: passes, fails, no verdict, out of date or not run.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor starts everything against their draft with one click and one confirmation.
- **SC-002**: In every test, each conversation of a run on a draft uses the same content, also when the draft changes during the run.
- **SC-003**: The Quality page and the shared rules give the same answer for every tested run, and no error is counted as passed.
- **SC-004**: Every attempt to run another person's draft, to read or cancel a run on it, to use a run's copy outside that run or after its end, or to start or cancel without the editor role is refused.
- **SC-005**: From the page, the transcript of a failed conversation opens with one step.
- **SC-006**: Known test text from drafts, conversations and reasons appears in no log, trace or audit record.
- **SC-007**: One journey with the keyboard alone starts a run, reads the result and opens a failed conversation.

## Assumptions

- "Draft R14" means the number the draft would get if it were published now, as in the Test Lab.
- [#167](https://github.com/PerfectThymeTech/allegro/issues/167) is merged before the first code change. If its rules change in review, this spec follows them.
- The live app has no drafts yet, as [#347](https://github.com/PerfectThymeTech/allegro/issues/347) decided. Until it gets them, the page there offers the live version only, as Test Lab does. Everything about drafts is proven in the test host.
- A stopped run has no complete result, so it counts like a cancelled one.
- The three conversations at a time and the queue of the engine stay as they are.
- The evaluation setting stays off in every environment. Switching it on and how long conversations are kept belong to #273.

### Out of scope

- The result on Releases, Datasets and the Overview, the check on publishing, the label of the publish button and the notification (#465).
- Running a single case again (#368), audio cases (#318, #356) and voice callers (#363).
- Numbers over time and the table of judges (#172, #374), costs, comparing with an earlier revision, and a percentage in the navigation.
