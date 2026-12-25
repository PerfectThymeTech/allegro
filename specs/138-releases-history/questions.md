---
feature: 138-releases-history
gate: clarify
round: 1
status: answered
presentation_id: P138-C1
---

# Open questions: clarify round 1

These decisions need a human. Presentation ID: **P138-C1**.

- **On the pull request**, add one comment, for example
  `@copilot P138-C1 Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

Name any or all IDs in one reply; omitted items stay open. `Q2: yes` accepts
the recommendation. Write `defer Qn: <reason>` to defer a low-impact question.

```json
{"presentation": {"gate": "clarify", "revision": "7186fc8", "presentation_id": "P138-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}}
```

## Ready

## Q1: Page structure

**Question:** Should the page show the revision list on the left and, on the right, one card that holds either the selected revision or the comparison? (FR-003, FR-004, FR-006)

Why it matters: This sets what an editor sees first and the reading order when the cards stack.

**Recommended:** Option A: It follows the issue's images, keeps one place for differences and lets #154 add its cards later.

| Option | Description |
| --- | --- |
| A | List left, one detail card right. Read: live revision, history, revision details, changes, lines. **Compare revisions** in the header turns the right card into the comparison. Cards stack in that order below 1180 px. |
| B | As A, but the comparison opens in a dialog above the page. |
| C | Three columns: list, changes and lines. |

Depends on: none. Covers: FR-003, FR-004, FR-006.
Scope, premises and consequences: layout and reading order only; draft and publish cards belong to #154 and #166.

## Q2: Diagram

**Question:** Does this feature need its own diagram in the documentation? (FR-008)

Why it matters: A required diagram has to be drawn, indexed and maintained.

**Recommended:** Option B: The page only reads and shows existing revisions, so there is no new flow that prose cannot explain.

| Option | Description |
| --- | --- |
| A | Yes, add and index a diagram. |
| B | No diagram. |

Depends on: none. Covers: plan and documentation evidence.
Scope, premises and consequences: documentation only.

## Q3: Titles

**Question:** Should a title name the agents that the revision changed, using the change record stored with it, and otherwise say "Configuration update"? (FR-002)

Why it matters: Exact titles for every row would need a comparison per row, but the issue allows comparisons only for the selected pair.

**Recommended:** Option A: It is quick, reads no prompts and keeps to the issue's limit. The detail always shows the exact changes.

| Option | Description |
| --- | --- |
| A | Name the changed agents, such as "Billing Desk" or "Billing Desk and 2 more". Revisions without agent changes, or from before the record existed, say "Configuration update". |
| B | Compare every listed revision with its predecessor to build exact titles. |
| C | Show only the number, date and author. |

Depends on: none. Covers: FR-002, FR-005.
Scope, premises and consequences: list titles only; #166 adds release notes later.

## Q4: Missing author names

**Question:** When an older revision has no recorded author name, should the page say "Author not recorded" instead of showing the stored account ID? (FR-002)

Why it matters: Older revisions store only an internal ID, which helps nobody and identifies a person.

**Recommended:** Option A: It is honest and exposes no internal identifier.

| Option | Description |
| --- | --- |
| A | Say "Author not recorded". |
| B | Show the stored account ID. |

Depends on: none. Covers: FR-002, FR-008.
Scope, premises and consequences: display only; stored records do not change.

## Settled

- Q1: A, Q2: B, Q3: A, Q4: A. [Answers](https://github.com/PerfectThymeTech/allegro/pull/321#issuecomment-8075359439) posted by marvinbuss's agent under his
  standing delegation, against P138-C1 at `7186fc8`.
