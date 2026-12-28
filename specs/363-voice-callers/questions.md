---
feature: 363-voice-callers
gate: analyze
round: 1
status: answered
presentation_id: P363-A1
---

# Open questions: analyze round 1

An independent agent read the design against the code. Its MEDIUM findings are settled. These three
answers cover the four HIGH ones, which a person must decide. Answer in one pull request comment, for
example `@copilot P363-A1 Q15: yes, Q16: yes, Q17: yes`. `yes` accepts the recommendation. Questions
that you leave out stay open. The approval to implement is asked after that.

```json
{"presentation": {"gate": "analyze", "revision": "commit:bc9117249b9da353dec2189822dd677ba20304d4", "presentation_id": "P363-A1", "ready_ids": ["Q15", "Q16", "Q17"], "prior_ids": ["P363-C1"]}}
```

```json
{"scan": {"revision": "commit:bc9117249b9da353dec2189822dd677ba20304d4", "finding_ids": ["F1", "F2", "F3", "F4"], "pass": 2}}
```

## Ready

## Q15: Words and sound

**Question:** How exactly must the words of a part match the sound that was played? (F1 and F2, HIGH)

Why it matters: The voice model sends words and sound separately, and sound without a time. Our own notes in the code say that the word times drift by seconds. So "an interrupted part shows only what was said" can't be exact to the word, and the same holds for the name of the agent at a handover.

**Recommended:** Option A: The times of #155 and #374 come from the sound and stay exact. Only the words at the edge of an interrupted part can be off.

| Option | Description |
| --- | --- |
| A | By order of arrival: words and agent changes take their place in the played sound, and words that come up to one second late still join their part. An interrupted part can be a few words off, and the documents say so. A call ends with the Goodbye agent only after a part that started after the change to it |
| B | Keep all words of an interrupted part and mark it "Interrupted" on the page. Nothing is guessed, but the part also shows words that nobody heard |
| C | Stay exact: wait with this feature until the voice model gives times for its sound |
| Short | Your own resolution (10 words or fewer) |

**Answer:** A, [posted from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282) on 2026-12-28 and decided by Copilot under his standing instruction.

Depends on: none. Covers: FR-006, FR-007, FR-009 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/specs/363-voice-callers/spec.md#functional-requirements).
Findings: F1 in plan.md, The call, step 3 ([code](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/code/backend/src/caller_runtime/adapters/gpt_live.py#L231-L247)); F2 in plan.md, The call, step 5 ([code](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/code/backend/src/caller_runtime/services/conversation.py#L434-L442)).

## Q16: Silence of the caller's side

**Question:** May the caller's side of a call run without its own limit of silence? (F3, HIGH)

Why it matters: The runtime ends a conversation after 30 to 120 seconds without the person speaking. While Allegro gives a long answer or looks something up, the caller's side is silent, so the runtime would cut a call that works.

**Recommended:** Option A: The limit is there for people who left. This side has none, and the call stays limited in four other ways.

| Option | Description |
| --- | --- |
| A | Yes: only on the new path. The caller's side still ends with the call, with the caller's minutes, after 10 seconds without a message from the app, and at the latest after 10 minutes |
| B | No: the app tells the runtime every 15 seconds that Allegro is still busy, which counts as activity. One more message and one more rule for the same effect |
| Short | Your own resolution (10 words or fewer) |

**Answer:** A, [posted from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282) on 2026-12-28 and decided by Copilot under his standing instruction.

Depends on: none. Covers: FR-003, FR-007 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/specs/363-voice-callers/spec.md#functional-requirements).
Findings: F3 in contracts/caller-voice.md, runtime path ([code](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/code/backend/src/caller_runtime/services/admission.py#L627-L640)).

## Q17: Callers with ten minutes

**Question:** What happens to a voice caller whose limit is 10 minutes? (F4, HIGH)

Why it matters: The runtime ends every voice conversation at 10 minutes and starts its goodbye 25 seconds before. So a caller with exactly 10 minutes gets about 9:35. Callers with up to 9 minutes aren't affected.

**Recommended:** Option A: People have the same limit in a voice call, and a call that long is rare. The result names the right reason.

| Option | Description |
| --- | --- |
| A | The call ends about 25 seconds early as "Limit of minutes", and the documents say so |
| B | Voice callers can have at most 9 minutes. Stored ones with 10 must be changed before a call |
| C | The runtime allows calls of simulated callers 30 seconds more. This changes a limit that all conversations share |
| Short | Your own resolution (10 words or fewer) |

**Answer:** A, [posted from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282) on 2026-12-28 and decided by Copilot under his standing instruction.

Depends on: none. Covers: FR-007 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/specs/363-voice-callers/spec.md#functional-requirements).
Findings: F4 in plan.md, The call, table of endings ([code](https://github.com/PerfectThymeTech/allegro/blob/bc9117249b9da353dec2189822dd677ba20304d4/code/backend/src/caller_runtime/services/session_end.py#L44-L74)).

## Settled

- Q1 A, Q2 B, Q3 A: [the comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504),
  posted from the account of marvinbuss and decided by Copilot under his standing instruction. Still valid.
- Q4 to Q9: small points of the spec, settled as agent decisions; see its *Clarifications*.
- Q10 to Q14 (F5 to F9, MEDIUM): settled as agent decisions; see the history in [gates.md](gates.md).

The approval question will list Q4 to Q14, and an answer there can overturn any of them.
