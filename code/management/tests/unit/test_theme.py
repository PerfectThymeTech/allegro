"""Both themes meet WCAG 2.2 AA, and default and custom nodes differ in more than color."""

import re

import pytest

from management_app import theme

Colour = tuple[float, float, float, float]

_RGBA = re.compile(r"rgba\((\d+),(\d+),(\d+),([\d.]+)\)")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
MINIMUM = {"text": 4.5, "graphic": 3.0}

SURFACES = (
    ("bg", ()),
    ("nav-bg", ()),
    ("surface", ()),
    ("surface-2", ()),
    ("surface-3", ()),
    ("canvas-bg", ()),
    ("top-bg", ("bg",)),
)
CANVAS = (("canvas-bg", ()), ("grp-bg", ("canvas-bg",)), ("grp-def", ("canvas-bg",)))
FAMILIES = ("voice", "text", "agent", "tool", "warn", "danger", "ok")


def _on(foreground, places, kind):
    return [(foreground, background, over, kind) for background, over in places]


def design_pairs() -> list[tuple[str, str, tuple[str, ...], str]]:
    """The data-model.md Contrast pair table, row by row."""
    pairs = []
    for foreground in ("fg", "fg-2", "fg-muted", "fg-subtle"):
        pairs += _on(foreground, SURFACES, "text")
    for background in ("code-bg", "bubble", "bubble-voice", "bubble-text"):
        pairs.append(("fg", background, ("surface",), "text"))
    for background in ("chip-bg", "hover", "active-bg", "sel-bg"):
        pairs.append(("fg", background, ("surface",), "text"))
    for family in FAMILIES:
        for surface, over in SURFACES:
            pairs.append((f"{family}-ink", f"{family}-soft", (surface, *over), "text"))
        pairs += _on(f"{family}-ink", SURFACES, "text")
    pairs += [("on-btn", "btn", (), "text"), ("toast-fg", "toast-bg", (), "text")]
    for foreground in ("control-line", "focus"):
        pairs += _on(foreground, SURFACES, "graphic")
    for family in FAMILIES:
        pairs += _on(family, SURFACES + CANVAS[1:], "graphic")
    pairs += _on("node-line", CANVAS + (("surface-2", ()), ("surface-3", ())), "graphic")
    for foreground in ("edge", "edge-soft"):
        pairs += _on(foreground, SURFACES + CANVAS[1:], "graphic")
    return pairs


DESIGN_PAIRS = design_pairs()

# Shared controls also appear on selected and hovered dataset rows.
CONTROL_PAIRS = [
    ("on-btn", "btn", (), "text"),
    ("bg", "fg", (), "text"),
    ("fg-2", "code-bg", (), "text"),
    ("fg-subtle", "surface-3", (), "text"),
    ("fg-subtle", "surface-3", (), "graphic"),
    ("control-line", "surface-3", (), "graphic"),
    ("control-line", "code-bg", (), "graphic"),
    ("danger", "code-bg", (), "graphic"),
    ("focus", "hover", ("surface",), "graphic"),
    ("fg-2", "chip-bg", ("hover", "surface"), "text"),
    ("fg-2", "chip-bg", ("sel-bg", "surface"), "text"),
    *((fill, "surface-3", (), "graphic") for fill in ("voice", "ok")),
]
for surface in ("surface", "surface-2"):
    CONTROL_PAIRS.extend(
        (ink, surface, (), "text")
        for ink in ("fg", "fg-2", "fg-muted", "fg-subtle", "text-ink", "warn-ink", "danger-ink")
    )
    CONTROL_PAIRS.extend(
        (f"{family}-ink", f"{family}-soft", (surface,), "text") for family in FAMILIES
    )
    CONTROL_PAIRS.extend(
        (ink, surface, (), "graphic")
        for ink in ("control-line", "focus", "fg", "agent", "voice", "ok", "danger")
    )
    CONTROL_PAIRS += [
        ("fg-2", "chip-bg", (surface,), "text"),
        ("fg-muted", "chip-bg", (surface,), "text"),
        ("fg", "hover", (surface,), "text"),
        ("fg-2", "hover", (surface,), "text"),
        ("fg", "hover", (surface,), "graphic"),
        ("agent", "agent-soft", (surface,), "graphic"),
    ]


