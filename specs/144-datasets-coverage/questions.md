---
feature: 144-datasets-coverage
gate: clarify
round: 1
status: answered
presentation_id: P144C1
---

# Open questions: clarify round 1

Answer all five with one pull request comment. To accept every recommendation, write:
`@copilot P144C1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`. `yes` also accepts a recommendation.
Questions you leave out stay open. This doesn't approve implementation yet.

## Ready

All five are settled: option A each, see the [clarifications](spec.md#clarifications).

## Q1: Layout and reading order

**Question:** Should the Coverage card sit under the table with the details beside both, as in the image, and come after the details on a narrow screen?

Why it matters: this fixes what people see first, and the order for keyboards and screen readers.

**Recommended:** Option A: it follows the image, and on a phone the details stay right after the table, as today.

| Option | Description |
| --- | --- |
| A | Wide: table with Coverage below it on the left, details on the right. Narrow: table, details, Coverage. |
| B | Wide: as in A. Narrow: table, Coverage, details. |
| C | Coverage across the full width, below the table and the details, on every screen. |

In every option the card reads: title and number of gaps, the grid, then the sentence that
names the gaps. At a glance, people should notice the marked gaps first.

- Depends on: nothing. Covers: [FR-003](spec.md#functional-requirements).

## Q2: Diagram

**Question:** Does this feature need a new diagram in the documentation?

Why it matters: without your answer, the process requires a diagram and an index entry.

**Recommended:** Option A: the architecture diagram already shows the Datasets page reading from the evaluation service, and this adds no new part.

| Option | Description |
| --- | --- |
| A | No new diagram. Describe the card in the existing text. |
| B | Add a diagram of how cases become counts and gaps. |

- Depends on: nothing. Covers: [the feature's documentation](spec.md#requirements).

## Q3: The sentence with many gaps

**Question:** What should the sentence say when there are too many gaps to read comfortably?

Why it matters: 50 scenarios can have up to 100 gaps, and naming each would make a very long sentence.

**Recommended:** Option A: it stays readable, and the grid still marks every gap it shows.

| Option | Description |
| --- | --- |
| A | Name up to three scenarios per source, then the rest as a number: "No chats for Billing dispute, Card lost, Refund and 4 more." |
| B | Name every gap, however long the sentence gets. |
| C | Name up to three per source, with a button that shows all of them. |

- Depends on: nothing. Covers: [FR-005](spec.md#functional-requirements).

## Q4: Which spelling is kept

**Question:** When an editor types "billing dispute" and "Billing dispute" already exists, should the case be saved with the existing spelling?

Why it matters: the card shows one row either way. This decides whether the stored cases also stay consistent.

**Recommended:** Option A: it prevents a second spelling at the source, which is the reason for the suggestions.

| Option | Description |
| --- | --- |
| A | Save the existing spelling. If stored cases already differ, use the most common spelling, or the first alphabetically if tied. |
| B | Save what the editor typed. Only the card and the suggestions treat both as one, and show the most common spelling. |

Neither option changes cases that are already stored.

- Depends on: nothing. Covers: [FR-009](spec.md#functional-requirements).

## Q5: Extending the shared heatmap

**Question:** May the shared heatmap be extended so that it can show numbers that change while the page is open?

Why it matters: the issue allows extending it only for the gap marking. It already marks gaps, but it
only accepts numbers that are fixed when the app is built, so it can't show stored cases yet.

**Recommended:** Option A: one heatmap keeps the look and the screen-reader text the same everywhere.

| Option | Description |
| --- | --- |
| A | Extend `heatmap` in `components/charts.py` to accept live numbers. Its look and existing use stay the same. |
| B | Leave it alone and build a separate grid with the same look in the new Coverage module. |

- Depends on: nothing. Covers: the *Component* decision in issue #144 and [FR-004](spec.md#functional-requirements).

## Context

Assumed unless you object: exploratory datasets count, and suggestions also include scenarios
from datasets used for judges. See the [assumptions](spec.md#assumptions) and
[FR-008](spec.md#functional-requirements).

Presentation record: `{"gate": "clarify", "revision": "a860c58", "presentation_id": "P144C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}`
