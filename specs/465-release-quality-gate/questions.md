---
feature: 465-release-quality-gate
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q6: A`. The answered first round is in
[`bbfe774`](https://github.com/PerfectThymeTech/allegro/blob/bbfe7745c9c23e47bc52962795d177639ca8540c/specs/465-release-quality-gate/questions.md).

## Q6: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `f559527` for implementation once #466 is on `main`, and defer two independent reviews to #273: the security review of the check on publishing, and the privacy review of the places that now show results of a draft? Approving also confirms these agent decisions: Look: the result is a row above the publish button, and "Last result" is the last labeled row of a dataset (as in the issue's image); Q3: Needs attention gets one line that names the live version, the draft or both (each rule there gives one line); Q4: reading a result may take 5 seconds, then it counts as not readable (a slow storage must not hold up a publish or the Overview); Q5: a damaged result comes before a cancelled or stopped run, and Releases shows numbers only for passed and failed (as on the Quality page and in FR-001). It also confirms the fix of C1, the only finding rated HIGH: the notification task now names every field of the data model with its rule (wording only).

Why it matters:

- **After publishing Draft R14, R14 is "Not run"** until someone runs it again. Publishing can raise the
  format version of the content, and then the same content gets another fingerprint. Comparing the
  fingerprint isn't enough, so this part is left out, as you asked for that case.
- **The gate can't be required in the live app yet.** It has no drafts, and the console refuses to start
  with the setting until it has them.
- **Where the gate is required, only "passed" publishes.** "No verdict", a result that can't be read and a
  cancelled newest run all block, also when an earlier run passed. If the storage of the results is
  down, nobody can publish until it is back or the setting is removed.
- **Older pages and the default prompts command can't publish there,** because they publish without a draft.
- **Until both reviews are recorded in #273,** nobody may require the gate or switch the evaluation setting
  on in an environment. No environment does either today.

**Recommended:** Option A: the design is checked against the code of #466, it is off everywhere, and removing the setting ends it.

| Option | Description |
| --- | --- |
| A | Approve: start implementation once #466 is on `main`, and defer both reviews to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do both reviews first, then start implementation |

**Answer:** A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/470#issuecomment-8132806952). Decided by Copilot under
the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of
marvinbuss, and not a personal decision of his. Code may start on the branch of #466 before it is on `main`.
