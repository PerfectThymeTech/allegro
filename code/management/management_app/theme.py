"""Console v2 design tokens for the dark and light themes: colours, fonts, layout, node styles.

`GLOBAL_TOKENS` holds the tokens both themes share and `THEME_TOKENS` the value of every other
token in each theme, as CSS custom properties without the leading `--`. `theme_css()` writes
them into the stylesheet in the head of every route: `:root.dark` and `:root.light` apply the
stored choice, and without one a `prefers-color-scheme` rule follows the operating system.
Pages and components never use a literal colour (a unit test guards this); they use
`var(name)`, which fails on an unknown name, so a theme switch restyles every page at once.
A new token goes into `GLOBAL_TOKENS`, or into both themes of `THEME_TOKENS`, and each pair it
forms goes into `TEXT_PAIRS` or `GRAPHIC_PAIRS`.
Every `ContrastPair` in `TEXT_PAIRS` meets WCAG 2.1 AA for normal text (4.5:1) and every one in
`GRAPHIC_PAIRS` meets the 3:1 non-text minimum, in both themes, with translucent tokens blended
over the surface they sit on; `tests/unit/test_theme.py` checks both.
Default and custom graph nodes differ in fill, border style, icon and label, so the difference
never depends on color alone.
With `prefers-reduced-motion: reduce`, no animation or transition runs (a spinner shows as a
static ring), and forced colours keep focus outlines, control borders and selection visible.
"""

import re
from dataclasses import dataclass
from typing import Final, Literal

Theme = Literal["dark", "light"]
THEMES: Final[tuple[Theme, ...]] = ("dark", "light")

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_VAR = re.compile(r"var\(--([a-z0-9-]+)\)")


def alpha(hex_colour: str, opacity: float) -> str:
    """Return `#RRGGBB` at `opacity` as `rgba()`, for the translucent members of a family."""
    if not _HEX.fullmatch(hex_colour) or not 0 <= opacity <= 1:
        raise ValueError(f"invalid colour or opacity: {hex_colour} {opacity}")
    red, green, blue = (int(hex_colour[index : index + 2], 16) for index in (1, 3, 5))
    return f"rgba({red},{green},{blue},{opacity:g})"


def _family(name: str, base: str, ink: str, **opacities: float) -> dict[str, str]:
    """A colour family: its base, its text `-ink`, and `-soft`/`-line`/`-ghost` from the base."""
    derived = {f"{name}-{suffix}": alpha(base, value) for suffix, value in opacities.items()}
    return {name: base, f"{name}-ink": ink, **derived}


_FONT_FALLBACKS = '"Segoe UI", "Liberation Sans", Arial, system-ui, sans-serif'
_GLOW = (
    "radial-gradient(900px 520px at 14% -10%, rgba(34,211,238,.10), transparent 62%), "
    "radial-gradient(820px 560px at 104% 108%, rgba(139,92,246,{violet}), transparent 62%)"
)
_FONT_SIZES: Final = (
    "10.5", "11", "11.5", "12", "12.5", "13", "13.5", "14", "14.5", "15", "17", "18", "24", "30",
    "54",
)  # fmt: skip

# Vertical padding, margins and gaps: today's size, then the one of the Compact density. `sp-*`
# also set horizontal gaps and the minimum size of targets, so they never change.
_VERTICAL: Final = {
    3: 2, 4: 2, 5: 3, 6: 4, 7: 4, 8: 5, 9: 5, 10: 6, 11: 6, 12: 8, 14: 9, 16: 10, 18: 11, 20: 12,
    24: 14,
}  # fmt: skip
COMPACT_TOKENS: Final = {f"v-{size}": f"{small}px" for size, small in _VERTICAL.items()}

