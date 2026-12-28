---
feature: 492-caller-background-noise
gate: clarify
round: 1
status: answered
presentation_id: C1-492
---

# Open questions: clarify round 1

**Answered on 2026-12-28 by @marvinbuss: Q1: A, Q2: A, Q3: B**, in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/516#issuecomment-8167675650). The comment doesn't name the
presentation ID. It states each decision in full sentences, and this is the only list that was ever posted, so
the sentences were used and not the letters alone. The decisions are in the [spec](spec.md#clarifications).
The list below stays as it was asked.

Presentation ID: **C1-492**. Three decisions need a person before planning can start. Answer in one pull
request comment, for example `@copilot C1-492 Q1: A, Q2: yes, Q3: A`.

`Q2: yes` accepts the recommendation. You can name some or all questions; the others stay open. A
different answer can have up to five words. `defer Qn: <reason>` defers a question with low impact.

The questions refer to the [spec](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md).

### Presentation

```json
{"gate": "clarify", "revision": "commit:edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3", "presentation_id": "C1-492", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: Backgrounds outside the list

**Question:** What does a call sound like when the caller's background isn't in the list, for example "Motorway"? (FR-007)

Why it matters: The Background field accepts any text, and a caller written from a conversation can also have its own. The issue asks for noise with everything except "Quiet", but also for one sound per background in the list. No sound fits every text.

**Recommended:** Option A: No noise, and one line at the field says which backgrounds have a sound. Nobody hears a wrong sound, and the editor knows why the line is quiet. With B, a text such as "Silent room" would get noise too.

| Option | Description |
| --- | --- |
| A | No noise. One line at the Background field says which backgrounds have a sound |
| B | One general, light noise for every other text |
| C | The listed sound whose words fit ("tram and street" gives Street), otherwise no noise |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md#functional-requirements), [edge cases](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md#edge-cases).
Scope: Voice callers whose background isn't one of the four listed values.
Premises: The list is Quiet, Train light noise, Street and Busy office; The Background field accepts any text.
Consequences: A narrows the first acceptance criterion of the issue to the listed backgrounds and adds one line of help to the form; B adds a fourth sound.

## Q2: Level of each background

**Question:** How loud is each background compared with the caller's voice? (FR-002)

Why it matters: The setting is only a name, so the level has to be fixed. It decides how hard the calls are for Allegro. 10 dB quieter sounds about half as loud, 20 dB about a quarter.

**Recommended:** Option A: Train 20 dB quieter than the voice, Street and Busy office 10 dB quieter. The train is called "light noise", and the other two should be a real test in which a person still understands every word.

| Option | Description |
| --- | --- |
| A | Train 20 dB quieter than the voice, Street and Busy office 10 dB quieter |
| B | All three 20 dB quieter: clearly there, easy to understand |
| C | Train 10 dB quieter, Street and Busy office 5 dB quieter: hard to understand |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md#functional-requirements), [user story 1](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md#user-story-1---try-allegro-on-a-noisy-line-priority-p1).
Scope: The fixed level of the three listed sounds.
Premises: There is no separate setting for the volume; Only the train background names a level.
Consequences: The levels are written into the tests and the documentation; changing them later changes how calls compare.

## Q3: Who judges the sounds

**Question:** Who decides whether the generated sounds are good enough? (FR-008)

Why it matters: You decided to generate the sounds if they sound good enough. The agent can measure a sound but can't hear whether it is like a street or an office.

**Recommended:** Option A: You listen to them in the pull request before you merge. It is three short files, and only a person can hear whether they fit. If one doesn't, a freely licensed sound replaces it.

| Option | Description |
| --- | --- |
| A | You listen to the three sound files in the pull request before you merge |
| B | The agent's measurements are enough, nobody has to listen |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-008](https://github.com/PerfectThymeTech/allegro/blob/edfb4f0ff04b2797e0e0acdb3695445fa41fb9b3/specs/492-caller-background-noise/spec.md#functional-requirements).
Scope: Acceptance of the three generated sounds.
Premises: Generated sounds are preferred, freely licensed ones are the fallback.
Consequences: A adds one short manual check before the merge; B may leave a sound that nobody recognizes.

## Blocked

None.

## Settled

- Q1: no noise for any other text, and one line at the field names the backgrounds that have a sound.
- Q2: Train 20 dB below the voice, Street and Busy office 10 dB below, kept in one place.
- Q3: measurements are enough for the merge, and people listen in `int` afterwards.
