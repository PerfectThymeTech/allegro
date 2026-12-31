---
feature: 655-native-checks-skip
gate: analyze
round: 2
status: answered
presentation_id: P655-2
---

# Implementation approval

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238868674): Q8: A, approve.

## Q8: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `125319dc` for implementation, also as the owner of the pipeline and its security? Approving also confirms these agent decisions: the short run takes at most 7 minutes (Q3); if the job `Changed files` fails without an answer, everything runs (Q4); after a cancelled run, the next one is complete only if the cancelled commit changed files outside `specs/`, as today (Q5); T004 also adapts the test that forbids conditions on steps (Q6); a new test that reads `specs/` without naming a path is only run by the merge queue (Q7).

**Recommended:** A, approve. The merge queue still runs all native checks before each merge, and `Project checks` accepts a skipped `Native checks` only on `main` after the queue.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/125319dc1b8ed433116b8e00b39a6e75c3a1eaab/specs/655-native-checks-skip/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/125319dc1b8ed433116b8e00b39a6e75c3a1eaab/specs/655-native-checks-skip/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/125319dc1b8ed433116b8e00b39a6e75c3a1eaab/specs/655-native-checks-skip/tasks.md) at `125319dc`.

Why it matters: implementation starts as soon as you approve. The change decides when a required
check accepts a skipped job, and the constitution wants the owner of that area to review such a
design first.

What is built:

1. Conditions in `ci.yml`: `Native checks` is skipped on `main` after the queue, and is shorter in
   a pull request that changed only `specs/`.
2. The command `ci.py check-specs` for the short run.
3. A check of the results that accepts only this one skip, with tests for every case.
4. Corrected texts in `docs/testing.md`, `docs/setup.md` and `CHANGELOG.md`.

Good to know:

- **The skip on `main` can be seen for real only after the merge.** Before that, tests run the
  real conditions and the real check of the results for each event.
- **An independent review agent looked at the design.** It found no way for untested code to
  pass. Its three smaller findings are corrected, and its second look found nothing.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot P655-2 Q8: A` on the pull request. |
| B | Request changes: comment `@copilot P655-2 Q8: B` and describe them, or name the agent decision to overturn. |

Earlier round: Q1 and Q2 were answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238519714).
The published questions are in
[this version](https://github.com/PerfectThymeTech/allegro/blob/1861e96cacc7b4d3b8befe78cc7115934819ecf4/specs/655-native-checks-skip/questions.md).

## Presentation record

```json
{"gate": "analyze", "revision": "commit:125319dc1b8ed433116b8e00b39a6e75c3a1eaab", "presentation_id": "P655-2", "ready_ids": ["Q8"], "prior_ids": ["P655-1"]}
```
