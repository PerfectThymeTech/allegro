"""Page-level styles for shared Console controls, including controls in portals."""

from typing import cast

import reflex as rx

from management_app.theme import var

CONTROL_CSS = f"""
.allegro-control {{
  box-sizing: border-box;
  min-width: {var("sp-24")};
  min-height: {var("sp-24")};
  font: inherit;
  color: {var("fg")};
  border: 1px solid {var("control-line")};
}}
.allegro-control:focus-visible {{
  outline: 2px solid {var("focus")};
  outline-offset: {var("sp-2")};
}}
.allegro-control:disabled,
.allegro-control[aria-disabled="true"] {{
  background: {var("surface-3")};
  color: {var("fg-subtle")};
  border: 1px solid {var("line")};
  box-shadow: none;
  opacity: 1;
  cursor: not-allowed;
}}
@media (forced-colors: active) {{
  .allegro-control:focus-visible {{ outline-color: Highlight; }}
}}
"""


def control_styles() -> rx.Component:
    """Mount once per page that uses shared controls."""
    return cast(rx.Component, rx.el.style(CONTROL_CSS, data_testid="control-styles"))
