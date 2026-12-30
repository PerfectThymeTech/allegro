# Feature Specification: A listening sound counts the same for Allegro and the caller

**Issue**: [#619](https://github.com/PerfectThymeTech/allegro/issues/619)

**Observed behavior**: A short "Mm-hmm" that only shows that somebody is
listening makes two measurements of a simulated call wrong. If Allegro says it
while the caller explains something, the turn-taking judge fails the call with
"Both talked at the same time". If the caller says it while Allegro answers, the
**Response time** on Quality uses 7.4 seconds for a call that shows 0.5 seconds as
its slowest answer.

**Expected behavior**: A listening sound of either side is no talking at the same
time, no answer and no turn that waits for one, in the turn-taking judge, in the
slowest answer of a call and in the response time on Quality.

```sdd-scope
{
  "repair": true,
  "expected": "A listening sound of Allegro or of the caller, begun while the other side speaks, changes neither the result of the turn-taking judge nor the slowest answer nor the response time on Quality.",
  "source": {
    "kind": "spec",
    "revision": "commit:c55097730a74ef184be53b5e8f7d8c9c5f47b077",
    "reference": "specs/581-caller-talks-over/spec.md#FR-007",
    "authority": "Approved and merged spec of issue 581: a listening sound of the caller is no interruption, no talking at the same time and no turn that waits for an answer."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Results of the turn-taking judge, the slowest answer and the response time that people read change for calls with listening sounds."},
    "intentChanged": {"value": "yes", "fact": "FR-006 and FR-007 of spec 581 name only the caller; the issue asks for the same rule for Allegro."},
    "interaction": {"value": "no", "fact": "No page, control, setting or text is added or changed."},
    "interface": {"value": "no", "fact": "No API, event or contract changes."},
    "data": {"value": "no", "fact": "Calls, results and figures are stored in the same form, and stored figures are not calculated again."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Only times and words of a call that are already stored are compared with a fixed list."},
    "privacy": {"value": "no", "fact": "Nothing more is kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Stored judges, runs and results stay readable and keep their verdict."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted or changed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous measurement."}
  }
}
```

**Feature Branch**: `copilot/fix-mm-hmm-measurements`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "'Mm-hmm' makes three measurements of a call wrong"

**Restores**: FR-007 of [`specs/581-caller-talks-over`](../581-caller-talks-over/spec.md)
for the response time on Quality.

**Changes**: FR-006 and FR-007 of `specs/581-caller-talks-over` apply to Allegro
too. With that, FR-006, FR-008 and FR-011 of
[`specs/155-turn-taking-check`](../155-turn-taking-check/spec.md) no longer count a
listening sound of Allegro. Everything else in them stays.

Acceptance scenarios: a listening sound of Allegro while the caller speaks is no talking at the same time and no answer (User Story 1).

## What was observed

Both faults were reproduced with the code of today:

| Call | Turn-taking judge | Slowest answer of the call | Response time on Quality |
| --- | --- | --- | --- |
| Allegro says "Mm-hmm." for 0.4 s while the caller speaks, and answers 1 s after the caller | **Fail**, both talked for 0.4 s | 1.0 s | the turn is missing |
| The caller says "Mm-hmm." for 0.4 s over an answer that came after 0.5 s | Pass | 0.5 s | 7.4 s |

The missing turn in the first row wasn't in the issue. It has the same cause: the
sound counts as an answer that began before the caller had finished.

## Clarifications

### Session 2026-12-30

- Q1: If Allegro's "Mm-hmm" or "Okay" starts just before the caller stops and ends just
  after, does the wait for the answer go on? → A: Yes. The sound is no answer, and the
  wait runs from the caller's last word to Allegro's next words. If only "Okay" comes,
  the turn has no answer (FR-003;
  [answer](https://github.com/PerfectThymeTech/allegro/pull/627#issuecomment-8218816242)
  by @marvinbuss: an honest measurement matters more than a good number).

## User Scenarios & Testing

### User Story 1 - Allegro may show that it is listening (Priority: P2)

An editor checks a version of Allegro that says "mm-hmm" while a caller explains
something. The turn-taking judge must not fail a call for that, because it can block
a release.

**Independent Test**: Judge a call in which Allegro says "Mm-hmm." for 0.4 seconds
while the caller speaks.

**Acceptance Scenarios**:

1. **Given** the caller speaks for 4 seconds and Allegro says "Mm-hmm." for 0.4
   seconds in between, **When** Allegro answers 1 second after the caller, **Then**
   the judge passes the call and the slowest answer is 1.0 seconds.
2. **Given** the same call, **When** its run is scored, **Then** the wait of this turn
   in the response time is 1.0 seconds.
3. **Given** Allegro says "Yes." or a whole sentence while the caller speaks, for
   longer than the limit, **When** the call is judged, **Then** it fails as today.
4. **Given** Allegro says "Mm-hmm." over the caller's last word and for 0.2 seconds
   after it, **When** the real answer comes 5 seconds after the caller, **Then** the
   judge fails the call for a slow answer, and the slowest answer and the response time
   use 5.0 seconds.
5. **Given** Allegro says only "Okay." over the caller's last word, **When** the caller
   speaks again after 5 seconds, **Then** the judge fails the call because the caller
   got no answer, and the turn has no wait in the response time.

### User Story 2 - The response time counts only real turns (Priority: P2)

An editor compares the response time of a draft with that of the live version. With
20 turns, two wrong waits are enough to change it.

**Independent Test**: Score a run with a call in which the caller says "Mm-hmm." over
an answer.

**Acceptance Scenarios**:

1. **Given** Allegro answers after 0.5 seconds and the caller says "Mm-hmm." over that
   answer, **When** the run is scored, **Then** this turn counts with 0.5 seconds and
   the sound adds no wait.
2. **Given** the caller says "Okay." after the end of an answer, **When** Allegro speaks
   again, **Then** the wait counts as today.

### Edge Cases

- Allegro's sound begins while the caller speaks and ends after the caller has
  stopped: it is no answer, and the wait goes on (Q1).
- Only such a sound comes, and then the call ends: the turn has no answer and no wait.
  As today, the judge doesn't hold the last turn of a call against Allegro.
- Allegro says "Mm-hmm" after the caller has stopped, or in a pause of the caller of
  1 second or more: it counts as an answer, as today. The rule covers only sounds
  that begin while the other side speaks.
- "Mm-hmm" and the answer belong to the same part, for example "Mm-hmm. It comes on
  Friday.": only the sound is left out, and the wait runs to "It comes".
- Both sides make a listening sound at once: only the one that began second is left
  out.
- A call from before the turn-taking check has no short stretches. Its times count
  as today.

## Requirements

### Functional Requirements

- **FR-001 One rule**: A listening sound MUST be the same for both sides, as FR-006 of
  `specs/581-caller-talks-over` defines it: one or two words of its list, at most one
  second, begun while the other side speaks, a pause of less than one second included.
  The rule MUST exist only once.
- **FR-002 Judge**: A listening sound of Allegro MUST NOT count as talking at the same
  time, as a late stop or as a sentence that starts again. All other words of Allegro
  MUST count as today.
- **FR-003 Answer**: A listening sound of Allegro MUST NOT count as an answer, in the
  judge, in the slowest answer and in the response time, also if it ends after the
  caller has stopped. The wait MUST run from the caller's last word to Allegro's next
  words. Without any, the turn has no answer.
- **FR-004 Response time**: A listening sound of the caller MUST NOT be a turn that waits
  for an answer in the response time on Quality.
- **FR-005 Stored results**: Results and response times that are already stored MUST stay
  as they are.
- **FR-006 Documentation**: The maintained documentation MUST describe the rule for both
  sides and for the response time.

## Success Criteria

- **SC-001**: Both calls in the table above give the expected results: the judge passes
  both, and the response time uses 1.0 and 0.5 seconds.
- **SC-002**: The calls of scenarios 4 and 5 of User Story 1 give the results that are
  named there, instead of a pass with a slowest answer of 0 seconds.
- **SC-003**: All existing cases of the judge, the slowest answer and the response time
  give the same results as before.

## Assumptions

- Allegro uses the same list of words as the caller, "Okay", "Oh" and "Ah" included,
  because the issue asks for the rule of #588 for both speakers.
- The slowest answer is worked out when somebody opens a conversation, so it can also
  change for a stored call.

## Out of scope

- Waiting times and interruptions of real calls in the runtime. The next 20 recorded
  calls in `int` show whether that needs an issue of its own.
- The time to the answer of #602, which #612 adds.

Visual decision: nothing visible is added; existing results and numbers are reused
Diagram decision: not required
