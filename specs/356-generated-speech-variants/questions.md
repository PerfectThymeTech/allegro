---
feature: 356-generated-speech-variants
gate: clarify
round: 1
status: answered
presentation_id: P356-1
---

# Open questions: clarify round 1

**Presentation ID: P356-1**

Five decisions need a person before planning. Answer in one pull request comment, in any order:

`@copilot P356-1 Q1: A, Q2: A, Q3: B, Q4: yes, Q5: yes`

`yes` accepts the recommendation. A short answer has at most five words. Questions you leave out stay open.
In a live session, answer in the chat with the same ID.

The layout isn't a question: the buttons, the dialog and the progress follow the mockup, as the
[spec](spec.md) describes under *Visual decision*. Its *Assumptions* list what else was taken as given.
Object to any of it in the same comment.

## Ready

## Q1: Voices for text cases

**Question:** When an editor chooses several voices for the text cases, how many spoken cases does each text case get? (FR-001, FR-003)

Why it matters: It decides how many cases a start adds and how fast a dataset reaches its limit of 200.

**Recommended:** Option A: The issue says that each case gets a spoken version, and more voices per case are what variants are for.

| Option | Description |
| --- | --- |
| A | One. The chosen voices take turns over the cases: 40 cases and 2 voices make 40 new cases. |
| B | One per voice: 40 cases and 2 voices make 80 new cases. |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-001, FR-003](spec.md#functional-requirements).
Scope: Applies to generating speech from text cases. Premises: A dataset holds at most 200 cases; A case has exactly one clip. Consequences: Sets the count in the dialog and the number of calls to the speech model.

## Q2: Number of variants

**Question:** What does the number of variants mean when an editor also chooses several voices, speeds and noises? (FR-002, FR-003)

Why it matters: The dialog must show the exact number of new cases before the start, and this is the formula.

**Recommended:** Option A: The editor controls the total directly. Every combination quickly passes 200 cases: 3 voices, 3 speeds and 2 noises already make 18 per case.

| Option | Description |
| --- | --- |
| A | Variants per case. Each is a different combination of the chosen voices, speeds and noises, spread evenly: 10 cases and 3 variants make 30 new cases. The number can't be higher than the possible combinations. |
| B | Takes per combination. Every combination is made that many times: 10 cases, 2 voices, 2 speeds, 1 noise and 1 take make 40 new cases. |
| C | The total for the dataset, spread over the cases: 30 means 30 new cases, however many cases there are. |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-002, FR-003](spec.md#functional-requirements).
Scope: Applies to making variants of spoken cases. Premises: A dataset holds at most 200 cases; The dialog shows the number of new cases before the start. Consequences: Sets the count, the choice of combinations and the number of calls to the speech model.

## Q3: Cases that a start covers

**Question:** Which cases of the dataset does one start cover? (FR-001, FR-002)

Why it matters: Without a rule, a second start would also make variants of variants, and the dataset would fill up quickly.

**Recommended:** Option A: It needs no extra choice in the dialog, and a repeated start stays predictable.

| Option | Description |
| --- | --- |
| A | All text cases, or all spoken cases that aren't variants themselves. The editor picks none. |
| B | The cases that the editor ticks in the dialog. At first all are ticked except variants. |
| C | All text cases, or all spoken cases including variants. |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-001, FR-002](spec.md#functional-requirements).
Scope: Applies to both actions. Premises: A dataset can hold uploaded, generated and variant cases side by side. Consequences: Decides whether the dialog needs a list of cases and whether a case records that it's a variant.

## Q4: Accent

**Question:** Should the editor be able to choose an accent? (FR-001, FR-002)

Why it matters: The problem and the technical direction name accents, but the acceptance criteria list only voices, speeds and noise.

**Recommended:** Option A: It covers accents without multiplying the number of cases, and simulated callers already have such a field.

| Option | Description |
| --- | --- |
| A | Yes, as one optional text field in both dialogs, such as "English, light French accent". It applies to all new cases of that start and appears in their names. |
| B | Yes, as a further choice for variants, from a short fixed list. Several accents count as further combinations. |
| C | No. This version has only voices, speeds and noise. |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-001, FR-002](spec.md#functional-requirements).
Scope: Applies to both actions. Premises: The speech model gets the voice, speed and accent as an instruction with the text. Consequences: Decides whether there is an accent field and whether accents change the count.

## Q5: Dataset changed during a job

**Question:** What happens when someone saves the dataset while a job for it runs? (FR-003, FR-008)

Why it matters: A job can take many minutes, and the new cases must neither undo a colleague's change nor be lost without need.

**Recommended:** Option A: The job only adds cases, so both changes fit together and no finished work is lost.

| Option | Description |
| --- | --- |
| A | The new cases are added to the latest version, and the colleague's change stays. The job fails only if they no longer fit or the dataset was archived. |
| B | The job fails, no version is made, and the editor starts again. |
| C | Nobody can save the dataset until the job ends or is canceled. |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-003, FR-008](spec.md#functional-requirements).
Scope: Applies to both actions, at the end of a job. Premises: Saving from an older version is refused today; A job only adds cases. Consequences: Decides how the job saves and whether the page locks editing.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:2c661bad56d01664c7b805d0dd6999ab7d58ccaf", "presentation_id": "P356-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```
