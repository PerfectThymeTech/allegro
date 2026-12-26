---
feature: 346-test-lab-page
gate: clarify
round: 1
status: answered
presentation_id: P346-1
---

# Open questions: clarify round 1

Answer on the pull request, for example: `@copilot P346-1 Q1: yes, Q2: yes, Q3: yes`.
`yes` accepts the recommendation. The issue already decides everything else.

## Ready

## Q1: Page structure

**Question:** Is this the right reading of the images in #346: the header with
**New session** on top, then one card with the session bar, thread and
composer, and **Behind the scenes** to its right, or below it at 1180 px or
less? (FR-001, FR-005)

Why it matters: It fixes the layout and the reading order before planning.

**Recommended:** Option A: It is the layout approved and tested in #132, so
the page only moves.

| Option | Description |
| --- | --- |
| A | Conversation card, side panel right or below |
| B | Conversation only; add the side panel with its contents later |
| Short | Provide a different short answer (5 words) |

**Answer:** A, the layout from #132, moved as it is ([reply](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8083566006), 2026-12-26).

Depends on: none. Covers: [FR-001 and FR-005](spec.md#functional-requirements).
Scope, premises and consequences: the v2 page only. The images also show parts
that this version leaves out: the other header buttons, turn details, trace
contents and switching channels within one conversation. With B, the page
drops the panel that the issue asks for.

## Q2: Agent name

**Question:** May the page show the neutral label "Agent" to everyone for now,
although the images show names such as "Billing Desk"? (FR-004)

Why it matters: The tested page never receives agent names, so moving it as it
is shows "Agent" even to editors, who can see the names in Agent Studio.

**Recommended:** Option A: It keeps this issue a move. Names need a new way to
reach the page, which can be its own change.

| Option | Description |
| --- | --- |
| A | "Agent" for everyone now; names in a later issue |
| B | Names for editors now; "Agent" for testers without the editor role |
| Short | Provide a different short answer (5 words) |

**Answer:** A, names for editors come with #142 ([reply](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8083566006), 2026-12-26).

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope, premises and consequences: the v2 page only. With A, a handover is not
visible by name. B adds a read of the published agents for editors, with its
own access checks and tests. Neither option shows IDs or gives anyone new access.

## Q3: Diagram

**Question:** Does this change need a new diagram in the documentation? (FR-001)

Why it matters: A diagram must be kept current afterwards.

**Recommended:** Option A: The management guide already has a diagram of this
conversation's flow. It stays correct; only the text around it changes.

| Option | Description |
| --- | --- |
| A | Not required; keep the existing diagram |
| B | Required: add a page diagram to the management guide |
| Short | Provide a different short answer (5 words) |

**Answer:** A, only correct the text around the existing diagram ([reply](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8083566006), 2026-12-26).

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: documentation of this page only.

## Record

```json
{"presentation": {"gate": "clarify", "revision": "39936cd0", "presentation_id": "P346-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```
