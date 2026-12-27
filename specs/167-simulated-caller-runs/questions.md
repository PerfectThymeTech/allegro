---
feature: 167-simulated-caller-runs
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q11: A`. The answered first round is in
[`c382455`](https://github.com/PerfectThymeTech/allegro/blob/c382455/specs/167-simulated-caller-runs/questions.md).

## Q11: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `b0f2276` for implementation, and defer two independent reviews to #273: the security review of what one click can start and what the judges read, and the privacy review of the stored conversations? Approving also confirms these agent decisions: Q4: a conversation that broke is an error for each of its caller's judges (none could score it); Q5: **Latest run** keeps the run before while a new one goes on (the **Run** card shows the new one); Q6: "23 of 24 passed" counts all conversations that ended (cancelled ones are named beside it); Q7: **Try it** on the Judges page stays with dataset conversations (nobody asked for more); Q8: judges don't get a last caller message without an answer (the dialog shows it); Q9: a try and a run check for a cancel before every request (none goes out after it); Q10: a changed total is refused before the limit of 200 is checked (the page then names the right reason); Look: two cards as in the images, and the transcript opens in a dialog.

Why it matters:

- **Cost:** one click can start up to 200 conversations, each with calls to two models. Three run at
  once, the card shows the total and the time before the start, and every editor can cancel.
- **Tries wait:** a run uses the same three places as **Try**, so a try is refused more often meanwhile.
- **Runs of others:** as the issue decides, the page asks again only while it knows of a run that is
  going on. Someone who has the page open sees a run that another editor starts only after a reload.
- **Older app:** an app from before this change can't list runs with callers. No environment has the
  evaluation setting, so none is affected today.
- **Two findings rated HIGH were settled without asking you.** Both were missing references to the data
  model in the tasks (F5, G3), with nothing to choose. The independent agent also rated six others HIGH
  (F1 to F4, G1, G2). They count as MEDIUM here, because they corrected design documents and not the
  spec. All are fixed, and the [ledger](gates.md) lists them.
- **Until both reviews are recorded in #273,** nobody may switch the evaluation setting on or grant
  access to its containers in an environment.

**Recommended:** Option A: the design is checked against the code, and nothing runs in any environment before #273.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer both reviews to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do both reviews first, then start implementation |

**Answer:** A. The design at `b0f2276` is approved, with the agent decisions above. Both reviews are deferred to
#273 and stay due before the evaluation setting is switched on. Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8126409130); not a personal decision
of @marvinbuss.
