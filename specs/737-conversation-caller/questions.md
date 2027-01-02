---
feature: 737-conversation-caller
gate: clarify
round: 1
status: answered
presentation_id: P737A
---

# Clarify round 1: answered

Presentation ID: **P737A**. @marvinbuss answered Q1: A, Q2: A, Q3: A and Q4: A in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/766#issuecomment-8307909458). The list below stays as it was asked.

- **On the pull request**, add one comment that starts with `@copilot`, for example:
  `@copilot P737A Q1: A, Q2: A, Q3: B, Q4: yes`
- **In a live agent session**, answer in chat and name the same ID.

You can answer some or all questions; the others stay open. `yes` accepts the recommendation. Short
answers have at most five words. To postpone a question, write `defer Qn: <reason>`.

## Ready when it was asked

## Q1: Made-up callers

**Question:** Where do the few made-up callers in Calls as come from?

Why it matters: It decides how much is built, and whether two kinds of made-up callers can be confused.

**Recommended:** Option A: It is the smallest way. Simulated callers speak on their own, while Calls as only says who the tester pretends to be.

| Option | Description |
| --- | --- |
| A | Three names are built in, for example Anna, Ben and Chris. A new name that a tester writes counts for the next test and isn't added to the list |
| B | The entries of the Simulated callers page. They already exist, but each has a task and a way of speaking, which would have no effect when a person talks |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-008](spec.md).
Scope and premises: Calls as in Test Lab. The console already has a page Simulated callers. The limit is about 300 new lines of product code.

## Q2: Same name, two testers

**Question:** If two testers both choose Anna, are they two different callers?

Why it matters: With the memory of #738, a shared Anna would show one tester what another one said.

**Recommended:** Option A: No tester can read or spoil the tests of another one, and the same Anna still comes back for tests across calls.

| Option | Description |
| --- | --- |
| A | Yes. Each tester has their own Anna, and the same tester gets the same Anna again in the next test |
| B | No. Anna is the same caller for everybody, so a team can test one memory together and sees what the others said |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-003](spec.md).
Scope and premises: Reference of a made-up caller. Issue #738 gives made-up callers a memory of their own.

## Q3: Name after the test

**Question:** May the made-up name be kept with the details of a test for 30 days, for all editors and testers, but not in the export?

Why it matters: Until now, docs/security.md promises that the details and the export never say who called. A tester could type a real name by mistake.

**Recommended:** Option A: The issue asks for the name in the details. Without it in the file, nothing new leaves Allegro. The page says to use made-up names only.

| Option | Description |
| --- | --- |
| A | Yes. Everybody who can open the details sees the name, as long as the details are kept. The exported file leaves it out |
| B | Yes, and the exported file has it too. Then it can also be kept outside Allegro |
| C | Only the tester who ran the test sees it. That needs an additional check of the person and more code |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-011](spec.md).
Scope and premises: Made-up name in the details and the export of a test. Details of tests are kept for 30 days. Editors and testers can open the details. Editors can export them.

## Q4: Sentence without a caller

**Question:** If no caller was chosen, do the agents stay without a sentence about the level?

Why it matters: The issue says that everything stays as today without a caller, but also that the agents know the level.

**Recommended:** Option A: Nothing changes for existing conversations, and no tool needs a level yet. A later step can add the sentence for all.

| Option | Description |
| --- | --- |
| A | Yes. Without a caller, the instructions of the agents stay exactly as today. With a caller they always get the sentence, also for unknown |
| B | No. Every conversation gets "The caller isn't confirmed", also real calls. That changes what all agents get, and their quality has to be measured again |
| Short | Provide a different short answer (at most five words) |

Depends on: none. Covers: [FR-007](spec.md), [FR-014](spec.md).
Scope and premises: Level sentence for agents without a named caller. No tool needs a level in this step.

## Blocked

None.

## Settled

- Q1, Q2, Q3, Q4: Option A each, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/766#issuecomment-8307909458).

## Presentation record

```json
{
  "gate": "clarify",
  "revision": "commit:920bcc961af612395971dabd04cbefab85c9d0b9",
  "presentation_id": "P737A",
  "ready_ids": [
    "Q1",
    "Q2",
    "Q3",
    "Q4"
  ],
  "prior_ids": []
}
```
