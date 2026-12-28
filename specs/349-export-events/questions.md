---
feature: 349-export-events
gate: clarify
round: 1
status: answered
presentation_id: P349-C1
---

# Answered questions: clarify round 1

**Answers** ([comment](https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8156700242), posted from @marvinbuss's account; decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not his personal decisions): Q1: A. Q2: A. Q3: own answer, two review steps recorded in #287.

Three decisions about the [spec at ec6c6e1](https://github.com/PerfectThymeTech/allegro/blob/ec6c6e156189a450a45b8972970be91a5c1d9760/specs/349-export-events/spec.md) need a person. Answer in one comment on
[the pull request](https://github.com/PerfectThymeTech/allegro/pull/496), for example
`@copilot P349-C1 Q1: A, Q2: A, Q3: A`. `Q2: yes` accepts the recommendation, and
questions you leave out stay open.

## Ready

## Q1: Searched conversation id

**Question:** May an editor export while a complete conversation id is in the search field?

Why it matters: the page then lists only that one conversation, and exporting single conversations is out of scope.

**Recommended:** Option A: It keeps to the scope of the issue. Other filters that happen to match only one conversation can still be exported.

| Option | Description |
| --- | --- |
| A | No: the button is disabled while an id is searched |
| B | Yes: export that one conversation |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002, FR-004](https://github.com/PerfectThymeTech/allegro/blob/ec6c6e156189a450a45b8972970be91a5c1d9760/specs/349-export-events/spec.md#functional-requirements).
Scope, premises and consequences: a searched id ignores the other filters (#133). With B, the first line of the file would hold the id as a filter.

## Q2: Possibly incomplete results

**Question:** What happens when the page can't be sure that the filters found every matching conversation?

Why it matters: very long conversations keep only part of their events, so a filter by agent, tool, community or revision can miss them. The file could then lack conversations.

**Recommended:** Option A: The conversations found are correct, and one very long conversation would otherwise block these filters for the whole period.

| Option | Description |
| --- | --- |
| A | Export, and say in the message and in the file's first line that conversations may be missing |
| B | Refuse the export and ask the editor to change the filters |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002, FR-004, FR-009](https://github.com/PerfectThymeTech/allegro/blob/ec6c6e156189a450a45b8972970be91a5c1d9760/specs/349-export-events/spec.md#functional-requirements).
Scope, premises and consequences: the page already shows such a warning. It never applies without one of those four filters.

## Q3: Security and privacy reviews

**Question:** Can the independent security and privacy reviews of the export wait until conversation records are first switched on?

Why it matters: the export lets conversation ids, times and events leave the console as a file. The constitution (X) asks for these reviews before implementation, unless you defer them for a feature that stays inactive.

**Recommended:** Option A: Records are off in every environment, so there is nothing to export yet. Reverting the change removes the export.

| Option | Description |
| --- | --- |
| A | Yes: they are due before records are switched on in any environment, with @marvinbuss as owner and an entry in #297 |
| B | No: both reviews happen before the implementation is approved |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-004, FR-005, FR-007, FR-008](https://github.com/PerfectThymeTech/allegro/blob/ec6c6e156189a450a45b8972970be91a5c1d9760/specs/349-export-events/spec.md#functional-requirements).
Scope, premises and consequences: earlier features waited until v2 is first switched on. That no longer works, because v2 has been [on in `int`](https://github.com/PerfectThymeTech/allegro/issues/297#issuecomment-8148760155) since 2026-12-28, and records are to [follow there](https://github.com/PerfectThymeTech/allegro/issues/297#issuecomment-8144990812). With A, a person has to add the entry to #297. Reviews of the pull request aren't postponed.

## Blocked

None.

## Settled

None.

### Presentation

```json
{"gate": "clarify", "revision": "commit:ec6c6e156189a450a45b8972970be91a5c1d9760", "presentation_id": "P349-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
