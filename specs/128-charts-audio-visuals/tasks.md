# Tasks: Console v2 charts and audio visuals

Use the [plan](plan.md), [UI contract](contracts/visuals.md) and
[data rules](data-model.md). Each task is one independently verified push.
Write failing tests first **within** the change and commit them green.
Include purpose docstrings and export each new factory through
`code/management/management_app/components/__init__.py` in its introducing
task. Keep sample data in tests. Record results in ledger history, not here.

## Phase 1: Setup

No new infrastructure. After approval use the [quickstart](quickstart.md)
from the repository root. Command names below refer to these exact invocations:

| Name | Command |
| --- | --- |
| Quick | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick` |
| Frontend | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend` |
| Test | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test` |
| Check | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check` |

## Phase 2: Foundations

Reuse #117 tokens, #124 card and meter, and the existing fixture host.
No separate scaffolding commit. In T001–T005 include the corresponding
synthetic example in `code/management/tests/gallery_visuals.py` and its
browser assertions in `code/management/tests/browser/test_display.py`.
Use the same `gallery_host` and scope locators to the new section. Apply
[data-model.md](data-model.md) `Visual.label` and `Visual.tone` throughout.

## Phase 3: US1 — Traffic and routing (P1, first usable slice)

Goal: read the peak and inspect the same values by keyboard.

- [X] T001 [US1] Test first in `code/management/tests/unit/test_charts.py`
  and implement `stacked_area` and `legend` in `code/management/management_app/components/charts.py`.
  Cover [data-model.md](data-model.md) `Traffic.times`, `Traffic.series`,
  `Traffic.peak_index` and `Traffic.ceiling`: zero, tied and edge maxima,
  inconsistent lengths/index, bad counts, literal markup and invalid tones.
  Compose the named fixture section in `code/management/tests/gallery.py`.
  Test the confirmed header legend, distinct keys, dashed on-plot peak,
  external keyboard disclosure, named image and table, debounced container
  resizing and cleanup (FR-001, FR-003–004, FR-010).
  Check: Quick and Test (quickstart) pass; 24 paired rows match, 101 at
  16:00 is labelled, and resizing preserves focus, state and final bounds.
- [X] T002 [US1] In `code/management/tests/unit/test_charts.py` test
  [data-model.md](data-model.md) `Sparkline.values` and `Share.percent`
  before adding sparklines and percentage bars to
  `code/management/management_app/components/charts.py` (FR-002, FR-005).
  Check: Quick and Test (quickstart) pass for single, flat and changing
  trends, redundant vs named summaries, percentage endpoints, invalid values,
  changed labels and visible warning text alongside the shared meter.

## Phase 4: US2 — Latency (P1)

Goal: distinguish missed targets, overlapping work and consecutive steps.

- [X] T003 [US2] Test in `code/management/tests/unit/test_charts.py` before
  adding percentile meters, waterfall and sequence bar to
  `code/management/management_app/components/charts.py` (FR-005, FR-007).
  Cover [data-model.md](data-model.md) `Percentile.values`, `Percentile.target`,
  `Waterfall.start`, `Waterfall.duration`, `Waterfall.elapsed` and
  `Sequence.durations`, including invalid scales and intervals.
  Check: Quick and Test (quickstart) pass; shared markers align, only
  strictly higher values read over target, zero and indented steps preserve
  order and start text, overlap leaves 850 ms elapsed, and divided segments
  and their ordered legend account for 1.6 s without relying on hue.

## Phase 5: US3 — Coverage and agreement (P1)

Goal: identify every count by row and column without colour.

- [X] T004 [US3] Test [data-model.md](data-model.md) `Coverage.counts` and
  `Agreement.counts` in `code/management/tests/unit/test_charts.py` before
  adding named heatmap and confusion matrix tables to
  `code/management/management_app/components/charts.py` (FR-006).
  Check: Quick and Test (quickstart) pass for all-zero and mixed counts,
  malformed dimensions and negative counts; headers, dashed gaps, tooltip,
  accessible gap text and agree/disagree labels match all four matrix positions.

## Phase 6: US4 — Clip and activity (P1)

Goal: recognise a clip and identify voice and typing without motion.

- [X] T005 [US4] Test in `code/management/tests/unit/test_audio_visuals.py`
  before implementing clip waveform, live wave and typing dots in
  `code/management/management_app/components/audio_visuals.py` (FR-008–009).
  Cover [data-model.md](data-model.md) `Clip.peaks`, `Clip.duration` and
  `Activity.status`. Check success and rejection paths for absent peak
  logging, storage and error disclosure. Use scoped, finite CSS animation.
  Check: Quick and Test (quickstart) pass; empty, compact, 66 and 120 peaks
  render deterministically; 121, nonfinite and out-of-range samples fail
  safely. Duration and status remain readable once with decorative shapes
  hidden from assistive technology and static under reduced motion.

## Phase 7: Cross-cutting checks and handoff

- [X] T006 Extend `code/management/tests/browser/test_display.py` with shared
  checks across the complete section (FR-001, FR-010, SC-001–004). Reuse
  theme contrast helpers and test actual backgrounds including tints.
  Check: Frontend then Test (quickstart) pass with both themes, 320 px and
  wide reflow, burst resize without reload or data requests, keyboard focus,
  non-colour cues, 4.5:1 text, 3:1 graphics and no reduced-motion animation.
  Confirm the existing fixture-only route and neighbouring suites stay green.
- [X] T007 Document the implemented inputs, failures, accessibility, privacy
  and owner handoff in `docs/management-frontend.md` under Charts. Update
  `docs/testing.md` for the shared gallery scenarios. Run the quickstart's
  Check command and compare against `contracts/visuals.md` and the
  quickstart: expect no policy failures or undocumented components. Record actual checks and
  outstanding release proof separately in the ledger or PR.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006 → T007. US1 is the first demo,
not the complete merge scope. All four stories are required. No parallel
pushes: the stories share the gallery, exports and browser suite. Within
each story, independent expected data can be prepared alongside visual
design (peak totals, interval sums, matrix outcomes or clip lengths).

## Phase 8: Convergence

- [X] T008 Enforce the [visual input contract](contracts/visuals.md) for
  malformed chart inputs per FR-002–005 and FR-007 (partial). In
  `code/management/tests/unit/test_charts.py` first reproduce string time
  axes, missing or malformed series, legend, share and timing rows, and
  non-boolean sparkline `decorative` flags. In
  `code/management/management_app/components/charts.py` validate shapes
  before unpacking or reading fields. Expect value-free `ValueError`s,
  unchanged valid visuals and passing Quick, Test and Check.
