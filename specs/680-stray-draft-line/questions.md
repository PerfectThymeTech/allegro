---
feature: 680-stray-draft-line
gate: clarify
round: 1
status: answered
presentation_id: P680C1
---

# Open questions: clarify round 1

Presentation ID: **P680C1**

Answer on the pull request with one comment that starts with `@copilot`. To accept
the recommendation:

`@copilot P680C1 Q1: yes`

You can also name a letter, for example `Q1: B`. This answer doesn't approve the
implementation; that is a separate question after the plan.

## Ready

## Q1: Harmless names without a style

**Question:** Do three harmless names without a style also count as "a class that isn't defined"?

Why it matters: The issue asks that no other place uses such a class. The search found no other text or control that looks wrong, but three names have no style. `allegro-size-default` and `allegro-chip-default` only say "standard size" on shared buttons and labels, and `nodrag` tells the graph library not to drag a node by its button.

**Recommended:** Option A: The three names hide no fault, and nobody sees a difference. The repair stays small.

| Option | Description |
| --- | --- |
| A | No. Only names that are meant to change the look count. The three stay as they are. |
| B | Yes. The two size names are removed from the shared buttons and labels too; `nodrag` stays, because the graph library needs it. |
| C | No, as in A, but a new automatic check also reports any future name without a style, with these three as listed exceptions. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-005 in the [spec](spec.md).

**Answer:** A, by @marvinbuss on 2026-12-31 ([comment](https://github.com/PerfectThymeTech/allegro/pull/681#issuecomment-8255831761)).

## Blocked

None.

## Settled

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:d98e6454eeb8e9ea4a17f104e7dc2f914001b208",
    "presentation_id": "P680C1",
    "ready_ids": [
      "Q1"
    ],
    "prior_ids": []
  },
  "choices": [
    {
      "feature": "680-stray-draft-line",
      "id": "Q1",
      "question": "Do three harmless names without a style also count as \"a class that isn't defined\"?",
      "scope": "Names of styles used in the management console",
      "premises": [
        "rx-sr-only is the only name meant to change the look that has no style",
        "allegro-size-default and allegro-chip-default mean the standard size and change nothing",
        "nodrag is a marker that the graph library reads"
      ],
      "consequences": "Decides whether the repair stays at the two texts or also changes shared controls or adds a check.",
      "prerequisites": [],
      "options": {
        "A": "No. Only names that are meant to change the look count. The three stay as they are.",
        "B": "Yes. The two size names are removed from the shared buttons and labels too; nodrag stays, because the graph library needs it.",
        "C": "No, as in A, but a new automatic check also reports any future name without a style, with these three as listed exceptions.",
        "Short": "A different short answer (at most 5 words)"
      },
      "recommendation": "A",
      "rationale": "The three names hide no fault, and nobody sees a difference. The repair stays small.",
      "requirements": [
        "specs/680-stray-draft-line/spec.md"
      ],
      "findings": [],
      "evidence": [],
      "presented": {
        "gate": "clarify",
        "revision": "commit:d98e6454eeb8e9ea4a17f104e7dc2f914001b208",
        "presentation_id": "P680C1",
        "status": "ready"
      }
    }
  ]
}
```
