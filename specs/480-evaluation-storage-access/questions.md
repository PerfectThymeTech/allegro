---
feature: 480-evaluation-storage-access
gate: clarify
round: 1
status: answered
presentation_id: P480-C1
---

# Two questions before planning

Answer both in one pull request comment, for example:
`@copilot P480-C1 Q1: yes, Q2: yes`. `yes` accepts the recommendation, and a letter picks an option.

No page changes, so there is no question about looks. I update the existing storage diagram in the
architecture document: the console's access becomes a dashed part, "only when switched on".

## Q1: Security and privacy reviews

**Question:** May the independent security and privacy reviews of this design wait until before the value is first set in `int`? (FR-005, FR-008, FR-013)

Why it matters: the change prepares new access to stored data and automatic deletion, so the constitution
asks for both reviews before the design is approved. You may defer them while the feature is off everywhere.

**Recommended:** Option A: Nothing changes in any environment until someone sets the value, and #273 already collects the other reviews that are due before that.

| Option | Description |
| --- | --- |
| A | Defer both to #273. You name the reviewers. Until both are recorded there, nobody sets the value, also not in `int`. |
| B | Do both first. Planning goes on, but I can't start the code until they are recorded. |

**Answer:** A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8144974552): both are deferred to #273 and stay due before the value is first set.
Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss, and not a
personal decision of his.

Depends on: none. Covers: [requirements](spec.md#functional-requirements).
Scope, premises and consequences: covers the switch, its access and its expiry, and holds only while no
environment sets the value. Once it is set, expired runs can't be restored. I ask for the approval of
the plan separately.

## Q2: Audit records after 30 days

**Question:** May an expired audit record be written again when the same dataset, judge or caller is next changed? (FR-008)

Why it matters: before each change, the console makes sure that the record of the previous change exists.
If that one has expired, it comes back with its old date and the editor's ID, and stays for another 30 days.

**Recommended:** Option A: The record has no content, and the dataset, judge or caller keeps the same person's name and ID anyway.

| Option | Description |
| --- | --- |
| A | Keep this behavior and document it. |
| B | Change the console so that it doesn't write records older than 30 days again. This adds a small change with tests to the app. |

**Answer:** A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8144974552): keep the behavior and document it. Decided in the same way as Q1.

Depends on: none. Covers: [requirements](spec.md#functional-requirements), [edge cases](spec.md#edge-cases).
Scope, premises and consequences: only the records of datasets, judges and simulated callers. With A, a
record can exist later than 30 days after the change that it describes.

## Presentation

```json
{"gate": "clarify", "revision": "commit:1ba5e8478de9b9f5439a8ca688d05a8f8e3166bd", "presentation_id": "P480-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
