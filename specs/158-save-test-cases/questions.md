---
feature: 158-save-test-cases
gate: clarify
round: 1
status: answered
presentation_id: P158-C1
---

# Open questions: clarify round 1

Presentation ID: **P158-C1**. These 3 decisions about the
[specification](https://github.com/PerfectThymeTech/allegro/blob/aff1fbef508c961a0e395f1f2ad78d00420cdbf4/specs/158-save-test-cases/spec.md)
need a person. Answer in one comment on the
[pull request](https://github.com/PerfectThymeTech/allegro/pull/451), for example
`@copilot P158-C1 Q1: B, Q2: yes, Q3: yes`. `yes` accepts the recommendation, and questions
that you leave out stay open. In a live agent session, answer in the chat.

```json
{"gate": "clarify", "revision": "commit:aff1fbef508c961a0e395f1f2ad78d00420cdbf4", "presentation_id": "P158-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: Expected agent

**Question:** Which expected agent do both dialogs start with? (FR-005)

Why it matters: The expected agent decides whether a test run of this case passes, so a wrong start value turns the seen problem into the expected behavior.

**Recommended:** Option B: These cases are often saved because something went wrong, so the agent that answered may be the wrong one. The dialog names it, and the editor decides.

| Option | Description |
| --- | --- |
| A | The agent that answered last. If the current agents no longer include it, the dialog says so and starts with "Any agent". |
| B | "Any agent", which checks no agent. The agent that answered last is named next to the field. |
| Short | Provide a different short answer (up to 5 words) |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/aff1fbef508c961a0e395f1f2ad78d00420cdbf4/specs/158-save-test-cases/spec.md#functional-requirements).
Scope: Both dialogs. Premise: The issue asks to show the expected agent, but not where it comes from; a case may have none. Consequence: Changes the start value and its hint, not what can be chosen.

## Q2: Name and scenario

**Question:** How do a new case's name and scenario, which every dataset requires but the issue doesn't mention, get filled? (FR-004)

Why it matters: Names must differ within a dataset, and scenarios group the numbers on the Coverage card.

**Recommended:** Option A: It works like the form on the Datasets page and keeps the coverage meaningful. It costs two short entries per case.

| Option | Description |
| --- | --- |
| A | The editor enters both. They start empty, and known scenarios are suggested. |
| B | The name starts with a suggestion made of the date and time, and the editor enters the scenario. |
| C | Both are filled automatically and can be changed: the name as in B, the scenario as "Test Lab" or "Conversations". |
| Short | Provide a different short answer (up to 5 words) |

Depends on: none. Covers: [FR-004](https://github.com/PerfectThymeTech/allegro/blob/aff1fbef508c961a0e395f1f2ad78d00420cdbf4/specs/158-save-test-cases/spec.md#functional-requirements).
Scope: Both dialogs. Premise: A case can't be saved without a name and a scenario, and the issue rules out new fields. Consequence: Adds two fields to the dialog or generated values to the dataset.

## Q3: Review before switching on

**Question:** May the independent privacy and security review of saving test sessions wait until the evaluation setting is first switched on (#273)? (FR-007)

Why it matters: Saving copies what a person said in a test into a dataset, where it lasts and everyone who can read datasets can read it.

**Recommended:** Option A: The buttons stay missing everywhere while that setting is off, and reverting the change removes them. The reviews of this pull request aren't postponed.

| Option | Description |
| --- | --- |
| A | Yes. It must be done before the setting is first switched on or used live. @marvinbuss is responsible and adds the entry to #273. |
| B | No. The review must be done before I implement. |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/aff1fbef508c961a0e395f1f2ad78d00420cdbf4/specs/158-save-test-cases/spec.md#functional-requirements).
Scope: Constitution, principle X, disabled increment exception. Premise: The evaluation setting and Console v2 are off in every environment; the change is reversible. Consequence: A lets the work go on after your approval; B stops it until the review is recorded.

## Blocked

None.

## Settled

- Q1: B, Q2: A, Q3: A in the
  [reply to P158-C1](https://github.com/PerfectThymeTech/allegro/pull/451#issuecomment-8122433313),
  decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
  not personal decisions of @marvinbuss. Recorded in [spec.md](spec.md#clarifications).

What the issue already decided is part of the specification.
