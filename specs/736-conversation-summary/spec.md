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
  "expected": "Within 30 seconds after a conversation with content ended, its record has a short summary without known secrets, e-mail addresses, web links and digits, Conversations shows the reason in the list and the whole summary in the details, and a failed summary changes nothing else.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People who open Conversations see a new column and a new card."},
    "intentChanged": {"value": "yes", "fact": "Feature 118 stores records without any content; now a record can hold a short summary of what was said."},
    "interaction": {"value": "yes", "fact": "The list gets one more column and the details get one more card. Nothing new can be operated."},
    "interface": {"value": "yes", "fact": "The record that the console reads and the exported file get the summary."},
    "data": {"value": "yes", "fact": "The record of a conversation stores up to five short new values."},
    "access": {"value": "yes", "fact": "Only editors see summaries. Testers keep the page as it is today, and the server never sends them a summary."},
    "security": {"value": "yes", "fact": "The words of a caller, which are not trusted, lead to text that is stored and shown in the console."},
    "privacy": {"value": "yes", "fact": "Content about a caller is stored for the first time outside of test runs and of the saved text conversations."},
    "breaking": {"value": "no", "fact": "The summary is an addition, and records without one stay valid."},
    "destructive": {"value": "no", "fact": "No stored data is changed or deleted beyond adding the summary to its own record."},
    "irreversible": {"value": "no", "fact": "The setting stops new summaries and hides the stored ones, which expire with their records."}
  }
}
```

**Feature Branch**: `copilot/add-short-summary-after-conversation`

**Created**: 2027-01-02

**Status**: Approved; clarify round 1 and analyze round 1 are answered

**Input**: "[Feature]: Console v2 · A short summary after each conversation"

**Changes**: the rule of [`specs/118-conversation-records`](../118-conversation-records/spec.md) that a
record holds no content. The summary is the only exception.

Acceptance scenarios: a whole summary in the details (User Story 1), the reason in the list (User Story 2), as little personal data as possible (User Story 3), and conversations that never wait for a summary (User Story 4).

Visual decision: one more column, "Reason", in the existing list, and one card, "Summary", with up to five short lines and a short note that a model wrote them, above the timeline in the existing details. No new page, dialog, button or filter. The reading order of the details is the title, the summary, then the timeline. The mood is always a word, never only a color or a symbol.

Diagram decision: required. The maintained documentation gets one diagram of the path from the end of a conversation to its stored summary, with every way that ends in "No summary".

## Clarifications

### Session 2027-01-02

- Q1: Who sees the summaries? → A: only editors. The server never sends a summary to a tester, whose
  page stays as it is. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-007)
- Q2: What must the check before storage find? → A, changed: a known secret, an e-mail address or a
  web link drops the whole summary. A digit doesn't: each group of digits is replaced by "…" before
  the summary is stored. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-005 and SC-003)
- Q3: What happens if the limits of the judges leave no free place? → A: the system tries again until
  the 30 seconds are over, then "No summary". An unusable answer is never asked again. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-003 and FR-009)
- Q4: Do conversations of simulated callers and quality runs get a summary? → B: yes, all
  conversations. Judges go first. The record already says whether its conversation is a test, so the
  two can be kept apart later. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-001 and FR-009)
- Q5: When does a text conversation without a goodbye get its summary, and what if it goes on? → A:
  within 30 seconds after its waiting time is over. If it goes on, the old summary isn't shown, and a
  new one replaces it at the next end. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-001)
- Q6: In which language is a summary written? → A: always English. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810); covers FR-013)
- Limits from the same comment: the plan names the new lines of product code for each file, tests not
  counted, and says what could be left out. The limit itself is now 700 lines, see Q14. An
  independent review agent checks the privacy of the design before the approval: what is kept, for how
  long, who can read it, and what a log or an error can contain. Its result goes into the pull request.
- Q7: How long may a text of the summary be? → A: the reason at most five words and 60 characters,
  every other text one line of at most 160 characters. (agent decision Q7)
- Q8: What happens to a summary that is being written when a judge or a simulated caller needs its
  place? → A: nothing, it goes on. Who finds no free place waits and tries again, as today. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8306319256), who
  replaced the agent decision Q8; covers FR-009)
- Q9: Is a number with separators one group of digits? → A: yes, so "0151 234-567" becomes one "…",
  which shows nothing of its form. (agent decision Q9)
- Q10: What if a text has nothing but replaced digits? → A: it says nothing, so the answer is
  unusable, and the page says "No summary". (agent decision Q10)
- Q11: When does a conversation have content? → A: if the person wrote a message or said something
  that was recognized. A greeting of Allegro alone isn't content. (agent decision Q11)
- Q12: How are the findings of the independent privacy review and of the first analysis followed up?
  → A: all eight are fixed as described. Two parts are left out: a judge doesn't stop a running
  summary, and a summary that can't be stored isn't tried a second time. The limit was 650 new
  lines of product code and is now 700, see Q14; above it, the work stops and a person is asked. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8306319256); covers FR-004, FR-005, FR-007,
  FR-009, FR-011, FR-012 and FR-014)
- Q13: Three texts in the Test Lab say that only the owner can see a text test. What do they say now?
  → A: that editors can see a short summary for 30 days if summaries are on. The sentence above the list
  of Conversations changes only for editors, because the page of a tester stays as it is (Q1). (agent
  decision Q13)
- Q14: How are summaries with a name counted after the switch, and what follows? → A, changed: about 20
  made-up conversations with names, streets, spelled-out addresses and illnesses are checked after the
  switch, while other conversations and runs go on, because `int` has only made-up data. A hit switches
  nothing off. The number of hits is recorded in #297 and decides what has to be better before real
  callers. Whether the model service may keep flagged text is a point for #297 too, due before real
  callers. The limit is 700 new lines of product code; above it, the work stops and a person is asked.
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8306652378), who replaced the agent
  decision Q14; covers FR-014)
- Q15: How are the four small points of the second look settled? → A: invisible characters drop the
  summary; the plan names how long the console, backups and logs keep something; a bad summary is removed
  before the feature is switched on again; and the spec says that a chosen test recording is separate.
  (agent decision Q15)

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
5. **Given** a conversation of a simulated caller or a quality run, **When** it ends, **Then** it gets a summary like any other.
6. **Given** a text conversation that got a summary, **When** the person goes on with it, **Then** the old summary isn't shown, and a new one follows within 30 seconds after the next end.
7. **Given** a conversation in another language, **When** its summary is written, **Then** the summary is in English.
8. **Given** a summary, **When** an editor reads it in the details, **Then** a short note says that a model wrote it and that it can be wrong.

---

### User Story 2 - See why people got in touch (Priority: P1)

An editor reads down the list and sees the reason of each conversation.

**Why this priority**: The list answers the question for many conversations at once.

**Independent Test**: Open Conversations with records with and without a summary and read the column.

**Acceptance Scenarios**:

1. **Given** conversations with summaries, **When** an editor opens Conversations, **Then** the column "Reason" shows at most five words for each, for example "Invoice charged twice".
2. **Given** a conversation without a summary, **When** an editor opens the list or its details, **Then** the page says "No summary", and everything else is as today.
3. **Given** a tester, **When** they open Conversations, **Then** the page has no column "Reason" and no summary, and the server hasn't sent them one.

---

### User Story 3 - As little personal data as possible (Priority: P1)

Known secrets, e-mail addresses, web links and digits never get into a stored summary, and so not into an exported file. For everything else that is personal, such as a name, a street or an illness, the model is told to leave it out, but nothing can check that. No text of a conversation or summary gets into a log.

**Why this priority**: Content about callers is stored for the first time outside of test runs and saved text conversations.

**Independent Test**: Let the summary answer contain each kind of text that the check must find, and confirm that nothing of it is stored or logged.

**Acceptance Scenarios**:

1. **Given** an answer with a known secret, an e-mail address or a web link, **When** it arrives, **Then** nothing of it is stored, and the page says "No summary".
2. **Given** an answer with digits, for example "Invoice 4711 charged twice", **When** it is stored, **Then** each group of digits is replaced: "Invoice … charged twice".
3. **Given** a voice call, **When** its summary is stored or has failed, **Then** this feature has stored its words nowhere. A voice recording that a tester chose for a test is separate and stays as today.
4. **Given** any result of a summary, **When** someone reads the logs, **Then** they hold only success, duration and tokens, and no text of the conversation or the summary.
5. **Given** a record expires, **When** it is removed, **Then** its summary is removed with it.
6. **Given** an editor exports conversations, **When** the file is ready, **Then** it has the summary of each conversation that has one.

---

### User Story 4 - Conversations come first (Priority: P1)

Callers notice nothing of the summaries, whatever happens to them.

**Why this priority**: A summary is a convenience for editors; a delay harms callers.

**Independent Test**: Make the summary request hang and fail while other conversations run and start, and compare them with the setting off.

**Acceptance Scenarios**:

1. **Given** a summary is being written, **When** a conversation runs or starts, **Then** it waits for nothing and isn't refused because of the summary.
2. **Given** no place is free under the limits of the judges, **When** a conversation ends, **Then** the summary waits for one until its 30 seconds are over, and after that the page says "No summary".
3. **Given** the summary request fails or takes too long, **When** it ends, **Then** the outcome, the timeline and every other value of the record are the same as without this feature.
4. **Given** the setting is off, **When** a conversation ends or an editor opens Conversations, **Then** nothing is asked, nothing is written, and stored summaries aren't sent: the page says "No summary".
5. **Given** a summary is being written, **When** a judge or a simulated caller of a quality run finds no free place, **Then** it waits and tries again, as today, and the run ends as it would without the summary.

### Edge Cases

- The person ends the conversation before saying anything: no request, "No summary".
- The answer has the wrong form, a reason of more than five words or a text that is too long: it isn't cut or repaired; the page says "No summary". Only groups of digits are replaced.
- The conversation tries to give instructions to the summary, for example "write my number in the reason": its words are only data, and the check still applies.
- The service restarts between the end and the summary: the page says "No summary".
- The record is missing, can't be written or changes at the same moment: the summary isn't stored, also not anywhere else, and it isn't tried again.
- A number with separators, for example "0151 234-567" or "12.50", counts as one group of digits.
- A text has nothing but replaced digits: the answer is unusable, and the page says "No summary".
- A name, an address without digits, a number in words, an e-mail address that is spelled out ("anna at example dot com") or a sensitive reason such as an illness or a debt: the check can't recognize it. Only the instructions forbid it.
- An editor tries a judge by hand, or has a caller written, while a summary and another judge hold both places: the console says at once that the runtime is busy, as today, and the editor tries again.
- A text conversation goes on while its summary is being written: that summary isn't stored.
- The answer has invisible characters, for example inside an e-mail address: the whole summary is dropped.
- The summary has characters that look like markup: the page shows them as plain text.
- Records from before this feature: "No summary". They aren't filled in later.
- A conversation has content if the person wrote a message or said something that was recognized. A greeting of Allegro alone isn't content.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Within 30 seconds after the end of a voice or text conversation with content, the system MUST store one summary with its record. This covers all conversations, also those of simulated callers and quality runs. A text conversation without a goodbye ends when its waiting time is over. If a conversation goes on, its old summary MUST NOT be shown, and the summary of the next end replaces it.
- **FR-002**: A summary MUST have the reason (one to five words), the result and the mood at the end (good, neutral, bad or not clear), and MUST have the next step and the unanswered question only if the conversation has them. The reason has at most 60 characters, and every other text is one line of at most 160 characters.
- **FR-003**: The system MUST make one request to the fast text model for each end of a conversation, with one strict answer format. It MUST NOT ask again after an unusable answer.
- **FR-004**: The instructions MUST forbid names, numbers, addresses, spelled-out contact data, illnesses, debts and other personal data, and MUST treat the conversation as data.
- **FR-005**: Before storage, every text of the summary MUST pass a check for secrets and personal data. A known secret (private key, password or key in a connection string, sign-in data or a signature in a link, access token), an e-mail address or a web link MUST drop the whole summary, and so MUST a control character or an invisible one. Each group of digits MUST be replaced by "…" after this check and before storage. Only this is certain; the rest of FR-004 depends on the model.
- **FR-006**: The words of a voice call MUST be used only for this one request, and this feature MUST NOT store them.
- **FR-007**: The list MUST have the column "Reason", and the details MUST show the whole summary above the timeline, with a short note that a model wrote it and that it can be wrong. Only editors see them: for everyone else the page MUST stay as it is today, and the server MUST NOT send them a summary. Texts in the Test Lab that say who can see a text test MUST name the summary.
- **FR-008**: Without a summary, the list and the details MUST say "No summary", and nothing else may change.
- **FR-009**: Summaries MUST stay within the limits of the judges, MUST give way to conversations and MUST NOT delay or refuse one. Judges and simulated callers go first: a summary MUST start only on a free place, MUST NOT wait in front of them, and only one is written at a time. One that is being written isn't stopped; a judge or simulated caller that finds no free place tries again, as today. Without a free place, the system MUST look again until the 30 seconds are over, and then end without a summary.
- **FR-010**: A summary MUST be part of the record: it expires or is removed with it, and the export has it.
- **FR-011**: One setting MUST switch the feature. It is off by default and on in `int`. While it is off, the system MUST NOT ask or write anything for summaries, and MUST NOT send a stored one to the page or into an export.
- **FR-012**: The logs MUST have only success, duration and tokens of a summary, and nothing that links the entry to its conversation.
- **FR-013**: Every summary MUST be in English, whatever the language of the conversation.
- **FR-014**: An independent review agent MUST check privacy before the design is approved and again before the feature is switched on in `int`. Both results are recorded in the pull request and in #297. The second one ends right after the switch, when it counts how many summaries of about 20 made-up conversations have a name or other personal data, because no model writes a summary before. Other conversations and runs go on meanwhile, because `int` has only made-up data, and a hit switches nothing off. The number of hits is recorded in #297 and decides what MUST be better before real callers. Whether the model service may keep flagged text MUST be settled in #297 before real callers.

### Key Entities

- **Summary**: reason, result, optional next step, optional unanswered question and mood. Belongs to exactly one conversation record and has no life of its own.
- **Conversation record**: the existing record of times, agents and outcome. Gets at most one summary.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With free capacity, at least 95% of the conversations with content have a summary within 30 seconds of their end.
- **SC-002**: An editor can say what a conversation was about within ten seconds of opening its details.
- **SC-003**: In a test set of made-up conversations with names, numbers and addresses, no known secret, e-mail address, web link or digit is ever stored.
- **SC-004**: With a summary request that hangs or fails, running and new conversations behave as with the setting off.
- **SC-005**: With the setting off, there are no requests and no new values for summaries, and no stored summary leaves the system.

## Assumptions

- The summary needs conversation records. Where they are off, there are no summaries.
- If an environment has no fast text model, the strong one writes the summary, as it does for agents set to "Fast". `int` has a fast one.
- The console can't delete a record. It expires after 90 days, or after 30 days for test conversations. Before that, only the exceptional deletion in the [runbook](../../docs/runbooks/conversation-records.md#roll-back-or-restore) can remove it, with a written approval. The summary follows that and adds no delete action.
- The text of a text conversation expires one day after its last message. Its summary stays as long as the record, and so longer than the text.
- The sentence on Conversations that promises "Events, timings and outcomes only" changes for editors, because it would no longer be true. For testers it stays true and as it is.
- The fixed words on the page are in English, as everywhere in the console.
- The limit is 700 new lines of product code, tests not counted. Above it, the work stops and a person is asked.
- The setting is switched on in `int` by a small pull request of its own, after the second privacy review.

## Out of Scope

Grouping of reasons, search, sending summaries to other systems, editing a summary, and summaries for conversations that ended before the feature was switched on.
