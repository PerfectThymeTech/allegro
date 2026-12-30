---
feature: 602-time-to-answer
gate: analyze
round: 3
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request comment:
`@copilot Q19: A`. The answered first round is in
[`b34518d`](https://github.com/PerfectThymeTech/allegro/blob/b34518d471fba66cee2cca981b15bdbc3ebe9f2b/specs/602-time-to-answer/questions.md).

## Q19: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `d9b046c` for implementation, and defer the independent application and security review of the finished code to #273, with you as owner, due before images with this feature go to `int`? Approving also confirms these agent decisions: Look: one block below the present numbers, with the sentence about the limits first and a row for each group (calm, and fits 320 px); Q8: one number for all turns without a time (a failed answer sends no event, so a split would be a guess); Q9: the line of the Turn-taking judge says "Longest wait for a sound" (that is what it measures); Q10: kept limits alone never make a run pass (a release still needs a judge that blocks); Q11: tests check that the limits exist only where Quality does (no test was named); Q12: tests also cover a call of a single simulated caller and the sentences of a failed run (both change); Q13: a time is at most 3,600,000 ms (as in the event); Q14: a run with a damaged conversation shows no values (as in the plan); Q15: the plan lists every file that the tasks change (wording only); Q16: a change of the limits has an audit record and no own log event (as for judges); Q17: a test also covers the sentence of a failed run on the Simulated callers page (same words as Quality); Q18: the plan doesn't list the state of the single run as changed (it only gets a test).

Why it matters:

- **Implementation starts once you approve.** Merging deploys nothing.
- **The runtime gets only one new field,** the time to the first sound. The time to the answer comes from the
  measurement that exists.
- **Deploy the console before the runtime.** An older console drops the times of tests in Test Lab, and it can't
  read runs made with the new one, so there is no way back to it for those runs.
- **The block is off until an editor switches it on.** Until then no result of a run changes.

The work is 13 tasks in three steps, each useful alone:
[both times, then the limits, then the comparison](https://github.com/PerfectThymeTech/allegro/blob/d9b046ca482c2c27f6b505d98fff95c32df2e8aa/specs/602-time-to-answer/tasks.md).

**Recommended:** Option A: the design uses the times that exist, and the review still comes before anything reaches `int`.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer the review to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Don't defer: do the review in this pull request, before it is merged |

**Answer:** A, in [the reply of 2026-12-30](https://github.com/PerfectThymeTech/allegro/pull/612#issuecomment-8216788833), for the plan and the tasks at `973f8c63`, including the agent decisions. An independent review agent without part in the design or the code reads the finished code before the image tags in `int.tfvars.json` change, and its result goes to #273. The reviews by people stay due before anybody else gets access and before any other environment (#297).
