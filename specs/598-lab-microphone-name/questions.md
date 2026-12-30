---
feature: 598-lab-microphone-name
gate: clarify
round: 1
status: open
presentation_id: P598C1
---

# Open questions: clarify round 1

Presentation ID: **P598C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept the recommendation:

`@copilot P598C1 Q1: yes`

You can also name a letter, for example `Q1: B`. This answer doesn't approve the
implementation; that is a separate question after the plan.

The issue already decides the large microphone button: it is named "Mute the
microphone" or "Unmute the microphone" and no longer reports "pressed". Nothing
visible changes.

## Ready

## Q1: Small microphone control

**Question:** Should the small control "Mute microphone" stay as it is for a screen reader?

Why it matters: Test Lab has two controls for the same microphone. The issue names only the large button, but it also says that the state comes only from the status. The small control still tells a screen reader whether the microphone is off, through "pressed".

**Recommended:** Option A: The issue is about the large button. A fixed name together with "pressed" is a usual way to describe an on/off control, and it is right in every state.

| Option | Description |
| --- | --- |
| A | Keep it as it is: always "Mute microphone", and "pressed" while the microphone is off. |
| B | Change it too: "Mute microphone" or "Unmute microphone", without "pressed". Its colors stay the same. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 in the [spec](spec.md).

## Blocked

None.

## Settled

None.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:9a08888e24904718ca625ee8423cbfa431086a18",
  "presentation_id": "P598C1",
  "ready_ids": [
   "Q1"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "598-lab-microphone-name",
   "id": "Q1",
   "question": "Should the small control \"Mute microphone\" stay as it is for a screen reader?",
   "decision": "small-control",
   "scope": "The small microphone control in Test Lab during a voice test.",
   "premises": [
    "The issue names only the large microphone button.",
    "The issue says that the state comes only from the status and its announcements.",
    "The small control has a fixed name and is pressed while the microphone is off."
   ],
   "consequences": "Decides whether a second control changes its name and pressed state.",
   "prerequisites": [],
   "options": {
    "A": "Keep it as it is: always \"Mute microphone\", and \"pressed\" while the microphone is off.",
    "B": "Change it too: \"Mute microphone\" or \"Unmute microphone\", without \"pressed\". Its colors stay the same.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The issue is about the large button. A fixed name together with \"pressed\" is a usual way to describe an on/off control, and it is right in every state.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:9a08888e24904718ca625ee8423cbfa431086a18",
    "presentation_id": "P598C1",
    "status": "ready"
   }
  }
 ]
}
```
