---
feature: 160-session-to-caller
gate: analyze
round: 5
status: answered
---

# Implementation approval

## Q18: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `be0db3ae` for implementation? Approving also confirms that the feature is merged switched off, with its independent security and privacy reviews postponed to #273 and due before the evaluation setting is first switched on. It also confirms one accepted risk, L1 (LOW): after a lost connection, a caller that is still being written can be dropped without an error, and a new click is enough. And it confirms these agent decisions: Look: the button stands directly after "Save to dataset", with waiting and errors beside it and the notice above the filled form (the issue's image); Persona: the model may write its own short text when no suggestion fits (for example for a French conversation); Q3: "Keep editing" on the callers page drops the filled text (no hidden text waits there); Q4: T003 and T004 name the checks that prove that the merged feature is off (the constitution asks for proof); Q5: `saved` is the empty new caller, as for a typed one, not an empty document (otherwise choosing a judge and discarding break); Q6: the waiting text itself triggers the question about unsaved changes (an unsaved new caller has the same address); Q7: before the form opens only an empty list of judges is tolerated, and Save checks everything; Q8: the 30 seconds cover waiting for a place, both attempts and the checks, not loading the callers page or the question about unsaved changes; Q9: T003 connects the page state, not T004 (otherwise the checks fail after T003); Q10: T001 names the route list, metrics, log codes and the existing tests of the old path, and the quickstart describes the switched-off state; Q12: a dialog that is open in Test Lab closes when the form opens (it belongs to the test that ends); Q14: the check with the real model comes after the independent reviews, in one test environment that #273 allows (it needs the setting); Q15: the browser journey also covers an ended test and an open dialog (the spec names both); Q16: `ci.py frontend` runs before the browser tests (it installs the browser).

**Recommended:** A, approve. The fifth full pass found nothing else.

Why it matters: implementation starts automatically once you approve. Approval doesn't authorize a
merge.

Review the [spec](spec.md), [plan](plan.md), [contract](contracts/written-caller-endpoint.md) and
[tasks](tasks.md). An independent agent reviewer read the design in passes 1 to 4. It rated the gap
behind Q4 CRITICAL and those behind Q5 to Q9 HIGH. The agent rated them MEDIUM, because the wanted
result was already in the design and only a mechanism, a check or a wording was missing. All of them
are fixed in the design, and the reviewer found nothing left of them. As asked, pass 5 was the
agent's own, so nobody else has read the changes for Q17 yet.

#273 doesn't list the two reviews for #160 yet. Agents can't edit that issue, so please add them.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q18: A` on the pull request. |
| B | Request changes: comment `@copilot Q18: B` and describe them, or name the agent decision to overturn. |
