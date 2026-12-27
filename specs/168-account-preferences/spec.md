# Feature Specification: Console v2 · Account preferences

**Feature Branch**: `copilot/feature-console-v2-account-preferences`

**Issue**: #168 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: The v2 account menu offers only Profile and Sign out. Many v2
times already use the browser's zone, but the Conversations list, the Studio
History tab and the Overview chart show UTC. Nobody can choose a zone or a
denser layout, and "match system" can't be chosen again after using the
light/dark button.

**Expected**: The v2 account menu offers Theme, Time zone and Density. Every
absolute time on the v2 pages follows the chosen zone, and the page names it.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 account menu people choose theme, time zone and density; the choices apply at once, are kept in the browser, and every absolute time on the v2 pages uses the chosen zone and names it.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #168 changes the account menu, times and spacing that every console user sees."},
    "intentChanged": {"value": "yes", "fact": "The Conversations list, the Studio History tab and the Overview chart show UTC by design today and will follow the chosen zone."},
    "interaction": {"value": "yes", "fact": "New choices in the account menu, a searchable list of time zones, and a compact layout, with keyboard and narrow-window behavior."},
    "interface": {"value": "no", "fact": "Issue #168 rules out a new API. The existing metrics contract stays as it is."},
    "data": {"value": "yes", "fact": "Two new choices (time zone and density) are stored in the browser. Nothing is stored on the server."},
    "access": {"value": "no", "fact": "Issue #168 rules out new permissions, and every signed-in user has the account menu."},
    "security": {"value": "no", "fact": "The choices only affect display. A stored value is checked against the known choices before use."},
    "privacy": {"value": "no", "fact": "A time zone hints at where a person is, but it never leaves the browser: Overview days stay UTC days (P168-C1 Q1 A)."},
    "breaking": {"value": "no", "fact": "The legacy console stays as it is, and the v2 shell is off by default."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten except the person's own earlier choice."},
    "irreversible": {"value": "no", "fact": "Every choice can be changed back in the same menu."}
  }
}
```

Acceptance scenarios: first visit; each theme, zone and density choice; searching a zone; reload; unreadable or unknown stored choice; daylight-saving change; every v2 page with times; compact on every v2 page; keyboard and narrow windows; both themes; legacy console unchanged.

## Clarifications

### Session 2026-12-27

Copilot decided the answers to Q1 and Q2 (P168-C1) under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
They were posted from @marvinbuss's account and aren't his personal decisions.

- Q: Should "24 h" and "7 days" on the Overview keep meaning UTC days? → A: Yes, and the page says so. The chart's clock times follow the chosen zone ([Q1](https://github.com/PerfectThymeTech/allegro/pull/436#issuecomment-8115612964)).
- Q: Do the choices belong to the browser or to each signed-in person? → A: To the browser, like the theme today ([Q2](https://github.com/PerfectThymeTech/allegro/pull/436#issuecomment-8115612964)).
- Q: How is the zone named where one name covers several times? → A: By its place name, such as "Europe/Stockholm", because a short name like CET is wrong for times on the other side of a clock change. A single time can keep its short name (agent decision Q3).
- Q: Is the zone's name read before or after the times? → A: Before them, in the subtitle or column heading, as in the picture (agent decision Q6).
- Q: What applies when the browser's storage is full but can still be read? → A: The saved choices; a new choice lasts until the reload (agent decision Q4).

Visual decision: The existing account menu gets three groups above Profile and Sign out, in the order Theme, Time zone, Density, each with its current choice marked. Time zone offers Browser, UTC and a third entry that opens a searchable list in a dialog, so that it also fits narrow windows. Each card or table with absolute times names the zone once, as in the picture ("times in CET"). The same comment confirmed this structure. Reading order: menu group, current choice, other choices; on a page the title, the zone's name, then the times (agent decision Q6).

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read times in my time zone (Priority: P1)

An operator in Stockholm sees local times without setting anything. A colleague
chooses UTC to match reports.

**Independent Test**: Open every v2 page that shows times with the browser in
Stockholm, then choose UTC and another zone from the list.

1. **Given** no stored choice, **When** a v2 page shows an absolute time, **Then**
   it is in the browser's zone and the page names that zone.
2. **Given** the account menu, **When** the person chooses UTC, **Then** every
   absolute time on the open page changes at once and the named zone is UTC.
3. **Given** the list of zones, **When** the person types part of a place name,
   **Then** matching zones remain, and choosing one applies it. If none match, the
   list says so.
4. **Given** a chosen zone, **When** the page is reloaded, **Then** it still applies
   and no other zone's times are shown first.
5. **Given** a zone with daylight saving time, **Then** each time uses the offset
   that applied at that moment, and the named zone is right for every time it covers.

### User Story 2 - See more rows (Priority: P2)

An editor on a small laptop chooses Compact.

**Independent Test**: Compare every v2 page in both densities, on wide and
narrow windows.

1. **Given** Comfortable, **When** the person chooses Compact, **Then** vertical
   spacing shrinks at once and more rows of a table fit. Horizontal spacing and
   text sizes stay the same.
2. **Given** Compact, **Then** nothing is hidden or overlaps, and every target is at
   least 24 by 24 px.
3. **Given** a reload, **Then** Compact still applies.

### User Story 3 - Choose the theme in the menu (Priority: P2)

A person chooses light, dark or match system.

**Independent Test**: Choose each theme, then change the system's theme.

1. **Given** Match system, **When** the system changes between light and dark,
   **Then** the console follows.
2. **Given** Light or Dark, **When** the system changes, **Then** the console keeps
   the choice, also after a reload.
3. **Given** the light/dark button in the top bar, **When** it is used, **Then** the
   menu marks the new choice.

### Edge Cases

- The browser refuses storage: choices apply until the page is reloaded, then the
  defaults return, or the saved choices if they can still be read. No error blocks
  the page.
- A stored choice is damaged or names a zone the browser doesn't know: that choice
  falls back to its default, and the others stay.
- Two zones share a short name, such as CST: the list shows the full place name.
- A zone is half an hour off: times on the chart's axis show the real minutes.
- A missing or invalid time stays a dash, as today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Menu**: The v2 account menu offers Theme (light, dark, match system),
  Time zone (browser, UTC, or a searchable list) and Density (comfortable,
  compact), and marks each current choice by more than colour.
- **FR-002 Defaults**: Without a usable choice, Theme matches the system, Time zone
  is the browser's and Density is Comfortable.
- **FR-003 Times**: Every absolute time on the v2 pages that exist when this merges
  uses the chosen zone and 24-hour time. This includes the Conversations list, the
  Studio History tab and the Overview chart with its hover text, sentences and
  screen-reader text. Durations and relative times stay as they are.
- **FR-004 Zone named**: Each card or table with absolute times names their zone
  once, or each time carries it. The name is correct for every time it covers, so a
  name for several times is the zone's place name (agent decision Q3).
- **FR-005 One way**: All v2 pages format times in one shared way, which later
  pages use too.
- **FR-006 UTC outside the page**: Values that the console copies or exports for the
  person stay in UTC.
- **FR-007 Overview days**: "24 h" and "7 days" keep meaning UTC days for everyone,
  and the page says so. The "7 days" points stay labelled as UTC days; the clock
  times of "1 h" and "24 h" follow the chosen zone (Q1).
- **FR-008 Compact**: Compact reduces only vertical spacing on all v2 pages. Nothing
  is hidden or overlaps, and every target stays at least 24 by 24 px.
- **FR-009 At once**: A choice applies to the open page at once and without losing
  unsaved work.
- **FR-010 Kept**: The browser keeps one set of choices for everyone who uses it,
  across reloads, pages and sign-outs, and applies them before the first paint (Q2).
- **FR-011 Private**: The choices aren't stored on the server. The time zone is never
  sent to it and never appears in logs, metrics or traces.
- **FR-012 Accessibility**: The menu and the zone list work by keyboard and from the
  narrow layouts, return the focus when they close, and meet WCAG 2.2 AA in both
  themes and both densities.
- **FR-013 Legacy**: The legacy console looks and behaves exactly as before.

### Key Entities

- **Preference**: One of theme, time zone or density, with its default and the
  person's choice, kept in the browser.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the browser in Stockholm and nothing chosen, every absolute time
  on the v2 pages shows Stockholm time and has a named zone. After choosing UTC, the
  same is true for UTC.
- **SC-002**: At the same window size, Compact shows more rows of a long table than
  Comfortable, and no page has an overlap, hidden content or a target below 24 px.
- **SC-003**: All three choices survive a reload. With damaged or blocked storage,
  every v2 page still opens with the defaults.
- **SC-004**: One keyboard-only journey through all three choices passes in both
  themes and from a narrow window, and the existing contrast tests pass.
- **SC-005**: No request to the server contains the chosen time zone.

## Assumptions

- #135 and #138 are merged, so their times are included. Pages from open pull
  requests join if they merge first; otherwise they use the shared way themselves.
- The top bar keeps its light/dark button. It chooses light or dark; Match system is
  only in the menu.
- Text that a person selects and copies by hand is copied as shown. FR-006 is about
  the console's own copy and export functions; none contains a time today.
- Other open tabs may show a new choice only after a reload.
- The agent graph keeps its node sizes and positions in Compact.
- The legacy Status page shares the way times are shown today and keeps the
  browser's zone.
- Out of scope: preferences that follow a person to another browser, language, the
  legacy console and its "Coming soon" dialog, and new exports.
