"""The token stylesheet sets every token per theme, follows the OS without a class and is static."""

import ast
import io
import re
import tokenize
from collections.abc import Iterator
from pathlib import Path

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
    assert ring["border-radius"] == "var(--r-6) !important"
    # xyflow sets `outline: none` on focused nodes and edges, so the graph repeats the ring with
    # enough specificity to win regardless of stylesheet order.
    parts = ("node", "edge", "pane", "controls-button")
    graph = ", ".join(f":root .react-flow .react-flow__{part}:focus-visible" for part in parts)
    assert declarations(block(css, graph)) == ring


def test_forced_colours_keep_focus_borders_and_selection_visible(css):
    media = block(css, "@media (forced-colors: active)")
    assert declarations(block(media, ":focus-visible"))["outline-color"] == "Highlight"
    assert declarations(block(media, ".caller-node")) == {"border-color": "CanvasText !important"}
    controls = 'input, select, textarea, button, [role="combobox"]'
    assert declarations(block(media, controls))["border"] == "1px solid CanvasText"
    selected = '[aria-current="page"], [aria-selected="true"], [aria-pressed="true"]'
    assert declarations(block(media, selected))["outline"] == "2px solid Highlight"


def test_reduced_motion_stops_every_animation_and_transition(css):
    media = block(css, "@media (prefers-reduced-motion: reduce)")
    assert declarations(block(media, "*, *::before, *::after")) == {
        "animation": "none !important",
        "transition": "none !important",
        "scroll-behavior": "auto !important",
    }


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


APP = Path(theme.__file__).parent
LITERAL_RADIUS = re.compile(
    r"\b(?:border_radius|borderRadius|border-radius)[\"']?\s*[:=]\s*[\"']?[+-]?(?:\d|\.\d)"
)


def page_and_component_sources(app: Path) -> list[Path]:
    return sorted(
        path for directory in ("pages", "components") for path in (app / directory).rglob("*.py")
    )


def test_pages_and_components_use_radius_tokens():
    files = page_and_component_sources(APP)
    assert files
    found = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        for match in LITERAL_RADIUS.finditer(source):
            line = source.count("\n", 0, match.start()) + 1
            found.append(f"{path.relative_to(APP.parent)}:{line}: {match[0]}")
    assert not found, "literal radii (use a radius token):\n" + "\n".join(found)
    assert theme.GLOBAL_TOKENS["r-legacy-4"] == "4px"


HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?!\w)")
FUNCTION = re.compile(
    r"(?<![\w-])(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix|light-dark|device-cmyk)\(",
    re.IGNORECASE,
)
CSS_NAMED_COLOURS = frozenset(
    """
    aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet
    brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan
    darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen
    darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey
    darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite
    forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
    hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue
    lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon
    lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime
    limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple
    mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue
    mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
    palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
    powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen
    seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal
    thistle tomato transparent turquoise violet wheat white whitesmoke yellow yellowgreen
    """.split()
)
WORD = re.compile(r"(?<![\w#-])[a-z]+(?![\w-])", re.IGNORECASE)
DECLARATION = re.compile(r"(?:^|[\n{;,])\s*[\"']?(?P<key>[A-Za-z][\w-]*)[\"']?\s*:\s*")
STYLE_ASSIGNMENT = re.compile(r"""\.style\.(?P<key>[A-Za-z]\w*)\s*=\s*(?=["'`])""")
STYLE_SET_PROPERTY = re.compile(
    r"""\.\s*style\s*\.\s*setProperty\s*\(\s*(?P<quote>["'`])(?P<key>[A-Za-z][\w-]*)"""
    r"""(?P=quote)\s*,\s*(?=["'`])"""
)
DECLARATION_VALUE = re.compile(r""""[^"\n]*"|'[^'\n]*'|`[^`\n]*`|[^;{}\n]+""")
URL = re.compile(r"\burl\([^)]*\)", re.IGNORECASE)
TEXT_TOKENS = {
    tokenize.STRING,
    *(
        getattr(tokenize, name)
        for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE")
        if hasattr(tokenize, name)
    ),
}


def takes_colour(name: str) -> bool:
    key = re.sub(r"(?<=[a-z])[A-Z]", lambda match: "-" + match[0].lower(), name)
    key = key.replace("_", "-")
    return key.endswith("-color") or key in {
        "color",
        "background",
        "background-image",
        "border",
        "border-top",
        "border-right",
        "border-bottom",
        "border-left",
        "outline",
        "box-shadow",
        "text-shadow",
        "fill",
        "stroke",
        "text-decoration",
        "caret",
    }


def colours_in_value(value: str) -> list[tuple[int, str]]:
    # Skip URL fragments, but keep literal fallbacks inside var().
    value = URL.sub(lambda match: " " * len(match[0]), value)
    found = [(match.start(), match[0]) for match in HEX.finditer(value)]
    found.extend((match.start(), match[0][:-1]) for match in FUNCTION.finditer(value))
    found.extend(
        (match.start(), match[0])
        for match in WORD.finditer(value)
        if match[0].lower() in CSS_NAMED_COLOURS
    )
    return found


def python_style_values(tree: ast.AST) -> Iterator[ast.expr]:
    """Yield Python expressions assigned to colour-bearing style properties."""
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg is not None and takes_colour(node.arg):
            yield node.value
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if (
                    isinstance(key, ast.Constant)
                    and isinstance(key.value, str)
                    and takes_colour(key.value)
                ):
                    yield value
        elif isinstance(node, ast.Assign) and any(
            takes_colour(target.id if isinstance(target, ast.Name) else target.attr)
            for target in node.targets
            if isinstance(target, (ast.Name, ast.Attribute))
        ):
            yield node.value


