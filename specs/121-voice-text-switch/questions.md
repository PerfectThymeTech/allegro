---
feature: 121-voice-text-switch
gate: analyze
round: 7
status: answered
---

# Implementation approval

## Q30: Implementation approval

**Question:** Do you approve the spec, plan and tasks at cb441ee7 for implementation? Approving also confirms the agent decisions. New since your last answer: words that were heard but aren't in the history yet count as something new (Q20); the service reads on while it saves, and only one switch runs at a time, so End and a lost connection work at once (Q21); if the service is already ending the call itself, that end wins and text doesn't start (Q22); the call ends with the steps of today in their order (Q23); End, leaving the page or hiding it cancels the switch for good (Q24); the check by hand in int comes after the merge and before the release, not before the merge (Q25); the data model no longer says that the words of a failed try are deleted at once (Q26); this check by hand isn't a numbered task, because every task has to be done before the merge (Q27); the quickstart says separately what the service and the page do when a person leaves (Q28); written conversations done by hand are the evaluation that the constitution asks for, because the evaluation runs can't switch the channel (Q29). Already confirmed by you: Q10 to Q19. From earlier: one text button with an icon directly next to the microphone, with a line like the one for a change of the agent; if nobody writes after the switch, there is only the entry of the call (Q6).

**Recommended:** Option A: The last check of the design found nothing open. The plan needs about 470 to 505 new lines by estimate, so the upper end is just above your limit of 500. The limit stays: if the count would go above it, the work stops and you are asked.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `cb441ee7`, or only
[what changes in the start, the end and the slot](plan.md#what-changes-in-the-start-the-end-and-the-slot).

Why it matters: implementation starts as soon as you approve. Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q30: A` on the pull request |
| B | Request changes: comment `@copilot Q30: B` and describe them, or name a decision to change |

Earlier rounds: [Q7 to Q9 and the settled points Q10 to Q19](https://github.com/PerfectThymeTech/allegro/blob/c33be6a3202f4b7ed9606dbb4a133bb3f6d9bf23/specs/121-voice-text-switch/questions.md),
answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8306149937).
Every decision with its reason is in the [ledger](gates.md).
