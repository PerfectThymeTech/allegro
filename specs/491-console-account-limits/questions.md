---
feature: 491-console-account-limits
gate: clarify
round: 1
status: answered
presentation_id: P491-C1
---

# Open questions: clarify round 1

There is one question. Answer it in one pull request comment that starts with
`@copilot`, for example `@copilot P491-C1 Q1: A`. `Q1: yes` accepts the recommendation.

**Presentation ID: P491-C1**

## Ready

## Q1: Finished sign-ins of one account

**Question:** Should one account also have a limit for finished sign-ins, so that it can't use up the 1,000 places that all accounts share? (FR-010)

Why it matters: the issue wants people to sign in "no matter what others do". Its decisions cover
sign-ins that were never finished, and open pages. But a sign-in that was finished also takes one of
1,000 places, for 15 minutes or longer while it is used. When all are taken, nobody can sign in.
One account can take them all by signing in again and again, for example with a script.

**Recommended:** Option A: It closes the last way in which one account can lock out the others, in a place this issue changes anyway. 20 browsers at once is far more than one person needs, and nobody has to wait.

| Option | Description |
| --- | --- |
| A | Yes, at most 20. Another sign-in ends the oldest one of the same account. |
| B | Yes, at most 20. Another sign-in of this account is refused until one ends. |
| C | No limit here. The gap is written down and gets its own issue. |
| Short | Another number for A, for example: A with 50 |

With A or B, the total of 1,000 stays, and tabs in the same browser count as one sign-in.

Depends on: none. Covers: [FR-010](https://github.com/PerfectThymeTech/allegro/blob/aa2b5ac8e3ab01be513a53b41cbc2a9610b8a212/specs/491-console-account-limits/spec.md#functional-requirements).
Scope, premises and consequences: Finished sign-ins of the console, for each running copy. A: the oldest browser of an account with more than 20 has to sign in again. B: that account waits. C: one account can still stop others from signing in.

## Blocked

None.

## Settled

- Q1: A, at most 20, and another sign-in ends the oldest one of the same account.
  [Answer](https://github.com/PerfectThymeTech/allegro/pull/493#issuecomment-8156438796) from the
  account of @marvinbuss, for the version of the spec shown above. Decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
  not a personal decision of the maintainer. Covers FR-010.

## Record

<details>
<summary>For the agent: what was presented</summary>

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:aa2b5ac8e3ab01be513a53b41cbc2a9610b8a212",
    "presentation_id": "P491-C1",
    "ready_ids": [
      "Q1"
    ],
    "prior_ids": []
  },
  "choices": [
    {
      "feature": "491-console-account-limits",
      "id": "Q1",
      "question": "Should one account also have a limit for finished sign-ins, so that it can't use up the 1,000 places that all accounts share?",
      "decision": "limit for finished sign-ins of one account",
      "scope": "Finished sign-ins of the console, for each running copy",
      "premises": [
        "All accounts share 1,000 places for finished sign-ins, and a sign-in is refused when they are full",
        "A finished sign-in lasts 15 minutes and is renewed while a page is used",
        "The issue decides limits for unfinished sign-ins and pages, but none for finished sign-ins"
      ],
      "consequences": "A: the oldest browser of an account with more than 20 has to sign in again. B: that account waits. C: one account can still stop others from signing in.",
      "prerequisites": [],
      "options": {
        "A": "Yes, at most 20. Another sign-in ends the oldest one of the same account.",
        "B": "Yes, at most 20. Another sign-in of this account is refused until one ends.",
        "C": "No limit here. The gap is written down and gets its own issue.",
        "Short": "Another number for A, for example: A with 50"
      },
      "recommendation": "A",
      "rationale": "It closes the last way in which one account can lock out the others, in a place this issue changes anyway. 20 browsers at once is far more than one person needs, and nobody has to wait.",
      "requirements": [
        "https://github.com/PerfectThymeTech/allegro/blob/aa2b5ac8e3ab01be513a53b41cbc2a9610b8a212/specs/491-console-account-limits/spec.md#functional-requirements"
      ],
      "findings": [],
      "evidence": [],
      "presented": {
        "gate": "clarify",
        "revision": "commit:aa2b5ac8e3ab01be513a53b41cbc2a9610b8a212",
        "presentation_id": "P491-C1",
        "status": "ready"
      }
    }
  ]
}
```

</details>
