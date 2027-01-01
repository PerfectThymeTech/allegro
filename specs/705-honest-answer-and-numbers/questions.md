---
feature: 705-honest-answer-and-numbers
gate: clarify
round: 1
status: open
presentation_id: P705-1
---

# Open questions: clarify round 1

Two decisions about the numbers need you. The issue already settles the honest answer about being
an AI. Answer both in one comment on the pull request, for example
`@copilot P705-1 Q1: A, Q2: A`. `Q1: yes` accepts a recommendation. An item you leave out stays
open.

The [spec](https://github.com/PerfectThymeTech/allegro/blob/e080ca9db417241f30e3bb73b57aca7dcc49d122/specs/705-honest-answer-and-numbers/spec.md) has the details. There
is no code yet.

## Ready

## Q1: Where the rule for numbers applies

**Question:** Should the rule for numbers work in every call at once, or only in workflows that use the default voice rules?

Why it matters: a published version keeps its own copy of the default voice rules, so option B
changes nothing in your calls until someone acts.

**Recommended:** Option A: it fixes published versions and workflows with own texts as soon as it is deployed, and it is right for every call center.

| Option | Description |
| --- | --- |
| A | Every call: a fixed line of the application. Editors can't see or change it in the workflow. |
| B | Only the default voice rules. Editors see and can change it. A published version gets it after "Restore default" and a publish, a workflow with own rules never. |

Depends on: nothing. Covers: FR-004, FR-005, FR-006. Scope: calls only; text conversations don't
change.

## Q2: A word and digits that don't match

**Question:** What should the agent do if the word and the digits don't match, such as "fifty, five one"?

Why it matters: a wrong guess looks up another order, and a question costs the caller one more turn.

**Recommended:** Option A: one short question is better than the wrong order.

| Option | Description |
| --- | --- |
| A | Ask once, in a few words, which number is meant. |
| B | The digits count, here 51, without a question. |

Depends on: nothing. Covers: FR-004. Scope: only numbers whose word and digits differ; "fifty,
five zero" is always 50.

## Settled

- The issue decides: the honest answer comes with the rest of the request, a greeting doesn't
  count as the answer, and only the corrected number counts.
- Agent decision, for your approval to confirm: no new visual and no diagram, because no page
  changes.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:e080ca9db417241f30e3bb73b57aca7dcc49d122", "presentation_id": "P705-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
