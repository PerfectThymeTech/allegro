---
feature: 156-try-text-caller
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes and found nothing left to fix. Answer in one pull request comment, for
example `@copilot Q17: A`. The answered first round is in
[`e9be603`](https://github.com/PerfectThymeTech/allegro/blob/e9be603a8d7eca91346b3b42fa78e4803e7c44c4/specs/156-try-text-caller/questions.md).

## Q17: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `7fb9ec5` for implementation, and defer two independent reviews to #273: the security review of the new path and its permit, and the privacy review of the stored conversations of callers? Approving also confirms the agent decisions listed below.

Why it matters:

- **After End conversation, the runtime finishes the turn it has begun.** The page stops within two
  seconds and neither shows nor stores that answer. But the runtime works on for up to 20 seconds,
  then saves, then cleans up for up to 10 more. In that time an agent can still use a published tool,
  and the runtime's own copy can get the answer. Every text conversation works like this today;
  changing it would also change the Test page.
- **Cost:** a try needs at most 51 model calls for the caller, plus those of the agents, within at most
  10 minutes.
- **Until both reviews are recorded in #273,** nobody may switch the evaluation setting on or grant
  access to its containers in an environment.

Agent decisions:

- **Look:** the panel is beside the editor, and below it on narrow screens. It follows the issue's image without the audio parts.
- **Q5:** a caller's message has 1 to 1,000 characters; only its last one may be empty.
- **Q6:** the caller's last message is shown, but not sent, and isn't a turn.
- **Q7:** after the last turn the caller is asked once more; goal reached or gave up wins over the limit.
- **Q8:** a conversation that never got its greeting isn't the last conversation.
- **Q9:** Allegro has ended the conversation when the Goodbye agent has answered.
- **Q10:** the panel asks for new messages every 2 seconds with the console's existing timer, because `main` has no page for dataset runs to copy.
- **Q11:** only callers with the channel text can be tried, not old ones with both channels.
- **Q12:** the runtime finishes a begun turn, as described above.
- **Q13 and Q16:** nothing is stored after an ending. A try whose task was lost sends nothing more, but can show as running until a minute after its limit; then it ends as Error.
- **Q14:** tries have their own IDs, `try-<number>`.
- **Q15:** a turn returns its texts with their agents, because one answer can come from two.

**Recommended:** Option A: the feature is off in every environment, stores nothing there and can be undone by reverting the pull request.

| Option | Description |
| --- | --- |
| A | Approve and defer both reviews to #273 |
| B | Request changes (describe them, or name a decision to overturn) |
| C | Both reviews first: implementation waits for independent reviewers |

**Answer:** A, [posted from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8121503780) on 2026-12-27. Copilot decided it under
his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), as principle XI of the constitution allows since version 8.1.0.
It isn't his personal decision. Both reviews stay due before the evaluation setting is switched on.
Merging this pull request and switching anything on aren't covered.
