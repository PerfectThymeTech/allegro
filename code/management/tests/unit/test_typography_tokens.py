"""Guard application-owned typography in Python styles and embedded CSS/JS (FR-003)."""

import re
import unittest
from pathlib import Path

from management_app import theme

APP = Path(theme.__file__).parent
DECLARATION = re.compile(
    r"\bfont(?:[_-](?:size|weight|family)|Size|Weight|Family)?[\"']?\s*[:=]\s*[\"']?"
    r"(?P<value>\{?(?:theme\.)?var\([^)]+\)\}?|[-\w.]+)"
)
TOKEN = re.compile(r"\{?(?:var\(--([\w-]+)\)|(?:theme\.)?var\([\"']([\w-]+)[\"']\))\}?")


def unthemed_typography(source: str) -> list[tuple[int, str]]:
    """Return the lines and values of style declarations that bypass the token registry."""
    findings = []
    for declaration in DECLARATION.finditer(source):
        value = declaration["value"]
        token = TOKEN.fullmatch(value)
        if value == "inherit" or (token and (token[1] or token[2]) in theme.GLOBAL_TOKENS):
            continue
        findings.append((source.count("\n", 0, declaration.start()) + 1, value))
    return findings


class TestTypographyTokens(unittest.TestCase):
    def test_guard_flags_old_values_and_unknown_tokens_but_accepts_inheritance(self):
        sample = "\n".join(
            (
                'rx.el.legend(label, font_size="16px")',
                ".menu { font-weight: 600; }",
                'const style = {fontSize: 14, fontWeight: "bold"};',
                '{"font_family": "inherit", "font_size": var("fs-14")}',
                'const style = {fontSize: "var(--does-not-exist)"};',
                "f'.menu {{ font-size: {var(\"fs-14\")}; }}'",
                ".label { font: 16px Arial; } .button { font: inherit; }",
            )
        )
        self.assertEqual(
            unthemed_typography(sample),
            [
                (1, "16px"),
                (2, "600"),
                (3, "14"),
                (3, "bold"),
                (5, "var(--does-not-exist)"),
                (7, "16px"),
            ],
        )

    def test_guard_accepts_qualified_calls_and_flags_unknown_tokens(self):
        sample = "\n".join(
            (
                'rx.el.legend(label, font_size=theme.var("fs-14"))',
                "{'font_weight': theme.var('fw-600')}",
                "f'.menu {{ font-family: {theme.var(\"font\")}; }}'",
                'rx.el.legend(label, font_size=theme.var("does-not-exist"))',
                "f'.menu {{ font-size: {theme.var(\"does-not-exist\")}; }}'",
            )
        )
        self.assertEqual(
            unthemed_typography(sample),
            [(4, 'theme.var("does-not-exist")'), (5, '{theme.var("does-not-exist")}')],
        )

    def test_pages_and_components_use_named_type_sizes_weights_and_families(self):
        paths = sorted(
            path for area in ("pages", "components") for path in (APP / area).rglob("*.py")
        )
        self.assertTrue(paths)
        findings = [
            f"{path.relative_to(APP)}:{line}: {value}"
            for path in paths
            for line, value in unthemed_typography(path.read_text(encoding="utf-8"))
        ]
        self.assertFalse(findings, "use a typography token:\n" + "\n".join(findings))

    def test_legacy_type_tokens_keep_the_existing_values_in_both_themes(self):
        expected = {
            "fs-legacy-16": "16px",
            "fs-legacy-20": "20px",
            "fs-legacy-markdown-h1": "1.5em",
            "fs-legacy-markdown-h2": "1.25em",
            "fs-legacy-markdown-h3": "1.1em",
            "fw-legacy-500": "500",
        }
        for mode in theme.THEMES:
            resolved = {name: theme.resolve(name, mode) for name in expected}
            self.assertEqual(resolved, expected)
