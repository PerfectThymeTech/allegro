---
feature: 621-signin-secret-expiry
gate: clarify
round: 1
status: open
presentation_id: P621C1
---

# Open questions: clarify round 1

Presentation ID: **P621C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept both recommendations:

`@copilot P621C1 Q1: yes, Q2: yes`

To choose something else, name the letter or give a short answer, for example
`Q1: B`. Questions that you leave out stay open. This doesn't approve the
implementation; that question comes after the plan.

## Ready

## Q1: Which secret counts

**Question:** Which sign-in secret must have more than 14 days left when Entra holds several? (FR-003)

Why it matters: A renewal adds a new secret and keeps the old one. If someone creates the new one but forgets to store it in GitHub or to deploy, the console still uses the old one and sign-in stops when that ends.

**Recommended:** Option A: It is the smallest change and follows the same rule as the identity script. The price is the gap described above. Choose B if the check must catch that too.

| Option | Description |
| --- | --- |
| A | The one that ends last. The check is green as soon as a new secret exists, even if the console still uses the old one. The runbook warns about that. |
| B | Every one. A half-finished renewal stays red. After each renewal, someone must delete the old secret in Entra, and the deployment that brings the new one still fails until then. |
| C | The one that was newest when the vault was last written. This would notice a forgotten deployment without deleting anything, but it is an estimate, and I haven't verified that Azure returns the time it needs. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 in the [spec](spec.md#functional-requirements).
Scope and consequences: end date that the check judges. Decides whether the check notices a half-finished renewal, and whether a renewal includes deleting the old secret.

## Q2: Warning without a deployment

**Question:** Is it enough that the check warns only when somebody deploys? (FR-006)

Why it matters: The check runs only after a deployment of the app environment. There was none between 7 and 28 December. A gap like that in the last 14 days would mean no warning at all.

**Recommended:** Option B: The issue is about nobody being warned, and a check that waits for a deployment can miss the date. You would open the issue, or ask me to draft its text.

| Option | Description |
| --- | --- |
| A | Yes. The runbook says so, and the person who renews keeps a reminder. |
| B | No. This pull request stays as it is, and a separate issue adds a daily run. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006 in the [spec](spec.md#functional-requirements).
Scope and consequences: when the check runs. Decides whether a follow-up issue is needed; the work in this pull request is the same.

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
