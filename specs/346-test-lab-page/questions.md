---
feature: 346-test-lab-page
gate: analyze
round: 3
status: answered
presentation_id: P346-2
---

# Open questions: analyze round 3

Presentation **P346-2**. Answer on the pull request, for example:
`@copilot P346-2 Q4: A`. `Q4: yes` accepts the recommendation.

Implementation approval is not asked here. It follows once Q4 is settled,
together with a separate question on whether the two independent reviews of the
product page may be deferred to #299.

### Analysis scan

```json
{"revision": "0c80ee6a", "pass": 3, "finding_ids": ["F1"]}
```

## Ready

## Q4: Who may ask if recording is available

**Question:** Should the server keep answering any tester who asks whether
recording is available, even a tester who may not open Test Lab? (F1, HIGH;
FR-002, FR-003)

Why it matters: Two approved rules disagree. #132 asks for the page's roles on
every data call, and #346 asks for the same roles as today. Today the server
checks only the tester role for this answer. #132's test passes only because
the test setup added the stricter check itself.

**Recommended:** Option A: #346 asks for today's rules, and the answer is one
yes or no. It gives no page, test session or content, and nobody gains access.

| Option | Description |
| --- | --- |
| A | Keep today's rule. The spec names this exception to #132, and the test checks what the product really does |
| B | Require the page's roles for this answer too. This changes a server rule that today's console shares, so the spec, plan and tasks grow |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers:
[FR-002 and FR-003](spec.md#functional-requirements),
[#132 FR-001](../132-test-lab-conversation/spec.md#functional-requirements), and
F1 (HIGH) in the [plan](https://github.com/PerfectThymeTech/allegro/blob/0c80ee6a/specs/346-test-lab-page/plan.md#open-point-is-recording-available).
Scope, premises and consequences: only this yes or no answer, in both consoles.
It matters only while the tester-only policy is off, for a tester without the
editor role. The page, permits and test sessions check the full roles with
either option. The management app's
[endpoint guide](../../docs/conversation-endpoints.md#test-recordings-v1)
already says that testers get this answer.

## Blocked

None.

## Settled

The agent settled these two under the shared policy. The approval question will
list them, and you can overturn either one.

- Q5: The visual check names the parts that later issues add as expected
  differences from the images. Covers: F2 (LOW), pass 1.
- Q6: `ci.py check` must pass after every task, because `ci.py test` runs no
  types, lint or tools tests. Covers: F3 (MEDIUM), pass 2.

Q1 to Q3 were answered in [P346-1](spec.md#clarifications).

## Record

```json
{"presentation": {"gate": "analyze", "revision": "0c80ee6a", "presentation_id": "P346-2", "ready_ids": ["Q4"], "prior_ids": ["P346-1"]}}
```
