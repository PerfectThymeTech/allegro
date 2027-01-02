---
feature: 749-parallel-simulated-calls
gate: clarify
round: 1
status: answered
presentation_id: P749-1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. **Presentation ID: P749-1**

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P749-1 Q1: yes, Q2: yes, Q3: A, Q4: B`.
- **In a live agent session**, answer in chat and name the ID too.

You can answer all of them or only some. Omitted questions stay open.
`Q2: yes` accepts the recommendation. A short answer has at most five words.

```json
{"presentation": {"gate": "clarify", "revision": "commit:3b72cf373c0a076600f3b20d3401fbb0e4875bd1", "presentation_id": "P749-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}}
```

## Ready

## Q1: Comparing times on Quality

**Question:** What should Quality do with its own comparison of answer times when the two runs held a different number of calls at the same time?

Why it matters: Quality already says how much faster or slower a draft is than the live version, or a run than the one before. With one call in one run and two in the other, that sentence would be the comparison that the issue wants to prevent.

**Recommended:** Option A: both times stay visible, so you can still read the effect of the load in int, but the page doesn't present it as a change of the version.

| Option | Description |
| --- | --- |
| A | Show both times, each with its number of calls, but leave out how much faster or slower. Pass rates are still compared. The small line of the last runs stays as it is |
| B | Keep the comparison as it is. Only the result says how many calls ran at the same time |
| C | Don't show the times of the other run at all when the numbers differ |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [User Story 4](spec.md#user-story-4---the-result-names-the-number-priority-p2).
Scope, premises and consequences: Result of a run with voice calls on Quality. Quality compares the response time and the time to the answer with the live version or the run before. Runs from before this feature count as one call at a time. With A or C, the page needs the number of both runs. With B, readers have to notice the difference themselves.

## Q2: Number in the result

**Question:** Should the result say the number that the editor chose, or the most calls that really ran at the same time? (FR-014)

Why it matters: Both differ if other tests take the places during the whole run. A run with 2 then holds only one call after the other.

**Recommended:** Option A: it is simple, always known, and almost always what happened. The log shows the real load.

| Option | Description |
| --- | --- |
| A | The chosen number, for example 2 calls at the same time. Every run with voice calls says it, also with 1 |
| B | The most calls that really overlapped, worked out from the times of the calls |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [User Story 4](spec.md#user-story-4---the-result-names-the-number-priority-p2), [FR-014](spec.md#functional-requirements).
Scope, premises and consequences: Result of a run with voice calls on Quality. A call waits while no two places are free. The run stores the choice when it starts. With A, a run that other tests slowed down still says 2. With B, the number is exact but needs more code, and one second of overlap already counts as 2.

## Q3: Conversations in the log

**Question:** Does a simulated call count as two conversations in the log line, because each side takes one of the five places? (FR-012)

Why it matters: With two simulated calls and one person, the line says either 5 or 3.

**Recommended:** Option A: the number then compares directly with the limit of five, and each side really costs the runtime work.

| Option | Description |
| --- | --- |
| A | Yes, the line counts the places in use. Two simulated calls are 4, and a person beside them makes 5 |
| B | No, a simulated call counts as one. Two simulated calls are 2 |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope, premises and consequences: Load line of the runtime. The runtime holds at most five conversations. Each side of a simulated call takes one of them. With A, the line shows when the runtime is full. With B, the same number can mean a half empty or a full runtime.

## Q4: Processor time in percent

**Question:** Should 100 % in the log line mean all the processor time that the runtime app may use? (FR-012)

Why it matters: If the app may use only half a processor, a fully busy app would otherwise show 50 %, and the log would look harmless.

**Recommended:** Option A: 100 % then always means that the app is at its limit, whatever its size.

| Option | Description |
| --- | --- |
| A | Yes, 100 % is what the app may use, also after its size changes |
| B | No, 100 % is one whole processor, as many tools show it. The reader has to know the size of the app |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope, premises and consequences: Load line of the runtime. The size of the runtime app is set per environment and can be less than one processor. With A, lines of differently sized apps show how close each one is to its limit. With B, they show the amount of work.

## Blocked

None.

## Settled

All four by @marvinbuss in [one comment](https://github.com/PerfectThymeTech/allegro/pull/754#issuecomment-8305681130), for the presented revision:

- Q1: A
- Q2: A
- Q3: A
- Q4: A, with this addition: read the limit from the container itself if it can be read there. If it
  can't, the line says the processor time of one whole processor and that the limit is unknown.
