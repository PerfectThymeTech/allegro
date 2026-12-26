---
feature: 147-overview-live-now
gate: clarify
round: 1
status: answered
presentation_id: P147-C1
---

# Open questions: clarify round 1

Presentation ID: **P147-C1**. Please answer in one comment on
[the pull request](https://github.com/PerfectThymeTech/allegro/pull/367), for example:

`@copilot P147-C1 Q1: A, Q2: A, Q3: A, Q4: A`

`Q2: yes` accepts the recommendation. Questions you leave out stay open. Short
answers allow five words. The questions refer to the [specification at ec16f83](https://github.com/PerfectThymeTech/allegro/blob/ec16f83/specs/147-overview-live-now/spec.md).

## Answers

Q1: A, Q2: A, Q3: A, Q4: A, given in [one comment](https://github.com/PerfectThymeTech/allegro/pull/367#issuecomment-8088889294)
from @marvinbuss's account on 2026-12-26. Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal decision of @marvinbuss. All four are integrated in the
[specification](spec.md#clarifications).

## Ready

## Q1: Layout

**Question:** Should the card and the badge follow the issue's two images in structure and reading order, without the two parts that are out of scope?

Why it matters: the images still contain **Open conversations** and "switched mid-call", which this issue leaves out.

**Recommended:** Option A: the issue shows this layout and it fits the two columns.

| Option | Description |
| --- | --- |
| A | Follow the images: heading and refresh note, then total, split bar and legend on the left and up to three rows on the right. On narrow screens the rows move below the counts |
| B | Stack everything: counts and split bar on top, rows below at every width |
| Short | Another structure |

Depends on: none. Covers: [FR-001, FR-002, FR-006, FR-009](https://github.com/PerfectThymeTech/allegro/blob/ec16f83/specs/147-overview-live-now/spec.md#functional-requirements).
Scope: Live now card and sidebar badge. Premises: The images still show Open conversations and switched mid-call, which the issue excludes. Consequence: Sets the layout and the visual decision.

## Q2: Diagram

**Question:** Does this feature need a new diagram in the documentation?

Why it matters: without your answer a diagram and its index entry stay mandatory.

**Recommended:** Option A: the flow is short enough for text.

| Option | Description |
| --- | --- |
| A | Not required: a short text and a table of states explain it |
| B | Required: a sequence diagram of browser, management app and runtime with the refresh and failure rules |

Depends on: none. Covers: [FR-004, FR-005 (documentation)](https://github.com/PerfectThymeTech/allegro/blob/ec16f83/specs/147-overview-live-now/spec.md#functional-requirements).
Scope: Documentation of Live now. Premises: The page has one read, one shared result and three failure rules. Consequence: Sets the diagram decision.

## Q3: Rows without a community

**Question:** What should a row show as community while the conversation isn't in one, for example with the welcome or routing agent?

Why it matters: the issue covers only a community that was removed. A new call has none yet, and "Unknown community" would look like an error.

**Recommended:** Option A: it matches the "Routing / Default" row in the image.

| Option | Description |
| --- | --- |
| A | "Default", as in the Routing row of the issue's image |
| B | "Global", as the Test Lab's voice session shows today |
| C | No community, only the agent |
| Short | Another label |

Depends on: none. Covers: [FR-002](https://github.com/PerfectThymeTech/allegro/blob/ec16f83/specs/147-overview-live-now/spec.md#functional-requirements).
Scope: Community in the three rows. Premises: The live read returns no community in that case; The issue defines only communities that left the published configuration. Consequence: Without a decision these rows would say Unknown community, which reads as an error.

## Q4: Security review

**Question:** Testers will newly see the published names of agents and communities in use; may the independent security review of this wait until v2 is activated (#297)?

Why it matters: the constitution asks for this review before approval when access changes. Only a person can defer it, and only while the feature is off.

**Recommended:** Option A: v2 is off by default, and #135 deferred its review of tester access the same way.

| Option | Description |
| --- | --- |
| A | Yes: defer the review to #297, before v2 is first switched on |
| B | No: a security owner reviews the design on this pull request before approval |

Depends on: none. Covers: [FR-002, FR-007](https://github.com/PerfectThymeTech/allegro/blob/ec16f83/specs/147-overview-live-now/spec.md#functional-requirements).
Scope: Tester access to published names. Premises: The constitution requires a security owner's review before approval when access changes, unless a person defers it for a disabled feature; The v2 shell is off by default. Consequence: Decides whether planning continues to approval without that review.

## Blocked

None.

## Settled

None.

## Presentation record

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "ec16f83",
    "presentation_id": "P147-C1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3",
      "Q4"
    ],
    "prior_ids": []
  }
}
```
