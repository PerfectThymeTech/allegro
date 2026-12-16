# Research: shared layout and data display (#124)

## Where the gallery runs

**Decision.** Add one `/gallery` registration in `code/management/tests/editor_app.py`
after `create_app`, before export. Compose independently owned sections in
`tests/gallery.py` and put #124 samples in `tests/gallery_display.py`. Reuse
the first merged gallery's route and module names if #123 or #128 lands first.
Import any fixture state before the app factory forks its registration context.

**Rationale.** `tests/conftest.py::editor_host_factory` uses
`code/tools/scripts/smoke.py::running_configuration_editor` to export and serve
`tests.editor_app` with SSR. `management_app/management_app.py::create_app`
installs the theme in the head and explains the registration ordering. The
gallery needs only fixture data, local interactions and `theme_toggle()`.

**Rejected.** A hidden production route still ships the samples. Two theme
subtrees bypass #117's root selectors. Two registrations would collide when
the parallel features merge.

## Design symbols and contrast

**Decision.** Use a closed, typed `i-*` registry of reviewed, static geometry
rendered with Reflex SVG elements, not input markup. The exact FR-013 drawing
reference is [PR #188, comment 7712461953](https://github.com/PerfectThymeTech/allegro/pull/188#issuecomment-7712461953)
(`Allegro-Console-Design-v2.html`, lines 667–722). Its 52 distinct symbol IDs
match the [icon set](spec.md#icon-set) and all use `viewBox="0 0 24 24"`.
FR-016 permits a named Lucide fallback only outside this set.

Compare the gallery by symbol ID against independent, local expectations
from the comment, not the registry or a live GitHub request. Preserve child
order, shape types, coordinates and path data. The `i-play` path and all
three `i-more` circles explicitly set `fill="currentColor"` and `stroke="none"`;
the wrapper's default line styling must not override them.

**Rationale.** Inline elements inherit `currentColor` and permit the 11 px
stroke adjustment. An external image cannot reliably inherit stroke; runtime
HTML or SVG parsing adds an unnecessary trust boundary.

`management_app/theme.py` and `tests/unit/test_theme.py::measure` composite
translucent layers. Measurements at `ed38417` (rounded for display only):

| Foreground / background | Dark | Light |
| --- | ---: | ---: |
| voice / sel-bg over surface | 8.506 | 3.432 |
| voice-line / sel-bg over surface | 2.423 | 1.524 |
| fg-subtle / sel-bg over surface | 5.106 | 5.118 |
| warn / surface-3 | 8.357 | 3.105 |

Keep the specified list border as decoration and add a high-contrast check
for selection. Keep a non-colour shape for the grid bar in forced colours.
Use the existing warn base, not warn-soft. Restrict optional segment opacity
to tested values per colour, falling back to opaque for insufficient contrast.
Give the target a contrasting surround where it crosses a fill. Test actual
layer stacks, not just isolated tokens. Info can use voice; add the missing
danger ghost through #117's token mechanism, not a literal in a component.

## Selection and loading

**Decision.** Use native tables for reading. For selection, layer grid roles
and roving row focus on table markup. Use the Reflex custom-component pattern
in `management_app/components/frame.py` for browser-only key handling. Move
focus synchronously; emit the same owner event as click only on activation.
Use native pressed buttons for selectable list rows. Preserve `page_content`
and its existing `Delayed` effect, which already clears the timeout.

**Rationale.** A row button per table row would violate the one-stop rule;
server round trips for arrows would lag and conflate focus with selection.
A global key listener would interfere with other tables. A server sleep
would hold an event and allow stale spinners. Replacing the wrapper's content
on every refresh would unmount existing page controls.

## Local instants

**Decision.** Pass offset-bearing ISO strings as props, not executable text.
Use a single Reflex client component with `Intl.DateTimeFormat` and
`formatToParts`, fixed English labels, Gregorian year and `h23`. Compute both
years in the resolved zone. Mount after hydration and recompute on prop change.

**Rationale.** `management_app/state/status.py::when` currently slices UTC
strings, and `last_call` embeds them in prose. `pages/status.py` consumes
string-valued fields. Separate prefix and instant rather than parsing the
sentence. In an Intl probe for `2026-11-11T10:00:00Z`, `en-GB` gave `CET` for
Berlin but `GMT+5:45` for Kathmandu. Normalize offset fallbacks, including
fractional hours. Localized full strings vary in punctuation and hour cycle;
server formatting would require knowing each browser's zone and can disagree
with hydration. No date package, preference storage or API change is needed.
