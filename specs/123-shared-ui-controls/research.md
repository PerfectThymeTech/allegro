# Design decisions: shared UI controls

Decisions for #123, based on the seven [clarifications](spec.md#clarifications)
and the management app's locked environment. Paths below start at `code/management/`.

## 1. Choose primitives by behaviour, not appearance

**Decision.** Use Python factories returning Reflex components. Use `rx.tabs`
(automatic activation, looping list), `rx.switch`, `rx.tooltip` and the
low-level `rx.select` parts. Use `rx.el` buttons, anchors, labels, text controls,
`kbd` and spans for the rest. Build segmented options from pressed buttons and
the stepper from two buttons. Keep the slider a single native range input with
local handling for steps. See the [UI contract](contracts/controls.md).

**Why.** `pyproject.toml` pins Reflex 0.11.0. Its Radix Themes wrappers
(`themes/components/{tabs,switch,tooltip,select}.py` in `reflex_components_radix`)
expose `activation_mode`, `loop`, `checked`, `disable_hoverable_content`,
trigger/content/items and `position="popper"`. Keep their focus and dismissal
behaviour. Style the portal content directly with a control class, since it
is outside the triggering subtree. Verify the rendered roles, not wrapper names.

**Alternatives rejected.** A custom tab or listbox focus manager duplicates
existing keyboard and focus restoration behaviour. A radio-style segmented
control does not report `aria-pressed`. A `title` is not a keyboard tooltip.
The high-level select's string list alone cannot describe a rich selected
label and the draft chip. A library toast queue cannot own error policy,
replacement, hover reset and a single persistent announcer for us.

## 2. Keep immediate feedback local

**Decision.** For the small pieces requiring browser APIs, follow
`management_app/components/session_warning.py`: a Python `rx.Component`
with scoped imports and generated handlers, props for data, effects with
cleanup. No standalone frontend, new package, document-wide key handler or
script built from a field value. Owners receive changes through Reflex events.

**Why.** Browser `TextEncoder` (also used in `components/live_audio_js.py`)
counts the current input's UTF-8 bytes synchronously. Compare with
`len(value.encode("utf-8"))` as in `management_app/state/settings.py`;
`services/default_prompts.py` supplies limits, not a new validation service.
Drive the meter, error and growing textarea from the same local value. Test
the initial Python count and the browser independently against known vectors.
Timers and focus handoffs also belong to the mounted control.

**Alternatives rejected.** Counting code units or setting `maxlength` loses
multibyte accuracy or truncates paste. A server round trip per count cannot
guarantee 100 ms and sends text unnecessarily. A server sleep or queued toast
lets a stale dismissal hide the next result.

## 3. Slider with a stored value between steps

**Decision.** Use `type=range` with `step="any"` to preserve the initial value.
Handle only the specified movement keys locally, preventing the native move
for those keys. Quantize pointer input to the configured grid; expose the
resulting number and formatted value text together. The thumb is visual;
the full 28 px high track accepts clicks and dragging.

**Why.** The grid starts at the minimum. At 47 on a five-second grid, moving
left must visit 45, not 40. [State rules](data-model.md) cover both directions.
**Alternatives rejected.** Native step enforcement can round on load; native
Page increments are browser-dependent. A stock stepped Radix slider offers
no separate first-in-direction rule. A hand-drawn draggable div would need
to recreate touch, range semantics and click-to-set.

## 4. Contrast and motion

**Decision.** Reuse `management_app/theme.py` and its global focus, motion and
forced-colour rules. Scope one stylesheet to these controls, including portals.
Use tokens for colours, type and radii. Treat the `tempo` gradient as decoration:
pair it with an inset high-contrast selection mark, distinct from the external
focus ring. Use an inset `control-line` on pressed segments and a check on
selected list options. Put the switch on `surface` or `surface-2`, not a
stack of tinted fills. Use an outline for track identification where needed.

**Why.** Sample minima measured with `tests/unit/test_theme.py::measure`
(light / dark, rounded here only):

| Pair | Ratio | Consequence |
| --- | --- | --- |
| `fg-subtle` / `surface-3` | 4.64 / 4.63 | Disabled text passes without opacity |
| `agent` / `agent-soft` over `surface-2` | 3.16 / 6.51 | Check the actual switch stack |
| `voice` / `surface-3` | 3.11 / 7.72 | Check the fill against the unfilled track |
| `ok` / `surface-3` | 3.13 / 8.01 | Same for the alternative fill |
| `tempo` / `surface` (worst stop) | 1.81 / 4.13 | Not sufficient as the only selected cue |

**Alternatives rejected.** Do not recolour the shared gradient or change
legacy selectors, which would alter existing pages. Do not lower thresholds
or rely on colour, shadow or motion alone. Check every newly used pair, not
just these samples.

## 5. One fixture host, no product page

**Decision.** Register a `/gallery` page on the fixture app in `tests/editor_app.py`
after `create_app`, before frontend export. Reuse an existing fixture gallery
if another section lands first. The page composes independent section functions
and one `components/theme_toggle.py` button. Use `tests/conftest.py`'s
`editor_host_factory` and the browser context pattern in `tests/browser/test_theme.py`.

**Why.** The app factory already injects `theme_css()`. The fixture exports its
own frontend. Keep sample state and registration out of `management_app/management_app.py`,
product navigation and the server route list. FR-032 assigns replacement of
temporary `rx.icon` symbols and plain containers to the second of #188 / #189.

**Alternatives rejected.** A product flag exposes a test route; separate
light/dark copies bypass the real switch and risk duplicate IDs. Waiting for
#124 blocks parallel work, and copying its icons or cards creates two owners.
