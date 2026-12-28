---
feature: 368-run-single-case
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took two passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q6: A`. The answered first round is in
[`8611e53`](https://github.com/PerfectThymeTech/allegro/blob/8611e53ee3f271fc3a594f1eba3d07e47f79f5fe/specs/368-run-single-case/questions.md).

## Q6: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `78a6337` for implementation, and defer two independent reviews to #273: the security review of runs with a single case on a draft, and the privacy review of their stored conversations? Approving also confirms these agent decisions: Look: a small test-icon button in the row of each text case opens the existing dialog, with the target, the answer, the conversation and the judges from top to bottom (the issue has no image); Q3: single runs count for the limit of six open runs that all runs share, and get no other limit beside one per person (the engine has this one limit today); Q4: **Retry** runs on the chosen target, which the button names, and the dialog starts with the draft each time it opens (as the issue asks); Q5: four small corrections from the analysis, for example a check that no environment has the evaluation setting (no change of scope).

Why it matters:

- **Implementation starts once you approve,** in three tasks: the run on the server, the dialog, then
  documentation and proof.
- **Nothing changes for anyone on merge.** No environment has the evaluation setting, so there is no button
  and nothing is stored. The live app also has no drafts yet, so there it could only run the live version.
- **The Quality page keeps its result.** Its choice of the target, its check and its copy of a draft move
  into a part that both pages use, and its tests have to pass unchanged.
- **A passed single case isn't a passed gate.** It says nothing about the other cases, and only a run on the
  Quality page counts.
- **Until both reviews are recorded in #273,** nobody may switch the evaluation setting on in an environment.
- **#470 changes some of the same files** and isn't on `main` yet. The edits stay small, and `main` is merged
  again before the last push.

**Recommended:** Option A: the design is checked against the code on `main` and on the branch of #470, it is off everywhere, and reverting it leaves nothing stored.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer both reviews to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do both reviews first, then start implementation |
