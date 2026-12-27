---
feature: 159-test-lab-replay-compare
gate: analyze
round: 2
status: answered
---

# Implementation approval: #159

Q9: A, with the reviews deferred to #299. The
[answer](https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8121504303)
was decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted from his account. It isn't a personal decision by him. The question is kept
below as it was asked.

One question with everything that is still open. Answer it in one pull request
comment, for example `@copilot Q9: A`. Implementation starts with A.

## Q9: Implementation approval

**Question:** Do you approve the spec, plan and tasks at ce1d2ac8 for implementation, and do you defer the independent privacy and management page owner reviews to #298? Option A: approve and defer both to #298, or write "A, #299" to defer them there. Option B: approve the design, but implementation waits until these reviews are finished. Option C: request changes. A and B also confirm these agent decisions: Visual: both buttons at the end of the Trace tab, the comparison in place of the conversation, original left and replay right; Q3: New session, Revision and Voice are off while a comparison is shown, because they would end the session behind it; Q4: a caller turn above 4 KiB isn't sent, its place says so, and the replay goes on; Q5: agents and tools are compared only if the steps of both turns are complete, and a voice answer without an agent counts as no agent; Q6: the three tasks form one phase; Q7: the turn that was waiting at Stop says that it was stopped, later turns say Not replayed; Q8: an existing test covers the refusal of a request that names a draft's owner.

**Recommended:** The design is ready: the last check found nothing open, and the work is three tasks. Whether to defer the reviews (A or B) has no recommendation on purpose, because the constitution leaves it to a person.

| Option | Description |
| --- | --- |
| A | Approve and defer the reviews to #298: implementation starts |
| B | Approve the design, but finish the reviews first: implementation waits |
| C | Request changes: describe them, or name an agent decision to overturn |

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/ce1d2ac82ad32d4db89c633da1b725be3b0477d5/specs/159-test-lab-replay-compare/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/ce1d2ac82ad32d4db89c633da1b725be3b0477d5/specs/159-test-lab-replay-compare/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/ce1d2ac82ad32d4db89c633da1b725be3b0477d5/specs/159-test-lab-replay-compare/tasks.md).
No product code has changed yet, and no checklist item is unchecked.

### What deferring the reviews means

The code is merged switched off before these reviews are done. Their findings must be
fixed before v2 is first switched on (#297) or any affected live work starts. That may
mean rework.

| | |
| --- | --- |
| Reviews | Privacy, management page owner |
| What they look at | A replay stores the understood words of a voice session as a text test. They aren't kept today |
| Why it stays inactive | Only the Test Lab page of v2 has the buttons, and no environment selects v2 |
| Owner | @marvinbuss |

You named [#298](https://github.com/PerfectThymeTech/allegro/issues/298), which tracks the reviews for drafts. The earlier Test Lab
reviews are in [#299](https://github.com/PerfectThymeTech/allegro/issues/299). The plan follows your choice.
Pull request reviews aren't deferred.

### Good to know

- **After Stop,** the page drops the waiting answer at once. The server lets that turn
  end, which can keep your test slot busy for up to 30 seconds. A message that you send
  in that time can fail with "Another test is active…". That is how text tests stop
  today, and the runtime doesn't change.
- **A session behind a comparison** that ends or fails stays readable with its reason.
  Without a comparison, a failed one is still cleared as today.
- **Hiding the browser tab** ends the replay and clears everything, as for any test.

Approval doesn't authorize a merge.

## Earlier decisions

Q1 and Q2 are answered in the [spec](spec.md#clarifications) and kept
[as they were asked](https://github.com/PerfectThymeTech/allegro/blob/ab4ff540639c515fd22ca74a8f03896a4b2388f8/specs/159-test-lab-replay-compare/questions.md).
The agent decisions and their reasons are in the [ledger](gates.md#history).
