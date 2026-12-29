---
feature: 356-generated-speech-variants
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request comment:
`@copilot Q14: A`. The answered first round is in
[`7df2cc7`](https://github.com/PerfectThymeTech/allegro/blob/7df2cc7d624859e7cc032daee7ab5844a40d2493/specs/356-generated-speech-variants/questions.md).

## Q14: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `7856254` for implementation, and defer the independent security and privacy review to #273, with you as owner, due before the speech model is switched on in an environment (for `int` with one person and made-up data, an independent review agent does it, #514 option A)? Approving also confirms these agent decisions: Look: the page and dialog follow the mockup in the issue; Q6: the speeds are slow, normal and fast (the model takes a description, not a rate); Q7: a case whose speech would be longer than 10 minutes keeps Start off, with the reason (its clip couldn't be saved); Q8: variants from earlier jobs count as made (so none is made twice); Q9: a variant is recognized by its mark, its content and the differences in its name, another accent is another variant, and names show at most 40 characters of it (names can repeat and hold 128 characters); Q10: a case is tried once more, an unreachable model is asked for 10 minutes, a job fails after 18 hours, and test runs go before the next case (each wait needs an end); Q11: the first task also covers the route list of the runtime (its test would fail otherwise); Q12: the last task compares the environment files, and the plan lists the threats (proof that merging switches nothing on); Q13: accents with the same first 40 characters count as the same (the name holds no more).

Why it matters:

- **Implementation starts once you approve.** Merging it switches nothing on, because no environment has the speech
  model.
- **Going back to an older console image gets harder once variants are saved.** It can't open dataset versions with a
  variant. Other datasets and versions work as before.
- **Some facts about the model are still assumptions,** because no environment has it: how long it takes, whether it
  keeps to speed and accent, and how it writes numbers. [The research](https://github.com/PerfectThymeTech/allegro/blob/7856254aaa17f584cbf0d96892b509f02aefbf48/specs/356-generated-speech-variants/research.md#not-confirmed)
  lists them for the first check.

The work is four tasks: [the runtime, the job, the variants, then the page](https://github.com/PerfectThymeTech/allegro/blob/7856254aaa17f584cbf0d96892b509f02aefbf48/specs/356-generated-speech-variants/tasks.md).

**Recommended:** Option A: the design reuses the queue, clips and sounds that exist, and reverting the pull request undoes it while the speech model is off.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer the review to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do the independent review first, then start implementation |

**Answer:** A, in [the reply of 2026-12-29](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171931872), including Q6 to Q13 and the visual decision. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss; not a personal decision of his. It doesn't cover merging. The reply also asks for a code for the kind of difference between the words, for calls of a run before a speech case, and for the simpler rule on earlier variants if finding them needs more than about 80 lines.
