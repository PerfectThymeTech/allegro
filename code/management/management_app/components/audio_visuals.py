"""Presentation-only clip and activity indicators, without audio or playback state."""

from typing import Literal, cast

import reflex as rx

from management_app.theme import var

_WAVE_CSS = """
@media (prefers-reduced-motion: no-preference) {
  @keyframes allegro-wave { 50% { transform: scaleY(.35); } }
  .allegro-live-wave > span { animation: allegro-wave 1.1s var(--delay) 3; }
}
"""
_DOT_CSS = """
@media (prefers-reduced-motion: no-preference) {
  @keyframes allegro-typing { 50% { opacity: .75; } }
  .allegro-typing > span { animation: allegro-typing 1.2s var(--delay) 3; }
}
"""
_LEVEL_CSS = """
.allegro-level:not([data-bars]) { visibility: hidden; }
.allegro-level > span { transform: scaleY(.2); }
@media (prefers-reduced-motion: no-preference) {
  @keyframes allegro-checking { 50% { transform: scaleY(.35); } }
  @keyframes allegro-speaking { 50% { transform: scaleY(.35); } }
  .allegro-level[data-bars=level] > span {
    transform: scaleY(var(--level, .2)); transition: transform .1s linear;
  }
  .allegro-level[data-bars=checking] > span {
    transform: none; animation: allegro-checking 1.1s var(--delay) 3;
  }
  .allegro-level[data-bars=speaking] > span {
    transform: none; animation: allegro-speaking 1.1s var(--delay) 3;
  }
}
"""


def _row(label: str, decoration: rx.Component | None, *, duration: bool = False) -> rx.Component:
    if not isinstance(label, str) or not label.strip():
        raise ValueError("Expected nonblank audio text")
    return cast(
        rx.Component,
        rx.el.span(
            *(() if decoration is None else (decoration,)),
            rx.el.span(
                label,
                font_family=var("mono") if duration else "inherit",
                color=var("fg-muted") if duration else var("fg"),
                flex_shrink="0" if duration else "1",
                max_width="100%",
                overflow_wrap="anywhere",
            ),
            display="flex",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def clip_waveform(
    peaks: list[float] | tuple[float, ...],
    duration: str,
    *,
    tone: Literal["voice", "text"] = "voice",
    compact: bool = False,
) -> rx.Component:
    """Draw ordered, normalized peaks beside the owner's duration; retain no audio data."""
    if (
        not isinstance(peaks, (list, tuple))
        or len(peaks) > 120
        or any(type(peak) not in (int, float) or not 0 <= peak <= 1 for peak in peaks)
    ):
        raise ValueError("Invalid clip peaks")
    if tone not in ("voice", "text") or not isinstance(compact, bool):
        raise ValueError("Invalid clip presentation")
    if not peaks:
        return _row(duration, None, duration=True)

    count = len(peaks)
    width = count * 2.5 + (count - 1) * 2
    bars = rx.el.span(
        *(
            rx.el.span(
                height=f"{peak * 100:g}%",
                min_height=var("sp-2"),
                border_radius=var("r-pill"),
                background=var(f"{tone}-ink"),
            )
            for peak in peaks
        ),
        aria_hidden="true",
        display="grid",
        grid_template_columns=f"repeat({count}, minmax(0, 1fr))",
        align_items="center",
        # Preserve the bar-to-gap ratio when the row is narrower than the clip.
        gap=f"min(2px, {200 / width:g}%)",
        width=f"{width:g}px",
        min_width="0",
        height="16px" if compact else "22px",
    )
    return _row(duration, bars, duration=True)


def live_wave(status: str) -> rx.Component:
    """Pair the owner's voice status with a briefly pulsing decorative wave."""
    wave = rx.el.span(
        rx.el.style(_WAVE_CSS),
        *(
            rx.el.span(
                width="3px",
                height=f"{height}px",
                background=var("voice-ink"),
                border_radius=var("r-pill"),
                style={"--delay": f"{index * 80}ms"},
            )
            for index, height in enumerate((6, 12, 18, 10, 16, 20, 12, 8, 16, 14, 10, 6))
        ),
        class_name="allegro-live-wave",
        aria_hidden="true",
        display="flex",
        align_items="center",
        flex_shrink="0",
        height=var("sp-20"),
        gap=var("sp-2"),
    )
    return _row(status, wave)


def level_bars(name: str) -> rx.Component:
    """Show three decorative bars; the page's script sets `data-bars` and `--level` on them."""
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.style(_LEVEL_CSS),
            rx.el.span(
                *(
                    rx.el.span(
                        width="3px",
                        height=f"{height}px",
                        background=var("voice-ink"),
                        border_radius=var("r-pill"),
                        style={"--delay": f"{index * 80}ms"},
                    )
                    for index, height in enumerate((8, 14, 10))
                ),
                id=name,
                class_name="allegro-level",
                aria_hidden="true",
                display="flex",
                align_items="center",
                flex_shrink="0",
                height="14px",
                gap=var("sp-2"),
            ),
        ),
    )


def dots() -> rx.Component:
    """Show three decorative dots that settle at full opacity after three rounds."""
    return cast(
        rx.Component,
        rx.el.span(
            rx.el.style(_DOT_CSS),
            *(
                rx.el.span(
                    width=var("sp-6"),
                    height=var("sp-6"),
                    background=var("text-ink"),
                    border_radius=var("r-pill"),
                    style={"--delay": f"{index * 200}ms"},
                )
                for index in range(3)
            ),
            class_name="allegro-typing",
            aria_hidden="true",
            display="flex",
            flex_shrink="0",
            gap=f"{var('v-4')} {var('sp-4')}",
        ),
    )


def typing_dots(status: str) -> rx.Component:
    """Show the three dots beside the typing status."""
    return _row(status, dots())
