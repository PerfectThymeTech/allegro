---
feature: 672-know-other-teams
gate: analyze
round: 2
status: open
presentation_id: K672-2
---

# Open questions: analyze pass 2

Answer in one pull request comment, for example `@copilot K672-2 Q12: yes, Q13: yes, Q14: yes`. `yes` takes the
recommendation. You can also name only some of them. To accept a risk (C), write `accept Q13: <reason>`.

An independent review agent checked the design twice. Three of its findings came back after my first fix, so the
decision is yours. The approval to implement follows as a separate question.

"Team" means a community in Agent Studio. The design is [`063bf4eb`](https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/plan.md).

## Ready

## Q12: Very long team names

**Question:** What happens to the text if the names of the teams alone are longer than 1,000 characters? (F3, CRITICAL, came back after its fix)

Why it matters: You answered that all teams stay named and that the text has at most 1,000 characters. With up to 49 other teams, both can't always hold with full names. Today the text simply ends at 1,000 characters, so the last teams aren't named. I had kept that, but the review agent objects that it contradicts your answer. It doesn't concern R16.

**Recommended:** Option A: shorten all names equally, so every team stays named within the limit. It follows both parts of your answer, and costs one more line in the table of lengths.

| Option | Description |
| --- | --- |
| A | All names are shortened equally, to 18 characters each. Every team stays named, and the limit always holds. This is one more step in the table of lengths. |
| B | The text ends at 1,000 characters, as today. The last teams aren't named, but an agent can still choose them. |
| Short | Your own resolution, up to 10 words |

