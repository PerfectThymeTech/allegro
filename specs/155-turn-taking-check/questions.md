---
feature: 155-turn-taking-check
gate: clarify
round: 1
status: answered
presentation_id: P155-1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. **Presentation ID: P155-1**

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P155-1 Q1: yes, Q2: yes, Q3: B, Q4: yes`.
- **In a live agent session**, answer in chat and name the ID too.

You can answer all of them or only some. Omitted questions stay open.
`Q2: yes` accepts the recommendation. A short answer has at most five words.

```json
{"presentation": {"gate": "clarify", "revision": "commit:ae3cafa887d56b84dc11e6e7678a3f5cc2293b19", "presentation_id": "P155-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}}
```

## Ready

## Q1: Times that a call keeps

**Question:** May a voice call of a run also store each short stretch of speech, so that the check can see when the agent stopped and started again? (FR-005)

Why it matters: The issue says that the stored times are enough, but they aren't for every rule. A call stores a part as one piece until there is 1 second of silence. I tried it: an agent that is interrupted, is silent for 0.8 seconds and then starts again is stored as one part from 0.0 to 5.8 seconds. The stop and the restart are lost, so the check would report a wrong time.

**Recommended:** Option A: it is the only option that measures the 0.5 seconds correctly and leaves the transcripts as they are.

| Option | Description |
| --- | --- |
| A | Yes. For each side, a call also stores when it was audible, split at every silence of 0.3 seconds or more, and which of its words belong to each stretch. The transcript looks as before. Only times are added, no sound |
| B | No, use only what is stored today. A stop is then seen only if at least 1 second of silence follows. After a shorter one, the check would wrongly say that the agent never stopped |
| C | End a part of the transcript after 0.3 seconds instead of 1 second. Nothing else is stored, but the transcripts of all calls, also of "Try one call", get many short parts |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls of runs. A part of a call ends after 1 second of silence, or 0.3 seconds at a handover. With A, only calls made after this feature can be checked, and the stored conversation of a run gets one more optional field. B needs no new data but makes FR-007 and FR-009 unreliable.

## Q2: Interruptions and talking at the same time

**Question:** Does the limit for talking at the same time also apply while the caller interrupts the agent? (FR-008)

Why it matters: The two limits contradict each other. An agent that stops 0.4 seconds after an interruption meets the limit of 0.5 seconds, but both sides have talked together for 0.4 seconds, which is more than 0.3.

**Recommended:** Option A: each limit then checks one mistake: stopping too late, or talking over the caller.

| Option | Description |
| --- | --- |
| A | No. When the caller interrupts, only the time until the agent stops counts. The limit for talking at the same time applies when the agent starts while the caller is still speaking |
| B | Yes, both limits always apply. With the values of the form, the agent must then stop within 0.3 seconds, and the limit of 0.5 seconds never matters |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).
Scope, premises and consequences: The rules of the check. The defaults are 0.5 seconds for stopping and 0.3 seconds for talking at the same time. A fail names one clear reason with A. With B, almost every interruption fails because of the lower limit.

## Q3: What counts as starting again

**Question:** How many of the first words must be the same before the check says that the agent started the whole sentence again? (FR-009)

Why it matters: With too few words, a new sentence that also begins with "Your order" fails by mistake. With too many, a real restart that changes a word passes.

**Recommended:** Option A: four words rarely match by chance, and an agent that starts again usually repeats at least that many.

| Option | Description |
| --- | --- |
| A | The first four words, or all words of a shorter sentence, but at least two. Capital letters and punctuation don't matter |
| B | The first three words, with the same rules. This finds more restarts and makes more mistakes |
| C | Most of the interrupted sentence, for example 80 %. This makes fewer mistakes, but misses a restart that is worded differently after a few words |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: The rules of the check, compared with the sentence that was interrupted. The words at the edge of an interrupted part can be a few words off. The number is fixed and isn't a setting. Only the beginning of the sentence is compared, because the words where it was cut can be off.

## Q4: No answer at all

**Question:** What should the check say when the caller waits longer than the limit and the agent never answers that turn? (FR-006)

Why it matters: After 15 seconds of silence, the simulated caller speaks again. There is then no start of an answer to measure, although this is the worst case for a real caller.

**Recommended:** Option A: silence is the slowest possible answer, so it shouldn't pass.

| Option | Description |
| --- | --- |
| A | It fails. The sentence names the turn and how long the caller waited before speaking again, and this also counts as the slowest answer. A turn that the end of the call cuts off doesn't count |
| B | The turn is left out, and only answers that came are checked. A call with a missing answer can then pass |
| C | The whole call is "Not applicable", because one time is missing |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope, premises and consequences: The rules of the check. The simulated caller speaks again after 15 seconds of silence on both sides. With A, the check needs no extra setting. With B or C, a silent agent doesn't block a release through this check.

## Settled

Q1: A, Q2: A, Q3: A, Q4: A, all in [comment 8172703642](https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8172703642) for P155-1. The spec has the answers under *Clarifications*.
