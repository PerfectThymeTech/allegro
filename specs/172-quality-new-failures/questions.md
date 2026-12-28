---
feature: 172-quality-new-failures
gate: analyze
round: 2
status: answered
---

# Implementation approval

**Q7: A**, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/475#issuecomment-8137753992). Copilot decided it under the maintainer's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). It isn't a personal decision of the maintainer, and it doesn't cover merging or switching anything on.

The analysis took two passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q7: A`. The answered first round is in
[`63be0b5`](https://github.com/PerfectThymeTech/allegro/blob/63be0b54fe2fcdb87a6ca2a2a7fb1a402f847a08/specs/172-quality-new-failures/questions.md).

## Q7: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `63be0b5` for implementation? Approving also confirms these agent decisions: Look: the choice is above the run button, each failed row gets one small label, and the live numbers follow the draft's (the issue's image is only the idea); Q2: the sentence on how to get the comparison shows only when a conversation failed (without a failure there is nothing to compare); Q3: while a run goes on there is no choice (as in **Run this case**); Q4: failures get their label also while the draft is still being scored, and the live numbers wait until the draft has its own (the list shows these failures today); Q5: the page keeps none of the judges' reasons of the live run (the comparison never uses them); Q6: the live run is read beside the other parts of the page, for at most 5 seconds (a slow one can't fail the page).

Why it matters:

- **Implementation starts once you approve,** in four tasks: the comparison on the server, the choice, the
  labels with the dialog, then documentation and proof. The documents are the
  [spec](https://github.com/PerfectThymeTech/allegro/blob/63be0b54fe2fcdb87a6ca2a2a7fb1a402f847a08/specs/172-quality-new-failures/spec.md), the [plan](https://github.com/PerfectThymeTech/allegro/blob/63be0b54fe2fcdb87a6ca2a2a7fb1a402f847a08/specs/172-quality-new-failures/plan.md) and the [tasks](https://github.com/PerfectThymeTech/allegro/blob/63be0b54fe2fcdb87a6ca2a2a7fb1a402f847a08/specs/172-quality-new-failures/tasks.md).
- **Nothing changes for anyone on merge.** No environment has the evaluation setting.
- **An editor with a draft can then also run everything on the live version.** The server refuses that today. It
  follows from the answer to Q1. No role gets more, and drafts stay with their owner.
- **#471 isn't on `main` yet.** Before the first code change `main` is merged, or the branch of #471 if it is
  still missing there.

**Recommended:** Option A: the design is checked against the code on `main` and on the branch of #471, it stores nothing, and reverting it restores today's page.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes: describe them, or name an agent decision to overturn |
