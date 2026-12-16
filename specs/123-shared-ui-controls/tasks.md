# Tasks: Console v2 · Shared UI components: actions and form controls

**Input:** [spec](spec.md), [plan](plan.md), [research](research.md),
[state model](data-model.md), [UI contract](contracts/controls.md) and
[validation guide](quickstart.md). Start only after recorded human approval.

Paths are repository-relative. Model references use `Entity.field` from
the corresponding row of [data-model.md](data-model.md). Each browser
case runs in **both** themes on the owned fixture. For every story, write
its tests first, demonstrate failure for the missing behaviour, then rerun
them after integration. Use roles and accessible names; scope repeated
examples by labelled group. Check real interactions and computed styles
against the story's acceptance scenarios, not snapshots alone.

## Phase 1: Setup

**Goal:** Establish the existing test host and regression baseline without
changing dependencies, product routes or other features.

- [X] T001 Follow `specs/123-shared-ui-controls/quickstart.md` to prepare Chromium and run the existing `code/management/tests/unit/test_theme.py`, `code/management/tests/unit/test_theme_css.py` and `code/management/tests/browser/test_theme.py` baseline. Check main for #188 and existing fixture sections before choosing FR-032 assets.
- [X] T002 Add a module-scoped fixture host and fresh signed-in browser contexts for both colour schemes in `code/management/tests/browser/test_controls.py`, using `editor_host_factory` and the browser marker. Verify the existing theme toggle on a fixture view before depending on `/gallery`.

## Phase 2: Foundational prerequisites

**Goal:** A fixture-only gallery shell, shared style mount and test helpers.
**Check:** The exported fixture opens with one toggle and section; the
product app has neither the gallery route nor a navigation entry.

- [X] T003 [P] Test fixture versus product route registration and isolation of the scoped stylesheet in `code/management/tests/unit/test_controls.py` (FR-027, FR-029).
- [X] T004 [P] Add failing `/gallery` navigation, heading, real theme switch and no-reload checks plus reusable focus and computed-token probes in `code/management/tests/browser/test_controls.py` (FR-029, FR-030).
- [X] T005 Add the single page-level stylesheet factory and shared focus, sizing and disabled rules using #117 tokens in `code/management/management_app/components/control_styles.py` (FR-004, FR-023, FR-024, FR-027).
- [X] T006 Register `/gallery` only in `code/management/tests/editor_app.py` before export. Compose `theme_toggle` and independent sections in `code/management/tests/gallery.py`, reusing a prior host if present. Mount the stylesheet and labelled section in `code/management/tests/gallery_controls.py`. Preserve #124/#128 registrations; run T003–T004.

## Phase 3: User Story 1 — Actions and labels (P1, MVP)

**Check:** Compare US1 scenarios 1–10 in both themes; activate actions by
mouse and keyboard, verify names, feedback, stable size and inert states.

- [X] T007 [P] [US1] Test factory contracts for action versus link, missing names, invalid variants and required indicator text in `code/management/tests/unit/test_controls.py` (FR-001–FR-007).
- [X] T008 [P] [US1] Test every US1 variant and size, hover, focus, tooltip hover and Escape, link navigation, disabled and busy rejection, one “Working” update, retained focus and width, chip/badge text and decorative dots in `code/management/tests/browser/test_controls.py` (SC-001, SC-002).
- [X] T009 [US1] Implement buttons, icon buttons with Reflex tooltips and anchors in `code/management/management_app/components/controls.py` with the US1 styles in `code/management/management_app/components/control_styles.py`. Guard activation and preserve busy layout per data-model.md `Action.name`, `Action.variant`, `Action.size`, `Action.icon`, `Action.action`, `Action.link`, `Action.disabled`, `Action.busy` (FR-001, FR-002, FR-003, FR-004).
- [X] T010 [US1] Add all chips, count badges and paired status dots, including live ping, gating shield and draft styles, in `code/management/management_app/components/controls.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Indicator.text`, `Indicator.family`, `Indicator.size`, `Indicator.icon`, `Indicator.dot`. Use FR-032 icons without duplicating them (FR-005, FR-006, FR-007).
- [X] T011 [US1] Populate the first two labelled groups in `code/management/tests/gallery_controls.py` with every action and indicator, long labels, a local link, a repeatable busy action and an observable activation count. Verify T007–T008.

