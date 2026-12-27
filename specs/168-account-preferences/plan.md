# Implementation Plan: Console v2 · Account preferences

**Branch**: `copilot/feature-console-v2-account-preferences` | **Date**: 2026-12-27 | [Spec #168](spec.md)

## Summary

A small script in the page's head reads the stored zone and density before the first
paint. The account menu changes them, the existing time component shows every v2 time
in the chosen zone, and Compact changes spacing tokens. The server keeps sending UTC
and never learns the choices. See [decisions](research.md) and [data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction, data","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","integrity","transition","tasks","current scope"]}

## Technical Context

Existing Python 3.15 and Reflex management application on its existing Azure Container
Apps host. Two new entries in the browser's `localStorage`. No new service, dependency,
setting, endpoint or stored server data.

Rationale: The browser knows its zone, already keeps the theme, and has `Intl` for zones
and clock changes. Formatting on the server was rejected because the zone would leave
the browser. A time or menu library was rejected because `Intl` and the existing Radix
menu are enough.

## Design

Flow: Account button → Theme, Time zone or Density → choose → the open page changes at
once. **Choose from list** → dialog → type → choose → the dialog closes.

Layout: Three groups above Profile and Sign out, each with a heading and a mark at the
current choice. A zone from the list is named in the third Time zone entry. The menu
scrolls when the window is low, and the dialog fits 320 px.

Reading order: Theme, Time zone, Density, Profile, Sign out. In the dialog: title,
search field, number of matches, zones. On a page: the title, the zone, the times.

Accessible use: Each group is a named radio group, so arrow keys move, and the choice is
announced and marked by more than colour. The dialog works like the command palette's
search list: arrows, Enter, Escape, an announced number of matches or "No matching time
zone". Closing it returns the focus to the account button.

1. `components/preferences.py` (new): the storage names, the checks, the head script and
   the browser code that changes a choice. The script sets `data-time-zone` and
   `data-density` on the `html` element, the only place that other code reads.
   `management_app.py` adds it to the head for v2 only, beside the theme's style.
   If the browser refuses storage, the script puts a stand-in in memory in its place,
   filled with the entries that can still be read, because Reflex's own theme code
   otherwise takes the whole page down.
2. `components/profile.py`: the groups and the dialog in the v2 menu. Theme uses
   Reflex's existing mechanism, so the menu and the top-bar button always agree.
3. `components/time_display.py`: uses the chosen zone, or the browser's without one, as
   on the legacy pages. All times change when the choice changes. New: a day with its
   minute, the zone's place name, and a sentence that contains one time.
4. Times that the server formats today become moments: `state/conversations.py` and
   `pages/conversations.py`; `state/agent_history.py` and `pages/studio_inspector/history.py`;
   `services/overview_traffic.py`, `services/area_points.py`, `state/overview_traffic.py`,
   `components/charts.py` and `components/overview_traffic.py`. The chart measures its
   labels again when the zone changes. The "7 days" labels stay finished UTC days, and
   the subtitles say that the days are UTC. Cards that show times without a zone name it.
5. `theme.py`: vertical spacing tokens with today's sizes, and smaller ones under
   Compact. Components of v2 pages use them for vertical padding, margins and gaps, also
   where a fixed number stands today.
6. `docs/management-frontend.md`: preferences, the one way to show a time, density, and
   that copied and exported values stay in UTC.

`main` is merged before the first code change and before the last push. Times that
#419, #422, #428, #429 or #431 bring by then are included; the search in the source
finds them.

Checks: only what can break, listed in [quickstart](quickstart.md). Browser tests wait
for what the page shows, never for a time. Then pytest, `ci.py quick`, `ci.py check`
(Ruff, mypy, documentation) and CI, including the existing contrast and axe checks.

**For the approver:** the plan comment asked to change only the existing spacing tokens.
They also set horizontal gaps, dots and the 24 px minimum of targets, so shrinking them
would break FR-008. The plan adds vertical ones and leaves the existing ones as they
are ([decision](research.md)).

## Constitution Check

Before and after design: no violation. No sensitive data, access or infrastructure
changes (II, VIII; Standard under X). Nothing new is logged (VII). Tests come first (IX),
docs change with the code (III), and the menu meets WCAG 2.2 AA (XVII). Existing
facilities are used (XVI). A person approves before code (XI). No shared harness file
changes (XIII). v2 is off by default, and reverting the change undoes it.
