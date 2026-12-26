---
feature: 150-studio-inspector-tabs
gate: clarify
round: 1
status: answered
presentation_id: P150-C1
---

# Open questions: clarify round 1

Presentation ID: **P150-C1**. These three decisions about the
[specification](spec.md) at `ca5abd0` need a person. Answer in one pull request
comment, for example `@copilot P150-C1 Q1: A, Q2: A, Q3: A`, or in a live agent
session.

`Q2: yes` or `Q2: recommended` accepts a recommendation. Unanswered questions
stay open. You can postpone Q3 with `defer Q3: <reason>`; Q1 and Q2 need an
answer. Answering doesn't approve the implementation; that is a separate question
later.

```json
{"gate": "clarify", "revision": "ca5abd0", "presentation_id": "P150-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: Layout

**Question:** Should the inspector keep the header, tab bar and last published line in place while only the open tab scrolls between them? (FR-001, FR-004, FR-007)

Why it matters: this fixes what an editor always sees, for agents and communities.

**Recommended:** Option A: it matches the images in the issue and keeps the switch and status in view in long tabs.

| Option | Description |
| --- | --- |
| A | As pictured. Top to bottom: name and role with the switch on the right, labels, tabs, the open tab, and the last published line. Only the open tab scrolls. |
| B | The same order, but everything scrolls together. This leaves more room in the narrow drawer, but the header can scroll out of view. |
| Short | A different layout, in five words or fewer |

The images also show a draft row and what changed, such as "prompt changed". The
issue's text rules both out, so History shows only revision, date, editor and
which revision created the agent.

**Answer:** A, as pictured. Only the open tab scrolls. [PR 354 comment 8085370562](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562), posted by @marvinbuss's Copilot project under his standing instruction.

Depends on: none. Covers: [FR-001, FR-004 and FR-007](spec.md#functional-requirements).
Scope, premises and consequences: the v2 inspector only, based on the issue's two images; it sets the structure of every tab.

## Q2: Diagram

**Question:** Does this feature need its own diagram in the documentation?

Why it matters: a required diagram has to be drawn, listed in the diagram index and kept up to date.

**Recommended:** Option A: the inspector rearranges one panel and adds one read, so the two guides can explain it in words.

| Option | Description |
| --- | --- |
| A | Not required. Update the text of the management and configuration guides. |
| B | Required. Add a diagram of how History finds the revisions that changed an agent. |

**Answer:** A. Update the text of the two guides. [PR 354 comment 8085370562](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562), posted by @marvinbuss's Copilot project under his standing instruction.

Depends on: none. Covers: [Functional requirements](spec.md#functional-requirements).
Scope, premises and consequences: documentation of this feature only; it doesn't change what editors see.

## Q3: Changed label with personal drafts

**Question:** When personal drafts are on and an editor has saved a draft without publishing it, should the agent or community still be labelled as changed? (FR-003)

Why it matters: the issue compares with the revision the editor started from, but personal drafts (#129) are now in the code, so "saved" no longer means "published".

**Recommended:** Option A: it follows the issue's comparison and reminds editors that callers don't get the change yet.

| Option | Description |
| --- | --- |
| A | Yes. The label reads "Changed in draft", as pictured, and stays until the change is published or undone. |
| B | No. The label reads "Unsaved changes" and disappears once the draft is saved. |
| Short | A different rule, in five words or fewer |

**Answer:** A. "Changed in draft" stays until the change is published or undone. [PR 354 comment 8085370562](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562), posted by @marvinbuss's Copilot project under his standing instruction.

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: the label in the header, for agents and communities. Without personal drafts, saving publishes, so only the wording differs.

## Blocked

None.

## Settled

None.
