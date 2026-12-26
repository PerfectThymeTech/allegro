---
feature: 125-turn-timing-telemetry
gate: analyze
round: 3
status: answered
presentation_id: P125-A3
---

# Open questions: analyze pass 3

Presentation ID: **P125-A3**, for the [plan](plan.md) and [tasks](tasks.md) at `33a0d197`.

One decision is open. Answer on the pull request with one comment:

```text
@copilot P125-A3 Q10: A
```

This isn't the approval to implement. That question follows once this one is
settled. The answers of round 1 (P125-C1) are in the
[specification](spec.md#clarifications).

### Analysis scan

```json
{"revision": "33a0d197", "pass": 3, "finding_ids": ["F1"]}
```

## Ready

## Q10: When the caller stopped

**Question:** How should the runtime work out when the caller stopped speaking in a voice turn? (FR-004, FR-007, F1)

Why it matters: Your issue decided this formula: time of the first audio frame plus the end of the last transcript. Measurements noted in `api/voice.py` show that the voice service's clock starts about one second early and later runs up to 3.7 s ahead. The caller would then seem to stop too late, often after the delegation. Many voice turns would show an "end of turn" near zero and be marked `estimated`. I derived this from those notes and haven't measured it on real turns.

**Recommended:** Option A: It keeps your definition of caller stops and needs no new data. It only avoids the clock error that your issue's formula would bring in.

| Option | Description |
| --- | --- |
| A | From the voice service's own timeline, placed on the runtime's clock by the message that arrived with the least delay |
| B | As written in the issue: first audio frame plus the end of the transcript |
| C | The moment the caller's last words arrive at the runtime |
| Short | Provide a different short answer (10 words) |

- **A** can still show too short a wait for an undelegated turn before the first delegation. The documentation will say so. It assumes that a delegation arrives soon after the moment it refers to.
- **B** is the simplest, but has the error described above.
- **C** is up to about 3 s late, because words arrive late.

Depends on: none. Covers: [FR-004, FR-007](spec.md#functional-requirements); F1 (HIGH), [research R5](research.md#r5-when-the-caller-stopped).
Scope: Voice turns, delegated and undelegated. Premises: The issue decided the mapping that observed_speech uses; Measurements recorded in api/voice.py show that this clock starts about one second early and runs ahead; Transcripts and delegations carry positions on the same voice-service timeline. Consequences: Decides how exact the voice waits are and how many turns are marked estimated.

## Blocked

None.

## Settled

None in this pass. Agent decisions Q6 to Q9 and Q11 to Q14 are in the
[ledger](gates.md) and will be listed again in the approval question.

## Presentation record

Agents use this frozen record to match replies. You don't need to read it.

```json
{
 "presentation": {
  "gate": "analyze",
  "revision": "33a0d197",
  "presentation_id": "P125-A3",
  "ready_ids": [
   "Q10"
  ],
  "prior_ids": [
   "P125-C1"
  ]
 },
 "choices": [
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q10",
   "question": "How should the runtime work out when the caller stopped speaking in a voice turn?",
   "decision": "caller-stops-mapping",
   "scope": "Voice turns, delegated and undelegated",
   "premises": [
    "The issue decided the mapping that observed_speech uses",
    "Measurements recorded in api/voice.py show that this clock starts about one second early and runs ahead",
    "Transcripts and delegations carry positions on the same voice-service timeline"
   ],
   "consequences": "Decides how exact the voice waits are and how many turns are marked estimated",
   "prerequisites": [],
   "options": {
    "A": "From the voice service's own timeline, placed on the runtime's clock by the message that arrived with the least delay",
    "B": "As written in the issue: first audio frame plus the end of the transcript",
    "C": "The moment the caller's last words arrive at the runtime",
    "Short": "Provide a different short answer (10 words)"
   },
   "recommendation": "A",
   "rationale": "It keeps your definition of caller stops and needs no new data. It only avoids the clock error that your issue's formula would bring in.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [
    {
     "revision": "33a0d197",
     "pass": 3,
     "id": "F1",
     "severity": "HIGH",
     "location": "research.md R5; spec.md FR-004, FR-007, Key Entities",
     "summary": "The issue's mapping of caller stops is late by the recorded clock drift, so many voice turns would only be estimated.",
     "source": "research.md#r5-when-the-caller-stopped"
    }
   ],
   "evidence": [],
   "presented": {
    "gate": "analyze",
    "revision": "33a0d197",
    "presentation_id": "P125-A3",
    "status": "ready"
   }
  }
 ]
}
```
