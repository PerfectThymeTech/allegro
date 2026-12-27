---
feature: 169-quality-page
gate: clarify
round: 1
status: answered
presentation_id: P169-C1
---

# Open questions: clarify round 1

Four decisions about runs on a draft need a person. Answer in one pull request comment that starts with `@copilot`, for example:

`@copilot P169-C1 Q1: A, Q2: yes, Q3: A, Q4: B`

`Q2: yes` or `Q2: recommended` accepts the recommendation. You can also write a different answer of at most five words. Questions you leave out stay open. In a live agent session, answer in chat.

Presentation **P169-C1**, for the spec at [`bd348ff`](https://github.com/PerfectThymeTech/allegro/blob/bd348ff6f2d20876d2b95c0fb035a5d2664543bc/specs/169-quality-page/spec.md):

```json
{"gate": "clarify", "revision": "commit:bd348ff6f2d20876d2b95c0fb035a5d2664543bc", "presentation_id": "P169-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: Who sees a draft's result

**Question:** Who can see the result and the conversations of a run on a draft, and cancel that run? (FR-013, FR-017, FR-019)

Why it matters: The issue lets testers read results. But in the Test Lab a draft is only for its owner, and testers don't even learn that one exists (#347). The transcripts show what an unpublished draft says.

**Recommended:** Option A: a draft stays with its owner everywhere, as in the Test Lab. The downside: a colleague who should approve the draft (#355) can't look at its result here.

| Option | Description |
| --- | --- |
| A | Only the owner of the draft. Everyone else, testers included, sees the result of the live version |
| B | All editors can see it and cancel. Testers see only the live version |
| C | All editors and testers can see it, and all editors can cancel |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-013, FR-017, FR-019](spec.md#functional-requirements).
Scope, premises and consequences: Runs on a draft. The server enforces it, also in the Judges page's list of stored conversations. Results of the live version stay readable for editors and testers, and every editor can cancel those runs.

## Q2: Runs at the same time

**Question:** May a Quality run wait or go on while there is another run with callers, for example from the Simulated callers page or on a colleague's draft? (FR-008)

Why it matters: The issue refuses a second run only for the same draft or version. But #167 allows just one run with callers at a time for everyone, and its page shows the newest one as Latest run. With that rule, one long run blocks every colleague.

**Recommended:** Option A: this is what the issue asks for, and the existing queue already puts runs one after the other. The Simulated callers page then has to tell its own runs from Quality runs.

| Option | Description |
| --- | --- |
| A | Yes. Only a second Quality run for the same draft or version is refused; others wait in the queue. The Simulated callers page keeps showing only its own runs |
| B | No. Only one run with callers at a time for everyone, and the page says that another one is going on. Quality runs on the live version also show as Latest run there |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).
Scope, premises and consequences: All runs with callers. The queue stays at one active and five waiting runs, and three conversations at a time. With A more runs can be started, which can cost more.

## Q3: New live version during a draft run

**Question:** What should a run on a draft do when another version goes live before it ends? (FR-009)

Why it matters: A run on the live version stops then, because its result would be about an old version. A draft's frozen copy doesn't change, but the live version decides which tools a draft may use in a test.

**Recommended:** Option A: the result is about the draft's content, which is still the same, and a colleague's publish doesn't waste a long run. If the new version allows other tools, the last conversations can differ from the first ones.

| Option | Description |
| --- | --- |
| A | It goes on with its frozen copy, and the result counts |
| B | It stops, like a run on the live version, and the draft is "Not run" |
| C | It goes on, but the result is "Out of date" |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: Runs on a draft. Changing the draft itself, for example to bring it up to the new version, still makes the result out of date.

## Q4: How long a run's copy is kept

**Question:** How long may the frozen copy of a run exist? (FR-005)

Why it matters: Copies for the Test Lab expire after 15 minutes at the latest (#347). A run of 200 conversations, three at a time, can take hours, and it may wait behind other runs first. So the short limit can't stay for runs.

**Recommended:** Option A: the run can finish, the copy is gone right after it, and the fixed limit also holds after a crash. The downside: an unpublished draft is stored for longer than today.

| Option | Description |
| --- | --- |
| A | Until the run ends, and never longer than 24 hours. A run that isn't through by then stops |
| B | Until the run ends, and never longer than 4 hours. Large runs or a long queue can then stop early |
| C | 15 minutes, as today. Longer runs stop, so only small ones can finish |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: Copies made for a run. Only the conversations of this run can use the copy, and it can't be published. Copies for the Test Lab keep their 15 minutes. Part of the security review that goes with this change.

## Blocked

None.

## Settled

Answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8128383535). Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); not personal decisions of @marvinbuss.

- **Q1**: A. The one place that reads a run checks the owner.
- **Q2**: B with one change: the Simulated callers page still shows only its own runs, so its **Latest run** never becomes a Quality run.
- **Q3**: A.
- **Q4**: A, with one fixed expiry in the storage.