def literal_colours(source: str) -> list[tuple[int, str]]:
    """Return literal colours used as Python style values or in embedded CSS and JS styles."""
    found: list[tuple[int, str]] = []
    # Nested style values can share AST nodes; report each literal only once.
    literals = {
        node
        for value in python_style_values(ast.parse(source))
        for node in ast.walk(value)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    for literal in literals:
        for offset, colour in colours_in_value(literal.value):
            line = literal.lineno + literal.value.count("\n", 0, offset)
            found.append((min(line, literal.end_lineno or literal.lineno), colour))

    for item in tokenize.generate_tokens(io.StringIO(source).readline):
        if item.type in TEXT_TOKENS:
            values = [
                (value.start(), value[0])
                for pattern in (DECLARATION, STYLE_ASSIGNMENT, STYLE_SET_PROPERTY)
                for match in pattern.finditer(item.string)
                if takes_colour(match["key"])
                if (value := DECLARATION_VALUE.match(item.string, match.end()))
            ]
            for start, value in values:
                for offset, colour in colours_in_value(value):
                    line = item.start[0] + item.string.count("\n", 0, start + offset)
                    found.append((line, colour))
    return sorted(found)


def test_the_literal_colour_guard_flags_colours_and_ignores_anchors():
    sample = (
        'link = rx.link("Skip", href="#main")  # #ffffff in a comment is fine\n'
        'note = rx.text("x", color="#a12622", id="#settings-form")\n'
        'CSS = f""".box {{ background: {var(\'surface\')}; white-space: nowrap;\n'
        '  border: 1px solid #DCE1DF; box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2); }}"""\n'
        'other = {"color": "white", "fill": "hsl(0 0% 0%)", "outline": "2px solid transparent"}\n'
        'prose = "Black, #abc and oklch(60% .2 30) are not style values here."\n'
        'link = rx.link("white", href="#abc", title="rebeccapurple")\n'
        'note = rx.text("x", color="rebeccapurple")\n'
        'CSS = ".note { background: oklch(60% .2 30); fill: url(#abc); }"\n'
        "JS = \"const style = {backgroundColor: 'red', borderColor: 'color(display-p3 1 0 0)'}\"\n"
    )
    assert literal_colours(sample) == [
        (2, "#a12622"),
        (4, "#DCE1DF"),
        (4, "rgba"),
        (5, "hsl"),
        (5, "transparent"),
        (5, "white"),
        (8, "rebeccapurple"),
        (9, "oklch"),
        (10, "color"),
        (10, "red"),
    ]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('note = rx.text("Status", color=rx.cond(active, "#a12622", var("fg")))', [(1, "#a12622")]),
        ('style = {"color": ("white")}', [(1, "white")]),
        ('note = rx.text(color=var("fg") if active else "black")', [(1, "black")]),
        ('style = {\n    "fill": nested(wrap("red")),\n}', [(2, "red")]),
        ('style = {"background": make_style(color="white")}', [(1, "white")]),
        ('style.color = "black"', [(1, "black")]),
    ],
)
def test_the_literal_colour_guard_checks_python_style_expressions(source, expected):
    assert literal_colours(source) == expected


def test_the_literal_colour_guard_accepts_nested_token_calls_prose_and_anchors():
    sample = (
        'note = rx.text("Black and #abc are prose.", color=rx.cond(active, var("fg"), '
        'theme.var("danger-ink")))\n'
        'link = rx.link("white", href="#abc", style={"fill": ("url(#abc)")})\n'
    )
    assert not literal_colours(sample)


def test_the_literal_colour_guard_checks_direct_javascript_style_assignments():
    sample = """JS = '''
row.style.backgroundColor = "#123456";
row.style.boxShadow = '0 0 2px rgba(0, 0, 0, .2)';
row.style.color = `red`;
row.style.color = "var(--fg)";
row.style.fill = 'url(#abc)';
row.style.whiteSpace = "pre-wrap";
row.href = '#abc';
row.textContent = 'Black and #abc are prose.';
const isRed = row.style.color === 'red';
'''
"""
    assert literal_colours(sample) == [(2, "#123456"), (3, "rgba"), (4, "red")]


def test_the_literal_colour_guard_checks_javascript_style_set_property():
    sample = """JS = '''
row.style.setProperty("background-color", "#123456");
row.style.setProperty("background-color", "var(--surface)");
row.style.setProperty(
    'box-shadow',
    '0 0 2px rgba(0, 0, 0, .2)',
    'important'
);
row.style.setProperty(`color`, `red`);
row.style.setProperty('fill', 'url(#abc)');
row.style.setProperty('font-family', 'black');
'''
"""
    assert literal_colours(sample) == [(2, "#123456"), (6, "rgba"), (9, "red")]


def literal_colour_findings(app: Path) -> list[str]:
    return [
        f"{path.relative_to(app.parent).as_posix()}:{line}: {colour}"
        for path in page_and_component_sources(app)
        for line, colour in literal_colours(path.read_text(encoding="utf-8"))
    ]


def test_the_literal_colour_guard_checks_nested_components(tmp_path):
    package = tmp_path / "management_app" / "components" / "nested"
    package.mkdir(parents=True)
    (package / "widget.py").write_text('style = {"color": "rebeccapurple"}\n', encoding="utf-8")
    assert literal_colour_findings(tmp_path / "management_app") == [
        "management_app/components/nested/widget.py:1: rebeccapurple",
    ]


def test_pages_and_components_contain_no_literal_colour():
    assert page_and_component_sources(APP)
    found = literal_colour_findings(APP)
    assert not found, "literal colours (use theme.var):\n" + "\n".join(found)
