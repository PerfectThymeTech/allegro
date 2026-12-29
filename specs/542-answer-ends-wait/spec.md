# Feature Specification: In a voice call, the answer is heard and ends the wait

**Issue**: [#542](https://github.com/PerfectThymeTech/allegro/issues/542)

**Observed behavior**, two cases in voice calls:

1. **The answer gets lost.** Allegro says that it is still working, the caller asks
   "Are you still checking?", and the answer never comes. The caller hears only that
   Allegro is still looking into it, and gives up. As text, the same words get an
   answer in 3 seconds. This happened in a session of a person and in one of three
   simulated calls.
2. **Allegro is "still working" after its answer.** The caller waits for more, nothing
   comes, and after 30 seconds of silence Allegro says goodbye and hangs up. Words
   about waiting also run into the answer, and Allegro reads an internal note aloud
   ("The application is working on it").

**Expected behavior**: An answer that the caller didn't hear comes again once the
caller has finished speaking, unless a newer request has replaced it. Words about
waiting come before the answer and are separate from it. After the answer, nothing
says that work is still going on. The internal note is never spoken.

**Cause**: The voice model drops what it hasn't begun to say when the caller speaks,
and the application still records the answer as delivered. It also gets the words
about waiting and the answer one shortly after the other, and can say them together
or in another order. The answer is held back only for a recent remark of the
application, not for a progress report of an agent.

**Evidence**: The calls in `int` in the issue, and the order of the events on
`714a091f` with the tests' stand-in for the voice model. In each row, no word of the
remark or report had been spoken when the answer was ready.

| Sent before the answer | How long the answer waits today |
| --- | --- |
| A remark of the application | 2 seconds, the existing limit |
| A progress report of an agent | Not at all |
| A remark, then the report that the work is completed | Not at all, also not for the remark |
| A remark sent more than 2 seconds earlier | Not at all, the existing limit has passed |

I can't see which of these rows happened in the calls in `int`. That the voice model
drops an unspoken answer when the caller speaks is the most likely cause of the lost
answer; the logs hold no proof.

```sdd-scope
{
  "repair": true,
  "expected": "In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.",
  "source": {
    "kind": "contract",
    "revision": "714a091f437e4d0c0e5c2fe49a21629d1b010e23",
    "reference": "specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence",
    "authority": "The wait sequence of the implemented feature 008 has remarks only while there is no answer, then the answer. It details FR-024 of 008. FR-016 of feature 006 requires the update at the handover to be quiet and not spoken."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear the words about waiting and the answer in another order."},
    "intentChanged": {"value": "yes", "fact": "Sending a lost answer again is new, and the voice model's own words now count as the first remark of FR-024 of feature 008."},
    "interaction": {"value": "no", "fact": "No control, page text or layout changes. Only the spoken order in a voice call changes."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and settings stay the same. Only fixed texts sent to the voice model change, and one log event is added."},
    "data": {"value": "no", "fact": "No stored field or format changes. The existing record of an answer that was not delivered now also covers a lost first part."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Permits, connections and checks stay the same."},
    "privacy": {"value": "no", "fact": "The new texts are fixed, and the new log event holds a reason but no words of a call."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-allegro-voice-call` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "In a voice call, the answer gets lost behind 'I'm still working on it'"

**Restores**: FR-024 of [specs/008-allegro-platform-hardening](../008-allegro-platform-hardening/spec.md)
and FR-016 of [specs/006-modality-aware-agents](../006-modality-aware-agents/spec.md).

Acceptance scenarios: User Story 1 has the lost answer, User Story 2 the wait before and after the answer, User Story 3 the remarks and User Story 4 the internal note.

## Clarifications

### Session 2026-12-29

All answers and decisions are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8179923198).

- Q1: Does "no sentence is cut in two" also cover how the transcript divides a
  sentence between two agents? → A: No, only what the caller hears.
- Q2: Should this issue also change that such a call counts as "Resolved"? → A: No,
  the rule stays. A different rule gets its own issue.
- Q3: Should the fixed sentence "I could not finish that, please try again." be
  treated like an answer? → A: Yes.
