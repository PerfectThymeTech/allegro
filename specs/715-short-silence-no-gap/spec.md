# Feature Specification: A short silence before the handover is no gap

**Issue**: [#715](https://github.com/PerfectThymeTech/allegro/issues/715)

**Observed behavior**: The caller says "The order number is twelve." All words were
understood and order 12 exists, but the agent asks for the rest of the number. This happened
in all three recorded rounds of 2 January in `int` and costs a whole extra turn.

**Expected behavior**: The agent gets the plain words and answers at once. Only a request that
really misses words is marked as cut off.

**Cause**: The runtime marks the caller's words as cut off as soon as the last one ends any time
at all before the voice model hands the request over. But the voice model hands over only after
a short silence, so most complete requests get the mark.

**Effect**: In `int`, 87 of 273 requests (32 %) were marked with GPT-Live 1, and 198 of 308
(64 %) with GPT-Live 1.1, which hands over a little later.

```sdd-scope
{
  "repair": true,
  "expected": "The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.",
  "source": {
    "kind": "contract",
    "revision": "cec3b28d5abb2c361cf2a81a458b760bdc7bec11",
    "reference": "specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling",
    "authority": "The implemented contract of feature 007 records the caller's words as partial if the transcript hasn't caught up at the end of the wait. It details FR-024 of 007, which asks for the wait and the mark only if the latest speech is still being transcribed. Issue 715 decides when that is the case."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators see one more field in a log event, and the share of marked requests is counted by the new rule."},
    "intentChanged": {"value": "yes", "fact": "The contract of feature 007 counts a transcript as complete only if it reaches the moment of the handover. Issue 715 replaces this with a limit of 1.5 seconds."},
    "interaction": {"value": "no", "fact": "No page, control, text or layout changes."},
    "interface": {"value": "yes", "fact": "The log event test.delegation gets one optional field with the gap in seconds, and its field untranscribed follows the new rule."},
    "data": {"value": "no", "fact": "No stored field, format or allowed value changes. The history of a voice call is only kept in memory."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The mark is fixed text and allows no action. No trust boundary changes."},
    "privacy": {"value": "no", "fact": "The log gets only a length of time, no words and nothing about the caller."},
    "breaking": {"value": "no", "fact": "Existing versions, settings and queries work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-order-number-recognition` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "Agents ask for the rest of a number that was complete"

**Restores**: FR-024 of [specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md),
with its contract for the [handling of a delegation](../007-shared-conversation-history/contracts/voice-live.md#delegation-handling).
The mark itself stays as [#556](../556-partial-voice-request/spec.md) describes it.

## User Scenarios & Testing

Acceptance scenarios: the numbered cases under the two user stories cover complete requests, requests with missing words, words that arrive during the wait, the log and the query.

### User Story 1 - A complete request is answered at once (Priority: P1)

As a caller, I want an answer when I have said everything, so that I don't have to repeat a
number that was understood.

**Why this priority**: It is the reported fault and affects most voice requests.

**Independent Test**: Say a complete sentence, hand over after a short silence and look at
what the agent gets.

**Acceptance Scenarios**:

1. **Given** the last word ends 0.7 seconds before the handover, **When** the request is
   handled, **Then** the agent gets the plain words without the mark, and the runtime doesn't
   wait, also if a wait is configured.
2. **Given** the last word ends 2 seconds before the handover and no more words arrive,
   **When** the configured wait ends, **Then** the words are marked as cut off, as today.
3. **Given** the last word ends 2 seconds before the handover, **When** the missing words
   arrive during the wait, **Then** the work starts at once and nothing is marked.

---

### User Story 2 - Check the limit with real calls (Priority: P2)

As an operator, I want to see in the log how large the gap was, so that I can check whether
1.5 seconds is the right limit.

**Why this priority**: The limit is a first value. Real calls show whether it fits.

**Independent Test**: Handle a request and read its log event and the query P4.

**Acceptance Scenarios**:

1. **Given** a request with words, **When** it ends, **Then** its log event has the gap in
   seconds and says by the new rule whether words are missing.
2. **Given** the query P4 in the monitoring runbook, **When** it runs, **Then** it shows the
   share of marked requests and how large the gaps are.

### Edge Cases

- The gap is exactly 1.5 seconds: not marked, because only more than 1.5 seconds counts.
- The last word ends after the handover: the gap is 0.
- No word of the request has arrived yet: there is nothing that could be complete. The runtime
  waits as today, the log says that words are missing and names no gap. Words of an earlier
  request that was already handled don't count.
- Earlier words that never became a request count to this one, as in #556.

## Requirements

### Functional Requirements

- **FR-001**: The words of a voice request MUST count as cut off only if the last transcribed
  word ends more than 1.5 seconds before the handover.
- **FR-002**: The runtime MUST wait for missing words only while FR-001 holds. A request
  within the limit MUST NOT wait, whatever wait is configured.
- **FR-003**: If words are still missing at the end of the wait, the mark MUST appear as
  #556 requires.
- **FR-004**: A request without any transcribed word MUST be waited for and counted as today.
- **FR-005**: The log event of a voice request MUST say by the new rule whether words are
  missing. If the request has words, it MUST also name the gap in seconds. It MUST NOT contain
  words.
- **FR-006**: The documents that describe the wait, the log event and the query P4 MUST
  describe the new rule.

## Success Criteria

### Measurable Outcomes

- **SC-001**: With a last word 0.7 seconds before the handover, an automated test sees no mark,
  no wait and the plain words. It fails before the change.
- **SC-002**: With a last word 2 seconds before the handover, an automated test sees the mark
  as today. The tests of #556 pass with gaps above the limit.
- **SC-003**: In `int`, the caller "Tone check caller 30 Dec" (order 12) gets the answer at
  once, and the share of marked requests is far below 64 %. This is checked after the rollout.

## Assumptions

- Up to 1.5 seconds of speech that is really missing is no longer marked or waited for. The
  issue accepts this by setting the limit.
- The limit is fixed in the code. The issue asks for a field in the log to check it, not for
  a setting.

## Out of scope

- The configured wait and its values, also the value 0 in `int`.
- What the agents are told to do with a marked request, and how the mark looks.
