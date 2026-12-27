---
feature: 318-datasets-audio-cases
gate: clarify
round: 1
status: answered
presentation_id: P318C1
---

# Open questions: clarify round 1

Presentation ID: **P318C1**. The questions belong to the [specification](spec.md) at `7815d607`.

All three questions are answered. The answers are under [Settled](#settled) and in the
[specification](spec.md#clarifications).

## Ready

## Q1: Transcript

**Question:** How does an editor type the transcript of a clip? (FR-001)

Why it matters: Ten minutes of speech can be longer than one block of text may be.

**Recommended:** Option A: The editor types everything once, and the transcript of a 10-minute clip fits.

| Option | Description |
| --- | --- |
| A | One line for each thing the caller says. These lines take the place of the typed caller turns. |
| B | One block of text of up to 4,096 bytes, next to the typed caller turns, which stay required. |
| Short | Another short answer (up to five words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: The form and the content of an audio case. A turn of a text case holds up to 4,096 bytes, and a case holds up to 50 turns. Decides what the form asks for and how long a transcript can be.

## Q2: Number of cases left out

**Question:** Where do people see how many audio cases a test run leaves out, as long as no page starts runs? (FR-009)

Why it matters: The issue wants the page to say the number before the start, but that page doesn't exist yet.

**Recommended:** Option A: People see the number right away, and #169 has nothing to change in the engine.

| Option | Description |
| --- | --- |
| A | On the Datasets page now, in the details of a dataset with audio cases. The run engine also reports the number, so that #169 can show it before the start. |
| B | Only the run engine reports it now. People see it when #169 adds its page. |
| Short | Another short answer (up to five words) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: The page text about audio cases that a run leaves out. No page starts test runs yet; the Quality page of #169 will. Decides whether the number is visible now or only with #169.

## Q3: Datasets with only audio cases

**Question:** What happens when a run includes a dataset that has only audio cases? (FR-009)

Why it matters: A run can include many datasets at once.

**Recommended:** Option A: The Quality page will run all datasets at once, and one dataset with only audio cases shouldn't block the rest.

| Option | Description |
| --- | --- |
| A | The run leaves this dataset out and counts its cases as left out. It is refused only when no text case is left at all. |
| B | The whole run is refused, and the message names the dataset. |
| Short | Another short answer (up to five words) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: Runs with one or more datasets without a text case that could run. A run can include several datasets. A dataset with a typed case for voice only is still refused, as decided for #126. Decides whether one dataset with only audio cases can stop the run of all the others.

## Blocked

None.

## Settled

Copilot answered under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not @marvinbuss personally.

- **Q1**: A, one line for each thing the caller says ([answer](https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8116709307))
- **Q2**: A, in the details of the dataset and in the estimate of a run ([answer](https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8116709307))
- **Q3**: A, the run leaves the dataset out and counts its cases ([answer](https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8116709307))

## Presentation

For the agent that reads the answers:

```json
{"gate": "clarify", "revision": "commit:7815d607b701691d96423945324f5546b27fdf7c", "presentation_id": "P318C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
