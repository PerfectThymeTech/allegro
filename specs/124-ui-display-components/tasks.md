# Tasks: Console v2 layout and data display (#124)

**Inputs:** [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [UI contract](contracts/display.md) and
[quickstart](quickstart.md). Start only after recorded implementation approval.

Paths below are relative to `code/management/` unless prefixed `docs/`,
`code/` or referencing a feature artifact. Within each phase write the tests
first, observe the missing behaviour, then make them pass. Browser cases use
the owned local host, `pytest.mark.browser` and both themes via the existing
switch. Use the spec's exact dimensions, tokens, variants and edge cases.
Check off each task with its work, not in advance.

## Phase 1: Setup — fixture boundary

- [X] T001 Add failing route isolation and theme-switch checks in `tests/unit/test_display.py` and `tests/browser/test_display.py` for one fixture gallery, no product route and no real data calls (FR-030, FR-032, SC-007).
- [X] T002 Register or reuse the single gallery in `tests/editor_app.py`, composing `tests/gallery.py` and `tests/gallery_display.py` with labelled sample sections and the existing theme toggle. Preserve any #123/#128 sections and register fixture state before the app fork (FR-032).

**Checkpoint:** The owned host exports and opens the fixture; product routes are unchanged.

## Phase 2: Foundations — shared tokens, symbols and meter

- [X] T003 [P] Add failing composite contrast checks in `tests/unit/test_theme.py` for actual hover/selection, focus, soft and ghost fills, tile icons, segment opacities, warn track, target and surrounding layers (FR-031, SC-002).
- [X] T004 [P] Add independent registry and geometry tests in `tests/unit/test_display.py` for all 52 names, sizes, strokes, optional fill, unsafe/unknown names, fallback separation, meter clamping, missing and nonfinite values and target bounds (FR-013, FR-016, FR-020).
- [X] T005 Extend `management_app/theme.py` with missing tokens such as danger ghost and register all new text and graphic pairs. Verify the existing `tests/unit/test_theme_css.py` literal-colour guard still covers new modules (FR-031, SC-002, SC-007).
- [X] T006 Build the static SVG registry and decorative icon and tile factories in `management_app/components/icons.py` using `data-model.md` `Icon.name`, `Icon.size`, `IconTile.tone`, `IconTile.size`. Reproduce the exact 52 drawings in [PR #188, comment 7712461953](https://github.com/PerfectThymeTech/allegro/pull/188#issuecomment-7712461953), including explicit fill and stroke overrides. Permit named Lucide fallback only outside the set (FR-013, FR-014, FR-015, FR-016).
- [X] T007 Implement the text-backed meter and bounded segment/target geometry in `management_app/components/display.py` per `data-model.md` `Meter.value`, `Meter.segments`, `Meter.height`, `Meter.target`. Use contrast-tested opacity and forced-colour boundaries (FR-020, SC-002).

**Checkpoint:** Shared primitives pass unit checks; visual coverage follows in US3 and US4.

## Phase 3: US1 — consistent page layout (P1, MVP)

- [X] T008 [P] [US1] Test layout slots and accessible judgement independent of delta direction in `tests/unit/test_display.py` (FR-003, FR-005, FR-006).
- [X] T009 [P] [US1] Test computed spacing, heading order, fonts, flush and compact variants, card spans and 1181/1180 px collapse in `tests/browser/test_display.py` (FR-001 through FR-007).
- [X] T010 [US1] Build page container, header, card/grid and optional slots in `management_app/components/display.py` per `data-model.md` `Layout.padding`, `Layout.heading`, `Layout.grid`, `Card.span`, `Card.header` (FR-001, FR-002, FR-003, FR-004).
- [X] T011 [US1] Add KPI with spoken delta, large number, section label and separator to `management_app/components/display.py` per `data-model.md` `KPI.delta`, `KPI.sparkline` (FR-005, FR-006, FR-007).
- [X] T012 [US1] Exercise all combinations from US1 in `tests/gallery_display.py`, switching header examples without simultaneous page h1s and leaving an empty #128 slot (FR-032, SC-001).

**Independent test:** Switch header and theme, resize across the breakpoint and inspect cards and both arrow/judgement combinations.

## Phase 4: US2 — readable and selectable tables (P1)

- [X] T013 [P] [US2] Test column/header pairing, row identity, removal, no selection and empty rows in `tests/unit/test_display.py` (FR-017, FR-018, FR-019).
- [X] T014 [P] [US2] Exercise the contract keyboard matrix, selected state, focus vs selection, hover, click, callback count, two grids, wrap, numeric alignment and narrow overflow in `tests/browser/test_display.py` (FR-017, FR-018, FR-019, FR-033, SC-003).
- [X] T015 [US2] Create read-only table, scoped headers and empty spanning cell in `management_app/components/table.py` per `data-model.md` `Table.columns`, `Table.rows` (FR-017, FR-019).
- [X] T016 [US2] Add selectable grid roles, scoped client focus, entry reset, activation and reflected selection to `management_app/components/table.py` per `data-model.md` `Row.key`, `Selection.key`. Keep navigation local and preserve visible focus (FR-018, SC-003).
- [X] T017 [US2] Supply empty, wrapping, long and selectable examples with owner-controlled removal/reordering and activation counts in `tests/gallery_display.py` (FR-030, FR-032).

**Independent test:** Tab through two grids; arrows alone never select. Activate by mouse, Space and Enter and check header and selection announcements.

## Phase 5: US3 — tiles, lists, facts and icon catalogue (P1)

- [X] T018 [P] [US3] Test check-state text, fact slots and non-nested row controls in `tests/unit/test_display.py` (FR-010, FR-011, FR-012).
- [X] T019 [P] [US3] In `tests/browser/test_display.py`, compare each gallery SVG by ID with independent local expectations from [T006's reference](research.md#design-symbols-and-contrast): viewBox, ordered shapes, geometry and paint overrides. Test all sizes, filled examples, tile tones/sizes, decorative hiding and control names, wrapping/truncation, dividers, list and definition semantics, pressed rows and focus (FR-008 through FR-016, SC-003).
- [X] T020 [US3] Build responsive tile groups including metric meters, facts and check/checklist rows in `management_app/components/display.py` per `data-model.md` `Tile.kind`, `Fact.value`, `Check.state` (FR-008, FR-011, FR-012).
- [X] T021 [US3] Build semantic row groups, variants, native pressed buttons, visible selection check and dashed new action in `management_app/components/display.py` per `data-model.md` `Row.variant`, `Row.key`, `Selection.key` (FR-009, FR-010).
- [X] T022 [US3] Catalogue every US3 variant in `tests/gallery_display.py`, including names for all icons, long text, keyboard selection, facts chip and Copy slots following FR-037 (FR-032, SC-001).

**Independent test:** At narrow width inspect tile wrapping and full accessible names. Activate each selectable button independently and read facts in term/value order.

## Phase 6: US5 — waiting, error and empty states (P1)

- [X] T023 [P] [US5] Cover public wrapper arguments, safe copy, unchanged content, selectors and Retry binding in `tests/unit/test_display.py` (FR-024, FR-027, SC-005).
- [X] T024 [P] [US5] Use controlled time and two independent areas in `tests/browser/test_display.py` to check 999/1000 ms, cancellation, fast completion, repeated Retry failure and recovery, roles, hostile error details absent, empty actions and notices (FR-023 through FR-027, FR-033, SC-004, SC-005).
- [ ] T025 [US5] Build page/card loading, error, empty and inline notice views in `management_app/components/states.py` per `data-model.md` `Area.error`, `Notice.kind`. Use #123's small Retry when available, otherwise the existing button (FR-023, FR-024, FR-025, FR-026, FR-035).
- [ ] T026 [US5] Compose the views through `page_content` and its existing delay in `management_app/components/frame.py` per `data-model.md` `Area.loading`, `Area.error`. Keep the session gate separate and preserve owner content, handlers and selectors (FR-027, SC-008).
- [ ] T027 [US5] Add controllable area examples, safe error mapping, retry counters and all state variants in `tests/gallery_display.py` (FR-032, SC-004, SC-005).

**Independent test:** Only the pending area announces Loading after the delay; only the failed area retries. Existing editor and Status failure journeys still work.

## Phase 7: US6 — browser-local time and Status (P2)

- [ ] T028 [P] [US6] Update `tests/unit/test_status_state.py` first to require unformatted instants, outcome prefixes, missing-history copy, conditional last success and unchanged field allowlisting (FR-028).
- [ ] T029 [P] [US6] Test fixed clock, Berlin, UTC, fractional offsets, DST, midnight, local year boundaries, 12-hour locale, invalid dates, offset fallback and hydration in `tests/browser/test_display.py` (FR-028, FR-029, FR-033, SC-006).
- [ ] T030 [P] [US6] Replace only UTC time expectations and add fixed-zone check, last-success, last-call and refresh cases in `tests/browser/test_status_page.py`, retaining non-time assertions (FR-028, SC-008).
- [ ] T031 [US6] Implement one browser formatter and zone resolver in `management_app/components/time_display.py` per `data-model.md` `Time.instant`, `Time.mode`. Use stable initial output and recompute on input changes; expose all modes in `tests/gallery_display.py` (FR-028, FR-029, FR-032).
- [ ] T032 [US6] Separate instants and prefixes in `management_app/state/status.py` and render time fields via the formatter in `management_app/pages/status.py` per `data-model.md` `Field.label`, `Field.value`, `Field.instant`. Preserve layout, copy and service behaviour (FR-027, FR-028, SC-006, SC-008).

**Independent test:** Check local calendar dates and exact Status text in controlled contexts, including `Never` and `No call yet`.

## Phase 8: US4 — meters, timelines and audit (P2)

- [ ] T033 [P] [US4] Test ordered event content, decorative symbols and relative labels in `tests/unit/test_display.py` (FR-021, FR-022).
- [ ] T034 [P] [US4] Check meter heights, gaps, tones, opacity, missing and overflow values, target endpoints, visible text, ordered times and named audit list in `tests/browser/test_display.py` (FR-020, FR-021, FR-022, SC-002).
- [ ] T035 [US4] Compose ordered timeline and named audit list in `management_app/components/display.py` per `data-model.md` `Event.time`, `Event.tone`, using T031 for absolute times and preserving relative labels (FR-021, FR-022).
- [ ] T036 [US4] Populate meter, timeline and audit variants with accessible sample text in `tests/gallery_display.py` using T007 and T035 (FR-020, FR-032).

**Independent test:** Read the same values and event sequence without relying on colours, including targets and relative times.

## Phase 9: Integration, documentation and verification

- [ ] T037 Extend `tests/browser/test_display.py` with independent expected catalogue and composition coverage in each theme, no component fetches, inert untrusted text, reduced motion, forced colours, visible unobscured focus and WCAG 2.2 AA target sizes/spacing (FR-030, FR-031, FR-032, FR-033, SC-001, SC-007).
- [ ] T038 Compose the six-column dataset table with GPT-Live samples selected, Service health with Refresh and three divided rows, and conversation card with four metric values in key-value tiles and ordered timeline in `tests/gallery_display.py` using #124's sample copy and formatter (FR-032, SC-001).
- [ ] T039 Recheck #189 on the latest base. Test the applicable handoff in `tests/browser/test_display.py` first. If second, replace all stand-ins in `tests/gallery_display.py`, `management_app/components/states.py` and #189's control and gallery modules reached from `tests/gallery.py`; check both sections and Retry. If first, test temporary paths and pass the [handoff table](contracts/display.md) to #189. No skipped assertions or runtime import probes (FR-035, FR-036, FR-037, SC-009).
- [ ] T040 [P] Replace the data-area wrapper bullet with a Components section in `docs/management-frontend.md` covering slots, semantics, keyboard, ownership, local time, safe errors and recovery; update affected Mermaid flows (FR-034).
- [ ] T041 [P] Document fixture setup, gallery coverage, timing, zones and accessibility checks in `docs/testing.md` alongside the existing management browser suites (FR-034).
- [ ] T042 Run `specs/124-ui-display-components/quickstart.md` including `code/tools/scripts/ci.py` check and test, existing page regressions and manual screen-reader checks. Record evidence and recheck merge order on #188 before convergence (FR-033, SC-001 through SC-009).

## Dependencies and execution order

```mermaid
flowchart LR
  Setup --> Foundations
  Foundations --> US1
  Foundations --> US2
  Foundations --> US3
  Foundations --> US5
  Foundations --> US6
  US6 --> US4
  US1 --> Integration
  US2 --> Integration
  US3 --> Integration
  US5 --> Integration
  US4 --> Integration
```

## Implementation strategy

Deliver US1 first as the smallest gallery walkthrough, then the remaining P1
stories. US6 precedes US4 to avoid a second time formatter. Each phase must
pass its focused checks before advancing. Within phases the parallel test
authoring pairs are US1 T008/T009, US2 T013/T014, US3 T018/T019, US5
T023/T024, US6 T028/T029/T030 and US4 T033/T034. Serialize edits to shared
files and run owned browser builds one at a time. T040/T041 can proceed
together after integration. No product page redesign or implementation
approval is implied by this task list.
