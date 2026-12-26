---
feature: 133-conversations-list
gate: clarify
round: 1
status: answered
presentation_id: P133-C1
---

# Questions: clarify round 1

All four were answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/366#issuecomment-8089094322),
see [Settled](#settled). The list below is what was asked.

Presentation ID: **P133-C1**. Please answer in one comment on
[the pull request](https://github.com/PerfectThymeTech/allegro/pull/366), for example:

`@copilot P133-C1 Q1: A, Q2: A, Q3: A, Q4: A`

`Q2: yes` accepts the recommendation. Questions you leave out stay open. Short
answers allow five words. The questions refer to the [specification at 22b47c8](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md).
Its [assumptions](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md#assumptions) list what isn't asked here; correct them in the same comment if one is wrong.

## Ready

## Q1: Layout

**Question:** Should the page follow the issue's images in structure and reading order, without the parts that are out of scope?

Why it matters: the images still contain the detail panel, **Audible p95** and **Export events**, which other issues add.

**Recommended:** Option A: the issue shows this layout, and an empty third would look broken until #143.

| Option | Description |
| --- | --- |
| A | Follow the images: search and filters in one row with the number at the end, then one card with the privacy line and the table. The table takes the full width until #143 adds the detail panel. On narrow screens the filters wrap and the table scrolls inside its card |
| B | Same order, but keep the right third empty for the later detail panel |
| Short | Another structure |

Depends on: none. Covers: [FR-002, FR-003, FR-006, FR-011, FR-014](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md#functional-requirements).
Scope: Conversations page. Premises: The images still show parts that the issue excludes. Consequence: Sets the layout and the visual decision.

## Q2: Diagram

**Question:** Does this feature need a new diagram in the documentation?

Why it matters: without your answer a diagram and its index entry stay mandatory.

**Recommended:** Option A: the page only reads, in one direction, so text is enough.

| Option | Description |
| --- | --- |
| A | Not required: a short text and a table of page states explain it |
| B | Required: a sequence diagram of browser, management app and runtime for loading, paging and names |

Depends on: none. Covers: [FR-002, FR-005, FR-010 (documentation)](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md#functional-requirements).
Scope: Documentation of the Conversations page. Premises: The page only reads and has no steps that depend on each other over time. Consequence: Sets the diagram decision.

## Q3: Conversation id

**Question:** Should a complete conversation id find the conversation even when the chosen time or other filters would hide it?

Why it matters: the default is the last 24 hours. An id from a tester's report two days ago would otherwise find nothing.

**Recommended:** Option A: an id names exactly one conversation, so other filters can only hide it.

| Option | Description |
| --- | --- |
| A | Yes: an id looks through the last 30 days and ignores the other filters. They stay set, are shown as not applied, and apply again when the id is removed |
| B | No: the id is one more filter. If nothing matches, the page suggests a longer time and **Clear filters** |

Depends on: none. Covers: [FR-006, FR-007, FR-008](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md#functional-requirements).
Scope: Search by conversation id. Premises: The default time is the last 24 hours; One list read covers at most 31 days. Consequence: Decides what the search finds. With A, conversations older than 30 days are still not found.

## Q4: Security review

**Question:** Testers will newly see agent and community names, published tool names and revision numbers; may the independent security review of this wait until v2 is activated (#297)?

Why it matters: the constitution asks for this review before approval when access changes. Only a person can defer it, and only while the feature is off.

**Recommended:** Option A: v2 is off by default, and #135 deferred its review of tester access the same way.

| Option | Description |
| --- | --- |
| A | Yes: defer the review to #297, before v2 is first switched on |
| B | No: a security owner reviews the design on this pull request before approval |

Depends on: none. Covers: [FR-005, FR-006, FR-007, FR-012](https://github.com/PerfectThymeTech/allegro/blob/22b47c8/specs/133-conversations-list/spec.md#functional-requirements).
Scope: Tester access to names from published revisions. Premises: The constitution requires a security owner's review before approval when access changes, unless a person defers it for a disabled feature; The v2 shell is off by default. Consequence: Decides whether approval can follow without that review.

## Blocked

None.

## Settled

[Answered](https://github.com/PerfectThymeTech/allegro/pull/366#issuecomment-8089094322) from @marvinbuss's
account, for the specification at 22b47c8. Copilot decided these under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
They aren't his personal decisions.

- **Q1:** A. Follow the images. Full width until #143 adds the detail panel.
- **Q2:** A. No diagram.
- **Q3:** A. A complete id looks through the last 30 days. The other filters stay set and are shown as not applied.
- **Q4:** A. The independent security review waits until #297, before v2 is switched on.

Agent decisions after the round, for confirmation with the approval:

- **Q5:** "No conversations yet" appears only when the last 30 days hold none. **Clear filters** removes every choice and shows the last 30 days.
- **Q6:** A complete conversation id is 32 hexadecimal characters, or `test-` followed by them.

## Presentation record

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "22b47c8",
    "presentation_id": "P133-C1",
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
