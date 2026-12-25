---
feature: 135-console-overview
gate: clarify
round: 2
status: answered
presentation_id: P135-2
---

# Open questions: clarify round 2

The approved plan assumed that testers can read the configuration answer. They
can't: the server refuses it to a tester's browser on purpose, so testers would
always see "Live revision can't be read". Implementation of T003 is stopped.

Answer in one pull request comment, for example `P135-2 Q7: A`.
`Q7: recommended` accepts the recommendation.

## Q7: Live revision for testers

**Question:** How does a tester see the live revision?

Why it matters: the issue promises it to testers, but the configuration that
holds it also contains prompts they may not read.

**Recommended:** Option A: it is the only option that meets the issue and keeps the configuration closed.

| Option | Description |
| --- | --- |
| A | The server gives editors and testers only the revision number and whether anything is live |
| B | Testers see "Live revision can't be read"; only editors see the revision |
| C | Let testers' browsers read the whole configuration answer |

Depends on: none. Covers: FR-001, FR-002.

Scope, premises and consequences: v2 page only, no new endpoint or role. Option A
lets testers see two facts they can't see today, which makes this a high-risk
change by the repository's rules. Option B departs from the issue. Option C
exposes prompts and reverses a tested access rule.