GLOBAL_TOKENS: Final[dict[str, str]] = {
    "font": f'"Segoe UI Variable Text", {_FONT_FALLBACKS}',
    "font-d": f'"Segoe UI Variable Display", {_FONT_FALLBACKS}',
    "mono": '"Cascadia Code", "Cascadia Mono", Consolas, "Liberation Mono", '
    '"DejaVu Sans Mono", monospace',
    "nav-w": "236px",
    "nav-w-rail": "64px",
    "top-h": "56px",
    "tempo": "linear-gradient(90deg, #8B5CF6 0%, #3B82F6 55%, #22D3EE 100%)",
    "btn": "linear-gradient(135deg, #7C3AED 0%, #2563EB 55%, #0E7490 100%)",
    "bot": "linear-gradient(135deg, #7C3AED, #0E7490)",
    "on-btn": "#FFFFFF",
    "glyph": "#FFFFFF",
    "glyph-2": "#3D4BD6",
    "scrim": "rgba(2,6,23,.55)",
    "dialog-shadow": "0 30px 80px rgba(2,6,23,.55)",
    "btn-shadow": "0 6px 16px rgba(37,99,235,.28)",
    "mark-shadow": "0 4px 12px rgba(59,130,246,.32)",
    "avatar": "linear-gradient(135deg, #475569, #1E293B)",
    "mic": "linear-gradient(135deg, #0E7490, #0891B2)",
    "ping": "rgba(74,222,128,.55)",
    "pulse": "rgba(34,211,238,.55)",
    "seg-shadow": "0 1px 2px rgba(0,0,0,.2)",
    **{f"r-{size}": f"{size}px" for size in (5, 6, 7, 8, 9, 10, 12, 14)},
    "r-legacy-4": "4px",
    "r-pill": "99px",
    **{f"fs-{size.replace('.', '-')}": f"{size}px" for size in _FONT_SIZES},
    **{f"fw-{weight}": str(weight) for weight in (400, 600, 650, 700)},
    # Preserve existing sizes and weights outside the v2 design scale.
    "fs-legacy-16": "16px",
    "fs-legacy-20": "20px",
    "fs-legacy-markdown-h1": "1.5em",
    "fs-legacy-markdown-h2": "1.25em",
    "fs-legacy-markdown-h3": "1.1em",
    "fw-legacy-500": "500",
    "lh-body": "1.45",
    **{f"sp-{size}": f"{size}px" for size in (2, 4, 6, 8, 10, 12, 14, 16, 20, 24)},
    **{f"v-{size}": f"{size}px" for size in _VERTICAL},
}

