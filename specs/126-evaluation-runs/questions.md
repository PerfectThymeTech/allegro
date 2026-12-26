---
feature: 126-evaluation-runs
gate: clarify
round: 1
status: answered
presentation_id: P126-1
---

# Open questions: clarify round 1

**Presentation ID: P126-1**

All five questions are answered. They could be answered in one pull request comment that starts with
`@copilot`, for example:

`@copilot P126-1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`

You can also answer only some of them; the others stay open. Write `defer Qn: <reason>` to put
off a question with little impact.

The [assumptions in the spec](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#assumptions) hold unless you object.

```json
{"gate": "clarify", "revision": "02e9dcf", "presentation_id": "P126-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```

## Ready

None. The questions as they were asked:

## Q1: Origin

**Question:** How do the conversations of a run get the origin `quality_run`? (FR-016)

Why it matters: The issue says that the runtime marks them, but a permit for a text conversation can't say that it belongs to a run. #182 therefore records every conversation as `console_test`, and the Overview would count runs as conversations of people.

**Recommended:** Option A: The issue already decided that runs carry this origin, and the permit is the only part that the runtime can trust. It goes beyond the two shared files named in the issue: the permit changes in both apps.

| Option | Description |
| --- | --- |
| A | Add the origin and the run to the signed permit, in both apps. This part is built after #182 is merged; the rest can start before |
| B | Leave the runtime alone. A separate issue adds the origin, and must be done before runs are switched on |
| C | Wait with all of #126 until #182 is merged |

Depends on: none. Covers: [FR-016](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#functional-requirements).
Scope: FR-016; the start permit in both apps. Premises: Text permits have no origin at 2f9e823; PR #182 fixes the origin to console_test at f5f116c.
Consequences: A changes a signed contract, so the runtime must be deployed before the management app. This PR can't be merged before #182. With B the numbers on the Overview are wrong until the other issue is done.

## Q2: Cases for voice only

**Question:** What happens when a chosen dataset version contains cases that are for voice only? (FR-017)

Why it matters: Datasets can mix voice and text cases, but voice comes later (#318, #156). A result over fewer cases than expected can look better than it is.

**Recommended:** Option A: The issue asks for one item per case, and a refusal can't be mistaken for a complete result. Cases for voice and text run as text in every option.

| Option | Description |
| --- | --- |
| A | Refuse the run with a fixed code. Nothing is queued |
| B | Run the text cases and show how many were skipped |
| C | Run the voice cases as text |

Depends on: none. Covers: [FR-017](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#functional-requirements).
Scope: FR-017; choice of cases when a run starts. Premises: A dataset version can mix channels; Only text cases can run in #126.
Consequences: With A a mixed dataset can't be used until voice cases can run, unless someone saves a version with text cases only. With B the status needs a number for skipped cases.

## Q3: New revision during a run

**Question:** What happens to a run when someone publishes another revision while it waits or runs? (FR-018)

Why it matters: The runtime always uses the live revision, so later conversations would test something else than the revision recorded for the run. The release gate (#169) needs a result for one revision.

**Recommended:** Option A: Every result then belongs to exactly one revision. The editor can start the run again on the new one.

| Option | Description |
| --- | --- |
| A | Stop the run: running items end after their current turn, the rest are cancelled, and the run shows that the revision changed |
| B | Go on, record the revision for each item and mark the run as mixed |
| C | Refuse to publish while a run waits or runs |

Depends on: none. Covers: [FR-018](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#functional-requirements).
Scope: FR-018; runs that wait or run when a revision is published. Premises: The runtime pins the live revision for every text turn; Older revisions are out of scope (#347).
Consequences: With A publishing also stops the runs that still wait, because they recorded the old revision. C would let a test run block an urgent fix.

## Q4: Longest wait for a slot

**Question:** How long may the active run wait for a free slot when none of its items can start? (FR-005)

Why it matters: The issue says that items wait and try again, but gives no end. A run that never ends blocks the five behind it, and the constitution requires a limit for retries.

**Recommended:** Option A: An hour is enough for busy test hours, and a runtime that is stuck still doesn't block the queue for a day.

| Option | Description |
| --- | --- |
| A | 60 minutes without any item starting. Then the run stops, shows why, and the rest are cancelled, not failed |
| B | 15 minutes, with the same result |
| C | No limit: it waits until someone cancels it (needs an exception from the constitution) |
| Short | Another time (5 words at most) |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#functional-requirements).
Scope: FR-005; waiting before an item starts. Premises: The 10 minutes per item start with its first accepted turn; Constitution VI requires bounded queues and retries.
Consequences: Waiting between two turns counts towards the 10 minutes of the item in every option. A shorter limit stops runs earlier on busy days.

## Q5: Keeping runs and answers

**Question:** How long are runs, their answers and the name and ID of the person who started them kept? (FR-019)

Why it matters: The storage for them deletes nothing by itself today, so they would stay forever, also after the person has left. An expiry needs a Terraform change, which the issue leaves out.

**Recommended:** Option A: Runs are off in every environment, so nothing is stored until #273. It already sets the expiry for the audit records of #119.

| Option | Description |
| --- | --- |
| A | No expiry in #126. #273 must set one before runs are switched on |
| B | Delete them 90 days after the run ended. This adds a Terraform change to #126 |
| C | Keep only the ID, not the name, and set the expiry in #273 |

Depends on: none. Covers: [FR-019](https://github.com/PerfectThymeTech/allegro/blob/02e9dcf/specs/126-evaluation-runs/spec.md#functional-requirements).
Scope: FR-019; runs, items and answers in the evaluation storage. Premises: The evaluation-records container has no expiry at 2f9e823; The feature is off in every environment.
Consequences: With A, #273 needs one more point: an expiry for runs. The privacy review stays a separate decision when you approve the plan.

## Blocked

None.

## Settled

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8085955440) on 2026-12-26. They aren't personal decisions of @marvinbuss.

| Question | Answer | Details from the comment |
| --- | --- | --- |
| Q1 | A | One optional field `origin` in the text permit of both apps, `quality_run` as its only value, absent in every other permit. No run ID: the item stores the ID of its conversation. After #182 |
| Q2 | A | Refuse with a fixed code and name the dataset version |
| Q3 | A | Check the live revision before each item and each turn. No hook in publishing |
| Q4 | A | 60 minutes without any item starting, as a constant |
| Q5 | A | No expiry and no Terraform here. #273 sets one before runs are switched on |

Small gaps that the scan after this round found, settled as agent decisions:

| Question | Decision | Reason |
| --- | --- | --- |
| Q6: the runtime can't be reached or isn't ready | Wait and try again, as when it is full | No conversation has started, and a restart of the runtime would otherwise fail a whole run |
| Q7: another revision goes live during the last turn | Check the revision again before the item counts as finished | Every finished item then belongs to the recorded revision |
| Q8: audit records of a cancelled run | One for the start and one for the end, a cancel or a finish | One rule for every run, and no record says the same thing twice |

Findings of the first analyze pass, settled as agent decisions:

| Question | Decision | Reason |
| --- | --- | --- |
| Q9: F1 to F5, unclear or wrong references in plan, tasks and quickstart | Correct them: criteria, phase names, file names, how permits are made, and the diagram | The documents must agree, and constitution III asks for a diagram |
| Q10: F6, cancelling a run that already stopped | Nothing changes | Its running items already end after their current turn |
| Q11: F7 to F9, checks and failures while a run is going on | Check before every attempt to send a turn. If the run can't be stored, send nothing until it is. Of the gateway's own errors, only a 503 means try again | No turn may start after a cancel, on an unknown state or twice |
