# Data Model: Console v2 · Design tokens and light/dark theme

Nothing is stored on the server. The entities below are the theme preference
in the browser and the design data in `management_app/theme.py`.

## Theme preference (browser only)

| Field | Value |
| --- | --- |
| Storage | `localStorage["theme"]`, managed by Reflex's `ThemeProvider` |
| Values | `light`, `dark` or `system` |
| Default | `system` (`rx.Config(default_color_mode="system")`) |
| Resolved theme | `light` or `dark`, held as the class on `<html>` and the Radix root, plus `style.colorScheme` |
| Sent to the server | Never (FR-008) |
| Cleared by sign-out | No. Sign-out clears only `sessionStorage` (`components/frame.py`, `components/session_warning.py`), so the choice survives sign-out and sign-in in the same browser (FR-008). |

State transitions:

```mermaid
stateDiagram-v2
    [*] --> system: first visit, no stored value
    system --> light: OS reports light or no preference
    system --> dark: OS reports dark
    light --> dark: theme button
    dark --> light: theme button
    note right of system
        Resolved on every load and on a live OS change.
        An unknown stored value acts as system (R1).
    end note
```

The theme button always stores an explicit `light` or `dark`. Choosing
"Match system" again belongs to #168.

## Design token

| Field | Meaning |
| --- | --- |
| `name` | CSS custom property name without `--`, for example `surface-2` |
| `scope` | `global` (same in both themes) or `theme` (one value per theme) |
| `value` | CSS value: a colour, `rgba()`, gradient, shadow, font stack or size |
| `kind` | `colour`, `gradient`, `shadow`, `font`, `size`, `radius`, `type`, `space` |

Validation rules:

- `THEME_TOKENS["dark"]` and `THEME_TOKENS["light"]` have exactly the same
  names.
- A name exists in only one scope.
- `theme.var(name)` raises `KeyError` for an unknown name.
- Pages and components never hold a literal colour (R9).

### Global tokens

