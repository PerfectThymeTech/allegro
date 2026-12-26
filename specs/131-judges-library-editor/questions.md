---
feature: 131-judges-library-editor
gate: clarify
round: 1
status: answered
presentation_id: P131-C1
---

# Open questions: clarify round 1

Seven decisions about the [specification](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md) need a person. Answer them in one
pull request comment that starts with `@copilot`. To accept every recommendation:

`@copilot P131-C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes, Q6: yes, Q7: yes`

Replace `yes` with a letter or a short answer of up to five words where you want
something else. Questions you leave out stay open. In a live agent session, answer in the chat.

```json
{"presentation": {"gate": "clarify", "revision": "4b66fb1", "presentation_id": "P131-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7"], "prior_ids": []}}
```

## Ready

## Q1: Page structure

**Question:** How should the Judges page be arranged? (FR-004, FR-005)

Why it matters: It decides what people see first and how later issues add their parts.

**Recommended:** Option A: this is what your images show, without empty places for features that don't exist yet.

| Option | Description |
| --- | --- |
| A | As in the images: list on the left, editor on the right. You read name and gate first, then the instructions or rule, then the details and the threshold. #139 and #157 add their column later. On a narrow screen the editor is below the list |
| B | As A, but the right column is there now and says what will come |
| C | The list fills the page, and a judge opens on its own page |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-004, FR-005](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. The images also show parts that belong to other issues. Sets the layout, the reading order and where #139 and #157 add their cards.

## Q2: Diagram

**Question:** Does this page need its own diagram in the documentation? (FR-018)

Why it matters: The process asks for a diagram unless you decide otherwise.

**Recommended:** Option B: the page adds no new flow, and the architecture page already has a diagram of how judges are stored.

| Option | Description |
| --- | --- |
| A | Yes, a small one: write a judge, check it against people, let it gate |
| B | No, text is enough. #139 can add one when judges run |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-018](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. docs/architecture.md already shows the storage. Decides whether a diagram and its index entry are required.

## Q3: Model name

**Question:** Which model name should a new judge get and show? (FR-006)

Why it matters: A judge that asks a model can't be stored without a model name, but no setting names a judge model today.

**Recommended:** Option A: it exists in every environment and needs no new setting, and #139 can add a choice.

| Option | Description |
| --- | --- |
| A | The text model the agents already use, as the Status page shows it. The judge keeps that name. If it can't be read, such a judge can't be created and the page says so |
| B | A new setting for a separate judge model. Until someone sets it, only rule-based checks can be created |
| C | The editor types the name |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-006](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. The storage of #119 requires a model name. No judge model is configured in any environment. With A, the model that answers calls would also judge them until #139 offers another one.

## Q4: Shared files

**Question:** May this pull request also change the few shared files that the count and the model name need? (FR-003, FR-006)

Why it matters: The issue allows shared edits only in the page registry and the docs, but those can't deliver either one.

**Recommended:** Option A: otherwise two things the issue asks for would be missing or wrong.

| Option | Description |
| --- | --- |
| A | Yes: only the app's startup and the sign-in data that carries navigation counts. Datasets (#130) can use the same way |
| B | No: leave out the count, and show the model name only if it works without shared edits |
| C | Make the shared change in its own pull request first; this one waits |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-003, FR-006](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. Navigation counts are read without access to stored judges today. With A, this pull request and #130 may touch the same lines and need a merge.

## Q5: First instructions

**Question:** What instructions should a new judge that asks a model start with? (FR-012)

Why it matters: New judge asks only for a type and a name, but a judge can't be stored without instructions.

**Recommended:** Option A: the judge exists right away, as the issue describes, and the text shows how to write one.

| Option | Description |
| --- | --- |
| A | A short general text, saved as version 1: "Pass if the agent did what this judge checks. Fail otherwise. Describe here exactly what counts as a pass." |
| B | Empty: the judge is stored only after the editor writes instructions and saves |
| C | New judge also asks for the instructions |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-012](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. The storage of #119 refuses empty instructions. With A, an unfinished judge can stay in the list, but it is advisory and can't gate.

## Q6: Starter set

**Question:** Do you accept the proposed texts and settings of the five starter judges? (FR-013)

Why it matters: They are what most people will start from, and the issue gives only their names.

**Recommended:** Option A: each one checks a single thing, and editors can change everything later.

| Option | Description |
| --- | --- |
| A | Yes, use the [proposed table](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#starter-set-proposed-see-question-q6). Correct handover allows at most 2 handovers |
| B | Use the table, but allow only 1 handover |
| C | I'll send other texts in the same comment |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-013](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. All five are advisory. Sets the first version of five judges.

## Q7: Unsure verdicts

**Question:** Should the switch "Unsure verdicts go to people for rating" already be on this page? (FR-005)

Why it matters: Your image shows it and #157 expects it here, but this issue leaves unsure verdicts to #157, so it would do nothing yet.

**Recommended:** Option A: a switch without an effect misleads people.

| Option | Description |
| --- | --- |
| A | No. #157 adds the switch. Until then every new judge is stored with it on, as in the image |
| B | Yes, with a note that it has no effect yet |
| C | No, and new judges are stored with it off |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/4b66fb1/specs/131-judges-library-editor/spec.md#functional-requirements).
Scope, premises and consequences: Judges page of issue 131. Every stored judge must have a value for this setting. With A or C, #157 has to add the switch to this page.

## Blocked

None.

## Settled

All seven were [answered in one comment](https://github.com/PerfectThymeTech/allegro/pull/357#issuecomment-8085818593)
from @marvinbuss's account on 2026-12-26, for presentation `P131-C1` at `4b66fb1`.
The Copilot app posted it under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q1: A. Q2: B. Q3: A. Q5: A. Q6: A. Q7: A.
- Q4: "badge_provider, as Datasets". No change to the app's startup or the sign-in
  data; the count is the last number the app read.
