"""The token stylesheet sets every token per theme, follows the OS without a class and is static."""

import re

import pytest

from management_app import theme


def block(css: str, selector: str) -> str:
    """Return the body of the first top-level rule in `css` whose selector is `selector`."""
    match = re.search(rf"(?m)^[ \t]*{re.escape(selector)}[ \t]*\{{", css)
    assert match, f"no rule for {selector!r}"
    depth, start = 1, match.end()
    for index in range(start, len(css)):
        if css[index] == "{":
            depth += 1
        elif css[index] == "}":
            depth -= 1
            if depth == 0:
                return css[start:index]
    raise AssertionError(f"unclosed rule for {selector!r}")


def declarations(body: str) -> dict[str, str]:
    assert "{" not in body, "nested rule in a declaration block"
    pairs = (item.split(":", 1) for item in body.split(";") if item.strip())
    return {name.strip(): value.strip() for name, value in pairs}


def custom_properties(tokens) -> dict[str, str]:
    return {f"--{name}": value for name, value in tokens.items()}


@pytest.fixture(scope="module")
def css() -> str:
    return theme.theme_css()


def test_root_holds_global_and_light_tokens(css):
    root = declarations(block(css, ":root"))
    expected = custom_properties({**theme.GLOBAL_TOKENS, **theme.THEME_TOKENS["light"]})
    assert expected.items() <= root.items()
    assert root["color-scheme"] == "light"


def test_dark_os_preference_applies_without_a_light_class(css):
    media = block(css, "@media (prefers-color-scheme: dark)")
    dark = declarations(block(media, ":root:not(.light)"))
    assert custom_properties(theme.THEME_TOKENS["dark"]).items() <= dark.items()
    assert dark["color-scheme"] == "dark"


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_theme_class_sets_its_tokens_and_colour_scheme(css, mode):
    rule = declarations(block(css, f":root.{mode}"))
    assert custom_properties(theme.THEME_TOKENS[mode]).items() <= rule.items()
    assert rule["color-scheme"] == mode


def test_body_paints_the_glow_over_the_background_in_the_token_font(css):
    body = declarations(block(css, "body"))
    assert body["background"] == "var(--glow), var(--bg)"
    assert body["background-attachment"] == "fixed"
    assert body["color"] == "var(--fg)"
    assert "var(--font)" in body["font"]


def test_stylesheet_loads_nothing_and_is_deterministic(css):
    for forbidden in ("@font-face", "@import", "url("):
        assert forbidden not in css
    assert "</" not in css
    assert theme.theme_css() == css


def test_keyboard_focus_shows_the_token_ring_everywhere(css):
    ring = declarations(block(css, ":where(:focus-visible)"))
    assert ring["outline"] == "2px solid var(--focus)"
    assert ring["outline-offset"] == "2px"
    assert ring["border-radius"] == "var(--r-6)"
    # xyflow sets `outline: none` on focused nodes and edges, so the graph repeats the ring with
    # enough specificity to win regardless of stylesheet order.
    parts = ("node", "edge", "pane", "controls-button")
    graph = ", ".join(f":root .react-flow .react-flow__{part}:focus-visible" for part in parts)
    assert declarations(block(css, graph)) == ring


def test_forced_colours_keep_focus_borders_and_selection_visible(css):
    media = block(css, "@media (forced-colors: active)")
    assert declarations(block(media, ":focus-visible"))["outline-color"] == "Highlight"
    controls = 'input, select, textarea, button, [role="combobox"], .caller-node'
    assert declarations(block(media, controls))["border"] == "1px solid CanvasText"
    selected = '[aria-current="page"], [aria-selected="true"], [aria-pressed="true"]'
    assert declarations(block(media, selected))["outline"] == "2px solid Highlight"


def test_radix_surfaces_overlay_font_and_focus_follow_the_tokens(css):
    radix = declarations(block(css, ":root .radix-themes"))
    assert radix["--color-background"] == "var(--surface)"
    assert radix["--color-panel-solid"] == "var(--surface)"
    assert radix["--color-overlay"] == "var(--scrim)"
    assert radix["--default-font-family"] == "var(--font)"
    assert radix["--focus-8"] == "var(--focus)"


def test_graph_background_edges_nodes_and_handles_follow_the_tokens(css):
    flow = declarations(block(css, ".react-flow"))
    assert flow["--xy-background-color"] == "var(--canvas-bg)"
    assert flow["--xy-background-pattern-color"] == "var(--grid-dot)"
    assert flow["--xy-edge-stroke"] == "var(--edge)"
    assert flow["--xy-node-background-color"] == "var(--node-bg)"
    assert flow["--xy-node-color"] == "var(--fg)"
    assert flow["--xy-node-border"] == "1px solid var(--node-line)"
    assert flow["--xy-handle-background-color"] == "var(--node-line)"
    assert flow["--xy-handle-border-color"] == "var(--surface)"
    assert flow["--xy-controls-button-background-color"] == "var(--surface)"
    assert flow["--xy-controls-button-color"] == "var(--fg-2)"