THEME_TOKENS: Final[dict[Theme, dict[str, str]]] = {
    "dark": {
        "bg": "#0A0F22",
        "nav-bg": "#0C1229",
        "top-bg": "rgba(10,15,34,.82)",
        "surface": "#111833",
        "surface-2": "#161F3E",
        "surface-3": "#1F2A50",
        "glass": "rgba(17,24,51,.72)",
        "code-bg": "#0D1430",
        "glow": _GLOW.format(violet=".14"),
        "hover": "rgba(148,163,214,.07)",
        "active-bg": "rgba(148,163,214,.12)",
        "sel-bg": "rgba(34,211,238,.07)",
        "chip-bg": "rgba(148,163,214,.08)",
        "line": "#222D55",
        "line-soft": "#1A2347",
        "line-strong": "#34437B",
        "control-line": "#6B76A0",
        "fg": "#EEF1FA",
        "fg-2": "#C9D0E6",
        "fg-muted": "#A3AECD",
        "fg-subtle": "#8894B8",
        "toast-bg": "var(--fg)",
        "toast-fg": "var(--bg)",
        **_family("voice", "#22D3EE", "#67E8F9", soft=0.13, line=0.38, ghost=0.05),
        **_family("text", "#A78BFA", "#C4B5FD", soft=0.15, line=0.40, ghost=0.05),
        **_family("agent", "#34D399", "#6EE7B7", soft=0.13, line=0.38, ghost=0.05),
        **_family("tool", "#60A5FA", "#93C5FD", soft=0.14),
        **_family("warn", "#FBBF24", "#FCD34D", soft=0.13, line=0.48, ghost=0.05),
        **_family("danger", "#F87171", "#FCA5A5", soft=0.14, line=0.42, ghost=0.05),
        **_family("ok", "#4ADE80", "#86EFAC", soft=0.12, line=0.38),
        "focus": "#7DD3FC",
        "shadow": "inset 0 1px 0 rgba(255,255,255,.03), 0 10px 30px rgba(2,6,23,.32)",
        "canvas-bg": "#0B1126",
        "grid-dot": "rgba(148,163,214,.17)",
        "grp-bg": "rgba(22,31,62,.78)",
        "grp-def": "rgba(30,42,80,.42)",
        "node-bg": "#18223F",
        "node-shadow": "0 6px 16px rgba(2,6,23,.45)",
        "node-line": "#6C7699",
        "edge": "#6876A5",
        "edge-soft": "#6B769D",
        "bubble": "#151E3B",
        "bubble-voice": "rgba(34,211,238,.10)",
        "bubble-text": "rgba(167,139,250,.12)",
    },
    "light": {
        "bg": "#F4F6FB",
        "nav-bg": "#FBFCFE",
        "top-bg": "rgba(250,251,254,.86)",
        "surface": "#FFFFFF",
        "surface-2": "#F6F8FC",
        "surface-3": "#E8ECF5",
        "glass": "rgba(255,255,255,.8)",
        "code-bg": "#F8F9FD",
        "glow": _GLOW.format(violet=".08"),
        "hover": "rgba(30,41,82,.05)",
        "active-bg": "rgba(30,41,82,.075)",
        "sel-bg": "rgba(8,145,178,.06)",
        "chip-bg": "rgba(30,41,82,.05)",
        "line": "#DFE4EF",
        "line-soft": "#EBEEF5",
        "line-strong": "#C3CBDF",
        "control-line": "#7E859B",
        "fg": "#0E132D",
        "fg-2": "#28324F",
        "fg-muted": "#4A5576",
        "fg-subtle": "#5D688C",
        "toast-bg": "var(--fg)",
        "toast-fg": "var(--bg)",
        **_family("voice", "#0891B2", "#0D6B85", soft=0.10, line=0.36, ghost=0.04),
        **_family("text", "#7C3AED", "#6D28D9", soft=0.09, line=0.32, ghost=0.035),
        **_family("agent", "#059669", "#047051", soft=0.10, line=0.34, ghost=0.04),
        **_family("tool", "#2563EB", "#1D4ED8", soft=0.09),
        **_family("warn", "#C96E06", "#9F4908", soft=0.10, line=0.46, ghost=0.045),
        **_family("danger", "#DC2626", "#B91C1C", soft=0.09, line=0.38, ghost=0.04),
        **_family("ok", "#159946", "#137136", soft=0.10, line=0.36),
        "focus": "#0891B2",
        "shadow": "0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06)",
        "canvas-bg": "#F7F9FD",
        "grid-dot": "rgba(30,41,82,.14)",
        "grp-bg": "rgba(255,255,255,.9)",
        "grp-def": "rgba(232,236,245,.65)",
        "node-bg": "#FFFFFF",
        "node-shadow": "0 4px 12px rgba(16,24,40,.08)",
        "node-line": "#7F8599",
        "edge": "#7A85A4",
        "edge-soft": "#7D859C",
        "bubble": "#F2F4FA",
        "bubble-voice": "rgba(8,145,178,.08)",
        "bubble-text": "rgba(124,58,237,.07)",
    },
}


def var(name: str) -> str:
    """Return the CSS reference to token `name`; raise `KeyError` if no such token exists."""
    if name not in GLOBAL_TOKENS and name not in THEME_TOKENS["dark"]:
        raise KeyError(name)
    return f"var(--{name})"


def resolve(name: str, theme: Theme) -> str:
    """Return the concrete value of token `name` in `theme`, following `var()` references."""
    value = GLOBAL_TOKENS[name] if name in GLOBAL_TOKENS else THEME_TOKENS[theme][name]
    return _VAR.sub(lambda match: resolve(match.group(1), theme), value)


