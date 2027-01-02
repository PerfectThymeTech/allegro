---
feature: 720-export-import-version
gate: implement
round: 1
status: answered
---

# Open question: size of the product code

Export and the server side of the import are built (T001 to T003). Work stopped as agreed,
because the page for the import and the origin don't fit into 620 lines.

**How to answer:** add one comment to the pull request, for example `@copilot Q16: A`.

## Q16: Size of the product code

**Question:** May the product code grow to at most 950 new lines, so that the feature is completed as approved?

**Recommended:** A, yes. Nothing is added to what you approved; my plan was too low. Leaving parts out saves little, and no choice stays below 620, because the page for the import is still missing.

| Option | Description |
| --- | --- |
| A | At most 950 lines, everything as approved. Work continues right after your answer. |
| B | At most 950 lines, without three small parts: the note as a suggestion for the release note, who uses a missing tool or action, and which addresses and sign-ins differ. Saves about 45 lines. |
| C | At most 950 lines, without the origin of a version ("From INT, R28"), which gets its own issue. Saves about 70 to 100 lines. An operator can't see where a version came from until then. |

B and C change the spec. They need your approval again before work continues.

The numbers, counted as in the [plan](plan.md#new-lines):

| Part | Planned | Now |
| --- | --- | --- |
| Done: export, format, server side of the import | about 386 | 601 |
| Open: origin (T004) and page for the import (T005) | about 225 | not built |
| Total | 611 | about 825 if the open part keeps to the plan, about 950 if it grows like the first part |

Two files explain most of the difference. `services/version_file.py` has 335 lines instead of 190,
and `services/drafts.py` has 117 instead of 62. I planned too little for two things: refusing every
kind of damaged file, and fitting voices, tools, servers and assignments to this environment.

Earlier question: Q15, the approval of the implementation, was
[answered by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8303492106)
with 611 lines and the decisions Q6 to Q14. It stays valid with A.

## Answer

Q16: A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8305086720): at most 950 new lines,
everything as approved. The page of the import has three states: checking, result and refused.
One sentence is enough for everything that is wrong with a file.
