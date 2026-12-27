---
feature: 149-overview-audible-latency
gate: clarify
round: 1
status: answered
presentation_id: P149-C1
---

# Open questions: clarify round 1

Both questions are answered in [this reply](https://github.com/PerfectThymeTech/allegro/pull/429#issuecomment-8112682614): Q1 A, Q2 A. Decided by Copilot
under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personal decisions of @marvinbuss.
Below is the list as it was presented.

## Ready

## Q1: Accuracy near the target

**Question:** Stored waiting times can be up to 10% off. Is it enough to say so in the docs, or should the console say it too? (FR-002, FR-011)

Why it matters: a real p95 of 2.04 seconds would show as "1.9 s" and not be marked as above the target.

**Recommended:** Option A: Say it in the docs only. The card stays easy to read, and the difference near the target is small for judging how an answer feels.

| Option | Description |
| --- | --- |
| A | Docs only: compare and mark the value as reported |
| B | Also on the card: a short note such as "accurate to about 10%" |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002, FR-004, FR-011](spec.md#functional-requirements).
Scope: The card and the column in Console v2.
Premises: #350 stores waiting times in fixed steps; The target is 2.0 seconds; Changing how #350 stores values is out of scope.
Consequences: Between about 1.7 and 2.05 seconds every value shows as 1.9 s and isn't marked. The next value shown is 2.2 s, marked. Small changes can show as No change.

## Q2: Security review

**Question:** May the independent security review of this new access wait until just before Console v2 is first switched on (#297)? (FR-008)

Why it matters: editors and testers will see waiting times that no page shows today, and the constitution asks for an independent review of new access before the merge.

**Recommended:** Option A: Yes, wait for #297. Console v2 is off everywhere, and #297 can review all its pages at once, as for the cards of #148.

| Option | Description |
| --- | --- |
| A | Yes: do it in #297, before Console v2 is first switched on or used live |
| B | No: do it before this pull request is merged |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).
Scope: New access of editors and testers to waiting times.
Premises: Console v2 is off by default; Only durations and counts are shown; #297 tracks the review before activation.
Consequences: With A, this needs your approval as an exception to constitution principle X and takes effect with the implementation approval. With B, someone independent must review before the merge.

## Blocked

None.

## Settled

- Q1: A, docs only. [Answer](https://github.com/PerfectThymeTech/allegro/pull/429#issuecomment-8112682614), for the presented revision. Covers: [FR-002, FR-004, FR-011](spec.md#functional-requirements).
- Q2: A, wait for #297. [Answer](https://github.com/PerfectThymeTech/allegro/pull/429#issuecomment-8112682614), for the presented revision. Covers: [FR-008](spec.md#functional-requirements). It takes effect with the implementation approval.

## Presentation

```json
{"gate": "clarify", "revision": "commit:83dd7f9e52c94ae7222f359330eef62619c1468b", "presentation_id": "P149-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
