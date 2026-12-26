---
feature: 163-studio-prompt-stack
gate: clarify
round: 1
status: open
presentation_id: P163-C1
---

# Open questions: clarify round 1

Presentation ID: **P163-C1**. These questions are about the
[specification](spec.md) at `SPEC_REVISION`. Answer in one comment on the pull
request, for example `@copilot P163-C1 Q1: A, Q2: A, Q3: A`, or in a live agent
session. `yes` accepts a recommendation, for example `Q1: yes`. Questions you
leave out stay open.

## Ready

## Q1: Layout and reading order

**Question:** Should the Instructions tab read from top to bottom as name and community, the Voice/Text switch, the stack with its total, the handover description and then the two buttons, with the standard system bar under the canvas?

Why it matters: this order is what gets built and tested. The images leave out
name and community, but #150 keeps every control in the tabs.

**Recommended:** Option A: it follows the images and keeps the two fields they leave out.

| Option | Description |
| --- | --- |
| A | Yes, in this order |
| B | Same, but name and community at the bottom |
| C | Voice and text stacks at the same time, without a switch |

Depends on: none. Covers: FR-001 to FR-009.

## Q2: Diagram

**Question:** Does this feature need its own diagram in the documentation?

Why it matters: a diagram has to be kept current with every later change.

**Recommended:** Option A: the page itself shows the order, and the configuration guide already describes it in text.

| Option | Description |
| --- | --- |
| A | No, update the text of the two guides |
| B | Yes, add a diagram of the voice and text layers |

Depends on: none. Covers: the diagram decision.

## Q3: Limit in the other mode

**Question:** If the agent is over the limit only in the mode that is not selected, should the tab warn about that too?

Why it matters: publishing checks voice and text. An editor who looks only at
Text could otherwise miss that a long voice addition blocks publishing.

**Recommended:** Option A: publishing is refused if either mode is over the limit.

| Option | Description |
| --- | --- |
| A | Yes, name the mode in the warning |
| B | No, warn only for the selected mode |

Depends on: none. Covers: FR-005 and SC-002.
