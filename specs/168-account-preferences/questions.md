---
feature: 168-account-preferences
gate: clarify
round: 1
status: answered
presentation_id: P168-C1
---

# Open questions: clarify round 1

Two decisions about the [specification](https://github.com/PerfectThymeTech/allegro/blob/ea9b8426ffc4bc879d3fc08c7cd5275c68559588/specs/168-account-preferences/spec.md) need a person. Answer them in one
comment on [the pull request](https://github.com/PerfectThymeTech/allegro/pull/436),
starting with `@copilot` and the presentation ID **P168-C1**:

- `@copilot P168-C1 Q1: A, Q2: A` picks options.
- `@copilot P168-C1 Q1: yes, Q2: yes` accepts the recommendations.

Questions you leave out stay open. You can also answer in a live agent session.

Two notes before you answer:

- The issue says that every time is in UTC. Most v2 times already use the
  browser's zone. The Conversations list, the Studio History tab and the Overview
  chart don't yet. "Coming soon" is only in the legacy console, which stays as it is.
- I chose the menu's structure myself, because the issue says to follow the
  existing menu: three groups above Profile and Sign out, with a dialog for the
  searchable list of zones. Each card or table names its zone once, as in the
  picture. The top bar keeps its light/dark button. Say so in your comment if you
  want something else.

## Ready

## Q1: Days on the Overview

**Question:** Should "24 h" and "7 days" on the Overview keep meaning UTC days when a person reads times in another zone? (FR-007)

Why it matters: "24 h" counts from midnight UTC today, and "7 days" has one point per UTC day. In Stockholm in winter, that day starts at 01:00. The issue wants every time in the chosen zone, but also no new API and no server-side data.

**Recommended:** Option A: Everyone sees the same numbers for the same period, the chart's times still follow the chosen zone, and the zone never leaves the browser.

| Option | Description |
| --- | --- |
| A | Keep UTC days and say so on the page. The chart's clock times (axis, hover text, sentences) use the chosen zone, so "24 h" starts at 01:00 in Stockholm. The "7 days" points stay labelled as UTC days. |
| B | Use days in the chosen zone. The browser then has to tell the server where the person's day starts, and two people can see different totals. Zones that are half an hour off are only accurate to the hour. |
| C | Leave the whole chart in UTC, labelled as today. This is the least work, but the chart becomes an exception to "every absolute time". |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/ea9b8426ffc4bc879d3fc08c7cd5275c68559588/specs/168-account-preferences/spec.md#functional-requirements).

Scope: The figures, chart, sentences and screen-reader text of the Overview's ranges "24 h" and "7 days"; "1 h" isn't affected.
Premises: The metrics API groups by UTC hour or UTC day and takes no time zone; The issue rules out a new API and server-side data, and the time zone must never be logged.
Consequences: A and C keep the time zone in the browser. B sends a day start that reveals the zone's offset, needs a privacy check, and splits the shared 60-second cache by zone.

**Answer:** A ([comment](https://github.com/PerfectThymeTech/allegro/pull/436#issuecomment-8115612964)). Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision of @marvinbuss.

## Q2: Shared browsers

**Question:** Should the choices belong to the browser, so that everyone who signs in there shares them, instead of to each signed-in person? (FR-010)

Why it matters: On a shared computer, the next person would otherwise read times in a zone that someone else chose, although the page names it.

**Recommended:** Option A: The theme already works this way, the issue asks for "the same browser", and the choices can apply before sign-in is known.

| Option | Description |
| --- | --- |
| A | Per browser: one set of choices for everyone who uses it, also after signing out, like the theme today. |
| B | Per signed-in person in this browser: time zone and density are kept separately for each person, and the theme stays per browser. The defaults can show briefly until sign-in is known. |

Depends on: none. Covers: [FR-010](https://github.com/PerfectThymeTech/allegro/blob/ea9b8426ffc4bc879d3fc08c7cd5275c68559588/specs/168-account-preferences/spec.md#functional-requirements).

Scope: Where the browser keeps time zone and density, and when they apply.
Premises: The theme is already kept per browser; The choices are never stored on the server.
Consequences: A needs no user identifier in storage. B stores one next to the choices and must avoid showing another zone first.

**Answer:** A ([comment](https://github.com/PerfectThymeTech/allegro/pull/436#issuecomment-8115612964)). Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision of @marvinbuss.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:ea9b8426ffc4bc879d3fc08c7cd5275c68559588", "presentation_id": "P168-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
