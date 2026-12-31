---
feature: 660-text-status-lines
gate: clarify
round: 1
status: answered
presentation_id: P660C1
---

# Open questions: clarify round 1

All three questions are answered. **Presentation ID: P660C1**

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P660C1 Q1: yes, Q2: yes, Q3: A`.
- **In a live agent session**, answer in chat and name the ID too.

You can answer all of them or only some. Omitted questions stay open.
`Q2: yes` accepts the recommendation. A short answer has at most five words.

```json
{"presentation": {"gate": "clarify", "revision": "commit:908f36315966833ac37795ffbb33b6957d4b97a4", "presentation_id": "P660C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: Words of the cue

**Question:** While someone waits for a text answer in Test Lab, does the cue use only moving dots and names, or also short sentences? (FR-006)

Why it matters: names need no translation. The application doesn't know the language of a conversation for certain, so sentences could appear in the wrong one.

**Recommended:** Option A: it says all that the application knows, in any language, and can't repeat the answer.

| Option | Description |
| --- | --- |
| A | Dots, then the name of the agent and of the tool, and seconds after 3 seconds. No sentences |
| B | The same, plus a short sentence in the language of the conversation when a tool takes longer than 3 seconds. The language has to be guessed |
| C | Only the dots, without names |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope, premises and consequences: Text tests in Test Lab. The issue asks for cues in the language of the conversation or without language. A finished turn already shows its handovers and tools. Testers who are not editors keep seeing Agent and Tool in place of the names. C would leave out what the issue asks for.

**Answer:** A, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052) on 2026-12-31. The dots start as soon as the message is sent, and a handover is visible while it happens.

## Q2: Cues in other text clients

**Question:** What do text clients other than Test Lab, such as a website chat, learn about a running tool? (FR-007 and FR-012)

Why it matters: callers use those clients. Feature 007 decided that handovers are quiet for them unless an editor turns announcements on.

**Recommended:** Option A: every client can show a good cue, callers don't see internal names, and existing clients notice no difference.

| Option | Description |
| --- | --- |
| A | A client can ask for a signal when a tool starts and ends. The guide advises a neutral cue for callers, without names of agents or tools |
| B | Every client gets that signal without asking, and the guide advises to show the names to callers |
| C | Nothing new. Only Test Lab learns which tool runs |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements) and [FR-012](spec.md#functional-requirements).
Scope, premises and consequences: The text channel and its guide. The channel already tells every client which agent is active. Voice tests already have such a signal on request. A and C keep handovers quiet for callers. B changes that decision of feature 007.

**Answer:** A, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052) on 2026-12-31.

## Q3: Reports by agents

**Question:** Do agents in text lose progress reports completely, as in voice? (FR-002 and FR-003)

Why it matters: the tool also reports that an agent waits for the user, that work is done or failed, or that a cancellation is confirmed. Each of these reports costs a request too.

**Recommended:** Option A: only this rules out a slow status line, and voice and text then work the same way.

| Option | Description |
| --- | --- |
| A | Completely, for every published version. Agents say these things in their answer. A stored text that still asks for reports gets one added sentence that turns this off, as in voice |
| B | Only reports about running, finished and failed work go. Reports that an agent waits or that a cancellation is confirmed stay and still cost a request |
| C | Only the default rules change. Versions that are already published stay slow until someone publishes again |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements) and [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: All agents in text conversations, also in versions that are already published. Voice has worked this way since issue 582. Reports in stored conversations stay readable. New text conversations store no more reports. When a long conversation is condensed, a question that an agent asks in its answer still counts as a question.

**Answer:** A, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052) on 2026-12-31. An agent still says in its answer that it needs something or that something failed.

## Blocked

None.

## Settled

Q1, Q2 and Q3, with the answers above.
