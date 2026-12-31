# Feature Specification: A simulated caller that says nothing for a moment stays in the call

**Issue**: [#682](https://github.com/PerfectThymeTech/allegro/issues/682)

**Observed behavior**: In `int`, a simulated voice caller said "One moment, I have to
look for it." and Billing Desk answered "Sure, no problem." 3.6 seconds later the call
ended as "Error", although the agents did nothing wrong. The log says `failed` without a
reason. It was 1 of 40 calls. The likely cause isn't proven: the caller's text model chose
to go on without any words, and that ends the call today.

**Expected behavior**: A caller that goes on without words waits, and its call goes on. If
an answer of the caller's model can't be used for another reason, the model is asked once
more. Only then the call ends, and its log entry names the reason.

```sdd-scope
{
  "repair": true,
  "expected": "A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.",
  "source": {
    "kind": "spec",
    "revision": "commit:cf43aaf7dc5813b4ed157921cc247d87be52fe64",
    "reference": "specs/363-voice-callers/spec.md#FR-007",
    "authority": "Approved and merged spec of issue 363: the endings of a call, and that a silent caller doesn't end it during an answer."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Calls that end as Error today go on, and people see this in Quality."},
    "intentChanged": {"value": "yes", "fact": "The approved specs of issues 156 and 363 end the conversation at the first answer that can't be used; now the model is asked once more."},
    "interaction": {"value": "no", "fact": "The pages, their texts and their endings stay as they are."},
    "interface": {"value": "yes", "fact": "The messages and codes between console and runtime stay, but the documented rule for an answer that can't be used changes, and the log event gets a reason code."},
    "data": {"value": "no", "fact": "Nothing new is stored, as the issue asks."},
    "access": {"value": "no", "fact": "Sign-in, roles and permits are untouched."},
    "security": {"value": "no", "fact": "The same instructions and the same data go to the same model; what Allegro said stays data."},
    "privacy": {"value": "no", "fact": "The log gets one code from a fixed list and never any text of the conversation."},
    "breaking": {"value": "no", "fact": "The current console already understands a caller that waits, and all codes that it gets exist today."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-caller-silence-error`

**Created**: 2026-12-31

**Status**: Draft

**Input**: "[Bug]: A simulated caller that says nothing for a moment ends the call with an error"

**Restores**: FR-007 of [`specs/363-voice-callers`](../363-voice-callers/spec.md): a call
ends only with one of its named endings, and a caller that waits stays in the call.

**Changes**: the rule "Any other answer ends the conversation with an error" in FR-007 of
[`specs/156-try-text-caller`](../156-try-text-caller/spec.md), which also applies to voice
calls. Everything else in both specs stays.

Acceptance scenarios: a caller that goes on without words (User Story 1), a second request after an answer that can't be used (User Story 2), and the reason in the log (User Story 3).

## User Scenarios & Testing

### User Story 1 - A caller can say nothing for a moment (Priority: P1)

An editor runs simulated callers that behave like people. Some need a moment to look
something up.

**Why this priority**: This is the failure that was seen. It hides how the agents did.

**Independent Test**: Run a call with a stand-in for the caller's text model that goes on
with an empty message once. The call goes on.

**Acceptance Scenarios**:

1. **Given** a running voice call, **When** the caller's model answers that it goes on, but without words, **Then** the caller stays silent, the call goes on, and the caller is asked again later, as when it chose to wait.
2. **Given** such an answer, **When** the turns of the caller are counted, **Then** it isn't a turn, and it needs no second request.

---

### User Story 2 - One bad answer doesn't end the call (Priority: P1)

**Why this priority**: A single bad answer of the caller's model says nothing about Allegro.

**Independent Test**: Run calls with a stand-in whose answer can't be used once, and with
one whose answers can't be used twice in a row.

**Acceptance Scenarios**:

1. **Given** an answer that can't be used, **When** the second answer for the same turn is fine, **Then** the caller says it, and the call goes on.
2. **Given** two answers in a row that can't be used for the same turn, **When** the second one arrives, **Then** the call ends as failed, as today.
3. **Given** a second request, **When** it is sent, **Then** it has the same conversation as the first, and what Allegro said is in it only once.
4. **Given** a text conversation, **When** one answer can't be used or goes on without words and the second is fine, **Then** the conversation goes on; after two such answers it ends as an error, as today.

---

### User Story 3 - The log says why the model ended the call (Priority: P2)

**Why this priority**: Without the reason, the cause of such a call can only be guessed.

**Independent Test**: End calls with each reason and read their log entries.

**Acceptance Scenarios**:

1. **Given** a call that ended because of the caller's model, **When** an operator reads its log entry, **Then** it has the fixed code of the reason and no text of the conversation.
2. **Given** a call that ended in any other way, **When** an operator reads its log entry, **Then** it has no such code.

### Edge Cases

- The message has only spaces, or only marks that are never spoken: it has no words, so
  the caller waits.
- The caller reaches its goal or gives up without words: the call ends as it does today.
- The caller goes on without words again and again: it waits each time. The caller's limit
  of minutes and the limit of requests to the model still end the call.
- The two answers fail for different reasons: the log has the reason of the second one.
- The call is ended while the second request runs: nothing more is said or asked.
- The conversation is too long for the model: a second request can't help, so the call
  ends at once with this reason.

## Clarifications

### Session 2026-12-31

Answers of @marvinbuss in [the pull request](https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256340504):

- Q1: Which failures of the caller's model get the one second request in a voice call? → A: Every failure except a conversation that is too long. If the model is busy or can't be reached, the second request waits one second.
- Q2: What should happen in a text conversation when the answer can't be used, also when it goes on without words? → A: The runtime asks the model once more. After a second such answer the conversation ends as an error, as today. No change in the console.
- Q3: How long may both requests of one turn take together? → A: 30 seconds together. A request that uses up all of the time gets no second one.

## Requirements

### Functional Requirements

- **FR-001 No words means wait**: When a voice caller goes on without words that can be
  spoken, it waits. The call goes on by the rules for a caller that chose to wait.
- **FR-002 Asked once more**: When an answer of the caller's model can't be used for
  another reason, the model is asked once more for the same turn, with the same
  conversation. This includes an answer that is incomplete, not readable or too late, a
  refused request, and a model that is busy or can't be reached. In the last two cases, the
  second request waits one second. A conversation that is too long for the model gets no
  second request. A turn has at most two requests.
- **FR-003 Then it ends**: When the second answer can't be used either, the call ends as
  failed, with the same message to the console as today.
- **FR-004 Limits stay**: Second requests count toward the limit of 200 requests in a
  call. Both requests of a turn and the second between them take at most 30 seconds
  together, as one request today. If the first request uses up this time, there is no second
  one, and the call ends with this reason.
- **FR-005 Reason in the log**: When the caller's model ended the call, the event
  `evaluation.caller_voice` keeps its result `failed` and also names the fixed code of the
  last refusal. It never has text of the conversation. All other calls have no such code.
- **FR-006 Text conversations**: When an answer of a text caller's model can't be used,
  also because it goes on without words, the runtime asks the model once more within the same
  30 seconds. After a second such answer, the conversation ends as an error, as today. A
  busy or unreachable model stays as it is: the console already waits and asks again.
- **FR-007 Documentation**: The maintained documentation describes the wait, the second
  request and the reason in the log.

## Success Criteria

- **SC-001**: With a stand-in that goes on without words once, the call goes on. The same
  test fails before the fix.
- **SC-002**: With a stand-in whose answer can't be used once, the call goes on, and what
  Allegro said reaches the model once in each request.
- **SC-003**: With two such answers in a row, the call ends as today, and every such log
  entry has a code from the fixed list.
- **SC-004**: With a text caller whose answer can't be used once, the conversation gets its
  next message in the same request of the console.
- **SC-005**: Known test text appears in no log entry.

## Assumptions

- The issue names `domain/written_caller.py` for text. That part only describes a new
  caller for **Make simulated caller** and can't end a conversation. The next message of a
  text conversation comes from `domain/caller_turn.py`, so FR-006 is about that.
- The log event of a text conversation already names the code, so it stays.
- The console already handles a voice caller that waits, so it needs no change.

## Non-goals

- A change in the console, a new setting or a new stored field.
- A new run by itself after a call failed.
- **Make simulated caller** and the judges, which use the same model.

Visual decision: no new visual; the pages stay as they are.

Diagram decision: not required