def _properties(tokens: dict[str, str]) -> dict[str, str]:
    return {f"--{name}": value for name, value in tokens.items()}


def _rule(selector: str, declarations: dict[str, str], indent: str = "") -> str:
    lines = [f"{indent}  {name}: {value};" for name, value in declarations.items()]
    return "\n".join((f"{indent}{selector} {{", *lines, f"{indent}}}"))


def theme_css() -> str:
    """Return the token stylesheet for the document head.

    `:root` holds the global tokens and the light theme. Reflex's pre-paint script puts `light`
    or `dark` on `<html>`; until it does, or for an unknown stored value, the OS preference picks
    the theme. A theme switch changes only that class, so every `var()` consumer updates at once.
    """
    light = {**_properties(THEME_TOKENS["light"]), "color-scheme": "light"}
    dark = {**_properties(THEME_TOKENS["dark"]), "color-scheme": "dark"}
    body = {
        "background": "var(--glow), var(--bg)",
        "background-attachment": "fixed",
        "color": "var(--fg)",
        "font": "var(--fs-14)/var(--lh-body) var(--font)",
    }
    # The ring's corners are 6 px only while focused: `!important` outranks a component's own
    # radius (a pill, the graph collapse button), which comes back once focus moves on.
    ring = {
        "outline": "2px solid var(--focus)",
        "outline-offset": "2px",
        "border-radius": "var(--r-6) !important",
    }
    # xyflow sets `outline: none` on focused nodes and edges; these selectors outrank its rules.
    graph_focus = ", ".join(
        f":root .react-flow .react-flow__{part}:focus-visible"
        for part in ("node", "edge", "pane", "controls-button")
    )
    forced = (
        _rule(":focus-visible", {"outline-color": "Highlight"}, "  "),
        _rule(
            'input, select, textarea, button, [role="combobox"]',
            {"border": "1px solid CanvasText"},
            "  ",
        ),
        # Override the inline node colour, but preserve dashed borders and selection widths.
        _rule(".caller-node", {"border-color": "CanvasText !important"}, "  "),
        _rule(
            '[aria-current="page"], [aria-selected="true"], [aria-pressed="true"]',
            {"outline": "2px solid Highlight"},
            "  ",
        ),
    )
    still = {
        "animation": "none !important",
        "transition": "none !important",
        "scroll-behavior": "auto !important",
    }
    radix = {
        "--color-background": "var(--surface)",
        "--color-panel-solid": "var(--surface)",
        "--color-overlay": "var(--scrim)",
        "--default-font-family": "var(--font)",
        "--focus-8": "var(--focus)",
    }
    flow = {
        "--xy-background-color": "var(--canvas-bg)",
        "--xy-background-pattern-color": "var(--grid-dot)",
        "--xy-edge-stroke": "var(--edge)",
        "--xy-node-background-color": "var(--node-bg)",
        "--xy-node-color": "var(--fg)",
        "--xy-node-border": "1px solid var(--node-line)",
        "--xy-handle-background-color": "var(--node-line)",
        "--xy-handle-border-color": "var(--surface)",
        "--xy-controls-button-background-color": "var(--surface)",
        "--xy-controls-button-color": "var(--fg-2)",
    }
    dense = ':root[data-density="compact"]'
    rules = (
        _rule(":root", {**_properties(GLOBAL_TOKENS), **light}),
        "@media (prefers-color-scheme: dark) {\n" + _rule(":root:not(.light)", dark, "  ") + "\n}",
        _rule(":root.light", light),
        _rule(":root.dark", dark),
        _rule(dense, _properties(COMPACT_TOKENS)),
        # Radix stacks and grids take their gap from a class, not from a token.
        *(
            _rule(f"{dense} .rt-r-gap-{step}", {"row-gap": f"var(--v-{size})"})
            for step, size in enumerate((4, 8, 12, 16, 24), 1)
        ),
        _rule("body", body),
        _rule(":where(:focus-visible)", ring),
        _rule(graph_focus, ring),
        "@media (forced-colors: active) {\n" + "\n".join(forced) + "\n}",
        "@media (prefers-reduced-motion: reduce) {\n"
        + _rule("*, *::before, *::after", still, "  ")
        + "\n}",
        _rule(":root .radix-themes", radix),
        _rule(".react-flow", flow),
    )
    return "\n".join(rules) + "\n"