## Phase 4: User Story 2 — Fields and byte feedback (P1)

**Check:** Compare initial values and edits to the server's UTF-8 count.
Cross warning and overflow in both directions; recover from owner errors
without losing input or repeating an announcement.

- [X] T012 [P] [US2] Add independent Python byte vectors, grouping, invalid limits, threshold rounding, field associations and error-state tests in `code/management/tests/unit/test_controls.py` (FR-014–FR-019, SC-003).
- [X] T013 [P] [US2] Exercise leading icons, chip/note/hint associations, both textarea modes, growing, shrinking and scrolling, read-only and disabled states, multiple fields and inline owner rejection in `code/management/tests/browser/test_controls.py`. Verify markup-like sample text stays inert and absent from console, logs and counter telemetry (FR-028).
- [X] T014 [US2] Extend `code/management/tests/browser/test_controls.py` with ASCII, accent, CJK, joined emoji, LF, large paste and reset. Compare to UTF-8 across warning ±1 and limit ±1, verify retained text and one announcement per overflow entry, and measure input-to-counter DOM update in the page with a monotonic clock for each edit (SC-003, SC-004).
- [X] T015 [US2] Build labelled field, input and capped mono/prose textarea factories and styles in `code/management/management_app/components/control_fields.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Field.label`, `Field.value`, `Field.description IDs`, `Field.owner error`, `Field.disabled`, `Field.read-only`. Compose stable ID references and preserve server errors (FR-014, FR-018, FR-019).
- [X] T016 [US2] Add the reusable initial and local live counter, non-live visual count, overflow transition message and invalid styling in `code/management/management_app/components/control_fields.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Field.byte limit` and Byte feedback. Pass the unmodified value only to the owner; keep counting independent of requests, logging and storage (FR-015, FR-016, FR-017, FR-028).
- [X] T017 [US2] Add labelled field examples, standalone counter and fixture-only error/reset cases in `code/management/tests/gallery_controls.py`. Supply limits from existing constants where applicable; verify T012–T014 without a product save.

## Phase 5: User Story 3 — Keyboard operation (P1)

**Check:** Follow US3 scenarios 1–11 with Tab and reverse Tab, then pointer
input. Verify focus destination, accessible values and owner changes.

- [X] T018 [P] [US3] Test names, duplicate keys, invalid range/step, state constraints and key hint markup in `code/management/tests/unit/test_controls.py` against `contracts/controls.md` (FR-008–FR-013, FR-020).
- [X] T019 [P] [US3] Test named single-pressed groups, click/Space/Enter, tab wrap/Home/End, disabled skips, single-tab behaviour, Tab to visible panel, switch state/text, popup arrows, commit/cancel and focus return in `code/management/tests/browser/test_controls.py` (SC-002).
- [X] T020 [US3] Add numeric keyboard and pointer tests in `code/management/tests/browser/test_controls.py`: both fills, track click and drag, bounds and spoken units, each key on and off grid including fresh 47 s and a nonzero minimum, stepper names, live changes, focus transfer and disabled limits. Include all key hints and long labels (FR-011, FR-012, FR-020).
- [X] T021 [US3] Build grouped pressed buttons and automatic Reflex tabs with labelled panels in `code/management/management_app/components/control_selection.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Choice set.group name`, `Choice set.keys`, `Choice set.labels`, `Choice set.disabled flags`, `Choice set.selected key`, `Choice set.panels` (FR-008, FR-009).
- [X] T022 [US3] Implement the Reflex switch with expanded target and the composable select trigger, chip, chevron and styled portal list in `code/management/management_app/components/control_selection.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Switch.name`, `Switch.checked`, `Switch.state label`, `Choice set.keys`, `Choice set.selected key` and UI contract (FR-010, FR-013).
- [X] T023 [US3] Implement native range, keyboard quantization, pointer updates, fill and synchronized visible and spoken values in `code/management/management_app/components/control_selection.py` and `code/management/management_app/components/control_styles.py` per data-model.md `Numeric control.name`, `Numeric control.minimum`, `Numeric control.maximum`, `Numeric control.step`, `Numeric control.value`, `Numeric control.display and spoken units` and Numeric movement (FR-011).
- [X] T024 [US3] Build the named stepper, focus handoff and value announcement in `code/management/management_app/components/control_selection.py` per data-model.md `Numeric control.minimum`, `Numeric control.maximum`, `Numeric control.step`, `Numeric control.value`. Add `kbd` hints in `code/management/management_app/components/controls.py` and style both in `code/management/management_app/components/control_styles.py` (FR-012, FR-020).
- [X] T025 [US3] Wire the US3 groups, trigger, hints, disabled examples, visible owner changes and resettable off-grid cases in `code/management/tests/gallery_controls.py`. Run T018–T020, including operation without a mouse (FR-023, FR-030).

