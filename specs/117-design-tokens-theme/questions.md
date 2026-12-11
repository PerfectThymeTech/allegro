---
feature: 117-design-tokens-theme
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

## Q1: What today's pages look like after this feature

**Question:** Should today's pages keep their current layout and take on only the v2 colours, fonts, radii and shadows, with the screenshots read as the token look only and the theme button placed left of **User Profile** in today's top bar? (User Story 5, FR-024)

Why it matters: the issue asks for "no layout change" but also says every
layout size comes from a token, and the design's sizes differ from today's
(sidebar 236 px instead of 232 px, a 56 px top bar, a 64 px icon rail at
≤1180 px). The answer decides whether the browser tests' layout assertions
change in this feature or in #127.

**Recommended:** Option A: it matches the issue's "Today's pages look v2 but
keep their layout" and leaves every layout change to #127 (App shell v2), so the
existing frame and shell tests keep passing unchanged.

| Option | Description |
| --- | --- |
| A | Colours, fonts, radii and shadows only. `--nav-w`, `--top-h` and the breakpoints are defined as tokens, but today's sidebar and top bar keep their sizes until #127 applies them. The toggle sits left of **User Profile**. |
| B | Also apply the token sizes now: a 236 px sidebar and a 56 px top bar (small layout change; the icon rail at ≤1180 px stays with #127). |
| C | Apply all layout tokens now, including the 64 px icon rail at ≤1180 px. |
| Short | Provide a different short answer (<=5 words) |

## Q2: Which theme a first-time visitor sees

**Question:** When the browser has no stored theme choice, should the console follow the operating-system preference (light when the system doesn't say), or always start dark as the prototype does? (FR-005, Edge Cases)

Why it matters: it decides what a first-time visitor and every browser test
without a stored choice see, and whether the "system default" browser test
expects light, dark, or the emulated system setting.

**Recommended:** Option A: the issue's user story 2 ("my operating system is
set to light, the console opens light the first time") and its scope ("theme
resolution: stored, then system") both describe this, and browsers report
light when the user set no preference.

| Option | Description |
| --- | --- |
| A | Follow the operating system; use light when the system reports no dark preference. |
| B | Follow the operating system; use dark when the system reports no preference. |
| C | Always start dark (the prototype's behaviour); the operating system is ignored. |
| Short | Provide a different short answer (<=5 words) |

## Q3: How control borders reach 3:1

**Question:** Should control borders (inputs, select triggers, search buttons, steppers, segmented controls) and graph node outlines get their own tokens that reach 3:1, while `--line`, `--line-soft` and `--line-strong` keep the design's subtle values for decorative dividers? (FR-016)

Why it matters: today `--line` measures 1.2–1.6:1, `--line-strong` 1.5–2.0:1
and `--node-line` 1.2–1.8:1. WCAG 1.4.11 needs 3:1 only where the border is the
only cue that identifies a control. Raising the shared line tokens makes every
divider and card edge visibly heavier; separate tokens keep the design's look
but add names that later issues (#123, #136) must use.

**Recommended:** Option A: it keeps the design's decorative lines as drawn,
fixes exactly the borders that WCAG 1.4.11 covers, and gives #123 and #136 an
explicit token whose contrast the test protects.

| Option | Description |
| --- | --- |
| A | Add control-border tokens (for example `--control-line`) that reach 3:1, and raise `--node-line` to 3:1; `--line`, `--line-soft` and `--line-strong` stay decorative at the design's values. |
| B | Raise `--line-strong` and `--node-line` to 3:1 and require controls to use `--line-strong`; `--line` and `--line-soft` stay decorative. |
| C | Raise all three line tokens and `--node-line` to 3:1, so every divider and border meets 3:1. |
| Short | Provide a different short answer (<=5 words) |

## Q4: The `?theme=` link parameter

**Question:** Should this feature build the prototype's `?theme=` link parameter, which opens the console in a named theme? (FR-013)

Why it matters: a link parameter lets a shared link or a test pick the theme,
but it adds a second input to the theme resolution and needs rules for whether
it overrides or replaces the user's stored choice.

**Recommended:** Option A: the stored choice and the operating-system
preference cover the user stories, browser tests can set the system preference
or the stored value directly, and a link should not change a personal
preference.

| Option | Description |
| --- | --- |
| A | Don't build it. |
| B | Build it as a one-time override for that page load; the stored choice stays unchanged. |
| C | Build it and store the linked theme as the user's choice. |
| Short | Provide a different short answer (<=5 words) |

## Q5: The theme button on the Login and No access views

**Question:** Should the Login and **No access** views, which have no top bar today, also offer the theme button, or only follow the stored choice and the operating system? (FR-006)

Why it matters: a signed-out user who dislikes the system theme can change it
only after signing in unless these views get a button, and a new button there
changes their structure, which User Story 5 otherwise keeps unchanged.

**Recommended:** Option A: the issue places the toggle in the top bar, keeps
these views' structure unchanged, and leaves the shell to #127.

| Option | Description |
| --- | --- |
| A | No button there; they use the stored choice or the operating system. |
| B | Add the same theme button in the top-right corner of the Login and No access views. |
| Short | Provide a different short answer (<=5 words) |

## Answers

@marvinbuss answered in PR comment 7619256737: `Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`.
The answers are integrated in `spec.md` under **Clarifications**, Session 2026-12-11.
