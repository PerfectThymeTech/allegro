---
feature: 722-prompt-review
gate: clarify
round: 1
status: answered
presentation_id: P722A
---

# Open questions: clarify round 1

**Answered** on 2027-01-02 by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8302775144): Q1 A, Q2 A, Q3 A, and the assumptions
are right.

These three decisions need a person. Answer them in one comment on the pull request, for example:

`@copilot P722A Q1: A, Q2: A, Q3: A`

`yes` accepts a recommendation, and a short answer of up to five words also works. Questions that you
leave out stay open. The [spec](spec.md) has the whole feature.

## Ready

## Q1: A secret in the prompt

**Question:** If a prompt holds a secret that the console recognizes, such as a key or a password, should the review stop until it is removed? (FR-009)

Why it matters: The issue wants secrets found, but the constitution forbids sending them to a model. Saving already refuses such a prompt, but the unsaved draft can hold one.

**Recommended:** Option A: the console only recognizes that a secret is there, not always where it ends. Blanking it out could still send a part of it, for example the body of a private key.

| Option | Description |
| --- | --- |
| A | Nothing is sent. The page says which text holds a secret and asks to remove it first. The other faults come with the next review. |
| B | The secret is replaced by a placeholder, and the rest is reviewed at once. This needs a new check that finds the whole secret. |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-009 and US1 scenario 10](spec.md#functional-requirements).
Scope, premises and consequences: Decides what reaches the model and whether the review can run. Issue #722 doesn't settle it.

## Q2: Change and undo

**Question:** Should an editor change the wording of a suggestion on its card before Apply, with Undo on the same card? (FR-014)

Why it matters: The issue asks for all three: take over, change and undo. The order decides what Undo can bring back when the editor types on after applying.

**Recommended:** Option A: Undo then touches only this one passage and never loses later typing elsewhere. If the editor changes the applied text itself in the prompt, Undo is off and the card says why.

| Option | Description |
| --- | --- |
| A | The new text on the card can be edited before **Apply**. **Undo** brings back the old passage as long as the applied text is unchanged. |
| B | The card is read-only, and the editor changes the text in the prompt after **Apply**. **Undo** brings back the whole prompt as it was before **Apply**, so later typing is lost after a warning. |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-014 and US2 scenario 2](spec.md#functional-requirements).
Scope, premises and consequences: Decides how the cards work and which typing Undo can remove. Issue #722 doesn't settle it.

## Q3: Important suggestions

**Question:** Should each card say whether its suggestion is Important or Optional? (US3, SC-002)

Why it matters: Your quality goal counts important suggestions for good prompts, so the review needs a rule for what is important.

**Recommended:** Option A: the editor sees what has to change and what is taste, and the fixed set counts the same label. Important means that a call can go wrong without the change: a wrong or invented answer, a task that fails, or exposed secrets or personal data.

| Option | Description |
| --- | --- |
| A | Two labels on the cards. A good prompt may still get optional suggestions. A planted fault counts as found only by an important suggestion. |
| B | No label. Every suggestion counts as important, so a good prompt has to get none at all. |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [US3, FR-010, SC-001 and SC-002](spec.md#measurable-outcomes).
Scope, premises and consequences: Decides what editors see and how the quality goals are counted. Issue #722 doesn't settle it.

## Assumed without asking

Say so in your comment if one of these is wrong:

- Welcome, Routing and Goodbye can be reviewed too.
- Suggestions change only the prompt and the handover description. The voice and text additions are
  read, but not changed.
- Reviews share the limits of the judges: two requests at once, ten clicks a minute per editor, and
  conversations go first. If there is no free place within the 30 seconds, the page says so.
- Title and reason are in English. The new text is in the language of the prompt.

## Record of this list

```json
{"gate": "clarify", "revision": "commit:8225db10e23d6ab3aae1c6b7a7099abcca3b58bf", "presentation_id": "P722A", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
