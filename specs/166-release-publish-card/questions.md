---
feature: 166-release-publish-card
gate: analyze
round: 1
status: answered
---

# Open question: approval

Reply in a pull request comment: `@copilot Q9: A` or `@copilot approve`.
To change something, answer `Q9: B` and describe it, or name the decision
to overturn. The clarify answers are in the [specification](https://github.com/PerfectThymeTech/allegro/blob/b2bde48/specs/166-release-publish-card/spec.md#clarifications).

The scan of this [design](https://github.com/PerfectThymeTech/allegro/blob/b2bde48/specs/166-release-publish-card/plan.md) (analyze pass 1) had no findings: every
requirement has a task, and 6 tasks in 3 phases are within the review limits.

## Q9: Implementation approval

**Question:** Do you approve the spec, plan and tasks at commit b2bde48 for implementation? Approving also defers the independent security and privacy reviews of the note and the publish path to #298, where they must be finished before drafts are switched on (clarify answer Q3; Constitution X). It also confirms these agent decisions: Q5: in an older console, comparisons with a revision that has a note are missing too, not only its details (both read that revision); Q6: the issue's "minor version" means the regenerated schema with one more optional field, and `schemaVersion` keeps its values (the runtime refuses unknown values, for a field it never sees); Q7: before going back to an older version, publish once without a note (the older console can't read a live revision with one; earlier ones only lose their details); Q8: the card moves below the review under 1400 px, and everything stacks under 1180 px as today (three columns get too narrow).

Why it matters: implementation starts automatically once you approve. A published note can't be changed or deleted, and the card says so.

**Recommended:** Option A: the design follows the clarify answers, adds no storage, setting or dependency, and works only in the test host until #298.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, approved in [this comment](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103493981),
decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
It covers Q5 to Q8 and the deferral of the reviews to #298, but not merging or
switching on drafts or v2.

## Not part of this approval

Revisions published from a draft show "Author not recorded", because today's
draft publish doesn't pass the editor's name on. This was so before this feature,
and it stays as it is in this pull request (same comment), because it would store
a name.
