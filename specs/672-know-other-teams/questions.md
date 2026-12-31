---
feature: 672-know-other-teams
gate: clarify
round: 1
status: answered
presentation_id: K672-1
---

# Open questions: clarify round 1

@marvinbuss answered all three questions in one comment: [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255357579).

| Question | Answer | Added by him |
| --- | --- | --- |
| Q1 | A | One more choice, "not sure", next to the names of the teams. Routing then chooses among these teams only. |
| Q2 | A | In R16, the whole text should stay well below the limit. Every character is sent with each request. |
| Q3 | A | None |

For the whole change he added: keep it small. If the shortening needs much code, cut the descriptions of the agents
at a fixed length.

The questions below are kept as they were asked.

"Team" means a community in Agent Studio.

## Settled

## Q1: An unsure agent

**Question:** What does an agent do if it can't handle a request and isn't sure which team can? (FR-002, FR-006)

Why it matters: In the recorded call the agent guessed, and the caller got stuck. The answer also decides whether an agent's handover to Routing changes.

**Recommended:** Option A: the agent says that it isn't sure, and Routing chooses the team. The issue asks for this, and Routing knows all teams and their agents best.

| Option | Description |
| --- | --- |
| A | It tells Routing that it isn't sure. Routing chooses among the teams that the agent could have named, so nobody can reach more than today. |
| B | It names the most likely team, as today. This is the smaller change, but if the guess is wrong, Routing can't correct it. |
| Short | Another short answer, up to 5 words |

Depends on: none. Covers: [FR-002, FR-006](https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements).

## Q2: Length of the text

**Question:** How long may the text about the other teams be, and what gives way first if there are many? (FR-003)

Why it matters: The text is part of every request to the model, so it costs time and money. In any case it is left out before any handover if a request is too large.

**Recommended:** Option A: at most 1,000 characters. All teams stay named, and what their agents do is shortened first. R16 has one other team, so its descriptions should fit.

| Option | Description |
| --- | --- |
| A | At most 1,000 characters, as for every handover today. All teams stay named. What their agents do is shortened first, then what the teams do, equally for all. |
| B | At most 2,000 characters, shortened in the same order. More detail with many teams, but up to twice the text in every request. |
| Short | Another short answer, up to 5 words |

Depends on: none. Covers: [FR-003](https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements).

## Q3: Connected teams

**Question:** Should an agent also learn what the agents of a directly connected team do? (FR-001)

Why it matters: R16 has no connections, so the recorded call doesn't depend on this. It decides how far the fix goes.

**Recommended:** Option A: yes, connected teams get the same text. Otherwise drawing a connection would make an agent know less, and the same fault could return there.

| Option | Description |
| --- | --- |
| A | Yes. Connected teams get the same text with the same limit. |
| B | No. Only teams that are reached through Routing get it, as the issue describes the cause. |
| Short | Another short answer, up to 5 words |

Depends on: none. Covers: [FR-001](https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements).

## Presentation record

For the agent that applies the answers:

```json
{"gate": "clarify", "revision": "commit:bea42553b0bf268baf236ff399aeed4c5c64aec2", "presentation_id": "K672-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

```json
[
 {
  "feature": "672-know-other-teams",
  "id": "Q1",
  "decision": "unsure-handover",
  "question": "What does an agent do if it can't handle a request and isn't sure which team can?",
  "scope": "FR-002 and FR-006, text and voice",
  "premises": [
   "Today an agent has to name one team, and Routing may then only choose agents of that team."
  ],
  "consequences": "Changes FR-008 of feature 007 for an unsure agent, or keeps a wrong guess possible.",
  "prerequisites": [],
  "options": {
   "A": "It tells Routing that it isn't sure. Routing chooses among the teams that the agent could have named, so nobody can reach more than today.",
   "B": "It names the most likely team, as today. This is the smaller change, but if the guess is wrong, Routing can't correct it.",
   "Short": "Another short answer, up to 5 words"
  },
  "recommendation": "A",
  "rationale": "the agent says that it isn't sure, and Routing chooses the team. The issue asks for this, and Routing knows all teams and their agents best.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "commit:bea42553b0bf268baf236ff399aeed4c5c64aec2",
   "presentation_id": "K672-1",
   "status": "ready"
  }
 },
 {
  "feature": "672-know-other-teams",
  "id": "Q2",
  "decision": "text-length",
  "question": "How long may the text about the other teams be, and what gives way first if there are many?",
  "scope": "FR-003, text and voice",
  "premises": [
   "The text is part of every model request of the agent.",
   "A configuration can have up to 50 communities."
  ],
  "consequences": "A longer text costs input in every request. A shorter one can leave out what an agent does.",
  "prerequisites": [],
  "options": {
   "A": "At most 1,000 characters, as for every handover today. All teams stay named. What their agents do is shortened first, then what the teams do, equally for all.",
   "B": "At most 2,000 characters, shortened in the same order. More detail with many teams, but up to twice the text in every request.",
   "Short": "Another short answer, up to 5 words"
  },
  "recommendation": "A",
  "rationale": "at most 1,000 characters. All teams stay named, and what their agents do is shortened first. R16 has one other team, so its descriptions should fit.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "commit:bea42553b0bf268baf236ff399aeed4c5c64aec2",
   "presentation_id": "K672-1",
   "status": "ready"
  }
 },
 {
  "feature": "672-know-other-teams",
  "id": "Q3",
  "decision": "connected-teams",
  "question": "Should an agent also learn what the agents of a directly connected team do?",
  "scope": "FR-001 and the handovers to connected communities, text and voice",
  "premises": [
   "Today an agent sees only the team's own description for a connected team.",
   "R16 has no connections."
  ],
  "consequences": "Without it, an agent knows less about a connected team than about one that isn't connected.",
  "prerequisites": [],
  "options": {
   "A": "Yes. Connected teams get the same text with the same limit.",
   "B": "No. Only teams that are reached through Routing get it, as the issue describes the cause.",
   "Short": "Another short answer, up to 5 words"
  },
  "recommendation": "A",
  "rationale": "yes, connected teams get the same text. Otherwise drawing a connection would make an agent know less, and the same fault could return there.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/bea42553b0bf268baf236ff399aeed4c5c64aec2/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "commit:bea42553b0bf268baf236ff399aeed4c5c64aec2",
   "presentation_id": "K672-1",
   "status": "ready"
  }
 }
]
```
