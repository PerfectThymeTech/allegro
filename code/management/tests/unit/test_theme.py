"""Design tokens meet WCAG 2.1 AA and default and custom nodes differ in more than color."""

import re

import pytest

from management_app import theme


def relative_luminance(color: str) -> float:
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    light, dark = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize(("foreground", "background"), theme.TEXT_PAIRS)
def test_text_pairs_meet_aa_for_normal_text(foreground, background):
    assert contrast(theme.COLORS[foreground], theme.COLORS[background]) >= 4.5


@pytest.mark.parametrize(("foreground", "background"), theme.GRAPHIC_PAIRS)
def test_essential_graphics_meet_aa_for_non_text(foreground, background):
    assert contrast(theme.COLORS[foreground], theme.COLORS[background]) >= 3.0


def test_required_tokens_exist():
    for name in ("brand", "surface", "surface-muted", "border", "text", "text-muted", "focus"):
        assert theme.COLORS[name].startswith("#") and len(theme.COLORS[name]) == 7
    assert {"default", "custom", "entry", "warning", "danger"} <= set(theme.NODE_STYLES)


def test_default_and_custom_nodes_differ_in_fill_icon_and_label():
    default, custom = theme.NODE_STYLES["default"], theme.NODE_STYLES["custom"]
    assert default["fill"] != custom["fill"]
    assert default["icon"] != custom["icon"]
    assert default["label"] == "Default" and custom["label"] == "Custom"
    assert default["border_style"] != custom["border_style"]
    assert theme.NODE_STYLES["entry"]["label"] == "Entry"
    assert theme.NODE_STYLES["warning"]["label"] == "Unreachable"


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