Kind = Literal["text", "graphic"]


@dataclass(frozen=True)
class ContrastPair:
    """A foreground token on a background token, stacked over `over` (nearest first).

    A translucent background is blended over `over` before measuring; the deepest layer is
    opaque. Text pairs need 4.5:1 and graphic pairs 3:1 in both themes (data-model.md).
    """

    foreground: str
    background: str
    over: tuple[str, ...] = ()
    kind: Kind = "text"


Place = tuple[str, tuple[str, ...]]

# Where text and controls sit: each surface, with what shows through a translucent one.
SURFACES: Final[tuple[Place, ...]] = (
    ("bg", ()),
    ("nav-bg", ()),
    ("surface", ()),
    ("surface-2", ()),
    ("surface-3", ()),
    ("canvas-bg", ()),
    ("top-bg", ("bg",)),
)
# The configuration graph's canvas and the group fills drawn on it.
CANVAS: Final[tuple[Place, ...]] = (
    ("canvas-bg", ()),
    ("grp-bg", ("canvas-bg",)),
    ("grp-def", ("canvas-bg",)),
)
# The fills under a graph node's title, notes and badges: a custom node's, a default community's
# over the canvas, and a default agent's over its default community.
NODE_FILLS: Final[tuple[Place, ...]] = (
    ("node-bg", ()),
    ("grp-def", ("canvas-bg",)),
    ("grp-def", ("grp-def", "canvas-bg")),
)
_FAMILIES = ("voice", "text", "agent", "tool", "warn", "danger", "ok")
_ROW_STATES: Final[tuple[Place, ...]] = (("hover", ("surface",)), ("sel-bg", ("surface",)))

# Minimum segment opacity against the surface-3 track and marker surround in both themes.
METER_MIN_OPACITY: Final[dict[str, float]] = {
    "agent": 0.96,
    "voice": 0.98,
    "text": 0.75,
    "tool": 0.8,
    "fg-muted": 0.75,
    "warn": 0.98,
}


def _on(foreground: str, places: tuple[Place, ...], kind: Kind) -> list[ContrastPair]:
    return [ContrastPair(foreground, background, over, kind) for background, over in places]


def _notice_pairs(kind: Kind) -> list[ContrastPair]:
    return [
        ContrastPair(f"{family}-ink", f"{family}-ghost", (base,), kind)
        for family in ("voice", "warn", "danger")
        for base in ("surface", "bg")
    ]


def _text_pairs() -> tuple[ContrastPair, ...]:
    pairs = _notice_pairs("text")
    for foreground in ("fg", "fg-2", "fg-muted", "fg-subtle"):
        pairs += _on(foreground, SURFACES + _ROW_STATES, "text")
    for background in ("code-bg", "bubble", "bubble-voice", "bubble-text"):
        pairs.append(ContrastPair("fg", background, ("surface",)))
    for background in ("chip-bg", "active-bg"):
        pairs.append(ContrastPair("fg", background, ("surface",)))
    for layer, under in _ROW_STATES:
        pairs.append(ContrastPair("fg-2", "chip-bg", (layer, *under)))
    for family in _FAMILIES:
        for surface, over in SURFACES:
            pairs.append(ContrastPair(f"{family}-ink", f"{family}-soft", (surface, *over)))
        pairs += _on(f"{family}-ink", SURFACES, "text")
    for foreground in ("fg", "agent-ink", "warn-ink", "danger-ink"):
        pairs += _on(foreground, NODE_FILLS, "text")
    # Agent Studio: names and chips on its cards and group frames.
    studio = NODE_FILLS + CANVAS[1:2]
    for foreground in ("fg", "fg-2", "fg-muted"):
        pairs += _on(foreground, studio, "text")
    for family in ("voice", "text", "agent", "tool", "warn", "danger"):
        for fill, over in studio:
            pairs.append(ContrastPair(f"{family}-ink", f"{family}-soft", (fill, *over)))
    pairs += [ContrastPair("on-btn", "btn"), ContrastPair("toast-fg", "toast-bg")]
    pairs += [
        ContrastPair("bg", "fg"),
        ContrastPair("fg-2", "code-bg"),
        ContrastPair("fg", "hover", ("surface-2",)),
    ]
    for surface in ("surface", "surface-2"):
        pairs += [
            ContrastPair("fg-2", "hover", (surface,)),
            ContrastPair("fg-2", "chip-bg", (surface,)),
            ContrastPair("fg-muted", "chip-bg", (surface,)),
        ]
    return tuple(pairs)