def parse(value: str) -> Colour:
    if _HEX.fullmatch(value):
        red, green, blue = (int(value[index : index + 2], 16) for index in (1, 3, 5))
        return (red, green, blue, 1.0)
    match = _RGBA.fullmatch(value)
    assert match, f"not a colour: {value}"
    red, green, blue, opacity = match.groups()
    return (int(red), int(green), int(blue), float(opacity))


def colours(name: str, mode: str) -> list[Colour]:
    """The token's colour, or each stop of a gradient token."""
    value = theme.resolve(name, mode)
    if value.startswith("linear-gradient("):
        return [parse(stop) for stop in _HEX.findall(value)]
    return [parse(value)]


def flatten(layers: list[Colour]) -> Colour:
    """Blend `layers`, nearest first, over the last one, which must be opaque."""
    result = layers[-1]
    assert result[3] == 1.0, "the deepest layer must be opaque"
    for top in reversed(layers[:-1]):
        opacity = top[3]
        mixed = (a * opacity + b * (1 - opacity) for a, b in zip(top[:3], result[:3], strict=True))
        result = (*mixed, 1.0)
    return result


def relative_luminance(colour: Colour) -> float:
    channels = [value / 255 for value in colour[:3]]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: Colour, second: Colour) -> float:
    light, dark = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def measure(foreground: str, background: str, over: tuple[str, ...], mode: str) -> float:
    """The worst ratio of `foreground` on `background` blended over `over`, nearest first."""
    under = [parse(theme.resolve(name, mode)) for name in over]
    ratios = []
    for back in colours(background, mode):
        backdrop = flatten([back, *under])
        for fore in colours(foreground, mode):
            ratios.append(contrast(flatten([fore, backdrop]), backdrop))
    return min(ratios)


def pair_id(pair) -> str:
    foreground, background, over, kind = pair
    return " over ".join((f"{kind} {foreground} on {background}", *over))


def declared() -> set[tuple[str, str, tuple[str, ...], str]]:
    pairs = (*theme.TEXT_PAIRS, *theme.GRAPHIC_PAIRS)
    return {(pair.foreground, pair.background, pair.over, pair.kind) for pair in pairs}


@pytest.mark.parametrize("mode", theme.THEMES)
@pytest.mark.parametrize("pair", DESIGN_PAIRS, ids=pair_id)
def test_design_pair_meets_wcag_aa(pair, mode):
    foreground, background, over, kind = pair
    assert measure(foreground, background, over, mode) >= MINIMUM[kind]


def test_theme_declares_every_design_pair_with_its_kind():
    assert all(pair.kind == "text" for pair in theme.TEXT_PAIRS)
    assert all(pair.kind == "graphic" for pair in theme.GRAPHIC_PAIRS)
    assert set(DESIGN_PAIRS) <= declared()


@pytest.mark.parametrize("mode", theme.THEMES)
@pytest.mark.parametrize("pair", CONTROL_PAIRS, ids=pair_id)
def test_shared_control_stack_is_declared_and_meets_minimum(pair, mode):
    assert measure(*pair[:3], mode) >= MINIMUM[pair[3]]
    assert pair in declared()


@pytest.mark.parametrize("mode", theme.THEMES)
def test_every_declared_pair_meets_its_minimum(mode):
    failures = [
        f"{pair_id(pair)}: {measure(*pair[:3], mode):.2f}"
        for pair in sorted(declared())
        if measure(*pair[:3], mode) < MINIMUM[pair[3]]
    ]
    assert not failures