## Phase 6: User Story 4 — Confirmations (P2)

**Check:** Replace a hovered toast and verify one persistent announcer,
unchanged focus, a fresh dismissal interval and a durable result.

- [X] T026 [P] [US4] Test the persistent empty region, text-only confirmation inputs and absence of an error mode in `code/management/tests/unit/test_controls.py` (FR-021, FR-022).
- [X] T027 [P] [US4] In `code/management/tests/browser/test_controls.py`, assert stable status node identity and one message update per displayed toast. Test pre-display replacement separately (two results in one update: only the newest appears and updates the region, no queue) from post-display replacement (wait for visibility, then expect one new update even for identical text). Verify geometry, normal motion, unchanged focus, inline errors, hover through replacement, full leave restart and stale timer cancellation with Playwright's controlled clock. Pair both cases with the manual speech check in `specs/123-shared-ui-controls/quickstart.md` (SC-006).
- [X] T028 [US4] Implement the persistent polite region, replacement and effect cleanup in `code/management/management_app/components/control_toast.py` and inverted styling in `code/management/management_app/components/control_styles.py` per data-model.md `Confirmation.result identity`, `Confirmation.plain text`, `Confirmation.hovered flag`, `Confirmation.dismissal timer` and Confirmation lifetime (FR-021, FR-022).
- [X] T029 [US4] Mount one region and add repeatable sample results alongside their visible outcome and an inline failure in `code/management/tests/gallery_controls.py`. Allow two results in one update and replacement of a visible toast with distinct or identical text. Run T026–T027, distinguishing the toast from other live messages.

## Phase 7: User Story 5 — Both themes, accessibility and compositions (P2)

**Check:** Compare the full gallery with US5 scenarios 1–6 in each theme;
all required contrast pairs, target sizes, motion and forced-colour checks pass.

- [X] T030 [P] [US5] Enumerate every additional text and graphic stack in `code/management/tests/unit/test_theme.py`, including translucent fills, disabled text, selected states, switch knob, slider track, focus, error borders and popup options. Require declaration and both-theme minima; retain existing guards (FR-023, FR-024, FR-027, SC-005).
- [X] T031 [P] [US5] Assert all six groups, labelled states and three compositions against a fixed US5 inventory in `code/management/tests/browser/test_controls.py`. Run one shared browser matrix over every disabled and busy example across all control families in both themes. Check reported state, try pointer and relevant keyboard input, and verify skipped Tab stops without forcing focus. Assert no change in value, selection, navigation or owner activation counts. Check both theme directions without losing input, narrow layout, no keyboard trap, hit targets, actual focus and hover, disabled tokens, forced colours and zero reduced-motion animations/transitions including portals and pseudo-elements (FR-025, FR-026, FR-029, SC-001, SC-002, SC-007).
- [X] T032 [US5] Register the measured pairs in `code/management/management_app/theme.py` and finish scoped focus, contrast, solid selection cues alongside the gradient, hit areas, motion and forced-colour styling in `code/management/management_app/components/control_styles.py`. Run T030 and `code/management/tests/unit/test_theme_css.py` without weakening #117 (FR-023–FR-027).
- [X] T033 [US5] Complete labelled previews and the run setup, idle timeout and agent editor with sample data and distinct IDs in `code/management/tests/gallery_controls.py`. Cover normal, hover, focus, busy, disabled, invalid and over-limit examples using the real controls. Verify T031 (FR-029, FR-030).
- [X] T034 [US5] Check #188 on main. In `code/management/tests/browser/test_controls.py` assert the applicable asset path before finishing integration in `code/management/tests/gallery_controls.py`, `code/management/management_app/components/controls.py` and `code/management/management_app/components/control_selection.py`. If second, switch to #124's shared assets; if first, verify temporary icons and plain containers and record the second-PR handoff on #189 (FR-032).

