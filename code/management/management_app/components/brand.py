"""The Allegro brand mark and Login wordmark, drawn inline so their colours follow the theme.

The artwork keeps the geometry of the former mark and logo files. The tile paints the
primary-button gradient with the brand-mark shadow; the speech bubble and sparkle use `glyph` and
the level bars `glyph-2`. The wordmark reads "Alle" in `fg` and "gro" in `text-ink`.
"""

from typing import cast

import reflex as rx

from management_app.theme import var

BUBBLE = "M12 14h24a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4H24l-7 6v-6h-5a4 4 0 0 1-4-4V18a4 4 0 0 1 4-4z"
SPARKLE = "M41 3l1 4 4 1-4 1-1 4-1-4-4-1 4-1z"
BARS = ((15, 22, 4), (20, 19, 10), (25, 17, 14), (30, 20, 8))
# The logo keeps the former artwork's 196 x 48 proportions at 240 px wide.
LOGO_HEIGHT = "calc(240px * 48 / 196)"
# The drawing area of the wordmark ends with the word, so that the logo can be centered.
WORD_WIDTH = 95


def _glyphs() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.svg(
            rx.el.svg.path(d=BUBBLE, style={"fill": var("glyph")}),
            rx.el.svg.g(
                *[
                    rx.el.svg.rect(x=x, y=y, width=3, height=height, rx="1.5")
                    for x, y, height in BARS
                ],
                style={"fill": var("glyph-2")},
            ),
            rx.el.svg.path(d=SPARKLE, style={"fill": var("glyph")}),
            view_box="0 0 48 48",
            width="100%",
            height="100%",
            aria_hidden="true",
            focusable="false",
            display="block",
        ),
    )


def brand_mark(size: str, radius: str) -> rx.Component:
    """The decorative mark: a `size` square tile with `radius` corners (12/48 of the side)."""
    return cast(
        rx.Component,
        rx.box(
            _glyphs(),
            width=size,
            height=size,
            flex_shrink="0",
            border_radius=radius,
            background=var("btn"),
            box_shadow=var("mark-shadow"),
            aria_hidden="true",
        ),
    )


def brand_logo() -> rx.Component:
    """The Login logo: the mark and the "Allegro" wordmark, one image named "Allegro"."""
    return cast(
        rx.Component,
        rx.box(
            rx.box(
                _glyphs(),
                width=LOGO_HEIGHT,
                height="100%",
                flex_shrink="0",
                border_radius=var("r-14"),
                background=var("btn"),
                box_shadow=var("mark-shadow"),
            ),
            rx.el.svg(
                rx.el.svg.text(
                    rx.el.svg.tspan("Alle", style={"fill": var("fg")}),
                    rx.el.svg.tspan("gro", style={"fill": var("text-ink")}),
                    x=60,
                    y=33,
                    style={
                        "font_family": var("font-d"),
                        "font_size": var("fs-24"),
                        "font_weight": var("fw-700"),
                        "letter_spacing": "0",
                    },
                ),
                view_box=f"48 0 {WORD_WIDTH} 48",
                width=f"calc(240px * {WORD_WIDTH} / 196)",
                height="100%",
                flex_shrink="0",
                aria_hidden="true",
                focusable="false",
                display="block",
                overflow="visible",
            ),
            display="flex",
            justify_content="center",
            width="240px",
            height=LOGO_HEIGHT,
            role="img",
            aria_label="Allegro",
            data_testid="login-logo",
        ),
    )
