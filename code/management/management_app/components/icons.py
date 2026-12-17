"""Decorative Console icons. The containing control supplies its accessible name."""

from collections.abc import Callable
from functools import partial
from typing import Final, Literal, cast

import reflex as rx
from reflex_components_lucide.icon import LUCIDE_ICON_LIST  # type: ignore[import-untyped]

from management_app.theme import var

IconSize = Literal[11, 14, 18, 22]
TileTone = Literal["ok", "warn", "voice", "danger", "agent", "text", "tool", "neutral"]
IconName = Literal[
    "i-overview", "i-studio", "i-test", "i-conv", "i-quality", "i-release", "i-channels",
    "i-status", "i-phone", "i-search", "i-bell", "i-help", "i-sun", "i-moon",
    "i-mic", "i-mic-off", "i-speaker", "i-chat", "i-send", "i-play", "i-stop",
    "i-plus", "i-minus", "i-lock", "i-warn", "i-check", "i-x", "i-chev-r", "i-chev-d", "i-copy",
    "i-more", "i-flag", "i-bolt", "i-handover", "i-clock", "i-shield", "i-branch", "i-filter",
    "i-sparkle", "i-eye", "i-history", "i-refresh", "i-headset", "i-user", "i-fit", "i-list",
    "i-globe", "i-layers", "i-dataset", "i-bot", "i-judge", "i-sim",
]  # fmt: skip

_Shape = Callable[[], rx.Component]
_SOLID: Final = {"fill": "currentColor", "stroke": "none"}


def _path(d: str, *, solid: bool = False) -> _Shape:
    return partial(rx.el.svg.path, d=d, custom_attrs=_SOLID if solid else {})


def _circle(cx: float, cy: float, r: float, *, solid: bool = False) -> _Shape:
    return partial(
        rx.el.svg.circle, cx=str(cx), cy=str(cy), r=str(r), custom_attrs=_SOLID if solid else {}
    )


def _rect(x: float, y: float, width: int, height: int, radius: float) -> _Shape:
    return partial(
        rx.el.svg.rect, x=str(x), y=str(y), width=str(width), height=str(height), rx=str(radius)
    )