def _graphic_pairs() -> tuple[ContrastPair, ...]:
    # `line`, `line-soft` and `line-strong` are decorative dividers, never the only cue for a
    # control, so they are not graphic pairs; control borders use `control-line`.
    pairs = _notice_pairs("graphic")
    for foreground in ("control-line", "focus"):
        pairs += _on(foreground, SURFACES, "graphic")
    for foreground in ("focus", "voice", "voice-ink"):
        pairs += _on(foreground, _ROW_STATES, "graphic")
    for foreground in ("fg-2", "fg-muted", "fg-subtle", "ok-ink", "warn-ink"):
        pairs += _on(foreground, SURFACES, "graphic")
    for family in _FAMILIES:
        pairs += _on(family, SURFACES + CANVAS[1:], "graphic")
        for surface, over in SURFACES + _ROW_STATES:
            pairs.append(
                ContrastPair(f"{family}-ink", f"{family}-soft", (surface, *over), "graphic")
            )
    pairs += _on(
        "node-line", NODE_FILLS[:1] + CANVAS + (("surface-2", ()), ("surface-3", ())), "graphic"
    )
    for foreground in ("edge", "edge-soft"):
        pairs += _on(foreground, SURFACES + CANVAS[1:], "graphic")
    pairs += [
        ContrastPair("fg-subtle", "surface-3", kind="graphic"),
        ContrastPair("control-line", "code-bg", kind="graphic"),
        ContrastPair("danger", "code-bg", kind="graphic"),
        ContrastPair("focus", "hover", ("surface",), "graphic"),
    ]
    for surface in ("surface", "surface-2"):
        pairs += [
            ContrastPair("agent", "agent-soft", (surface,), "graphic"),
            ContrastPair("fg", surface, kind="graphic"),
            ContrastPair("fg", "hover", (surface,), "graphic"),
        ]
    return tuple(pairs)


TEXT_PAIRS: Final[tuple[ContrastPair, ...]] = _text_pairs()
GRAPHIC_PAIRS: Final[tuple[ContrastPair, ...]] = _graphic_pairs()

NODE_STYLES: Final[dict[str, dict[str, str]]] = {
    "default": {
        "fill": var("grp-def"),
        "border": var("node-line"),
        "border_style": "dashed",
        "icon": "lock",
        "label": "Default",
    },
    "custom": {
        "fill": var("node-bg"),
        "border": var("node-line"),
        "border_style": "solid",
        "icon": "pencil",
        "label": "Custom",
    },
    "entry": {"color": var("agent-ink"), "icon": "flag", "label": "Entry"},
    "warning": {
        "color": var("warn-ink"),
        "fill": var("warn-soft"),
        "icon": "triangle-alert",
        "label": "Unreachable",
    },
    "danger": {
        "color": var("danger-ink"),
        "fill": var("danger-soft"),
        "icon": "circle-x",
        "label": "Invalid",
    },
}

SIDEBAR_WIDTH: Final = "232px"
NARROW_BREAKPOINT_PX: Final = 768
BREAKPOINT_RAIL_PX: Final = 1180
