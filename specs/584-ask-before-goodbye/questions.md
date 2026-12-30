---
feature: 584-ask-before-goodbye
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q4: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `644beae7`, so that Copilot may write the tests and the change? Approving also confirms these agent decisions: Q2: the help text of the idle timeout on Channels and Settings is corrected, because it would be wrong for voice calls; Q3: the plan compares speaking times only within one connection of the voice model, and all documents about idle time are updated; visual decision: the help text stays in its place, without a diagram in the spec.

**Recommended:** A, approve. The second analysis found nothing open, and the plan follows your answer to Q1.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/644beae7d59a5b8db549956691861ba672edc741/specs/584-ask-before-goodbye/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/644beae7d59a5b8db549956691861ba672edc741/specs/584-ask-before-goodbye/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/644beae7d59a5b8db549956691861ba672edc741/specs/584-ask-before-goodbye/tasks.md) at `644beae7`.

Why it matters: after the approval, Copilot commits the failing test first, then
the question before the goodbye, then the help text, and then the 60 seconds after
a requested moment. Four things to know first:

- **Silent calls last longer.** With an idle limit of 30 seconds, a silent call ends
  after about 60 seconds instead of 30, or after about 90 if Allegro told the caller
  to take their time. It keeps its place among the parallel calls until then.
- **The phrases are a short list of word groups**, such as "take your time",
  "no rush", "when you've got it", "keine Eile" and "in Ruhe". The whole list is in
  the [plan](https://github.com/PerfectThymeTech/allegro/blob/644beae7d59a5b8db549956691861ba672edc741/specs/584-ask-before-goodbye/plan.md#the-list-of-phrases). "I'm here" and "No problem" alone
  aren't on it, because Allegro also says them when nobody asked for a moment.
- **`observed_speech` and its use stay as they are.** The change is in another
  function of `api/voice.py`. If #589 is merged first, `main` is merged here.
- **Tests can't show what is heard.** They prove that the question is sent. Whether
  the voice says it, and in the right language, needs a call in `int`, once in English
  and once in German.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q4: A` on the pull request. |
| B | Request changes: comment `@copilot Q4: B` and describe them, or name the agent decision to overturn. |

The first round, P584C1 with Q1, is answered: see
[its question and answer](https://github.com/PerfectThymeTech/allegro/blob/05d7dc85d7920757793a80af1aab6dadebbb3cb6/specs/584-ask-before-goodbye/questions.md).

**Answer:** A, approved at `47747832`, whose spec, plan and tasks are those of
`644beae7`, including the three agent decisions, by @marvinbuss on 2026-12-30
([comment](https://github.com/PerfectThymeTech/allegro/pull/593#issuecomment-8207318653)).
