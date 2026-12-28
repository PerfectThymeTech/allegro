---
feature: 478-five-calls-settle
gate: clarify
round: 1
status: answered
presentation_id: P478C1
---

# Two decisions for @marvinbuss

The notes on the issue say that everything is decided. The reproduction showed
two things they didn't know. Both are answered, see *Settled*.

**What was found**

- **The defect is real.** If five calls write in step in every round, one of
  them gives up after four tries. If only their first read is in step, as the
  notes describe, all five succeed.
- **It didn't cause the failed run.** In that test the calls can't get between
  each other's read and write, and no conflict was measured. The test releases
  the five model answers and waits a fixed 0.2 seconds before it ends the calls.
  When the fifth answer was settled after 0.25 seconds, the test failed with the
  same result as in the merge queue: four calls `stopped`, the fifth
  `cleanup_pending`. A busy runner probably caused the delay, but the log
  doesn't prove it.

## Ready

## Q1: The failed load test

**Question:** Should the failed load test be handled in its own issue? (SC-001)

Why it matters: this repair isn't expected to stop that test from failing, so it can block the merge queue again.

**Recommended:** Option A: The two have different causes, and the notes ask to leave the load test as it is.

| Option | Description |
| --- | --- |
| A | Own issue, which you or a maintainer opens. This one repairs only the retry limit. |
| B | Also correct the load test here: it waits until all five requests are settled instead of 0.2 seconds. |
| C | Handle the load test first and pause this repair. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [issue #478](https://github.com/PerfectThymeTech/allegro/issues/478), [spec](spec.md).
Scope, premises and consequences: the retry limit is a defect on its own, but five calls are rarely that much in step.

## Q2: Number of tries

**Question:** Should the number of tries be 10 instead of 8, so that five calls can also end in step? (FR-001)

Why it matters: a call that ends writes twice to free its slot. With 8 tries, one of five calls that end in step still fails.

**Recommended:** Option A: Only 10 tries meet the expected outcome for every change that was tested. The time limit of each operation stays.

| Option | Description |
| --- | --- |
| A | 10 tries: two writes for each of five calls. |
| B | 8 tries, as in the notes. Five calls that end in step can still leave one slot taken for a while. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: measured in a scratch copy for settling,
fencing, the heartbeat and the release. The reservation of a slot wasn't
measured. With either number, the existing test that expects exactly four tries
has to change too.

## Blocked

None.

## Settled

Answered in one [comment](https://github.com/PerfectThymeTech/allegro/pull/479#issuecomment-8144975670)
on 2026-12-28. Copilot decided both under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them from his account. They aren't personal decisions of his.

- Q1: B. The load test is corrected here: it waits until all five requests are
  settled, and still fails if one never is. Covers: FR-004, SC-002.
- Q2: A. 10 tries for all five loops, through one constant with the reason next
  to it. Covers: FR-001, SC-001.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:16ddd57d5f4ee0f3b18eb5e069aa87ae68625ac4", "presentation_id": "P478C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
