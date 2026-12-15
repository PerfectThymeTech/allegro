---
feature: 122-test-voice-recordings
gate: analyze
round: 1
status: open
---

# Open questions: analyze pass 1

Reply on [PR #194](https://github.com/PerfectThymeTech/allegro/pull/194)
in one comment, for example `@copilot Q1: A, Q2: A, Q3: A`, or answer in a
live session. Both clarification rounds remain in [the spec](spec.md#clarifications).
These answers select corrections, **not** implementation approval.

## Q1: Playback into silence

**Question:** What should the two-second playback target measure when the chosen track is silent at the requested time? (A1, HIGH)

Why it matters: SC-003 says the tester hears audio within two seconds at
any offset, but FR-005 preserves muted intervals that may last longer, and
the [live check](quickstart.md) only samples audible positions. Skipping
silence would break the shared clock.

**Recommended:** Option A: test playback startup everywhere and retain an
audible check where the source is audible. A fast HTTP response alone
doesn't prove either.

| Option | Description |
| --- | --- |
| A | Define SC-003 as first rendered sample within 2 s at any valid offset, plus audible output within 2 s for audible starts. Add silent and audible cases to the guide and T031/T045. |
| B | Limit the SC-003 timing target to audible starts. Verify silent intervals separately for exact timing and duration in T028/T045. |
| Short | Your own resolution (10 words or fewer). |

## Q2: Deleting a recording while it is being written

**Question:** Should the owner be able to delete an individual recording while capture is still in progress? (I1, HIGH)

Why it matters: FR-016 allows owner deletion and the [data model](data-model.md)
describes deleting an open object, but the [API](contracts/management.md)
returns not found for open objects. A recording ID exists before the first
frame creates the object.

**Recommended:** Option A: limit individual deletion to finalized recordings,
including failed and incomplete ones. This avoids promising erasure while
an initial upload might still arrive.

| Option | Description |
| --- | --- |
| A | Clarify FR-016, the data model and T032/T034: stop and finalize first. Individual requests during capture get the same audited 404 as missing objects. |
| B | Allow immediate owner deletion. Add writer cancellation and suppression of late creates to the plan and contracts; test deletion before first upload and during append, without ending the call. |
| Short | Your own resolution (10 words or fewer). |

## Q3: Finishing large run deletions

**Question:** How should the run-owner operation finish when checking all recordings takes longer than one request? (U1, HIGH)

Why it matters: the [plan](plan.md#operations-and-limits) caps deletion at
30 seconds. The [API](contracts/management.md#deletion-and-audit) checks the
entire run before removing anything. An unbounded run can time out on every
retry without deleting a single recording (FR-022, SC-005).

**Recommended:** Option A: keep one logical, audited operation and make
progress across bounded batches without assuming a maximum run size in
#156 or #167.

| Option | Description |
| --- | --- |
| A | Update the plan, API, data model and T032/T034 for durable progress on a drained run. Return empty 202 while pending, resume the same operation on retry, and return 204 only after verified erasure. Test timeouts in both verification and deletion. |
| B | Agree a maximum run size with #156/#167, enforce it at issuance, and qualify the synchronous deadline against that maximum. Add boundary and over-limit tests. |
| Short | Your own resolution (10 words or fewer). |
