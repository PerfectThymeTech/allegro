---
feature: 632-stale-queue-runs
gate: clarify
round: 1
status: answered
presentation_id: P632-1
---

# Open questions: clarify round 1

Presentation ID: **P632-1**

Answer on the pull request with one comment that starts with `@copilot`. To accept
all three recommendations:

`@copilot P632-1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q1: B`. Here `yes` always means the
recommendation, option A, also for Q3. Questions you leave out stay open. These answers
don't approve the implementation; that is a separate question after the plan.

## Ready

## Q1: Rule from issue 226

**Question:** May old runs of the merge queue be stopped although FR-009 of spec 226 forbids it, and if so, from where?

Why it matters: You approved that rule: runs of merge groups are never cancelled, and the test workflow must not be able to cancel runs. Issue 632 needs the opposite for old groups. Runs in the queue use the `ci.yml` that contains the pull request's changes, so with option B a pull request could change what gets stopped.

**Recommended:** Option A: It solves the problem and keeps half of the old rule: the tests themselves still can't cancel anything. The price is one more small workflow file, which works only once it is on `main`.

| Option | Description |
| --- | --- |
| A | Yes, from a separate small workflow. It always uses the version on `main` and never runs code of the pull request. |
| B | Yes, from a job of its own in `ci.yml`, as the issue suggests. No extra file, but the test workflow gets the permission to cancel runs. |
| C | No. The rule stays, and only the longer waiting time helps. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 to FR-005 in the [spec](spec.md) and FR-009 of [spec 226](../226-ci-delivery-latency/spec.md).

## Q2: Waiting time in the repository

**Question:** Should this pull request also change the waiting time from 60 to 180 minutes in the checked-in ruleset and the setup guide?

Why it matters: The queue has used 180 minutes since 14:09 UTC, but `tooling/repo/rulesets/main.json` and `docs/setup.md` still say 60. The next run of `setup-repo.sh` would bring the 60 minutes back. Your comment leaves open when this is changed.

**Recommended:** Option A: It is a small change and removes this trap at once. An update of the harness could still bring 60 back, so the Allegro note in the guide will say why it is 180.

| Option | Description |
| --- | --- |
| A | Yes, change both files here. |
| B | No, both stay at 60 until the harness changes them. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-008 in the [spec](spec.md).

## Q3: Pull requests that left the queue

**Question:** Should the runs of a pull request that left the queue, and so has no newer run, stop too?

Why it matters: On 30 December, 23 runs in the queue were cancelled. For 16 of them, a newer run of the same pull request had started, so the rule of the issue would have stopped them. The other 7 had none at that time.

**Recommended:** Option A: It is what the issue asks for, covers most cases, and needs only a simple proof that a run is old. You would still stop the rest by hand. If you choose C in Q1, this question doesn't matter.

| Option | Description |
| --- | --- |
| A | No, only when a newer run of the same pull request starts. |
| B | Yes, each new run in the queue also stops the runs of groups that no longer exist. This covers nearly all cases, but a mistake could stop a present group. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007 in the [spec](spec.md).

## Blocked

None.

## Settled

@marvinbuss answered all three questions in [one comment](https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8228756481), for the presentation P632-1:

- Q1: A. The new spec replaces FR-009 of spec 226 only for old runs of the merge queue;
  spec 226 stays unchanged.
- Q2: A.
- Q3: A.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:28453fc5b38ec81fd7868ef27e53a6e7cb40d78d",
  "presentation_id": "P632-1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "632-stale-queue-runs",
   "id": "Q1",
   "question": "May old runs of the merge queue be stopped although FR-009 of spec 226 forbids it, and if so, from where?",
   "decision": "replace FR-009 of spec 226 for old queue runs",
   "scope": "Runs of Foundation CI in the merge queue",
   "premises": [
    "FR-009 of spec 226 says never displace merge groups and that Foundation CI must not gain cancellation authority",
    "Issue 632 asks to stop them and suggests a job in ci.yml"
   ],
   "consequences": "Decides whether point 1 of the issue is built and where the permission lives",
   "prerequisites": [],
   "options": {
    "A": "Yes, from a separate small workflow. It always uses the version on `main` and never runs code of the pull request.",
    "B": "Yes, from a job of its own in `ci.yml`, as the issue suggests. No extra file, but the test workflow gets the permission to cancel runs.",
    "C": "No. The rule stays, and only the longer waiting time helps.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It solves the problem and keeps half of the old rule: the tests themselves still can't cancel anything. The price is one more small workflow file, which works only once it is on `main`.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/28453fc5b38ec81fd7868ef27e53a6e7cb40d78d/specs/632-stale-queue-runs/spec.md#functional-requirements",
    "https://github.com/PerfectThymeTech/allegro/blob/28453fc5b38ec81fd7868ef27e53a6e7cb40d78d/specs/226-ci-delivery-latency/spec.md"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:28453fc5b38ec81fd7868ef27e53a6e7cb40d78d",
    "presentation_id": "P632-1",
    "status": "ready"
   }
  },
  {
   "feature": "632-stale-queue-runs",
   "id": "Q2",
   "question": "Should this pull request also change the waiting time from 60 to 180 minutes in the checked-in ruleset and the setup guide?",
   "decision": "waiting time in checked-in ruleset",
   "scope": "tooling/repo/rulesets/main.json and docs/setup.md",
   "premises": [
    "The live value is 180 and the files say 60"
   ],
   "consequences": "Running setup-repo.sh again would bring 60 back",
   "prerequisites": [],
   "options": {
    "A": "Yes, change both files here.",
    "B": "No, both stay at 60 until the harness changes them.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is a small change and removes this trap at once. An update of the harness could still bring 60 back, so the Allegro note in the guide will say why it is 180.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/28453fc5b38ec81fd7868ef27e53a6e7cb40d78d/specs/632-stale-queue-runs/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:28453fc5b38ec81fd7868ef27e53a6e7cb40d78d",
    "presentation_id": "P632-1",
    "status": "ready"
   }
  },
  {
   "feature": "632-stale-queue-runs",
   "id": "Q3",
   "question": "Should the runs of a pull request that left the queue, and so has no newer run, stop too?",
   "decision": "runs without a newer run",
   "scope": "Runs of Foundation CI whose pull request left the queue",
   "premises": [
    "7 of 23 cancelled runs on 30 December had no newer run while they ran"
   ],
   "consequences": "Such runs go on until they end or somebody stops them",
   "prerequisites": [],
   "options": {
    "A": "No, only when a newer run of the same pull request starts.",
    "B": "Yes, each new run in the queue also stops the runs of groups that no longer exist. This covers nearly all cases, but a mistake could stop a present group.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is what the issue asks for, covers most cases, and needs only a simple proof that a run is old. You would still stop the rest by hand. If you choose C in Q1, this question doesn't matter.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/28453fc5b38ec81fd7868ef27e53a6e7cb40d78d/specs/632-stale-queue-runs/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:28453fc5b38ec81fd7868ef27e53a6e7cb40d78d",
    "presentation_id": "P632-1",
    "status": "ready"
   }
  }
 ]
}
```