def test_display_pairs_include_row_layers_tiles_notices_and_meter_target():
    expected = set()
    for layer in ("hover", "sel-bg"):
        for name in ("fg", "fg-2", "fg-muted", "fg-subtle"):
            expected.add((name, layer, ("surface",), "text"))
        for name in ("focus", "voice", "voice-ink"):
            expected.add((name, layer, ("surface",), "graphic"))
    for under in (("surface",), ("surface-2",), ("hover", "surface"), ("sel-bg", "surface")):
        for family in FAMILIES:
            expected.add((f"{family}-ink", f"{family}-soft", under, "graphic"))
    for family in ("voice", "warn", "danger"):
        for base in ("surface", "bg"):
            expected.add((f"{family}-ink", f"{family}-ghost", (base,), "text"))
            expected.add((f"{family}-ink", f"{family}-ghost", (base,), "graphic"))
    expected.add(("fg-2", "surface-3", (), "graphic"))
    for base in ("surface", "surface-2", "surface-3"):
        expected.add(("fg-muted", base, (), "graphic"))
    assert expected <= declared()


@pytest.mark.parametrize("mode", theme.THEMES)
def test_meter_segments_contrast_with_track_and_target_surround_at_minimum_opacity(mode):
    track = parse(theme.resolve("surface-3", mode))
    assert set(theme.METER_MIN_OPACITY) == {"voice", "text", "tool", "agent", "fg-muted", "warn"}
    for name, minimum in theme.METER_MIN_OPACITY.items():
        assert (name, "surface-3", (), "graphic") in declared()
        assert 0 < minimum <= 1
        rgb = parse(theme.resolve(name, mode))[:3]
        segment = flatten([(*rgb, minimum), track])
        assert contrast(segment, track) >= 3, name


def test_decorative_lines_are_not_graphic_pairs():
    foregrounds = {pair.foreground for pair in theme.GRAPHIC_PAIRS}
    assert not foregrounds & {"line", "line-soft", "line-strong"}


def test_surface_and_canvas_sets_match_the_design():
    assert theme.SURFACES == SURFACES
    assert theme.CANVAS == CANVAS


# Text on graph nodes: titles and notes in `fg`, badges in `fg` or an ink, on each node fill.
NODE_FILLS = (
    ("node-bg", ()),
    ("grp-def", ("canvas-bg",)),
    ("grp-def", ("grp-def", "canvas-bg")),
)
NODE_TEXT_PAIRS = [
    (foreground, background, over, "text")
    for foreground in ("fg", "agent-ink", "warn-ink", "danger-ink")
    for background, over in NODE_FILLS
]


def test_graph_node_fills_are_the_painted_ones():
    assert theme.NODE_FILLS == NODE_FILLS
    assert theme.NODE_STYLES["custom"]["fill"] == theme.var("node-bg")
    assert theme.NODE_STYLES["default"]["fill"] == theme.var("grp-def")


@pytest.mark.parametrize("mode", theme.THEMES)
@pytest.mark.parametrize("pair", NODE_TEXT_PAIRS, ids=pair_id)
def test_graph_node_text_pair_is_declared_and_reads_at_4_5_to_1(pair, mode):
    assert pair in declared()
    assert measure(*pair[:3], mode) >= MINIMUM["text"]


NAMED_PAIRS = [
    *[("FR-015", "dark", "edge", name, (), 3.0) for name in ("surface-2", "surface-3")],
    *[("FR-015", "light", "edge", name, over, 3.0) for name, over in SURFACES],
    *[
        ("FR-015", mode, "edge-soft", name, over, 3.0)
        for mode in theme.THEMES
        for name, over in SURFACES
    ],
    ("FR-015", "light", "warn", "bg", (), 3.0),
    ("FR-015", "light", "warn", "surface-3", (), 3.0),
    ("FR-015", "light", "ok", "surface-3", (), 3.0),
    *[
        ("FR-016", mode, "control-line", name, over, 3.0)
        for mode in theme.THEMES
        for name, over in SURFACES
    ],
    *[
        ("FR-016", mode, "node-line", name, over, 3.0)
        for mode in theme.THEMES
        for name, over in (*CANVAS, ("surface-2", ()), ("surface-3", ()))
    ],
    *[
        ("FR-017", "light", f"{family}-ink", f"{family}-soft", (name, *over), 4.5)
        for family in ("warn", "ok")
        for name, over in SURFACES
    ],
    *[("FR-018", mode, "fg-subtle", "surface-3", (), 4.5) for mode in theme.THEMES],
    ("FR-018", "light", "warn-ink", "surface-3", (), 4.5),
    ("FR-018", "light", "ok-ink", "surface-3", (), 4.5),
]


