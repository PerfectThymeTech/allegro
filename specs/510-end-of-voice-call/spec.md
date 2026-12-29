# Feature Specification: The end of a voice call shows the right result and every word

**Issue**: [#510](https://github.com/PerfectThymeTech/allegro/issues/510)

**Observed behavior**: A voice call that reaches its limit of minutes can end as
an error, and its last parts can be missing. This happens when the storage is
slow or the connection fails while the last parts are stored. An answer that is
still playing when the time is up isn't kept, although the start of it was heard.

**Expected behavior**: The first reason that ends a call is its result, whatever
happens while the last parts are stored. What was heard until the end is kept,
and spec, documentation and code say so.

**Cause**: When the time is up, the app stores the last parts first and sets the
result afterwards. Until then, any error can become the result and stop the
storage.

**Evidence**: Seen on `152d674` with the tests' stand-ins for the voice model and
the storage. No real voice call was made.

| Case | Result today | What is missing |
| --- | --- | --- |
| Storage paused, time up, then an error from Allegro's side | Error instead of **Limit of minutes** | All parts that waited |
| Storage needs 20 seconds for each part near the end | Error instead of **Limit of minutes** | The last parts: 25 stored instead of 29 |
| Storage needs half a second for each part | **Limit of minutes** | Nothing |
| Time up in the middle of an answer | **Limit of minutes** | The part of the answer that was heard |
| Caller gives up in the middle of an answer | **Gave up** | Nothing, the start of the answer is kept |

```sdd-scope
{
  "repair": true,
  "expected": "The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.",
  "source": {
    "kind": "spec",
    "revision": "5f81a56ff78713084dd65421cf1f6a0c043459af",
    "reference": "specs/363-voice-callers/spec.md#FR-007",
    "authority": "FR-007 of #363 names the endings of a voice call, and FR-009 its transcript. Issue #510 corrects how they are met and replaces decision Q5 of #363 on a part that is cut off."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see another result and more of the transcript in these cases."},
    "intentChanged": {"value": "yes", "fact": "Decision Q5 of #363 said that a part cut off by the end isn't kept. Issue #510 decides that it is."},
    "interaction": {"value": "no", "fact": "No control, text or layout changes. The page shows existing results and messages."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and settings stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes. A cut-off part is stored like any other part."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Permits, connections and checks stay the same."},
    "privacy": {"value": "no", "fact": "The transcript of a call with a simulated caller holds a few more words. No new kind of data is stored, and nothing is recorded."},
    "breaking": {"value": "no", "fact": "Stored calls stay readable, and all results exist already."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-callers-end-cases` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "Voice callers: two corner cases at the end of a call"

**Restores**: FR-007 and FR-009 of [specs/363-voice-callers](../363-voice-callers/spec.md),
and SC-004 of [specs/156-try-text-caller](../156-try-text-caller/spec.md).

**Replaces**: The sentence "A part that the end of the call cuts isn't kept" in
decision Q5 of [#363](../363-voice-callers/spec.md#clarifications). The files of
#363 stay as they are.

## Clarifications

### Decided in issue #510

- The result is set before the app waits for the storage.
- When the caller leaves in the middle of an answer, the words heard until then
  are kept, as today.
- One test covers paused storage, the end of the time and an error from the other
  side. The result is **Limit of minutes** and all parts are there.
- The standard path with one task.

### Session 2026-12-29

All answers are in one
[comment on pull request #530](https://github.com/PerfectThymeTech/allegro/pull/530#issuecomment-8171293277).
Copilot decided them in the maintainer's local Allegro Project under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them from the account of @marvinbuss. They aren't personal decisions
of his.

- Q1: Which endings keep the part that was still being spoken? → A: Every normal
  end keeps what was heard, for both sides: the caller leaves, a limit is reached,
  or Allegro ends the call. **End call**, a new live version and an error drop the
  unfinished part, as today.
- Q2: What happens when the storage stays slow after the end? → A: The call ends
  on time for both sides, and the app keeps trying until the last parts and the
  result are stored. It uses the way in which it already waits to store the
  result, without a second retry loop, a new setting or a new stored field. The
  places of the call are given back when the call ends.
- Q3: Did the first real voice call in `int` show anything to add? → A: No. The
  caller gave up after 1:39, with the right result and a complete transcript.

## User Scenarios & Testing

Acceptance scenarios: User Story 1 has five for the result, and User Story 2 has four for the
transcript.

### User Story 1 - The result says why the call ended (Priority: P1)

As an editor, I want a call that reached its limit to say so, so that I don't
look for an error that didn't end it.

**Why this priority**: A wrong result sends the editor to the wrong cause.

**Independent Test**: Pause the storage, let the time run out, report an error
from the other side, and let the storage go on.

**Acceptance Scenarios**:

1. **Given** a call whose time is up while the storage is paused, **When** the
   other side reports an error and the storage goes on, **Then** the result is
   **Limit of minutes** and all parts are there.
2. **Given** a call that has already ended for another reason, such as a caller
   that gave up, **When** an error follows while the last parts are stored,
   **Then** the first reason stays the result.
3. **Given** a call that is over and still stores its last parts, **When** an
   editor selects **End call**, **Then** the first reason stays the result.
4. **Given** a call that is over and still stores its last parts, **When** a new
   version goes live, **Then** the first reason stays the result.
5. **Given** a call that is still running, **When** a side reports an error,
   **Then** the call ends as an error, as today.

---

### User Story 2 - The transcript holds what was heard (Priority: P2)

As an editor or tester, I want to read what was said until the end, so that the
transcript fits the call.

**Why this priority**: The result matters more, but a missing start of an answer
makes the end of the call hard to follow.

**Independent Test**: Let a caller leave in the middle of a long answer.

**Acceptance Scenarios**:

1. **Given** Allegro is in the middle of an answer, **When** the caller leaves,
   **Then** the words heard until then are kept, and the part stops when it
   was heard last.
2. **Given** a part of which nothing was heard yet, **When** the call ends,
   **Then** it isn't kept.
3. **Given** a side is in the middle of a part, **When** a limit is reached or
   Allegro ends the call, **Then** the words heard until then are kept.
4. **Given** a side is in the middle of a part, **When** an editor selects **End
   call**, a new version goes live or an error ends the call, **Then** that part
   isn't kept, and all finished parts are.

### Edge Cases

- The storage stays slow or doesn't answer after the end of the call: the page
  shows the call as running until the last parts and the result are stored. Other
  calls can use its places in the meantime.
- **End call** while the storage doesn't answer: the call stops, and the page says
  that the end couldn't be stored yet, as today.
- The greeting isn't stored yet: the call hasn't begun, as today. The start waits
  for the greeting for up to a minute and is refused after that. Nothing of such a
  call is kept, and it holds its places until then.
- **End call** through another instance of the app while the last parts are
  stored: that instance can't know that the call is over, because nothing about it
  is stored yet. The result is then "cancelled", as today. There is more than one
  instance only while a new version of the app is rolled out.
- The storage doesn't say at the end of the call which version is live: its first
  answer counts.
- The app restarts while the last parts are stored: parts that aren't stored yet
  are lost and the call shows as interrupted, as today.

## Requirements

### Functional Requirements

- **FR-001**: The first reason that ends a voice call MUST be its result. An
  error, **End call** or a new live version that follows while the last parts are
  stored MUST NOT change it. A live version that changed before the end still
  gives the result "live version changed".
- **FR-002**: Every part that was finished before the end MUST be in the
  transcript, however long the storage takes to answer, as long as the app runs.
- **FR-003**: When a call ends normally in the middle of a part, the words heard
  until then MUST be kept, with the time at which the part started and the time
  at which it was heard last. This counts for both sides and for every normal end:
  the caller leaves, a limit is reached, or Allegro ends the call. After **End
  call**, a new live version or an error, the unfinished part MUST NOT be kept. At
  the edge the words can be a few off, as in #363.
- **FR-004**: The call itself MUST still end within two seconds of its limit of
  minutes, and **End call** MUST still answer within two seconds. The call MUST
  give its places back when it ends, not when the storage has answered.
- **FR-005**: The maintained documentation MUST say what happens to a part that
  is cut off and which reason is the result.

## Success Criteria

### Measurable Outcomes

- **SC-001**: The test from the issue fails before the correction and passes with
  it.
- **SC-002**: In every tested ending, a later error changes no result.
- **SC-003**: The existing tests for voice and text callers pass.

## Assumptions

- Written conversations with simulated callers aren't part of this issue. They
  have no part that is cut off, and they store each message before they go on.
  They share the code that stores the result, so **End conversation** doesn't
  change the result of a written conversation that is already over either.
- No result, text or setting is added.
