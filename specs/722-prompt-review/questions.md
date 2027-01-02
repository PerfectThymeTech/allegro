---
feature: 722-prompt-review
gate: analyze
round: 2
status: answered
presentation_id: P722B
---

# Open questions: analyze round 2

The second check of the design found four points. Three are left over from points that the first check found
and that I had fixed, so a person decides them now. The fourth is about your limit of 500 lines. Answer them in
one comment on the pull request, for example:

`@copilot P722B Q11: A, Q12: A, Q13: A, Q14: A`

`yes` accepts a recommendation, and a short answer of up to ten words also works. Questions that you
leave out stay open. For Q12 to Q14 you can also accept the risk, for example `accept Q12: <reason>`. The
approval to implement comes afterwards, as a separate question.

The design that was checked: [spec](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/plan.md), [data model](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/data-model.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/tasks.md).

### Analysis scan

```json
{"revision": "commit:7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a", "pass": 2, "finding_ids": ["F8", "F9", "F10", "F11"]}
```

## Ready

## Q11: Undo when the place is unclear

**Question:** May Undo go off in two rare cases where the page can't tell for sure where the applied text is? (F8, HIGH, FR-014; F2 came back after its fix)

Why it matters: The page sees only the whole text after a pause in typing, not the place of the edit. If an editor pastes the same sentence again directly beside the applied one, Undo could replace the wrong copy. If they type before and after it within half a second, the page loses the place. Your answer to Q2 says that Undo works as long as the applied text is unchanged, so this exception is yours to decide.

**Recommended:** Option A: both cases are rare, Undo then never changes a wrong place, and the old text still stands on the card to copy. Option B costs about 30 more lines.

| Option | Description |
| --- | --- |
| A | In both cases **Undo** goes off and the card says that the place is no longer clear. FR-014 names this exception. |
| B | A small script in the browser reports the exact place of each edit, so **Undo** always works while the applied text is unchanged. About 30 more lines. |
| Short | Your own resolution (up to 10 words) |

Depends on: none. Covers: F8 (HIGH), [Finding a passage](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/data-model.md#finding-a-passage), [FR-014](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/spec.md#functional-requirements).
Scope, premises and consequences: Only **Undo** on a card. It builds on your answer to Q2. The draft never loses typing in either option.

## Q12: Handovers that the runtime adds by rule

**Question:** Should the review also get the handover rules that the runtime adds by itself? (F9, MEDIUM, FR-006; F4 came back after its fix)

Why it matters: The design sends the handovers that the console lists. The runtime adds more: Routing can also reach further agents directly, an agent is told when to return to its entry agent, and the handover to another community names the agents there. Without this, the review could say that a handover is missing although callers get it.

**Recommended:** Option A: FR-006 asks for what the agent really gets. It costs about 10 more lines, and the tests compare the texts with the rules of the runtime.

| Option | Description |
| --- | --- |
| A | The list names these targets and rules too, in short words. About 10 more lines. |
| B | The list stays as it is, and the reviewer is told that it may not be complete. FR-006 is changed to say so, and some wrong suggestions about handovers remain possible. |
| C | Accept as a known risk, with a reason |
| Short | Your own resolution (up to 10 words) |

Depends on: none. Covers: F9 (MEDIUM), [ReviewRequest](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/data-model.md#reviewrequest), [FR-006](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/spec.md#functional-requirements).
Scope, premises and consequences: Only what the reviewer reads about handovers. It builds on the agent decision Q5, which sends the real texts.

## Q13: A hit in the fixed set that isn't one

**Question:** When the maintainer finds that a counted hit isn't about the planted fault, is it enough to correct the number in the release record? (F10, MEDIUM, SC-001; F6 came back after its fix)

Why it matters: The command counts a fault as found by words in the title or the reason. The maintainer confirms each hit, but the design doesn't say what happens when one is wrong. The command could then report success although fewer than eight faults were found.

**Recommended:** Option A: it needs no more code, and the release record then holds the right number. The guide will say that the number of the command is only preliminary.

| Option | Description |
| --- | --- |
| A | The maintainer takes wrong hits off the number. The corrected number in the release record decides about SC-001. |
| B | The command asks yes or no for each hit and counts only the confirmed ones. About 12 more lines. |
| C | Accept as a known risk, with a reason |
| Short | Your own resolution (up to 10 words) |

Depends on: none. Covers: F10 (MEDIUM), [The fixed set in int](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/quickstart.md#the-fixed-set-in-int), [SC-001](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/spec.md#measurable-outcomes).
Scope, premises and consequences: Only the run by a maintainer before a release beyond `int`. It builds on the agent decision Q7, which counts by words.

## Q14: Size

**Question:** Is a total of up to 600 new lines of product code fine, including the command for the fixed set? (F11, MEDIUM)

Why it matters: You asked for at most about 500. The plan has 510 lines for the feature and 65 for the command, so 575 together, and it stops only when the feature alone passes 550. With option A of Q12 it's about 585. One limit for everything is clearer.

**Recommended:** Option A: the other two options leave out something that the issue asks for. The marks are the best candidate if you want it smaller, because the card already says **Applied** and shows both texts.

| Option | Description |
| --- | --- |
| A | Keep everything. The work stops and asks if all new lines together would pass 600. |
| B | Leave out the marks in the prompt field (35 lines). The issue asks that a change is highlighted; only the card would show it. About 550 lines. |
| C | Leave out the command (65 lines). A maintainer reviews the 15 examples by hand in the console. About 520 lines. |
| D | Accept as a known risk, with a reason |
| Short | Your own resolution (up to 10 words) |

Depends on: none. Covers: F11 (MEDIUM), [Size](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/plan.md#size), your comment on the plan.
Scope, premises and consequences: The numbers are estimates. Option B of Q11 or Q13 comes on top, and the limit would rise by the same lines.

## Settled

- Q1 to Q3: answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8302775144),
  A each. The [first list](https://github.com/PerfectThymeTech/allegro/blob/7baeb4f5e708b02bee9dae709c33d0ef2eb91d5a/specs/722-prompt-review/questions.md) has the options.
- Q4 to Q8: agent decisions from the first check, in the [ledger](gates.md). The approval question will list
  them. Q9 and Q10 had no choice in them.
