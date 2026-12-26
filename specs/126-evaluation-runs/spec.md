# Feature Specification: Run many test conversations by themselves

**Feature Branch**: `copilot/feature-console-v2-evaluation-runs`

**Issue**: #126

**Created**: 2026-12-26

**Status**: Draft

**Input**: [Evaluation runs](https://github.com/PerfectThymeTech/allegro/issues/126): an engine that runs the text cases of datasets from a queue, without a screen.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can start, follow and cancel a run over text datasets, at most three conversations run at once, and an environment without the evaluation setting behaves as today",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "The management app gains a capability that issues 167 and 169 will show to users"},
    "intentChanged": {"value": "yes", "fact": "Every test conversation is started by hand today"},
    "interaction": {"value": "no", "fact": "Issue 126 has no screen; issues 167 and 169 show runs"},
    "interface": {"value": "unknown", "fact": "A text start permit can't carry the origin quality_run today; Q1 decides whether the signed permit between the two apps changes"},
    "data": {"value": "yes", "fact": "Runs, items and answers are new documents in the unused evaluation-records container, and evaluation-audit gets new record types"},
    "access": {"value": "no", "fact": "The existing editor and tester roles apply; no role or storage grant is added"},
    "security": {"value": "yes", "fact": "The app signs start permits for technical callers, also when no signed-in person is present"},
    "privacy": {"value": "yes", "fact": "Runs keep who started them, and items keep the assistant's answers to made-up text; Q5 decides how long"},
    "breaking": {"value": "no", "fact": "Existing pages, routes, documents and settings stay as they are"},
    "destructive": {"value": "no", "fact": "Nothing that exists is overwritten or deleted"},
    "irreversible": {"value": "no", "fact": "Removing the setting or reverting the pull request restores the current behavior"}
  }
}
```

Acceptance scenarios: new cases for starting, the limit of three, a full runtime, errors, restart, cancel, roles and the missing setting, listed under the user stories below.

## User Scenarios & Testing

A **run** is a list of test conversations. An **item** is one conversation of a run and belongs to
one case of a dataset. The **runtime** is the service that holds the conversations.

### User Story 1 - Start a run and follow it (Priority: P1)

As an editor, I start a run over text datasets and see how far it is.

**Why this priority**: Simulated callers (#167) and the release gate (#169) build on it.

**Independent Test**: Start a run over two dataset versions and read its status until it ends.

**Acceptance Scenarios**:

1. **Given** dataset versions with text cases, **when** an editor starts a run, **then** the run
   gets the next number and one waiting item per case. It records the live revision and the exact
   versions.
2. **Given** an item with several turns, **when** it runs, **then** its turns are sent in order
   through the public text endpoint, and each answer is stored with the item.
3. **Given** a run, **when** its status is read, **then** it shows how many items wait, run,
   finished, failed or were cancelled. The numbers add up to the number of items.
4. **Given** dataset versions, **when** an estimate is asked for, **then** it returns the number of
   conversations and an approximate time, and nothing is stored.
5. **Given** a run with more than 200 items, or five runs that already wait, **when** an editor
   starts a run, **then** it's refused with a fixed code. Nothing is stored and no number is used.

### User Story 2 - Leave room for people (Priority: P1)

As a person who tests by hand, I still get a free slot while a run is going on.

**Why this priority**: The runtime takes five conversations at a time, and people need some of them.

**Independent Test**: Start a long run, then fill the remaining slots by hand.

**Acceptance Scenarios**:

1. **Given** many waiting items, **when** a run is active, **then** at most three run at the same
   time.
2. **Given** a second run is started, **when** the first is active, **then** the second waits until
   the first has ended.
3. **Given** the runtime is full, **when** an item wants to start or send its next turn, **then** it
   waits and tries again, and doesn't count as failed.

### User Story 3 - Stop a run (Priority: P1)

As an editor, I cancel a run and it stops quickly.

**Why this priority**: A run started by mistake must not block the slots.

**Independent Test**: Cancel a run with waiting and running items.

**Acceptance Scenarios**:

1. **Given** an active run, **when** an editor cancels it, **then** waiting items are cancelled at
   once, and running ones after their current turn. Answers received so far stay.
2. **Given** a waiting run, **when** an editor cancels it, **then** none of its items starts.
3. **Given** a run that has ended, **when** an editor cancels it, **then** nothing changes.

### User Story 4 - Trust the result after a problem (Priority: P1)

As an editor, I can tell which conversations broke, and nothing is repeated behind my back.

**Why this priority**: A repeated conversation could hide a real problem.

**Independent Test**: Break a conversation halfway, then restart the app during a run.

**Acceptance Scenarios**:

1. **Given** a conversation that started, **when** it breaks or takes more than 10 minutes,
   **then** the item fails with a fixed reason and isn't repeated by itself. The other items go on.
2. **Given** the app restarts during a run, **when** it is back, **then** items that never started
   continue, and items that had started are failed with a fixed reason.

### User Story 5 - Keep control over who and where (Priority: P1)

As the owner of an environment, I decide whether runs are possible, and only editors start them.

**Why this priority**: Merging must change nothing in any environment.

**Independent Test**: Try every operation in each role, then start the app without the setting.

**Acceptance Scenarios**:

1. **Given** a tester, **when** they read runs, items or an estimate, **then** they get them.
   **When** they start or cancel, **then** they're refused.
2. **Given** a user with neither role, **when** they call any operation, **then** they're refused
   before anything is read.
3. **Given** no evaluation setting, **when** the app starts, **then** the engine is absent, no
   container is opened, no conversation starts, and the reviewed fingerprint is unchanged.

### Edge Cases

- If the runtime refuses a turn because it is full, the turn hasn't begun, so trying it again
  repeats nothing. If the stream breaks after the turn began, the item fails.
- A dataset version that doesn't exist, belongs to an archived dataset or has no cases is refused
  with a fixed code. So is a run without items.
- If storage fails while a run is being stored, no part of the run starts.
- If an answer can't be stored, the item fails and its next turn isn't sent.

## Requirements

### Functional Requirements

- **FR-001**: Editors can start a run from one or more dataset versions. It gets the next run
  number, one item per case, the live revision, the exact versions, who started it and when.
- **FR-002**: At most one run is active and five wait. They run in the order they were started. A
  run has at most 200 items.
- **FR-003**: At most three items run at the same time, each with its own technical caller. The
  limits of the runtime stay as they are.
- **FR-004**: The turns of a text case are sent in order through the public text endpoint, in the
  same way as from the Test page. Every answer is stored with the item.
- **FR-005**: If the runtime is full, the item waits and tries again with growing pauses. This
  isn't a failure. How long a run may wait is open (Q4).
- **FR-006**: An item that started and then broke, or that takes more than 10 minutes from its
  first accepted turn, fails with a fixed reason. No item is repeated by itself.
- **FR-007**: After a restart, items that never started continue, and items that had started fail
  with their own reason.
- **FR-008**: Editors can cancel a run. Waiting items are cancelled at once, running ones after
  their current turn.
- **FR-009**: Editors and testers can list runs, read a run with its counts, and read its items
  with their answers.
- **FR-010**: Editors and testers can ask for an estimate: the number of conversations and an
  approximate time.
- **FR-011**: The engine itself checks the role on every operation: editor is
  `Configuration.Manager`, tester is the configured test role.
- **FR-012**: A refusal carries only field names and fixed codes, and stores nothing.
- **FR-013**: The start, cancel and finish of a run each have exactly one audit record, without content.
- **FR-014**: Answers are stored only in the evaluation storage. Logs, metrics and audit records
  never hold texts, names of cases or answers.
- **FR-015**: The engine is off unless the evaluation setting of #119 is present, and it's set in no
  environment. This holds for a missing or invalid setting, an upgrade and a rollback.
- **FR-016**: Conversations of a run have the origin `quality_run`, so that they can be kept out of
  the numbers on the Overview. How they get it is open (Q1).
- **FR-017**: What happens to cases that can't run as text is open (Q2).
- **FR-018**: What happens when another revision goes live during a run is open (Q3).
- **FR-019**: How long runs and answers are kept is open (Q5).

### Key Entities

- **Run**: number, state (waiting, active, finished, cancelled, or stopped with a reason), live
  revision, dataset versions, who started it, times and counts.
- **Item**: its run and case, state (waiting, running, finished, failed or cancelled), reason,
  times and the answers in order.
- **Estimate**: number of conversations and approximate time. It isn't stored.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A run of 200 items ends with a state for every item, and no item ran twice.
- **SC-002**: At no time do more than three items run, also across a restart.
- **SC-003**: While a run is active and no one else is testing, two people can each start a conversation by hand.
- **SC-004**: After a cancel, no new turn starts.
- **SC-005**: All starts and cancels by a tester and all operations by a user with neither role are
  refused.
- **SC-006**: Without the setting, no container is opened, no conversation starts and the reviewed
  fingerprint is unchanged.

## Assumptions

- The app runs as one instance, as Terraform enforces today.
- An item has **finished** when every turn has an answer. Whether the answers are good is for the
  judges (#139). A **failed** item is the "error" of the issue.
- A conversation starts with the greeting, as on the Test page. The greeting is stored too.
- Cases marked for voice and text run as text.
- A run finishes even if some of its items failed. Its counts show how many.
- If an audit record can't be written, the change stays and the record is written later, as in #119.
- The estimate uses the number of turns and one fixed average time per turn. It ignores waiting
  for other runs and people.
- The runtime also keeps its own copy of each text conversation for 30 days, as for every text
  conversation today.
- Voice and audio cases (#318, #156), simulated callers (#156), judges (#139), drafts and older
  revisions (#347), costs, the release gate (#169), notifications (#146), a separate worker and
  Terraform are out of scope. Access rights and switching on belong to #273.
