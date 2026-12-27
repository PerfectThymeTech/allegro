---
feature: 355-release-approval
gate: analyze
round: 2
status: answered
---

# Answered question: approval

**Answer:** [Q19 A](https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115971347), approved for the design at e3be1dd, with agent decisions Q5
to Q18 and the deferral of the security and privacy reviews to #298. Decided by Copilot
under the standing instruction and posted from the account of marvinbuss, not his
personal decision. It doesn't cover merging or switching anything on.

Reply in a pull request comment: `@copilot Q19: A` or `@copilot approve`.
To change something, answer `Q19: B` and describe it, or name the decision to
overturn. The clarify answers (P355-C1) are in the
[specification](https://github.com/PerfectThymeTech/allegro/blob/e3be1dd/specs/355-release-approval/spec.md#clarifications).

The last scan of this [design](https://github.com/PerfectThymeTech/allegro/blob/e3be1dd/specs/355-release-approval/plan.md) (analyze pass 2) had no findings. Pass 1 had
seven, and all are fixed: the record that defers the reviews was missing, which Q1
had already decided, and six small ones are settled as Q15 to Q18. Every requirement
has a task, and 5 tasks in 3 phases are within the review limits.

## Q19: Implementation approval

**Question:** Do you approve the spec, plan and tasks at commit e3be1dd for implementation? Approving also defers the independent security and privacy reviews to #298, where they must be finished before drafts are switched on (clarify answer Q1; Constitution X). It also confirms these agent decisions: Layout: the Approval section sits between checks and release note, and the approver's card in the same right column (as in the issue's image); Q5: an open request ended by a change gets the same audit record as a lost approval (clarify answer Q3 treats both alike); Q6: a rejection stays visible until the owner asks again (they need the reason while fixing the draft); Q7: every editor sees status and reason on a colleague's draft, only approvers can act (the issue makes the reason visible to editors); Q8: with the setting off, open requests have no effect and new ones are refused (publishing then works as with #166); Q9: notifications keep the person's name for 30 days, also after the draft is gone (as #146 decided); Q10: the user card shows the approver role only together with the editor role (alone it has no effect); Q11: an approver can still decide after live moved on (publishing needs Update draft anyway, which ends the approval); Q12: notifications can also address one person, slightly more than addressing a role (otherwise the owner can't get the result); Q13: Terraform passes only the role name, and #297 adds the setting that requires approval (deployed consoles refuse it until drafts are on); Q14: a save from a page opened before a decision is refused and keeps the edits (otherwise it would end an approval the owner never saw); Q15: a start without the approver role gets its own error code (it says what is missing); Q16: tests also prove that no deployed console serves the new routes (the deferral needs that proof); Q17: a decision can change only the approval, never the draft's content, owner or lifetime (keeps today's rule for colleagues' drafts); Q18: docs/architecture.md, two field references and one file are added to plan and tasks (they were missing).

Why it matters: implementation starts automatically once you approve. Approvers will be able to change one part of a colleague's draft, which only its owner can change today.

**Recommended:** Option A: the design follows the clarify answers, adds no store, permission or background job, and works only in the test host until #298.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |
