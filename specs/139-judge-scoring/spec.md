# Feature Specification: Console v2 · Judges score test conversations

**Feature Branch**: `copilot/console-v2-judges-score-test-conversations`

**Issue**: #139

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Judges: score test conversations and try a judge](https://github.com/PerfectThymeTech/allegro/issues/139): judges score the conversations of a run, and an editor can try a judge on one conversation before saving it.

```sdd-scope
{
  "repair": false,
  "expected": "Every finished test conversation of a run gets one stored result from each judge that applies, and an editor can try a judge, saved or not, on one of the newest test conversations",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get Try it on the Judges page, and editors and testers can read results"},
    "intentChanged": {"value": "yes", "fact": "Judges are only stored today; now they score conversations"},
    "interaction": {"value": "yes", "fact": "Adds the Try it card with a choice, a button and a result to the Judges page"},
    "interface": {"value": "yes", "fact": "The runtime gets one small protected endpoint for judging"},
    "data": {"value": "yes", "fact": "A new kind of record, the judge result, is stored next to the run"},
    "access": {"value": "no", "fact": "The editor and tester roles and the app's existing sign-in to the runtime apply; no role or grant is added"},
    "security": {"value": "yes", "fact": "A new endpoint accepts untrusted conversation text and sends it to a model"},
    "privacy": {"value": "yes", "fact": "Conversation text is processed by a model for a new purpose, and the reasons stored with results can repeat parts of it"},
    "breaking": {"value": "no", "fact": "Existing pages, endpoints and stored items stay valid"},
    "destructive": {"value": "no", "fact": "Results are only added; nothing is overwritten or deleted"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing runs or is stored, and reverting the change removes it"}
  }
}
```

Acceptance scenarios: new cases for scoring, rule-based checks, unusable answers, restart, hidden orders, trying a judge, roles and the missing setting, listed under the user stories below.

Visual decision: a **Try it** card in a third column to the right of the editor, as in the issue's images. A reader sees the conversation first, then the result, then the one-sentence reason. Where three columns don't fit, the card goes below the editor.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply the recommended option, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/418#issuecomment-8109673971). No person answered these questions one by one.

- Q: Where should a judge get the handovers and tool calls of a conversation? → A: The runtime reads them from its own text conversations while it judges and returns only the result. Nothing more is stored. Once they are gone, a judge that needs them gives Error with a clear reason (Q1, FR-004, FR-005).
- Q: Which judges, in which version, should score the conversations of a run? → A: All judges that aren't archived and apply to datasets, in the version they have when the run starts (Q2, FR-002, FR-010).
- Q: How should a Tool use judge say whether failed calls count against it? → A: With the switch "Failed calls count as a fail", on for new and existing judges (Q3, FR-005).
- Q: Where should people see the stored results until #167 adds the page for a run? → A: Nowhere yet. Store them and check who may read them (Q4, FR-012).
- Q: When should the runtime's new endpoint accept requests? → A: Always, but only with the app's sign-in and a permit signed for judging, which the management app signs only when the evaluation setting is present (Q5, FR-016, FR-017).

The same comment adds the two open points of #414 (FR-020, FR-021) if they stay small.

- Q: When has a conversation reached the expected agent? → A: When that agent took part at any point. All handovers of the conversation count, refused ones don't (agent decision Q6).
- Q: What does Correct handover give when the tested revision has no agent with the expected name? → A: Fail, because a missing specialist is what this rule should find (agent decision Q7).
- Q: What happens to runs that started before judges were remembered? → A: They aren't scored. No environment has such runs (agent decision Q8).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Conversations of a run are scored (Priority: P1)

An editor finds for every finished test conversation which judges passed it and why.

**Why this priority**: Judges have no effect until they score something, and #157, #167 and #169 build on these results.

**Independent Test**: Finish a run with a stand-in for the model and read the results of its conversations.

**Acceptance Scenarios**:

1. **Given** a finished test conversation and its judges, **When** scoring is done, **Then** each judge has one result: Pass, Fail or Unsure, or a score from 1 to 5, with one sentence that names the turn it is about.
2. **Given** a Correct handover or Tool use judge, **When** it scores, **Then** the rule decides and no model is asked.
3. **Given** a judge that doesn't fit the channel or the case, **When** it would score, **Then** the result is "Not applicable" and doesn't count.
4. **Given** the model's answer is unusable or takes more than 30 seconds, **When** the judge scores, **Then** the model is asked once more, and after a second failure the result is Error, never Pass or Fail.
5. **Given** the app restarts while results are missing, **When** it runs again, **Then** the missing results are made up and no result exists twice.
6. **Given** a caller's text, an answer or a tool result that gives the judge orders, **When** the judge scores, **Then** its instructions, answer format and limits stay the same, and it can't call a tool.

---

### User Story 2 - Try a judge before saving (Priority: P2)

An editor changes a judge and sees at once how it scores a real test conversation.

**Why this priority**: It shows a bad wording before it affects a run. It needs the scoring of story 1.

**Independent Test**: Change a judge without saving, try it on a conversation, and check that nothing was stored.

**Acceptance Scenarios**:

1. **Given** test conversations exist, **When** an editor opens **Try it**, **Then** the 50 newest are offered.
2. **Given** a judge with unsaved changes, **When** the editor tries it, **Then** the result is for what is in the editor now, "Unsaved" is shown, and neither the judge nor the result is stored.
3. **Given** there is no test conversation yet, **When** the editor opens the page, **Then** Try it says so.
4. **Given** 10 tries within a minute, **When** the editor tries again, **Then** the try is refused with a sentence that says when to try again.
5. **Given** a tester, **When** they open Judges, **Then** there is no Try it, and the server refuses a try.

### Edge Cases

- The model refuses, names no turn, names a turn that doesn't exist, or gives a reason over 300 characters: the answer is unusable.
- A conversation failed or was cancelled: it isn't scored and isn't offered in Try it.
- A run is cancelled: its conversations that had already finished are still scored.
- The facts that a rule needs are gone or incomplete, for example because the conversation is too old: the result is Error, never Pass or Fail.
- The case names no expected agent: Correct handover is not applicable.
- The runtime is full or unreachable: the judge waits and tries again. This doesn't count as an answer from the model. After 60 minutes without any success, the result is Error.
- Someone saves or archives a judge while a run is scored: the results still name the version that scored.
- The judge or conversation changes in the editor while a try runs: the old result isn't shown for the new choice.

## Requirements *(mandatory)*

### Functional Requirements

**Scoring**

- **FR-001 What is scored**: Score only finished conversations from evaluation runs, never a Test Lab conversation, a voice call or a real customer conversation.
- **FR-002 Judges of a conversation**: Every judge that applies to the conversation gives exactly one result. These are all judges that aren't archived and apply to datasets, in the version they have when the run starts. The run remembers them, so all its conversations are scored alike.
- **FR-003 Result**: A Pass or fail judge answers Pass, Fail or Unsure. A 1 to 5 judge answers with a whole number, and 4 or more counts as passed. Each result has one sentence of at most 300 characters and the turn it is about.
- **FR-004 What a judge sees**: Give a judge only its own instructions and what its settings say it reads: transcript, trace or case. The runtime reads the trace from its own text conversations while it judges and returns only the result, so no second copy is stored. It reads only conversations of evaluation runs. If the trace is gone or was shortened, a judge that needs the missing part gives Error with the reason.
- **FR-005 Rules**: **Correct handover** passes when the expected agent took part at any point and the whole conversation had at most the chosen number of handovers. If the tested revision has no such agent, it fails. **Tool use** passes when every called tool was assigned to the agent that called it and only read data and, if the judge says so, no call failed. The switch **Failed calls count as a fail** says so; it is on for new and existing judges. A conversation without tool calls passes. Neither rule asks a model.
- **FR-006 Not applicable**: A judge that doesn't fit the channel or the case gives "Not applicable", which is left out of every count.
- **FR-007 Failures**: Ask the model at most twice, 30 seconds each. If both answers are unusable or late, store Error.
- **FR-008 Orders in conversations**: Treat all conversation, tool and case text as data. A judge has no tools, and only a valid answer in the fixed structure is accepted.
- **FR-009 Pace**: Score in the background after conversations finish, with at most two judge calls at a time, including tries. A try goes before waiting background work. Judging waits when the runtime is busy, so that people keep their capacity.

**Results**

- **FR-010 Stored once**: Store each result once, next to its run, with the versions of the judge and the case, the tested revision and the model. A result never changes.
- **FR-011 Restart**: After a restart, make up exactly the results that are missing.
- **FR-012 Reading**: Editors and testers can read results. Everyone else is refused on the server. No page shows them yet; #167 adds it.

**Try it**

- **FR-013 Choice**: Offer an editor the 50 newest finished test conversations, each with a name that tells them apart. Without any, say that a run is needed first.
- **FR-014 Try**: Score the chosen conversation with what is in the editor now, and show the result, the reason and how long it took. Show "Unsaved" when it differs from the stored version. Store nothing. If the judge in the editor isn't valid, name the field instead.
- **FR-015 Limit**: Allow each editor 10 tries a minute, checked on the server.

**Protection**

- **FR-016 Endpoint**: The runtime judges through one endpoint with the same sign-in and signed permit as a test session. It uses the text model that is already there. It is always there, but accepts only the app's sign-in together with a permit signed for judging. The management app signs one only when the evaluation setting is present. A permit for judging can't start a test session, and a test session's permit can't judge.
- **FR-017 Off by default**: Without the evaluation setting of #119, nothing is scored, stored or offered. Merging changes nothing in any environment.
- **FR-018 Logs and audit**: Never write instructions, conversation text or reasons to logs, metrics or audit records.
- **FR-019 Documentation**: Describe scoring, results, the endpoint and Try it in the maintained documentation, with a diagram of the path from a finished conversation to a stored result.

**Judges page**

- **FR-020 After a conflict**: When a save was refused because someone else saved first, decide by content and author whether the stored version is the editor's own, without sending a user ID to the browser. This is the first open point of [#414](https://github.com/PerfectThymeTech/allegro/issues/414).
- **FR-021 Browser checks**: Check in the browser that what a judge reads, where it applies and the allowed handovers of a rule are kept after saving. This is the second open point of #414.

### Key Entities

- **Judge result**: One judge's outcome for one conversation: result or score, reason, turn, the versions of judge and case, tested revision, model and time.
- **Trace**: The handovers and tool calls of a conversation, with what a judge needs to know about them.

## Success Criteria *(mandatory)*

- **SC-001**: After a run ends and its scoring is done, every finished conversation has exactly one result for each judge that applies, also when the app restarted in between.
- **SC-002**: No unusable or late model answer ever ends as Pass or Fail.
- **SC-003**: In every test with orders hidden in a conversation, the judge keeps its instructions and answer format, and no tool is called.
- **SC-004**: An editor gets the result of a try, or a clear refusal, within 65 seconds when a judge call is free.
- **SC-005**: No test finds instructions, conversation text or reasons in logs, metrics or audit records.
- **SC-006**: Without the evaluation setting, no judge call is made and nothing is stored.

## Assumptions

- Runs have text conversations only today, so voice judges are not applicable to them.
- A 1 to 5 judge always gives a score; Unsure exists only for Pass or fail, because the issue lists them as alternatives.
- The gate and its threshold don't affect scoring; #169 uses them.
- Runs that started before this feature remember no judges and aren't scored.
- Results keep no person's name or ID. Like the runs, they have no expiry until #273 sets one.
- The evaluation setting stays off until the reviews in #273 are done. This feature adds a new endpoint and a new use of conversation text, so whether to defer its independent security and privacy reviews is asked together with the approval.

## Out of Scope

- Audio judges (#155), checking judges against people and handling unsure results (#157), the page with results of a run (#167), the release gate (#169), comparing two texts (#159).
- Costs, scoring real customer conversations, and choosing another model for judges.
