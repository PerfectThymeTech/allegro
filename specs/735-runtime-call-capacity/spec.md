# Feature Specification: Find out how many calls one copy of the runtime can carry

**Feature Branch**: `copilot/add-runtime-call-capacity-feature`

**Issue**: #735 · Part B of [the plan in #732](https://github.com/PerfectThymeTech/allegro/issues/732)

**Created**: 2027-01-02

**Status**: Draft

**Input**: [Find out how many calls one copy of the runtime can carry](https://github.com/PerfectThymeTech/allegro/issues/735)

**Observed**: One copy of the runtime accepts at most five calls. Five is a fixed limit, not a measurement. Nobody knows how many calls one copy can carry, or what gets slow first.

**Expected**: One command, without Azure, holds 5, 20, 50 and 100 calls at the same time against the real runtime. It shows what each number of calls costs, and what breaks first.

```sdd-scope
{
  "repair": false,
  "expected": "One command without Azure holds 5, 20, 50 and 100 simulated voice calls against the real runtime and reports for each step the load, the delays, the database traffic and the calls that ended too early",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers get a new command; callers, testers and editors see no difference"},
    "intentChanged": {"value": "yes", "fact": "The repository gets a new capability, a repeatable capacity measurement; the limit of five stays in every environment"},
    "interaction": {"value": "no", "fact": "No page, text or control of the console and nothing in a call changes"},
    "interface": {"value": "yes", "fact": "Adds one command for maintainers with its options and its result table; no address, message or setting of the runtime changes"},
    "data": {"value": "no", "fact": "No stored record changes; the command uses a stand-in for the database and invented content only"},
    "access": {"value": "no", "fact": "Sign-in, roles and the rule of one call per person stay as they are"},
    "security": {"value": "no", "fact": "The limit can be raised only by the command; no setting of an environment can raise it"},
    "privacy": {"value": "no", "fact": "No real caller, recording or transcript is used, and the results hold numbers only"},
    "breaking": {"value": "no", "fact": "Without the command, the runtime behaves as before"},
    "destructive": {"value": "no", "fact": "Nothing is deleted outside the temporary data of the command"},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the command and restores the fixed value"}
  }
}
```

Acceptance scenarios: User Story 1 covers the measurement, User Story 2 the comparison after a change, and User Story 3 the short version in CI.

Visual decision: One table with a row for each number of calls. It reads from left to right: calls, processor, memory, delay of the sound, added time of an answer, database, calls that ended too early. One sentence below it says what breaks first.

Diagram decision: not required

## Clarifications

### Session 2027-01-02

@marvinbuss gave these [answers](https://github.com/PerfectThymeTech/allegro/pull/753#issuecomment-8305674657) to round 1 (`P735C1`):

- Q1: How fast should the stand-in for the database answer? → A: 20 ms for a read and 30 ms for a write, with the spread of `int`: about 140 ms for one write in a hundred. The times of the writes are measured, the time of the read is only a note. (FR-006)
- Q2: Should the runtime get only half a processor and 1 GB during the measurement? → A: Yes. Where a computer can't limit them, the command says so and measures without the limits. (FR-007)
- Q3: Which limits must a step keep to count as carried? → A: No call is refused or ends too early, 99 % of the pieces of sound are at most 0.1 seconds late, and the runtime adds at most 0.5 seconds to 90 % of the answers. (FR-008)
- Q4: Should the command itself compare a run with an earlier one? → A: Yes. It saves each result in a file, shows the old value next to the new one and warns when the computers differ. It never fails because of a difference. (FR-009)

The implementing agent settled two definitions that the answers left open:

- Q5: What counts as the time that the runtime adds to an answer? → A: The time from the moment the voice model hands over the request until the answer reaches it, without the time in which a model was working for this call. Waiting for the database counts, because the runtime decides how often it waits. (agent decision Q5)
- Q6: What does late mean for a piece of sound? → A: The time from the moment a piece is due at one end until it arrives at the other, reported for each direction. The limit of 0.1 seconds applies to both. (agent decision Q6)

The same comment confirms the assumptions below. It also limits the size: about 30 new lines of product code, and about 600 lines for the command, or a list of what could be left out (SC-006).

Measured in `int` from 30 December to 2 January, from the same comment:

| What | Half | 90 % | 99 % | Number |
| --- | --- | --- | --- | --- |
| Text history (`history.store`) | 27 ms | 36 ms | 137 ms | 243 |
| Conversation record (`conversation_record.write`) | 51 ms | 61 ms | 143 ms | 3,170 |

The second line fits the answer: changing a record is one read and one write, so 20 and 30 ms.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See how many calls one copy carries (Priority: P1)

A maintainer runs one command on a computer without access to Azure. After about ten minutes, a table shows what 5, 20, 50 and 100 calls at the same time cost, and what got slow first.

**Why this priority**: Without these numbers, nobody can decide whether and how to raise the limit.

**Independent Test**: Run the command without Azure credentials and read the table.

**Acceptance Scenarios**:

1. **Given** a prepared computer without Azure credentials, **When** a maintainer runs the command, **Then** it starts the real runtime with stand-ins for the voice model, the text model and the database, and holds 5, 20, 50 and 100 voice calls for two minutes each.
2. **Given** a step, **When** it runs, **Then** every call has sound in both directions, sends one request to the agents every ten seconds and has one handover.
3. **Given** a step has ended, **When** the maintainer reads its row, **Then** it shows every value of FR-004.
4. **Given** the run has ended, **When** the maintainer reads the last sentence, **Then** it says how many calls one copy carries by the limits of FR-008, and what broke first.
5. **Given** a computer that can't limit processor and memory, **When** the command runs, **Then** the result says that it was measured without the limits.
6. **Given** some calls are refused or end too early, **When** the step ends, **Then** the row counts them by reason, and the next step still runs.

### User Story 2 - Notice that it got worse (Priority: P2)

A maintainer changes the runtime, runs the command again on the same computer and sees whether the numbers got worse.

**Why this priority**: The plan in #732 keeps this measurement as a check for later changes.

**Independent Test**: Run the command twice, the second time with a slower stand-in for the database, and compare both results.

**Acceptance Scenarios**:

1. **Given** the result of an earlier run, **When** the maintainer runs the command after a change, **Then** the command shows each old value next to the new one, and doesn't fail because of a difference.
2. **Given** results from two different computers, **When** the command compares them, **Then** it warns that the computers differ.

### User Story 3 - Keep the measurement working (Priority: P3)

CI runs a short version with five calls, so that a change can't break the command unnoticed.

**Why this priority**: A measurement that is run rarely breaks silently.

**Independent Test**: Run the short version as CI does and take the time.

**Acceptance Scenarios**:

1. **Given** a pull request, **When** CI runs, **Then** it holds five calls for a short time, in less than a minute in total, and no larger step runs.
2. **Given** a change that refuses a call or ends one too early, **When** the short version runs, **Then** it fails and names the reason.

### Edge Cases

- A step overloads the runtime so much that it stops answering: the command ends that step after a time limit, reports what it measured, and stops the runtime.
- The maintainer cancels the command: no process of the runtime or of a stand-in stays behind.
- The simulated callers themselves need too much of the computer: the result says that the step isn't reliable, instead of blaming the runtime.
- Two calls start at the same moment: each has a person of its own, as the rule of one call per person demands.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: One command MUST start the real runtime as a program of its own, with stand-ins for the voice model, the text model and the database. It MUST need no Azure and no network outside the computer.
- **FR-002**: The command MUST hold 5, 20, 50 and 100 voice calls at the same time, each step for two minutes after its last call has started.
- **FR-003**: Each call MUST have sound in both directions, one request to the agents every ten seconds and one handover.
- **FR-004**: Each step MUST report:
  - the processor time and the memory of the runtime, without the stand-ins and the simulated callers;
  - how late pieces of sound are: half of them, 90 % and 99 %, for each direction. Late is the time from the moment a piece is due at one end until it arrives at the other;
  - the time that the runtime itself adds to an answer: from the moment the voice model hands over the request until the answer reaches it, without the time in which the stand-in for a model was working for this call. Waiting for the database counts;
  - reads and writes of the database, and writes that had to be repeated;
  - calls that were refused or ended too early, by reason.
- **FR-005**: The command MUST be able to raise the limit of five for its own runtime only. In every environment it stays at five, and no setting of an environment can change it.
- **FR-006**: The stand-ins for the models MUST answer as slowly as the real services did in `int`. The stand-in for the database MUST take 20 ms for a read, and for a write 30 ms or, once in a hundred, 140 ms. The result marks the time of the read as a note, not as a measurement.
- **FR-007**: The runtime MUST get half a processor and 1 GB, as in Azure; the stand-ins and the simulated callers don't count. Where a computer can't limit them, the command MUST say so in the result and measure without the limits.
- **FR-008**: The result MUST say how many calls one copy can carry. A step counts as carried when no call is refused or ends too early, 99 % of the pieces of sound are at most 0.1 seconds late in each direction, and the runtime adds at most 0.5 seconds to 90 % of the answers. The result MUST say for each step that isn't carried which of these limits it broke.
- **FR-009**: The command MUST save each result in a file. Given an earlier file, it MUST show the old value next to the new one and warn when the computers differ. It MUST NOT fail because of a difference.
- **FR-010**: The result MUST name the computer, the limits of processor and memory, the version of the code and the times of the stand-ins.
- **FR-011**: `docs/capacity.md` MUST have a table with the first results, the computer they come from, one sentence on what breaks first, and a short list of what to change first. It MUST also say how to run the command.
- **FR-012**: CI MUST run only a short version with five calls. It MUST take less than a minute and fail when a call is refused or ends too early.
- **FR-013**: The result MUST hold no content of a call and no identity.

### Key Entities

- **Step**: One number of calls held at the same time, with its values and the calls that failed.
- **Result**: All steps of one run, with the computer, the version of the code and the times of the stand-ins.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A maintainer gets the table for all four steps with one command, in at most 15 minutes and without Azure.
- **SC-002**: The table and the sentence below it answer two questions without further work: how many calls one copy carries, and what breaks first.
- **SC-003**: When the stand-in for a model is made slower on purpose, the time that the runtime itself adds to an answer doesn't grow by that amount.
- **SC-004**: The short version takes less than a minute in CI.
- **SC-005**: Starting a sixth call in a runtime with the settings of an environment is still refused.
- **SC-006**: At most about 30 new lines of product code, and no new dependency. The command has at most about 600 lines. If it needs more, the plan says what could be left out.

## Assumptions

- **Times of the models** come from `int`. For a handover, `docs/capacity.md` has 2.89 s (half) and 4.11 s (90 %). It has no time for a request without a handover and none for the voice model. These come from other issues: 1.6 s for half of the answers without a handover ([#674](https://github.com/PerfectThymeTech/allegro/issues/674)), and about 1.4 s for the voice itself ([#587](https://github.com/PerfectThymeTech/allegro/issues/587)).
- The caller's sound runs all the time, as in a real browser. Allegro's sound runs while it speaks, about half of the time.
- The calls of a step start one after the other, each when the one before it is ready, and their requests are spread over the ten seconds. A sudden rush of starts is a different question.
- Each step begins with a fresh runtime and an empty database, so that an earlier step can't change the next one.
- Conversation records are on, as in `int`. Recording of sound is off.
- The first results come from the computer on which the implementing agent works (4 processors, 16 GB). The table names it.
- Results tell how the runtime behaves with stand-ins. They don't prove what Azure or the real models can carry.

## Out of Scope

- Changing the limit of five or any other limit in an environment.
- More than one copy of the runtime.
- Tests in Azure, and the load in `int` (part A of #732, and #749).
- Repairing what the measurement finds. The list in `docs/capacity.md` names it.
