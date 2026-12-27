---
feature: 372-judge-turn
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q8: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `a38c8605` for implementation? Approving also confirms that the feature is merged switched off, with its independent security and privacy reviews due in #273 before the evaluation setting is first switched on. It also confirms these agent decisions: Look: the results are the last section of the turn, above "Replay as text" and "Compare with", with the summary beside the heading (the order in the issue's image); Q4: judges that read the trace end with an error when the turn has no complete timing, and the others are asked (a judge must not decide from a trace that lacks steps); Q5: timing without a turn waits for the reply's ID, and after a stop the waiting turns get it in order (a stop brings no ID); Q6: T003 also tests leaving the page and a turn of a test that has ended (the spec names both); Q7: a judge that gives a score and reads the trace scores what it sees and says in its sentence what it couldn't check (scores have no Unsure, and the answer format of #139 stays the same).

**Recommended:** A, approve. The second full pass found nothing more.

Why it matters: implementation starts automatically once you approve. Approval doesn't authorize a
merge.

Review the [spec](spec.md), [plan](plan.md), [endpoint contract](contracts/judge-endpoint.md) and
[tasks](tasks.md). An independent agent reviewer rated the gap behind Q7 HIGH. The agent rated it
MEDIUM, because a score is only advice here: it is never stored and decides nothing. It is fixed in
the design, but a judge that gives a score can still give one without having seen the tool results.

#273 doesn't list the two reviews for #372 yet. Agents can't edit that issue, so please add them.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q8: A` on the pull request. |
| B | Request changes: comment `@copilot Q8: B` and describe them, or name the agent decision to overturn. |
