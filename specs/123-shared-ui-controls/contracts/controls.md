# Shared controls: owner and browser contract

These are Python/Reflex factory contracts, not HTTP endpoints. The
[spec](../spec.md) fixes all sizes, colours, variants and examples; the
[model](../data-model.md) fixes transitions. Paths below are under
`code/management/management_app/components/`.

## Common rules

Mount `control_styles` once on the consuming page. Scope selectors to control
classes, including popups. Use #117 tokens, 24×24 px minimum hit areas,
visible focus and unclipped or otherwise fully readable labels. Disable
motion including pseudo-elements when requested. Preserve outlines and
selection with system colours and shapes in forced colours.

Owners supply meaningful names, stable IDs, typed variant choices, values
and change handlers. Reject blank static names, contradictory action/link
inputs, duplicate choice keys and invalid static ranges or limits at
construction. Dynamic values are owner-validated; controls must not send
out-of-range changes. Render text as text, not markup. No logging of values.
Disabled controls retain value and name but reject activation and changes;
expose native disabled state or `aria-disabled` with event suppression.
FR-004's muted style includes disabled tab and option examples.

### Ordered edits (US2, US3)

`text_input`, `textarea`, `slider` and `stepper` accept `edit_id` and
`reset_id` (nonnegative integers starting at zero). Each factory rejects
invalid static IDs immediately, before any `field` binding. Reactive IDs
remain the owner's responsibility. An `on_change` handler
receives `(value, edit_id, reset_id)`. A synchronous value-only handler
can ignore the trailing IDs. An asynchronous owner must echo the IDs with
the corresponding value in one update, dropping stale replies before
changing its own state. Never assign a new ID when a reply arrives.

For a deliberate replacement, increment `reset_id` and send the target
value with `edit_id=0`, even if the value equals an earlier edit or the
last acknowledged value. Preserve the latest reset ID across edits. Use a
separate sequence per control; see the [state model](../data-model.md).

## `controls.py` (US1, US3)

| Factory and inputs | Observable contract |
| --- | --- |
| `button` — label, variant, size, optional design icon, busy/disabled, optional pressed state, activation or trusted internal destination | Native non-submit button or styled anchor, never nested. Expose pressed state only for toggle buttons. Disabled links have no live destination. Guard busy activation without dropping focus. Reserve the label width under the spinner; announce “Working” once on entry. |
| `icon_button` — required name, icon, size and button options | Same name for `aria-label` and hover/focus tooltip. Hoverable, persistent while hovered or focused, dismissible with Escape. Hide decorative icons from assistive technology. |
| `chip`, `count_badge`, `status_dot` — text, variant, size or adornment as applicable | Text required for chips and badges. Expose the dot only with adjacent state text; hide the graphic. Support all US1 examples including live, draft and gating. |
| `key_hint` — displayed key sequence | `kbd` text, not a new shortcut or focus target. |

## `control_fields.py` (US2)

`field` binds its label to the actual control ID; accept an optional chip,
note, icon hint, byte limit and owner error. Use distinct label, hint,
counter and error IDs. Compose `aria-describedby` from present descriptions;
associate visible errors and set `aria-invalid` only while invalid. Keep
the changing count non-live; announce overflow through a separate field
message, not the toast. `byte_counter` also works beside a heading.

`text_input` supports a leading icon. `textarea` takes mono/prose mode,
read-only or editable value and maximum height. Grow and shrink on content
changes up to the cap, then scroll; preserve line breaks. Both relay the
whole value to an opted-in owner without a counter-specific request.

## `control_selection.py` (US3)

| Factory | Owner inputs and browser output |
| --- | --- |
| `segmented` | Named group of labelled buttons with optional icons. Click, Enter or Space selects one `aria-pressed=true`; activating it again cannot clear selection. |
| `tabs` | Named tablist and linked tab/panel pairs. Automatic selection, roving Tab stop; Left/Right cycle, Home/End first/last enabled. Tab enters the active panel; inactive panels absent or hidden. Keep the inset `tempo` underline plus a solid high-contrast selection cue. |
| `switch` | Name, boolean and optional On/Off text. `role=switch`, `aria-checked`, Space/click; retain 34×20 px visual inside an expanded target. |
| `slider` | Name, bounds, step, value, voice/ok fill and unit formatting. Native slider with accessible bounds, value and `aria-valuetext` (e.g. “45 seconds”), visible mono value (“45 s”). Emit the model's snapped value on key, click or drag, not focus. |
| `stepper` | Bounds, step, value and two owner-supplied button names. Buttons flank a tabular live value. Honour limit focus transfer and disable only the unavailable direction unless the entire control is disabled. |
| `select_trigger` | Name, choices, selected key and optional chip. Input-style combobox ending in one downward chevron; open listbox, arrows move, Enter commits, Escape cancels. Restore trigger focus on either close and report expanded/selected states. |

Use a `surface` popup with `control-line`, `r-8` and `shadow`, aligned to
the trigger and constrained to the viewport. Options are at least 34 px
high with `fg` text, `hover` highlight, visible keyboard focus and a check
for selection. Keep the selected chip in the trigger, not in the field label.

## `control_toast.py` (US4)

Mount `toast_region` once per consuming page. Pass the latest confirmation
identity and text only after its result is visible elsewhere. One stable
`role=status`, `aria-live=polite` node announces each displayed toast once.
Skip results superseded before display. A new identity replacing a visible
toast gets one announcement even when its text repeats. No separate live
copy, focusable content, queue or error mode. Use US4's geometry and motion and
the model's hover/replacement rules. Other controls' messages are independent.
When a toast appears, changes size or overlaps new keyboard focus, scroll
the owning container just enough to expose the control and its outline.
Keep focus on the control. Scrolling must not restart expiry, dismiss the
toast or cause a second announcement.

## Fixture boundary (US5)

`tests/gallery.py` composes the real theme button and independent sections.
`tests/gallery_controls.py` provides “Actions and form controls”, the six
family groups and all three US5 compositions, each with distinct IDs.
Label state examples, including hover and focus previews using the same
style rules as real interactions. Browser checks must exercise actual
hover and focus, not just previews. Use fixture data only. Keep the gallery
off product routes. The shared page header and theme switch serve both
sections. Use #124's design icons, cards and tiles; only the missing loader
uses the explicit icon fallback. The display section uses shared chips and
actions, including the facts Copy button and card actions. The small Retry
button preserves the data area's original callback (FR-032 and the
[display handoff](../../124-ui-display-components/contracts/display.md)).
