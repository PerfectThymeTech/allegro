---
feature: 616-audit-blocks-high
gate: clarify
round: 1
status: answered
presentation_id: P616C1
---

# Open questions: clarify round 1

Answered on 2026-12-30 with option A for Q1 and Q2 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/625#issuecomment-8218815634).

Presentation ID: **P616C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept both recommendations:

`@copilot P616C1 Q1: yes, Q2: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Python findings without a rating

**Question:** Which rating counts for a Python finding whose own record has none?

Why it matters: I tried it with an old version of `idna`: the audit reports PYSEC-2024-60, which has no rating. GitHub rates the same advisory (GHSA-jjg7-2v4v-x38h) MODERATE. The issue says that MODERATE never blocks and unknown always does, so both rules apply here.

**Recommended:** Option A: Otherwise nearly every MODERATE Python finding would block, which the issue rules out. A finding that nobody has rated still blocks.

| Option | Description |
| --- | --- |
| A | The rating of the GitHub record that the finding names as the same advisory. With several, the highest counts. Without any, the check blocks. |
| B | None. Such a finding counts as unknown and blocks, also if GitHub rates it MODERATE. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 to FR-003 in the [spec](spec.md).

## Q2: A heading that another feature links to

**Question:** What should happen to the heading "Approved Mirror-Gap Exceptions" in `docs/security.md`, which a finished feature still links to?

Why it matters: The [quickstart of feature 002](../002-multimodal-agent-management/quickstart.md) links to this heading. I tried removing it: the documentation check fails, and with it `Project checks`. The constitution doesn't allow me to change that quickstart.

**Recommended:** Option A: It removes everything the issue names except the heading, and needs neither an edit in feature 002 nor a weaker check.

| Option | Description |
| --- | --- |
| A | The heading stays, and below it only the sentence on what blocks and that there are no exceptions anymore. All other text of the section goes. |
| B | The heading and the dated history stay, marked as ended. |
| C | The section goes completely, and the documentation check no longer checks such links in finished features. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007 and SC-004 in the [spec](spec.md).

## Blocked

None.

## Settled

None.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:b5c4d3898897191cbaeec1d47b2e09d9c51fa33c",
  "presentation_id": "P616C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "616-audit-blocks-high",
   "id": "Q1",
   "question": "Which rating counts for a Python finding whose own record has none?",
   "decision": "unrated-python-findings",
   "scope": "Python findings of the dependency check.",
   "premises": [
    "The Python audit reports PYSEC IDs, and these records have no rating.",
    "The same advisory usually also has a GitHub record with a rating.",
    "The issue blocks on an unknown severity and never on LOW or MODERATE."
   ],
   "consequences": "Decides whether MODERATE Python findings can still stop CI.",
   "prerequisites": [],
   "options": {
    "A": "The rating of the GitHub record that the finding names as the same advisory. With several, the highest counts. Without any, the check blocks.",
    "B": "None. Such a finding counts as unknown and blocks, also if GitHub rates it MODERATE.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Otherwise nearly every MODERATE Python finding would block, which the issue rules out. A finding that nobody has rated still blocks.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/issues/616"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:b5c4d3898897191cbaeec1d47b2e09d9c51fa33c",
    "presentation_id": "P616C1",
    "status": "ready"
   }
  },
  {
   "feature": "616-audit-blocks-high",
   "id": "Q2",
   "question": "What should happen to the heading Approved Mirror-Gap Exceptions in docs/security.md, which a finished feature still links to?",
   "decision": "exceptions-heading",
   "scope": "docs/security.md and the documentation check.",
   "premises": [
    "The issue removes the section.",
    "The quickstart of feature 002 links to its heading, and the documentation check fails for a link without a target.",
    "Principle XIII forbids editing the directory of another feature."
   ],
   "consequences": "Decides whether the heading stays.",
   "prerequisites": [],
   "options": {
    "A": "The heading stays, and below it only the sentence on what blocks and that there are no exceptions anymore. All other text of the section goes.",
    "B": "The heading and the dated history stay, marked as ended.",
    "C": "The section goes completely, and the documentation check no longer checks such links in finished features.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It removes everything the issue names except the heading, and needs neither an edit in feature 002 nor a weaker check.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/issues/616"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:b5c4d3898897191cbaeec1d47b2e09d9c51fa33c",
    "presentation_id": "P616C1",
    "status": "ready"
   }
  }
 ]
}
```
