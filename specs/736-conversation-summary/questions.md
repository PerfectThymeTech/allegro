---
feature: 736-conversation-summary
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q16: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `39f3181a` for implementation? Approving also confirms these agent decisions. Q7: the reason has at most five words and 60 characters, every other text at most 160. Q9: a number with separators is one group of digits. Q10: a text with nothing but replaced digits makes the answer unusable. Q11: a conversation has content only if the person wrote or said something. Visual: one column and one card with the note "Written by a model. It can be wrong.", and one diagram in the documentation. Q13 (N1, MEDIUM): three texts in the Test Lab say that only the owner sees a text test; they add that editors can see a short summary for 30 days if summaries are on, and the sentence on Conversations changes only for editors. Q14 (N2, MEDIUM): after the switch in `int`, about 20 made-up conversations are checked for personal data; until the result is recorded, `int` has no other conversations and no other quality runs; one hit switches summaries off and you are asked; before the switch, you accept whether the model service may keep flagged text. Q15 (N3 to N6, LOW): an invisible character drops the summary, three tests are added, the plan names how long the console, backups and logs keep something, a bad summary is removed before switching on again, and the spec says that a voice recording chosen for a test is separate.

**Recommended:** A, approve. The same reviewer looked at the changes: the verdict is OK after changes, your eight findings are resolved, and nothing critical or high is left. The reviewer hasn't seen how I settled N1 to N6. I estimate 603 new lines of product code of your 650, and stop and ask above that.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `39f3181a`, or only the
[size for each file](plan.md#size) and the [privacy review](plan.md#privacy-review).

What you should know before you approve:

- **A name can still get through.** Only known secrets, e-mail addresses, links and digits are certain to
  be removed. For the rest, the model is only told to leave it out.
- **A summary outlives its text.** The text of a text conversation expires after one day, its summary
  after 30 days for tests and 90 days for others.
- **Some conversations have no summary**: after a restart, without a free place within 30 seconds, after
  a failed request, or if the record changes at that moment.
- **"Busy" for editors.** Quality runs wait and try again. But an editor who tries a judge, or has a caller
  written by hand, is told at once to try again, as today. A running summary can now be the cause.
- **Switching on in `int`**: this pull request leaves the setting off everywhere. After the merge come the
  second privacy review of the code, your decision about the monitoring, a small pull request with the
  setting, and the check of the 20 conversations.
- **Later reviews**: approving also confirms the exception of Principle X of the constitution: because the
  feature is off everywhere, your own reviews of security and privacy wait until before anybody else, real
  callers or another environment use it. They are tracked in
  [#297](https://github.com/PerfectThymeTech/allegro/issues/297).

Why it matters: implementation starts once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q16: A` on the pull request. |
| B | Request changes: comment `@copilot Q16: B` and describe them, or name an agent decision to overturn. |

The answers so far are in the [spec](spec.md#clarifications). The question about the eight findings is kept
[as it was answered](https://github.com/PerfectThymeTech/allegro/blob/354eded/specs/736-conversation-summary/questions.md).

**Answered:** @marvinbuss chose A (approve) in [this comment](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8306652378), with one change to Q14 and a limit of 700 new lines of product code. The change is in the [spec](spec.md#clarifications).
