---
feature: 585-test-lab-voice-status
gate: clarify
round: 1
status: answered
presentation_id: P585-1
---

# Open questions: clarify round 1

The agent paused because these decisions need a person. The presentation ID is
**P585-1**. Answer in one pull request comment, for example:

`@copilot P585-1 Q1: A, Q2: A, Q3: A, Q4: A`

`Q2: yes` or `Q2: recommended` accepts that recommendation. Short answers allow
five words. Questions that you leave out stay open. Write `defer Qn: <reason>`
to defer a low-impact question. In a live agent session, answer in chat.

### Presentation

```json
{"gate": "clarify", "revision": "commit:e486aa228a353f41b1b6ec3bb43f6dbc0c26a4de", "presentation_id": "P585-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: Start and end of a request

**Question:** How should Test Lab learn that the agents work on a request and when they are done?

Why it matters: The service doesn't tell the page today, although the issue assumes it does. Without it, "Checking" is a guess.

**Recommended:** Option A: It's the only way that is right in every case. It adds no request to the server, and only a client that asks for the event gets it.

| Option | Description |
| --- | --- |
| A | The service sends one small new event when a request starts and when it ends. It holds no words of the call. Backend and console change together. |
| B | The page guesses: "Checking" when the caller stopped and no answer is heard yet. Only the console changes, but it also shows "Checking" after a cough, or when the voice answers without the agents. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002, FR-004, FR-009](https://github.com/PerfectThymeTech/allegro/blob/e486aa228a353f41b1b6ec3bb43f6dbc0c26a4de/specs/585-test-lab-voice-status/spec.md#functional-requirements).
Scope: the voice connection between the service and Test Lab. Premise: The page gets no event at the start or end of a request.
Consequences: Option A adds an optional event to the public voice connection. Option B weakens FR-002 to a guess.

## Q2: Muted during an answer

**Question:** What should the status say when the microphone is off while the agents work or the voice speaks?

Why it matters: The issue says that "Muted" means that the microphone is off. But a muted tester still waits for the answer.

**Recommended:** Option A: Then a muted tester also sees that the call goes on. The microphone button shows that it is off as well.

| Option | Description |
| --- | --- |
| A | "Checking" or "Speaking" stays, followed by "muted", for example "Checking 7 s, muted". "Muted" alone shows when nothing else goes on. |
| B | Always only "Muted" while the microphone is off, as the issue literally says. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001, FR-002](https://github.com/PerfectThymeTech/allegro/blob/e486aa228a353f41b1b6ec3bb43f6dbc0c26a4de/specs/585-test-lab-voice-status/spec.md#functional-requirements).
Scope: the status while the microphone is muted. Premise: Muting stops neither the request nor the voice.
Consequences: Option B hides the wait and the answer while muted.

## Q3: Both speak at once

**Question:** What should the status say when the caller speaks while the voice is still heard?

Why it matters: Without headphones, the voice from the loudspeaker can reach the microphone and look like the caller.

**Recommended:** Option A: The voice stops soon after a real interruption, so "Hearing you" follows quickly, and an echo never shows a wrong state.

| Option | Description |
| --- | --- |
| A | "Speaking" until the voice's sound ends, then "Hearing you". |
| B | "Hearing you" at once. It confirms an interruption sooner, but an echo of the voice can show it wrongly. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002, FR-003](https://github.com/PerfectThymeTech/allegro/blob/e486aa228a353f41b1b6ec3bb43f6dbc0c26a4de/specs/585-test-lab-voice-status/spec.md#functional-requirements).
Scope: the status while both sides are heard. Premise: The caller is recognized by the level of the microphone.
Consequences: Option A shows an interruption a moment later. Option B can flicker on loudspeakers.

## Q4: Screen reader

**Question:** Which changes should a screen reader announce?

Why it matters: The issue asks for "only the changes that matter". An announcement talks over the call that the tester listens to.

**Recommended:** Option A: The tester hears the voice and knows when they speak. Work in silence and the microphone's state are what they can't hear.

| Option | Description |
| --- | --- |
| A | "Checking" once per request, "Muted", and "Listening" when the microphone goes on. Not "Speaking" or "Hearing you". |
| B | Every change of the word except between "Listening" and "Hearing you". It is complete, but talks at the start of every answer. |
| C | Only "Muted" and "Listening" when the microphone goes on or off. It is the quietest, but a wait stays silent. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/e486aa228a353f41b1b6ec3bb43f6dbc0c26a4de/specs/585-test-lab-voice-status/spec.md#functional-requirements).
Scope: the announcements of the voice status. Premise: Seconds and level are never announced.
Consequences: Decides how often a screen reader talks during a call.

## Blocked

None.

## Settled

- Q1: A, one small event at the start and the end of a request, without words of the call, sent where a request is accepted and where it ends ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405)).
- Q2: A, "Checking" or "Speaking" stays, followed by "muted" ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405)).
- Q3: A, "Speaking" until the voice's sound ends ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405)).
- Q4: A, "Checking" once per request, "Muted", and "Listening" when the microphone goes on ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405)).
- Q5 (agent decision): turning the microphone on during a request announces "Listening". The reason is in the [ledger](gates.md#history).
- Q6 (agent decision): "Speaking" also stays during short pauses between words, for up to 600 ms.
