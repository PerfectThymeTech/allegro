---
feature: 140-simulated-callers-page
gate: clarify
round: 1
status: answered
presentation_id: P140-C1
---

# Open questions: clarify round 1

**Answered** in [comment 8113568322](https://github.com/PerfectThymeTech/allegro/pull/431#issuecomment-8113568322). The list below is kept as it was shown.

Three decisions about the [specification](https://github.com/PerfectThymeTech/allegro/blob/d2c8a29e20d35e3e12453a5496a272ae97e69fac/specs/140-simulated-callers-page/spec.md) need a person.
Answer them in one pull request comment that starts with `@copilot`. To accept every
recommendation:

`@copilot P140-C1 Q1: yes, Q2: yes, Q3: yes`

Replace `yes` with a letter or a short answer of up to five words where you want
something else. Questions you leave out stay open. In a live agent session, answer in the chat.

```json
{"presentation": {"gate": "clarify", "revision": "commit:d2c8a29e20d35e3e12453a5496a272ae97e69fac", "presentation_id": "P140-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: Traits

**Question:** How should editors describe language and accent, background, mood and interruptions? (FR-009)

Why it matters: Later issues turn these words into a caller's voice and behavior, so the choice sets how precise and how free they are.

**Recommended:** Option A: it is quick to fill in, and still allows values such as "Once, during amounts" from your images.

| Option | Description |
| --- | --- |
| A | A text field with suggestions, such as "Quiet" or "Train, light noise". Any text of up to 200 characters is allowed |
| B | Fixed choices only. Every caller is comparable, but values like those in your images must be on the list |
| C | A plain text field without suggestions |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-009](https://github.com/PerfectThymeTech/allegro/blob/d2c8a29e20d35e3e12453a5496a272ae97e69fac/specs/140-simulated-callers-page/spec.md#functional-requirements).
Scope, premises and consequences: Simulated callers page of issue 140. The storage of #119 takes any text of 1 to 200 characters for each trait. With A or C, later issues have to understand free text. With B, someone has to maintain the lists.

## Q2: Judges of a new caller

**Question:** Which judges should be chosen in a new caller when no judge can block a release? (FR-010)

Why it matters: You asked for every judge that can block a release, but all five starter judges are advisory, so this is the normal case at first.

**Recommended:** Option A: it follows your default literally, and the editor decides on purpose what scores the caller.

| Option | Description |
| --- | --- |
| A | None. The field asks for at least one judge, and saving waits until the editor picks one |
| B | Every judge that fits the caller, so that a new caller can be saved without picking |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-010](https://github.com/PerfectThymeTech/allegro/blob/d2c8a29e20d35e3e12453a5496a272ae97e69fac/specs/140-simulated-callers-page/spec.md#functional-requirements).
Scope, premises and consequences: Simulated callers page of issue 140. A caller needs at least one judge. Only rule-based judges can block a release until #157. Decides whether an editor must always pick a judge while no gate is on.

## Q3: Judges on offer

**Question:** Should the editor offer only judges that fit the caller? (FR-011)

Why it matters: Each judge says whether it applies to callers and to which channels, but the storage doesn't compare that with the caller.

**Recommended:** Option A: a judge for voice datasets can't score a text caller in a useful way.

| Option | Description |
| --- | --- |
| A | Yes. If a chosen judge stops fitting, for example after a channel change, the page marks it and asks to remove it before saving. The server checks this too |
| B | Offer all judges and mark those that don't fit, but allow saving |
| C | Offer all judges without a mark |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-011](https://github.com/PerfectThymeTech/allegro/blob/d2c8a29e20d35e3e12453a5496a272ae97e69fac/specs/140-simulated-callers-page/spec.md#functional-requirements).
Scope, premises and consequences: Simulated callers page of issue 140. Judges of #131 store where they apply (datasets, callers or both) and their channels. With A, a change to a judge can make the next save of a caller ask for another judge.

## Blocked

None.

## Settled

Answered from @marvinbuss's account. Copilot decided the answers under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions.

- Q1: A. A text field with suggestions, any text of up to 200 characters.
- Q2: A. A new caller starts without a judge, and the editor picks at least one.
- Q3: A. Only judges that fit are offered. A chosen one that stops fitting is marked and
  has to be removed before saving. The server checks the same.
