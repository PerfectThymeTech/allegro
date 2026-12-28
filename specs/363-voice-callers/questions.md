---
feature: 363-voice-callers
gate: clarify
round: 1
status: answered
presentation_id: P363-C1
---

# Open questions: clarify round 1

Answered in [one comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504): Q1 A, Q2 B, Q3 A. The spec holds the answers and who decided them.

One reading of the issue to check, no answer needed if it's right: a voice call uses **two** of the
runtime's five conversations, one for Allegro and one for the caller's voice (FR-002).

```json
{"presentation": {"gate": "clarify", "revision": "commit:aa7392298ec7c5195aaa96cf5a38dfd8190f1350", "presentation_id": "P363-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: Interruptions

**Question:** How often should the caller interrupt for each value of its free-text Interruptions setting? (FR-005)

Why it matters: "About as often as its setting says" can only be tested if a setting means a number.

**Recommended:** Option A: The three usual values become testable, and every stored caller keeps working. A model alone doesn't keep to a number.

| Option | Description |
| --- | --- |
| A | The app controls the three suggested values: "None" never, "Once, during amounts" once per call, "Often" about every second answer. For any other text the caller's model decides |
| B | The caller's model always decides from the text, also for the suggested values |
| C | Replace the free text with a fixed choice: Never, Sometimes, Often. Stored callers with another text must choose again |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls of simulated callers. The setting is free text with the suggestions None, Once, during amounts and Often. Decides how interruptions are controlled and tested.

## Q2: Recordings

**Question:** Should the sound of a call be recorded as soon as storage for recordings is active? (FR-013)

Why it matters: It decides whether audio is stored, and the issue describes only the case without storage.

**Recommended:** Option A: The issue only describes the case without storage, which suggests recording otherwise. #155 needs the sound, and both voices are generated.

| Option | Description |
| --- | --- |
| A | Yes: request a recording for every call; the page says whether one is made |
| B | No: keep only the transcript, also with active storage, until a later issue adds playback |
| C | The editor chooses for each call; off at first |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-013](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls once #267 has activated recordings. Recordings are off in every environment today. The runtime's recording request already knows simulated callers. Decides whether audio is kept in addition to the transcript.

## Q3: Listen in

**Question:** Who may use Listen in during a running call? (FR-010)

Why it matters: The issue says that testers can't start calls, but not whether they can hear one.

**Recommended:** Option A: Testers already read the same words live, and listening can't change the call.

| Option | Description |
| --- | --- |
| A | Editors and testers |
| B | Only editors |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope, premises and consequences: Listening to a running voice call. Testers can already read the live transcript, as in #156. Neither role gives access to nothing. Decides who can receive the live sound of a call.

## Blocked

None.

## Settled

Revision of the questions: `aa7392298ec7c5195aaa96cf5a38dfd8190f1350`. Source of all three: [the comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504), posted
from the account of marvinbuss and decided by Copilot under his standing instruction.

- Q1: A, fixed rules for the three usual values; the model decides for any other text. Covers FR-005.
- Q2: B, no recording, also with active storage. The reason given for A was wrong: #155 works with the
  measured times and needs no sound. Covers FR-012 and FR-013.
- Q3: A, editors and testers, checked on the server. Covers FR-010 and FR-011.
