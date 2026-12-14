---
feature: 118-conversation-records
gate: analyze
round: 2
status: open
---

# Open questions: analyze pass 2

The [eight pass 1 decisions](spec.md#clarifications) are recorded.
Answer on [PR #182](https://github.com/PerfectThymeTech/allegro/pull/182)
in one comment starting with `@copilot`, for example
`@copilot Q1: A, Q2: B, Q3: A`, or answer in a live session.
All three need a resolution. Answers are not implementation approval.

## Q1: Text traffic inside the shared write budget

**Question:** Which channel mix and text turn cadence must fit the combined 20 writes per rolling second? (A4, HIGH)

Why it matters: the throughput issue **reappeared after remediation** of
pass 1 Q5 because Q3 adds two writes per waiting/running cycle. Consider
50 voice and 50 text sessions, each lasting 50 s, replacing one of each
per second. Evenly staggered, that means two creates, two finals and four
voice checkpoints (at 10, 20, 30 and 40 s) per second. With short text
turns, seven cycles per text session add 14 writes/s: **22/s** before
retries. A bounded queue cannot absorb a sustained excess of two/s.
This is a demand calculation, not a benchmark (FR-004, SC-003/008/010,
[load matrix](quickstart.md), T036).

**Recommended:** Option A: preserve immediate transitions and the shared cap with a reproducible workload that leaves headroom.

| Option | Description |
| --- | --- |
| A | Qualify the above mix balanced across both replicas, with four waiting/running cycles per text session and a final goodbye (16 writes/s nominal). Keep the rolling 20/s cap including retries, zero healthy drops and separate burst tests. Explicitly classify seven cycles as an additional overload test of bounded loss and caller isolation, not a passing steady run. Update SC-003/008, plan and T036. |
| B | Require seven cycles in steady state with zero drops. Explicitly revise SC-003 and pacing to 24/s combined, retaining all transition writes and the separate burst tests. |
| Short | Your own resolution (10 words or fewer). |

## Q2: Pending creation on another replica

**Question:** What should the worker do when it cannot prove a continuation's record is missing within its bounded retry window? (A5, HIGH)

Why it matters: replica B can load text history while A's record create is
still queued or not yet visible under session consistency. B cannot inspect
A's queue. A miss is not proof of expiry, a lost create or pre-rollout
history (FR-001/026/027, [R2–R3](research.md), T014/T018/T033). Both
options keep chat independent, never backfill and use only the missing
metric for confirmed absence.

**Recommended:** Option A: keep reconciliation bounded without reporting an uncertain loss as confirmed absence.

| Option | Description |
| --- | --- |
| A | In R3 and T014/T018, order behind known pending creates and recheck an initial miss off-path within the existing bounds. Apply the turn if found. Require positive evidence for absence (e.g. observed expiry); otherwise count an unresolved drop at deadline, never a missing record. Make unresolved cases fail healthy qualification, and test them separately under failure. |
| B | Require definitive classification across replicas. Add a runtime-only shared creation receipt with bounded lifetime and explicit completion/failure, and revise the design, privacy, expiry, write budgets and race tests before approval. |
| Short | Your own resolution (10 words or fewer). |

## Q3: Liveness under queue delay

**Question:** How should the writer keep queue delay from making a healthy running session look restarted? (I5, HIGH)

Why it matters: after evidence at second 0, a checkpoint due at 10 can
wait 20 s in the queue and take 2 s to write. At 30 a read or sweep can
already report `runtime_restart/error` before the update commits at 32.
The [plan](plan.md#write-path) bounds individual writes but not this gap
(FR-022/026, SC-009, T016/T039).

**Recommended:** Option A: keep the 30-second restart rule and make liveness a scheduling deadline under the qualified healthy load.

| Option | Description |
| --- | --- |
| A | Prioritize pending liveness updates by expiry. Under healthy load, require the next evidence to be visible before the prior deadline, allowing for dispatch, commit and propagation. Test read/sweep races under pressure in T016/T036/T039. Keep the general 20 s drain and rate cap; fail qualification on a missed deadline. |
| B | Keep queue scheduling but explicitly extend the running restart threshold to 40 s in FR-009/022, SC-009 and all lifecycle tests, allowing margin beyond 32 s. Keep waiting text on its idle deadline. |
| Short | Your own resolution (10 words or fewer). |
