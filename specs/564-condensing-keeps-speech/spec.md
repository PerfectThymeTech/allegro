# Feature Specification: Words spoken while a long call is condensed stay in the history

**Issue**: [#564](https://github.com/PerfectThymeTech/allegro/issues/564)

**Observed behavior**: In a long voice call, the runtime replaces the oldest part of the
history with a short account that a model writes. That takes a few seconds. If the caller
says "Please change my address" in the meantime, the sentence is missing from the history
afterwards. No agent sees it, and no log event shows the loss.

**Expected behavior**: The sentence is in the history, at its place in the order of the
call, and the agents get it.

**Cause**: The runtime chooses what stays in the history before the model writes the
account, and builds the new history only from this choice. Words recorded after the choice
are dropped.

**Effect**: Rare. It needs a history of more than 192 KiB, or close to 2,048 entries, and
words that are recorded during these few seconds.

```sdd-scope
{
  "repair": true,
  "expected": "Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.",
  "source": {
    "kind": "contract",
    "revision": "cec3b28d5abb2c361cf2a81a458b760bdc7bec11",
    "reference": "specs/007-shared-conversation-history/contracts/shared-history.md#recording",
    "authority": "Recording rules of the implemented contract of feature 007: transcripts of the caller and the voice assistant are recorded as entries, and condensing replaces only the condensed range. They detail FR-003 of 007, which requires all speech in the history, and FR-016, which condenses only the oldest parts."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the history that an agent reads after condensing changes, to what feature 007 already requires."},
    "intentChanged": {"value": "no", "fact": "FR-003 of feature 007 already requires all speech in the history, without an exception for the time of condensing."},
    "interaction": {"value": "no", "fact": "No control, page text or layout changes."},
    "interface": {"value": "no", "fact": "Messages, log events and settings stay the same."},
    "data": {"value": "no", "fact": "No field, format or allowed value changes. The history of a voice call is only kept in memory."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The words are the same untrusted content as every other entry and allow no action."},
    "privacy": {"value": "no", "fact": "The words are kept and sent like all other words of the call, only in memory and to the same agents."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-condensed-call-history-loss` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "Words spoken while a long call is condensed are lost"

**Restores**: FR-003 of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md).

## User Scenarios & Testing

### User Story 1 - The agent knows what I said in the meantime (Priority: P1)

As a caller in a long call, I want everything I say to reach the agent, so that I don't
have to repeat it.

**Why this priority**: It is the whole repair.

**Independent Test**: Record words while the account is being written, and read what the
agent gets afterwards.

**Acceptance Scenarios**:

1. **Given** the history of a call is being condensed, **When** the caller and the voice
   assistant speak and their words are recorded in the meantime, **Then** these words are
   in the history afterwards, in the order of the call, and the agent gets them.
2. **Given** words recorded in the meantime belong to a request that is still open,
   **When** the rest of that request isn't transcribed in time, **Then** its last words
   are marked as partial, as in any other request.
3. **Given** nothing is recorded in the meantime, **When** the history is condensed,
   **Then** the result is the same as today.

### Edge Cases

- The words began earlier in the call than entries that stay, because the transcript
  arrives late: they are placed by their start time, not at the end.
- The words began within the condensed part: they stay as spoken, after the account.
- The words take the new history over 256 KiB: the call ends as it does today when
  condensing can't get below the limit.
- The words fill the history up to its 2,048 entries: condensing still succeeds, because
  the account replaces at least one entry.
- Someone is still speaking when condensing ends: these words are recorded when the
  speaker changes or the next request arrives, as today.

## Requirements

### Functional Requirements

- **FR-001**: Every entry that is recorded while the history of a voice call is being
  condensed MUST be in the history afterwards, unchanged and in the order of the call.
- **FR-002**: Condensing MUST replace only the entries that the account was written from.
- **FR-003**: The mark for missing words
  ([#556](https://github.com/PerfectThymeTech/allegro/issues/556)) MUST work for words
  recorded in the meantime.
- **FR-004**: If nothing is recorded in the meantime, the condensed history MUST be the
  same as today. The limits of the history, what happens when they are exceeded, the
  messages and the log events MUST stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: An automated test records words of the caller and the voice assistant while
  the account is being written. The agent gets all of them in order. The test fails
  before the change.
- **SC-002**: Automated tests cover the mark for missing words, the case with nothing
  recorded, and each edge case above except the last one, which doesn't change.

## Assumptions

- The mark for missing words comes with the open pull request
  [#558](https://github.com/PerfectThymeTech/allegro/pull/558). It must be in `main`
  before this change is built.
- In a text conversation, nothing is recorded while the history is condensed, so its
  behavior doesn't change.

## Out of scope

- When condensing starts, how much it condenses, and how long it takes.
- A second condensing right away because of the new words. The next check covers them.
