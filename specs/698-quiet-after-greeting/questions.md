---
feature: 698-quiet-after-greeting
gate: clarify
round: 1
status: answered
presentation_id: P698-C1
---

# Open questions: clarify round 1

Presentation ID: **P698-C1**

Answered on 2027-01-01 with option A for Q1 and Q2 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/699#issuecomment-8285300485).

Answer on the pull request with one comment that starts with `@copilot`. To accept both
recommendations:

`@copilot P698-C1 Q1: yes, Q2: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay open. These
answers don't approve the implementation; that is a separate question after the plan.

## Ready

## Q1: How the voice gets the greeting

**Question:** Should the greeting stay a request to speak (session.commentary.append), now with the words to read it exactly and then listen, instead of moving to session.instructions.append?

Why it matters: The issue asks for `session.instructions.append` because the simulated callers' voice gets its words that way. It no longer does: since #654 it gets the same words with `session.commentary.append`. With `session.instructions.append`, the callers stayed silent in 8 of 10 calls. Those calls used GPT-Live 1; nobody has tried this with GPT-Live 1.1 yet. A silent greeting would be worse than the fault we fix.

**Recommended:** Option A: The voice of the simulated callers works exactly this way, with the same model, and added nothing in the 40 calls. It brings the guide's wording without the risk of a silent start. The guide says that this event may be paraphrased, so the check in int also has to compare the words.

| Option | Description |
| --- | --- |
| A | Keep the request to speak and add the guide's words around the greeting: read it exactly, without an introduction or explanation, then stop and listen. |
| B | Move to session.instructions.append, as the issue and the guide say. The greeting may stay silent, as the callers did with GPT-Live 1, so this needs a trial in int before the merge. |
| C | Use session.instructions.append first. If there is no sound after about 4 seconds, ask once more as in A. This is more work, and a greeting that needs the second request likely misses the limit of 5 seconds. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002 in the [spec](spec.md).

Sources: [spec of #654](../654-silent-voice-callers/spec.md), [its research](../654-silent-voice-callers/research.md) and the [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting).

## Q2: Workflows with an earlier shipped text

**Question:** Should a published workflow that stores the shipped voice text of an earlier release keep that text until someone restores the default and publishes?

Why it matters: A published version stores its voice text. The new rule for silence is part of the new shipped text, so it doesn't reach such a version by itself. The new way to give the greeting reaches every call in any case, whatever you choose.

**Recommended:** Option A: This is how every earlier change of the shipped text worked, and the configuration guide says so. What was published stays what is sent. The request to listen after the greeting, where the fault was seen, works at once for everyone. In int, restore the default and publish before the check.

| Option | Description |
| --- | --- |
| A | Yes. The old text stays until someone chooses Restore default and publishes, as today. |
| B | No. The runtime sends the newest shipped text in place of an unchanged earlier one. All such workflows get the rule at once, but the voice gets another text than the published version shows. |
| C | No. The runtime adds the rule for silence after every voice text, also after an own one. An own text stays unchanged, but the rule can contradict it. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-005 in the [spec](spec.md).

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
  "revision": "commit:90c8be8c0a4006cf8f69b2bdca9f07eb7ae4e691",
  "presentation_id": "P698-C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "698-quiet-after-greeting",
   "id": "Q1",
   "question": "Should the greeting stay a request to speak (session.commentary.append), now with the words to read it exactly and then listen, instead of moving to session.instructions.append?",
   "decision": "greeting-event",
   "scope": "The greeting of every voice call.",
   "premises": [
    "The voice of the simulated callers gets its words with session.commentary.append since issue 654.",
    "With session.instructions.append the simulated callers stayed silent in 8 of the first 10 calls of Quality run 22, before int switched to GPT-Live 1.1.",
    "The published guide recommends session.instructions.append for a greeting that is read exactly."
   ],
   "consequences": "Decides which event the runtime sends, whether a second attempt is needed and whether a trial comes before the merge.",
   "prerequisites": [],
   "options": {
    "A": "Keep the request to speak and add the guide's words around the greeting: read it exactly, without an introduction or explanation, then stop and listen.",
    "B": "Move to session.instructions.append, as the issue and the guide say. The greeting may stay silent, as the callers did with GPT-Live 1, so this needs a trial in int before the merge.",
    "C": "Use session.instructions.append first. If there is no sound after about 4 seconds, ask once more as in A. This is more work, and a greeting that needs the second request likely misses the limit of 5 seconds.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The voice of the simulated callers works exactly this way, with the same model, and added nothing in the 40 calls. It brings the guide's wording without the risk of a silent start. The guide says that this event may be paraphrased, so the check in int also has to compare the words.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:90c8be8c0a4006cf8f69b2bdca9f07eb7ae4e691",
    "presentation_id": "P698-C1",
    "status": "ready"
   }
  },
  {
   "feature": "698-quiet-after-greeting",
   "id": "Q2",
   "question": "Should a published workflow that stores the shipped voice text of an earlier release keep that text until someone restores the default and publishes?",
   "decision": "earlier-shipped-text",
   "scope": "Published versions that store a voice text.",
   "premises": [
    "A published version stores its voice text.",
    "The configuration guide says that a version with an earlier shipped text keeps it until Restore default and publish.",
    "The request to listen after the greeting is sent in every call, whatever the voice text."
   ],
   "consequences": "Decides whether the runtime only recognizes earlier shipped texts or also replaces or extends them.",
   "prerequisites": [],
   "options": {
    "A": "Yes. The old text stays until someone chooses Restore default and publishes, as today.",
    "B": "No. The runtime sends the newest shipped text in place of an unchanged earlier one. All such workflows get the rule at once, but the voice gets another text than the published version shows.",
    "C": "No. The runtime adds the rule for silence after every voice text, also after an own one. An own text stays unchanged, but the rule can contradict it.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "This is how every earlier change of the shipped text worked, and the configuration guide says so. What was published stays what is sent. The request to listen after the greeting, where the fault was seen, works at once for everyone. In int, restore the default and publish before the check.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:90c8be8c0a4006cf8f69b2bdca9f07eb7ae4e691",
    "presentation_id": "P698-C1",
    "status": "ready"
   }
  }
 ]
}
```