- Decision 1: An answer counts as spoken only when words of the voice model follow
  it. If the caller speaks before that, or no word comes in time, it isn't delivered.
  The existing record "not delivered" is used. The first version allowed 2 seconds;
  [this comment](https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8182537362)
  corrects it, because an answer could be spoken twice: the first word has 4 seconds, and
  later words still count if they come before the second attempt and the caller hasn't
  spoken since the answer was sent.
- Decision 2: It is sent again, once, as soon as the caller has finished speaking,
  but not if a newer request has started. Only the first part needs this.
  [A later comment](https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8184183134)
  corrects the rule for the later parts: late words of the request itself don't drop them.
- Decision 3: Words of the voice model itself since the request count as the first
  remark. The next remark comes 10 seconds after those words.
- Decision 4: A log event says that an answer was sent again or not delivered, with
  the reason and without words.
- Q: When exactly is the answer sent again? → A: Once neither the caller nor the voice
  model is speaking (agent decision Q4).
- Q: What if the voice model says words of its own when the answer is ready? → A: The
  answer waits for their end like for a remark (agent decision Q5).
- Q: From when do own words count as the first remark? → A: From the end of the
  caller's words. No remark comes earlier than today (agent decision Q6).
- Q: Is the failure sentence also sent again? → A: Yes, once (agent decision Q7).
- Q: Does the fixed sentence for an unclear request follow the same rules? → A: Yes, it
  is the answer to a vague request (agent decision Q8).

### Decided in issue #542

- The answer waits until an earlier remark or progress report has been spoken,
  within the limits that exist today.
- The first part of the answer tells the voice model that this is the complete
  answer and that it must not mention waiting afterwards.
- The quiet update gets words that nobody would read aloud.
- The tests check the order of the events. The maintainer's Copilot app checks in
  `int` what is really said, with a simulated caller after the next deployment.

## User Scenarios & Testing

### User Story 1 - The caller hears the answer (Priority: P1)

As a caller, I want to hear the answer even if I spoke just when it came.

**Why this priority**: Without the answer the call is worthless, and the caller can't
know that there was one.

**Independent Test**: Let the caller speak right after the answer was sent, and check
what the voice model gets next.

**Acceptance Scenarios**:

1. **Given** an answer that was sent, **When** the caller speaks before the voice model
   says a word, **Then** the answer is sent once more after the caller has finished.
2. **Given** an answer that was sent, **When** no word of the voice model comes within
   4 seconds, **Then** the answer is sent once more.
3. **Given** an answer that isn't spoken after the second time either, **When** the
   same limits have passed, **Then** it isn't sent again and the shared history says
   that it wasn't delivered.
4. **Given** an answer that wasn't spoken, **When** a newer request has started,
   **Then** it isn't sent again and the shared history says that it wasn't delivered.
5. **Given** an answer of which the voice model says words, **When** the caller speaks
   afterwards, **Then** the answer isn't repeated.
6. **Given** an answer that is sent again or not delivered, **When** the log is read,
   **Then** it has one event for it with the reason and without words of the call.
7. **Given** an answer without a word in 4 seconds, **When** the voice model says
   something before the answer is sent again and the caller hasn't spoken since it was
   sent, **Then** the answer counts as heard: it isn't sent again, there is no event, and
   its later parts follow.
8. **Given** an answer that the caller interrupted before its first word, **When** the
   voice model reacts to the caller, **Then** the answer is still sent once more.

---

### User Story 2 - The caller knows that it is their turn (Priority: P1)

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
5. **Given** an answer while nothing is being spoken and no earlier remark or report
   is unspoken, **When** it is ready, **Then** it is sent at once, as today.
6. **Given** a request whose work fails or that is unclear, **When** the fixed sentence
   for it is sent, **Then** scenarios 1 to 4 and User Story 1 apply to it as well.

---

### User Story 3 - Fewer remarks in the way (Priority: P2)

As a caller, I don't want to hear twice that Allegro is working on it.

**Why this priority**: The second remark comes just when the answer is ready, and so
causes the other two problems.

**Independent Test**: Let the voice model say something after the request and check
when the first remark comes.

**Acceptance Scenarios**:

1. **Given** a request, **When** the voice model says something itself before the first
   remark, **Then** the first remark comes 10 seconds after its last words.
2. **Given** a request, **When** the voice model says nothing itself, **Then** the
   remarks come at the times of today.

---

