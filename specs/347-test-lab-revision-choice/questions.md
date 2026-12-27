---
feature: 347-test-lab-revision-choice
gate: analyze
round: 2
status: answered
presentation_id: P347-2
---

# Open questions: analyze round 2

One decision is open. Answer it from any device:

- **On the pull request**, with one comment: `@copilot P347-2 Q10: A`
- **In a live agent session**, in chat.

`Q10: yes` accepts the recommendation. A short answer of up to ten words also works.
Approval to implement and the later date for the reviews are asked separately, after
this answer.

## Ready

## Q10: Tools in a test

**Question:** Which tools may a test on a draft or an earlier revision use? (F1, HIGH)

Why it matters: the documents contradict each other. The spec promises that an earlier
revision is tested exactly as published, except for blocked tools. The plan keeps
today's server rule, which also refuses a tool that the live revision doesn't allow for
that agent. This also limits drafts: a tool that is new in a draft doesn't run in its test.

**Recommended:** Option A: A test then never reaches a real service that isn't allowed live. The price is that a new tool can't be tried before it is published, and a removed tool can't be tested again.

| Option | Description |
| --- | --- |
| A | Only tools that both the tested revision and the live revision allow. The server rule stays. FR-006, SC-001, the page and the guide say so. |
| B | An earlier revision may also use tools that live no longer allows. A draft follows A. The server's tool rule changes for these tests. |
| C | The tested revision alone decides, also for a draft. An unpublished draft could then call real services. |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: F1, [FR-006 and SC-001](spec.md#functional-requirements),
[plan, Tools](plan.md#tools).
Scope: Tool calls in tests on a draft or an earlier revision.
Premises: The existing server rule runs a tool only if both the session's own revision and the live revision allow it for that agent, and it isn't blocked. FR-006 promises that an earlier revision is tested exactly as published, except for blocked tools. The issue decides only that blocked tools stay blocked.
Consequences: Decides whether FR-006 and SC-001 or the server's tool rule changes. After the answer, the spec, plan and tasks are
updated and checked again.

## Blocked

None.

## Settled

- **Clarify Q1 to Q4** (P347-1): the [answers](spec.md#clarifications) and their source
  are in the spec.
- **Q5 to Q9** were settled by the agent for findings F2 to F6 of pass 1. The
  [ledger](gates.md) has each choice with its reason, and the approval question will list
  them again.

## Presentation and scan

Agents use these records to match the answer.

```json
{
  "gate": "analyze",
  "revision": "commit:180cc84beef741cb8b8b07a62332aeaeea980254",
  "presentation_id": "P347-2",
  "ready_ids": [
    "Q10"
  ],
  "prior_ids": [
    "P347-1"
  ]
}
```

```json
{
  "scan": {
    "revision": "commit:180cc84beef741cb8b8b07a62332aeaeea980254",
    "pass": 2,
    "finding_ids": [
      "F1"
    ]
  }
}
```
