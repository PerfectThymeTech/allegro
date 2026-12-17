# UI contract: shared display components

Python factories under `code/management/management_app/components/` accept
the [view inputs](../data-model.md) as static values or reactive content and
return Reflex components. No new HTTP, socket protocol or storage contract.
The [specification](../spec.md) is authoritative for dimensions, variants,
icons and copy. Components never fetch, log, authorize or persist data.

| Boundary | Observable contract |
| --- | --- |
| `display.py` layout (FR-001–007) | Page container, header, card/grid, KPI, large number, section label and separator. One h1 per page; card titles h2. At 1180 px inclusive four columns become two, other multi-column layouts become one. Delta arrow is decorative; expose e.g. “down 0.2 s, better”. Sparkline slot only. |
| `display.py` collections (FR-008–012) | Tiles wrap within available width. Use lists and list items for row groups, `dl`/`dt`/`dd` for facts. Keep full text accessible when visually truncated. Selectable rows are native buttons with `aria-pressed` and a visible check; the new action is dashed. Check state has accessible text. |
| `icons.py` (FR-013–016) | Reviewed 24-unit SVG shapes, round caps/joins, currentColor, stroke 1.75 (2.2 at 11 px), no fill by default. Hide decorative icons and name icon-only controls. Reject unknown design names in automated checks and render nothing for an unknown name at runtime. No arbitrary URL/markup or silent Lucide substitution. |
| `table.py` (FR-017–019) | Named table with scoped column headers, end-aligned tabular numbers, optional wrap and local horizontal overflow. Empty message spans the columns. Selection contract below. |
| `display.py` indicators and events (FR-020–022) | Segmented meter with 2 px gaps and optional target, plus visible text even when missing. Decorative drawing conveys no unique information. Ordered timeline with time, event and detail; named “Audit log” list with time and sentence. Dots and icons are decorative. |
| `states.py`, `frame.py` (FR-023–027) | Loading (page/card) uses `role=status`; failed area uses `role=alert` with Retry. Preserve `page_content(loading, error, on_retry, content)` keyword arguments, `page-loading` and `page-error` selectors, existing session gate and mounted content. Empty state and inline notices are explicit owner choices. Only reviewed plain error messages, never exception or response text. |
| `time_display.py` (FR-028–029) | One zone resolver for #168. Stable server/initial placeholder; hydrate to `23:43`, `23:41:02`, `7 Dec`, `7 Dec 2025`, `CET` or `11 Nov, 11:00:00 CET`. Short zone when available, otherwise `UTC±offset` at the instant. Include the year only outside the current local year. No browser-language change to these shapes. |

## Selectable grid

Expose `grid`, rows, column headers and grid cells, preserving header
associations. Each data row reflects `aria-selected`. Only the entry/focused
row has `tabindex=0`; other rows have `-1`. Keep data cells noninteractive
in this mode. Scope handling to this grid, not the document.

| Input | Result |
| --- | --- |
| Tab or Shift+Tab in | Selected row or first row. No selection event. |
| Up / Down / Home / End | Previous / next / first / last, no wrapping or selection. Keep the focused row visible. |
| Enter / Space / row click | Focus and request selection once by stable key. Prevent scrolling for handled keys. Expose selection with a 3 px start bar, background and selected state. |
| Tab or Shift+Tab out | Leave immediately. Reset entry target for the next visit. |

## Fixture and integration (FR-030–037)

One fixture route, one theme switch, one visible theme. Show both page header
variants in separate examples without creating two page h1s (switch examples
in place). Label each variant. No production route or real service calls.
After both PRs merge, verify these substitutions in both themes:

| Before the other PR lands | Required final state |
| --- | --- |
| Existing Retry button | #123 small button, same callback |
| Existing icons and plain containers in #123 | #124 icons, cards and tiles; FR-016 fallback only |
| Existing buttons and plain text in #124 | #123 chips, Copy and other buttons in facts, card actions and all three compositions |

The second merger makes all three changes. Slots take real children;
sample values remain synthetic even when the controls are real.
