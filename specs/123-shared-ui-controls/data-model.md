# Control state and transitions

This is a UI model, not a persistence schema. Instances have stable,
page-unique IDs. Owners pass values and receive changes. Keep transient
interaction state local; a theme change must not remount a control. No
new storage, events to telemetry, domain records or service contracts.

| Entity | Inputs and invariants | Effect |
| --- | --- | --- |
| Action | Name, variant, size, optional icon, action **or** link, disabled, busy | Enabled activates once. Busy suppresses repeats, preserves dimensions and focus, then restores the original content. |
| Indicator | Text, family, size and optional decorative icon or dot | No event or focus stop; never convey state only by colour. |
| Choice set | Group name, ordered unique keys with labels and disabled flags, selected key, panels for tabs | Activation selects exactly one available key. Skip disabled keys. A one-tab list stays selected. Escape from select cancels tentative movement. |
| Switch | Name, checked boolean, optional state label | Space or click toggles once; text and checked state change together. |
| Numeric control | Name, minimum less than maximum, positive step, bounded value, display and spoken units | Commit one bounded value per change. Stepper buttons disable at their respective limits. Move focus to the opposite button only when the focused one becomes disabled. |
| Field | Label, value, optional byte limit, description IDs, owner error, disabled/read-only flags | Value is retained even when invalid. Read-only is not disabled. Recompute on initial render, input, paste and owner reset. |
| Confirmation | Result identity, plain text, hovered flag, optional dismissal timer | One current result per page, not a queue. Identity distinguishes repeated equal text. |

## Edit ordering (FR-011, FR-012, FR-015–018)

Each mounted text or numeric control keeps one draft and its `(reset_id,
edit_id)` pair. Each local edit advances the edit ID immediately, before
the owner replies. Compare reset IDs first, then edit IDs. An older pair
cannot replace the draft, change feedback or move focus. A higher reset
ID replaces the draft without firing a change callback; subsequent edits
start from the replacement. No value history or timing window is needed:
matching by value would suppress a reset to a previously typed value.

## Numeric movement (FR-011, FR-012)

For a slider let `q = (value - min) / step`. For `n = 1` (arrow) or `10`
(Page), use index `floor(q) + n` for increase and `ceil(q) - n` for decrease.
Clamp `min + index × step` to the bounds. Right/Up increase, Left/Down decrease.
Home and End choose the exact endpoints. A click or drag chooses the nearest
step with endpoints reachable. Focus alone never normalizes the stored value.
On a 30–120 grid with step 5, start fresh at 47 for each test: Right 50,
Left 45, Page Up 95, Page Down 30, Home 30, End 120. A stepper uses one
increment or decrement per activation and announces the resulting value.

## Byte feedback (FR-014–019)

Use the same string as the owner receives (browser textarea line breaks
are LF). Do not trim or normalize Unicode. If a positive limit `L` exists,
count `B` UTF-8 bytes and show comma-grouped `B of L bytes`. The first
warning byte is `(9 × L + 9) div 10` using integer division.

| Bytes for L = 4,096 | Display state | Invalid from length? |
| --- | --- | --- |
| 0–3,686 | Ordinary | No |
| 3,687–4,096 | `warn-ink` | No |
| 4,097 and above | `danger-ink`, “Too long by N bytes.” where N = B − L | Yes |

Update the visible error on every edit. Announce only on entry into overflow,
not on further changes above the limit. Clear and rearm at or below the
limit. Keep an independent owner error until the owner clears it. Either
error marks the field invalid; the counter never approves a save.

```mermaid
sequenceDiagram
    participant U as Editor
    participant F as Field
    participant O as Owner
    participant S as Existing server
    U->>F: Edit or paste
    F->>F: Count, render, announce crossing locally
    F->>O: Untruncated value, edit ID and reset ID
    O-->>F: Echo with original IDs or reset with a higher reset ID
    opt Future product submission, never in gallery
        O->>S: Submit through existing validated action
        S-->>O: Accepted or rejected
        O-->>F: Supply current value and inline error
    end
```

## Confirmation lifetime (FR-021, FR-022)

Mount the empty announcer once. Keep only the latest result, never a queue.
If a result is replaced before display, neither show nor announce it.
Update the announcer once per displayed toast. Replacing a visible toast
with a new identity announces the replacement once even if the text is
identical (replace the keyed child, not the region).

Cancel the previous timer on replacement. Start 3.4 s on display unless hovered.
Pointer entry cancels dismissal; leave starts a fresh 3.4 s without another
announcement. Ignore callbacks for stale identities. Expiry clears the
message; unmount cancels pending work. Neither changes focus. Motion settings
affect animation only, never this lifetime or the visible result elsewhere.
