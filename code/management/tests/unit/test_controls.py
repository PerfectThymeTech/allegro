"""Fixture boundary and shared styles for Console controls."""

import json

import pytest
import reflex as rx

from management_app import theme
from tests.unit.test_theme_css import block, declarations


def test_gallery_is_registered_only_on_the_fixture(editor_test_app):
    from management_app.components.frame import sidebar_entries
    from management_app.management_app import export_app
    from management_app.security import PAGE_ROUTES

    product = export_app()
    assert "gallery" not in product._page_routes
    assert all(".allegro-control" not in str(item) for item in product.head_components)
    assert "/gallery" not in PAGE_ROUTES.values()
    assert all(route != "/gallery" for _, route, _, _ in sidebar_entries("dashboard"))
    assert "gallery" in editor_test_app.app._page_routes


def test_control_styles_are_opt_in_and_use_theme_tokens():
    from management_app.components import shared_control_styles
    from management_app.components.control_styles import CONTROL_CSS

    style = shared_control_styles()
    assert style.tag == "style"
    assert json.dumps(CONTROL_CSS) in str(style)
    assert ".allegro-control" not in theme.theme_css()
    base = declarations(block(CONTROL_CSS, ".allegro-control"))
    assert base["box-sizing"] == "border-box"
    assert base["min-width"] == base["min-height"] == theme.var("sp-24")
    focus = declarations(block(CONTROL_CSS, ".allegro-control:focus-visible"))
    assert focus["outline"] == "2px solid var(--focus)"
    selector = '.allegro-control:disabled,\n.allegro-control[aria-disabled="true"]'
    disabled = declarations(block(CONTROL_CSS, selector))
    assert disabled["color"] == theme.var("fg-subtle")
    assert disabled["background"] == theme.var("surface-3")
    assert disabled["border"] == "1px solid var(--line)"
    assert disabled["box-shadow"] == "none"
    assert disabled["cursor"] == "not-allowed"


def test_actions_are_non_submit_buttons_or_internal_links():
    from management_app.components import button

    action = button("Save", on_click=rx.noop())
    assert action.tag == "button"
    assert 'type:"button"' in action.render()["props"]
    assert "on_click" in action.event_triggers
    link = button("Dashboard", href="/")
    assert link.tag == "a"
    assert 'href:"/"' in link.render()["props"]
    assert not link.event_triggers
    disabled = button("Dashboard", href="/", disabled=True)
    assert disabled.tag == "a"
    assert not any(prop.startswith("href:") for prop in disabled.render()["props"])


@pytest.mark.parametrize(
    "href", ["", "https://example.org", "//example.org", "/\\host", "/\n/host"]
)
def test_actions_reject_nonlocal_destinations(href):
    from management_app.components import button

    with pytest.raises(ValueError):
        button("Leave", href=href)


def test_actions_require_exactly_one_destination():
    from management_app.components import button

    with pytest.raises(ValueError):
        button("Save")
    with pytest.raises(ValueError):
        button("Save", href="/", on_click=rx.noop())


@pytest.mark.parametrize("name", [None, "", " \t"])
def test_action_names_and_icons_are_required(name):
    from management_app.components import button, icon_button

    with pytest.raises(ValueError):
        button(name, on_click=rx.noop())
    with pytest.raises(ValueError):
        icon_button(name, "copy", on_click=rx.noop())
    with pytest.raises(ValueError):
        icon_button("Copy", name, on_click=rx.noop())


def test_action_choices_are_closed():
    from management_app.components import button, icon_button

    with pytest.raises(ValueError):
        button("Save", variant="draft", on_click=rx.noop())
    with pytest.raises(ValueError):
        button("Save", size="huge", on_click=rx.noop())
    with pytest.raises(ValueError):
        icon_button("Copy", "copy", size="wide", on_click=rx.noop())


@pytest.mark.parametrize("text", [None, "", " \n"])
def test_indicators_require_visible_text(text):
    from management_app.components import chip, count_badge, status_dot

    for factory in (chip, count_badge, status_dot):
        with pytest.raises(ValueError):
            factory(text)


def test_indicator_choices_are_closed():
    from management_app.components import chip, count_badge, status_dot

    with pytest.raises(ValueError):
        chip("Voice", variant="live")
    with pytest.raises(ValueError):
        chip("Voice", size="wide")
    with pytest.raises(ValueError):
        chip("Voice", icon="mic", dot=True)
    with pytest.raises(ValueError):
        count_badge("3", variant="voice")
    with pytest.raises(ValueError):
        status_dot("Live", variant="warn")


@pytest.mark.parametrize(
    "value, expected",
    [
        ("", 0),
        (" abc ", 5),
        ("é", 2),
        ("e\u0301", 3),
        ("中", 3),
        ("😀", 4),
        ("👩‍💻", 11),
        ("🇨🇦", 8),
        ("é中😀\n", 10),
        ("中" * 1000, 3000),
    ],
)
def test_initial_byte_counter(value, expected):
    from management_app.components import byte_counter

    assert len(value.encode("utf-8")) == expected
    counter = byte_counter(value, 12288)
    assert f"{expected:,} of 12,288 bytes" in str(counter)
    assert "aria-live" not in str(counter)


@pytest.mark.parametrize("limit, warning", [(10, 9), (1024, 922), (4096, 3687), (12288, 11060)])
def test_initial_counter_states(limit, warning):
    from management_app.components import byte_counter

    for count, state in (
        (warning - 1, "normal"),
        (warning, "warning"),
        (warning + 1, "warning"),
        (limit, "warning"),
        (limit + 1, "overflow"),
    ):
        counter = byte_counter("a" * count, limit)
        assert f'"data-state":"{state}"' in counter.render()["props"]


@pytest.mark.parametrize("limit", [0, -1, 0.5, True])
def test_byte_limits_are_positive_integers(limit):
    from management_app.components import byte_counter, field, textarea

    with pytest.raises(ValueError):
        byte_counter("", limit)
    with pytest.raises(ValueError):
        field("prompt", "Prompt", textarea(), byte_limit=limit)


def test_field_contract_rejects_invalid_ids_names_and_textarea_options():
    from management_app.components import field, text_input, textarea

    for identifier, name in [("", "Name"), ("two ids", "Name"), ("name", "  ")]:
        with pytest.raises(ValueError):
            field(identifier, name, text_input())
    with pytest.raises(ValueError):
        textarea(mode="html")
    with pytest.raises(ValueError):
        textarea(max_height=0)


def test_field_label_descriptions_and_owner_error_are_scoped():
    from management_app.components import field, text_input

    component = field(
        "alias",
        "Alias",
        text_input("short"),
        note="Optional",
        hint="Shown to editors",
        error="Already in use",
    )
    rendered = str(component)
    assert 'htmlFor:"alias"' in rendered
    assert 'id:"alias-label"' in rendered
    assert 'id:"alias-note"' in rendered
    assert 'id:"alias-hint"' in rendered
    assert 'controlId:"alias"' in rendered
    assert 'descriptionIds:"alias-note alias-hint"' in rendered
    assert 'ownerError:"Already in use"' in rendered
    plain = str(field("other", "Other", text_input()))
    assert 'htmlFor:"other"' in plain
    assert "alias-" not in plain
    assert "other-hint" not in plain
    assert "other-note" not in plain
