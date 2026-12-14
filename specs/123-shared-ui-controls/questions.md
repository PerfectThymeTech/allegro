---
feature: 123-shared-ui-controls
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

The issue's open question "Restyled Radix primitives or custom components" is
an implementation choice, so `/speckit-plan` answers it (with the rejected
alternative and its reason). The spec fixes the behaviour either way, for
example that the segmented control reports its options as pressed and that
the tabs follow the tab list pattern. Q1 can't be deferred: it decides what
the gallery shows.

## Q1: Gallery layout

**Question:** Should the gallery be one "Actions and form controls" section,
grouped by control family, showing one theme at a time with the existing
theme button, and ending with three sample compositions that rebuild the
issue's screenshots from the new controls? (FR-029, User Story 5)

Why it matters: the gallery is how reviewers and browser tests see every
variant and state, and #124 and #128 add their sections next to it.

**Recommended:** Option A: grouping by family (Buttons; Chips, badges and
dots; Segmented control and tabs; Switch, slider and stepper; Fields, inputs,
select trigger and textareas; Key hints and toast) lets a reader compare
variants side by side, and each row lists the states (default, hover, focus,
disabled, busy, invalid, over limit) as labelled examples. Switching themes
with the real theme button tests the same path users take, and the three
compositions show at a glance that the controls fit together as in the
screenshots (sample data only).

| Option | Description |
| --- | --- |
| A | One section grouped by family, states as labelled examples in each row, one theme at a time through the theme button, plus three compositions that rebuild the screenshots |
| B | Like A, but without the compositions (controls only) |
| C | Like A, but render the whole section twice, dark and light side by side, without using the theme button |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7709379412): A. One gallery section grouped by control family with labelled states, one theme at a time using the existing theme button, plus all three screenshot compositions with sample data.

## Q2: Existing pages

**Question:** Should today's pages switch to the new controls in this feature,
or should this feature only build the controls and the gallery and leave
today's pages unchanged? (Scope)

Why it matters: switching changes the frame, the profile dialog, the Test,
Status and Settings pages and their browser tests now; leaving them lets the
v2 page issues (#127, #132, #135, #137 and later) adopt the controls when they
rebuild those pages.

**Recommended:** Option A: the issue's scope lists only the controls and the
gallery, the v2 page issues rebuild those pages anyway, and not touching them
avoids conflicts with #124 and #127, which run in parallel. The existing
`.caller-button` and `.caller-input` styles stay until the page issues
remove them.

| Option | Description |
| --- | --- |
| A | Build the controls and the gallery only; today's pages stay unchanged and adopt the controls in their own v2 issues |
| B | Also replace today's buttons and inputs (frame, profile dialog, Test, Status and Settings pages) with the new controls, keeping each page's layout |
| C | Replace only the frame's sign-in, sign-out and Retry buttons and the profile dialog's buttons |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7709379412): A. New controls and gallery only. Existing pages adopt the controls during their own v2 redesigns, not here.

## Q3: Disabled look

**Question:** How should disabled controls (buttons, inputs, switches,
sliders, steppers, segmented options, tabs) look? (FR-004)

Why it matters: the design has no disabled state, and every later screen uses
it; WCAG exempts disabled controls from the contrast minimum, but low-vision
users still need to read what is unavailable.

**Recommended:** Option B: token-based muting keeps the label readable
(at least 4.5:1, checked by the contrast test), works the same in both themes
and in forced colours, and still clearly differs from the enabled look
because the gradient, shadow and hover go away.

| Option | Description |
| --- | --- |
| A | The whole control at 50% opacity, a not-allowed pointer, no hover change (text may fall below 4.5:1, which WCAG allows for disabled controls) |
| B | Muted with tokens: `--surface-3` fill, `--fg-subtle` text and icon, `--line` border, no gradient, shadow or hover change, a not-allowed pointer; text still measures 4.5:1 |
| C | Like B, and each disabled control also shows a short hint that says why it is unavailable (owner-supplied) |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7709379412): B. Use muted theme tokens (`--surface-3` fill, `--fg-subtle` label and icon, `--line` border) with at least 4.5:1 text contrast, no gradient, shadow or hover change, and a not-allowed pointer.

## Q4: Byte-counter warning threshold

**Question:** From which point should a byte counter turn to the warning
colour? (User Story 2, scenario 3; FR-016)

Why it matters: the threshold decides when editors get an early hint and is
tested at its exact boundary.

**Recommended:** Option A: 90% is what the issue's acceptance criteria state,
and for the largest limits (12,288 bytes) it still leaves over 1,200 bytes of
warning.

| Option | Description |
| --- | --- |
| A | From 90% of the limit (for example 3,687 of 4,096 bytes, rounded up) |
| B | From 80% of the limit |
| C | When 256 bytes or fewer remain, whatever the limit |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7709379412): A. Start the byte-counter warning at 90% of the limit, rounded up (3,687 for 4,096 bytes).

## Q5: Toast timing

**Question:** Should a toast stay visible while the pointer is over it, or
always hide after about 3.4 s? (User Story 4, scenario 4)

Why it matters: slower readers may not finish a 3.4 s message; the toast never
holds unique information, and it never takes focus.

**Recommended:** Option A: pausing on hover helps slower readers at no cost,
and because the toast has no focusable content and never takes focus (FR-021),
there's no keyboard focus to pause on; the status region announces each toast
once either way.

| Option | Description |
| --- | --- |
| A | Pause the hide timer while the pointer is over the toast; restart the full 3.4 s when it leaves |
| B | No pause; always hide after about 3.4 s |
| C | Add a Close button to the toast; pause while the pointer is over it or focus is on the button (the toast still never takes focus by itself) |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by
saying "yes" or "recommended", or provide your own short answer.

**Answer** (@marvinbuss, PR comment 7709379412): A. Pause toast dismissal on hover and restart the full 3.4 seconds on pointer leave. Announce once without taking focus.
