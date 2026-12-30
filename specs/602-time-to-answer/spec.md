# Feature Specification: Quality shows the time to the answer and has limits for it

**Issue**: [#602](https://github.com/PerfectThymeTech/allegro/issues/602)

**Observed behavior**: For spoken conversations, Quality measures only up to Allegro's first
sound. A quick "One moment" ends that time although the caller still waits. In the test calls
of 30 December the first sound came within 2.9 s in 95 % of the turns, but half of the answers
with a handover took more than 8.4 s. Quality shows none of this.

**Expected behavior**: Quality also shows the time until the real answer starts, for each
spoken conversation and for a run, with a handover and without. It compares runs, and says
whether a run keeps limits that an editor has set. A limit is advice until the editor switches
on that it blocks a release.

```sdd-scope
{
  "repair": false,
  "expected": "Quality shows the time from the end of the caller's words to the first word of the real answer next to the time to the first sound, compares it between runs, and says whether a run keeps the limits of an editor.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see new times, comparisons and limits on the Quality page and in its conversations."},
    "intentChanged": {"value": "yes", "fact": "Issue 602 asks for a second time, for limits and for a new reason why a release can be blocked."},
    "interaction": {"value": "yes", "fact": "The Quality page gets new values and a form in which an editor sets limits and switches the block on."},
    "interface": {"value": "yes", "fact": "The management application gets a new way to read and change limits. The runtime already sends the time of each turn to a client that asks for it."},
    "data": {"value": "yes", "fact": "Stored conversations keep only when each side was heard, so the time to the answer, whether there was a handover, and the limits are new stored data."},
    "access": {"value": "yes", "fact": "Changing the limits is a new permission check for editors on the server. The roles themselves stay as they are."},
    "security": {"value": "yes", "fact": "A limit that blocks takes part in the decision whether a draft may be published."},
    "privacy": {"value": "no", "fact": "Only durations, counts and the fact of a handover are added. No words of a call and no new personal data are kept, apart from who changed a limit, as for judges."},
    "breaking": {"value": "yes", "fact": "An older console image refuses unknown fields, so it can't read runs or conversations that the new one stored, as with the earlier times of a call."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or recalculated. Earlier runs stay as they are."},
    "irreversible": {"value": "no", "fact": "The newer image can be deployed again to read everything, and runs expire after 30 days."}
  }
}
```

**Feature Branch**: `copilot/feature-quality-show-time-to-answer` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Quality shows the time to the answer and has limits for it" (#602, step 5 of #596)

Acceptance scenarios: a quick remark with a late answer, both times of a run by handover, difference between runs, a limit that is kept, missed or can't be judged, advice and block, runs from before this change

Visual decision: below the present numbers of a run, one block **Time to the answer**. Its main information is one sentence that says whether the run keeps its limits, with the slowest conversation as a link if it doesn't. Below it, in quieter type, one row for answers with a handover and one for those without: half of the answers, 90 % of the answers, the difference, the limits. The counts come last. At 320 px each row becomes a list. Editors open the form for the limits from this block. A conversation shows **First sound** and **Answer** next to each other.
Diagram decision: required

The diagram belongs in the maintained documentation. It shows one turn on a time line: the
caller stops, a remark is heard (first sound), the answer starts (time to the answer).

## Clarifications

### Session 2026-12-30

All answers of round 1 are from @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/612#issuecomment-8216363416).

- Q: Which run should the times of a run be compared with? → A: A draft with the newest finished run of the live version, the live version with its previous finished run. (Q1, FR-009)
- Q: How many answers does a group need at least? → A: 10. (Q2, FR-006)
- Q: May a draft be released if the block is on and a limit can't be judged? → A: Yes, if the other limits and judges pass. The page says what wasn't checked. If nothing else could decide, there is no verdict. (Q3, FR-017)
- Q: How do turns count in which the caller got no answer or spoke again before it? → A: They are left out of the times, and their number is shown. (Q4, FR-007)
- Q: One switch for all four limits, or several? → A: One. (Q5, FR-016)
- Q: Do the suggested limits apply before an editor has saved any? → A: Yes, as advice from the first run after this change. (Q6, FR-011)
- Q: Does a time count when the end of the caller's words is only estimated? → A: Yes, and the page says how many are estimated. (Q7, FR-007)
- The same comment asks for a calm page: one sentence about the limits is the main information of a run, and the values, differences and counts come below it. (Visual decision, FR-014)
- The same comment asks to use the times that the runtime already measures and to measure nothing a second time. (FR-002)
- Q: Does a run count turns without an answer and turns whose time is missing separately? → A: No, as one number with its possible reasons, because a failed answer can't be told apart from a lost measurement. (FR-007) (agent decision Q8)
- Q: What does the line of the Turn-taking judge say, now that a conversation has a real time to the answer? → A: "Longest wait for a sound" instead of "Slowest answer", because the judge measures up to the first sound that reaches the caller. Its own words keep it apart from the new times. Its value and its limit stay. (FR-003) (agent decision Q9)
- Q: Can kept limits alone release a draft whose run has no result of a judge that blocks? → A: No. A missed limit can fail a run, but a run passes only with such a judge, as today. (FR-016) (agent decision Q10)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See how long callers wait for the answer (Priority: P1)

An editor or tester opens a run or one of its spoken conversations and sees how long the
caller waited for the real answer, next to the time to the first sound.

**Why this priority**: Everything else builds on this time, and alone it already shows the
wait that nobody sees today.

**Independent Test**: Make a run with a call that has a quick remark and a late answer, with
known times, and compare both shown times with them.

**Acceptance Scenarios**:

1. **Given** a turn in which "One moment" is heard after 1.0 s and the answer after 8.4 s, **When** someone opens the conversation, **Then** it shows 1.0 s for the first sound and 8.4 s for the answer.
2. **Given** a turn whose first sound is the answer, **When** someone opens the conversation, **Then** both times are the same.
3. **Given** a finished run with spoken conversations, **When** the page shows it, **Then** it shows the time that half of the answers keep and the time that 90 % keep, once for answers with a handover and once for those without.
4. **Given** a run from before this change, **When** the page shows it or one of its conversations, **Then** the time to the answer says "Not measured", and everything else looks as before.
5. **Given** a run with only text conversations, **When** the page shows it, **Then** nothing about the time to the answer appears.

---

### User Story 2 - Know whether a run is fast enough (Priority: P2)

An editor sets limits. Every run then says whether it keeps them, and the editor can decide
that a run that misses one blocks a release.

**Why this priority**: Without a limit somebody has to judge each number, and a slower release
still goes unnoticed.

**Independent Test**: Set limits, finish one run below and one above them, and read what each
says with the block off and on.

**Acceptance Scenarios**:

1. **Given** limits of 4 s and 6 s with a handover, **When** a run has 8.4 s for half of the answers, **Then** it says in words which limit it misses and by how much, and links to the slowest conversation.
2. **Given** a run that keeps every limit, **When** the page shows it, **Then** it says so.
3. **Given** a missed limit and the block switched off, **When** an editor wants to publish, **Then** the limit doesn't change the result of the run and appears only as advice.
4. **Given** the block was on when the run started and a limit is missed, **When** all judges passed, **Then** the run fails the gate, and every page that shows its result says so.
5. **Given** a tester, **When** they open the limits, **Then** they can read them and can't change them, and the server refuses an attempt.
6. **Given** a value that isn't allowed, **When** the editor saves, **Then** nothing is saved, and the form says what is allowed at the field.

---

### User Story 3 - See whether it got slower (Priority: P3)

An editor sees how the times differ from the run before.

**Why this priority**: It shows a slow decline that still keeps the limits.

**Independent Test**: Store two finished runs with known times and compare the shown difference.

**Acceptance Scenarios**:

1. **Given** two runs with values for the same group, **When** the page shows the newer one, **Then** words say by how much each value is slower or faster and with which run it is compared.
2. **Given** two values that look the same on the page, **When** it compares them, **Then** it says "No change".
3. **Given** that the other run has no value for a group, **When** the page shows the newer one, **Then** it shows no difference for that group and says why.

### Edge Cases

- Several remarks before the answer: none of them ends the time to the answer.
- The caller speaks again before the answer starts, or the call ends without an answer: there is no time for this turn, and the run counts it as one without a time.
- The last words of a caller who hangs up aren't a turn, because Allegro doesn't answer them.
- Allegro starts the answer before the caller has stopped: the time to the answer is zero, never negative.
- An agent tries to hand over and is refused: the turn counts as one without a handover.
- Two or more handovers in one turn: the turn counts once, with a handover.
- The time of a turn is missing although the run was made after this change: the values of the conversation and the run leave it out, and it counts as a turn without a time. If no turn of a conversation has a time, the conversation says "Not measured".
- A call ends as an error, or a run is cancelled or stopped: as today, its times don't count for a run.
- The runtime can only estimate when the caller stopped: the time counts, and the run says how many of its times are estimated.
- The version that is compared has no other finished run: the page shows no difference and says why.
- An editor changes the limits while a run is going on: the run keeps the limits with which it started.
- Two editors change the limits at the same time: the second one is told and overwrites nothing unseen.
- The limits can't be read: the page says so and shows the times. No run starts without knowing its limits.

## Requirements *(mandatory)*

### Functional Requirements

**The time**

- **FR-001 Time to the answer**: The time runs from the end of the caller's words to the first spoken word of the real answer. Greetings, remarks during a wait, progress updates and lines that say something failed aren't the answer.
- **FR-002 Same start**: The time to the first sound ends with the first thing the caller hears, a remark or the answer. Both times of a turn come from the same measurement in the runtime and start at the same moment, so the answer is never shown as earlier than the first sound.
- **FR-003 Conversation**: Each spoken conversation shows its slowest first sound and its slowest answer, and in which turn the slowest answer was. The line of the Turn-taking judge says "Longest wait for a sound", because that is what it measures.
- **FR-004 Groups**: An answer belongs to "with a handover" if at least one handover took place in that turn. Every other answer belongs to "without", also when no other agent worked on it.
- **FR-005 Values of a run**: For each group a finished run shows the time that half of the answers keep, the time that 90 % keep, and the number of answers.
- **FR-006 Too few answers**: A group with fewer than 10 answers says "Too few answers" and how many there were, instead of a value. Its limits can't be judged.
- **FR-007 What the values rest on**: A run says how many turns have no time, with the possible reasons (no answer, the caller spoke again, a failure or a missing measurement), so that silence can't make a run look fast. It also says how many of its times are estimated. Estimated times count.
- **FR-008 Calculated once**: The values are calculated once, when a run has ended and is scored, and are kept with it. Earlier runs are never recalculated and say "Not measured".

**The comparison**

- **FR-009 Difference**: Next to each value, words say how much slower or faster it is than in the run before, and which run that is. For a draft it is the newest finished run of the live version, for the live version its previous finished run.
- **FR-010 Who sees what**: The comparison never uses or mentions a run on somebody else's draft.

**The limits**

- **FR-011 Four limits**: There is one limit for half of the answers and one for 90 % of them, each with a handover and without. The suggestions are 4 s and 6 s with a handover, and 2.5 s and 4 s without. Until an editor saves limits, the suggestions apply as advice, and the page says that they are the suggested ones.
- **FR-012 Allowed values**: A limit is from 0.5 to 60 seconds in steps of 0.1. The limit for 90 % can't be below the one for half in the same group.
- **FR-013 Who sets them**: Editors set the limits and the block. Testers read them. The server checks this. Every change leaves an audit record of who changed what and when.
- **FR-014 Verdict**: One sentence says whether a run keeps its limits, as the main information of the block. If not, it names each missed limit, the measured value, and the slowest conversation of that group with a link to it.
- **FR-015 Fixed with the run**: A run keeps the limits and the block with which it started. A later change affects only later runs.
- **FR-016 Advice and block**: The block is off until an editor switches it on, and one switch covers all four limits. While it is off, a missed limit never changes the result of a run or a release. While it is on, a run that misses a limit fails the gate, wherever its result is used. Kept limits alone never make a run pass: that still needs the result of a judge that blocks.
- **FR-017 Limit that can't be judged**: A limit whose group has no value is neither kept nor missed, and the run says what wasn't checked. It doesn't stop a release if the other limits and the judges pass. If nothing else could decide, the run has no verdict.

**For everything**

- **FR-018 Accessibility**: Everything works with the keyboard, with a screen reader, in both themes and at 320 px without scrolling sideways. Color is never the only sign.
- **FR-019 No content**: Logs, audit records and the new stored data hold only times, counts, limits and references, no words of a call.
- **FR-020 Availability**: All of this exists only where the Quality page exists today.
- **FR-021 Documentation**: The maintained documentation explains both times with the diagram, the groups, the limits, the block, and what an older image can't read.

### Key Entities

- **Answer time**: Belongs to one turn of a spoken conversation. It has the time to the first sound, the time to the answer, whether a handover took place, and whether the times are estimated.
- **Answer times of a run**: For each group the number of answers and the two values, and the slowest conversation. For the run the number of turns without a time and of estimated times.
- **Limits**: Four times and the block. They have a version, and a run keeps the ones with which it started.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For calls with known times, both times shown for a conversation match those calculated by hand to 0.1 s in every test, also with several remarks before the answer.
- **SC-002**: For runs with known times, every value, difference and verdict matches the one calculated by hand.
- **SC-003**: Every run from before this change shows "Not measured" and keeps its earlier result.
- **SC-004**: With the block off, no missed limit changes the result of a run. With it on, every run that misses a limit fails the gate.
- **SC-005**: From a run that is too slow, a person reaches its slowest conversation with one action.
- **SC-006**: Everything can be done at 320 px and with the keyboard alone, and automated accessibility checks find no violation.

## Assumptions

These choices follow the present behavior of Quality.

- The existing **Response time** of a run stays as it is: it is the time to the first sound of a run, and its minimum stays at 20 voice turns. The Turn-taking judge keeps its value and its own limit.
- The value that a share of the answers keeps is a measured time and never an average of two.
- Times have one decimal, as elsewhere on the page. A limit is compared with the exact time, and the words never contradict the shown value.
- The time to the answer covers simulated calls in runs of the Quality page. Runs of a single simulated caller show it in the conversation and have no limits.
- #587 changes when the first sentence is spoken. The definition of the time stays the same.

### Out of scope

- New test callers, new judges, times of text conversations, times of real calls, and making the answers faster (#587).
- Small lines over the last runs for the new times.
