---
feature: 148-overview-kpis
gate: analyze
round: 2
status: answered
presentation_id: P148-2
---

# Open questions: analyze round 2

**Answered:** Q8 option A in [this reply](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8089426582), decided by Copilot under the
standing instruction.

One decision needs a human before implementation can be approved. Answer it from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P148-2 Q8: A`.
- **In a live agent session**, answer in chat when the agent asks.

`Q8: yes` or `Q8: recommended` accepts the recommendation. A short answer may have up
to ten words. Write `accept Q8: <reason>` to accept the finding as a known risk.

The question refers to the design at revision `6e2db9f`. The answers to Q1-Q4 are in
the [specification](spec.md#clarifications); the agent decisions Q5-Q11 are in the
[ledger](gates.md#history).

### Analysis scan

```json
{"revision": "6e2db9f", "pass": 2, "finding_ids": ["F8"]}
```

## Presentation

```json
{"gate": "analyze", "revision": "6e2db9f", "presentation_id": "P148-2", "ready_ids": ["Q8"], "prior_ids": ["P148-1"]}
```

## Ready

## Q8: Text of the line

**Question:** What should a screen reader say about the small line in each card, now that the lowest and highest interval alone don't tell a rising line from a falling one (reappeared after remediation)? (F8, MEDIUM)

Why it matters: someone who can't see the line should still learn which way the trend went.

**Recommended:** Option A: It says which way the trend went and stays one short sentence.

| Option | Description |
| --- | --- |
| A | First, last, lowest and highest interval, for example "Per hour: first 2, last 9, lowest 0, highest 14". |
| B | The value of every interval, up to 24 numbers per card. |
| C | Accept as a known risk: keep only the lowest and highest interval. |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-006 and FR-011](spec.md#functional-requirements); [F8, MEDIUM](data-model.md#figures).
Scope: Text of the line in both cards. Premises: Agent decision Q8 chose the lowest and highest interval; A rising and a falling line can have the same lowest and highest interval. Consequences: Changes one sentence each in the plan, the research and the display data.

## Blocked

None. Approval to implement is a separate question after the next clean pass.

## Settled

None in this round.
