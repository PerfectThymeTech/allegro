---
feature: 606-voice-per-language
gate: analyze
round: 3
status: answered
---

# Implementation approval

## Q10: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `ea7f9fea` for implementation? Approving also confirms these agent decisions: Channels shows one row per language below today's voice cards (the first voice stays the main choice); the start sentence also changes in the shipped voice rules of the agents, not only in the voice instructions (both say to start in English); Studio and Channels keep showing the stored text with "Start in English.", and the help text of "Expected language" explains it (no stored text changes); Q5: both published contracts change together with their fields (the constitution asks for it); Q6: an unreadable catalog, tests on a draft or an earlier version, and a missing expected language get their own tests (the spec promises them); Q7: a wrong test file and a wrong example were corrected (both were mistakes); Q8: a conversation reads the name of its voice from today's catalog and shows the id if that fails (the record stays small); Q9: people who only test still see "Published voice" (they don't receive voice settings today).

**Recommended:** A, approve. Ten tasks add two optional settings and one rule at the start of a call. Without a choice, a call starts exactly as today.

What to read first: the [plan](plan.md), sections *Runtime*, *Page* and *Fit with other issues*. The
[spec](spec.md) and the [tasks](tasks.md) hold the rest.

- **#594 keeps working.** No shipped text changes, so older texts are still recognized. "Start in
  English." is only replaced when a call in another language starts.
- **#613 fits.** A German greeting gets its German words. Both pull requests change some of the same
  lines and the schema version, so the one that merges second adapts.
- **Own texts stay as they are.** For a call in another language, the runtime's request for the
  greeting names that language. If an own text says to start in English, the editor must change it.

Why it matters: implementation starts automatically once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot approve` on the pull request. |
| B | Request changes: comment `@copilot Q10: B` and describe them, or name an agent decision to overturn. |

The answers to Q1 to Q4 are in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/634#issuecomment-8224967513)
and in the clarifications of the [spec](spec.md).

## Answer

Q10: A, approved at `ea7f9fea` with the agent decisions above, in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/634#issuecomment-8225531816).
Merge main once, when #608 and #613 are both in it, at the latest in T010. The converge pass records
Project checks as pending with the number of its run. The pull request stays a draft.
