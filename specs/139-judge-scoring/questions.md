---
feature: 139-judge-scoring
gate: analyze
round: 2
status: answered
---

# Open question: implementation approval

The analysis found nothing left to fix. Answer in one pull request comment, for example
`@copilot Q16: A`, or in a live session. Only a person's own answer counts, because it
defers two independent reviews. The answered first round is in
[`8ae55b0`](https://github.com/PerfectThymeTech/allegro/blob/8ae55b0/specs/139-judge-scoring/questions.md).

## Q16: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `477474d` for implementation, and defer the independent security review of the new endpoint and its permit and the independent privacy review of the stored reasons and the new use of conversation text to #273? Approving also confirms these agent decisions: Visual: **Try it** is a third column right of the editor, below it on narrow screens, and one diagram shows the path to a stored result (as in the issue's images); Q6: Correct handover counts the expected agent as reached when it took part at any point (the issue asks for reaching it, not for ending there); Q7: it fails when the tested revision has no such agent (a missing specialist is what it should find); Q8: runs from before this feature aren't scored (no environment has any); Q9: the new switch of Tool use is stored only when it is off (older judges stay readable); Q10: the tasks are ordered so that every push can pass CI; Q11: Correct handover also gives Error when the runtime has shortened the conversation (its turns can't be counted any more); Q12: a whole try ends after 65 seconds at the latest (the spec promises it); Q13: each conversation is scored as soon as it has finished, not after the whole run (the runtime deletes it after 1 day); Q14: rules always answer Pass or Fail, and errors have the runtime's usual form (as the code does today); Q15: the coverage table names one task for restarts (a correction).

Why it matters: Q1 was asked with a wrong number. The documentation says that the runtime keeps text conversations for 30 days, but Terraform sets 1 day, also for `int`. The answer still works, but in **Try it** a judge that needs handovers or tool calls gives Error for a conversation older than a day. The largest allowed run (200 conversations, 50 judges) causes 10,000 model calls, at most 20,000 if every first answer is unusable; the starter set causes 600, at most 1,200. Calls that a restart or a broken connection interrupts come on top. Until both reviews are recorded in #273, nobody may switch the evaluation setting on or grant access to its containers. Implementation starts automatically once you approve.

**Recommended:** Option A: no environment has the setting, so nothing is scored or stored after the merge, and the new endpoint refuses every request because nobody signs a permit for it.

| Option | Description |
| --- | --- |
| A | Approve and defer both reviews to #273 |
| B | Request changes (describe them, or name a decision to overturn) |
| C | Both reviews first: implementation waits for independent reviewers |

**Answer:** A, on 2026-12-27 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/418#issuecomment-8110283782). Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of @marvinbuss, as principle XI allows. It isn't a personal decision of his. Q1 stays as answered with the right number of 1 day; the documentation is corrected and the retention isn't changed.
