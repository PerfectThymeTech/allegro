---
feature: 172-quality-new-failures
gate: clarify
round: 1
status: answered
presentation_id: P172-C1
---

# Clarify round 1: answered

**Q1: A**, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/475#issuecomment-8137325301). Copilot decided it under the maintainer's standing instruction. It is recorded in [spec.md](spec.md#clarifications).

One decision needs a person. Answer in one pull request comment that starts with `@copilot`, for example:

`@copilot P172-C1 Q1: A`

`Q1: yes` or `Q1: recommended` accepts the recommendation. You can also write a different answer of at most five words. In a live agent session, answer in chat.

Presentation **P172-C1**, for the spec at [`fdb8aa0`](https://github.com/PerfectThymeTech/allegro/blob/fdb8aa0bf133d445e45c387cfbe885d913908979/specs/172-quality-new-failures/spec.md):

```json
{"gate": "clarify", "revision": "commit:fdb8aa0bf133d445e45c387cfbe885d913908979", "presentation_id": "P172-C1", "ready_ids": ["Q1"], "prior_ids": []}
```

## Ready

## Q1: Testing the live version

**Question:** How does an editor who has a draft test the live version, so that there is something to compare with? (FR-008)

Why it matters: The issue tells the editor to "choose the live version and run everything once". But today's Quality page always uses the draft while there is one, so there is nothing to choose. After each publication the new live version has no run, and the comparison would stay empty until an editor without a draft runs everything.

**Recommended:** Option A: it makes the sentence in the issue true, and editors know the choice from **Run this case** (#368). The downside: the page gets one more control.

| Option | Description |
| --- | --- |
| A | The Quality page gets the same choice as **Run this case**: "Draft R14" or "Live R13". It decides whose result the page shows and what the button runs. The page starts with the draft each time it opens. Without a draft there is no choice, as today |
| B | No choice. The sentence says that an editor without a draft has to run everything on the live version once |
| C | No choice. The sentence comes with a button that runs everything on the live version, while the page keeps showing the draft's result |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).
Scope, premises and consequences: Only editors with a draft. What the draft is compared with stays fixed: always the current live version. With A or C the server also accepts a Quality run on the live version from an editor who has a draft, which it refuses today. Nobody gets a new role or sees another person's draft.

## Blocked

None.
