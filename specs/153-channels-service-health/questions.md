---
feature: 153-channels-service-health
gate: clarify
round: 1
status: answered
presentation_id: P153-C1
---

# Open questions: clarify round 1

Presentation ID: **P153-C1**. These three decisions need a person. Answer them in one
pull request comment, for example:

`@copilot P153-C1 Q1: A, Q2: A, Q3: A`

`Q2: yes` accepts the recommendation. Short answers allow five words. You can answer
some now; the rest stay open. `defer Qn: <reason>` defers a low-impact question.

The questions refer to the [specification](spec.md) at `3b422e1`.

**Answered:** Q1: A, Q2: A, Q3: A
([reply](https://github.com/PerfectThymeTech/allegro/pull/361#issuecomment-8086274796)), decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personally by @marvinbuss. The
answers are in the [specification](spec.md#clarifications).

## Ready

## Q1: Layout

**Question:** Which layout should the Service section and the text explainer use?

Why it matters: Neither element is in the design images, so the structure needs your decision.

**Recommended:** Option A, one health card, and the explainer in a right-hand column. It repeats patterns editors already know from Overview and Voice.

| Option | Description |
| --- | --- |
| A | Service: one health card with a row per service and Refresh in its header. Text: explainer in a right-hand column like Voice, below the settings on narrow screens |
| B | Service as in A. Text: explainer as a full-width card above the settings |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-001, FR-006, FR-008 in [spec.md](spec.md#functional-requirements).

## Q2: Diagram

**Question:** Does the design need a diagram, beyond the text description of the layout?

Why it matters: A required diagram becomes part of the plan and must be kept up to date.

**Recommended:** Option A, no diagram. Nothing here is new enough for a drawing to explain better than text.

| Option | Description |
| --- | --- |
| A | No diagram: the written layout and reading order are enough |
| B | Yes: add a diagram of the layout and the /status redirect |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-001, FR-005, FR-006 in [spec.md](spec.md#functional-requirements).

## Q3: Status details for testers

**Question:** Where should the Status facts that Overview leaves out appear?

Why it matters: The issue wants old bookmarks to reach "the same facts", but Overview shows fewer than Status and testers can't open Channels. Missing there: the full text model host, the voice model host, the last success of an unreachable conversation service, and the check time of a reachable model.

**Recommended:** Option A, only in Channels. It meets the criterion that allows either place and leaves the Overview card alone, but testers lose the details.

| Option | Description |
| --- | --- |
| A | Only in Channels: Service shows every fact and Overview stays as it is; testers see states and last calls but not these details |
| B | Also in Overview: extend its card, so testers keep every fact; this changes a card that #153 puts out of scope |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-003, SC-002, US2 in [spec.md](spec.md#functional-requirements).

## Blocked

None.

## Settled

None.

## Decision record

Used by the agent to match your reply to this list.

<details>
<summary>Presentation and choices</summary>

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "3b422e1",
  "presentation_id": "P153-C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "153-channels-service-health",
   "id": "Q1",
   "decision": "visual-structure",
   "question": "Which layout should the Service section and the text explainer use?",
   "scope": "Service and Text sections of the v2 Channels page",
   "premises": [
    "The images do not show either element",
    "Voice already has an explainer column on the right"
   ],
   "consequences": "Sets the page structure the plan and checks follow",
   "prerequisites": [],
   "options": {
    "A": "Service: one health card with a row per service and Refresh in its header. Text: explainer in a right-hand column like Voice, below the settings on narrow screens",
    "B": "Service as in A. Text: explainer as a full-width card above the settings",
    "Short": "Provide a different short answer"
   },
   "recommendation": "A",
   "rationale": "It repeats patterns editors already know from Overview and Voice.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "3b422e1",
    "presentation_id": "P153-C1",
    "status": "ready"
   }
  },
  {
   "feature": "153-channels-service-health",
   "id": "Q2",
   "decision": "diagram-required",
   "question": "Does the design need a diagram, beyond the text description of the layout?",
   "scope": "Design documents of this feature",
   "premises": [
    "The feature adds no new flow between systems",
    "Existing cards and columns are reused"
   ],
   "consequences": "Sets whether the plan must include and maintain a diagram",
   "prerequisites": [],
   "options": {
    "A": "No diagram: the written layout and reading order are enough",
    "B": "Yes: add a diagram of the layout and the /status redirect",
    "Short": "Provide a different short answer"
   },
   "recommendation": "A",
   "rationale": "Nothing here is new enough for a drawing to explain better than text.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "3b422e1",
    "presentation_id": "P153-C1",
    "status": "ready"
   }
  },
  {
   "feature": "153-channels-service-health",
   "id": "Q3",
   "decision": "status-facts-placement",
   "question": "Where should the Status facts that Overview leaves out appear?",
   "scope": "Facts of today's Status page in the v2 shell",
   "premises": [
    "Overview shortens the text model host and omits the voice model host and last success",
    "It shows a model's check time only when that model is unreachable",
    "Testers can open Overview but not Channels"
   ],
   "consequences": "Decides whether testers lose these details in the v2 shell and whether the Overview card changes",
   "prerequisites": [],
   "options": {
    "A": "Only in Channels: Service shows every fact and Overview stays as it is; testers see states and last calls but not these details",
    "B": "Also in Overview: extend its card, so testers keep every fact; this changes a card that #153 puts out of scope",
    "Short": "Provide a different short answer"
   },
   "recommendation": "A",
   "rationale": "It meets the criterion that allows either place and leaves the Overview card alone, but testers lose the details.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#user-story-2---follow-an-old-status-bookmark-priority-p1"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "3b422e1",
    "presentation_id": "P153-C1",
    "status": "ready"
   }
  }
 ]
}
```

</details>