# Allegro-Console-Design-v2.html, lines 667–722 (PR #188, comment 7712461953).
# Each use builds fresh elements, including the intrinsic fills on play and more.
ICONS: Final[dict[IconName, tuple[_Shape, ...]]] = {
    "i-overview": (
        _rect(3, 3, 7, 9, 1.6),
        _rect(14, 3, 7, 5, 1.6),
        _rect(14, 12, 7, 9, 1.6),
        _rect(3, 16, 7, 5, 1.6),
    ),
    "i-studio": (
        _rect(9, 3, 6, 5, 1.3),
        _rect(3, 16, 6, 5, 1.3),
        _rect(15, 16, 6, 5, 1.3),
        _path("M12 8v4M6 16v-2a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v2"),
    ),
    "i-test": (_path("M4 5h16v11H10l-4.5 3.5V16H4z"), _path("M9 9.5v3M12 8v6M15 9.5v3")),
    "i-conv": (
        _path("M8.5 6H21M8.5 12H21M8.5 18H21"),
        _circle(4.2, 6, 1.1),
        _circle(4.2, 12, 1.1),
        _circle(4.2, 18, 1.1),
    ),
    "i-quality": (
        _path("M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"),
        _path("M8.6 12l2.4 2.4 4.4-4.6"),
    ),
    "i-release": (
        _path("M9.2 15.2l-3-3C8 6.4 12.6 3.4 19.6 3.4c0 7-3 11.6-8.8 13.4z"),
        _circle(15, 9, 1.7),
        _path("M6.4 15.5c-1.3 1-1.9 3.2-1.9 5 1.8 0 4-.6 5-1.9"),
    ),
    "i-channels": (
        _path("M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"),
        _circle(15, 6, 2),
        _circle(9, 12, 2),
        _circle(17, 18, 2),
    ),
    "i-status": (_path("M3 12h4l2.2-5.5 4.4 11 2.2-5.5H21"),),
    "i-phone": (_rect(6.5, 2.5, 11, 19, 2.6), _path("M10.5 18.5h3")),
    "i-search": (_circle(11, 11, 6.5), _path("M20 20l-4.3-4.3")),
    "i-bell": (
        _path("M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z"),
        _path("M10 20.5a2 2 0 0 0 4 0"),
    ),
    "i-help": (
        _circle(12, 12, 9),
        _path("M9.6 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .9-1 1.6v.4"),
        _path("M12 17h.01"),
    ),
    "i-sun": (
        _circle(12, 12, 4),
        _path(
            "M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2"
            "M4.6 19.4L6 18M18 6l1.4-1.4"
        ),
    ),
    "i-moon": (_path("M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"),),
    "i-mic": (_rect(9, 3, 6, 11, 3), _path("M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21")),
    "i-mic-off": (
        _path(
            "M15 10.5V6a3 3 0 0 0-5.6-1.5M9 9v2a3 3 0 0 0 4.6 2.5M5.5 11a6.5 6.5 0 0 0 "
            "10.6 5M18.5 11c0 .9-.2 1.8-.5 2.6M12 17.5V21M4 4l16 16"
        ),
    ),
    "i-speaker": (
        _path("M4 9.5h3.5L12.5 5v14l-5-4.5H4z"),
        _path("M16 9a4 4 0 0 1 0 6M18.5 6.5a7.5 7.5 0 0 1 0 11"),
    ),
    "i-chat": (_path("M4 5h16v11H10l-4.5 3.5V16H4z"), _path("M8 9.5h8M8 12.5h5")),
    "i-send": (_path("M4.5 12L20 4.5 15.5 20l-3.2-6.3z"), _path("M12.3 13.7L20 4.5")),
    "i-play": (_path("M8 5.5v13l10.5-6.5z", solid=True),),
    "i-stop": (_rect(6.5, 6.5, 11, 11, 2),),
    "i-plus": (_path("M12 5v14M5 12h14"),),
    "i-minus": (_path("M5 12h14"),),
    "i-lock": (_rect(5, 11, 14, 9, 2), _path("M8 11V8a4 4 0 0 1 8 0v3")),
    "i-warn": (_path("M12 3.8l9 15.7H3z"), _path("M12 10v4.2M12 17h.01")),
    "i-check": (_path("M5 12.5l4.5 4.5L19 7.5"),),
    "i-x": (_path("M6.5 6.5l11 11M17.5 6.5l-11 11"),),
    "i-chev-r": (_path("M9.5 6l6 6-6 6"),),
    "i-chev-d": (_path("M6 9.5l6 6 6-6"),),
    "i-copy": (
        _rect(8.5, 8.5, 11, 11, 2),
        _path("M15.5 8.5V6a1.5 1.5 0 0 0-1.5-1.5H6A1.5 1.5 0 0 0 4.5 6v8A1.5 1.5 0 0 0 6 15.5h2.5"),
    ),
    "i-more": (
        _circle(5.5, 12, 1.4, solid=True),
        _circle(12, 12, 1.4, solid=True),
        _circle(18.5, 12, 1.4, solid=True),
    ),
    "i-flag": (_path("M6 21V4M6 4.5h11l-2 4 2 4H6"),),
    "i-bolt": (_path("M13 3L5.5 13.5h6L10.5 21 18 10.5h-6z"),),
    "i-handover": (_path("M4 8h13.5M14 4.5L17.5 8 14 11.5M20 16H6.5M10 12.5L6.5 16l3.5 3.5"),),
    "i-clock": (_circle(12, 12, 8.5), _path("M12 7.5V12l3 2")),
    "i-shield": (_path("M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"),),
    "i-branch": (
        _circle(6, 6, 2.2),
        _circle(6, 18, 2.2),
        _circle(18, 8, 2.2),
        _path("M6 8.2v7.6M18 10.2c0 4-6 3-11 6.3"),
    ),
    "i-filter": (_path("M4 5h16l-6 7.5V19l-4 1.5v-8z"),),
    "i-sparkle": (
        _path("M12 3.5l1.8 5.2 5.2 1.8-5.2 1.8L12 17.5l-1.8-5.2L5 10.5l5.2-1.8z"),
        _path("M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"),
    ),
    "i-eye": (
        _path("M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"),
        _circle(12, 12, 2.8),
    ),
    "i-history": (_path("M3.8 12a8.2 8.2 0 1 0 2.5-5.9"), _path("M3.5 4v4.2h4.2M12 7.5V12l3 2")),
    "i-refresh": (_path("M19.5 12a7.5 7.5 0 1 1-2.2-5.3"), _path("M19.5 4.5v4.2h-4.2")),
    "i-headset": (
        _path("M4.5 14v-2a7.5 7.5 0 0 1 15 0v2"),
        _rect(3.5, 13, 4, 6, 1.5),
        _rect(16.5, 13, 4, 6, 1.5),
        _path("M18.5 19c0 1.4-1.8 2.3-4.5 2.3"),
    ),
    "i-user": (_circle(12, 8.5, 3.5), _path("M5 20a7 7 0 0 1 14 0")),
    "i-fit": (_path("M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"),),
    "i-list": (_path("M4 6h3M4 12h3M4 18h3M10 6h10M10 12h10M10 18h10"),),
    "i-globe": (
        _circle(12, 12, 8.5),
        _path(
            "M3.5 12h17M12 3.5c2.4 2.4 3.5 5.4 3.5 8.5s-1.1 6.1-3.5 8.5"
            "c-2.4-2.4-3.5-5.4-3.5-8.5s1.1-6.1 3.5-8.5z"
        ),
    ),
    "i-layers": (_path("M12 3.5l9 5-9 5-9-5z"), _path("M3 13l9 5 9-5")),
    "i-dataset": (
        partial(rx.el.svg.ellipse, cx="12", cy="6", rx="7", ry="2.8"),
        _path("M5 6v12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8"),
    ),
    "i-bot": (_rect(4.5, 7.5, 15, 11, 3), _path("M12 4v3.5M9 12.5h.01M15 12.5h.01M9.5 15.5h5")),
    "i-judge": (_path("M12 3.5V20M8 20h8M4.5 7h15"), _path("M4.5 7L2 13.2h5zM19.5 7L17 13.2h5z")),
    "i-sim": (
        _path(
            "M6.4 4.2l2.5-.6 1.4 3.4-1.8 1.3a10 10 0 0 0 4.9 4.9l1.3-1.8 3.4 1.4-.6 2.5"
            "a2 2 0 0 1-2 1.5A14 14 0 0 1 4.9 6.2a2 2 0 0 1 1.5-2z"
        ),
        _path("M18.3 2.8l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"),
    ),
}


