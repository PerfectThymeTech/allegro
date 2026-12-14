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
.allegro-button {{
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: {var("sp-6")};
  max-width: 100%;
  height: 34px;
  padding: 0 13px;
  border: 1px solid {var("line")};
  border-radius: {var("r-9")};
  background: {var("surface-2")};
  font: {var("fw-600")} {var("fs-13")}/1 {var("font")};
  text-decoration: none;
  cursor: pointer;
}}
.allegro-button svg {{ flex: none; color: currentColor; }}
.allegro-label {{
  white-space: nowrap;
  overflow-x: auto;
  scrollbar-width: none;
}}
.allegro-button-default:hover {{ border-color: {var("line-strong")}; }}
.allegro-button-primary, .allegro-button-ghost {{
  border: none;
  padding-inline: 14px;
}}
.allegro-button-primary {{
  color: {var("on-btn")};
  background: {var("btn")};
  box-shadow: {var("btn-shadow")};
}}
.allegro-button[aria-disabled="true"] {{ padding-inline: 13px; }}
.allegro-button-ghost {{
  background: none;
  color: {var("fg-2")};
}}
.allegro-button-ghost:hover {{ background: {var("hover")}; }}
.allegro-button-danger {{
  color: {var("danger-ink")};
  background: {var("danger-soft")};
  border-color: {var("danger-line")};
}}
.allegro-size-sm {{
  height: 28px;
  font-size: {var("fs-12-5")};
  border-radius: {var("r-7")};
}}
.allegro-size-wide {{ width: 100%; height: 40px; font-size: {var("fs-14")}; }}
.allegro-button.allegro-icon-button {{ width: 34px; padding: 0; }}
.allegro-icon-button.allegro-size-sm {{ width: 28px; }}
.allegro-text-button[aria-busy="true"] .allegro-label {{ visibility: hidden; }}
.allegro-text-button .allegro-spin {{ position: absolute; }}
.allegro-spin {{ animation: allegro-spin 1s linear infinite; }}
@keyframes allegro-spin {{ to {{ transform: rotate(1turn); }} }}
.allegro-sr-only {{
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}}
.allegro-tooltip {{
  background: {var("fg")};
  color: {var("bg")};
  font: {var("fw-600")} {var("fs-12")}/1.5 {var("font")};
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
  .allegro-button {{ border: 1px solid ButtonText; }}
}}
"""


def control_styles() -> rx.Component:
    """Mount once per page that uses shared controls."""
    return cast(rx.Component, rx.el.style(CONTROL_CSS, data_testid="control-styles"))
