---
feature: 137-channels-page
gate: clarify
round: 1
status: answered
presentation_id: C137-1
---

# Open questions: clarify round 1

Answer on the pull request, for example: `@copilot C137-1 Q1: yes, Q2: yes`.
`yes` accepts the recommendation. The issue already decides everything else.

Answered: Q1 A, Q2 A in [this reply](https://github.com/PerfectThymeTech/allegro/pull/320#issuecomment-8075331089).

## Ready

## Q1: Page structure

**Question:** Is this the right reading of the images in #137: a section menu
on the left, the settings of the chosen section as cards in the middle, and
the "How a voice turn is built" explainer on the right for Voice only, with
publishing in the page header? (FR-001 to FR-006)

Why it matters: It fixes the layout and the reading order before planning.

**Recommended:** Option A: It matches the images, and keeps publishing
reachable from every section.

| Option | Description |
| --- | --- |
| A | Menu, settings, explainer; publishing in the header |
| B | One long page of cards, with the menu as jump links |
| C | Tabs above the settings, explainer below them |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001 to FR-006](spec.md#functional-requirements).
Scope, premises and consequences: the v2 page only. Reading order is the header,
menu, settings, then explainer. Below 1180 px they stack in that order.

## Q2: Diagram

**Question:** Does this change need a new architecture or flow diagram in the
documentation? (FR-001, FR-006)

Why it matters: A diagram must be kept current afterwards.

**Recommended:** Option A: No data flow, service or publishing step changes.

| Option | Description |
| --- | --- |
| A | Not required |
| B | Required: add a page diagram to the management frontend guide |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001 and FR-006](spec.md#functional-requirements).
Scope, premises and consequences: documentation of this page only.

## Record

```json
{"presentation": {"gate": "clarify", "revision": "33ba8f5", "presentation_id": "C137-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```
