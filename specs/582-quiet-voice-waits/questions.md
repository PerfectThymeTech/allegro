---
feature: 582-quiet-voice-waits
gate: clarify
round: 1
status: answered
presentation_id: P582C1
---

# Open questions: clarify round 1

**Answered** by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/590#issuecomment-8206854932):
Q1: A, Q2: A, Q3: A, Q4: A. The answers are in the [spec](spec.md#clarifications).

Presentation ID: **P582C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P582C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Distances of later remarks

**Question:** How long may the pauses between later remarks get, when "never more than about 4 s without a word" and "growing distances" can't both hold for a whole wait?

Why it matters: The first remark is clear: 2.5 seconds, or 4 seconds after the voice's own words. The work may take up to 30 seconds, and the answer waits while a remark is being spoken.

**Recommended:** Option A: The caller hears something early, and later remarks don't become a nuisance. No pause reaches today's 10 seconds.

| Option | Description |
| --- | --- |
| A | The pauses grow: 5, 6, 7, then 8 seconds. The limit of 4 seconds applies only until the first remark. A wait of 30 seconds has about 4 or 5 remarks. |
| B | No pause is ever longer than 4 seconds: 3, 3.5, then always 4 seconds. A wait of 30 seconds has about 7 or 8 remarks, and an answer more often has to wait for one. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-005 and User Story 2 in the [spec](spec.md).

## Q2: Status lines in a voice test

**Question:** What should the status lines in the console say during a voice test, now that agents no longer write them?

Why it matters: Today an agent writes these lines itself, such as "I'm checking your invoice". The application can't write that, but it knows which agent and which tool is running.

**Recommended:** Option A: Editors see more than today where the time goes. The names come from the version that they are testing.

| Option | Description |
| --- | --- |
| A | The agent and the tool, for example "Billing Desk is working on it" and "Billing Desk is using get_invoice". Only the console shows this, and the voice never says it. |
| B | Only a general line without names, for example "Working on it". |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007 and User Story 3 in the [spec](spec.md).

## Q3: Versions with their own voice rules

**Question:** What should happen in versions whose stored voice platform rules still ask agents to report progress?

Why it matters: A stored text replaces the default text, so the new default doesn't reach these versions. I can't see from here whether int has such a version.

**Recommended:** Option A: Callers get the fix in every version at once. The fixed sentence prevents an agent from trying a tool that no longer exists, which could make the request fail.

| Option | Description |
| --- | --- |
| A | The change applies to them too: their voice agents can't report progress either, and the application adds one fixed sentence that says so. The stored text itself isn't changed. |
| B | They keep today's behavior until an editor changes the text. The change applies only to versions with the default text. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and the edge cases in the [spec](spec.md).

## Q4: Announcing agent changes

**Question:** Should the setting "Announce agent changes" still work in voice calls when an editor has switched it on?

Why it matters: With it on, the new agent says briefly who is helping now, so the caller can hear a team name. It is off by default.

**Recommended:** Option A: It is a deliberate choice of an editor, and feature 007 requires the setting. The calls in the issue heard team names through progress reports.

| Option | Description |
| --- | --- |
| A | Yes. Without the setting, no team name is heard. With it, the announcement stays, because an editor chose it. |
| B | No. In voice calls, a team name is never announced, and the setting then applies only to text. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002 and the edge cases in the [spec](spec.md).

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
  "revision": "commit:6e6a22fe2ebe3bff674ff5bc38f6be98db715bdd",
  "presentation_id": "P582C1",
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
   "feature": "582-quiet-voice-waits",
   "id": "Q1",
   "question": "How long may the pauses between later remarks get, when \"never more than about 4 s without a word\" and \"growing distances\" can't both hold for a whole wait?",
   "decision": "remark-distances",
   "scope": "Later remarks in voice calls.",
   "premises": [
    "The issue asks for at most about 4 seconds without a word and also for growing distances.",
    "Distances count from the end of the last words."
   ],
   "consequences": "Decides FR-005 and the times in the tests and the documentation.",
   "prerequisites": [],
   "options": {
    "A": "The pauses grow: 5, 6, 7, then 8 seconds. The limit of 4 seconds applies only until the first remark. A wait of 30 seconds has about 4 or 5 remarks.",
    "B": "No pause is ever longer than 4 seconds: 3, 3.5, then always 4 seconds. A wait of 30 seconds has about 7 or 8 remarks, and an answer more often has to wait for one.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The caller hears something early, and later remarks don't become a nuisance. No pause reaches today's 10 seconds.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6e6a22fe2ebe3bff674ff5bc38f6be98db715bdd",
    "presentation_id": "P582C1",
    "status": "ready"
   }
  },
  {
   "feature": "582-quiet-voice-waits",
   "id": "Q2",
   "question": "What should the status lines in the console say during a voice test, now that agents no longer write them?",
   "decision": "console-voice-status",
   "scope": "The console during a voice test.",
   "premises": [
    "Callers never see the console.",
    "The issue asks the runtime to keep the display up to date by itself."
   ],
   "consequences": "Decides FR-007 and the fixed texts of the status lines.",
   "prerequisites": [],
   "options": {
    "A": "The agent and the tool, for example \"Billing Desk is working on it\" and \"Billing Desk is using get_invoice\". Only the console shows this, and the voice never says it.",
    "B": "Only a general line without names, for example \"Working on it\".",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Editors see more than today where the time goes. The names come from the version that they are testing.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6e6a22fe2ebe3bff674ff5bc38f6be98db715bdd",
    "presentation_id": "P582C1",
    "status": "ready"
   }
  },
  {
   "feature": "582-quiet-voice-waits",
   "id": "Q3",
   "question": "What should happen in versions whose stored voice platform rules still ask agents to report progress?",
   "decision": "stored-voice-rules",
   "scope": "Voice calls of versions with stored voice platform rules.",
   "premises": [
    "Stored voice platform rules replace the default text completely.",
    "An agent that calls a missing tool ends the work with an error."
   ],
   "consequences": "Decides whether FR-001 covers every version or only those with the default text.",
   "prerequisites": [],
   "options": {
    "A": "The change applies to them too: their voice agents can't report progress either, and the application adds one fixed sentence that says so. The stored text itself isn't changed.",
    "B": "They keep today's behavior until an editor changes the text. The change applies only to versions with the default text.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Callers get the fix in every version at once. The fixed sentence prevents an agent from trying a tool that no longer exists, which could make the request fail.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6e6a22fe2ebe3bff674ff5bc38f6be98db715bdd",
    "presentation_id": "P582C1",
    "status": "ready"
   }
  },
  {
   "feature": "582-quiet-voice-waits",
   "id": "Q4",
   "question": "Should the setting \"Announce agent changes\" still work in voice calls when an editor has switched it on?",
   "decision": "announce-setting",
   "scope": "Voice calls of versions with the setting switched on.",
   "premises": [
    "The setting is off by default.",
    "FR-026 of feature 007 requires the setting."
   ],
   "consequences": "Decides whether FR-002 has an exception and whether a setting changes its meaning.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Without the setting, no team name is heard. With it, the announcement stays, because an editor chose it.",
    "B": "No. In voice calls, a team name is never announced, and the setting then applies only to text.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is a deliberate choice of an editor, and feature 007 requires the setting. The calls in the issue heard team names through progress reports.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6e6a22fe2ebe3bff674ff5bc38f6be98db715bdd",
    "presentation_id": "P582C1",
    "status": "ready"
   }
  }
 ]
}
```
