# Feature Specification: After the greeting, the voice waits for the caller

**Issue**: [#698](https://github.com/PerfectThymeTech/allegro/issues/698)

**Observed behavior**: With GPT-Live 1.1, the voice went on talking by itself after the
greeting in 2 of 40 recorded calls (Quality run 27, 1 January 2027, `int`), and in 1 of 14
further calls in which the caller stayed silent. The caller hadn't said anything yet. The
voice spoke as if it were the caller and answered itself. In all three calls this began
directly at the end of the greeting, not after a longer silence. GPT-Live 1 never did this. The cause isn't proven, but
two of our texts differ from the published guide for the newer voice models: the rule for
silence covers only the time after a question, and the greeting is given to the voice
without saying how to say it or what comes next.

**Expected behavior**: After the greeting, a question and an answer, the voice is silent
until the caller speaks or the application sends something. The voice says the greeting as
the Welcome agent wrote it.

```sdd-scope
{
  "repair": true,
  "expected": "The voice is asked to read the greeting exactly as the Welcome agent wrote it and then to listen, and the shipped voice text asks for silence after a greeting, a question and an answer until the caller speaks or the application sends something.",
  "source": {
    "kind": "contract",
    "revision": "commit:c14d5b0243e4e5bbc49fd8c9849765b877c94d30",
    "reference": "specs/006-modality-aware-agents/research.md#r1-voice-greeting-sequence",
    "authority": "The implemented design of feature 006 for FR-001 of its spec: the Welcome agent writes the greeting and the voice says it. FR-001 adds that the assistant must then listen."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear the greeting in the written words and then silence."},
    "intentChanged": {"value": "yes", "fact": "FR-007 of feature 006 allows a paraphrased greeting and FR-009 of issue 586 keeps the instructions for GPT-Live 1 unchanged; the issue asks for the written words and for one text for all voice models."},
    "interaction": {"value": "no", "fact": "Pages and controls stay; only the default voice text that Settings shows gets other words."},
    "interface": {"value": "no", "fact": "The messages between browser, console and runtime stay, and no setting or field is added."},
    "data": {"value": "no", "fact": "No stored field or format changes, and stored voice texts aren't rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The same greeting goes to the same voice model, and marks inside it are removed so that it can't end the given words early."},
    "privacy": {"value": "no", "fact": "No other data goes to the voice model, into storage or into the log."},
    "breaking": {"value": "no", "fact": "Own voice texts are sent as they are, and shipped texts of earlier releases are still recognized."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous texts."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-gpt-live-voice-issue`

**Created**: 2027-01-01

**Status**: Draft

**Input**: "[Bug]: With GPT-Live 1.1, the voice sometimes goes on talking by itself after the greeting"

**Restores**: FR-001 of [`specs/006-modality-aware-agents`](../006-modality-aware-agents/spec.md):
after the greeting, the assistant listens.

**Changes**: for voice, FR-007 of
[`specs/006-modality-aware-agents`](../006-modality-aware-agents/spec.md), which allows a
paraphrased greeting, and FR-009 of
[`specs/586-gpt-live-1-1`](../586-gpt-live-1-1/spec.md), which keeps the instructions for
GPT-Live 1 as they were. Everything else in both specs stays.

Acceptance scenarios: silence after the greeting, a question and an answer (User Story 1), the greeting in the written words (User Story 2), and texts of earlier releases and of authors (User Story 3).

## Clarifications

### Session 2027-01-01

All answers and facts are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/699#issuecomment-8285300485).

- Q1: How does the voice get the greeting? → A: It stays a request to speak, now with the
  words to read it exactly, without an introduction or explanation, and then to stop and
  listen (FR-002).
- Q2: Does a published version keep the earlier shipped voice text that it stores? → A:
  Yes, until someone restores the default and publishes, as today (FR-005).
- Added facts: the fault came back in 1 of 14 further silent calls. It always began directly
  at the end of the greeting. "Are you still there?" after about 30 seconds worked in all 14
  calls and has to stay (FR-004).
- Instruction: plan both parts, the greeting and the rule for silence. A test in `int`
  whether the rule for silence is enough alone is running; its result comes with the approval.
- Q3: When are the calls of SC-004 due? → A: After the deployment to `int` and before a
  release beyond it, as principle XVIII of the constitution asks (agent decision Q3).

## User Scenarios & Testing

### User Story 1 - The voice waits for the caller (Priority: P1)

A caller wants to think for a moment after the greeting without being talked over.

**Why this priority**: This is the failure that was seen. The voice invented a request and
answered it.

**Independent Test**: Start a voice session with the shipped text and read what the voice
is told about silence. After the deployment to `int`, stay silent after the greeting in real calls.

**Acceptance Scenarios**:

1. **Given** a voice call whose greeting was said, **When** the caller says nothing, **Then** the voice stays silent until the caller speaks or the application sends something.
2. **Given** a question or an answer of the voice, **When** the caller says nothing, **Then** the same applies: the voice doesn't repeat, add a question, start a new topic or mention the silence.
3. **Given** a long silence, **When** the application asks the voice to check whether the caller is still there, **Then** the voice asks once, as today.
4. **Given** a caller who asked for a moment, **When** the caller is silent, **Then** the patience of issue 584 works as today.
5. **Given** a silent caller, **When** the caller speaks again, **Then** the voice responds as usual.

---

### User Story 2 - The greeting is said as it was written (Priority: P1)

**Why this priority**: A greeting without an instruction leaves it to the voice what to add.

**Independent Test**: Start a call with a stand-in for the voice model and compare what the
voice is asked to say with the text of the Welcome agent.

**Acceptance Scenarios**:

1. **Given** a greeting of the Welcome agent, **When** it goes to the voice, **Then** the voice is asked to say it exactly, without an introduction or explanation, and then to stop and listen.
2. **Given** a greeting, **When** the call starts, **Then** the caller hears once that it talks to an AI, as today.
3. **Given** a caller who speaks before the greeting is given to the voice, **When** the greeting is ready, **Then** it's skipped, as today.

---

### User Story 3 - Texts of earlier releases and of authors keep their rules (Priority: P2)

**Why this priority**: A change of the default must not change what an author wrote.

**Independent Test**: Start sessions with the new shipped text, each earlier one and an own
text, for each voice model, and compare the instructions that are sent.

**Acceptance Scenarios**:

1. **Given** a shipped text of an earlier release, **When** a session starts, **Then** it still counts as shipped and gets the words for the voice model in use.
2. **Given** a text that an author wrote, **When** a session starts, **Then** it's sent as it is.
3. **Given** the new shipped text, **When** a session starts with any supported voice model, **Then** the text is the same apart from the words for handing over work.

### Edge Cases

- The greeting is too long for one message to the voice: all parts are said in order and
  once, and only the last one asks the voice to stop and listen.
- The greeting has marks like those around the given words: they are removed, and the
  other words stay.
- The caller interrupts the greeting: the voice stops and listens, as today.
- A request is still with the agents: the voice behaves as today until the answer arrives.
- The greeting is in another language than English: it's said in that language.

## Requirements

### Functional Requirements

- **FR-001 Silence**: The shipped voice text MUST say that the caller has the next turn
  after a greeting, a question and an answer, and that a quiet line means the caller is
  thinking. Until the caller speaks or the application sends something, the voice MUST be
  told to stay silent: not to repeat or rephrase, add a question, start a new topic or
  mention the silence.
- **FR-002 Greeting**: The voice MUST be asked to say the greeting exactly as the Welcome
  agent wrote it, without an introduction or explanation, and then to stop and listen.
  This applies to every call, whatever voice text its workflow has. The greeting stays a
  request to speak, as today, because a mere instruction can leave the voice silent.
- **FR-003 Introduction stays**: The greeting MUST still say exactly once that the caller
  talks to an AI, and the rules for a skipped or late greeting MUST stay.
- **FR-004 Application's requests stay**: The question after a long silence, the patience
  for a caller who asked for a moment, answers and goodbyes MUST work as today.
- **FR-005 Shipped and own texts**: The replaced shipped text and all earlier ones MUST
  still count as shipped. An own text MUST be sent as it is. A published version that
  stores an earlier shipped text MUST keep it until someone restores the default and
  publishes, as today.
- **FR-006 One text**: All voice models MUST get the same texts, each with its own words
  for handing over work. The default texts of runtime and console MUST stay equal.
- **FR-007 Documentation**: The maintained documentation MUST describe how the greeting is
  given to the voice and when the voice stays silent.

## Success Criteria

- **SC-001**: In every tested call start, what the voice is asked to say is the Welcome
  agent's greeting, complete and once, with the request to listen at its end. The same test
  fails before the fix.
- **SC-002**: The new shipped text names all three moments: after a greeting, a question
  and an answer. The same test fails before the fix.
- **SC-003**: Every shipped text of an earlier release gets the words of each voice model,
  and an own text is identical to the stored one.
- **SC-004**: After the deployment to `int` and before a release beyond it, 20 calls there
  with GPT-Live 1.1 in which the caller
  stays silent after the greeting, and the usual 20 callers, have no words that nobody gave
  the voice. The greeting is heard in all 40, in the written words, and a silent caller is
  still asked whether they are there.

## Assumptions

- It isn't proven that the two texts are the cause. Both follow the published guide, so
  the issue wants them in any case. If SC-004 fails, a new issue looks for the cause.
- A maintainer runs the calls of SC-004 after the merge, because `int` gets only merged
  changes. Before the calls, the default voice text is restored and published there, so that
  the rule for silence is in use.
- The voice can still change a word of the greeting, because the guide says that a request
  to speak may be paraphrased. So SC-004 also compares the words.
- The new shipped text isn't longer than the one it replaces, as issue 674 asks.
- The greeting of a text conversation stays as it is.

## Non-goals

- The reply timing of the voice model, which needs a trial first.
- Refused starts of a voice session (issue 696).
- The simulated callers' own voice, which added nothing in the 40 calls.
- A switch of the voice model in any environment.

Visual decision: no new visual; the pages stay as they are.

Diagram decision: not required
