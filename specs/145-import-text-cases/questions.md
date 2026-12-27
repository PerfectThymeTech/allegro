---
feature: 145-import-text-cases
gate: clarify
round: 1
status: answered
presentation_id: P145C1
---

# Open questions: clarify round 1

**Presentation ID: `P145C1`**

Two decisions about the import need a person. Answer both in one pull request comment,
for example `@copilot P145C1 Q1: A, Q2: A`, or in a live session. `Q1: yes` accepts the
recommendation. Your own answer can have up to five words. `defer Q2: <reason>` puts a
question off. A question you leave out stays open.

The issue settles the rest. My reading of smaller points is in the
[assumptions](spec.md#assumptions) and [edge cases](spec.md#edge-cases); object there if
one is wrong. I also chose the layout: a secondary **Import** button to the left of **New dataset**,
and a dialog in the order dataset, file and template, result, actions.

## Ready

## Q1: Not enough room

**Question:** What happens when the dataset has no room for all good cases of the file? (FR-006)

Why it matters: Example: a dataset has 180 cases and the file has 50 good ones. Only 20 fit.

**Recommended:** Option A: Refuse the import and say how many cases fit. No good case is left out unnoticed, and the editor decides which ones matter.

| Option | Description |
| --- | --- |
| A | Refuse the import and say how many cases still fit |
| B | Import the first cases that fit, in the order of the file, and list the others |
| Short | A different short answer (5 words at most) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
**Answer:** A, refuse the import and say how many cases still fit ([comment](https://github.com/PerfectThymeTech/allegro/pull/422#issuecomment-8110628738)). Decided by Copilot under the standing instruction in #176.

Scope, premises and consequences: Applies to both limits of a version, 200 cases and 1 MB. A file that alone has more than 200 cases or 1 MB is always refused, as the issue says.

## Q2: Same name in upper and lower case

**Question:** Do two case names that differ only in upper and lower case count as the same name? (FR-005)

Why it matters: If they count as the same, the second line is a problem and isn't imported.

**Recommended:** Option A: Yes, they are duplicates. Names that look alike are easy to mix up when comparing results.

| Option | Description |
| --- | --- |
| A | Yes: Refund and refund are duplicates |
| B | No: only exactly equal names are duplicates |
| Short | A different short answer (5 words at most) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
**Answer:** A, they are the same name ([comment](https://github.com/PerfectThymeTech/allegro/pull/422#issuecomment-8110628738)). Decided by Copilot under the standing instruction in #176.

Scope, premises and consequences: Applies within the file and against the dataset. Spaces around a name never count. Cases that are already stored don't change.

## Blocked

None.

## Settled

None.

## Record

The published list and its choices, kept unchanged while answers come in.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:07db5d05bf46d037e991858bfeece6139e34a6d4",
  "presentation_id": "P145C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "145-import-text-cases",
   "id": "Q1",
   "question": "What happens when the dataset has no room for all good cases of the file? (FR-006)",
   "decision": "import-exceeds-room",
   "scope": "Import into a dataset whose next version would exceed 200 cases or 1 MB",
   "premises": [
    "A dataset holds at most 200 cases and 1 MB per version",
    "The file itself is within its limits"
   ],
   "consequences": "Decides whether an import can leave out good cases because of missing room",
   "prerequisites": [],
   "options": {
    "A": "Refuse the import and say how many cases still fit",
    "B": "Import the first cases that fit, in the order of the file, and list the others",
    "Short": "A different short answer (5 words at most)"
   },
   "recommendation": "A",
   "rationale": "Refuse the import and say how many cases fit. No good case is left out unnoticed, and the editor decides which ones matter.",
   "requirements": [
    "specs/145-import-text-cases/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": []
  },
  {
   "feature": "145-import-text-cases",
   "id": "Q2",
   "question": "Do two case names that differ only in upper and lower case count as the same name? (FR-005)",
   "decision": "duplicate-name-comparison",
   "scope": "Duplicate check of case names within the file and against the dataset",
   "premises": [
    "Issue #145 makes a duplicate name a problem of its line",
    "Stored scenarios are already matched without regard to case (#144)"
   ],
   "consequences": "Decides which lines the import refuses as duplicates",
   "prerequisites": [],
   "options": {
    "A": "Yes: Refund and refund are duplicates",
    "B": "No: only exactly equal names are duplicates",
    "Short": "A different short answer (5 words at most)"
   },
   "recommendation": "A",
   "rationale": "Yes, they are duplicates. Names that look alike are easy to mix up when comparing results.",
   "requirements": [
    "specs/145-import-text-cases/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": []
  }
 ]
}
```