### User Story 4 - Internal notes stay unspoken (Priority: P2)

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
  as today. If the limit comes before an answer can be sent again, it isn't delivered.
- The caller speaks while the answer waits for earlier words: the answer is sent, and
  User Story 1 decides whether it was heard.
- The call ends while the application waits for the first word: the answer isn't sent
  again, isn't delivered, and the goodbye follows as today.
- The voice model is still saying words of its own when the answer is ready: the answer
  waits for their end like for a remark, so that they don't count as the answer.
- Words of the voice model that follow the answer but don't belong to it can't be told
  apart. The answer then counts as spoken.
- The first word comes only after the answer was sent again: the caller can hear the
  answer twice. In the logs of `int`, no first word took longer than 2.35 seconds.
- Another request of the same caller is still open: its remarks go on, because the
  text in the answer speaks only of the request that was answered.
- An answer with the longest allowed first part: the added text fits within the
  limits of a part, and no word of the answer is lost.
- A first part that isn't delivered: the later parts aren't sent either.

## Requirements

### Functional Requirements

- **FR-001**: An answer in a voice call MUST count as delivered only when words of the
  voice model follow its first part. It MUST count as not delivered if the caller
  speaks before that, or if no word comes within 4 seconds. Words that come later, but
  before the answer is sent again, MUST still count as its words, unless the caller has
  spoken since the answer was sent.
- **FR-002**: An answer that isn't delivered MUST be sent once more, as soon as nobody
  is speaking, within the time limit of the work. It MUST NOT be sent more than twice.
- **FR-003**: An answer MUST NOT be sent again when a newer request has started or the
  call is ending.
- **FR-004**: An answer that is finally not delivered MUST be in the shared history
  with the existing mark "not delivered", as a whole. New speech of the caller MUST
  still drop the later parts of a delivered answer, but late words of the request
  itself MUST NOT.
- **FR-005**: A log event MUST say that an answer was sent again or was not delivered,
  with the reason and without words of the call.
- **FR-006**: An answer MUST wait until every earlier remark and progress report, and
  the words that the voice model is saying, have been spoken, whatever state a report
  names. The limits of this wait MUST stay as they are today. When a limit is reached,
  the answer MUST be sent.
- **FR-007**: The first part of an answer MUST tell the voice model that this is the
  complete answer to this request and that it must not mention waiting afterwards.
  This MUST be a fixed text of the application without content of the caller. It MUST
  NOT appear in the history, the transcript or the records.
- **FR-008**: The fixed sentences after a failure ("I could not finish that, please try
  again.") and for an unclear request ("Please clarify your request.") MUST follow
  FR-001 to FR-003 and FR-005 to FR-007. As today, they aren't written into the history.
- **FR-009**: Words that the voice model says after the caller's request and before the
  first remark or report MUST count as the first remark, also when they come just before
  the request reaches the application. The next remark MUST come 10 seconds
  after the last of these words. All other times of the remarks MUST stay.
- **FR-010**: The quiet update MUST be an instruction that holds no sentence for a
  caller. Its setting MUST work as today.
- **FR-011**: Text chats, greetings and goodbyes MUST behave as today.
- **FR-012**: The documentation of the waits, the spoken parts, the quiet update and
  the log events MUST describe the new behavior.

## Success Criteria

- **SC-001**: In the tests, an answer that nobody heard is sent exactly twice, or once
  when a newer request has started. An answer that is spoken is sent exactly once.
- **SC-002**: In all tested orders of remark, report and answer, the answer is sent
  after the earlier words have been spoken or after the existing limit.
- **SC-003**: An answer reaches the voice model as early as today when nothing is being
  spoken and nothing is still unspoken.
- **SC-004**: In the check in `int` with a simulated caller, every answered request is
  heard, no call has words about waiting after the answer, and none has the words of
  the quiet update.

## Assumptions

- The voice model can still decide to say something else. The tests prove what it
  gets and when, and only SC-004 shows what it says.
- The texts that tell the voice model how to speak are part of the application, not
  of the editors' instructions.

## Non-goals

- New settings, longer limits for the words before an answer, or other times for the
  remarks than in FR-009.
- The transcript's rules for dividing a sentence, and the rule for "Resolved".
- Changes to the instructions of the agents or to the 30 seconds of silence.
- Fixed texts after a goodbye, and the greeting.
