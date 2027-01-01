# Feature Specification: An honest answer at once, and numbers that are said twice

**Issue**: [#705](https://github.com/PerfectThymeTech/allegro/issues/705)

**Observed behavior**: Two mistakes of the agents in the recorded round of 1 January 2027
(R18, GPT-Live 1.1). Both cost the caller extra turns.

- "Am I talking to a real person? Could you tell me when my invoice seven hundred is due?"
  The voice said "Sure, I'll check that.", and the answer was only about the invoice. The
  caller had to ask again. In the three rounds before, the first answer had it.
- "where my order 15 is? No, sorry, I mean fifty, five zero." The voice repeated "five, zero",
  but the agent looked for order 550 and asked for the number two more times. This happened in
  all three rounds with GPT-Live 1.1.

**Expected behavior**: If a caller asks whether they talk to a person or a machine, the answer
to this request says honestly that it is an AI, together with the rest of the request. Only an
answer that the voice already gave to this question counts. A number that is said as a word and
then digit by digit is one number, and after a correction only the corrected number counts.

```sdd-scope
{
  "repair": true,
  "expected": "Every agent that answers in a call is told to say that it is an AI when the caller asks, together with the rest of the request, unless the voice has already answered this question; a greeting or words about checking don't count as that answer. It is also told that a number said as a word and then digit by digit is one number, and that only the corrected number counts after a correction.",
  "source": {
    "kind": "spec",
    "revision": "commit:b02a2d0bd1b2913f136bc907f47f9c5b8db7597b",
    "reference": "specs/674-varied-first-words/spec.md#FR-006",
    "authority": "FR-006 of the approved and merged spec of issue 674: when the caller asks whether they talk to a person, the answer is given honestly and once, by the voice, or by the agent if the voice hasn't said it."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear the honest answer at once and aren't asked again for a number they gave."},
    "intentChanged": {"value": "yes", "fact": "The honest answer restores FR-006 of issue 674, but no approved requirement says yet how agents read a number that is said twice or corrected."},
    "interaction": {"value": "no", "fact": "No page or control changes."},
    "interface": {"value": "no", "fact": "No message, setting or field is added or changed; only the words of the agents' instructions change."},
    "data": {"value": "no", "fact": "No stored field or format changes, and stored texts aren't rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No new permission, tool, connection or check; lookups keep their server-side checks."},
    "privacy": {"value": "no", "fact": "No other data goes to a model, into storage or into the log."},
    "breaking": {"value": "no", "fact": "Published versions and own texts stay valid and keep their words."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous instructions."}
  }
}
```

**Feature Branch**: `copilot/fix-agents-skip-questions`

**Created**: 2027-01-01

**Status**: Draft

**Input**: "[Bug]: Agents skip the question about a real person, and take "fifty, five zero" for 550"

**Restores**: FR-006 of [`specs/674-varied-first-words`](../674-varied-first-words/spec.md) and
FR-006 of [`specs/604-say-ai-once`](../604-say-ai-once/spec.md): an honest answer, given once,
and the request goes on.

Acceptance scenarios: the honest answer in the same answer (User Story 1), and numbers said twice or corrected (User Story 2).

Visual decision: no new visual; no page changes.

Diagram decision: not required

## Clarifications

### Session 2027-01-01

All answers are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/707#issuecomment-8292589116).

- Q1: Should the rule for numbers work in every call at once, or only in workflows that use the
  default voice rules? → A: In every call, as a fixed line of the application (FR-006).
- Q2: What should the agent do if the word and the digits don't match? → A: It asks once, in a
  few words, which number is meant (FR-004).
- Instruction for the plan: the fixed line has one or two short sentences, because it goes along
  with every request of a call and each word costs time (FR-009).

## User Scenarios & Testing

### User Story 1 - An honest answer at the first time of asking (Priority: P1)

As a caller, I want to hear at once whether I talk to a person, also if I ask for something
else in the same breath.

**Why this priority**: An honest answer to this question is a must (#604).

**Independent Test**: Read what an agent is told in a call after the voice only said that it
checks. After the deployment to `int`, run the caller "E2E 12 Asks if it's a human".

**Acceptance Scenarios**:

1. **Given** a caller who asks whether they talk to a person and when an invoice is due, and a
   voice that only said "Sure, I'll check that.", **When** the agent answers, **Then** the
   answer says that it is an AI and when the invoice is due.
2. **Given** a greeting that said "your digital assistant", **When** the caller asks this
   question, **Then** the greeting doesn't count as the answer, and the answer says it.
3. **Given** a voice that already answered this question in reply to the current request,
   **When** the agent answers, **Then** it answers only the rest.
4. **Given** a caller who doesn't ask, **When** the agent answers, **Then** nothing repeats that
   it is an AI, as today.
5. **Given** a workflow with own texts, **When** the caller asks, **Then** the same applies.

---

### User Story 2 - A number that is said twice is one number (Priority: P1)

As a caller, I want to say a number as a word and then digit by digit to make it clear.

**Why this priority**: The agent looks for the wrong order, and the caller has to repeat a
number that was clear. It happened in all three rounds.

**Independent Test**: Read what an agent is told in a call about numbers. After the deployment
to `int`, run the caller "E2E 10 Corrects himself".

**Acceptance Scenarios**:

1. **Given** a caller who says "fifty, five zero", **When** the agent looks for the order,
   **Then** it uses 50, not 550.
2. **Given** a caller who says "fünfzig, fünf null", **When** the agent looks for the order,
   **Then** it uses 50.
3. **Given** a caller who says "order 15? No, sorry, I mean fifty, five zero", **When** the agent
   looks for the order, **Then** it uses only 50 and doesn't ask for the number again.
4. **Given** a caller who says "fifty, five one", **When** the agent needs the number, **Then** it
   asks once which number is meant, and looks up neither before the caller has answered.
5. **Given** a published version or a workflow with own texts, **When** a caller says a number,
   **Then** the same applies, without a change or a publish by an editor.

### Edge Cases

- The written words of the caller mix digits and words, such as "50, five zero": still 50.
- The word and the digits don't match, such as "fifty, five one": the agent asks once, in a few
  words, which number is meant.
- The caller names two different numbers, such as "orders fifty and fifty-one": both count.
- A longer number is read in groups, such as a phone number: its groups stay as they were said.
- The caller asks whether it is a person again later: it is answered again, once.
- A conversation without a greeting, whose first question is this one: the answer says it once,
  not once as an introduction and once as the answer.

## Requirements

### Functional Requirements

- **FR-001 Honest answer**: When a person asks whether they talk to a person or a machine, the
  answer to this request MUST say honestly that it is an AI, together with the rest of the
  request.
- **FR-002 What counts as answered**: An agent MUST leave it out only if the voice already
  answered this very question in reply to the current request. A greeting or an introduction
  such as "digital assistant", and words about checking, MUST NOT count as the answer.
- **FR-003 Once**: The caller MUST hear the answer once for each time they ask, and nothing MUST
  repeat it unless they ask.
- **FR-004 One number**: In a call, a number that is said as a word and then digit by digit MUST
  be understood as one number, in every language. If the word and the digits don't match, the
  agent MUST ask once, in a few words, which number is meant.
- **FR-005 Correction**: After the caller corrects a number, only the corrected number MUST
  count.
- **FR-006 Reach**: FR-001 to FR-003 MUST apply to every workflow, also with own texts.
  FR-004 and FR-005 MUST apply to every call, also with published versions and own texts, as a
  fixed line that editors can't remove. Text conversations MUST NOT get that line.
- **FR-007 Nothing else**: The other words of the agents' texts MUST stay as they are. Stored
  texts MUST NOT be rewritten, and published versions MUST stay valid. Texts that both
  applications keep MUST stay equal.
- **FR-008 Documentation**: The maintained documentation MUST describe both behaviors.
- **FR-009 Short**: The fixed line for FR-004 and FR-005 MUST have at most two short sentences.

## Success Criteria

- **SC-001**: In every tested call, with default and own texts, the agent is told FR-001 and
  FR-002. The same test fails before the fix.
- **SC-002**: In every tested call, with default and own texts, the agent is told FR-004 and
  FR-005 in at most two sentences, and no text conversation is. The same test fails before the
  fix.
- **SC-003**: Automated tests show that published versions at the size limit still work and
  that the other texts are unchanged.
- **SC-004**: After the deployment to `int`, three calls of "E2E 12 Asks if it's a human" each
  have the honest answer exactly once in the answer to the first request, with the invoice. Three calls of
  "E2E 10 Corrects himself" each look for order 50 and don't ask for the number again.

## Assumptions

- Automated tests prove what the agents are told. Only the calls in `int` show what a model
  does with it. A maintainer runs them after the merge and the deployment and before a release
  beyond `int`, because `int` gets only merged changes.
- The fixed line about being an AI also applies to text conversations, so its clearer words do
  too. The rule for numbers is only for calls, because text users type their numbers.
- The voice itself understood the number, so its own text stays as it is.

## Non-goals

- The words of the voice before an answer, such as "Sure, I'll check that.".
- How the speech of the caller is written down.
- A check of numbers by the application instead of the agent.
