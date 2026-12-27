---
feature: 159-test-lab-replay-compare
gate: clarify
round: 1
status: answered
presentation_id: P159-1
---

# Clarify round 1: answered

Q1: A and Q2: A, integrated into the [spec](spec.md#clarifications). The
[answers](https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8119564256)
were decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted from his account. They aren't personal decisions by him.

Two decisions for [the spec](https://github.com/PerfectThymeTech/allegro/blob/5fb7d8fb61bac7eadc4d46809a6f12ca196706d5/specs/159-test-lab-replay-compare/spec.md).
Answer both in one pull request comment, for example
`@copilot P159-1 Q1: A, Q2: yes`. "yes" accepts the recommendation. A short answer of
up to five words is also fine. A question without an answer stays open.

## Ready

## Q1: Open text session

**Question:** What happens to a text session that is still open when a replay starts? (FR-010)

Why it matters: it decides whether you can go on writing after **Back to session**.

**Recommended:** Option A: it is the closest to "returns to the session as it was" in the issue, and nothing is lost by comparing.

| Option | Description |
| --- | --- |
| A | It stays open. After **Back to session** you can go on writing. Its normal limits still apply (idle time, usually two minutes, and ten minutes in total), so after a long replay it may have ended and is read-only. |
| B | It ends first, and the confirmation says so. **Back to session** always shows it read-only. This is simpler to build. |
| C | Both buttons are off until you end it, as for a voice session. |
| Short | A different short answer (up to 5 words) |

Depends on: none. Covers: [US1 8, FR-001, FR-010](spec.md#functional-requirements).
Scope, premises and consequences: text sessions only. A text test needs your test slot
only while an answer is written, so A fits the existing limits.

## Q2: Changed draft

**Question:** May **Replay as text** run after a voice session on your draft if you have changed the draft since? (US2 1)

Why it matters: the copy that the voice session used is deleted when the session ends, so the same version no longer exists.

**Recommended:** Option A: otherwise a difference could come from your change and not from voice or text.

| Option | Description |
| --- | --- |
| A | No. The button is off and says that the draft has changed. **Compare with…** offers the draft as it is saved now. |
| B | Yes, on the draft as it is saved now. The confirmation says that it has changed. |
| Short | A different short answer (up to 5 words) |

Depends on: none. Covers: [US2 1, FR-001, FR-002](spec.md#functional-requirements).
Scope, premises and consequences: sessions on the own draft only. If the draft is
unchanged, the replay runs on a new copy with the same content in both options.

## Blocked

None.

## Settled

None.

## Good to know

These follow from the issue or from how Test Lab works today. Say so if one is wrong:

- **Hiding the browser tab** ends a test and clears it today. That also applies to a
  replay and its comparison, so the tab has to stay visible.
- **Voice words get stored:** the words of a voice session aren't kept today. A replay
  stores them as a text test, and the confirmation says so.
- **Storage time:** the issue says 30 days, but the Terraform default is 1 day. This
  feature doesn't change the setting.
- **A difference** means that other agents or other tools took part. Order and repeats
  don't count.
- **Layout:** the buttons are at the end of the **Trace** tab. The comparison takes the
  place of the conversation, with the original on the left and the replay on the right.

## Record

The presentation of this round, kept unchanged while answers come in:

```json
{"gate": "clarify", "revision": "commit:5fb7d8fb61bac7eadc4d46809a6f12ca196706d5", "presentation_id": "P159-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
