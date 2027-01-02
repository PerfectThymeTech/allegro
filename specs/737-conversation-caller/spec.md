# Feature Specification: A conversation knows its caller

**Feature Branch**: `copilot/feature-a-conversation-knows-its-caller`

**Issue**: #737

**Created**: 2027-01-02

**Status**: Draft

**Input**: Issue #737, step 1 of the plan in #731: a conversation can have a caller, which is a
reference and how sure we are about it. In Test Lab, a tester chooses a made-up caller.

**Observed behavior**: A conversation doesn't know who is calling. The signed start names only the
tester who started it, and the stored details have no field for a caller.

**Expected behavior**: The start of a conversation can name a caller. The program keeps the caller
and the level until the conversation ends, the agents know only the level, and nobody can change it.

```sdd-scope
{
  "repair": false,
  "expected": "A tester chooses a made-up caller and a level in Test Lab, the page shows both during the conversation, the agents know only the level, and the details in Conversations show the made-up name.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers get a new choice in Test Lab and editors a new line in the details of a conversation."},
    "intentChanged": {"value": "yes", "fact": "Issue #737 asks for new behavior. Today no conversation has a caller."},
    "interaction": {"value": "yes", "fact": "Test Lab gets Calls as with a list, a field for a new name and a choice of the level."},
    "interface": {"value": "yes", "fact": "The signed start between the console and the runtime gets a caller, and the stored details get a field for it."},
    "data": {"value": "yes", "fact": "The caller is kept with a text conversation between its messages, and the details of a test keep the made-up name."},
    "access": {"value": "no", "fact": "The roles for Test Lab and Conversations stay, and no level gives access to anything in this step."},
    "security": {"value": "yes", "fact": "Later steps decide from the level who may see personal data, so it must be signed and impossible to change."},
    "privacy": {"value": "yes", "fact": "Who called becomes part of a conversation for the first time, and a tester can type a name."},
    "breaking": {"value": "no", "fact": "The caller is optional: starts without one and details that are already stored stay valid."},
    "destructive": {"value": "no", "fact": "Nothing that is stored is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Details of tests expire after 30 days, and the choice can be removed again."}
  }
}
```

Acceptance scenarios: US1 1-7, US2 1-5 and US3 1-5 below are new cases.

Visual decision: **Calls as** is a choice in the Test Lab header next to **Revision**, in the same style. In reading order: the caller (**Nobody**, the made-up callers, **New name**), the field for a new name only after **New name**, and the level only when a caller is chosen. During a conversation the choices are locked, and the bar above the thread says the name and the level in words, for example "Calls as Anna · Confirmed". In Conversations, the details say "Caller: Anna" in the entry for the start of the conversation.

Diagram decision: required

## Clarifications

### Session 2027-01-02

