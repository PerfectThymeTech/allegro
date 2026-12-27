# Feature Specification: Console v2 · Simulated callers: runs and results

**Feature Branch**: `copilot/add-simulated-callers-runs`

**Issue**: #167

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Simulated callers: runs and results](https://github.com/PerfectThymeTech/allegro/issues/167): an editor starts all text callers together, follows the progress and sees at a glance what doesn't work.

```sdd-scope
{
  "repair": false,
  "expected": "Editors can start and cancel a run of all text callers against the live version, and editors and testers can follow its progress and read which conversations, judges and callers passed or failed",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see two new cards and a result for each caller on the Simulated callers page"},
    "intentChanged": {"value": "yes", "fact": "Callers can only be tried one at a time and without scores today; now all of them run together and are scored"},
    "interaction": {"value": "yes", "fact": "Adds starting and cancelling a run, its progress, the latest result, failed conversations and results in the list"},
    "interface": {"value": "yes", "fact": "The stored format of a run and what is sent to the judges are extended, so that a caller can be an item of a run"},
    "data": {"value": "yes", "fact": "Runs store callers as items, with both sides of each conversation and its results"},
    "access": {"value": "no", "fact": "The editor and tester roles and the app's existing sign-in to the runtime apply; no role or grant is added"},
    "security": {"value": "yes", "fact": "The judges now also read conversations that a model wrote as the caller, and one click can start up to 200 of them"},
    "privacy": {"value": "yes", "fact": "More conversation text is stored, with the name and ID of the editor who started the run"},
    "breaking": {"value": "no", "fact": "Stored runs, tries, callers and judges stay readable, and existing pages keep working"},
    "destructive": {"value": "no", "fact": "Runs and results are only added; nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing starts or is stored, and reverting the change removes the cards"}
  }
}
```

Acceptance scenarios: new cases for starting, progress, cancelling, passed and failed conversations, thresholds, errors, the 200 limit, the callers list, roles and the missing setting, listed under the user stories below.

Visual decision: two cards on the Simulated callers page, as in the issue's images without the parts of other issues (choice of target, voice variation, cost, rating and the link to Quality). The **Run** card has the number of conversations for each caller, the total and the button, and during a run the progress and **Cancel run**. The **Latest run** card shows the verdict and "23 of 24 passed" first, then the judges with their bars, then the failed conversations. A failed conversation opens its transcript with all results in a dialog, so the place on the page is kept. On a narrow screen the cards are below each other.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply the recommended option, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8125723076). They aren't personal decisions of the maintainer.

- Q: What should a conversation count as when none of its caller's judges can block a release? → A: It has no verdict and is counted separately. If this is true for all of them, the run says "No verdict" (Q1, FR-010, FR-013).
- Q: Should errors lower a judge's pass rate, and with it the verdict? → A: Yes, an error counts as not passed in the pass rate. The number of errors stands beside it (Q2, FR-012, FR-013).
- Q: What should "Latest run" and the callers list show after a run was cancelled or stopped early? → A: That run, marked as cancelled or stopped, with its finished results and without "Passed" or "Failed" (Q3, FR-015, FR-016).

Settled after round 1:

- Q: For which judges does a conversation that broke count as an error? → A: For every judge of its caller that applies to callers, because none could score it (FR-012) (agent decision Q4).
- Q: What does **Latest run** show while a new run goes on? → A: The run before it, until the new one has ended. The **Run** card shows the new one (FR-015) (agent decision Q5).
- Q: Which conversations does "23 of 24 passed" count? → A: All that ended, with errors and those without a verdict. Cancelled ones are named beside it (FR-015, FR-016) (agent decision Q6).
- Q: Can **Try it** on the Judges page use conversations of callers? → A: No, it stays with dataset conversations, as today (out of scope) (agent decision Q7).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run all callers (Priority: P1)

An editor starts all text callers with one click and sees how far they are.

**Why this priority**: Without a run there is no result to read.

**Independent Test**: Start a run with stand-ins for the models and follow it to its end.

**Acceptance Scenarios**:

1. **Given** text callers, **When** an editor chooses 1 to 10 conversations for each caller and starts the run, **Then** every text caller has that many conversations with the live version.
2. **Given** a run is going on, **When** someone looks at the card, **Then** it shows the progress, for example "12 of 24 done", and updates without a reload.
3. **Given** voice callers, **When** the editor looks at the card, **Then** it says how many are left out.
4. **Given** more than 200 conversations, **When** the editor looks at the card, **Then** it says so before the start, and the server refuses the start too.
5. **Given** a tester, **When** they open the page, **Then** they can follow the run but can't start or cancel it.

### User Story 2 - Read the latest result (Priority: P1)

An editor or tester sees whether the callers passed, which didn't, and why.

**Why this priority**: The result is the reason for running the callers.

**Independent Test**: Finish a run with one failed conversation and read it as a tester.

**Acceptance Scenarios**:

1. **Given** a finished run, **When** someone opens the page, **Then** **Latest run** shows its number, the version it tested, the time and how many conversations passed.
2. **Given** a conversation, **When** every judge of its caller that can block a release passed it, **Then** it counts as passed. When one of them failed it or was unsure, it counts as failed. Without such a judge it has no verdict and is counted separately.
3. **Given** a conversation with an error, **When** the result is shown, **Then** it is counted separately and never as passed.
4. **Given** the judges of the run, **When** someone reads the card, **Then** each judge has a row with its pass rate and its number of errors, and with its threshold when it can block a release.
5. **Given** a judge that can block a release is below its threshold, **When** the run has finished, **Then** it says "Failed", otherwise "Passed", or "No verdict" when no conversation has such a judge, with the note that this is only about the callers and the release gate is on the Quality page.
6. **Given** failed conversations, **When** someone reads the card, **Then** up to three are shown with the judge's reason, and each opens the transcript with all results.
7. **Given** the callers list, **When** a run has finished, **Then** each caller shows its result in that run, for example "3 of 4".

### User Story 3 - Cancel a run (Priority: P2)

An editor stops a run that isn't needed any more.

**Why this priority**: A long run uses the shared places and causes cost.

**Independent Test**: Cancel a run while one conversation is finished, one is going on and one is waiting.

**Acceptance Scenarios**:

1. **Given** a run is going on, **When** the editor chooses **Cancel run** and confirms, **Then** no further conversation starts, and what has finished stays with its results. The run says "Cancelled", without "Passed" or "Failed".
2. **Given** the confirmation, **When** the editor closes it, **Then** the run goes on.

### Edge Cases

- No text caller exists: the run can't be started, and the page offers to add one.
- No run yet, a slow request or an error: the page says so and offers the next step.
- Another run or a try uses the places: the run waits, and the card says so. When five runs already wait, the start is refused.
- Another version goes live during the run: the run says "Stopped" and why, with its finished results and without a verdict.
- The app restarts during the run: conversations that never started continue, and started ones are errors. Nothing is repeated.
- A caller or judge is changed or archived during the run: the run keeps the versions it started with.
- A caller is added after the run: the list says that it has no result yet.
- All conversations are done, but scores are missing: the card says that scoring goes on and shows no verdict yet.
- A judge that can't block a release fails a conversation: the conversation can still pass, and the transcript shows that result.

## Requirements *(mandatory)*

### Functional Requirements

**Start and progress**

- **FR-001 Start**: An editor can start one run of all text callers that aren't archived, with 1 to 10 conversations for each, against the live version. Voice callers are left out, and the card says how many.
- **FR-002 Before the start**: The card shows the total number of conversations and roughly how long they take. With more than 200, or without a text caller, the button is off with a reason. The server checks the same.
- **FR-003 Same run**: A caller is an item of the existing kind of run. The run uses the engine's three places, queue and limits, and the conversation of #156 with its endings.
- **FR-004 One at a time**: While a run with callers waits or is going on, another one can't be started. The card shows the current one.
- **FR-005 Fixed versions**: A run keeps the versions of the callers, of their judges and of the live version from its start.
- **FR-006 Progress**: The card shows how many conversations are done and updates every few seconds while the page is open. The run goes on without the page.
- **FR-007 Cancel**: Every editor can cancel after a confirmation. Waiting conversations never start, running ones end after their current turn, and finished ones keep their results.

**Result**

- **FR-008 Scoring**: Each finished conversation is scored by its caller's own judges that fit its channel. In place of a case, a judge gets the caller's summary and success criteria. Failed and cancelled conversations aren't scored.
- **FR-009 Passed judge**: A judge has passed a conversation with **Pass** or a score of 4 or more. **Fail**, a lower score and **Unsure** aren't passed.
- **FR-010 Passed conversation**: A conversation passes when every judge of its caller that can block a release passed it. A judge that doesn't apply to the conversation isn't counted. When no such judge is left, the conversation has no verdict and is counted separately, never as passed.
- **FR-011 Errors**: A conversation that broke, or for which a judge that can block has no usable result, is an error, unless another judge that can block failed it. Errors are shown separately and never count as passed.
- **FR-012 Judges**: Each judge has a row with its pass rate, and its threshold if it can block a release. Other judges are marked as advisory. The rate is the share of passed conversations among those the judge applies to. An error counts as not passed in it, and the number of errors stands beside it. A conversation that broke is an error for every judge of its caller that applies to callers. Cancelled conversations are in no rate.
- **FR-013 Verdict**: When all scores are there, the run says "Failed" if a judge that can block is below its threshold, otherwise "Passed". When no conversation has a judge that can block, it says "No verdict". A note says that this is only about the callers and the release gate is on the Quality page.
- **FR-014 Failed conversations**: Up to three are shown with caller, judge and reason, from different callers first, and the number of the others. Each opens the full transcript with the results of all judges.
- **FR-015 Latest run**: Shows the newest run with callers that has ended: its number, the tested version, the time and how many of the conversations that ended passed. While another run goes on, it stays. Cancelled conversations are named separately. A cancelled or stopped run is marked as such, with its finished results and without "Passed" or "Failed".
- **FR-016 Callers list**: Each caller shows how many of its conversations that ended passed in that run, also when that was cancelled or stopped, or that it wasn't part of it.
- **FR-017 States**: No run yet, loading, slow and failed requests each have a message and a next step.

**Operation**

- **FR-018 Roles**: Editors start and cancel. Editors and testers read. Everyone else is refused on the server.
- **FR-019 Stored text**: Both sides of each conversation are stored with the run, in the existing storage. #273 sets an expiry before the setting is switched on.
- **FR-020 No content in logs**: Logs, traces and audit records hold no instructions, conversation text or reasons.
- **FR-021 Availability**: The cards exist only in v2 and only with the evaluation setting. Without it nothing starts.
- **FR-022 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. Results never rely on color alone.
- **FR-023 Documentation**: Describe the cards, what counts as passed and the flow with a diagram in the maintained documentation.

### Key Entities

- **Run**: The existing run. Its items can now also be conversations of a caller. It has a number, the live version, who started it, the judges and its state.
- **Caller item**: One conversation of a caller in a run: the caller and its version, how it ended, its messages and its results.
- **Result**: What one judge says about one conversation, with a reason.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor starts all text callers with one click after choosing the number.
- **SC-002**: The shown number of passed conversations and every pass rate match a count of the stored results in every test, and no error is counted as passed.
- **SC-003**: From the result, the transcript of a shown failed conversation opens with one step.
- **SC-004**: After a confirmed cancel no waiting conversation starts, and every finished one keeps its results.
- **SC-005**: No run has more than 200 conversations, and never more than three run at once.
- **SC-006**: Every attempt to start or cancel as a tester, and to start, cancel or read without a role, is refused.
- **SC-007**: Known test text from conversations and reasons appears in no log, trace or audit record.

## Assumptions

- Callers have no switch to turn them off. "All enabled callers" are all text callers that aren't archived.
- Whether a judge can block a release is a setting of the judge (#131). The run asks the judge and assumes nothing about its kind. **Correct handover** doesn't apply to callers, because they have no expected agent.
- 4 or more counts as passed (#139). An unsure result counts as failed until #157 lets people decide.
- A run has the engine's number, which dataset runs also use, so numbers of runs with callers can have gaps.
- **Last conversation** of a caller stays its latest try (#156).
- All times use the console's shared time display.
- The evaluation setting stays off in every environment. Its reviews and switching it on belong to #273.

### Out of scope

- Voice callers (#363), drafts and older versions (#347), prices, saving conversations as dataset cases, ratings (#157), the release gate (#169), notifications (#146) and playing audio.
- A list of earlier runs, and conversations of callers under **Try it** on the Judges page.
