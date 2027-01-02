# Feature Specification: The voice no longer announces a check before its answers

**Issue**: [#704](https://github.com/PerfectThymeTech/allegro/issues/704)

**Observed behavior**: In the round of 1 January 2027 with GPT-Live 1.1 (R18, 20 recorded calls in
`int`), the voice announced a check before about 39 of 50 answers, such as "I'll double-check
that for you." In one long call it did so before all eight. Issue 674 allows at most a third.
The finished answer has to wait until this sentence is over.

**Cause**: The service asks the voice for a short spoken reaction as soon as it hands over a
request. The shipped voice text says "Mention checking only before a lookup or an action, now and
then", so the voice fills this reaction with an announcement.

**Expected behavior**: The voice says only a few fresh words that react to the caller, such as
"Of course.", and then nothing of its own until the application sends text. That is the result or,
during a longer wait, a remark that the voice passes on.

```sdd-scope
{
  "repair": true,
  "expected": "The shipped voice text asks for a reaction of one to four fresh words and then silence until the application sends text. Until then it forbids every announcement of a check and every mention of needing a moment.",
  "source": {
    "kind": "spec",
    "revision": "commit:c19202f1c40c46985feb13f2228bff47cc715fc7",
    "reference": "specs/674-varied-first-words/spec.md#FR-002",
    "authority": "The approved and merged spec of issue 674 allows the voice's own first words to mention checking only once in a while and never twice in a row; its SC-001 sets the limit of a third. The last round with the shipped text shows it before about 39 of 50 answers."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear other first words and no announcement of a check."},
    "intentChanged": {"value": "yes", "fact": "Issue 674 allows a mention of checking now and then, and its text could not grow. Now no announcement is allowed, and the text may have 2,400 bytes."},
    "interaction": {"value": "no", "fact": "No control, page or layout changes. The existing text box shows the new default text."},
    "interface": {"value": "no", "fact": "Fields, limits, messages, settings and the connection to the voice service stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes, and the stored text of a version is not rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permits are untouched."},
    "security": {"value": "no", "fact": "The text gives no new permission, and checks and tools stay the same."},
    "privacy": {"value": "no", "fact": "Nothing more is kept or logged."},
    "breaking": {"value": "no", "fact": "Published versions and their stored texts keep working as before."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted or changed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous default text."}
  }
}
```

Acceptance scenarios: User Story 1 covers the first words with and without a handover, and versions that store the earlier text.

Diagram decision: not required

Visual decision: No mockup. No page or control changes, only the default text in an existing box.

**Feature Branch**: `copilot/fix-redundant-check-voice-prompts` | **Created**: 2027-01-01 | **Status**: Draft

**Input**: "[Bug]: The voice announces a check before almost every answer"

**Restores**: FR-002 of [specs/674-varied-first-words](../674-varied-first-words/spec.md): the
voice's own first words mention checking only once in a while.

**Changes**: FR-002 of 674 becomes stricter (no announcement at all). Its FR-003 (at most a short
sound or word after a yes-or-no or follow-up question) now allows up to four words, and its limit
in FR-013 (not longer than the text it replaces) becomes 2,400 bytes.

## Clarifications

### Session 2027-01-01

Questions 1 to 7 were about a setting that is no longer part of this issue. They and their
answers are superseded; they stay readable in the
[earlier spec](https://github.com/PerfectThymeTech/allegro/blob/56828007000924263ab75e30693a1d831fdfd6dc/specs/704-delay-check-phrase/spec.md#clarifications).

### Session 2027-01-02

- The scope is decided: a stricter voice text instead of the setting, with the exact text from
  issue 704, a fixed limit of 2,400 bytes, and no open questions about it
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8295504882)).
- The second line gets a clearer wording: the voice is silent until the application sends text,
  not until the result comes, because the remarks during a longer wait are still spoken. The
  limit stays 2,400 bytes
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8297522331)).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The answer comes without an announcement (Priority: P1)

A caller asks something, hears a short, fitting reaction and then the answer.

**Why this priority**: The announcement comes before most answers and delays them.

**Independent Test**: The automated test reads the shipped text. After the deployment, the usual
20 recorded calls in `int` show what callers hear.

**Acceptance Scenarios**:

1. **Given** the shipped voice text, **When** the caller asks for something that must be looked
   up, **Then** the voice says at most a short reaction such as "Of course." and adds nothing of
   its own until the application sends text.
2. **Given** the shipped voice text, **When** the voice can answer at once, **Then** it reacts in
   a few words or starts with the answer.
3. **Given** a published version that stores the earlier text, **When** a call starts, **Then**
   the voice gets the stored text, and "Restore default" followed by publishing gives it the new
   one.

### Edge Cases

- Nothing was said for 4 seconds: the application's remark during a longer wait still comes, and
  the voice says it. The new rule is about the voice's own words.
- The answer comes less than about 3 seconds after this remark was sent: the caller may not hear
  the remark. In the trial this was so with either wording of the second line.
- The result is that something isn't possible: the voice says so once with the best next step, as
  today.
- A version stores an exact copy of an earlier shipped text: it still counts as shipped, so the
  language of the call still fits.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The shipped voice text MUST contain the two lines from issue 704, word for word, in
  place of the line that starts with "React first" and the line that starts with "Mention
  checking". Every other line MUST stay.
- **FR-002**: Both applications MUST ship the same text.
- **FR-003**: The shipped voice text MUST have at most 2,400 bytes. This replaces the rule that it
  isn't longer than the text before it.
- **FR-004**: A stored voice text MUST stay as it is. The replaced text MUST still be recognized
  as one that was shipped.
- **FR-005**: The remarks during a longer wait, all settings and the connection to the voice
  service MUST stay as they are.
- **FR-006**: The documentation MUST describe the new behavior.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An automated test finds both new lines word for word in the shipped text, and no
  longer the old ones.
- **SC-002**: Automated tests show that both copies are equal, that the text has at most 2,400
  bytes, and that every earlier shipped text is still recognized.
- **SC-003**: In the usual 20 recorded calls in `int` after the deployment, at most a third of the
  answers announce a check. The remarks during longer waits don't count. In the trial it was 0 of
  58, with an earlier wording of the second line.

## Assumptions

- The recorded rounds of the trial in `int` are described correctly in issue 704.

## Out of scope

- The setting `acknowledgement_delay_ms`, and any other change of the connection or the log.
- The caller who didn't reach the goal in round R19 (issue 709).
