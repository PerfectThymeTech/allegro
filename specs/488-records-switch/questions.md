---
feature: 488-records-switch
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took two passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q5: A`. The answered first round is in
[`cdda071`](https://github.com/PerfectThymeTech/allegro/blob/cdda0718d82ff02df49881330e4408770aaab58a/specs/488-records-switch/questions.md).

## Q5: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `b645021` for implementation, and defer the independent privacy and security reviews to #287: an agent's review before either value is set in `int`, and another person's before other people or real callers use an environment with records? Approving also confirms these agent decisions: Look: the runbook starts with one table of the four combinations of the two values (one look shows what each does); Q3: the agent's review comes before the first of the two values, not only before recording (the storage already grants access and can't be taken back); Q4: the four MEDIUM findings of the analysis are fixed in the plan and tasks (each closes a gap in the tests or documents, and none changes what the feature does).

Why it matters:

- **The storage can't be taken back with a value.** Once it exists in `int`, only recording can be
  switched off. Setting the storage value back to `false` gives a plan that Terraform refuses.
- **`records_enabled: true` alone is refused from now on.** It needs `records_storage_enabled: true`. No
  checked-in file has it.
- **Three commitments of the earlier feature 118 change, for `int` with made-up data only:** the latency
  comparison isn't needed first, `int` may have records on, and an agent does the first review.
- **Merging switches nothing on.** The values for `int` come in a separate change, and you deploy yourself.

**Recommended:** Option A: a trial with mocked providers showed that switching off after an apply changes one of 62 objects, the runtime app, and deletes nothing.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer both reviews to #287 with these due dates |
| B | Request changes: describe them, or name an agent decision to overturn |

**Answer:** A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8156698486). Decided by Copilot under
the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of
marvinbuss, and not a personal decision of his. It covers neither merging nor setting the values.
