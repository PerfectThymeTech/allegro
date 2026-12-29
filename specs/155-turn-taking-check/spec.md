# Feature Specification: Console v2 · Judges: turn-taking check

**Feature Branch**: `copilot/feature-console-v2-judges-turn-taking-check`

**Issue**: #155

**Created**: 2026-12-29

**Status**: Draft

**Input**: [Console v2 · Judges: turn-taking check](https://github.com/PerfectThymeTech/allegro/issues/155): a judge with fixed rules checks how the agent takes turns in the voice calls of a run.

```sdd-scope
{
  "repair": false,
  "expected": "A turn-taking judge gives each voice call of a run Pass or Fail from measured times, and a fail names the first turn that broke a limit and the measured value",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors create the judge on the Judges page and read its result in the dialog of a conversation"},
    "intentChanged": {"value": "yes", "fact": "The judges of today only read what was said; this one checks when it was said"},
    "interaction": {"value": "yes", "fact": "New judge offers a third kind of check with three limits and one switch, and a result shows the slowest answer of the call"},
    "interface": {"value": "yes", "fact": "The stored form of a judge, which two versions of the app can read side by side, gets a new type; the runtime gets no new request"},
    "data": {"value": "yes", "fact": "Judges get a new type, and a stored part of a call gets one optional field with the times of its stretches; the slowest answer is calculated when a result is shown"},
    "access": {"value": "no", "fact": "Editors change judges and testers read them, as today"},
    "security": {"value": "no", "fact": "No new connection, permission or secret; the check only reads what a run has stored"},
    "privacy": {"value": "no", "fact": "Only times and results are added, no sound, and the sentence of a result quotes no words of the call"},
    "breaking": {"value": "yes", "fact": "Stored judges and runs keep their form, but the app version before this feature can't read a judge of the new type or a call with the new field, so a rollback needs a plan"},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Judges of the new type stay stored after a rollback and can be read again by a later version"}
  }
}
```

Acceptance scenarios: new cases for quick and slow answers, an interruption, a restart, a different wording, talking at the same time, calls that can't be checked, the settings and the roles, listed under the user stories below.

Visual decision: the Judges page keeps its structure and reading order. "Turn-taking" is one more choice of **New judge** and one more row of the list, with a clock icon and the line "Audio check · timing, interruptions". Its editor shows, from top to bottom, the name, the three limits in seconds, one sentence that says when talking at the same time counts, the switch, one sentence that says what starting again means, and the release gate, with the existing v2 components. In the dialog of a conversation, the result shows Pass or Fail first, then the sentence, then the slowest answer of the call.

Diagram decision: required

## Clarifications

### Session 2026-12-29

Answers to P155-1 in [comment 8172703642](https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8172703642), decided by Copilot in the maintainer's local Allegro Project under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q: May a voice call of a run also store each short stretch of speech? → A: Yes, in one optional field of the stored part of a call, only with times and the number of words up to each stretch. Calls without it are "Not applicable" because they are older (Q1, FR-005, FR-012).
- Q: Does the limit for talking at the same time also apply while the caller interrupts? → A: No, only the time until the agent stops counts then. The form says so in one sentence (Q2, FR-002, FR-008).
- Q: How many first words must be the same for a restart? → A: The first four, or all words of a shorter sentence, but at least two. The form says so in one sentence (Q3, FR-002, FR-009).
- Q: What if the agent never answers a turn? → A: It fails, and the wait counts as the slowest answer. A turn that the end of the call cuts off doesn't count (Q4, FR-006, FR-011).

Decisions after the first reviews, in [comment 8175269346](https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8175269346).

- Q: Which rule does a fail name if one turn broke several? → A: The one whose limit was passed first. A sentence that starts again counts from its start. The sentence names the measured value and the limit (FR-010).
- Q: Does a short pause after the first word change whether a sentence starts again? → A: No. The words after the pause count too (FR-009).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See which call failed and where (Priority: P1)

An editor opens a voice call of a run and reads whether the agent took turns well and, if not, in which turn it went wrong.

**Why this priority**: An agent can say the right thing and still fail the caller. Nothing shows this today.

**Independent Test**: Give the check calls with fixed times and read the result of each one.

**Acceptance Scenarios**:

1. **Given** a voice call in which every time is within the limits, **When** the check reads it, **Then** the result is Pass, with one sentence and the slowest answer of the call.
2. **Given** a limit of 2.0 seconds and an answer that starts after 5.4 seconds in turn 3, **When** the check reads the call, **Then** the result is Fail, and the result names turn 3, with the sentence "The answer started after 5.4 seconds, over the limit of 2.0 seconds."
3. **Given** two turns that broke a limit, **When** the check reads the call, **Then** the result names the first one. If one turn broke several rules, it names the one whose limit was passed first.
4. **Given** a caller who interrupts, **When** the agent goes on speaking for longer than the limit, **Then** the result is Fail, with the turn and the measured time.
5. **Given** an interruption and the switch on, **When** the agent starts again with the first words of the same sentence, **Then** the result is Fail and says so.
6. **Given** the same call and the switch off, **When** the check reads it, **Then** the restart doesn't fail it.
7. **Given** an interruption, **When** the agent goes on where it stopped or says it differently, **Then** this passes with the switch on or off.
8. **Given** a text conversation, or a call from before this feature without measured times, **When** the check reads it, **Then** the result is "Not applicable" with the reason and doesn't count. For the older call, the reason says that it is older than this check.

---

### User Story 2 - Set the limits and the release gate (Priority: P2)

An editor adds the check, chooses limits that fit the agent and decides whether it can block a release.

**Why this priority**: The goal of 2.0 seconds fails almost every call today, so editors need to choose.

**Independent Test**: Create the judge, change a limit, switch the release gate on and start a run with one voice caller.

**Acceptance Scenarios**:

1. **Given** the Judges page, **When** an editor chooses **New judge** and "Turn-taking", **Then** the limits are 2.0, 0.5 and 0.3 seconds, "Starting the whole sentence again fails" is on, and the release gate is off.
2. **Given** a turn-taking judge, **When** an editor changes a limit and saves, **Then** the judge has a new version, and earlier results keep the version they were made with.
3. **Given** a turn-taking judge with the release gate off, **When** a call fails it, **Then** the run isn't blocked.
4. **Given** the release gate on, **When** too many calls fail, **Then** the run fails like with any other judge.
5. **Given** a tester, **When** they open the Judges page or a result, **Then** they can read both and change neither.

### Edge Cases

- The caller waits, never gets an answer and speaks again: this fails if the wait is longer than the limit, and the wait counts as the slowest answer.
- A caller interrupts, and the agent stops after 0.4 seconds: this passes with a stop limit of 0.5 seconds, although both were audible for more than 0.3 seconds.
- The agent starts while the caller is still speaking: this fails if both are audible for longer than the limit.
- The end of the call cuts a turn off before its answer: it has no answer to measure, so it doesn't count.
- The caller doesn't interrupt anybody: only the answers and talking at the same time are checked.
- The caller interrupts the greeting: this counts like any other interruption.
- One agent hands over to another: the pause between the two agents isn't an answer to the caller.
- Background noise of the caller: it is no speech and changes no time.
- The caller interrupts with the agent's last words: the agent has ended by itself, so nothing can be too late.
- A call fails or is cancelled: like today, it has no verdict.

## Requirements *(mandatory)*

### Functional Requirements

**The judge**

- **FR-001 New kind of judge**: **New judge** offers "Turn-taking". It applies only to simulated callers and only to voice, uses fixed rules without a model, and gives Pass or Fail.
- **FR-002 Settings**: It has three limits in seconds and one switch: time until the answer starts (2.0), time until the agent stops after an interruption (0.5), talking at the same time (0.3), and "Starting the whole sentence again fails" (on). Each limit accepts one decimal place, and the first one also accepts values above the slowest answers measured so far (9.3 s). The form says in one plain sentence each when talking at the same time counts and what starting again means.
- **FR-003 Release gate**: A new turn-taking judge doesn't count for the release gate until an editor switches that on. After that, the threshold works like for any other judge.
- **FR-004 Versions and roles**: Every saved change makes a new version. Editors change judges; testers only read them and their results.

**The rules**

- **FR-005 What is measured**: All values come from the times when each side was audible, at the level the runtime already uses for the first audio of an answer. For each side, a call keeps each audible stretch, split at every silence of 0.3 seconds or more, with its start, its stop and how many words of the part came before it. The transcript stays as it is.
- **FR-006 Answer**: The time from the end of the caller's words to the first audible sound of the agent's answer must not be longer than the limit. If no answer comes and the caller speaks again, the wait until then counts as the time, also as the slowest answer. A turn that the end of the call cuts off doesn't count.
- **FR-007 Stopping**: After the caller interrupts, the agent must be silent within the limit.
- **FR-008 Talking at the same time**: Both sides must not be audible together for longer than the limit. This limit applies when the agent starts while the caller is still speaking. When the caller interrupts the agent, only FR-007 applies.
- **FR-009 Starting again**: If the agent starts the interrupted sentence again with its first words, the switch decides whether this fails. Going on or saying it differently passes. The first words are the first four, or all words of a shorter sentence, but at least two. Capital letters, punctuation and a short pause between these words don't matter.

**Results**

- **FR-010 Sentence**: A result is Pass or Fail with one sentence. A fail names the first turn that broke a rule and, for a limit, the measured value and the limit. If that turn broke several rules, the one whose limit was passed first is named; a sentence that starts again counts from its start. The sentence quotes no words of the call.
- **FR-011 Slowest answer**: Next to the result, in the dialog of a conversation that exists today, stands the slowest answer of the call, also when the call passed.
- **FR-012 Not applicable**: A text conversation or a call without measured times is "Not applicable" with the reason. For a call, the reason is that it is older than the check. It doesn't count for the pass rate or the release gate.
- **FR-013 Stored judges and runs**: Judges, runs and results from before this feature stay readable and keep their verdict.

**Operation**

- **FR-014 What is kept**: Only times, numbers of words and results are kept, never sound and no words a second time. They expire with the run.
- **FR-015 No content in logs**: Logs, traces and audit records hold no words of a call and no instructions. A test sends known made-up words and instructions through a call of a run and finds none of them there.
- **FR-016 Availability**: The check exists only in v2 and only with the evaluation setting.
- **FR-017 Accessibility**: The new parts work with the keyboard, in both themes and at 320 px, and show a result in words, not only by color.
- **FR-018 Documentation**: The maintained documentation describes the check, its rules and what is stored, and its diagram of judging shows the check.

### Key Entities

- **Turn-taking judge**: A judge with three limits, one switch and the release gate.
- **Result of the check**: Pass, Fail or Not applicable, the first turn that broke a limit, one sentence. The slowest answer of the call is calculated from its times and shown next to it.
- **Times of a call**: The audible stretches of each side, stored with the conversation in one optional field of a part.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every tested call with fixed times, the check gives the expected result, turn and value, and the same call always gives the same result.
- **SC-002**: With generated audio, a measured time differs from the real one by at most 0.1 seconds.
- **SC-003**: A new turn-taking judge never blocks a release before an editor switches that on.
- **SC-004**: Calls that are "Not applicable" change neither the pass rate nor the release gate.
- **SC-005**: Every judge and run stored before this feature opens with the same content and verdict.
- **SC-006**: Known test words and instructions of a call appear in no log, trace or audit record.

## Assumptions

- The runs of #513 and the voice callers of #363 stay as they are: who calls, when a caller interrupts, and how a call ends.
- The set of judges that **Add starter set** creates stays as it is. Editors add this check themselves.
- **Try it** on the Judges page offers only test conversations of people, which are out of scope here. For this judge the page says that it checks the calls of a run.
- The times are measured where the calling side plays and hears the call, so they include the network, as for a real caller.

### Out of scope

- Speech and tone (#373), test calls of people, real customer calls, storing audio, response times on other pages (#374), and the pages that show the results of a run (#167, #172).
