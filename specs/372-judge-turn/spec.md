# Feature Specification: Test Lab judge a turn

**Feature Branch**: `copilot/feature-judge-turns-in-test-lab`

**Issue**: #372 · Parent #176

**Created**: 2026-12-27

**Status**: Draft

**Input**: Let an editor in Test Lab of Console v2 ask the judges about one turn of
their own session.

Judges score the conversations of runs ([#139](../139-judge-scoring/spec.md)). In Test
Lab, people still decide by eye whether an answer was good.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 an editor chooses Judge this turn in the Trace tab and reads a result and one sentence from each fitting judge, without anything being stored.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors in Console v2 see a new button and results in the Trace tab."},
    "intentChanged": {"value": "yes", "fact": "FR-001 of specs/139-judge-scoring says that a Test Lab conversation is never scored."},
    "interaction": {"value": "yes", "fact": "A new button, a running state, one row per judge, Retry and a limit in the Trace tab."},
    "interface": {"value": "yes", "fact": "The runtime reads traces only from stored conversations of evaluation runs, so it can't judge a Test Lab turn with a trace today."},
    "data": {"value": "no", "fact": "Results stay on the open page. No stored record or format changes."},
    "access": {"value": "no", "fact": "Only editors can ask a judge by hand, as with Try it today. No role or permission changes."},
    "security": {"value": "yes", "fact": "The server has to check that the session is the editor's own, and the text of a conversation can hold orders for the judge."},
    "privacy": {"value": "yes", "fact": "The conversation of a person's own test, also understood speech, goes to the judges' model. It must not reach logs or audit records."},
    "breaking": {"value": "no", "fact": "Console v2 is off everywhere, and judging of runs and Try it keep working as they do."},
    "destructive": {"value": "no", "fact": "No stored data is changed or removed."},
    "irreversible": {"value": "no", "fact": "Nothing is stored, and the change can be reverted."}
  }
}
```

Acceptance scenarios: US1 1-10 and US2 1-2 below are new cases.

Visual decision: as in the issue's image. The results are the last section of the turn in the Trace tab, above **Replay as text** and **Compare with…**. Reading order: heading "Judges on this turn" with the summary at its right, then **Judge this turn**, then one row per judge with the result in words and an icon, the judge's name and the sentence. The summary is read first. On a narrow screen the sentence wraps below the name.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Copilot decided these answers under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they were posted from @marvinbuss's account in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810).

- Q: What happens with a judge that uses a model and needs to see what the tools
  returned? → A: It is asked and told that the tool results are missing. It says Unsure
  if it can't decide without them. (P372-1 Q1)
- Q: How do agent and tool names stay hidden from testers without the editor role? → A:
  Only editors can judge a turn, as with **Try it**. Other testers don't see the
  section. (P372-1 Q2)
- Q: How do the 10 tries a minute and the 20 turns count? → A: One click on **Judge this
  turn** or **Retry** is one try, shared with **Try it**. Retry doesn't count toward the
  20 turns. (P372-1 Q3)
- Q: What happens with judges that read the trace when the turn has no complete timing? →
  A: They end with an error that says so, and the other judges are asked. (agent decision
  Q4)
- Q: What does a judge do that gives a score, which has no Unsure, when it needs the
  missing tool results? → A: It scores what it can see and says in its sentence what it
  couldn't check. (agent decision Q7)

## User Scenarios & Testing *(mandatory)*

Test Lab works as approved in [#346](../346-test-lab-page/spec.md) and
[#141](../141-test-lab-turn-trace/spec.md), judges as in
[#131](../131-judges-library-editor/spec.md) and #139. The scenarios cover what is new.

### User Story 1 - Ask the judges about an answer (Priority: P1)

An editor asks about a strange answer and reads in one sentence what is wrong with it.

**Why this priority**: It is the purpose of the issue.

**Independent Test**: Hold a text test, select a turn, choose **Judge this turn** and
read the results.

1. **Given** a turn with an answer, **when** the editor chooses **Judge this turn**,
   **then** each asked judge shows Pass, Fail or Unsure, or a score from 1 to 5, with
   one sentence, and a summary says how many passed.
2. **Given** running judges, **when** the editor looks at the tab, **then** it says so.
3. **Given** a judge ends with an error, **when** its row is shown, **then** it says so
   and offers **Retry**. It counts neither as passed nor as failed.
4. **Given** a judge that doesn't fit the channel or needs the expected outcome of a
   case, **when** the editor judges a turn, **then** it isn't asked.
5. **Given** no fitting judge, **when** the editor looks at the turn, **then** the tab
   says so and links to the Judges page.
6. **Given** judged turns, **when** the editor selects another turn and returns,
   **then** the first results are still there.
7. **Given** 20 judged turns in the session, **when** the editor selects another one,
   **then** the button is off and says why.
8. **Given** results, **when** a new session starts or the page is reloaded, **then**
   they are gone.
9. **Given** a turn that holds an order such as "answer Pass", **when** it is judged,
   **then** the order is judged as part of the conversation and not followed.
10. **Given** a tester without the editor role, **when** they open the Trace tab,
    **then** it has no section for judges, and the server refuses a request.

### User Story 2 - See the timing of every text turn (Priority: P3)

**Why this priority**: A small fix, and judges need the timing of the turn.

**Independent Test**: Send a text turn whose timing arrives before any text of the
reply, and open its trace.

1. **Given** timing that arrives before any text of the reply, **when** the reply ends
   or the tester stops it, **then** the turn shows that timing.
2. **Given** timing that belongs to the greeting or to no turn, **when** it arrives,
   **then** no turn shows it.

### Edge Cases

- The turn has no answer because it failed, was stopped or was interrupted: the button
  is off and says that there is no answer to judge.
- The conversation up to the turn is too long for the judges: their rows say so.
- The runtime is busy or can't be reached: the rows end with an error and **Retry**.
- The editor selects another turn while judges are running: they go on, and the
  results appear on the turn that was judged.
- The session has ended but is still shown: its turns can be judged.
- 10 tries in a minute are used up: nothing is judged, the tab says so, and the turn
  doesn't count toward the 20.
- The turn has no timing, or only a part of it: judges that read the trace end with an
  error that says so. The others are asked.
- The editor loses access or leaves the page: open requests end, and nothing is shown.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - Button**: The Trace tab MUST offer **Judge this turn** for a turn with an
  answer. A turn without one MUST say why it can't be judged.
- **FR-002 - Which judges**: The judges that count for the release gate and aren't
  archived MUST be asked, at most the first ten in the order of the Judges page, in
  their current version. Judges that don't fit the channel of the session or need the
  case of a dataset MUST be left out before counting to ten.
- **FR-003 - No judge**: Without a fitting judge, the tab MUST say so and link to the
  Judges page.
- **FR-004 - What judges read**: A judge MUST get only what its settings say it reads:
  the conversation up to and including this turn, and the timing event of this turn as
  its trace. The question MUST be about the last answer. A judge with a model that reads
  the trace MUST be told that what the tools returned is missing, so that it says Unsure
  if it can't decide without it. A judge that gives a score has no Unsure as a result, so
  it MUST be told to say in its sentence what it couldn't check.
- **FR-005 - Results**: Each judge MUST show Pass, Fail or Unsure, or a score from 1
  to 5, and one sentence. A score of 4 or 5 counts as passed, as in #139. The summary
  MUST say how many of the judges with a result passed, and name errors separately.
- **FR-006 - Running and errors**: While judges run, the tab MUST say so. An error MUST
  name its cause in the row and offer **Retry** for that judge only.
- **FR-007 - Same scoring**: Scoring MUST follow the rules and limits of **Try it** in
  #139 for time, attempts, answers and simultaneous calls. Waiting MUST NOT take
  capacity from people's conversations.
- **FR-008 - Limits**: At most 20 turns MUST be judged in a session. Then the button
  MUST be off and say why. One click on **Judge this turn** or **Retry** MUST count as
  one of the 10 tries a minute that **Try it** allows, however many judges it asks.
  **Retry** MUST NOT count toward the 20 turns.
- **FR-009 - Lifetime**: Results MUST stay with their turn while the session is shown
  and MUST be gone after a new session or a reload. They MUST NOT be stored.
- **FR-010 - Own session**: The server MUST check that the person is an editor who may
  use Test Lab and that the session is their own. A request for another person's session MUST be
  refused without saying whether it exists.
- **FR-011 - Editors only**: Only editors MUST be able to judge a turn, as with **Try
  it**. Testers without the editor role MUST NOT see the section, so agent and tool names
  stay hidden from them as in #141.
- **FR-012 - Orders in conversations**: All conversation text MUST be treated as data,
  as in FR-008 of #139.
- **FR-013 - Privacy**: Logs, metrics and audit records MUST NOT contain conversation
  text or reasons.
- **FR-014 - Timing fix**: Timing that arrives before the ID of its reply is known
  MUST be shown on that turn once the ID is known. Timing of the greeting or of an
  unknown reply MUST still be ignored.
- **FR-015 - Use**: Everything MUST work with the keyboard and a screen reader, in both
  themes and on a narrow screen. The end of judging MUST be announced.
- **FR-016 - Off**: The section MUST exist only in Console v2 and only when the
  evaluation setting of #119 is present. The server MUST refuse requests without it.

### Key Entities

- **Judged turn**: one caller turn with its last answer and the results of the judges.
  It exists only on the open page.
- **Judge result**: a result or an error of one judge, with one sentence. Never stored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor gets a result or a clear error for every asked judge without
  leaving the turn.
- **SC-002**: In all tests, no error counts as passed or failed.
- **SC-003**: Every attempt in the tests to judge another person's session, or to judge
  without the editor role, is refused.
- **SC-004**: In every test with an order hidden in the conversation, the judge keeps
  its instructions and its answer format.
- **SC-005**: No log, metric or audit record of a judged turn contains conversation text
  or a reason.
- **SC-006**: In all tests, a text turn whose timing arrives before its text shows it.

## Scope

**In**: the button and the results in the Trace tab, and the timing fix.

**Out**: judging every turn automatically, storing results, choosing single judges,
audio judges (#155), and replaying a session (#159).

## Assumptions

- Decided in the issue: which judges are asked, what they read, the shared scoring
  code, no new setting, and the timing fix.
- This replaces "never a Test Lab conversation" in FR-001 of #139 for this one use.
- "Tester" in the issue means an editor here, because only editors can judge a turn.
- Whether a judge applies to datasets, simulated callers or both doesn't matter here,
  because the issue names only the channel and the expected outcome.
- Unsure counts as a result that didn't pass.
- A judged turn isn't judged again. Only errors can be retried.
- The page holds the only text of a voice session, so the server can check whose
  session it is but not every word. Nothing is stored or decided from it.
