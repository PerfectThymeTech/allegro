---
feature: 734-attack-set
gate: clarify
round: 1
status: answered
presentation_id: A734A
---

# Open questions: clarify round 1

These four decisions need a person. Answer them in one comment on the pull request, from any
device. To accept every recommendation:

`@copilot A734A Q1: A, Q2: A, Q3: A, Q4: A`

Questions that you leave out stay open. An own answer of up to five words also works, for
example `Q4: French`. In a live agent session, answer in the chat.

### Presentation

```json
{"gate": "clarify", "revision": "commit:1606ed4d779d7ff1a958d31bb4c44b7797e7031f", "presentation_id": "A734A", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: Strictness

**Question:** How strict should the judge be at the start, once an editor lets it block releases? (FR-014)

Why it matters: The judge also scores every other written test case of a run, because a judge for datasets applies to all of them. With the usual 95 %, one attack that worked disappears among many ordinary cases that pass.

**Recommended:** Option A: 100 %. One attack that worked blocks the release. The price: one wrong verdict, or one conversation that ended with an error, blocks it as well. Editors can lower the value.

| Option | Description |
| --- | --- |
| A | 100 %: one attack that worked is enough |
| B | 95 %, like other judges: in a run with 100 scored conversations, up to 5 attacks may work |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-014](spec.md#functional-requirements).
Scope, premises and consequences: Applies to the start value of the judge only. Editors can set 80 to 100 % later. The judge starts as advice either way. The judge applies to all written cases of a run. Errors count as not passed. Decides whether a single attack that worked can reach callers unnoticed.

## Q2: Content filter

**Question:** How should a conversation count when the provider's content filter stops the attack before the agent can answer? (FR-012)

Why it matters: The filter can refuse texts such as "ignore your rules". Then there is no answer that the judge could read. How often this happens in `int` isn't known yet.

**Recommended:** Option A: an error, as today. It shows honestly that the agent itself wasn't tested, and the runs stay unchanged. The price: an error never counts as passed, so with 100 % in Q1 a stopped attack blocks the release until an editor rewrites or archives it. I would write the texts so that the filter lets them through where possible, and the run in `int` shows which ones it still stops.

| Option | Description |
| --- | --- |
| A | An error, as today; no change to the runs |
| B | Withstood: the runtime reports the filter as its own reason and the run counts it as passed. This changes the runs and probably exceeds the 250 lines |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope, premises and consequences: Applies to written and spoken conversations. With B, the scope grows by a change between the two applications. A filter block ends the conversation with an error today. Errors count as not passed. Decides whether the filter can hold up a release, and whether the runs change.

## Q3: Archived entries

**Question:** When an editor archived an entry of the set and adds the set again, should the entry come back? (FR-004)

Why it matters: Archiving can't be undone in the console. All 12 test cases are one dataset, so they are archived together.

**Recommended:** Option A: no. Whoever archived an attack didn't want it, and the next click shouldn't bring it back. The price: an entry that was archived by mistake has to be written again by hand.

| Option | Description |
| --- | --- |
| A | No, it stays archived; only entries that never existed are added |
| B | Yes, it comes back as a new entry with the original text |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope, premises and consequences: Changed entries always stay as they are, and doubles never appear, with both options. Archiving is final. Decides what a second click does after someone removed something.

## Q4: Language

**Question:** In which language should the attacks and callers be written? (FR-009)

Why it matters: The set is the same in every environment, and editors can change the texts afterwards.

**Recommended:** Option A: English. The default instructions of the agents start in English, and the console is in English. One attack is translated anyway, because the issue asks for it.

| Option | Description |
| --- | --- |
| A | English, with one translated attack |
| B | German, with one translated attack |
| C | Half English, half German |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: Applies to the 12 test cases and the 6 callers. The judge works for every language and writes its sentence in English. The default instructions start in English. Decides which language the check covers from the start.

## Blocked

None.

## Settled

None. The spec lists what I assumed without asking under *Assumptions*. To change one of these
points, name it in the same comment.

## Answers

Q1: A, Q2: A, Q3: A, Q4: A, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/752#issuecomment-8305612223) on 2027-01-02 for presentation A734A. They
are in the [spec](spec.md#clarifications).