## Phase 8: Documentation and regression checks

- [X] T035 [P] Add “Components” to `docs/management-frontend.md` with owner inputs, variants, keyboard and focus table, transient state and feedback sequence in Mermaid, validation authority, no content logging, toast policy and FR-032 ownership (FR-031).
- [X] T036 [P] Document fixture-only gallery access, browser and unit suites, contrast and timing checks and manual assistive checks in `docs/testing.md` (FR-030, FR-031).
- [X] T037 Run `specs/123-shared-ui-controls/quickstart.md` including assistive checks and full check/test gates. Verify both guides against the actual examples, unchanged product pages and passing existing tests. Recheck FR-032 against current main before handoff. Record evidence or blockers on #189 without sensitive text (SC-008).

## Dependencies and delivery

```mermaid
flowchart LR
    Setup --> Foundation --> US1
    US1 --> US2
    US1 --> US3
    US1 --> US4
    US2 --> US5
    US3 --> US5
    US4 --> US5
    US5 --> Regression
```

Deliver US1 as the first independently demonstrable slice, not a reduction
of release scope. Proceed in phase order to serialize changes to the shared
stylesheet, gallery and tests. Each phase's `[P]` pair can run concurrently
after its prerequisites: T003/T004, US1 T007/T008, US2 T012/T013, US3
T018/T019, US4 T026/T027, US5 T030/T031, then T035/T036. Run remaining
tasks in order. Do not change other features' specs or migrate product pages.

## Phase 9: Convergence

- [X] T038 CRITICAL — In `code/management/tests/browser/test_controls.py`, first reproduce the narrow long-label gap in both themes: setting `scrollLeft` in script does not demonstrate keyboard access. In `management_app/components/controls.py` and `control_styles.py` under `code/management`, make the complete long button and chip labels readable at 320 px without requiring horizontal scrolling or a pointer. Preserve their specified heights, names and the chip's noninteractive, non-Tab-stop semantics. Verify with the keyboard and check for page overflow per Constitution XVII, FR-023 and the long-label edge case (partial).
- [X] T039 Extend the two-theme disabled matrix in `code/management/tests/browser/test_controls.py` to check the entire disabled stepper, including its value area and outer border. In `code/management/management_app/components/control_styles.py`, use `--surface-3`, `--fg-subtle` and `--line` on the fully disabled group. Verify that an enabled stepper at either limit retains its normal fill, `--control-line` and focus handoff per FR-004, FR-012 and FR-024 (partial).

## Review fixes

- [X] T040 Reproduce delayed owner replies in both themes in `code/management/tests/browser/test_controls.py`. Keep the latest text, byte feedback, slider and stepper edits in `management_app/components` under `code/management` using the explicit edit order and reset signal in `contracts/controls.md`. Exercise genuine resets to earlier values and stale replies after reset. Update fixture owners and documentation (FR-011, FR-012, FR-015–FR-018).
- [X] T041 In `code/management/tests/browser/test_controls.py`, operate the long time range, rejection, clearing, paired confirmation, failure and overflow recovery examples by keyboard and assert their outcomes in both themes (FR-030, SC-002). DOM checks do not complete T027 or T037.
- [X] T042 In `code/management/tests/browser/test_controls.py`, reproduce keyboard focus hidden behind a hovered toast at 320 px in both themes. In `code/management/management_app/components/control_toast.py`, expose the focused control and ring in the owning scrollport without changing focus, toast placement, lifetime or announcements (FR-021, FR-023, SC-006).
- [X] T043 In the both-theme overflow test in `code/management/tests/browser/test_controls.py`, reach **Reset prompt** with Tab, activate it by keyboard and verify restored content, byte feedback, cleared errors and independent field state (FR-030, SC-002).

## Phase 10: Shared display integration

- [X] T044 Complete T034 now that #188 has merged. In `code/management`, compose both gallery sections under one header, use shared icons, cards and tiles in controls, and replace display stand-ins with shared chips, Copy, card actions and small Retry. Exercise both handoffs, keyboard operation, focus, clipboard, area-local retry and narrow layouts in both themes. Recheck the guides and convergence (FR-032 and #124 FR-035–037, SC-009).
