---
feature: 735-runtime-call-capacity
gate: analyze
round: 3
status: answered
---

# Open question: approval

Design to approve: [spec](https://github.com/PerfectThymeTech/allegro/blob/80e9aad9dab600467c02f635123d480f5cbe6c2b/specs/735-runtime-call-capacity/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/80e9aad9dab600467c02f635123d480f5cbe6c2b/specs/735-runtime-call-capacity/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/80e9aad9dab600467c02f635123d480f5cbe6c2b/specs/735-runtime-call-capacity/tasks.md)
at commit `80e9aad9`. The analysis found nothing open in its third pass. The earlier answers and all
decisions are in the [ledger](gates.md#history).

Answer on the pull request with `@copilot approve`, or with `@copilot` and the changes you want.

## Q13: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Q5: the added time leaves out the time in which a model was working, but includes waiting for the database (the runtime decides how often it waits); Q6: sound is late from the moment it is due until it arrives, for each direction (the listener notices all of it); Q7: the command raises the limit of the stored record only in its own process, and this is tested with 100 and 101 calls (otherwise the full run would be the first to try it); Q8: the command waits up to 10 seconds after each step for the last answers (otherwise the short version can fail by chance); Q9: the research names two more places with a five that refuse no call (so nobody has to search again); Q10: exit codes, the allowed number of calls and one person per call get tests (they had none); Q11: the comparison is checked with two short runs (the full run comes last); Q12: a missing answer counts as too slow, waiting sound counts as late, and steps with lost calls are marked (in a trial with 100 calls, 88 were lost and the rest looked faster than with 20).

Why it matters: implementation starts automatically once you approve.

**Size:** about 13 new lines of product code and about 600 lines for the command. If the command
grows beyond that, these parts could be left out, in this order:

1. The comparison with an earlier run, about 45 lines. You would compare two files by hand.
2. The two options that make a stand-in slower, about 10 lines. Only tests need them.
3. Limiting the processor automatically, about 20 lines. The documentation would give the command instead.

**Recommended:** Option A: the design keeps to your answers and both size limits, and a trial outside the repository has shown that it works.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |
