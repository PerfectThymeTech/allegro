---
feature: 126-evaluation-runs
gate: analyze
round: 2
status: answered
presentation_id: P126-2
---

# Open questions: implementation approval

**Presentation ID: P126-2**

Answered on 2026-12-26. Nothing is open.

## Q12: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `c5a2f7a` for implementation, and defer the independent privacy and security reviews to #273? Approving also confirms these decisions that Copilot made under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685): Q1: a signed field `origin` marks conversations of a run (the runtime can trust only the permit); Q2: a dataset version with cases for voice only is refused (no result over fewer cases than expected); Q3: a run stops when another revision goes live (each result belongs to one revision); Q4: a run stops after 60 minutes in which no item could start (it must not block the queue); Q5: no expiry here, #273 sets one before switching on (nothing is stored until then); Q6: a runtime that can't be reached or isn't ready counts as full (no conversation has started); Q7: the revision is checked again before an item counts as finished (same reason as Q3); Q8: one audit record for the start and one for the end of a run (one rule for every run); Q9: corrected references in the plan and tasks, and the engine in the architecture diagram (constitution III asks for it); Q10: cancelling a run that already stopped changes nothing (its items already end); Q11: checks before every attempt to send a turn, nothing is sent while the run can't be stored, and of the gateway's own errors only a 503 means try again (no turn starts after a cancel or twice).

Why it matters: runs store the name and ID of the person who started them and the assistant's answers, and the management app signs permits for callers that aren't people. Until both reviews are recorded in #273, nobody may switch this on, grant access to `evaluation-records` or store data there. Implementation starts automatically once you approve; the part with the permit waits until #182 is on `main`.

**Recommended:** Option A: it stays off in every environment, stores nothing there and can be undone. Both reviews must be done before it is switched on.

| Option | Description |
| --- | --- |
| A | Approve the spec, plan and tasks, and defer both reviews to #273 |
| B | Reviews first: implementation waits for independent reviewers |
| C | Request changes (describe them, or name a decision to overturn) |

**Answer:** A, by @marvinbuss personally on 2026-12-26 ([comment](https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8088028832)).

- He approves the spec, plan and tasks at `c5a2f7a` for implementation. This covers neither merging
  nor switching anything on.
- He defers two independent reviews to #273. **Privacy**: runs store the starter's name and ID and
  the assistant's answers, with no expiry yet. **Security**: the management app signs start permits
  for automated callers. He names reviewers other than himself later.
- Until both are recorded there, nobody may set `CALLER_EVALUATION_STORAGE`, grant access to
  `evaluation-records` or store data there.
- He confirms the answers to Q1 to Q5 as his own.

Q6 to Q11 stay decisions by Copilot. He approved the design that contains them, but they weren't
listed for him one by one. Copilot read them and has no objections.

Settled before: [clarify round 1 and the decisions Q6 to Q11](https://github.com/PerfectThymeTech/allegro/blob/c5a2f7a/specs/126-evaluation-runs/questions.md#settled).
