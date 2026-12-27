---
feature: 145-import-text-cases
gate: analyze
round: 6
status: answered
---

# Open questions: approval

The analysis found nothing open. Only the approval is missing. Answer in one
pull request comment, for example `@copilot Q16: A`, or `@copilot Q16: B` followed
by the changes you want.

The answers to clarify round 1 are in the [specification](spec.md#clarifications).
Q8 is in [the earlier version of this file](https://github.com/PerfectThymeTech/allegro/blob/cf3d074ce30df52ae9189f2c55ecfbd8fff71a4b/specs/145-import-text-cases/questions.md),
and its answer is in the [gate ledger](gates.md).

## Q16: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `c57698a` for implementation, and defer the independent security review of the design to #273, to be done before the evaluation setting is first switched on? Approving also confirms the rollback limit (once that setting has been on, don't go back to an image from before this change, because it could log pieces of a file) and these agent decisions: Layout: **Import** is a secondary button left of **New dataset**, and the dialog shows dataset, file, result, actions (matches the issue's image); Q3: a byte order mark at the start of the file is ignored (some Windows editors add it); Q4: the known spelling of a scenario is tested with the page's state (only the state knows it); Q5: a test proves that the dialog offers every dataset (the page's filter could hide some); Q7: the file can be chosen again while it is checked (a lost piece must not block the dialog); Q9: the check measures the whole stored version (otherwise saving could refuse cases that were called ready); Q10: the first task has the guard and the shared check, the second adds the new module with its use (every push passes CI); Q11: the guard also compares value types (Reflex would log a wrong one); Q12: a revert keeps the guard's check (open pages may still send pieces); Q13: one diagram of the file's way in the docs (the constitution asks for it); Q14: Reflex's reports of browser errors stay, and the import catches its own (they help to find faults and hold no piece of the file); Q15: damaged lines are also tested with `NaN` and with two bad fields, but there is no test per field (as you asked).

Why it matters: Implementation starts automatically once you approve. All checklist items are checked.

**Recommended:** Option A: The analysis found nothing open, and no environment has the evaluation setting on.

| Option | Description |
| --- | --- |
| A | Approve and defer the security review to #273: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**What to know before approving**

- **The guard works from the merge on, for every event of the app.** The rest
  waits for the evaluation setting. A prototype accepted all 189 registered
  events with fitting values. It refused unknown names, extra arguments and wrong
  types, and logged only `reflex_event_refused`. One exception: `true` still passes
  as a number, because Python counts it as one. In 129 browser tests (frame, Test
  Lab, Datasets and a dropped connection) it refused nothing. These tests run
  again on the real code.
- **Going back has a limit.** A page that is sending a file during a rollback may
  have pieces waiting. An image from before this change would log them, even with
  the setting off. The independent review of the design rated this HIGH twice.
  The [plan](plan.md#risk) now rules out such an image once the setting has been
  on. Until then nobody can send a file, and going back is safe.

**What the deferral means:** the server starts to accept an untrusted file, so an
independent security owner has to review the design. This moves to #273, before
the setting is first switched on. #273 doesn't list this review yet, so a
maintainer has to add it there. The [plan](plan.md#review-deferral) has the
reasons and the owner. The code and spec reviews of this pull request and CodeQL
aren't deferred.