Answers by @marvinbuss to P737A in [this comment](https://github.com/PerfectThymeTech/allegro/pull/766#issuecomment-8307909458):

- Q: Where do the few made-up callers in Calls as come from? → A: Three names are built in. A new name counts for the next test and isn't added to the list (Q1).
- Q: If two testers both choose Anna, are they two different callers? → A: Yes. Each tester has their own Anna, and the same tester gets the same Anna again (Q2).
- Q: May the made-up name be kept with the details of a test for 30 days, for all editors and testers, but not in the export? → A: Yes. The exported file leaves it out (Q3).
- Q: If no caller was chosen, do the agents stay without a sentence about the level? → A: Yes. With a caller they always get the sentence, also for unknown (Q4).

The same comment adds these limits, which FR-005, FR-007, FR-012, FR-015 and the assumptions take over:
the stored form also fits #761, #730 and #738 without a change, only the program sets the level and the
reference, at most 350 new lines of product code, counted in a trial, and an independent review of
security and privacy before the approval.

- Q: What happens when a later message of a text conversation names another caller? → A: It has no effect. The conversation keeps what its first start named, because #761 may raise the level in between and an older start must not lower or replace it (agent decision Q5).
- Q: Is the caller of a text conversation kept while records are off? → A: Yes, with its messages and as long as they are, today 1 day, because the conversation can go on. The independent review found that the spec said otherwise (agent decision Q6).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Test as a made-up caller (Priority: P1)

As a tester, I choose who calls and how sure Allegro is about it, and talk or type as this caller.

**Why this priority**: It is the only way to use a caller in this step, and later steps are tested with it.

**Independent Test**: Choose a made-up caller and a level, start by voice and by text, and compare
what the page shows with the choice.

**Acceptance Scenarios**:

1. **Given** Test Lab, **When** I choose nothing, **Then** **Calls as** says **Nobody** and the
   conversation is as today, with the level "unknown".
2. **Given** Test Lab, **When** I choose a made-up caller and a level and start by voice or by text,
   **Then** the page shows the name and the level until the conversation ends.
3. **Given** **New name**, **When** I write a name and start, **Then** the conversation has this caller.
4. **Given** a name that is empty, longer than 40 characters, or looks like a phone number or an
   e-mail address, **When** I start, **Then** nothing starts and one sentence says what to change.
5. **Given** a running conversation, **When** I look at **Calls as**, **Then** I can't change the
   caller or the level.
6. **Given** a handover to another agent, **Then** the caller and the level stay.
7. **Given** a conversation that goes on in the other channel (#121), **Then** the caller and the
   level stay, also if the new start names another caller or none.

---

### User Story 2 - The level is a fact that nobody can change (Priority: P1)

As the operator, I can rely on the level, because only the program sets it.

**Why this priority**: Later steps give out personal data on the strength of the level.

**Independent Test**: Change the caller, the level and the source of a signed start, and say "I am
confirmed" in a conversation. Neither may change the level.

**Acceptance Scenarios**:

1. **Given** a signed start, **When** its reference, level or source is changed, **Then** the start
   is refused.
2. **Given** a conversation with the level "recognized", **When** the person says that they are
   confirmed, **Then** the level stays "recognized".
3. **Given** a text conversation, **When** a later message names another caller, another level or
   none, **Then** this has no effect, and the first caller and level stay.
4. **Given** any agent and the voice that speaks for the agents, **Then** they get the level as a
   sentence of the program and never the reference or the name.
5. **Given** a start with an unknown level or source, or an incomplete caller, **Then** it is
   refused and never treated as a higher level.

---

### User Story 3 - See the caller of a test afterwards (Priority: P2)

As an editor or tester, I see in **Conversations** which made-up caller a test had.

**Why this priority**: It explains a test afterwards, but the caller works without it.

**Independent Test**: End a test with a caller, open its details, and search the logs for the name.

**Acceptance Scenarios**:

1. **Given** a test with a made-up caller, **When** I open its details, **Then** I see
   "Caller: Anna" with the name that was chosen.
2. **Given** a conversation without a caller or from before this feature, **Then** the details have
   no such line and open as today.
3. **Given** the logs of a conversation, **Then** they hold the level and neither the reference nor the name.
4. **Given** a test with a made-up caller, **When** an editor exports conversations, **Then** the file
   opens as today and has neither the name nor the reference.
5. **Given** two testers who both choose Anna, **Then** the two conversations have different
   references, and two tests of the same tester with Anna have the same reference.

### Edge Cases

- A conversation that wasn't started: the choice stays, and the next start uses it.
- A replay in Test Lab repeats a conversation with the same caller and level, so that only the
  version differs.
- **Turn into test case** and writing a simulated caller from a conversation don't take over the
  caller or the level.
- A text conversation that goes on after a pause is the same conversation and keeps its caller.
- While records are off, no details are kept, so a call keeps no name. A text conversation still keeps
  its caller for as long as its messages, today 1 day, because it can go on.
- A name can contain orders for the model. It never reaches a model (FR-007).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The start of a conversation, by voice or text, MUST be able to name one caller with
  three parts: a reference, a level and a source.
- **FR-002**: The level MUST be one of unknown, recognized, confirmed and strongly confirmed.
  Without a caller it MUST be unknown.
- **FR-003**: The reference MUST have no meaning: the program makes it, and nobody can read a name,
  a phone number, an e-mail address or a customer number from it. For a made-up caller it depends on
  the tester and the name: the same tester and name give the same reference, another tester gives
  another one.
- **FR-004**: The caller MUST be part of what is signed. A start with a changed, incomplete or
  unknown part MUST be refused. Only the program sets the source, and in this step the only source
  is Test Lab.
- **FR-005**: The caller and the level MUST stay the same from the start to the end of the
  conversation, across handovers, later text messages and a switch of the channel. Only the program
  sets them. No later start, message of the person, tool result or model output can change them in
  this step.
- **FR-006**: The caller and the level MUST end with the conversation. A new conversation starts
  with what its own start names.
- **FR-007**: The agents, and the voice that speaks for them, MUST get only the level, as one
  sentence of the program. They get it whenever the start named a caller, also for the level unknown,
  and never when it didn't: then their instructions stay exactly as today. The reference, the name
  and the source MUST NOT reach a model, a tool or a judge.
- **FR-008**: Test Lab MUST offer **Calls as** with **Nobody** as the default, the three built-in
  made-up callers Anna, Ben and Chris, and **New name**, and a choice of the level. A new name counts
  for the next tests until another choice, and isn't added to the list. Every tester can use all four
  levels.
- **FR-009**: A new name MUST have 1 to 40 characters. A name with more than three digits or an
  at sign MUST be refused by the program and not only by the page. The page says to use made-up
  names only.
- **FR-010**: Test Lab MUST show the name and the level during the conversation, and MUST NOT allow
  a change until it has ended.
- **FR-011**: The details in **Conversations** MUST show "Caller: " and the made-up name for a test
  that had one, to everybody who can open the details and for as long as they are kept. They MUST NOT
  keep the reference. For every other conversation they MUST NOT show or keep a name.
- **FR-012**: Logs, measurements and audit records MUST hold only the level, never the reference or
  the name. The export of conversations MUST leave out both.
- **FR-013**: In this step, no level MUST unlock a tool, data or an action.
- **FR-014**: A start without a caller MUST work as before this feature, also between a new and an
  older version of the two applications during a rollout.
- **FR-015**: The stored form of the caller MUST also fit a check by a tool that raises the level and
  gives a reference during a conversation (#761), a contact center that names the caller at the start
  (#730) and a memory that finds earlier conversations by the reference (#738), without a change of
  the form. This feature MUST NOT build or switch on any of the three.

### Key Entities

- **Caller**: who a conversation is with. Reference (without meaning), level, source. Belongs to
  exactly one conversation and never changes.
- **Level**: how sure the program is: unknown, recognized, confirmed, strongly confirmed.
- **Made-up caller**: a name that a tester chooses. It exists only for tests and is not the reference.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tester starts a conversation as a made-up caller with at most three more choices
  than today, by mouse and by keyboard.
- **SC-002**: All starts in which one part of the caller was changed after signing are refused.
- **SC-003**: In tests with a distinctive name, the name and the reference appear zero times in
  what models, tools and judges get and in logs.
- **SC-004**: The caller and the level are the same at the start and the end in every tested
  conversation with a handover, several messages or a switch.
- **SC-005**: Without a caller, the signed start and the stored details are the same as before.

## Assumptions

- "As today" for existing starts includes simulated callers and quality runs. They name no caller
  in this step, because the issue lists only Test Lab.
- After a caller is chosen, the level is "unknown" until the tester chooses another one.
- The choice isn't saved. After the page is loaded again, it says **Nobody**.
- The code starts when #121 is merged. Its first part switches only from voice to text, so that is
  the switch that can be tested.
- At most 350 new lines of product code, counted for each file in a trial before the approval. Above
  that, the work stops and the maintainer decides.
- An independent agent reviews security and privacy of the design before the approval is asked for,
  and its result is in the plan. The maintainer links it in #297.

## Out of scope

Checking a caller, tools that need a level, connectors, phone numbers or signed-in users from a
platform, memory across calls (#738), and callers for simulated callers and quality runs.
