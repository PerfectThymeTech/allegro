---
feature: 142-test-lab-voice-session
gate: analyze
round: 2
status: answered
---

# Implementation approval: #142

Two decisions. Answer both in one pull request comment, for example
`@copilot Q11: approve, Q12: A`. Implementation starts once Q11 is approved and
Q12 is A.

## Q11: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `85c6a497` for implementation? Approving also confirms these agent decisions: Q6: a tester without the editor role who picks the published voice by name keeps it as a picked voice, so the page doesn't reveal which voice is published; Q7: the browser sends a voice only when one was picked, so a normal test stays as it is today; Q8: the tests also cover "nothing published" and a pick during a text session, which had no task; Q9: the testing and architecture docs are corrected too, because this change makes lines in them wrong; Q10: the visual check includes the narrow layout, which the spec requires. Separate question Q12: does @marvinbuss himself defer the two independent reviews (security and privacy; management page owner) to #299? Approving Q11 does not answer Q12. Answer both, for example "Q11: approve, Q12: A".

**Recommended:** A, approve. The analysis has nothing open, and the work is seven small tasks.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `85c6a497`.

Why it matters: implementation starts automatically once both are answered. No
product code has changed yet. Three things to know first:

- The runtime must be released before management. An older runtime refuses a
  permit with a voice. Permits without a voice always work.
- Without the editor role, the list starts with "Published voice". It is the only
  way back after picking another voice.
- Before a session, Retention shows the rules for both text and voice. In a text
  session, Voice shows what a voice session would use.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes: describe them, or name an agent decision to overturn |

### Q12: Review deferral

**Decision:** Do you, @marvinbuss, defer the two independent reviews of this
feature to [#299](https://github.com/PerfectThymeTech/allegro/issues/299)?

[The answers to round 1](https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8097499863)
ask to defer the security review, but also say that they aren't your personal
decisions. Constitution X leaves this choice to a person. It also requires the
page owner's review, which that comment doesn't mention.

**What the reviews look at:** The security and privacy review checks the voice in
the signed permit, both catalog checks, and that testers without the editor role
receive no names or settings. The page owner review checks the roles, the restart
and what happens when something fails.

**What you accept by postponing them:** The code is merged and ships switched off
before either review. Findings must be fixed before v2 is first switched on (#297)
or any affected live work, whichever comes first, and may mean rework. Pull
request reviews aren't deferred.

| Option | Description |
| --- | --- |
| A | Defer both reviews to #299 |
| B | Finish both reviews first; implementation waits for them |

There is no recommendation on purpose, because this is a person's choice.

## Earlier decisions

[Q1 to Q5](spec.md#clarifications) are answered in the spec. The questions are kept
[as they were asked](https://github.com/PerfectThymeTech/allegro/blob/2208239/specs/142-test-lab-voice-session/questions.md).
Q6 to Q10 are agent decisions, with their reasons in the [ledger](gates.md#history).
