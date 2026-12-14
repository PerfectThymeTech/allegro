---
feature: 118-conversation-records
gate: analyze
round: 1
status: open
---

# Open questions: analyze pass 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: B, Q3: A, Q4: A, Q5: B, Q6: A, Q7: A, Q8: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in ten words or fewer. Only Q8 permits `accept Q8: <reason>`.
Answers resolve findings, not implementation approval. The three earlier
rounds remain in the [specification](spec.md#clarifications).

## Q1: Ends that match no outcome

**Question:** Which outcome should a conversation get if it ends without matching any of the six rules? (I1, HIGH)

Why it matters: FR-009 requires exactly one outcome, but a server time limit
before a community answers need not be an error, a caller departure or a
Routing handover to Goodbye (FR-010, T013, T017).

**Recommended:** Option A: preserve all six rules and avoid counting an unanswered request as resolved or blaming the caller.

| Option | Description |
| --- | --- |
| A | Append `unresolved` as a last resort in FR-010, the model, contract, counts and tests. Keep the actual end reason. |
| B | Keep six outcomes; make `caller_left` the residual category after evaluating `resolved` and document that it can include server ends. |
| Short | Your own resolution (10 words or fewer). |

## Q2: Last model call during a restart

**Question:** What should status guarantee if a replica stops after a second model call inside the one-minute write limit? (I2, HIGH)

Why it matters: a call at second 20 can update local status but not the
durable pair written at second 0. A crash at second 21 loses the newer
value (FR-024–025, SC-006, research R5, T042–045).

**Recommended:** Option A: keep the cost limit and explicitly test both before and after the pending write.

| Option | Description |
| --- | --- |
| A | Specify newest known local or committed pair, trailing flush at the next eligible minute, and recovery of the latest committed pair after restart. Unflushed calls can be lost. Update SC-006 and cross-replica tests. |
| B | Remove the minute cap in FR-024 and SC-010. Submit each completion for immediate asynchronous persistence; expose only committed pairs when healthy. Define restart guarantees at commit, not enqueue. |
| Short | Your own resolution (10 words or fewer). |

## Q3: Short text turns and restart detection

**Question:** How should another replica distinguish running from waiting text if the turn finishes before its next permitted checkpoint and the writer stops? (I3, HIGH)

Why it matters: a stored `running` snapshot can yield a restart error at
30 seconds even though the reply finished at second 2 and the idle timeout
is 120 seconds. The reverse can hide an interrupted turn (FR-004, FR-009,
FR-022, SC-009, research R3, T014–018).

**Recommended:** Option A: make the last committed state the explicit recovery boundary without adding per-turn writes.

| Option | Description |
| --- | --- |
| A | Keep ten-second coalescing. Specify that cross-replica reads and crash recovery use the last committed state; document and test both stale-state cases. A persisted waiting turn still uses its idle deadline. |
| B | Allow immediate asynchronous writes on running/waiting transitions in addition to periodic checkpoints. Account for these writes in FR-004 and SC-003/010 and test visibility after commit. |
| Short | Your own resolution (10 words or fewer). |

## Q4: Write budget across reopens

**Question:** How should the write cost limit count multiple closes and reopens of one text id? (I4, HIGH)

Why it matters: two short intervals can require two final writes and a
resume even when their combined length is under ten seconds. SC-010
budgets one final for the entire id (FR-004, FR-009, T036).

**Recommended:** Option A: count each actual close and keep the original start and one stored record.

| Option | Description |
| --- | --- |
| A | Amend SC-010 to allow one create, one resume per reopen, one final per active interval and one checkpoint per ten seconds of active length. Include one pending waiting-state snapshot per interval if needed and any Q3 exceptions. Report retries separately. |
| B | Keep one final write per id by deriving idle/restart ends only on reads and resume. Persist goodbye as terminal. Revise FR-004/014, the sweep and tests for virtual ends that do not refresh TTL. |
| Short | Your own resolution (10 words or fewer). |

## Q5: Write throughput

**Question:** Which traffic profile and replica scope should the 20 writes per second limit cover? (A1, HIGH)

Why it matters: 100 simultaneous starts generate 100 creates, and two
workers each allowed 20 writes/s can collectively exceed 20. Concurrency
alone does not bound turnover or guarantee no healthy drops (SC-003/008,
plan write path, T036).

**Recommended:** Option A: measure the whole service against a reproducible load and test bursts separately.

| Option | Description |
| --- | --- |
| A | Test 100 concurrent sessions across two replicas, replacing two sessions/s, counting all record writes across replicas in rolling seconds, maximum 20/s. Also test 100 simultaneous starts and ends with zero healthy drops and drain within 20 s; report burst rate separately. Align pacing and quickstart with Q3/Q4. |
| B | Keep a hard combined 20/s including bursts. Allocate pacing across the configured maximum replicas; specify bounded supported turnover, queue delay and overload behavior in SC-003/008 and test scale changes. |
| Short | Your own resolution (10 words or fewer). |

## Q6: Measuring added latency

**Question:** What pass threshold should CI use for “no measurable increase” in turn and frame latency? (A2, HIGH)

Why it matters: the quickstart compares repeated disabled baselines but
gives T036 no rule for distinguishing a regression from noise (SC-003).

**Recommended:** Option A: use paired, identical workloads and explicit tolerances for each path.

| Option | Description |
| --- | --- |
| A | For five paired runs per mode at the agreed load, require median paired p95 increase ≤1 ms per turn and ≤0.1 ms per frame versus disabled. Record dispersion; fail if the fixture cannot resolve these bounds. |
| B | Use a relative limit: median paired p95 increase ≤1% for each path over five runs. Report absolute deltas and baseline spread too. |
| Short | Your own resolution (10 words or fewer). |

## Q7: Filters after truncation

**Question:** Should a filter still match an agent, community, tool or revision whose only evidence was dropped from the record? (A3, HIGH)

Why it matters: the 256-row, 32 KiB and eight-revision bounds can hide a
match from lists and aggregates even though total counts remain correct
(FR-002, FR-008, FR-017, FR-020, research R4, T025).

**Recommended:** Option A: keep the hard limits and make the extent of filtered results visible to consumers.

| Option | Description |
| --- | --- |
| A | Match retained metadata only. Document visited-position and retained-revision semantics; add a possible-incompleteness indicator to filtered list and aggregate responses when truncation could hide matches. Test omissions and exact unfiltered totals. |
| B | Require exact membership beyond truncation. Design a separate runtime-only membership index with matching expiry, update the write and storage budgets and test consistency on reopen and deletion. |
| Short | Your own resolution (10 words or fewer). |

## Q8: Continuation without a retained record

**Question:** What should happen when a valid text continuation has history but no retained record? (U1, MEDIUM)

Why it matters: a post-goodbye turn can refresh history but not the record.
After expiry the runtime cannot distinguish that case from a dropped create
or pre-rollout history without extra state (FR-001, FR-014, T014, T019).

**Recommended:** Option A: avoid recreating expired data or silently reversing the goodbye decision.

| Option | Description |
| --- | --- |
| A | For a confirmed missing record on continuation, keep the conversation working and count a missing-record metric only. Distinguish a pending create from absence; test expiry and rollout. Do not backfill from history. |
| B | Start a fresh partial record at the continuation, marked truncated. Explicitly limit the goodbye rule to retained records and update FR-001, model and tests. |
| C | Accept the unspecified case as a known risk with `accept Q8: <reason>`. |
| Short | Your own resolution (10 words or fewer). |
