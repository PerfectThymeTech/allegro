---
feature: 570-save-after-stay
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `5fcf8098`, so that Copilot may write the tests and the repair? Approving also confirms the one agent decision: nothing visible changes, because the repair only removes a surplus question and an error page (visual decision).

**Recommended:** A, approve. The analysis found nothing open, and in a trial of this design all 60 forced tries on both pages ended as they should.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/5fcf8098b577f378d8fd7fee0538cd110b87cd04/specs/570-save-after-stay/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/5fcf8098b577f378d8fd7fee0538cd110b87cd04/specs/570-save-after-stay/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/5fcf8098b577f378d8fd7fee0538cd110b87cd04/specs/570-save-after-stay/tasks.md) at `5fcf8098`.

Why it matters: after the approval, Copilot commits the failing test first, then
the repair with its documentation, then the clearer failure of the existing test,
and then checks both pages. The repair is about four lines in the question that
Judges and Simulated callers share. Four things to know first:

- **The timeout of the merge queue run stays unexplained.** It wasn't reproduced,
  so it can come back after this repair.
- **New since your answers:** Simulated callers has the same fault. Choosing to
  leave while an answer arrives also ended on the error page. The same lines
  repair both.
- **The log of CI never shows the text of a failure**, only the line, so that
  nothing private gets into it. So each page and state of the save button gets a
  failing line of its own, six in all. The line number in the log tells which
  case it was, and the text on that line says it.
- **The regression test covers a typed change and a save on Judges.** Simulated
  callers and leaving are tried by hand in T004.

The trial was discarded and isn't on this branch. The existing browser tests
haven't run with the repair yet; T004 runs them. Approval doesn't authorize a
merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them, or name the agent decision to overturn. |

The first round, C570-1 with Q1 and Q2, is answered: see
[its questions and answers](https://github.com/PerfectThymeTech/allegro/blob/5fcf8098b577f378d8fd7fee0538cd110b87cd04/specs/570-save-after-stay/questions.md).

**Answer:** A, approved at `5fcf8098`, including the visual decision, by @marvinbuss on
2026-12-29 ([comment](https://github.com/PerfectThymeTech/allegro/pull/571#issuecomment-8200193384)).
