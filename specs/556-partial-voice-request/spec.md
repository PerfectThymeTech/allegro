# Feature Specification: A voice request with missing words is always marked as partial

**Issue**: [#556](https://github.com/PerfectThymeTech/allegro/issues/556)

**Observed behavior**: The caller says "I want to change my address". When the wait of
0.5 seconds ends, only "I want to change my" has arrived as text. If the voice model
has already said "Sure, I'm on it", the shared history shows the caller's words as
complete.

**Expected behavior**: The history shows `[Caller, spoken] I want to change my [rest
not transcribed]`, whether or not the voice model spoke. The agent then knows that
something may be missing.

**Cause**: When the speaker changes, the caller's words so far are recorded as
complete. The gap is noticed only later, at the end of the wait, and then only words
that aren't recorded yet get the mark.

**Effect**: Small. The agent may answer a sentence that is cut off instead of asking for
the rest. In `int`, 2 of 17 voice requests since 28 December had a transcript that
hadn't caught up. How many of them lost the mark isn't known.

```sdd-scope
{
  "repair": true,
  "expected": "When the caller's transcript has not caught up at the end of the transcription wait, the caller's last recorded words of that request are marked as partial, also if they were recorded before because the voice model spoke.",
  "source": {
    "kind": "contract",
    "revision": "9ef7b69938c67f7e856642a7e06b778a1b1569c8",
    "reference": "specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling",
    "authority": "Step 3 of the implemented contract of feature 007: the pending caller speech is recorded as partial if the wait ended without catching up. It details FR-024 of 007, which requires the rest to be marked as untranscribed."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the text that an agent reads about a cut-off request changes, to what feature 007 already requires."},
    "intentChanged": {"value": "no", "fact": "FR-024 of feature 007 already asks for the mark without an exception for a voice model that speaks."},
    "interaction": {"value": "no", "fact": "No control, page text or layout changes."},
    "interface": {"value": "no", "fact": "The mark, messages, log codes and settings exist already and stay the same."},
    "data": {"value": "no", "fact": "No field, format or allowed value changes. The history of a voice call is only kept in memory."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The mark is fixed text and allows no action."},
    "privacy": {"value": "no", "fact": "No further words are kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-partial-marking` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "A voice request with missing words isn't always marked as partial"

**Restores**: FR-024 of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md).

## User Scenarios & Testing

### User Story 1 - The agent knows that words are missing (Priority: P1)

As a caller, I want the agent to notice that my sentence was cut off, so that it can ask
for the rest instead of answering half a request.

**Why this priority**: It is the whole repair.

**Independent Test**: Let the voice model speak after the caller's first words, end the
wait without the rest, and read what the agent gets.

**Acceptance Scenarios**:

1. **Given** the voice model spoke after the caller's words and before the request
   reached the runtime, **When** the wait ends and the transcript hasn't caught up,
   **Then** the agent gets the caller's words marked as partial.
2. **Given** the voice model speaks during the wait, **When** the wait ends and the
   transcript hasn't caught up, **Then** the agent gets the same.
3. **Given** a request marked as partial, **When** the missing words arrive later,
   **Then** they are recorded as an entry of their own, as today, and the mark stays.
4. **Given** the voice model spoke, **When** the transcript catches up within the wait,
   **Then** nothing is marked, as today.

### Edge Cases

- The caller's words are split into several entries, because the voice model spoke
  between them: only the last one gets the mark, since the missing words follow it.
- No word of the new request has arrived: the words of an earlier request that was
  already handled stay as they are.
- The caller said something earlier that never became a request, and no word of the new
  request has arrived: the runtime already counts those words to the new request, so
  they get the mark.
- The history was condensed before the wait ended, and the words are now only in the
  summary: there is no entry left to mark.

## Requirements

### Functional Requirements

- **FR-001**: If the caller's transcript hasn't caught up with a voice request when the
  wait ends, the caller's last recorded entry of this request MUST be marked as partial,
  also if it was recorded before because the voice model spoke.
- **FR-002**: At most one entry per request MUST get the mark. Entries of requests that
  were already handled MUST stay as they are.
- **FR-003**: If the transcript catches up within the wait, no entry MUST be marked.
- **FR-004**: Words that arrive after the wait MUST be recorded as today, and the order
  of the history, the length of the wait and the log events MUST stay as they are.

A request gets every entry of the caller that began no later than the request and that no
earlier request got. The runtime already uses this rule to collect the words of a
request.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In the automated tests at the voice endpoint, the agent gets the mark if
  the voice model spoke before the request and if it spoke during the wait. Both cases
  fail before the change.
- **SC-002**: The automated tests cover each edge case above except condensing, and the
  existing voice tests pass.

## Assumptions

- The mark stays when the missing words arrive later, as it does today for words that
  weren't recorded before.
- `docs/conversation-endpoints.md` already describes the expected behavior and needs no
  change.

## Out of scope

- The length of the wait, and why transcripts arrive late.
- Adding late words to the marked entry.