@pytest.mark.parametrize(
    ("requirement", "mode", "foreground", "background", "over", "minimum"),
    NAMED_PAIRS,
    ids=[f"{r} {m} {f} on {' over '.join((b, *o))}" for r, m, f, b, o, _ in NAMED_PAIRS],
)
def test_issue_failing_pair_is_fixed(requirement, mode, foreground, background, over, minimum):
    assert measure(foreground, background, over, mode) >= minimum, requirement


def test_white_reads_on_every_primary_button_stop():
    stops = colours("btn", "dark")
    assert len(stops) == 3
    white = parse(theme.resolve("on-btn", "dark"))
    assert white[:3] == (255, 255, 255)
    for stop in stops:
        assert contrast(white, stop) >= 5.1


def test_required_tokens_exist():
    for name in ("surface", "line", "control-line", "fg", "fg-muted", "focus"):
        for mode in theme.THEMES:
            assert theme.resolve(name, mode)
    assert {"default", "custom", "entry", "warning", "danger"} <= set(theme.NODE_STYLES)


def test_the_single_palette_constants_are_gone():
    for name in ("COLORS", "FONT_FAMILY", "FOCUS_RING"):
        assert not hasattr(theme, name)


NODE_TOKENS = {
    "default": {
        "fill": "var(--grp-def)",
        "border": "var(--node-line)",
        "border_style": "dashed",
        "icon": "lock",
        "label": "Default",
    },
    "custom": {
        "fill": "var(--node-bg)",
        "border": "var(--node-line)",
        "border_style": "solid",
        "icon": "pencil",
        "label": "Custom",
    },
    "entry": {"color": "var(--agent-ink)", "icon": "flag", "label": "Entry"},
    "warning": {
        "color": "var(--warn-ink)",
        "fill": "var(--warn-soft)",
        "icon": "triangle-alert",
        "label": "Unreachable",
    },
    "danger": {
        "color": "var(--danger-ink)",
        "fill": "var(--danger-soft)",
        "icon": "circle-x",
        "label": "Invalid",
    },
}


def token_value(reference: str, mode: str) -> str:
    match = re.fullmatch(r"var\(--([a-z0-9-]+)\)", reference)
    assert match, f"not a token reference: {reference}"
    return theme.resolve(match.group(1), mode)


def test_node_styles_use_the_design_tokens():
    assert theme.NODE_STYLES == NODE_TOKENS


@pytest.mark.parametrize("mode", theme.THEMES)
def test_default_and_custom_nodes_differ_in_fill_icon_and_label(mode):
    default, custom = theme.NODE_STYLES["default"], theme.NODE_STYLES["custom"]
    assert token_value(default["fill"], mode) != token_value(custom["fill"], mode)
    assert default["border_style"] != custom["border_style"]
    assert default["icon"] != custom["icon"]
    assert (default["label"], custom["label"]) == ("Default", "Custom")
    assert theme.NODE_STYLES["entry"]["label"] == "Entry"


def test_unreachable_and_invalid_keep_their_icon_and_label():
    warning, danger = theme.NODE_STYLES["warning"], theme.NODE_STYLES["danger"]
    assert (warning["icon"], warning["label"]) == ("triangle-alert", "Unreachable")
    assert (danger["icon"], danger["label"]) == ("circle-x", "Invalid")


FONT_FALLBACKS = '"Segoe UI", "Liberation Sans", Arial, system-ui, sans-serif'
GLOW = (
    "radial-gradient(900px 520px at 14% -10%, rgba(34,211,238,.10), transparent 62%), "
    "radial-gradient(820px 560px at 104% 108%, rgba(139,92,246,{violet}), transparent 62%)"
)

