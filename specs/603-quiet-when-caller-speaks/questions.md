---
feature: 603-quiet-when-caller-speaks
gate: clarify
round: 1
status: open
presentation_id: P603-1
---

# Open questions: clarify round 1

Presentation **P603-1**, for the [spec](https://github.com/PerfectThymeTech/allegro/blob/3b7eab8713f8caf6c3362594b7118f0871a715ab/specs/603-quiet-when-caller-speaks/spec.md) at `3b7eab87`.

Answer in one comment on the pull request that starts with `@copilot`, for example
`@copilot P603-1 Q1: A, Q2: yes, Q3: yes, Q4: B`. `yes` accepts the recommendation.
Questions that you leave out stay open. A short answer of your own has at most five words.

Good to know: the service doesn't tell the page that the voice model took a sound for an
interruption. The model just goes silent. So the page can lower the volume at once, but
it sees a confirmed interruption only when Allegro's sound ends. The time until then
(0.7 to 4.1 seconds in the test calls) doesn't change, it only gets quieter.

Nothing visible changes: the status words of #585 stay as they are (agent decision).

## Ready

## Q1: Lowered volume

**Question:** How quiet should Allegro get when the caller starts to speak? (FR-002)

Why it matters: It decides whether an interruption feels noticed, and whether you still understand Allegro after a cough.

**Recommended:** Option A: A fifth is clearly quieter, like a person who lowers their voice, and the words can still be understood.

| Option | Description |
| --- | --- |
| A | About a fifth of the full volume: clearly quieter, still understandable |
| B | About half: a small difference that is easy to miss |
| C | Silent: feels like a stop, but each cough makes a gap in the answer |

Depends on: none. Covers: [FR-002](https://github.com/PerfectThymeTech/allegro/blob/3b7eab8713f8caf6c3362594b7118f0871a715ab/specs/603-quiet-when-caller-speaks/spec.md#functional-requirements).
Scope, premises and consequences: Every voice test in Test Lab. Allegro's sound goes on while the volume is lower. Sets the volume that the tests expect.

## Q2: Back to full volume

**Question:** When should the volume go back up if Allegro doesn't stop? (FR-004)

Why it matters: Too early, and Allegro gets loud between two words of the caller. Too late, and an answer stays quiet for no reason.

**Recommended:** Option B: It waits for the caller like A, but a steady noise such as a television can't keep a whole answer quiet. 5 seconds is longer than the slowest stop in the test calls (4.1 seconds).

| Option | Description |
| --- | --- |
| A | When the caller has been quiet for 0.6 seconds, as for "Hearing you", however long that takes |
| B | As A, but after 5 seconds at the latest, even if the sound goes on |
| C | Always 2 seconds after the caller started, even if they still speak |

Depends on: none. Covers: [FR-004](https://github.com/PerfectThymeTech/allegro/blob/3b7eab8713f8caf6c3362594b7118f0871a715ab/specs/603-quiet-when-caller-speaks/spec.md#functional-requirements).
Scope, premises and consequences: Every lowered volume that the voice model doesn't end. The page gets no message when the voice model decides to go on. Sets when the volume rises. The rise itself is smooth in every option.

## Q3: Nothing of the answer is lost

**Question:** What should happen to Allegro's words while the volume is lower? (FR-005)

Why it matters: The issue says that nothing of the answer is lost. That can mean that you can hear every word quietly, or that no word is spoken until you are done.

**Recommended:** Option A: It needs no change of the service. The page may hold at most 0.5 seconds of sound, and the service counts what was played, so a longer wait would end the voice test.

| Option | Description |
| --- | --- |
| A | Allegro goes on speaking quietly: every word is played, a few of them at the lower volume |
| B | Allegro waits and then goes on where it was: no quiet words, but the service has to change, which the issue rules out |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/3b7eab8713f8caf6c3362594b7118f0871a715ab/specs/603-quiet-when-caller-speaks/spec.md#functional-requirements).
Scope, premises and consequences: The words that arrive while the volume is lower. The service and what is recorded stay unchanged. B would widen the scope of the issue.

## Q4: Allegro's own voice

**Question:** How should the page keep Allegro's own voice from the loudspeaker from lowering the volume? (FR-006)

Why it matters: The browser already removes most of this echo, but not always all of it. A stricter page has fewer false alarms and can miss a soft caller.

**Recommended:** Option A: A false alarm would spoil every answer on loudspeakers. A soft caller who is missed loses nothing: Allegro then stops as today.

| Option | Description |
| --- | --- |
| A | While Allegro is heard, the caller has to be clearly louder than for "Hearing you" |
| B | The same level as for "Hearing you": also notices soft callers, but relies on the browser alone |
| C | Compare the microphone with Allegro's sound at that moment: adapts to the room, but is harder to get right and to test |

Depends on: none. Covers: [FR-006](https://github.com/PerfectThymeTech/allegro/blob/3b7eab8713f8caf6c3362594b7118f0871a715ab/specs/603-quiet-when-caller-speaks/spec.md#functional-requirements).
Scope, premises and consequences: Voice tests with loudspeakers. With headphones there is no echo. The browser's echo removal stays on. The plan sets the exact level. One voice test with loudspeakers by a person has to confirm it.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:3b7eab8713f8caf6c3362594b7118f0871a715ab", "presentation_id": "P603-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```
