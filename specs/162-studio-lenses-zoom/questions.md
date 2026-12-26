---
feature: 162-studio-lenses-zoom
gate: clarify
round: 1
status: answered
presentation_id: P162-C1
---

# Open questions: clarify round 1

Presentation ID: **P162-C1**, for the [specification](spec.md) at
[2f54440](https://github.com/PerfectThymeTech/allegro/commit/2f54440a91ecb1edfb141e5bbd055b94884c6e25).

To answer, add one comment on the pull request, for example
`@copilot P162-C1 Q1: A, Q2: A, Q3: A`. `Q1: yes` accepts the recommendation.
Questions you leave out stay open.

## Ready

## Q1: Look of the canvas

**Question:** Should the canvas look and read as in the three images of the issue, with readable agent names as the one difference? (FR-001, FR-002, FR-004, FR-008)

Why it matters: This sets the layout and what a faded card looks like. The images fade agent names so much that they miss our contrast rule (WCAG 2.2 AA).

**Recommended:** Option A: It follows the issue and meets the contrast rule.

| Option | Description |
| --- | --- |
| A | As in the images, but the names of faded agents stay readable: view control right of the title, legend top right, toolbar bottom left, minimap bottom right. In Voice and Text the agents with an addition stand out first. |
| B | Same layout, but no card fades. Agents with the addition get a highlight instead. This changes the issue. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001, FR-002, FR-004, FR-008](spec.md#functional-requirements).

## Q2: Diagram

**Question:** Does the documentation need a new diagram for this feature? (FR-013)

Why it matters: This decides whether a diagram and its index entry are part of the work.

**Recommended:** Option A: The feature adds controls to one page and changes no flow between parts.

| Option | Description |
| --- | --- |
| A | No, text and a table of the keys are enough. |
| B | Yes, add a diagram of the canvas areas. |

Depends on: none. Covers: [FR-013](spec.md#functional-requirements).

## Q3: Zoom and position after a size change

**Question:** What should the canvas show when its size changes, for example when the outline opens or the window gets smaller? (FR-005, FR-007, FR-010)

Why it matters: Today the canvas fits everything again after each size change, so opening the outline would undo the zoom the editor just chose.

**Recommended:** Option A: The editor keeps the view they chose, and Fit to screen is one press away.

| Option | Description |
| --- | --- |
| A | Keep zoom and position once the editor has changed them or they were restored. Until then, fit everything again. |
| B | Always fit everything again, as today. Opening the outline then replaces the zoom and position the editor chose. |

Depends on: none. Covers: [FR-005, FR-007, FR-010](spec.md#functional-requirements).

## Blocked

None.

## Settled

- Q1: A, Q2: A, Q3: A, for the specification at `2f54440` ([P162-C1](https://github.com/PerfectThymeTech/allegro/pull/397#issuecomment-8100812580)). Integrated in
  [Clarifications](spec.md#clarifications). Decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
  and posted from @marvinbuss's account; not his personal decision.

## Presentation record

```json
{"gate": "clarify", "revision": "2f54440", "presentation_id": "P162-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

<details>
<summary>Choices as presented</summary>

```json
[
  {
    "feature": "162-studio-lenses-zoom",
    "id": "Q1",
    "question": "Should the canvas look and read as in the three images of the issue, with readable agent names as the one difference?",
    "scope": "v2 Agent Studio canvas and studio bar",
    "premises": [
      "The issue fixes the position of the view control, toolbar and minimap",
      "The images fade agent names so much that they miss WCAG 2.2 AA contrast"
    ],
    "consequences": "Sets the layout and what a faded card looks like",
    "prerequisites": [],
    "options": {
      "A": "As in the images, but the names of faded agents stay readable: view control right of the title, legend top right, toolbar bottom left, minimap bottom right. In Voice and Text the agents with an addition stand out first.",
      "B": "Same layout, but no card fades. Agents with the addition get a highlight instead. This changes the issue.",
      "Short": "Provide a different short answer (5 words)"
    },
    "recommendation": "A",
    "rationale": "It follows the issue and meets the constitution's contrast rule.",
    "requirements": [
      "spec.md#functional-requirements"
    ],
    "findings": [],
    "evidence": [],
    "presented": {
      "gate": "clarify",
      "revision": "2f54440",
      "presentation_id": "P162-C1",
      "status": "ready"
    }
  },
  {
    "feature": "162-studio-lenses-zoom",
    "id": "Q2",
    "question": "Does the documentation need a new diagram for this feature?",
    "scope": "docs/management-frontend.md and docs/configuration-guide.md",
    "premises": [
      "No system, data flow or process changes"
    ],
    "consequences": "Decides whether a diagram and its index entry are part of the work",
    "prerequisites": [],
    "options": {
      "A": "No, text and a table of the keys are enough.",
      "B": "Yes, add a diagram of the canvas areas."
    },
    "recommendation": "A",
    "rationale": "The feature adds controls to one page and changes no flow between parts.",
    "requirements": [
      "spec.md#functional-requirements"
    ],
    "findings": [],
    "evidence": [],
    "presented": {
      "gate": "clarify",
      "revision": "2f54440",
      "presentation_id": "P162-C1",
      "status": "ready"
    }
  },
  {
    "feature": "162-studio-lenses-zoom",
    "id": "Q3",
    "question": "What should the canvas show when its size changes, for example when the outline opens or the window gets smaller?",
    "scope": "v2 Agent Studio canvas",
    "premises": [
      "Today the canvas fits everything again after each size change",
      "Zoom and position are remembered"
    ],
    "consequences": "Decides whether opening the outline can undo a chosen zoom and position",
    "prerequisites": [],
    "options": {
      "A": "Keep zoom and position once the editor has changed them or they were restored. Until then, fit everything again.",
      "B": "Always fit everything again, as today. Opening the outline then replaces the zoom and position the editor chose."
    },
    "recommendation": "A",
    "rationale": "Otherwise opening the outline would undo the zoom the editor just chose. Fit to screen is one press away.",
    "requirements": [
      "spec.md#functional-requirements"
    ],
    "findings": [],
    "evidence": [],
    "presented": {
      "gate": "clarify",
      "revision": "2f54440",
      "presentation_id": "P162-C1",
      "status": "ready"
    }
  }
]
```

</details>
