"""Fixture boundary and shared styles for Console controls."""

import json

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