| Token | Value |
| --- | --- |
| `font` | "Segoe UI Variable Text", "Segoe UI", "Liberation Sans", Arial, system-ui, sans-serif |
| `font-d` | "Segoe UI Variable Display", "Segoe UI", "Liberation Sans", Arial, system-ui, sans-serif |
| `mono` | "Cascadia Code", "Cascadia Mono", Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace |
| `nav-w`, `nav-w-rail`, `top-h` | 236px, 64px, 56px (defined now, applied by #127) |
| `tempo` | linear-gradient(90deg, #8B5CF6 0%, #3B82F6 55%, #22D3EE 100%) |
| `btn` | linear-gradient(135deg, #7C3AED 0%, #2563EB 55%, #0E7490 100%) |
| `bot` | linear-gradient(135deg, #7C3AED, #0E7490) |
| `on-btn`, `glyph`, `glyph-2` | #FFFFFF, #FFFFFF, #3D4BD6 |
| `scrim`, `dialog-shadow` | rgba(2,6,23,.55), 0 30px 80px rgba(2,6,23,.55) |
| `btn-shadow`, `mark-shadow` | 0 6px 16px rgba(37,99,235,.28), 0 4px 12px rgba(59,130,246,.32) |
| `avatar`, `mic` | linear-gradient(135deg, #475569, #1E293B), linear-gradient(135deg, #0E7490, #0891B2) |
| `ping`, `pulse` | rgba(74,222,128,.55), rgba(34,211,238,.55) |
| `seg-shadow` | 0 1px 2px rgba(0,0,0,.2) |
| `r-5` … `r-14`, `r-pill` | 5, 6, 7, 8, 9, 10, 12, 14 px; 99px |
| `r-legacy-4` | 4px; preserves existing corners outside the design scale |
| `fs-10-5` … `fs-15`, `fs-17`, `fs-18`, `fs-24`, `fs-30`, `fs-54` | 10.5 to 15 px in half steps, then 17, 18, 24, 30, 54 px |
| `fw-400`, `fw-600`, `fw-650`, `fw-700` | 400, 600, 650, 700 |
| `fs-legacy-16`, `fs-legacy-20`, `fw-legacy-500` | 16px, 20px, 500; preserve pre-existing typography outside the design scale |
| `fs-legacy-markdown-h1`, `fs-legacy-markdown-h2`, `fs-legacy-markdown-h3` | 1.5em, 1.25em, 1.1em; preserve relative sizes for formatted transcript headings |
| `lh-body` | 1.45 (body text is `fs-14`) |
| `sp-2` … `sp-24` | 2, 4, 6, 8, 10, 12, 14, 16, 20, 24 px |

Breakpoints can't be CSS variables in media queries, so they are Python
constants: `BREAKPOINT_RAIL_PX = 1180` and `NARROW_BREAKPOINT_PX = 768`.
Today's `SIDEBAR_WIDTH` (232 px) stays until #127 (Q1).

### Theme tokens

`†` marks a value that differs from the design to meet WCAG 2.1 AA
([research.md](research.md) R4). `α n` means the family base at opacity `n`.
`*` marks a token added by this feature.

| Group | Token | Dark | Light |
| --- | --- | --- | --- |
| Surfaces | `bg`, `nav-bg` | #0A0F22, #0C1229 | #F4F6FB, #FBFCFE |
| | `top-bg` | rgba(10,15,34,.82) | rgba(250,251,254,.86) |
| | `surface`, `surface-2`, `surface-3` | #111833, #161F3E, #1F2A50 | #FFFFFF, #F6F8FC, #E8ECF5 |
| | `glass`, `code-bg` | rgba(17,24,51,.72), #0D1430 | rgba(255,255,255,.8), #F8F9FD |
| | `glow` | radial cyan .10 at 14% −10%, radial violet .14 at 104% 108% | same shape, violet .08 |
| States | `hover`, `active-bg` | rgba(148,163,214,.07), rgba(148,163,214,.12) | rgba(30,41,82,.05), rgba(30,41,82,.075) |
| | `sel-bg`, `chip-bg` | rgba(34,211,238,.07), rgba(148,163,214,.08) | rgba(8,145,178,.06), rgba(30,41,82,.05) |
| Lines | `line`, `line-soft`, `line-strong` (decorative) | #222D55, #1A2347, #34437B | #DFE4EF, #EBEEF5, #C3CBDF |
| | `control-line` * | #6B76A0 | #7E859B |
| Text | `fg`, `fg-2`, `fg-muted` | #EEF1FA, #C9D0E6, #A3AECD | #0E132D, #28324F, #4A5576 |
| | `fg-subtle` | #8894B8 † | #5D688C † |
| | `toast-bg`, `toast-fg` * | `var(--fg)`, `var(--bg)` | `var(--fg)`, `var(--bg)` |
| Voice | `voice`, `voice-ink` | #22D3EE, #67E8F9 | #0891B2, #0D6B85 † |
| | `voice-soft`, `voice-line`, `voice-ghost` | α .13, .38, .05 | α .10, .36, .04 |
| Text channel | `text`, `text-ink` | #A78BFA, #C4B5FD | #7C3AED, #6D28D9 |
| | `text-soft`, `text-line`, `text-ghost` | α .15, .40, .05 | α .09, .32, .035 |
| Agent | `agent`, `agent-ink` | #34D399, #6EE7B7 | #059669, #047051 † |
| | `agent-soft`, `agent-line`, `agent-ghost` | α .13, .38, .05 | α .10, .34, .04 |
| Tool | `tool`, `tool-ink`, `tool-soft` | #60A5FA, #93C5FD, α .14 | #2563EB, #1D4ED8, α .09 |
| Warn | `warn`, `warn-ink` | #FBBF24, #FCD34D | #C96E06 †, #9F4908 † |
| | `warn-soft`, `warn-line`, `warn-ghost` | α .13, .48, .05 | α .10, .46, .045 (of the new base) |
| Danger | `danger`, `danger-ink`, `danger-soft`, `danger-line` | #F87171, #FCA5A5, α .14, α .42 | #DC2626, #B91C1C, α .09, α .38 |
| Ok | `ok`, `ok-ink` | #4ADE80, #86EFAC | #159946 †, #137136 † |
| | `ok-soft`, `ok-line` | α .12, .38 | α .10, .36 (of the new base) |
| Focus | `focus` | #7DD3FC | #0891B2 |
| Depth | `shadow` | inset 0 1px 0 rgba(255,255,255,.03), 0 10px 30px rgba(2,6,23,.32) | 0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06) |
| Canvas | `canvas-bg`, `grid-dot` | #0B1126, rgba(148,163,214,.17) | #F7F9FD, rgba(30,41,82,.14) |
| | `grp-bg`, `grp-def` | rgba(22,31,62,.78), rgba(30,42,80,.42) | rgba(255,255,255,.9), rgba(232,236,245,.65) |
| | `node-bg`, `node-shadow` | #18223F, 0 6px 16px rgba(2,6,23,.45) | #FFFFFF, 0 4px 12px rgba(16,24,40,.08) |
| | `node-line` | #6C7699 † | #7F8599 † |
| | `edge`, `edge-soft` | #6876A5 †, #6B769D † | #7A85A4 †, #7D859C † |
| Chat | `bubble`, `bubble-voice`, `bubble-text` | #151E3B, rgba(34,211,238,.10), rgba(167,139,250,.12) | #F2F4FA, rgba(8,145,178,.08), rgba(124,58,237,.07) |

## Contrast pair

| Field | Meaning |
| --- | --- |
| `foreground` | Token name of the text or graphic |
| `background` | Token name it sits on directly |
| `over` | Surfaces the background (and a translucent foreground) is blended over, in order; empty when both are opaque |
| `kind` | `text` (minimum 4.5:1) or `graphic` (minimum 3:1) |

The **surface set** is `bg`, `nav-bg`, `surface`, `surface-2`, `surface-3`,
`canvas-bg` and `top-bg` over `bg`. The **canvas set** is `canvas-bg`,
`grp-bg` over `canvas-bg`, and `grp-def` over `canvas-bg`.

| Kind | Pairs, each checked in both themes |
| --- | --- |
| text | `fg`, `fg-2`, `fg-muted`, `fg-subtle` on every surface; `fg` on `code-bg`, `bubble`, `bubble-voice`, `bubble-text`, `chip-bg`, `hover`, `active-bg`, `sel-bg` over `surface` |
| text | each family `-ink` (voice, text, agent, tool, warn, danger, ok) on its `-soft` over every surface, and on every surface directly |
| text | `on-btn` on each `btn` gradient stop (#7C3AED, #2563EB, #0E7490); `toast-fg` on `toast-bg` |
| graphic | `control-line` and `focus` on every surface |
| graphic | each family base (voice, text, agent, tool, warn, danger, ok) on every surface and the canvas set |
| graphic | `node-line` on the canvas set, `surface-2` and `surface-3` |
| graphic | `edge`, `edge-soft` on every surface and the canvas set |

`line`, `line-soft` and `line-strong` are decorative and not graphic pairs (Q3).
The test also names the issue's failing pairs (FR-015 to FR-018), so a
regression points at the requirement.

## Node style

`NODE_STYLES[kind]` keeps today's keys, so `state/configuration_editor.py`
doesn't change shape. Values become token references.

| Kind | Fill | Border | Border style | Icon | Label |
| --- | --- | --- | --- | --- | --- |
| `default` | `var(--grp-def)` | `var(--node-line)` | dashed | `lock` | Default |
| `custom` | `var(--node-bg)` | `var(--node-line)` | solid | `pencil` | Custom |
| `entry` | — | — (text `var(--agent-ink)`) | — | `flag` | Entry |
| `warning` | `var(--warn-soft)` | — (text `var(--warn-ink)`) | — | `triangle-alert` | Unreachable |
| `danger` | `var(--danger-soft)` | — (text `var(--danger-ink)`) | — | `circle-x` | Invalid |

Default and custom differ in fill, border style, icon and label in both
themes, so the difference never depends on colour alone. The test resolves
each `var()` per theme and checks that the two fills differ.
