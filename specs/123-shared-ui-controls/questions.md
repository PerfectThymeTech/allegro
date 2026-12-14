---
feature: 123-shared-ui-controls
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1's five answers are in the spec's **Clarifications** section. The
fresh scan after them found two decisions left. It also fixed two things that
needed no decision: SC-002 now asks only enabled gallery controls to be
operable (disabled and busy examples must refuse activation), and FR-010 says
the switch keeps its 34×20 px look with a clickable area of at least 24×24 px,
as FR-023 already requires. The look of the select trigger's open list isn't
in the design; `/speckit-plan` derives it from the tokens. Q1 can't be
deferred: it decides what this feature builds.

## Q1: Parts owned by #124 until it merges

**Question:** Until #124 (layout and data display) merges, what should this
feature's controls and gallery use for the parts #124 owns: the design icons
the controls need (`i-shield` in the gating chip, `i-chev-d` in the select
trigger, `i-play`, `i-stop`, the spinner and 14 px button icons) and the cards
and tiles around the three gallery compositions? (Assumptions; User Story 5,
scenario 6)

Why it matters: the controls can't render their built-in icons, and the
compositions can't match the screenshots, without #124's parts. #124 is a
draft (PR #188), and its own spec already uses the "whichever merges second
switches" rule for this feature's small button (its FR-035).

**Recommended:** Option A: neither feature waits for the other or builds the
other's parts. The controls take their icons from the owner, so the later
switch to #124's icons is small, and the stand-ins are visible only in the
gallery.

| Option | Description |
| --- | --- |
| A | Stand-ins: built-in icons come from the console's existing icon library, and the compositions sit in plain gallery containers in place of cards and tiles; whichever of #124 and this feature merges second switches them to #124's icons, cards and tiles |
| B | Wait: implement this feature only after #124 merges, and use its icons, cards and tiles from the start |
| C | Build here: this feature adds the few design icons it needs (shield, chevron, play, stop, spinner) and uses plain containers until #124 merges; #124 then takes those icons over |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7710774009): A. Use existing library icons temporarily and plain gallery containers in place of cards and tiles. Whichever PR (#188 or #189) merges second must complete the switch to #124's shared icons, cards and tiles. No duplicate icon implementation or dependency on waiting for the other PR before work can begin.

## Q2: Slider keys from a value between steps

**Question:** When a slider shows a value that isn't on a step (it came from
stored data, for example 47 s on a 5 s step), where should the keys take it?
(Edge Cases; FR-011)

Why it matters: the browser tests assert the value after each key, and the
issue only says "one step" and "ten steps" from a value on a step.

**Recommended:** Option A: every key lands on a step in the direction pressed
and never skips one, the "one step" and "ten steps" of the issue still hold
counting from that first step, and Home and End are unchanged.

| Option | Description |
| --- | --- |
| A | Arrow keys go to the next step in that direction (from 47: Right gives 50, Left 45); Page Up and Page Down go to the tenth step in that direction, or the limit (from 47: Page Up gives 95); Home and End go to the minimum and maximum |
| B | Every key adds or subtracts whole steps from the current value and then rounds to the nearest step (from 47: Right gives 50, Left 40); Home and End go to the minimum and maximum |
| C | The slider shows the value rounded to the nearest step as soon as it loads (47 shows as 45), so every key moves whole steps from there; nothing is saved until the user changes it |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7710774009): A. Show the stored off-step value until interaction. Arrow keys move to the next step in the requested direction (47 on a 5-second step: Right 50, Left 45). Page Up/Down move to the tenth step in that direction, capped at the limit (47 to 95 on Page Up). Home/End go to min/max.
