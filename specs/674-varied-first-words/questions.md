---
feature: 674-varied-first-words
gate: clarify
round: 1
status: answered
presentation_id: P674C1
---

# Open questions: clarify round 1

Presentation ID: **P674C1**

**Answered** by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/679#issuecomment-8255425965):
Q1: A, Q2: A, Q3: A, Q4: B. The answers and the instructions that came with them are in the
[spec](spec.md#clarifications). The round as it was asked follows.

Four decisions need a person. Answer all or some of them in one comment on the pull request:

`@copilot P674C1 Q1: A, Q2: A, Q3: A, Q4: A`

`Q2: yes` accepts the recommendation. Own answers can have up to five words. Questions without
an answer stay open. `defer Q3: <reason>` puts off a question with little impact.

The questions are about [this version of the spec](https://github.com/PerfectThymeTech/allegro/blob/fb3e7a247526a1f938dce5448488730dda77101c/specs/674-varied-first-words/spec.md).

## Ready

## Q1: What counts as checking

**Question:** Which words count when the recorded run is checked for "at most a third, and never twice in a row"? (FR-002, SC-001)

Why it matters: The voice says its first words itself. If an answer takes longer, the application lets it say a remark, such as that it is still checking, from 2.5 seconds on. The two have different causes, and only the first is what this issue complains about.

**Recommended:** Option A: It measures exactly the fault of the issue, and the separate number still shows if the remarks become the next problem.

| Option | Description |
| --- | --- |
| A | Only the voice's own first words. An answer counts if they mention checking anywhere, also after a reaction ("Good question. I'm finding out."). Remarks during a longer wait are reported as a separate number. |
| B | Everything before the answer, also the remarks. Then their wording must change too, so that they rarely mention checking. |
| C | Only answers whose very first words are about checking. "Good question. I'm finding out." wouldn't count. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002, SC-001.

Scope, premises and consequences: The count in the recorded run and the wording of the wait remarks. Feature 582 has a first remark after 2.5 seconds without words, or 4 seconds after the voice's own words. A leaves the remarks unchanged, B adds their wording to this change, C makes the goal easier to reach.

## Q2: Marks for sounds

**Question:** From where should marks such as "[lip smack]" disappear? (FR-007, SC-004)

Why it matters: The same written words are shown in the test console, kept for the conversation, and read by the agents and the judges of quality runs.

**Recommended:** Option A: Everybody then reads the same clean words, and no mark helps an agent or a judge. The sounds themselves stay in the call and in a recording.

| Option | Description |
| --- | --- |
| A | Everywhere the words are written, for Allegro and the caller. Only known sounds are removed; other words in square brackets stay. |
| B | Everywhere, but only in Allegro's words. Marks in the caller's words, such as a cough, stay. |
| C | Only where people read the conversation. What is kept, and what agents and judges read, keeps the marks. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007, SC-004.

Scope, premises and consequences: Written words of new voice conversations. The marks arrive with the written words from the voice service. Conversations that are already stored don't change. A and B change what is kept and judged, C only what is shown.

## Q3: Not slower than before

**Question:** When does the recorded run count as "not longer" than run 23? (FR-010, SC-003)

Why it matters: Two runs never have exactly the same times, even without a change. Without a margin, chance could decide whether the change passes.

**Recommended:** Option A: The time that half of the answers keep is the number the issue uses, and 0.3 seconds is a small margin for chance that a caller hardly notices. The margin is my estimate, not a measured value.

| Option | Description |
| --- | --- |
| A | The times that half of the answers keep are at most 0.3 seconds longer than in run 23: to the first sound, and to the answer with and without a handover. |
| B | The same times, but no margin: none may be longer at all. |
| C | The limits that Quality suggests are enough: half of the answers within 4 seconds with a handover and 2.5 without. The time to the first sound is only reported. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-010, SC-003.

Scope, premises and consequences: The result of the recorded run after the merge. Run 23: half of the answers within 2.4 seconds with a handover and 1.6 without. If the time is longer than allowed, the text is changed and the run repeated before a release.

## Q4: Stored copies of a shipped text

**Question:** Should a version that has stored an exact, unchanged copy of an earlier shipped voice text also get the new one? (FR-008, SC-005)

Why it matters: A version without a text of its own gets the new default by itself. A version with a stored copy kept its old text in feature 583, so its callers would go on hearing "Sure, one second."

**Recommended:** Option A: It is what the issue says literally, and nobody wrote such a copy. One changed character makes it an editor's text, which stays.

| Option | Description |
| --- | --- |
| A | Yes. The call uses the new text, and the stored copy isn't rewritten. The console says so where it shows the text. |
| B | No. As in feature 583, only versions without a stored text get it. An editor can choose Restore default. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-008, SC-005.

Scope, premises and consequences: Voice texts of live versions and drafts. The application already recognizes exact copies of shipped texts. FR-013 of feature 583: texts that a workflow has stored itself don't change. A changes how live versions with a copy speak as soon as it is deployed, B leaves them as they are.

## Blocked

None.

## Settled

None.

### Presentation

```json
{"gate": "clarify", "revision": "commit:fb3e7a247526a1f938dce5448488730dda77101c", "presentation_id": "P674C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```
