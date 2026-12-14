"""Shared display primitives and the fixture-only component gallery."""

import hashlib
import json
from math import inf, nan
from typing import get_args

import pytest

DESIGN_NAMES = """
i-overview i-studio i-test i-conv i-quality i-release i-channels i-status
i-phone i-search i-bell i-help i-sun i-moon
i-mic i-mic-off i-speaker i-chat i-send i-play i-stop
i-plus i-minus i-lock i-warn i-check i-x i-chev-r i-chev-d i-copy i-more i-flag i-bolt
i-handover i-clock i-shield i-branch i-filter i-sparkle i-eye i-history i-refresh
i-headset i-user i-fit i-list i-globe i-layers i-dataset i-bot i-judge i-sim
""".split()

# PR #188, comment 7712461953: symbol ID -> ordered (element tag, XML attributes).
DRAWINGS_SHA256 = "4a81d4e18934a3d75fdb53e6c4ab8badfc045192c64a15bdc5fe93a7d4f5cf7f"


def test_gallery_is_fixture_only(editor_test_app):
    from management_app.management_app import export_app

    assert export_app().router("/gallery") is None
    assert editor_test_app.app.router("/gallery") == "gallery"
    assert not editor_test_app.app.get_load_events("/gallery")


def test_registry_matches_every_original_drawing():
    from management_app.components.icons import ICONS, IconName, icon

    assert set(get_args(IconName)) == set(ICONS) == set(DESIGN_NAMES)
    drawings = {}
    for name in DESIGN_NAMES:
        shapes = []
        for child in icon(name).render()["children"]:
            attrs = dict(prop.split(":", 1) for prop in child["props"])
            shapes.append((json.loads(child["name"]), {k: json.loads(v) for k, v in attrs.items()}))
        drawings[name] = shapes
    assert hashlib.sha256(json.dumps(drawings, sort_keys=True).encode()).hexdigest() == (
        DRAWINGS_SHA256
    )


@pytest.mark.parametrize("size,stroke", [(11, 2.2), (14, 1.75), (18, 1.75), (22, 1.75)])
def test_design_and_fallback_icon_sizes_and_paint(size, stroke):
    from management_app.components.icons import fallback_icon, icon

    for name in DESIGN_NAMES:
        svg = icon(name, size=size).render()
        assert svg["name"] == '"svg"'
        assert {
            'viewBox:"0 0 24 24"',
            f"height:{size}",
            f"width:{size}",
            'stroke:"currentColor"',
            f"strokeWidth:{stroke}",
            'strokeLinecap:"round"',
            'strokeLinejoin:"round"',
            'fill:"none"',
            '"aria-hidden":"true"',
        } <= set(svg["props"])
    fallback = fallback_icon("coffee", size=size).render()
    assert fallback["name"] == "LucideCoffee"
    assert {f"size:{size}", f"strokeWidth:{stroke}", '"aria-hidden":"true"'} <= set(
        fallback["props"]
    )


def test_icon_defaults_and_explicit_fallback_only():
    from management_app.components.icons import fallback_icon, icon

    assert {"width:18", 'fill:"currentColor"'} <= set(icon("i-stop", filled=True).render()["props"])
    for name in ("coffee", "i-missing", "<svg onload=alert(1)>", "https://example.invalid/"):
        assert icon(name).render() == {"name": "Fragment", "props": [], "children": []}
    for name in (*DESIGN_NAMES, "phone", "i-missing", "not-an-icon", "<svg>"):
        with pytest.raises(ValueError):
            fallback_icon(name)
    with pytest.raises(ValueError):
        icon("i-user", size=13)


@pytest.mark.parametrize("size,radius,inner", [(28, 8, 14), (30, 9, 14), (42, 12, 22)])
def test_icon_tile_uses_tone_and_size_tokens(size, radius, inner):
    from management_app.components.icons import icon_tile

    for tone in ("ok", "warn", "voice", "danger", "agent", "text", "tool", "neutral"):
        tile = icon_tile("i-clock", tone=tone, size=size)
        ink, fill = ("fg-2", "surface-3") if tone == "neutral" else (f"{tone}-ink", f"{tone}-soft")
        style = str(tile.render()["props"])
        for value in (f"{size}px", f"var(--r-{radius})", f"var(--{ink})", f"var(--{fill})"):
            assert value in style
        assert f"width:{inner}" in tile.children[0].render()["props"]


def test_meter_clamps_segments_in_order_and_preserves_the_actual_value():
    from management_app.components.display import MeterSegment, meter

    segments = [MeterSegment(p) for p in (-5, nan, 40, inf, 90, 10)]
    result = meter("140%", segments)
    assert "140%" in str(result.render())
    drawing = result.children[1]
    assert drawing.custom_attrs["aria-hidden"] == "true"
    track = drawing.children[0]
    assert [str(child.style["width"]) for child in track.children] == ['"40%"', '"60%"']
    assert "var(--agent)" in str(track.render())
    assert "var(--surface-3)" in str(track.render())


def test_meter_handles_absence_zero_nonfinite_targets_and_low_contrast_opacity():
    from management_app.components.display import MeterSegment, meter

    segments = [MeterSegment(50, "warn", 0.5), MeterSegment(20, "text", 0.8)]
    missing = meter(None, segments, target=10)
    assert "No value" in str(missing.render())
    assert len(missing.children[1].children) == 1
    assert not missing.children[1].children[0].children
    assert "0%" in str(meter("0%", []).render())
    for target in (None, nan, inf, -inf):
        drawing = meter("70%", segments, target=target).children[1]
        assert len(drawing.children) == 1
        warn, text = drawing.children[0].children
        assert float(str(warn.style["opacity"])) == 1
        assert float(str(text.style["opacity"])) == 0.8


def test_reactive_meter_keeps_nonfinite_literals_out_of_styles():
    import reflex as rx

    from management_app.components.display import MeterSegment, meter

    result = meter(
        rx.Var.create("45%"),
        [MeterSegment(rx.Var.create(25)), MeterSegment(inf), MeterSegment(20, "muted", nan)],
        target=rx.Var.create(80),
    )
    rendered = str(result.render())
    assert "Infinity" not in rendered and "NaN" not in rendered
    assert "45%" in rendered and "No value" in rendered
    assert "var(--fg-muted)" in rendered
    assert len(result.children[1].children[0].children) == 2


@pytest.mark.parametrize("target,percent", [(-5, 0), (0, 0), (37.5, 37.5), (100, 100), (130, 100)])
def test_meter_target_stays_inside_the_track(target, percent):
    from management_app.components.display import MeterSegment, meter

    for height in (6, 7, 8):
        drawing = meter("50%", [MeterSegment(50)], height=height, target=target).children[1]
        assert str(drawing.style["height"]) == f'"{height}px"'
        marker = drawing.children[1]
        assert str(marker.style["left"]) == f'"clamp(0px, {percent}% - 1px, 100% - 2px)"'
        assert str(marker.style["width"]) == '"2px"'
        assert str(marker.style["top"]) == str(marker.style["bottom"]) == '"-3px"'