GLOBAL_VALUES = {
    "font": f'"Segoe UI Variable Text", {FONT_FALLBACKS}',
    "font-d": f'"Segoe UI Variable Display", {FONT_FALLBACKS}',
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
    "r-pill": "99px",
    **{
        f"fs-{name}": f"{size}px"
        for name, size in (
            ("10-5", "10.5"),
            ("11", "11"),
            ("11-5", "11.5"),
            ("12", "12"),
            ("12-5", "12.5"),
            ("13", "13"),
            ("13-5", "13.5"),
            ("14", "14"),
            ("14-5", "14.5"),
            ("15", "15"),
            ("17", "17"),
            ("18", "18"),
            ("24", "24"),
            ("30", "30"),
            ("54", "54"),
        )
    },
    **{f"fw-{weight}": str(weight) for weight in (400, 600, 650, 700)},
    "lh-body": "1.45",
    **{f"sp-{size}": f"{size}px" for size in (2, 4, 6, 8, 10, 12, 14, 16, 20, 24)},
    **{f"v-{n}": f"{n}px" for n in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24)},
}

DARK_VALUES = {
    "bg": "#0A0F22",
    "nav-bg": "#0C1229",
    "top-bg": "rgba(10,15,34,.82)",
    "surface": "#111833",
    "surface-2": "#161F3E",
    "surface-3": "#1F2A50",
    "glass": "rgba(17,24,51,.72)",
    "code-bg": "#0D1430",
    "glow": GLOW.format(violet=".14"),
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
    "voice": "#22D3EE",
    "voice-ink": "#67E8F9",
    "voice-soft": "rgba(34,211,238,0.13)",
    "voice-line": "rgba(34,211,238,0.38)",
    "voice-ghost": "rgba(34,211,238,0.05)",
    "text": "#A78BFA",
    "text-ink": "#C4B5FD",
    "text-soft": "rgba(167,139,250,0.15)",
    "text-line": "rgba(167,139,250,0.4)",
    "text-ghost": "rgba(167,139,250,0.05)",
    "agent": "#34D399",
    "agent-ink": "#6EE7B7",
    "agent-soft": "rgba(52,211,153,0.13)",
    "agent-line": "rgba(52,211,153,0.38)",
    "agent-ghost": "rgba(52,211,153,0.05)",
    "tool": "#60A5FA",
    "tool-ink": "#93C5FD",
    "tool-soft": "rgba(96,165,250,0.14)",
    "warn": "#FBBF24",
    "warn-ink": "#FCD34D",
    "warn-soft": "rgba(251,191,36,0.13)",
    "warn-line": "rgba(251,191,36,0.48)",
    "warn-ghost": "rgba(251,191,36,0.05)",
    "danger": "#F87171",
    "danger-ink": "#FCA5A5",
    "danger-soft": "rgba(248,113,113,0.14)",
    "danger-line": "rgba(248,113,113,0.42)",
    "danger-ghost": "rgba(248,113,113,0.05)",
    "ok": "#4ADE80",
    "ok-ink": "#86EFAC",
    "ok-soft": "rgba(74,222,128,0.12)",
    "ok-line": "rgba(74,222,128,0.38)",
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
}

