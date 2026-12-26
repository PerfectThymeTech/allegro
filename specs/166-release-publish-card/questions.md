---
feature: 166-release-publish-card
gate: clarify
round: 1
status: answered
presentation_id: P166-C1
---

# Questions: clarify round 1

These questions were asked about this [version of the specification](https://github.com/PerfectThymeTech/allegro/blob/6fc0de53fbc62bbd80923868837b6f4f00c3f609/specs/166-release-publish-card/spec.md).

All four are answered with option A in [this comment](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637), decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not as personal decisions of @marvinbuss.

## Ready

None.

## Q1: Layout of the card

**Question:** Should the card be a third column to the right of the review, as in the image, and read from top to bottom as result, problems, warnings, passed checks, update or confirmation, release note and publish button?

Why it matters: this fixes the structure of the page and what an editor sees first: whether the draft can go live, and if not, why.

**Recommended:** Option A: It matches the image and the answer for #154, which reserved the third column for this issue. The result stays visible next to the changes.

| Option | Description |
| --- | --- |
| A | Third column. The result (Passed, warnings or problems) is at the top, the publish button with its first reason at the bottom. On windows too narrow for three columns, the card moves below the review. |
| B | Two columns as today, with the card below the review in the right column at every width. |
| C | Two columns as today, with the card above the review, so publishing comes before the changes. |

Depends on: none. Covers: [FR-001, FR-002, FR-005, FR-009, FR-014](https://github.com/PerfectThymeTech/allegro/blob/6fc0de53fbc62bbd80923868837b6f4f00c3f609/specs/166-release-publish-card/spec.md#functional-requirements).
Scope: Structure and reading order of the Releases page while the user's own draft is selected. Premises: The image is a visual reference; Quality gate and approval are left out.
Consequences: Sets the page grid, the reading order and the keyboard order; colleague drafts and revisions keep two columns.

## Q2: Diagram

**Question:** Is a diagram needed for this feature, and if so, is it enough to update the existing draft flow in the configuration guide?

Why it matters: the guide already shows the path from saving to publishing, and it would no longer match the page.

**Recommended:** Option A: One flow stays correct from saving to publishing, and there is no second diagram to maintain.

| Option | Description |
| --- | --- |
| A | Yes: update the existing flow with check, warnings, release note, publish and unknown result. No new diagram. |
| B | Yes: keep the existing flow and add a separate diagram for the check and publish steps. |
| C | No diagram change; describe the steps in text only. |

Depends on: none. Covers: [FR-004, FR-005, FR-009, FR-015](https://github.com/PerfectThymeTech/allegro/blob/6fc0de53fbc62bbd80923868837b6f4f00c3f609/specs/166-release-publish-card/spec.md#functional-requirements).
Scope: Diagrams in docs/configuration-guide.md for this feature. Premises: The configuration guide has one draft flow from save to publish.
Consequences: Decides whether the diagram and its index entry are part of the plan.

## Q3: Where it works after merge

**Question:** Should this work only in the test host after the merge, like the draft review of #154, with the independent security and privacy reviews done in #298 before drafts are switched on?

Why it matters: personal drafts are off in every environment. The project rules require these reviews, and only a person can move them to the activation.

**Recommended:** Option A: It is the same path as #154, can be undone by a revert, and drafts, review and publishing are then reviewed together.

| Option | Description |
| --- | --- |
| A | Yes: only in the test host. The security and privacy reviews of the note and the publish path move to #298 and must be finished before activation. Every environment keeps today's Releases page. |
| B | Only in the test host, but the security and privacy reviews must be finished before this pull request merges. |
| C | Switch on drafts, review and this card in a deployed environment as part of this work. |

Depends on: none. Covers: [FR-008, FR-012, FR-014](https://github.com/PerfectThymeTech/allegro/blob/6fc0de53fbc62bbd80923868837b6f4f00c3f609/specs/166-release-publish-card/spec.md#functional-requirements).
Scope: Reach after merge and timing of the independent security and privacy reviews. Premises: Only the test host serves personal drafts; Issue #298 owns the reviews before drafts are activated.
Consequences: A records a review deferral with owner #298; the usual pull request reviews and checks still apply before merge.

## Q4: Plain wording for refused discards and loads

**Question:** Should the same plain sentences also replace the internal names that Releases shows today when discarding a change or loading an earlier revision is refused?

Why it matters: the review from #154 still shows text such as `agents[3].prompt: enabled_prompt` in these two cases, right next to the new card. The issue only names the card.

**Recommended:** Option A: The sentences exist anyway, the change is small, and the page would otherwise explain the same problem in two ways.

| Option | Description |
| --- | --- |
| A | Yes: use the same sentences for refused discards and loads on Releases. |
| B | No: change only the card. The two messages keep the internal names until a separate issue. |

Depends on: none. Covers: [FR-003, FR-013](https://github.com/PerfectThymeTech/allegro/blob/6fc0de53fbc62bbd80923868837b6f4f00c3f609/specs/166-release-publish-card/spec.md#functional-requirements).
Scope: Messages for refused discards and loads on the Releases page. Premises: Discard and load refusals list the path and rule name today; Reviewing and discarding changes is otherwise out of scope.
Consequences: A changes two messages from #154 and the guide text about them; no rule or behavior changes.

## Settled

| Item | Answer | Source |
| --- | --- | --- |
| Q1 | A: third column; below the review when narrow | [P166-C1](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637) |
| Q2 | A: update the existing flow | [P166-C1](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637) |
| Q3 | A: test host only; security and privacy reviews in #298 | [P166-C1](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637) |
| Q4 | A: same sentences for refused discards and loads | [P166-C1](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637) |

## Presentation record

```json
{"gate": "clarify", "revision": "6fc0de53fbc62bbd80923868837b6f4f00c3f609", "presentation_id": "P166-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```
