---
feature: 338-allow-tool-again
gate: clarify
round: 1
status: answered
presentation_id: P338C1
---

# Clarify round 1: answered

Answered by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063) on 2026-12-30: Q1: A, Q2: A, Q3: A, Q4: C (an independent
review agent, before the plan is approved). The answers are in the [spec](spec.md#clarifications).
The list below is kept as it was published.

Presentation ID: **P338C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P338C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q1: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

Good to know: the role that may set and lift blocks is the same one that edits
and publishes in the console, and new roles are out of scope. An editor can
therefore lift a block on purpose with the separate, audited action, but never by
publishing.

## Ready

## Q1: Changed tool in a running conversation

**Question:** May a conversation that started before a tool's constraints or actions changed still make calls that both the old and the new settings allow?

Why it matters: Your acceptance criterion says that every call of a changed tool is refused in such a conversation, as today. Without the stored blocks, that is no longer fully true. In a trial of the current check, a removed action and a call that breaks the new constraints were refused, but a call that fits both the old and the new constraints went through.

**Recommended:** Option A: Such a call never does more than the published settings allow, and an ordinary correction then doesn't take the tool away from running conversations. It needs no extra rule, but it changes your criterion for changed tools. Tools that are off or removed are refused in both options.

| Option | Description |
| --- | --- |
| A | Yes. Only calls that fit both the old and the new settings work. The acceptance criterion is changed to say so. |
| B | No. A conversation that started before the change can't use the changed tool again until its settings are the same as at its start. This follows the criterion word for word and adds one comparison to the check. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-004 and User Story 2 in the [spec](spec.md).

## Q2: Seeing the blocks before lifting one

**Question:** Should managers also get a way to read all current blocks together with their version?

Why it matters: Lifting asks for the current version, like setting a block. Today a manager gets that version only in the reply to their own last change. The existing list of blocked tools covers one agent and leaves the version out. Without it, a manager can't lift a block that was set earlier.

**Recommended:** Option A: Lifting can't be used in practice without it. It is one read for managers, it shows only identifiers, and it adds nothing to the pages of the console.

| Option | Description |
| --- | --- |
| A | Yes. One read in the security interface, for managers only, returns the blocks and their version. |
| B | No. Lifting works without the version, so two managers can overwrite each other's change. This departs from the constraint in the issue. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006 in the [spec](spec.md).

## Q3: Warnings in the Studio

**Question:** Should this issue remove the two Studio warnings that say publishing blocks a tool for good?

Why it matters: They are in the Tools tab of an agent and in the dialog that manages tools. They become false with this change. The issue leaves the display of blocks to #165, but #165 is closed and says to leave the sentence out once #338 is merged.

**Recommended:** Option A: Otherwise the console warns about something that no longer happens. Only the two sentences go away, and the display of blocks stays as it is.

| Option | Description |
| --- | --- |
| A | Yes. Remove both sentences here. |
| B | No. Leave the pages as they are and open another issue for them. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: SC-004 and the non-goals in the [spec](spec.md).

## Q4: Security review

**Question:** Will you review the design for security yourself, together with the approval of the plan?

Why it matters: The change alters a security rule. The constitution then asks the owner for security to review the design before the approval. It can be put off only if the change stays inactive everywhere. No tool can run anywhere yet, but the action that lifts a block would be reachable in int once it is deployed.

**Recommended:** Option A: The plan will have a threat analysis to review, and no extra switch is needed. The review of the finished code that the issue asks for before tools are switched on stays due as well. Please add it to the list in #297.

| Option | Description |
| --- | --- |
| A | Yes, as the owner for security. The review of the finished code before tools are switched on goes on the list in #297. |
| B | Put the design review off until before the first tool is switched on. The new action then needs a switch that is off everywhere, and you name the owner and the issue. |
| C | Another person reviews the design before the approval. Name them in your answer. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: the Assumptions in the [spec](spec.md).

## Blocked

None.

## Settled

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:251c5e1368eb4fa0083d5221b1e31391cd36d8ca",
  "presentation_id": "P338C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3",
   "Q4"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "338-allow-tool-again",
   "id": "Q1",
   "question": "May a conversation that started before a tool's constraints or actions changed still make calls that both the old and the new settings allow?",
   "decision": "changed-tool-running",
   "scope": "Conversations that run while a changed tool is published.",
   "premises": [
    "The check compares a call with the revision at the start and with the published one.",
    "A trial allowed a call that fits both the old and the new constraints."
   ],
   "consequences": "Decides FR-004, one acceptance criterion of the issue and whether the check gets another rule.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Only calls that fit both the old and the new settings work. The acceptance criterion is changed to say so.",
    "B": "No. A conversation that started before the change can't use the changed tool again until its settings are the same as at its start. This follows the criterion word for word and adds one comparison to the check.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Such a call never does more than the published settings allow, and an ordinary correction then doesn't take the tool away from running conversations. It needs no extra rule, but it changes your criterion for changed tools. Tools that are off or removed are refused in both options.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:251c5e1368eb4fa0083d5221b1e31391cd36d8ca",
    "presentation_id": "P338C1",
    "status": "ready"
   }
  },
  {
   "feature": "338-allow-tool-again",
   "id": "Q2",
   "question": "Should managers also get a way to read all current blocks together with their version?",
   "decision": "read-blocks",
   "scope": "The security interface for managers.",
   "premises": [
    "Setting a block needs the current version.",
    "No existing read returns the version of the blocks."
   ],
   "consequences": "Adds one read to the security interface, or drops the protection against simultaneous changes.",
   "prerequisites": [],
   "options": {
    "A": "Yes. One read in the security interface, for managers only, returns the blocks and their version.",
    "B": "No. Lifting works without the version, so two managers can overwrite each other's change. This departs from the constraint in the issue.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Lifting can't be used in practice without it. It is one read for managers, it shows only identifiers, and it adds nothing to the pages of the console.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:251c5e1368eb4fa0083d5221b1e31391cd36d8ca",
    "presentation_id": "P338C1",
    "status": "ready"
   }
  },
  {
   "feature": "338-allow-tool-again",
   "id": "Q3",
   "question": "Should this issue remove the two Studio warnings that say publishing blocks a tool for good?",
   "decision": "studio-warnings",
   "scope": "Two sentences on existing pages.",
   "premises": [
    "Issue 165 is closed and asks to leave the sentence out once this issue is merged."
   ],
   "consequences": "Decides whether two page texts and their tests change here.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Remove both sentences here.",
    "B": "No. Leave the pages as they are and open another issue for them.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Otherwise the console warns about something that no longer happens. Only the two sentences go away, and the display of blocks stays as it is.",
   "requirements": [
    "spec.md#success-criteria"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:251c5e1368eb4fa0083d5221b1e31391cd36d8ca",
    "presentation_id": "P338C1",
    "status": "ready"
   }
  },
  {
   "feature": "338-allow-tool-again",
   "id": "Q4",
   "question": "Will you review the design for security yourself, together with the approval of the plan?",
   "decision": "security-review",
   "scope": "The review of the design and the first activation of tools.",
   "premises": [
    "The deployed application starts with an empty reviewed catalog.",
    "The security interface already runs in int."
   ],
   "consequences": "Decides who has to review before the approval and whether an extra switch is built.",
   "prerequisites": [],
   "options": {
    "A": "Yes, as the owner for security. The review of the finished code before tools are switched on goes on the list in #297.",
    "B": "Put the design review off until before the first tool is switched on. The new action then needs a switch that is off everywhere, and you name the owner and the issue.",
    "C": "Another person reviews the design before the approval. Name them in your answer.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The plan will have a threat analysis to review, and no extra switch is needed. The review of the finished code that the issue asks for before tools are switched on stays due as well. Please add it to the list in #297.",
   "requirements": [
    "spec.md#assumptions"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:251c5e1368eb4fa0083d5221b1e31391cd36d8ca",
    "presentation_id": "P338C1",
    "status": "ready"
   }
  }
 ]
}
```
