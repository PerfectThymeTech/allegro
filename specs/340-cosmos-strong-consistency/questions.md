---
feature: 340-cosmos-strong-consistency
gate: clarify
round: 2
status: answered
presentation_id: P340C2
---

# Two decisions for @marvinbuss

Answered by @marvinbuss himself on 2026-12-26: **Q7: A, Q8: A**
([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8088022296)). They replace Copilot's
earlier answer to Q1 and the approval Q6. He chose the answers, and Copilot worded
the comment.

## Answered

## Q7: Recording audit reads

**Answer:** A, by @marvinbuss personally ([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8088022296)). The reads ask for `Strong`, as T004 already does.

**Question:** Should the reads of the recording audit ask Cosmos DB for `Strong` too? This asks Q1 again.

Why it matters: on a `Strong` account the client keeps no session tokens. With
`Session`, a repeated recording deletion could briefly miss its own last step.

**Recommended:** Option A: These reads are rare, so the higher read cost hardly matters, and the change is one header.

| Option | Description |
| --- | --- |
| A | Ask for `Strong`. This is already on the branch (T004). |
| B | Keep `Session` and accept that a repeated deletion can briefly miss its own last step. T004 is then undone. |

## Q8: Approval of the revised design

**Answer:** A, by @marvinbuss personally ([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8088022296)). He approves the design at 300184c, knows that strong reads cost twice the request units, and includes #352 here. This covers no merge without the normal checks and no Azure access.

**Question:** Do you approve the spec, plan and tasks at revision 300184c for implementation, with the evaluation reads from #352 included in this pull request?

Why it matters: the remaining change (T005) can't start without it.

**Recommended:** Option A: Two headers and their test double change, and every management reader then matches the account.

| Option | Description |
| --- | --- |
| A | Approve the design at 300184c and start T005. |
| B | Request changes: say what to change, for example "leave #352 out". |

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/300184c/specs/340-cosmos-strong-consistency/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/300184c/specs/340-cosmos-strong-consistency/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/300184c/specs/340-cosmos-strong-consistency/tasks.md)
at that revision. Approving confirms:

- **The account uses `Strong`.** Copilot also made this decision, in
  [issue #340](https://github.com/PerfectThymeTech/allegro/issues/340#issuecomment-8081960359).
  Strong reads cost twice the request units.
- **#352 is included.** This is new since the last approval. T005 changes two
  reads in `evaluation_store.py` and what `evaluation_double.py` expects. The
  [review triage](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8086108927)
  recommended a separate pull request instead. SC-003 would then stay unmet here
  until that one is merged.
- **Three agent decisions:** run the recording tests with `ci.py test` (Q2), show
  the first failing test with `terraform test` in the module (Q3), and let the
  Terraform failure message say that the applications request Strong reads (Q4).
  These stay decided by Copilot. @marvinbuss approved the design that contains
  them, but they weren't listed for him one by one. Copilot has no objections.

T001 to T004 are already on the branch, built under the earlier approval.
Approving doesn't authorize a merge or any access to Azure.

## Settled

Earlier answers, all given by Copilot under the standing instruction and not by
@marvinbuss personally:

- **Q1: A**, request `Strong` in the recording audit reader
  ([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083331948)). Replaced by Q7.
- **Q5: A**, approval at 1338459
  ([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083565556)). Replaced by Q6.
- **Q6: A**, approval at df71fe6
  ([comment](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083811976)). Replaced by Q8.
