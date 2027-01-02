---
feature: 749-parallel-simulated-calls
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q11: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `1e74c076` for implementation, and do you, as the owner of the runtime and its security, accept the design review that principle X of the constitution asks for (a second technical identity may open a simulated call)? Approving also confirms these agent decisions. Q5: T002 also corrects two documents that say how many sounds wait, because they would be wrong after the change. Q6: the plan says that the sounds for the judge can need about 170 MB instead of about 90 MB, because I had left out the running calls. Q7: the research names the one existing test that has to change, because it expects three waiting sounds and not six. Q8: every task names the requirement for the documentation, because each one changes its own. Q9: T002 also tests two calls that end at the same moment, and judges that find no place, because the spec names both. Q10: the plan says that `int` has no capacity target, so the measure is your comparison of the two runs.

**Recommended:** A, approve. A trial outside the repository needed 244 new lines of product code in 15 files, so 56 are left up to your limit of 300. The plan names the lines for each file. If the code would pass 300, I stop and ask you. These could then be left out, in this order: the longest time in the dialog that fits the choice (about 10 lines), the times of the other run when the numbers differ (about 20), and the limit of the container (about 12). Each of them would change the spec. The log line reads the limit from the container itself; this worked in a container here, but I couldn't test it in Azure. If it can't be read there, the line says so, as you asked. Don't start a run with 2 until both apps are updated, because an older runtime refuses the second call. After a rollback, the older management app can't read runs on Quality whose calls started after the update. In the trial, 617 tests of the changed parts passed and the one of Q7 failed as expected. The full suites and the browser tests didn't run.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `1e74c076`, or only the
[trial and decisions](research.md).

Why it matters: implementation starts once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve, and accept the design review: comment `@copilot Q11: A` on the pull request. |
| B | Request changes: comment `@copilot Q11: B` and describe them, or name an agent decision to overturn. |

The answers to the questions of clarify round 1 are in the [spec](spec.md#clarifications).

**Answered:** @marvinbuss chose A (approve, and accept the design review) in [this comment](https://github.com/PerfectThymeTech/allegro/pull/754#issuecomment-8306300080).
An agent that didn't write the code checks the second identity once more on the built code. Work stops for a question only above 320 new lines of product code.
