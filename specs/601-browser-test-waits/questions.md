---
feature: 601-browser-test-waits
gate: analyze
round: 2
status: answered
---

# Approval: analyze round 2

The second analysis pass found nothing. The design to approve is
[`b42cc7a`](https://github.com/PerfectThymeTech/allegro/tree/b42cc7ac52940a7309ff8c297b1f1102ff43acc7/specs/601-browser-test-waits).
It has eight tasks: the failing check, six steps that replace the 21 waits, and the proof
under load.

### Analysis scan

```json
{"revision": "commit:b42cc7ac52940a7309ff8c297b1f1102ff43acc7", "pass": 2, "finding_ids": []}
```

## Q7: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Visual: no visual change and no diagram (only tests change); Q4: the task that changes the testing guide also runs the documentation check (CI runs it too); Q5: the load runs until the three rounds have ended (every round needs it); Q6: new waits have the limit of the browser assertions, 5 seconds and 15 seconds in CI (the other tests use it already).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A: each of the 21 places has a planned replacement, and each test that proves that nothing happens is seen failing once.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

To approve, comment `@copilot approve` on the pull request.

Worth knowing before you decide:

- **Not tried yet**: the later events in the [plan](plan.md#design) come from reading the code.
  If one of them doesn't prove its case, the test takes another one that meets FR-002. A fixed
  time with its sentence stays only if there is none.
- **CI is red in between**: the new check fails first, as the process asks, and passes with
  T007. Until then `Project checks` can't pass.
- **The proof takes long**: three rounds need about 50 minutes, estimated from a run of 24 of
  the 59 affected cases under load. It can take more than one session.

## Settled

- Q1: the changed tests, three times in a row with all CPUs busy, in parts if a session is too
  short ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849)).
- Q2: A, a short pause may stay in one shared helper, with one sentence that says why
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849)).
- Q3: A, one small test in CI rejects a fixed time without a reason
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849)).
- Q7: approved at `c09f2405`, with the agent decisions
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216994625)).

The first round is in [its last version](https://github.com/PerfectThymeTech/allegro/blob/1752030483382ef387a3ae5f403de8f67699e938/specs/601-browser-test-waits/questions.md),
and the agent decisions are in the [ledger](gates.md#history).
