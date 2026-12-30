---
feature: 595-slow-write-recording
gate: clarify
round: 1
status: answered
presentation_id: P595-C1
---

# Open questions: clarify round 1

Presentation ID: **P595-C1**. Answer in one comment on the pull request that starts with `@copilot`, for example:

`@copilot P595-C1 Q1: B, Q2: A, Q3: A`

`Q2: recommended` accepts a recommendation. Questions that you leave out stay open. A short answer has up to five words.

The questions belong to the [specification](https://github.com/PerfectThymeTech/allegro/blob/0a49ac0cbf9cf6c588dc9ccde8ae9d1c1760fc78/specs/595-slow-write-recording/spec.md).

```json
{"presentation": {"gate": "clarify", "revision": "commit:0a49ac0cbf9cf6c588dc9ccde8ae9d1c1760fc78", "presentation_id": "P595-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: How long

**Question:** How long may the storage be unavailable during a call before the recording ends as incomplete? (FR-002)

Why it matters: A longer time saves more recordings but keeps more unwritten sound in memory. Two seconds end a recording today.

**Recommended:** Option B: It leaves time for several attempts, and 15 MB is small next to the 1 GB that a replica has in int.

| Option | Description |
| --- | --- |
| A | 10 seconds: about 1 MB of waiting sound per call |
| B | 30 seconds: about 3 MB per call, 15 MB for the five recordings that a replica can make at once |
| C | 60 seconds: about 6 MB per call, 30 MB for five recordings |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-002](https://github.com/PerfectThymeTech/allegro/blob/0a49ac0cbf9cf6c588dc9ccde8ae9d1c1760fc78/specs/595-slow-write-recording/spec.md#functional-requirements).
Scope, premises and consequences: Recordings of voice calls. Sound of both directions is about 96 KB per second before compression. The time counts for each fault and starts again after a successful write. Sets the time and memory limits of each recording.

## Q2: After the call

**Question:** How long may the runtime keep writing the remaining sound after the call has ended? (FR-007)

Why it matters: This matters only if the storage has a fault at the very end of a call. A longer time also means that an incomplete recording shows up later.

**Recommended:** Option A: The pages and the stopping of a replica already rely on 15 seconds, and only a longer fault at the end of a call would lose sound.

| Option | Description |
| --- | --- |
| A | 15 seconds, as today: a longer fault at the end of a call leaves the recording incomplete |
| B | As long as the answer to Q1: also saves the end of the call, but the page waits longer before it calls a recording incomplete, and a replica may stop later |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/0a49ac0cbf9cf6c588dc9ccde8ae9d1c1760fc78/specs/595-slow-write-recording/spec.md#functional-requirements).
Scope, premises and consequences: Recordings of voice calls. Management treats an unfinished recording as incomplete 615 seconds after its start: the 10 minutes of a call and these 15 seconds. Decides whether a longer fault at the end of a call leaves the recording incomplete.

## Q3: Survived faults

**Question:** Should a fault that the recording survived be visible to Operations? (FR-008)

Why it matters: Today every slow write that ends a recording raises an alert. Survived faults would otherwise go unnoticed, also when the storage gets slower over time.

**Recommended:** Option A: Operations can see a slow storage, and nobody is alerted about a recording that is complete.

| Option | Description |
| --- | --- |
| A | Yes, in the log with its duration and reason, without an alert |
| B | Yes, in the log and with an alert |
| C | No, only recordings that end as incomplete are logged |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-008](https://github.com/PerfectThymeTech/allegro/blob/0a49ac0cbf9cf6c588dc9ccde8ae9d1c1760fc78/specs/595-slow-write-recording/spec.md#functional-requirements).
Scope, premises and consequences: Recordings of voice calls. The entry has no sound, no text of the call and no personal data. Decides whether the monitoring and its runbook get a new entry or alert.

## Blocked

None.

## Settled

- Q1: B, 30 seconds for each fault ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255)).
- Q2: A, 15 seconds after the call, as today ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255)).
- Q3: A, one line in the existing log; no new alert, page or setting ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255)).

The reply names no presentation ID. P595-C1 is the only list ever posted, the reply came after it and answers each question by its number.
