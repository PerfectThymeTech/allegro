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
