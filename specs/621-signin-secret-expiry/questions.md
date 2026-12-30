---
feature: 621-signin-secret-expiry
gate: clarify
round: 1
status: answered
presentation_id: P621C1
---

# Open questions: clarify round 1

Presentation ID: **P621C1**

Both questions are answered. The full text of the options is in the record below.

## Ready

None.

## Blocked

None.

## Settled

- Q1, which secret counts: **A**, the one that ends last. The runbook says in one sentence that a
  renewal is finished only after the deployment. Answered by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/635#issuecomment-8225391904) for revision
  `a1acafc`. Covers: FR-003 and FR-006.
- Q2, a warning without a deployment: **A**, enough for now, against the recommendation (B). `int`
  has one maintainer and a reminder for 25 January 2027, and a daily run would need its own access
  to Azure and Entra. The runbook names both. Answered by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/635#issuecomment-8225391904) for revision
  `a1acafc`. Covers: FR-006.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:a1acafc52e7a3acf1a85d7f6975997b8575c1155",
  "presentation_id": "P621C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "id": "Q1",
   "question": "Which sign-in secret must have more than 14 days left when Entra holds several?",
   "decision": "secret-that-counts",
   "scope": "end date that the check judges",
   "premises": [
    "The identity script adds a new secret and leaves the old one in Entra",
    "Entra does not say which secret the console uses"
   ],
   "consequences": "Decides whether the check notices a half-finished renewal, and whether a renewal includes deleting the old secret",
   "options": {
    "A": "The one that ends last. The check is green as soon as a new secret exists, even if the console still uses the old one. The runbook warns about that.",
    "B": "Every one. A half-finished renewal stays red. After each renewal, someone must delete the old secret in Entra, and the deployment that brings the new one still fails until then.",
    "C": "The one that was newest when the vault was last written. This would notice a forgotten deployment without deleting anything, but it is an estimate, and I haven't verified that Azure returns the time it needs.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the smallest change and follows the same rule as the identity script. The price is the gap described above. Choose B if the check must catch that too.",
   "feature": "621-signin-secret-expiry",
   "prerequisites": [],
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:a1acafc52e7a3acf1a85d7f6975997b8575c1155",
    "presentation_id": "P621C1",
    "status": "ready"
   }
  },
  {
   "id": "Q2",
   "question": "Is it enough that the check warns only when somebody deploys?",
   "decision": "warning-without-deployment",
   "scope": "when the check runs",
   "premises": [
    "The check runs only after an app environment deployment",
    "A schedule changes a shared workflow and needs its own pull request"
   ],
   "consequences": "Decides whether a follow-up issue is needed; the work in this pull request is the same",
   "options": {
    "A": "Yes. The runbook says so, and the person who renews keeps a reminder.",
    "B": "No. This pull request stays as it is, and a separate issue adds a daily run.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "B",
   "rationale": "The issue is about nobody being warned, and a check that waits for a deployment can miss the date. You would open the issue, or ask me to draft its text.",
   "feature": "621-signin-secret-expiry",
   "prerequisites": [],
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:a1acafc52e7a3acf1a85d7f6975997b8575c1155",
    "presentation_id": "P621C1",
    "status": "ready"
   }
  }
 ]
}
```
