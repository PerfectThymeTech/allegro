---
feature: 347-test-lab-revision-choice
gate: analyze
round: 5
status: answered
---

# Implementation approval: #347

One question with everything that is still open. Answer it in one pull request
comment, for example `@copilot Q13: A`. Implementation starts with A.

## Q13: Implementation approval

**Question:** Do you approve the spec, plan and tasks at e7e55ae1 for implementation, and do you defer the independent Enhanced reviews? Option A: approve, and defer them: security, privacy and management page owner for the Test Lab to #299, security and privacy for drafts to #298. Option B: approve the design, but implementation waits until these reviews are finished. Option C: request changes. A and B also confirm that the sentence about tools names the tool to testers without the editor role too, as the answer to Q10 says, although #141 hides tool names from them in the turn trace. If they shouldn't see the name, choose C and say so. A and B also confirm these agent decisions: Visual: the image from the issue without the buttons of #158 and #160, with Revision left of Voice; Q5: the new route is also added to the fixed trace and metric lists, the path test and the contracts README, because tests fail without it; Q6: a draft session checks the editor role itself while it runs, because today's check can skip it; Q7: a conflicting request, or an application token that names a revision, also gets a "denied" audit record; Q9: the plan's file list names one more file that T004 changes; Q12: the sentence reads "[Tool] can't run in this test for agents that may not use it live". Q8 was replaced by the Q10 answer, and Q11 was withdrawn.

**Recommended:** The design is ready: the last check found nothing open, and the work is eight tasks. Whether to defer the reviews (A or B) has no recommendation on purpose, because the constitution leaves it to a person.

| Option | Description |
| --- | --- |
| A | Approve and defer the reviews to #299 and #298: implementation starts |
| B | Approve the design, but finish the reviews first: implementation waits |
| C | Request changes: describe them, or name an agent decision to overturn |

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/e7e55ae1dc449177a4db9d5034805ad7850b8040/specs/347-test-lab-revision-choice/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/e7e55ae1dc449177a4db9d5034805ad7850b8040/specs/347-test-lab-revision-choice/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/e7e55ae1dc449177a4db9d5034805ad7850b8040/specs/347-test-lab-revision-choice/tasks.md).
No product code has changed yet, and no checklist item is unchecked.

### What deferring the reviews means

The code is merged switched off before these reviews are done. Their findings must be
fixed before v2 is first switched on (#297) or any affected live work starts, and for
drafts before drafts are switched on anywhere. That may mean rework.

| | Test Lab, #299 | Drafts, #298 |
| --- | --- | --- |
| Reviews | Security, privacy, management page owner | Security, privacy |
| What they look at | The choice in the signed permit, the new read endpoint, what each role sees, the audit record, failures | The runtime reads frozen copies of drafts, which live at most 15 minutes |
| Why it stays inactive | Only v2 can send a choice, and no environment selects v2 | Drafts exist only in the test host |
| Owner | @marvinbuss | @marvinbuss |

#298 also asks to verify that the runtime never reads drafts. This feature lets it read
frozen copies, so that point must be judged again there. Pull request reviews aren't
deferred.

### Good to know

- **Release order:** the runtime comes before management. With an older runtime, a test
  on another revision fails with a message. It never falls back to live.
- **Audit:** "allowed" means that the test was allowed, not that it started.
- **Conversation records:** the record of a draft test names the copy's id and the
  draft's next revision number.
- **Tools:** a tool that is new in a draft can't be tried before it is published.

Approval doesn't authorize a merge.

## Earlier decisions

Q1 to Q4 and Q10 are answered in the [spec](spec.md#clarifications). The agent decisions
and their reasons are in the [ledger](gates.md#history). Q10 is kept
[as it was asked](https://github.com/PerfectThymeTech/allegro/blob/8e52e706ca45cda213cad05d17bbc3f2151a3ec5/specs/347-test-lab-revision-choice/questions.md).
