---
feature: 124-ui-display-components
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1 (5 answers from PR comment 7709379394) is recorded in the spec's
`## Clarifications` section.

## Q1: How the Status page shows its times

**Question:** Once the Status page's check, last-success and last-call times use the shared formatter, how should each of them read? (FR-028, User Story 6 scenario 4)

Why it matters: it is the only product page whose look changes in this feature, and its browser tests assert the exact text.

**Recommended:** Option A: it changes only the values, keeps the layout that #135 will redesign anyway, keeps the second-level precision the page shows today, and each value still names its zone, as the UTC text does now.

| Option | Description |
| --- | --- |
| A | Every time shows a short date, a 24-hour time with seconds and the zone's short name in place of today's UTC text: in a Berlin browser, a check at 10:00 UTC reads "11 Nov, 11:00:00 CET" and a last call "Succeeded at 11 Nov, 10:58:12 CET". The layout doesn't change |
| B | Like A, but without the zone on each value ("11 Nov, 11:00:00"); the page names the zone once under its title ("Times in CET") |
| C | As on the design's Service health card: today's instants show only the time ("11:00"), older ones only the short date ("7 Dec"), and the page names the zone once ("Times in CET") |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7710774002): A. Every Status time shows a short date, a 24-hour time with seconds and the short zone name in the browser's time zone (for example "11 Nov, 11:00:00 CET"); the layout stays.

## Q2: Dates from another year

**Question:** Should a short date show the year when the instant isn't in the current year, for example "7 Dec 2025" for a last success or audit entry from last year? (FR-028)

Why it matters: the design only shows recent dates ("7 Dec"); without a rule, an old date reads as this year's, and the formatter tests need to know which shape to expect.

**Recommended:** Option A: recent dates keep the design's short shape, and an older one can't be mistaken for this year's.

| Option | Description |
| --- | --- |
| A | Add the year only when the instant isn't in the current year (in the browser's time zone): "7 Dec 2025" |
| B | Never add the year: always "7 Dec", as in the design |
| C | Always add the year: "7 Dec 2026" |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7710774002): A. The year is added only when the instant falls outside the current year in the browser's time zone.

## Q3: How the gallery shows both themes

**Question:** Should the gallery show one theme at a time and follow the console's theme switch, or show the dark and light themes side by side on the same page? (FR-032, SC-001)

Why it matters: today a theme applies to the whole page (#117), so side by side needs the theme colours to apply to part of a page, which changes #117's theme code; it also decides how the gallery tests cover both themes.

**Recommended:** Option A: it keeps #117's theme code as it is and checks each component in both themes through the same switch users have; side by side would be a gallery-only change to shared theme code.

| Option | Description |
| --- | --- |
| A | One theme at a time: the gallery follows the console's theme switch, and the tests check every component in each theme |
| B | Side by side: the gallery shows every component twice, once in each theme, on the same page |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7710774002): A. One theme at a time through the console's existing theme switch; every component is checked in both themes.

## Recorded dependency: coordination with #123 (PR #189)

The same comment recorded a decision, not a question: on PR #189 the
maintainer chose temporary icons from the existing library and plain gallery
containers for #123. Whichever of PR #188 and PR #189 merges second completes
the switch of #123's controls and gallery to this feature's shared icons,
cards and tiles, like the small-button handoff for **Retry**. The spec records
it in `## Clarifications`, FR-035 and FR-036.
