# Feature Specification: In a voice call, the answer ends the wait

**Issue**: [#542](https://github.com/PerfectThymeTech/allegro/issues/542)

**Observed behavior**: In a voice call, Allegro answers and then adds that it is
still working on it. The caller waits for more, nothing comes, and after 30
seconds of silence Allegro says goodbye and hangs up. Words about waiting also run
into the answer, and Allegro reads an internal note aloud ("The application is
working on it").

**Expected behavior**: Words about waiting come before the answer and are separate
from it. After the answer, nothing says that work is still going on, so the caller
knows that it is their turn. The internal note is never spoken.

**Cause**: The voice model gets the words about waiting and the answer one shortly
after the other, and can say them together or in another order. The answer is held
back only for a recent remark of the application. It isn't held back for a progress
report of an agent.

**Evidence**: The two calls in `int` in the issue, and the order of the events on
`714a091f` with the tests' stand-in for the voice model. In each case, no word of the
remark or report had been spoken when the answer was ready.

| Sent before the answer | How long the answer waits today |
| --- | --- |
| A remark of the application | 2 seconds, the existing limit |
| A progress report of an agent | Not at all |
| A remark, then the report that the work is completed | Not at all, also not for the remark |
| A remark sent more than 2 seconds earlier | Not at all, the existing limit has passed |

I can't see which of these cases happened in the calls in `int`.

```sdd-scope
{
  "repair": true,
  "expected": "In a voice call, words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.",
  "source": {
    "kind": "contract",
    "revision": "714a091f437e4d0c0e5c2fe49a21629d1b010e23",
    "reference": "specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence",
    "authority": "The wait sequence of the implemented feature 008 has remarks only while there is no answer, then the answer. It details FR-024 of 008. FR-016 of feature 006 requires the update at the handover to be quiet and not spoken."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear the words about waiting and the answer in another order."},
    "intentChanged": {"value": "no", "fact": "Features 006 and 008 already ask for remarks only during the wait and for a quiet update that is not spoken."},
    "interaction": {"value": "no", "fact": "No control, page text or layout changes. Only the spoken order in a voice call changes."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and settings stay the same. Only fixed texts sent to the voice model change."},
    "data": {"value": "no", "fact": "No stored field or format changes, and the new fixed text is not stored."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Permits, connections and checks stay the same."},
    "privacy": {"value": "no", "fact": "The new texts are fixed and hold no content of the caller."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-allegro-voice-call` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "In a voice call, Allegro says that it is still working after its answer,
and then both sides wait"

**Restores**: FR-024 of [specs/008-allegro-platform-hardening](../008-allegro-platform-hardening/spec.md)
and FR-016 of [specs/006-modality-aware-agents](../006-modality-aware-agents/spec.md).

## Clarifications

### Decided in issue #542

- The answer waits until an earlier remark or progress report has been spoken,
  within the limits that exist today.
- The first part of the answer tells the voice model that this is the complete
  answer and that it must not mention waiting afterwards.
- The quiet update gets words that nobody would read aloud.
- The tests check the order of the events. The maintainer's Copilot app checks in
  `int` what is really said, with a simulated caller after the next deployment.

## User Scenarios & Testing

### User Story 1 - The caller knows that it is their turn (Priority: P1)

As a caller, I want nothing about waiting after the answer, so that I go on talking
instead of waiting for more.

**Why this priority**: It happens in normal calls and ends them without a result.

**Independent Test**: Let an agent report progress and answer right after it, and
check the order of what the voice model gets.

**Acceptance Scenarios**:

1. **Given** a progress report that is being spoken, **When** the answer is ready,
   **Then** the answer is sent only after the report has been spoken.
2. **Given** a remark of the application that is being spoken, **When** the work is
   reported as completed and the answer is ready, **Then** the answer is sent only
   after the remark and the report have been spoken.
3. **Given** a remark or report of which no word comes, **When** the existing limit
   has passed, **Then** the answer is sent anyway.
4. **Given** an answer in several parts, **When** it is sent, **Then** its first part
   says that this is the complete answer to this request and that waiting must not be
   mentioned afterwards. The later parts don't repeat it.
5. **Given** an answer without an earlier remark or report, **When** it is ready,
   **Then** it is sent at once, as today.

---

### User Story 2 - Internal notes stay unspoken (Priority: P2)

As a caller, I want to hear only words that are meant for me.

**Why this priority**: The note confuses, but the call can still go on.

**Independent Test**: Hand a request to the agents and check the quiet update.

**Acceptance Scenarios**:

1. **Given** a request that is handed to the agents, **When** the quiet update is
   sent, **Then** it is an instruction to the voice model, without a sentence that
   could be said to a caller.
2. **Given** a version that switches the quiet update off, **When** a request is
   handed over, **Then** no quiet update is sent, as today.

### Edge Cases

- The work reaches its time limit while the answer waits: the answer is sent in time,
  as today.
- The caller interrupts while the answer waits: it is dropped, as today.
- Another request of the same caller is still open: its remarks go on, because the
  text in the answer speaks only of the request that was answered.
- An answer with the longest allowed first part: the added text fits within the
  limits of a part, and no word of the answer is lost.

## Requirements

### Functional Requirements

- **FR-001**: An answer in a voice call MUST wait until every earlier remark and
  progress report for the same request has been spoken, whatever state the report
  names.
- **FR-002**: The limits of this wait MUST stay as they are today. When a limit is
  reached, the answer MUST be sent.
- **FR-003**: The first part of an answer MUST tell the voice model that this is the
  complete answer to this request and that it must not mention waiting afterwards.
- **FR-004**: This text MUST be a fixed text of the application without content of the
  caller. It MUST NOT appear in the history, the transcript or the records.
- **FR-005**: The quiet update MUST be an instruction that holds no sentence for a
  caller. Its setting MUST work as today.
- **FR-006**: Answers without an earlier remark or report, text chats, greetings and
  goodbyes MUST behave as today.
- **FR-007**: The documentation of the waits and of the quiet update MUST describe the
  new behavior.

## Success Criteria

- **SC-001**: In all tested orders of remark, report and answer, the answer is sent
  after the earlier words have been spoken or after the existing limit.
- **SC-002**: An answer without an earlier remark or report reaches the voice model
  as early as today.
- **SC-003**: In the check in `int` with a simulated caller, no call has words about
  waiting after the answer, and none has the words of the quiet update.

## Assumptions

- The voice model can still decide to say something else. The tests prove what it
  gets and when, and only SC-003 shows what it says.
- The texts that tell the voice model how to speak are part of the application, not
  of the editors' instructions.

## Non-goals

- New settings, longer limits or other times for the remarks.
- Changes to the instructions of the agents or to the 30 seconds of silence.
- Fixed texts after a goodbye, and the greeting.
