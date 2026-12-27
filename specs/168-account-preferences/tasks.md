# Tasks: Console v2 · Account preferences

Commands are in [quickstart](quickstart.md). Write the tests first within each task.
Record observations with `gates.py log` or in the pull request, never here. Paths
without a folder are below `code/management/management_app/`. Browser tests wait for what
the page shows, never for a time. Merge `main` before the first code change and before
the last push.

## Phase 1: US3 — preferences and menu (P2, needed by the other stories)

Independent test: choose a theme, zone and density by keyboard, reload, and damage or
block the storage.

- [ ] T001 [US3] Choose and keep the three preferences (FR-001, FR-002, FR-009 to FR-013, SC-003 to SC-005). First add `code/management/tests/browser/test_preferences.py` with the storage, first paint, theme, unsaved work, privacy and keyboard journey cases of the [quickstart](quickstart.md), including a search without a match and the focus after the dialog closes; the journey runs in both themes from a 320 px window with the existing contrast and axe checks. Extend the composition tests: the legacy shell has no head script. Then add `components/preferences.py` with the checks of [data](data-model.md) (`Preference.theme`, `Preference.timeZone` and `Preference.density`), add its script to the head in `management_app.py` for v2 only, add the groups and the zone dialog to the v2 menu in `components/profile.py`, and let `components/time_display.py` use the chosen zone and update at once.
  Check: the new browser tests, the existing tests of the frame, theme and times, and `ci.py quick` pass; the legacy menu is unchanged.

## Phase 2: US1 — read times in my time zone (P1)

Independent test: open every v2 page with times in a Stockholm browser, then choose UTC
and a zone that is half an hour off.

- [ ] T002 [US1] Show every absolute v2 time through the shared component and name its zone (FR-003 to FR-007, SC-001). First add `code/management/tests/unit/test_time_source.py`, which searches the v2 pages, components, state and services for times formatted in another way or copied for the person, and names each legacy exception; add summer and winter time and the half-hour zone to `code/management/tests/browser/test_preferences.py`, on Conversations and on the Overview chart with its marks, sentence, table and screen-reader text; and change the existing unit and browser tests that expect UTC texts. Then send moments ([data](data-model.md), `Moment.instant` and `Moment.text`) from `state/conversations.py`, `state/agent_history.py`, `services/overview_traffic.py`, `services/area_points.py` and `state/overview_traffic.py`; show them in `pages/conversations.py`, `pages/studio_inspector/history.py`, `components/charts.py` and `components/overview_traffic.py`, whose subtitles say that days are UTC; and name the zone in every other v2 card or table with times that the search finds, including those that `main` brought.
  Check: the new and changed tests and `ci.py quick` pass; `services/overview_kpis.py` still computes the same periods.

## Phase 3: US2 — see more rows (P2)

Independent test: compare a long table and every v2 page in both densities, wide and at
320 px.

- [ ] T003 [US2] Make Compact reduce vertical spacing (FR-008, SC-002). First add to `code/management/tests/browser/test_preferences.py` that a long table shows more rows at the same width and text size, and one check over all v2 pages in Compact at 320 px: no overlap, no hidden content, no target below 24 px. Then add the vertical tokens with today's sizes and their Compact values to `theme.py`, and use them for vertical padding, margins and gaps in the components and pages of v2, also where a fixed number stands today. Comfortable and the legacy shell keep their exact sizes.
  Check: the new tests, the existing browser and theme tests and `ci.py quick` pass; look at the Overview, Studio and Conversations in both densities and themes next to the issue's images.

## Phase 4: Documentation

- [ ] T004 Describe the preferences, the one way to show a time, the UTC days of the Overview, the vertical tokens and that copied and exported values stay in UTC (FR-006) in `docs/management-frontend.md`, and correct its sentences that say v2 times are UTC.
  Check: `ci.py check` passes, including the documentation check.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004, with no parallel pushes, because the tasks share the new test
file and components. T001 comes first although US1 has the higher priority, because
times and density both need the stored choice. T001 and T002 together are the smallest
useful increment.
