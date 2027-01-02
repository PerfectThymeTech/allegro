---
feature: 721-move-version-stages
gate: analyze
round: 2
status: answered
presentation_id: A721-1
---

# Open questions: analyze round 2

Answer in one pull request comment. To accept every recommendation:
`@copilot A721-1 Q11: yes, Q12: yes, Q13: yes, Q14: yes, Q15: yes`. To choose yourself, write for
example `Q13: B`. Questions you leave out stay open, and a short answer of up to ten words is fine too.

Two checks of the design, one of them by a separate agent, found eleven points that are CRITICAL or
HIGH. I may not decide findings of this severity myself. **This isn't the approval yet.** It comes as a
question of its own once your answers are in the plan and a fresh check finds nothing more.

The separate agent also rated the new workflow file in this pull request as CRITICAL, because Principle
XIII wants changes of `.github/` in their own one. I don't count it: `docs/process.md` allows it for a feature
that is about such a file, and the issue asks for it. Say so if you see it differently.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/plan.md), [tasks](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/tasks.md),
[contract](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/contracts/move-version.md) and the [review of the two accesses](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/research.md#independent-review-of-the-two-accesses) at `329e145e`.
The first round is in the [version before](https://github.com/PerfectThymeTech/allegro/blob/71650891/specs/721-move-version-stages/questions.md).

### Analysis scan

```json
{"revision": "commit:329e145e98a9c987a57961fa740a97a50b56246c", "pass": 2, "finding_ids": ["C2", "A1", "H6", "H7", "H1", "H2", "H3", "H4", "H5", "H8", "H9"]}
```

### Presentation

```json
{"gate": "analyze", "revision": "commit:329e145e98a9c987a57961fa740a97a50b56246c", "presentation_id": "A721-1", "ready_ids": ["Q11", "Q12", "Q13", "Q14", "Q15"], "prior_ids": ["C721-1"]}
```

## Ready

## Q11: A wrong setting

**Question:** Should a wrong value of the setting that switches the workflow's access on stop the start of the console? (C2, CRITICAL)

Why it matters: the plan doesn't say what happens, and the constitution wants proof that a wrong setting changes nothing that works today.

**Recommended:** Option A: the console's other settings work the same way, and a mistake is noticed at once.

| Option | Description |
| --- | --- |
| A | Yes. Terraform refuses a wrong value before that. The new revision doesn't start, and the running one should stay. T001 tests the refused start. |
| B | No. The console starts without the access for the workflow and logs a warning. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [C2, CRITICAL](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/plan.md#design), [FR-013](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Only `CALLER_VERSION_MOVE`. Without the setting nothing changes in either option. That the running revision stays is how Container Apps works; no test here proves it.

## Q12: Your review of security and privacy

**Question:** Should your own review of security and privacy, which the constitution wants before the approval, be deferred to #297? (A1, CRITICAL)

Why it matters: the feature changes who may do what. An agent has reviewed the two accesses, but the plan doesn't name the review that the owner owes.

**Recommended:** Option A: nothing is switched on by this pull request, and the constitution allows it for such a part.

| Option | Description |
| --- | --- |
| A | Yes, with you as owner. The plan says so, and your later approval confirms it. Due then: an agent's review of the finished code before a stage is switched on in `int`, and a review by another person before other people, real callers or another stage. |
| B | No. You review the design before the approval and write the result in a comment here. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [A1, CRITICAL](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/plan.md#constitution-check), [FR-013](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Tests before the merge still show that nothing is on without the setting, also after going back. The reviews of this pull request are never deferred.

## Q13: An unconfirmed detail of GitHub's sign-in

**Question:** Is it enough to confirm in the runbook, before a stage is switched on, that GitHub names the workflow file in its sign-in? (H6, HIGH)

Why it matters: the rule that keeps other workflows out needs this detail (`job_workflow_ref`). GitHub documents it only for reusable workflows. Without it every sign-in fails, and the design of the access has to change.

**Recommended:** Option A: if it is missing, nobody gets in. PyPI compares the same detail for ordinary workflows, which speaks for it.

| Option | Description |
| --- | --- |
| A | Yes. The runbook has the step already: a job on `main` shows only the three details, never the token. |
| B | No. Somebody runs such a job on `main` before the approval, in a small pull request of its own. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [H6, HIGH](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/research.md#d2--entra-decides-which-workflow-may-sign-in), also F3 of the review, [FR-012](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: With A, a wrong assumption is noticed only after the merge, and a stage then can't be switched on until the access is designed again.

## Q14: When a move counts as live

**Question:** Should the last check of a run also fail if something that the version uses is missing in the target by then? (H7, HIGH)

Why it matters: the check leaves missing parts out before it compares. So it could find no change although the target doesn't have everything.

**Recommended:** Option A: a run then never reports success for an incomplete version.

| Option | Description |
| --- | --- |
| A | Yes. A run succeeds only if the check finds no change and nothing missing. Contract and T005 say so. |
| B | No. No change is enough, as the contract says today. |
| Short | Provide a different short answer (10 words) |

Depends on: none. Covers: [H7, HIGH](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/contracts/move-version.md#workflow), [FR-008](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md#functional-requirements).
Scope, premises and consequences: Only the check after a publish. With A, the sentence of the failed run still says whether the version is live.

## Q15: Gaps in the tasks

**Question:** Should I correct these seven gaps in the tasks before the approval? (H1 to H5, H8 and H9, all HIGH)

Why it matters: some tasks would fail the checks at their own push, and some behavior would have no test.

**Recommended:** Option A: after the approval, each change of a task needs a new approval.

| Option | Description |
| --- | --- |
| A | Yes, all seven as listed below. The seven tasks and their order stay. |
| B | Only H1, H2, H3 and H5, which are about files. The tests of H4, H8 and H9 stay out. |
| Short | Provide a different short answer (10 words) |

- **H1**, T001 and T006: the test that compares the console's settings with Terraform lists the new setting as unknown to Terraform in T001, and as known from T006 on.
- **H2**, T001 and T002: `composition.py` belongs to T002, because its routes come only there.
- **H3**, T002 and T003: `run` in `services/drafts.py` belongs to T002, because the check uses it. T003 adds it to the stored version.
- **H4**, T006: a test shows that the identity script reads `version_move` from the file of the stage. My trial read it from the wrong place.
- **H5**, T006: the stand-in for Azure in the script's tests, `FakeAz.ps1`, learns to keep roles.
- **H8**, T005: a test shows that the publish doesn't run after a refused or expired approval.
- **H9**, T003: a test shows that an older console can read live again after the recovery that the plan describes.

Depends on: none. Covers: [H1 to H5, H8 and H9, HIGH](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/tasks.md), [SC-003, SC-004](https://github.com/PerfectThymeTech/allegro/blob/329e145e98a9c987a57961fa740a97a50b56246c/specs/721-move-version-stages/spec.md#measurable-outcomes).
Scope, premises and consequences: Only tasks and the quickstart change, no product code. The trial has 499 of 500 lines with the corrections of H4 and Q14 in it.

## Blocked

None.

## Settled

None from this check. Q1 to Q5 are answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561), and Q6 to Q10
are agent decisions in the [ledger](gates.md#history).

## Answers

Q11 to Q15: A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312221750), which also approves the design
if the fresh check finds nothing above MEDIUM, and raises the limit to 580 lines.
