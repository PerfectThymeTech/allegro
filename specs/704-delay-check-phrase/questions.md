---
feature: 704-delay-check-phrase
gate: analyze
round: 2
status: answered
---

# Approval: analyze round 2

The second analysis pass found nothing. The design to approve is `e780ad2`:
[spec](https://github.com/PerfectThymeTech/allegro/blob/e780ad2946658a06d90818bbec11d37edf992abf/specs/704-delay-check-phrase/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/e780ad2946658a06d90818bbec11d37edf992abf/specs/704-delay-check-phrase/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/e780ad2946658a06d90818bbec11d37edf992abf/specs/704-delay-check-phrase/tasks.md). It has 4 tasks, and there is no code yet.

Approved on 2027-01-01 (option A) in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8293279441).

### Analysis scan

```json
{"revision": "commit:e780ad2946658a06d90818bbec11d37edf992abf", "pass": 2, "finding_ids": []}
```

## Q8: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Visual: no mockup and no diagram (no page, text or control changes); Q4: if the service names no part, a known code with its own cause or a broken connection is another reason, and any other invalid request counts as the setting (giving up the setting costs less than failed calls; you confirmed this); Q5: a time that the service reports unasked is accepted without a log entry (you confirmed this); Q6: if the service takes the setting back after accepting it, the rules stay as you confirmed them, and two rare cases remain in which a call can fail (another rule would change your answer to Q3); Q7: the plan also lists the unit test file for the log entry (a task already changes it).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A: each of your five answers gets a test in which the call begins. A trial outside the repository behaved as planned in all 14 cases, with a stand-in for the voice service.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

To approve, comment `@copilot approve` on the pull request. Approval doesn't authorize a merge.

Worth knowing before you decide:

- **Two rare cases remain from Q6**, both only if Azure takes the setting back after accepting it.
  If the first attempt fails at random and the second is refused because of the setting, this one
  call fails. If Azure refuses it in a form that we don't recognize, calls fail until the
  replica is restarted. The runbook will say so.
- **Two kinds of failure stay as today**: an answer that is invalid for another reason than the
  setting's value, such as an unexpected extra field, and no answer within ten seconds.
- **If Azure refuses the setting in a form that we don't recognize from the start**, calls begin,
  but each needs a second attempt and starts about a second later. The log shows a second attempt
  for every call.
- **Nothing was tried on Azure.** The list of known error codes is an assumption. Only the
  deployment to `int` shows whether Azure accepts the setting and whether callers hear fewer
  announcements ([steps](https://github.com/PerfectThymeTech/allegro/blob/e780ad2946658a06d90818bbec11d37edf992abf/specs/704-delay-check-phrase/quickstart.md#after-the-deployment-to-int)).

## Settled

- Q1: a refusal counts as caused by the setting if the service names it, or calls the request invalid without naming another part ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112)).
- Q2: a call begins even if the service doesn't confirm the 0.8 seconds ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112)).
- Q3: until the service has accepted the setting once, every second attempt goes without it ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292725546)).

The questions as they were asked are in the
[last clarify round](https://github.com/PerfectThymeTech/allegro/blob/1ee0f4c49f4577b8296fe4985d9cd71b06f25c84/specs/704-delay-check-phrase/questions.md).
The agent decisions are in the [ledger](gates.md#history).