LIGHT_VALUES = {
    "bg": "#F4F6FB",
    "nav-bg": "#FBFCFE",
    "top-bg": "rgba(250,251,254,.86)",
    "surface": "#FFFFFF",
    "surface-2": "#F6F8FC",
    "surface-3": "#E8ECF5",
    "glass": "rgba(255,255,255,.8)",
    "code-bg": "#F8F9FD",
    "glow": GLOW.format(violet=".08"),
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
    "voice": "#0891B2",
    "voice-ink": "#0D6B85",
    "voice-soft": "rgba(8,145,178,0.1)",
    "voice-line": "rgba(8,145,178,0.36)",
    "voice-ghost": "rgba(8,145,178,0.04)",
    "text": "#7C3AED",
    "text-ink": "#6D28D9",
    "text-soft": "rgba(124,58,237,0.09)",
    "text-line": "rgba(124,58,237,0.32)",
    "text-ghost": "rgba(124,58,237,0.035)",
    "agent": "#059669",
    "agent-ink": "#047051",
    "agent-soft": "rgba(5,150,105,0.1)",
    "agent-line": "rgba(5,150,105,0.34)",
    "agent-ghost": "rgba(5,150,105,0.04)",
    "tool": "#2563EB",
    "tool-ink": "#1D4ED8",
    "tool-soft": "rgba(37,99,235,0.09)",
    "warn": "#C96E06",
    "warn-ink": "#9F4908",
    "warn-soft": "rgba(201,110,6,0.1)",
    "warn-line": "rgba(201,110,6,0.46)",
    "warn-ghost": "rgba(201,110,6,0.045)",
    "danger": "#DC2626",
    "danger-ink": "#B91C1C",
    "danger-soft": "rgba(220,38,38,0.09)",
    "danger-line": "rgba(220,38,38,0.38)",
    "danger-ghost": "rgba(220,38,38,0.04)",
    "ok": "#159946",
    "ok-ink": "#137136",
    "ok-soft": "rgba(21,153,70,0.1)",
    "ok-line": "rgba(21,153,70,0.36)",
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
}


def test_themes_are_dark_and_light():
    assert theme.THEMES == ("dark", "light")
    assert set(theme.THEME_TOKENS) == set(theme.THEMES)


def test_both_themes_define_the_same_tokens_in_one_scope_only():
    assert set(theme.THEME_TOKENS["dark"]) == set(theme.THEME_TOKENS["light"])
    assert not set(theme.THEME_TOKENS["dark"]) & set(theme.GLOBAL_TOKENS)


def test_token_names_are_css_identifiers_and_values_stay_inside_their_declaration():
    tokens = {**theme.GLOBAL_TOKENS, **theme.THEME_TOKENS["dark"], **theme.THEME_TOKENS["light"]}
    for name, value in tokens.items():
        assert re.fullmatch(r"[a-z][a-z0-9-]*", name), name
        assert not set(value) & set(";{}<>"), name


def test_var_names_a_known_token():
    assert theme.var("surface-2") == "var(--surface-2)"
    assert theme.var("btn") == "var(--btn)"
    with pytest.raises(KeyError):
        theme.var("nope")


def test_alpha_derives_a_translucent_colour_from_its_base():
    assert theme.alpha("#22D3EE", 0.13) == "rgba(34,211,238,0.13)"
    assert theme.alpha("#7c3aed", 0.035) == "rgba(124,58,237,0.035)"


def test_resolve_follows_var_references():
    assert theme.resolve("toast-bg", "dark") == "#EEF1FA"
    assert theme.resolve("toast-fg", "light") == "#F4F6FB"
    assert theme.resolve("surface-2", "light") == "#F6F8FC"
    assert theme.resolve("btn", "dark") == GLOBAL_VALUES["btn"]
    with pytest.raises(KeyError):
        theme.resolve("nope", "dark")


@pytest.mark.parametrize(("name", "value"), GLOBAL_VALUES.items())
def test_global_token_has_its_design_value(name, value):
    assert theme.GLOBAL_TOKENS[name] == value


@pytest.mark.parametrize(
    ("mode", "name", "value"),
    [("dark", name, value) for name, value in DARK_VALUES.items()]
    + [("light", name, value) for name, value in LIGHT_VALUES.items()],
)
def test_theme_token_has_its_design_value(mode, name, value):
    assert theme.THEME_TOKENS[mode][name] == value


def test_every_theme_token_is_listed_in_the_design():
    assert set(theme.THEME_TOKENS["dark"]) == set(DARK_VALUES)
    assert set(DARK_VALUES) == set(LIGHT_VALUES)


def test_layout_constants():
    assert theme.BREAKPOINT_RAIL_PX == 1180
    assert theme.NARROW_BREAKPOINT_PX == 768
    assert theme.SIDEBAR_WIDTH == "232px"
