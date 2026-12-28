# Feature Specification: Console v2 · Simulated callers: voice callers

**Feature Branch**: `copilot/voice-callers-console-v2`

**Issue**: #363

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Simulated callers: voice callers](https://github.com/PerfectThymeTech/allegro/issues/363): an editor starts one call of a voice caller, follows the transcript and listens in.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can start one call between a saved voice caller and the live version, follow its transcript, listen in, and end it within two seconds; the caller interrupts about as often as its setting says",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors can start a voice call on the Simulated callers page and listen to it"},
    "intentChanged": {"value": "yes", "fact": "Only text callers can be tried today; now a voice caller can speak with Allegro"},
    "interaction": {"value": "yes", "fact": "The conversation panel also works for voice callers and gets a Listen in switch and a note about recordings"},
    "interface": {"value": "yes", "fact": "The runtime must accept a voice conversation marked as a simulated caller, and must provide the caller's own voice"},
    "data": {"value": "yes", "fact": "The transcript of a call and the times when each side starts and stops to speak are stored"},
    "access": {"value": "no", "fact": "The editor and tester roles and the app's existing sign-in to the runtime apply; no role or grant is added"},
    "security": {"value": "yes", "fact": "A caller's instructions go to the voice model, and live audio of a call goes to a browser"},
    "privacy": {"value": "yes", "fact": "Spoken words of both sides are stored as text with the name and ID of the editor who started the call"},
    "breaking": {"value": "no", "fact": "Text callers, voice tests, runs and stored callers stay valid"},
    "destructive": {"value": "no", "fact": "Conversations are only added; no stored caller, run or recording is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing starts or is stored, and reverting the change turns voice calls off"}
  }
}
```

Acceptance scenarios: new cases for a voice call, interruptions, its endings, a full runtime, listening in, missing recordings and roles, listed under the user stories below.

Visual decision: the panel of #156 stays as it is, beside the caller's editor and below it on narrow screens. For a voice call its header also gets a **Listen in** switch, and a note under the header says "Only the transcript is kept". The issue's image shows a channel switch, a microphone, a message field and players for each message. They are left out, because nobody speaks or types here and playing a call again is out of scope.

Diagram decision: required

## Clarifications

### Session 2026-12-28

Q1 to Q3 were decided by Copilot, in the maintainer's local Allegro Project, under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504) posted from the account of marvinbuss. Not a personal decision of his.

- Q: How often should the caller interrupt for each value of its setting? → A: "None" never, "Once, during amounts" once per call, "Often" about every second answer. For any other text the caller's model decides (Q1, FR-005).
- Q: Should the sound of a call be recorded once storage for recordings is active? → A: No, never. The transcript and the times are kept, the page says "Only the transcript is kept", and nothing is requested from the recording service. #155 works with the times, and #267 owns recordings (Q2, FR-012, FR-013).
- Q: Who may listen in? → A: Editors and testers. The server checks the role for the sound as it does for the transcript (Q3, FR-010, FR-011).
- Q: In which answers does the caller interrupt? → A: "Once, during amounts": the first answer after the greeting whose transcript has a number in digits, at the latest the third, so a number written as a word can't be missed for good. "Often": every second answer. If Allegro finishes first, it doesn't count, and the next answer is tried (agent decision Q4, digits made clear by agent decision Q13).
- Q: When does a part end, and which times count? → A: After one second of silence. The times are those of the sound as it was played in the call. A part that the end of the call cuts isn't kept, as in #156 (agent decision Q5).
- Q: What if Allegro asks the caller to wait? → A: The caller stays silent, and that isn't a turn. After 15 seconds of silence it decides again (agent decision Q6).
- Q: How does the page show a call that the runtime ends because both sides are silent? → A: As "Ended by Allegro", because Allegro says goodbye (agent decision Q7).
- Q: Which voice does the caller get? → A: The first generated voice that the live version doesn't use, so that a listener can tell the two sides apart (agent decision Q8).
- Q: Are the words with which the caller reaches its goal or gives up spoken? → A: Yes. The caller says them, and then the call ends without an answer. They don't count as a turn, as in #156 (agent decision Q9).

Q15 to Q17 came from the analysis. They were decided by Copilot in the same way, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282) posted from the account of marvinbuss. Not a personal decision of his.

- Q: How exactly must the words of a part match the sound that was played? → A: Words and changes of the agent take their place in the sound by order of arrival. The times come from the sound and stay exact. The words at the edge of an interrupted part can be a few words off, and the documents say so (Q15, FR-006, FR-009).
- Q: May the caller's side run without its own limit of silence? → A: Yes, only for the caller's side of a call. It still ends with the call, with the caller's minutes, 10 seconds after the app's last message, and at the latest after 10 minutes (Q16, FR-007).
- Q: What happens to a voice caller with a limit of 10 minutes? → A: The call ends about 25 seconds early as "Limit of minutes", and the documents say so (Q17, FR-007).
- Q: Is Allegro's own goodbye kept when it ends the call? → A: Yes, if it was played to its end. It is then a finished part, also without a second of silence after it (agent decision Q18).
- Q: What if another agent goes on within the same second? → A: Its words are a new part from the next pause of 0.3 seconds on, so that each part names one agent (agent decision Q20).

The approval (Q24) came with six changes. It was decided by Copilot in the same way, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8158350941) posted from the account of marvinbuss. Not a personal decision of his. The changes that this specification needs:

- Q: How many places of the evaluation does a call take? → A: Two of the three, because it holds two conversations. So two of the runtime's five conversations always stay free for people (FR-002, FR-008).
- Q: Where will calls be possible first? → A: In `int`, for one person with made-up data, as soon as evaluation is switched on there and the image is deployed. Other people get access only after the conditions in #273 (FR-016).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Try a voice caller once (Priority: P1)

An editor starts one call and sees how Allegro treats a caller who speaks and interrupts.

**Why this priority**: Most customers call. Without this, only written conversations can be tried.

**Independent Test**: Start a saved voice caller with a stand-in for the voice model and follow the transcript to its end.

**Acceptance Scenarios**:

1. **Given** a saved voice caller, **When** an editor chooses **Try one call**, **Then** the caller speaks with the live version in its language and accent and follows its instructions and mood.
2. **Given** a caller that interrupts, **When** Allegro is speaking, **Then** the caller starts to speak before Allegro has finished, about as often as its setting says.
3. **Given** a caller whose setting is "None", **When** Allegro is speaking, **Then** the caller waits until Allegro has finished.
4. **Given** a running call, **When** someone speaks, **Then** the transcript shows it with its time, and an agent's part also names the agent.
5. **Given** a running voice call or no free place, **When** an editor chooses **Try one call** for a voice caller, **Then** nothing starts or waits, and the page says "All test slots are in use. Try again in a minute."

### User Story 2 - End a call (Priority: P1)

A call always ends, by hand or by itself.

**Why this priority**: A call that doesn't end keeps places of the runtime and causes cost.

**Independent Test**: End a call while one side is speaking, and let others reach a limit or an error.

**Acceptance Scenarios**:

1. **Given** a running call, also while someone is speaking, **When** an editor chooses **End call**, **Then** it stops within two seconds and nothing more is heard or added.
2. **Given** the caller's limit of minutes or turns, **When** it is reached, **Then** the call ends and the page names that limit.
3. **Given** the caller has reached its goal or gives up, **When** the call ends, **Then** the page says which of the two.
4. **Given** an error on either side, **When** the call stops, **Then** both sides end, the page says so and offers to start again, and nothing is repeated by itself.

### User Story 3 - Listen in (Priority: P2)

An editor or tester hears both sides while the call is running.

**Why this priority**: Tone, pauses and interruptions can't be read in a transcript.

**Independent Test**: Switch **Listen in** on and off during a call and check that both sides are heard only while it is on.

**Acceptance Scenarios**:

1. **Given** a running call, **When** the page opens, **Then** **Listen in** is off and nothing is heard.
2. **Given** a running call, **When** an editor or tester switches **Listen in** on, **Then** both sides are heard from that moment.
3. **Given** **Listen in** is on, **When** it is switched off, the page is closed or the call ends, **Then** the sound stops and the call isn't affected.

### User Story 4 - Know what is kept (Priority: P2)

An editor or tester knows what remains of a call and can read it later.

**Why this priority**: People must know whether a call can be heard again.

**Independent Test**: Finish a call, reload the page as a tester and read it.

**Acceptance Scenarios**:

1. **Given** any call, with or without active storage for recordings, **When** it runs, **Then** it works, no sound is stored or requested from the recording service, and the page says "Only the transcript is kept".
2. **Given** a finished call, **When** someone opens **Last conversation**, **Then** it shows the transcript, the result and both versions as in #156.
3. **Given** a tester, **When** they open the caller, **Then** they can't start or end a call.
4. **Given** a user with neither role, **When** they try to start, end, read or hear a call, **Then** the server refuses it.

### Edge Cases

- The caller interrupts and the agent stops in the middle of a sentence: the transcript shows what was said up to then. The words at the edge can be a few words off.
- Both sides stay silent: the call ends at the runtime's limit for silence as "Ended by Allegro", or at the caller's minutes. Only Allegro's side has a limit for silence.
- The caller's limit is 10 minutes: the runtime ends every conversation at 10 minutes and starts its goodbye 25 seconds before, so the call ends about 25 seconds early as "Limit of minutes".
- Allegro asks for a moment: the caller waits and doesn't use up a turn.
- The caller wants to interrupt, but Allegro finishes first: the caller just speaks, and it isn't counted as an interruption.
- Only one of the two voice connections can be opened: nothing goes on, and all places are given back.
- **Listen in** fails or is too slow: the call goes on, and the page says that listening stopped.
- The browser blocks sound: the page says so, and **Listen in** stays off.
- An agent tells the caller to change its role or limits: the instructions and limits stay the same.
- Another version goes live, the app restarts, or the caller is saved again or archived: the same as in #156.
- The page is left during a call: the call goes on, as in #156.

## Requirements *(mandatory)*

### Functional Requirements

**Start**

- **FR-001 Start**: An editor can start one call of a saved voice caller with the live version. The rules of #156 for unsaved changes, archived callers and one conversation per caller also apply. Text callers keep working as before.
- **FR-002 One call at a time**: At most one voice call runs in the whole app. It uses two of the three places of the evaluation, which runs share, and two of the runtime's five conversations: one for Allegro and one for the caller's voice. So two conversations always stay free for people. If any of them isn't free, the start is refused with the text of #156. It never waits in a queue.

**Call**

- **FR-003 Voice**: The caller speaks with a generated voice of the voice model that the runtime already uses, in its language and accent. No real person's voice is copied. Its background isn't used (#492).
- **FR-004 Boundaries**: The caller only talks to Allegro. Its side has no tools, no agents and no work of an agent. What the agents say never changes its instructions or limits. It never sees its success criteria.
- **FR-005 Interruptions**: The caller starts to speak while Allegro is speaking, about as often as its setting says: "None" never, "Once, during amounts" once per call, "Often" about every second answer. The app controls these three. For any other text the caller's model decides before each answer.
- **FR-006 Times**: For each finished part, the time when its speaker starts and stops to speak is measured and kept with the conversation, for #155 and #374. The times come from the sound that was played, not from the words. An interruption can be recognized from them.
- **FR-007 Endings**: The call has the same endings as in #156: goal reached, gave up, limit of minutes, limit of turns, ended by hand, ended by Allegro, live version changed, or error. A turn is one time that the caller speaks, also when it interrupts. The server counts, not the model. A long answer of Allegro never ends the call because the caller is silent.
- **FR-008 End by hand**: **End call** ends both sides within two seconds, also while someone is speaking. Both places of the evaluation and both conversations of the runtime are given back.

**Follow and listen**

- **FR-009 Transcript**: The words of both sides appear part by part as in #156, and **Last conversation** shows them later. An interrupted part shows what was said up to then; at its edge it can be a few words off.
- **FR-010 Listen in**: A switch plays both sides of a running call from that moment. It is off at first on every page. It never changes the call. Editors and testers can use it.
- **FR-011 Roles**: Editors start and end. Editors and testers read, as in #156. Everyone else is refused on the server, also for the sound.

**Data and operation**

- **FR-012 What is kept**: Only the transcript and the times of a call are kept. The page says "Only the transcript is kept" for every voice call.
- **FR-013 No recording**: The sound of a call is never stored, also when storage for recordings is active, and nothing is requested from the recording service. #267 owns recordings.
- **FR-014 Origin**: Calls are marked `simulated_caller` and stay out of the numbers for real use.
- **FR-015 No content in logs**: Logs, traces and audit records hold no audio, transcript or instructions.
- **FR-016 Availability**: Voice calls exist only in v2 and only with the evaluation setting.
- **FR-017 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. **Listen in** says in words whether it is on.
- **FR-018 Documentation**: Describe the call, its flow with a diagram, listening in, the stored times, how exact the words of an interrupted part are, and the early end of calls with 10 minutes in the maintained documentation, and remove the note that voice calls come later.

### Key Entities

- **Voice call**: A try as in #156 whose two sides speak: the caller and its version, the live version, who started it, start, end and ending.
- **Part**: What one speaker said without a silence of one second: the speaker (the caller or one named agent), its text, and when it started and stopped.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor starts a saved voice caller with one click and reads the finished call without leaving the page.
- **SC-002**: **End call** stops both sides within two seconds in every test, also while someone is speaking.
- **SC-003**: After every ending, no place of the evaluation or the runtime stays in use by the call.
- **SC-004**: In a test with a stand-in for the voice model, the number of interruptions matches the setting, and "None" gives zero.
- **SC-005**: Every finished part has a start and a stop time.
- **SC-006**: Known test text and audio appear in no log, trace or audit record.
- **SC-007**: Every attempt to start or end as a tester, and to start, end, read or hear a call without a role, is refused.

## Assumptions

- The rules of #156 apply wherever this specification says nothing else.
- Old callers with both channels must be saved with one channel before they can be tried, as decided in #156.
- Several people can listen to the same call at the same time.
- No other feature sends generated speech to Allegro yet: #318 only stores uploaded clips, and #356 hasn't merged.
- #483 has merged and changes nothing in this specification. #482 hasn't merged. `main` is merged before the first task and before the last push.
- Evaluation is switched on in `int` with its next deployment, for one person with made-up data. So voice calls are possible there as soon as this feature's image is deployed. It stays off everywhere else, and storage for recordings (#267) stays off everywhere.

### Out of scope

- Background noise (#492), playing a call again later (#267), audio judges (#155), runs with many
  callers (#167), phone lines and switching channels (#121).
