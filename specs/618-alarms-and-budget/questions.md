---
feature: 618-alarms-and-budget
gate: analyze
round: 2
status: answered
---

# Approval: analyze round 2

The second analysis pass found nothing. The design to approve is
[`b38e513`](https://github.com/PerfectThymeTech/allegro/tree/b38e51353462ffbbb61f1bd0355fa6ca0889881b/specs/618-alarms-and-budget).
It has four tasks: a failing test for the alarm, its fix, the budget, and the removal of the
latency alarm with the exception for the deletions.

### Analysis scan

```json
{"revision": "commit:b38e51353462ffbbb61f1bd0355fa6ca0889881b", "pass": 2, "finding_ids": []}
```

## Q7: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Q4: the environment check in CI refuses a misspelled name in `monitoring` (otherwise a misspelled limit would plan no budget, and nobody would notice); Q5: the tasks also update the overview of the modules, the README of the contracts and the note that the storage of evaluation stays a check by hand (the documents then match the change); Q6: the plan names how a later month is protected instead of adding a setting for the start (the delivery would block a replacement, so a mistake is loud); Visual: the existing diagram of the alerts gets the budget, and no new diagram is added; Track: Standard (no right, trust or sensitive data changes, and a revert undoes everything).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A: both applications already write the event, and the tests apply the real query to their real log lines, so a silent alarm can't come back unnoticed.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, approved by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/628#issuecomment-8219431933)
for the design at `b38e513`, with the agent decisions Q4 to Q6, no new diagram and the Standard track.
The currency and the right to write budgets are checked before the budget is switched on.

Worth knowing before you decide:

- **The budget and Azure**: Azure has no budget for a single resource. So the budget belongs to the
  resource group and has a filter for the account with the models. Only Azure can show that the
  filter matches the booked cost. The runbook says how to compare them after a few days.
- **Currency and rights**: the 50 are in the currency in which Azure bills the subscription, and the
  identity of the deployment needs the right to write budgets. Please check both before you switch
  the budget on.
- **E-mails**: one failure can send up to three e-mails, because the rule looks at the last 15
  minutes every 5 minutes, as the other log alarms do.
- **#594**: it isn't merged yet. The exception for the deletions has its own constant and its own
  branch. Only one docstring and the number of exceptions in a runbook can conflict.

The other risks are in the [plan](plan.md#threats-and-cost), the sources in the
[research](research.md).

## Settled

All from [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/628#issuecomment-8218975194);
the questions are in [round 1](https://github.com/PerfectThymeTech/allegro/blob/b38e51353462ffbbb61f1bd0355fa6ca0889881b/specs/618-alarms-and-budget/questions.md).

- Q1: A, only repeated dependency failures raise the alarm.
- Q2: A, the first event within 15 minutes is enough.
- Q3: A, the delivery may delete exactly the latency alarm and a budget that is switched off.
- The budget counts only the account with the models. The amount has no default.
- The exception for the deletions stays separate from the one of #594.

The agent decisions are in the [ledger](gates.md#history).
