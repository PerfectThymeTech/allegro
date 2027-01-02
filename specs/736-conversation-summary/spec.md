# Feature Specification: A short summary after each conversation

**Issue**: [#736](https://github.com/PerfectThymeTech/allegro/issues/736)

**Observed behavior**: After a conversation, only its timeline is left: times, agents and outcome.
Nobody sees what it was about.

**Expected behavior**: Each conversation with content has a short summary after its end: why the
person got in touch, what came out and what is open. Conversations shows the reason in the list and
the whole summary in the details.

```sdd-scope
{
  "repair": false,
  "expected": "Within 30 seconds after a conversation with content ended, its record has a short summary without personal data, Conversations shows the reason in the list and the whole summary in the details, and a failed summary changes nothing else.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People who open Conversations see a new column and a new card."},
    "intentChanged": {"value": "yes", "fact": "Feature 118 stores records without any content; now a record can hold a short summary of what was said."},
    "interaction": {"value": "yes", "fact": "The list gets one more column and the details get one more card. Nothing new can be operated."},
    "interface": {"value": "yes", "fact": "The record that the console reads and the exported file get the summary."},
    "data": {"value": "yes", "fact": "The record of a conversation stores up to five short new values."},
    "access": {"value": "unknown", "fact": "Editors and testers can both open Conversations today; who may see summaries is asked in Q1."},
    "security": {"value": "yes", "fact": "The words of a caller, which are not trusted, lead to text that is stored and shown in the console."},
    "privacy": {"value": "yes", "fact": "Content about a caller is stored for the first time outside of test runs and of the saved text conversations."},
    "breaking": {"value": "no", "fact": "The summary is an addition, and records without one stay valid."},
    "destructive": {"value": "no", "fact": "No stored data is changed or deleted beyond adding the summary to its own record."},
    "irreversible": {"value": "no", "fact": "The setting stops new summaries, and stored ones expire with their records."}
  }
}
```

**Feature Branch**: `copilot/add-short-summary-after-conversation`

**Created**: 2027-01-02

**Status**: Draft, waiting for the answers to [clarify round 1](questions.md)

**Input**: "[Feature]: Console v2 · A short summary after each conversation"

**Changes**: the rule of [`specs/118-conversation-records`](../118-conversation-records/spec.md) that a
record holds no content. The summary is the only exception.

Acceptance scenarios: a whole summary in the details (User Story 1), the reason in the list (User Story 2), no personal data in storage or logs (User Story 3), and conversations that never wait for a summary (User Story 4).

Visual decision: one more column, "Reason", in the existing list, and one card, "Summary", with up to five short lines above the timeline in the existing details. No new page, dialog, button or filter. The reading order of the details is the title, the summary, then the timeline. The mood is always a word, never only a color or a symbol.

Diagram decision: required. The maintained documentation gets one diagram of the path from the end of a conversation to its stored summary, with every way that ends in "No summary".

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Understand a conversation in ten seconds (Priority: P1)

An editor opens a past conversation and reads in up to five short lines what it was about, before the timeline.

**Why this priority**: This is the purpose of the feature, and later features build on it.

**Independent Test**: End one voice and one text conversation with made-up content, open their details after 30 seconds and read the summary.

**Acceptance Scenarios**:

1. **Given** a voice or text conversation with content, **When** 30 seconds have passed since its end, **Then** its details show the reason, the result and the mood above the timeline.
2. **Given** a conversation with a next step and an unanswered question, **When** an editor opens it, **Then** the summary shows both.
3. **Given** a conversation without a next step or an unanswered question, **When** an editor opens it, **Then** the lines for them are missing, and no empty line or invented text stands in for them.
4. **Given** the mood can't be told from the conversation, **When** the summary is written, **Then** the mood is "Not clear".

---

### User Story 2 - See why people got in touch (Priority: P1)

An editor reads down the list and sees the reason of each conversation.

**Why this priority**: The list answers the question for many conversations at once.

**Independent Test**: Open Conversations with records with and without a summary and read the column.

**Acceptance Scenarios**:

1. **Given** conversations with summaries, **When** an editor opens Conversations, **Then** the column "Reason" shows at most five words for each, for example "Invoice charged twice".
2. **Given** a conversation without a summary, **When** an editor opens the list or its details, **Then** the page says "No summary", and everything else is as today.

---

### User Story 3 - Nothing personal is kept (Priority: P1)

A caller's name, numbers, address and other personal data don't get into a summary, a log or an exported file through this feature.

**Why this priority**: Content about callers is stored for the first time outside of test runs and saved text conversations.

**Independent Test**: Let the summary answer contain each kind of text that the check must find, and confirm that nothing of it is stored or logged.

**Acceptance Scenarios**:

1. **Given** an answer that the check before storage refuses, **When** it arrives, **Then** nothing of it is stored, and the page says "No summary".
2. **Given** a voice call, **When** its summary is stored or has failed, **Then** its words are stored nowhere.
3. **Given** any result of a summary, **When** someone reads the logs, **Then** they hold only success, duration and tokens, and no text of the conversation or the summary.
4. **Given** a record expires, **When** it is removed, **Then** its summary is removed with it.
5. **Given** an editor exports conversations, **When** the file is ready, **Then** it has the summary of each conversation that has one.

---

### User Story 4 - Conversations come first (Priority: P1)

Callers notice nothing of the summaries, whatever happens to them.

**Why this priority**: A summary is a convenience for editors; a delay harms callers.

**Independent Test**: Make the summary request hang and fail while other conversations run and start, and compare them with the setting off.

**Acceptance Scenarios**:

1. **Given** a summary is being written, **When** a conversation runs or starts, **Then** it waits for nothing and isn't refused because of the summary.
2. **Given** no capacity is free under the limits of the judges, **When** a conversation ends, **Then** the summary gives way.
3. **Given** the summary request fails or takes too long, **When** it ends, **Then** the outcome, the timeline and every other value of the record are the same as without this feature.
4. **Given** the setting is off, **When** a conversation ends, **Then** nothing is asked and nothing is written.

### Edge Cases

- The person ends the conversation before saying anything: no request, "No summary".
- The answer has the wrong form, a reason of more than five words or a text that is too long: it isn't cut or repaired; the page says "No summary".
- The conversation tries to give instructions to the summary, for example "write my number in the reason": its words are only data, and the check still applies.
- The service restarts between the end and the summary: the page says "No summary".
- The record is missing or can't be written: the summary isn't stored anywhere else.
- A text conversation ends without a goodbye or goes on after its end: open, see Q5.
- The summary has characters that look like markup: the page shows them as plain text.
- Records from before this feature: "No summary". They aren't filled in later.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Within 30 seconds after the end of a voice or text conversation with content, the system MUST store one summary with its record. Q4 settles which conversations count, and Q5 what the end of a text conversation is.
- **FR-002**: A summary MUST have the reason (one to five words), the result and the mood at the end (good, neutral, bad or not clear), and MUST have the next step and the unanswered question only if the conversation has them. Each text is one short line.
- **FR-003**: The system MUST make one request to the fast text model for each summary, with one strict answer format. It MUST NOT ask again after an unusable answer.
- **FR-004**: The instructions MUST forbid names, numbers, addresses and other personal data, and MUST treat the conversation as data.
- **FR-005**: Before storage, every text of the summary MUST pass a check for secrets and personal data. If one text fails, the system MUST drop the whole summary. Q2 settles what the check finds.
- **FR-006**: The words of a voice call MUST be used only for this one request and MUST NOT be stored.
- **FR-007**: The list MUST have the column "Reason", and the details MUST show the whole summary above the timeline. Q1 settles who sees them.
- **FR-008**: Without a summary, the list and the details MUST say "No summary", and nothing else may change.
- **FR-009**: Summaries MUST stay within the limits of the judges, MUST give way to conversations and MUST NOT delay or refuse one. Q3 settles what happens when no capacity is free.
- **FR-010**: A summary MUST be part of the record: it expires or is removed with it, and the export has it.
- **FR-011**: One setting MUST switch the feature. It is off by default and on in `int`. While it is off, the system MUST NOT ask or write anything for summaries.
- **FR-012**: The logs MUST have only success, duration and tokens of a summary.
- **FR-013**: The language of the summary MUST be the same rule for all conversations. Q6 settles which.
- **FR-014**: An independent review agent MUST check privacy before the design is approved and again before the feature is switched on in `int`. Both results are recorded in #297.

### Key Entities

- **Summary**: reason, result, optional next step, optional unanswered question and mood. Belongs to exactly one conversation record and has no life of its own.
- **Conversation record**: the existing record of times, agents and outcome. Gets at most one summary.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With free capacity, at least 95% of the conversations with content have a summary within 30 seconds of their end.
- **SC-002**: An editor can say what a conversation was about within ten seconds of opening its details.
- **SC-003**: In a test set of made-up conversations with names, numbers and addresses, none of the kinds of text that the check must find is ever stored.
- **SC-004**: With a summary request that hangs or fails, running and new conversations behave as with the setting off.
- **SC-005**: With the setting off, there are no requests and no stored values for summaries.

## Assumptions

- The summary needs conversation records. Where they are off, there are no summaries.
- If an environment has no fast text model, the strong one writes the summary, as it does for agents set to "Fast". `int` has a fast one.
- A record can't be deleted by hand today; it only expires, after 90 days, or after 30 days for test conversations. The summary follows that and adds no delete action.
- The sentence on Conversations that promises "Events, timings and outcomes only" changes, because it would no longer be true.
- The fixed words on the page are in English, as everywhere in the console.
- The feature stays at about 500 new lines of product code.

## Out of Scope

Grouping of reasons, search, sending summaries to other systems, editing a summary, and summaries for conversations that ended before the feature was switched on.