def _stroke(size: IconSize) -> float:
    if size not in (11, 14, 18, 22):
        raise ValueError("Unsupported icon size")
    return 2.2 if size == 11 else 1.75


def icon(name: IconName, *, size: IconSize = 18, filled: bool = False) -> rx.Component:
    """Draw a design symbol. Unknown names never reach the DOM or Lucide."""
    shapes = ICONS.get(name)
    if not shapes:
        return cast(rx.Component, rx.fragment())
    return cast(
        rx.Component,
        rx.el.svg(
            *(shape() for shape in shapes),
            view_box="0 0 24 24",
            width=size,
            height=size,
            aria_hidden="true",
            focusable="false",
            custom_attrs={
                "stroke": "currentColor",
                "strokeWidth": _stroke(size),
                "strokeLinecap": "round",
                "strokeLinejoin": "round",
                "fill": "currentColor" if filled else "none",
            },
        ),
    )


def fallback_icon(name: str, *, size: IconSize = 18) -> rx.Component:
    """Use Lucide explicitly, only for names without a design symbol."""
    tag = name.replace("-", "_")
    if name in ICONS or tag not in LUCIDE_ICON_LIST or f"i-{tag.replace('_', '-')}" in ICONS:
        raise ValueError("Expected a Lucide name outside the design set")
    return cast(
        rx.Component,
        rx.icon(tag, size=size, aria_hidden="true", custom_attrs={"strokeWidth": _stroke(size)}),
    )


def icon_tile(
    name: IconName, *, tone: TileTone = "neutral", size: Literal[28, 30, 42] = 30
) -> rx.Component:
    """Place a decorative symbol on a fixed-size tonal tile."""
    if name not in ICONS:
        return cast(rx.Component, rx.fragment())
    radius = {28: 8, 30: 9, 42: 12}[size]
    return cast(
        rx.Component,
        rx.el.span(
            icon(name, size=22 if size == 42 else 14),
            display="inline-grid",
            place_items="center",
            flex_shrink="0",
            width=f"{size}px",
            height=f"{size}px",
            border_radius=var(f"r-{radius}"),
            background=var("surface-3" if tone == "neutral" else f"{tone}-soft"),
            color=var("fg-2" if tone == "neutral" else f"{tone}-ink"),
            style={"@media (forced-colors: active)": {"outline": "1px solid CanvasText"}},
        ),
    )
