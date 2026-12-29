---
feature: 520-speech-model-gate-switch
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request comment:
`@copilot Q8: A`. The answered first round is in
[`27244e2`](https://github.com/PerfectThymeTech/allegro/blob/27244e2aad0498f592cef55b1a9c5dcb3986ee93/specs/520-speech-model-gate-switch/questions.md).

## Q8: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `6acfb49` for implementation, and defer two independent reviews to #273, with you as owner who names other people as reviewers: the security review of the gate in the real console (due before the gate is selected), and the platform review of the new deployment, its cost and its allowed deletion (due before the model is selected)? Approving also confirms these agent decisions: Look: no new visuals and no diagram (no page changes); Q4: the gate is also refused with the older console (it has no drafts and wouldn't start); Q5: the contract also names the refusal of a gate value other than true or false (as for every other switch); Q6: the first task links the right document for the Terraform check (wording only); Q7: the runbook names the platform review before the model is switched on (the plan makes it due). It also confirms the fix of I1, the only finding rated HIGH: the plan now has one validation for each condition of the gate, so its sentence names exactly what is missing, as you asked in Q2.

Why it matters:

- **The reviews come before the change that selects the values in `int`.** The model waits only for the platform
  review, the gate only for its own. #273 already lists a security and a privacy review of the gate from #465.
- **Update the console before the model is switched on.** An older console refuses the new entry in the status and
  shows the runtime as unreachable.
- **With the gate on, the default prompts command can't publish,** because it publishes without a draft. It writes
  nothing, and the change is made in a draft instead.

The work is two tasks: [the speech model, then the gate](https://github.com/PerfectThymeTech/allegro/blob/6acfb499117757694cc97bece787f56be452401c/specs/520-speech-model-gate-switch/tasks.md).

**Recommended:** Option A: no environment gets a value here, and taking the lines out undoes each one.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer both reviews to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do both reviews first, then start implementation |

**Answer:** A, in [the reply of 2026-12-28](https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8168028438), including Q4 to Q7. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss; not a personal decision of his. It doesn't cover merging. For `int` with one person and made-up data, an independent review agent may do both reviews (#514, #524). A person still reviews before anybody else gets access.
