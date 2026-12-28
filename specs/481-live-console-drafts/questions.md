---
feature: 481-live-console-drafts
gate: analyze
round: 5
status: answered
presentation_id: P481-5
---

# Open questions: analyze round 5

Presentation ID: **P481-5**

The fifth pass found two points that I may not settle myself. Everything else is checked. Answer in one pull
request comment. To accept both recommendations: `@copilot P481-5 Q20: A, Q21: A`

After your answer I change the documents, check them once more and ask for the approval. This answer doesn't
approve the implementation. The answered first round is in
[`abc6c0e`](https://github.com/PerfectThymeTech/allegro/blob/abc6c0e4eba8fb01da7aae05e1fcaa5376d1a93c/specs/481-live-console-drafts/questions.md).

## Analysis scan

```json
{"revision": "commit:93a5488e17bc5f9676a07589d1a7f46870cd59f5", "pass": 5, "finding_ids": ["P1", "I6"]}
```

## Ready

> Answered in P481-5: Q20: A, Q21: A, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8146189863

## Q20: Name of the publisher

**Question:** Should a version published from a draft keep the publisher's sign-in name for good? (P1, HIGH) My plan adds this, but no requirement asks for it, and it contradicts the reason I gave you for Q1, that the name is deleted with the draft.

Why it matters: the name is personal data, and a version has no end date. [The security document](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/docs/security.md) says that the name is stored with the draft and deleted with it, and [an existing test](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/code/management/tests/integration/test_draft_review.py#L77-L96) checks that. A direct publish does store the name for good today.

**Recommended:** Option A: No requirement asks for the name, it keeps the documented rule and the reason given for Q1, and it is the smaller change. The version still holds the publisher's ID, so who it was can be found out.

| Option | Description |
| --- | --- |
| A | No: take my addition out of the plan. The name goes with the draft, and Releases shows "Author not recorded" for these versions, as in the test host |
| B | Yes: keep the name with the version for good, as a direct publish does. The guide, the security document and the test change, and #298 reviews it |
| Short | Your own resolution (10 words or fewer) |

Depends on: nothing. Covers: P1 (HIGH) in [the plan](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/specs/481-live-console-drafts/plan.md), *Name in the history*, and T002 in [the tasks](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/specs/481-live-console-drafts/tasks.md); FR-009 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/specs/481-live-console-drafts/spec.md#functional-requirements).

Scope: The history of versions published from a draft, in the real console and the test host. Premises: docs/security.md: the name is stored with the draft and deleted with it; Q1 was asked with the reason that the name is deleted with the draft; A direct publish stores the name with the version for good. Consequences: Decides whether personal data stays in the live configuration without an end.

## Q21: Existing tests with expired items

**Question:** Should one general rule replace the list of existing tests that may expect something else on the real container? (I6, MEDIUM, reappeared after remediation) I named such tests in two rounds, and each time a further one was found.

Why it matters: these tests are the main proof that drafts behave the same on both. [The new one](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/code/management/tests/integration/test_test_copies.py#L268-L274) expects that an expired test copy is still stored, but the real container deletes it by itself. Without a rule, the first task stops at this test.

**Recommended:** Option A: It covers the kind of test instead of a list that was incomplete twice, and the behavior for editors is still checked on both.

| Option | Description |
| --- | --- |
| A | One rule in T001: an expired item must be unusable on both partitions, but only the memory partition's tests may expect it to be still stored or already deleted. The known tests stay named as examples |
| B | Only name the fourth test as well, as before |
| C | Accept as a known risk |
| Short | Your own resolution (10 words or fewer) |

Depends on: nothing. Covers: I6 (MEDIUM) in T001 of [the tasks](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/specs/481-live-console-drafts/tasks.md); SC-006 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/93a5488e17bc5f9676a07589d1a7f46870cd59f5/specs/481-live-console-drafts/spec.md#success-criteria-mandatory).

Scope: Wording of T001 and the test plan. Premises: The real container deletes an expired item by itself; Q18 and Q19 named single tests, and a further one was found after each. Consequences: Decides when an existing test may expect something else on the new partition.

## Blocked

None.

## Settled

- Q1 to Q4: A, answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8144975096).
- Q5 to Q19: agent decisions for LOW and MEDIUM findings, listed with their reasons in [the ledger](gates.md). The approval question will name them all.

<!-- Frozen record of this presentation; don't edit. -->

```json
{
  "presentation": {
    "gate": "analyze",
    "revision": "commit:93a5488e17bc5f9676a07589d1a7f46870cd59f5",
    "presentation_id": "P481-5",
    "ready_ids": [
      "Q20",
      "Q21"
    ],
    "prior_ids": [
      "P481-1"
    ]
  },
  "status": {
    "Q20": "ready",
    "Q21": "ready"
  },
  "options": {
    "Q20": {
      "A": "No: take my addition out of the plan. The name goes with the draft, and Releases shows \"Author not recorded\" for these versions, as in the test host",
      "B": "Yes: keep the name with the version for good, as a direct publish does. The guide, the security document and the test change, and #298 reviews it"
    },
    "Q21": {
      "A": "One rule in T001: an expired item must be unusable on both partitions, but only the memory partition's tests may expect it to be still stored or already deleted. The known tests stay named as examples",
      "B": "Only name the fourth test as well, as before",
      "C": "Accept as a known risk"
    }
  }
}
```
