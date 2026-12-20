---
feature: 132-test-lab-conversation
gate: clarify
round: 1
status: answered
---

# Answered questions: revised Test Lab, clarify round 1

[Q1: A, Q2: A](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7896975645)
are recorded in the [specification](spec.md#clarifications). No implementation
approval was given.

The [five earlier questions](https://github.com/PerfectThymeTech/allegro/blob/6b2d34d6bf07513610f95c49c93fe63bca00cc8e/specs/132-test-lab-conversation/questions.md)
were superseded without answers.

## Q1: Conversation layout

**Question:** Should the session bar, conversation and composer stay together, with “Behind the scenes” beside them on wide screens and below them at 1180 px or less? (FR-009)

Why it matters: Testers should see the channel, elapsed time and current agent at a glance while reading or replying.

**Recommended:** Option A - Keep the conversation first and the Trace and Session tabs secondary, as proposed in the issue. Follow the shell's mobile navigation below 768 px.

| Option | Description |
| --- | --- |
| A | Keep the bar above the thread and the composer below it. Put the panel on the right, stacking below at 1180 px or less. |
| B | Put the panel below the conversation at all widths, giving the thread the full width. |

## Q2: Tester-only access to agent names

**Question:** Should testers without editor access receive any agent names they cannot already see? (FR-005)

Why it matters: A handover can reveal a name from the tested revision that the tester was not previously allowed to read.

**Recommended:** Option A - Keep current permissions. Show an authorized display name when available and a neutral agent label otherwise, never a raw ID or editor configuration.

| Option | Description |
| --- | --- |
| A | No new disclosure. Use only names already authorized for that tester. |
| B | Allow only participating agents' display names as they become active, subject to privacy review. No directory or other configuration. |