Depends on: none. Covers: [F3: spec.md, FR-003 and Q9](https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/spec.md#functional-requirements).

## Q13: How "not sure" is stored

**Question:** How does a stored text conversation keep "not sure" apart from a team? (F2, MEDIUM, came back after its fix)

Why it matters: The design stores the word not_sure where the ID of a team is stored today. An imported configuration may have a team with this ID. If it is published while a conversation waits at Routing, "not sure" would then mean this team. Agent Studio itself never creates such an ID.

**Recommended:** Option A: store the agent's own team as the sign for "not sure". Nothing can be mixed up any more, and a special case goes away. The one drawback: if the previous version is deployed again, a conversation that waits at Routing at that moment goes back to its own team once.

| Option | Description |
| --- | --- |
| A | Store the agent's own team instead. An agent can never name its own team, so this can only mean "not sure". The model's choice gets a space, "not sure", which no ID can have. The special case of Q8 goes away. |
| B | Keep the design. The mix-up needs an imported team with exactly this ID, published at that moment. |
| C | Accept as a known risk, with your reason |
| Short | Your own resolution, up to 10 words |

Depends on: none. Covers: [F2: data-model.md, the running transfer](https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/data-model.md#the-running-transfer-through-routing).

## Q14: Check of an unsure agent

**Question:** When does the manual check of an unsure agent count as passed after the deployment? (F5, MEDIUM, came back after its fix)

Why it matters: Automatic tests use a stand-in for the model. They can't show that the real model chooses "not sure", because the stored platform rules still ask it to name a team. The check that I wrote also passes if the agent only asks a question.

**Recommended:** Option A: it counts only if a handover to Routing without a team is recorded, in at most three tries. It shows whether the new choice is really used, and doesn't hold up the fix of the reported fault.

| Option | Description |
| --- | --- |
| A | Only if a recorded handover to Routing without a team is seen, in at most three tries with a request that fits no team clearly. If none is seen, a new issue follows. The recorded call "E2E 09" stays the acceptance of this issue. |
| B | Keep the check: asking what it is about is fine too, as long as the agent doesn't refuse. |
| C | Accept as a known risk, with your reason |
| Short | Your own resolution, up to 10 words |

Depends on: none. Covers: [F5: quickstart.md, step 4](https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/quickstart.md#4-recorded-call-after-the-deployment).

## Settled

- Your answers to Q1 to Q3 (K672-1) are in [the questions of the clarify round](https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/questions.md).
- F1, connected teams: the text now follows your answer to Q3 as written. An agent therefore reads at most 200
  characters of the description of a connected team, today up to 1,000. My earlier decision Q6 is withdrawn.
- F4, shared examples: fixed, and confirmed by the review agent (agent decision Q10).
- Severity: the review agent first rated F2 and F4 HIGH. I rate them MEDIUM, and it raised no objection. It rates F3 CRITICAL, because my
  first fix may contradict your answer to Q2.

## Presentation record

For the agent that applies the answers:

```json
{"gate": "analyze", "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968", "presentation_id": "K672-2", "ready_ids": ["Q12", "Q13", "Q14"], "prior_ids": ["K672-1"]}
```

### Analysis scan

```json
{"revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968", "pass": 2, "finding_ids": ["F2", "F3", "F5"]}
```

```json
[
 {
  "feature": "672-know-other-teams",
  "id": "Q12",
  "decision": "names-over-limit",
  "question": "What happens to the text if the names of the teams alone are longer than 1,000 characters?",
  "scope": "FR-003, text and voice",
  "premises": [
   "The answer to Q2 sets at most 1,000 characters and says that all teams stay named.",
   "A configuration can have 50 communities with names of up to 128 characters.",
   "Agent decision Q9 keeps the end of today's text."
  ],
  "consequences": "Decides whether a very large configuration still names every team. Replaces or confirms agent decision Q9.",
  "prerequisites": [],
  "options": {
   "A": "All names are shortened equally, to 18 characters each. Every team stays named, and the limit always holds. This is one more step in the table of lengths.",
   "B": "The text ends at 1,000 characters, as today. The last teams aren't named, but an agent can still choose them.",
   "Short": "Your own resolution, up to 10 words"
  },
  "recommendation": "A",
  "rationale": "shorten all names equally, so every team stays named within the limit. It follows both parts of your answer, and costs one more line in the table of lengths.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [
   {
    "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
    "pass": 2,
    "id": "F3",
    "severity": "CRITICAL",
    "location": "spec.md, FR-003 and Q9",
    "summary": "Agent decision Q9 lets the text end at the limit, although the answer to Q2 says that all teams stay named.",
    "source": "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/spec.md#functional-requirements"
   }
  ],
  "evidence": [],
  "escalation": "The finding came back after its fix. The first fix, agent decision Q9, didn't resolve it.",
  "presented": {
   "gate": "analyze",
   "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
   "presentation_id": "K672-2",
   "status": "ready"
  }
 },
 {
  "feature": "672-know-other-teams",
  "id": "Q13",
  "decision": "unsure-marker",
  "question": "How does a stored text conversation keep \"not sure\" apart from a team?",
  "scope": "FR-002 and FR-006, stored text conversations",
  "premises": [
   "The stored field accepts only IDs, and the previous version refuses unknown fields.",
   "Agent Studio creates community IDs with a random part.",
   "Agent decision Q8 leaves the choice out if a community has the ID not_sure."
  ],
  "consequences": "Decides what is stored during an unfinished handover, and what the previous version makes of it. Replaces or confirms agent decision Q8.",
  "prerequisites": [],
  "options": {
   "A": "Store the agent's own team instead. An agent can never name its own team, so this can only mean \"not sure\". The model's choice gets a space, \"not sure\", which no ID can have. The special case of Q8 goes away.",
   "B": "Keep the design. The mix-up needs an imported team with exactly this ID, published at that moment.",
   "C": "Accept as a known risk, with your reason",
   "Short": "Your own resolution, up to 10 words"
  },
  "recommendation": "A",
  "rationale": "store the agent's own team as the sign for \"not sure\". Nothing can be mixed up any more, and a special case goes away. The one drawback: if the previous version is deployed again, a conversation that waits at Routing at that moment goes back to its own team once.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [
   {
    "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
    "pass": 2,
    "id": "F2",
    "severity": "MEDIUM",
    "location": "data-model.md, the running transfer",
    "summary": "A stored not_sure can change its meaning if a later revision has a community with this ID.",
    "source": "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/data-model.md#the-running-transfer-through-routing"
   }
  ],
  "evidence": [],
  "escalation": "The finding came back after its fix. The first fix, agent decision Q8, covers only a single revision.",
  "presented": {
   "gate": "analyze",
   "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
   "presentation_id": "K672-2",
   "status": "ready"
  }
 },
 {
  "feature": "672-know-other-teams",
  "id": "Q14",
  "decision": "unsure-live-check",
  "question": "When does the manual check of an unsure agent count as passed after the deployment?",
  "scope": "FR-002, manual check after the deployment",
  "premises": [
   "No evaluation suite with the real model exists.",
   "The shipped platform rule stays (agent decision Q7).",
   "Agent decision Q11 adds the current manual check."
  ],
  "consequences": "Decides what a person has to see after the deployment. Replaces or confirms agent decision Q11.",
  "prerequisites": [],
  "options": {
   "A": "Only if a recorded handover to Routing without a team is seen, in at most three tries with a request that fits no team clearly. If none is seen, a new issue follows. The recorded call \"E2E 09\" stays the acceptance of this issue.",
   "B": "Keep the check: asking what it is about is fine too, as long as the agent doesn't refuse.",
   "C": "Accept as a known risk, with your reason",
   "Short": "Your own resolution, up to 10 words"
  },
  "recommendation": "A",
  "rationale": "it counts only if a handover to Routing without a team is recorded, in at most three tries. It shows whether the new choice is really used, and doesn't hold up the fix of the reported fault.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/spec.md#functional-requirements"
  ],
  "findings": [
   {
    "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
    "pass": 2,
    "id": "F5",
    "severity": "MEDIUM",
    "location": "quickstart.md, step 4",
    "summary": "The manual check can pass without a single handover with the choice not sure.",
    "source": "https://github.com/PerfectThymeTech/allegro/blob/063bf4eb389b94e014d15e816f98df7f96002968/specs/672-know-other-teams/quickstart.md#4-recorded-call-after-the-deployment"
   }
  ],
  "evidence": [],
  "escalation": "The finding came back after its fix. The first fix, agent decision Q11, added a check that is too weak.",
  "presented": {
   "gate": "analyze",
   "revision": "commit:063bf4eb389b94e014d15e816f98df7f96002968",
   "presentation_id": "K672-2",
   "status": "ready"
  }
 }
]
```
