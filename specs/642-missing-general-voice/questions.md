---
feature: 642-missing-general-voice
gate: analyze
round: 3
status: answered
---

# Implementation approval

## Q9: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `51ef12ac` for implementation? Approving also confirms these agent decisions: a notice directly above the voice cards names the missing voice and the voice used instead (as for the voice of a language); Q3: a draft with a missing voice can still be saved with other changes and tested with the default voice (only publishing is refused, as you answered in Q2); Q4: your answer to Q2 also covers an expected language that has left the list (such a draft couldn't be opened otherwise); Q5: the tasks also correct the sentences of the configuration guide that become wrong (the constitution asks for it); Q6: one more test runs a missing voice through both applications, one tests such a draft on Channels, and T007 also changes the test application (the spec promises these cases); Q7: the tasks name the fields as the data model does (one name for each field); Q8: T002 comes before T005 (its test needs the fixed runtime).

**Recommended:** A, approve. Seven tasks, and the runtime comes first. With a voice that is offered, calls start exactly as today.

What to read first: the [plan](plan.md), sections *Runtime*, *Console: what is accepted* and *Release
and rollback*. The [spec](spec.md) and the [tasks](tasks.md) hold the rest.

- **Your case is tested first.** I tried the first test in a temporary copy. Today a text
  conversation, a call with a voice for its language and a call without one are all refused. With the
  planned change all three start. No product code has changed in this pull request yet.
- **One suggestion of the issue is solved differently.** Channels doesn't read the status before the
  draft. A saved draft opens without the voice list instead, so it also opens while the runtime can't
  be reached. The other half stays: every successful read of the status is remembered.
- **Release order matters.** Both applications need this fix before, or in the same release as, the
  first removal of a voice.

Why it matters: implementation starts automatically once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot approve` on the pull request. |
| B | Request changes: comment `@copilot Q9: B` and describe them, or name an agent decision to overturn. |

The answers to Q1 and Q2 are in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/657#issuecomment-8238477970)
and in the clarifications of the [spec](spec.md).

## Answer

Q9: A, approved at `51ef12ac` with the agent decisions above, in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/657#issuecomment-8238841785).
The converge pass records Project checks as pending with the number of its run and doesn't wait for
it. The pull request stays a draft until converge is done.
