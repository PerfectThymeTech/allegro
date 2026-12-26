---
feature: 142-test-lab-voice-session
gate: clarify
round: 1
status: answered
presentation_id: P142-1
---

# Open questions: clarify round 1

Five decisions need a person before planning starts. Answer them in one pull
request comment that starts with `@copilot P142-1`. To accept every
recommendation:

`@copilot P142-1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`

You can also answer only some of them; the others stay open. A short answer of
up to five words works too. No product code has changed yet.

```json
{"presentation": {"gate": "clarify", "revision": "spec-r1", "presentation_id": "P142-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}}
```

`spec-r1` is the [spec](spec.md) as published with this round.

## Ready

## Q1: Reading of the images

**Question:** Is the layout below the right reading of the images? (FR-006, FR-010)

- **Header:** **Voice**, with the voice name and an arrow, left of **New session**.
- **Conversation:** no frame around the thread. The tester's bubbles are on the
  right with a round "You" avatar, the agent's on the left with a round "A"
  avatar. Voice and text bubbles have different tints.
- **Composer:** round microphone button at the left, then the message field with
  the placeholder "Type a message, or press Space to talk", then the send button.
  Under it: Enter sends, Shift + Enter adds a line, Space talks.
- **Session tab:** one row per fact, name at the left and value at the right,
  copy buttons on Revision and Conversation, and a small "test only" label next
  to a chosen voice.

Why it matters: this fixes what gets built and what the visual check compares.

**Recommended:** Option A: it follows the images and leaves out only the parts that other issues own.

| Option | Description |
| --- | --- |
| A | Yes. Leave out the parts of #347, #141, #158, #160 and #121 that the images also show |
| B | Yes, but keep a thin frame around the thread |
| Short | Name what to change |

Depends on: none. Covers: [FR-006, FR-010](spec.md#functional-requirements).
Scope, premises and consequences: Test Lab in Console v2 only. Space keeps
typing a space inside the message field, as today; it talks only outside it.

## Q2: Diagram

**Question:** Is it enough to update the existing Test Lab flow diagram instead of adding a new one? (FR-003)

Why it matters: the docs must show the restart path, and a second diagram would have to be kept up to date too.

**Recommended:** Option A: choosing a voice adds one more way into the "stop, clean up, start fresh" path that the diagram already shows.

| Option | Description |
| --- | --- |
| A | Yes, a diagram is required: update the existing one with the voice change |
| B | No diagram change; describe it in the text only |
| C | Add a new diagram of how the voice travels in the start permit |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: the diagram in `docs/management-frontend.md`,
section Test Lab page. A and C are recorded as "required", B as "not required".

## Q3: What a tester without the editor role sees

**Question:** Should a tester without the editor role see "Published voice" instead of the name of the revision's voice, and no idle timeout? (FR-001, FR-006, FR-009)

Why it matters: the issue says the button shows the published voice, but also
that these testers see no settings they can't see today. Today they can read the
list of voices, but not which voice or idle timeout the published revision uses.

**Recommended:** Option A: it keeps the rule that testers learn nothing new about the configuration, and they can still pick any voice by name.

| Option | Description |
| --- | --- |
| A | Yes. They see "Published voice", no mark in the list and no Idle timeout row. A voice they pick is shown by name |
| B | Show them the revision's voice and idle timeout too. This widens what they can see |

Depends on: none. Covers: [FR-001, FR-006, FR-009](spec.md#functional-requirements), [SC-004](spec.md#measurable-outcomes).
Scope, premises and consequences: applies only when the tester-only policy is
on. It is off today, so everyone who can open Test Lab is an editor now.

## Q4: Start after "Restart the session?"

**Question:** After the tester confirms the restart, should they press the microphone once to start the new voice session? (FR-003)

Why it matters: the issue says that a new session starts. **New session** never
turns the microphone on by itself today, because ending the old session can take
a while, and the tester chooses for each session whether to record it.

**Recommended:** Option A: the microphone never turns on without a fresh click, and the recording choice is never carried over.

| Option | Description |
| --- | --- |
| A | Press the microphone. The page is ready with the new voice and says "Press the mic to start Voice". The dialog text says so too |
| B | Start by itself once the old session has ended, with recording off |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: B lets the microphone turn on a few seconds
after the click and changes the consent rule approved in #132.

## Q5: How long a chosen voice lasts

**Question:** Should a chosen voice stay for all further voice sessions until the tester picks another one, or leaves or reloads the page? (FR-002)

Why it matters: a tester who compares agents with one voice shouldn't have to
pick it each time, but a forgotten choice must not surprise them later.

**Recommended:** Option A: the button and the "test only" label always show the choice, and picking the revision's own voice removes it.

| Option | Description |
| --- | --- |
| A | Yes, until changed or until the page is left or reloaded |
| B | One voice session only, then back to the revision's voice |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope, premises and consequences: the choice lives only in the open page and is
never saved. A choice made during a text session applies to the next voice session.

## Blocked

None.

## Settled

Q1 to Q5: A, all as recommended, in the
[reply to P142-1](https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8097499863)
on 2026-12-26, for the spec at `2208239`. Copilot decided this under
@marvinbuss's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted it from his account. It isn't a personal decision by him.
The [spec](spec.md#clarifications) holds the integrated answers.

The issue itself decided the signed permit, the double catalog check, who
may choose a voice and where the facts come from, so these aren't asked again.
