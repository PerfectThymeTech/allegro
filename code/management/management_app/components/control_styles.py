"""Page-level styles for shared Console controls, including controls in portals."""

from typing import cast

import reflex as rx

from management_app.theme import var

_FAMILY_CSS = "\n".join(
    f""".allegro-family-{family} {{
  background: {var(f"{family}-soft")};
  color: {var(f"{family}-ink")};
  border-color: {var(f"{family}-line")};
}}"""
    for family in ("voice", "text", "agent", "warn", "danger", "ok")
)

_RANGE_CSS = "\n".join(
    f"""
.allegro-slider::{engine}-track {{
  height: 6px;
  border-radius: {var("r-pill")};
  outline: 1px solid {var("control-line")};
  background: linear-gradient(to right, currentColor var(--allegro-fill),
    {var("surface-3")} var(--allegro-fill));
}}
.allegro-slider:disabled::{engine}-track {{
  background: {var("surface-3")};
  outline-color: {var("line")};
}}
.allegro-slider::{thumb} {{
  appearance: none;
  box-sizing: border-box;
  width: 18px;
  height: 18px;
  {offset}
  background: {var("surface")};
  border: 3px solid currentColor;
  border-radius: {var("r-pill")};
}}"""
    for engine, thumb, offset in (
        ("-webkit-slider-runnable", "-webkit-slider-thumb", "margin-top: -6px;"),
        ("-moz-range", "-moz-range-thumb", ""),
    )
)

SR_ONLY_CSS = """.allegro-sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}"""

CONTROL_CSS = f"""
.allegro-control {{
  box-sizing: border-box;
  min-width: {var("sp-24")};
  min-height: {var("sp-24")};
  font: inherit;
  color: {var("fg")};
  border: 1px solid {var("control-line")};
}}
[data-preview="focus"] .allegro-control,
.allegro-control:focus-visible {{
  outline: 2px solid {var("focus")};
  outline-offset: {var("sp-2")};
}}
[data-preview="focus"] .allegro-button {{ border-radius: {var("r-6")}; }}
.allegro-label-frame {{
  display: inline-grid;
  grid-template-columns: minmax(0, 1fr);
  min-width: 0;
  max-width: 100%;
  gap: {var("v-6")} {var("sp-6")};
}}
.allegro-label-frame:has(> .allegro-size-wide) {{ width: 100%; }}
.allegro-full-label {{
  contain: inline-size;
  overflow-wrap: anywhere;
  white-space: normal;
  color: {var("fg")};
  font: {var("fs-12")}/1.5 {var("font")};
}}
.allegro-button {{
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: safe center;
  gap: {var("v-6")} {var("sp-6")};
  max-width: 100%;
  height: 34px;
  padding: 0 13px;
  border: 1px solid {var("line")};
  border-radius: {var("r-9")};
  background: {var("surface-2")};
  font: {var("fw-600")} {var("fs-13")}/1 {var("font")};
  text-decoration: none;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
}}
.allegro-button svg {{ flex: none; color: currentColor; }}
.allegro-label {{ flex: none; }}
[data-preview="hover"] .allegro-button-default,
.allegro-button-default:hover {{ border-color: {var("line-strong")}; }}
/* The translucent alert alone gives the light focus ring less than 3:1 contrast. */
[role="alert"] .allegro-button:focus-visible {{
  box-shadow: 0 0 0 {var("sp-4")} {var("surface")};
}}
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
.allegro-spin {{ display: inline-flex; animation: allegro-spin 1s linear infinite; }}
@keyframes allegro-spin {{ to {{ transform: rotate(1turn); }} }}
{SR_ONLY_CSS}
.allegro-tooltip {{
  background: {var("fg")};
  color: {var("bg")};
  font: {var("fw-600")} {var("fs-12")}/1.5 {var("font")};
}}
.allegro-chip, .allegro-badge, .allegro-status {{
  display: inline-flex;
  align-items: center;
  gap: {var("v-6")} {var("sp-6")};
  max-width: 100%;
}}
.allegro-chip, .allegro-badge {{
  box-sizing: border-box;
  background: {var("chip-bg")};
  border-radius: {var("r-pill")};
  white-space: nowrap;
}}
.allegro-chip {{
  overflow: hidden;
  height: 22px;
  padding: 0 {var("sp-8")};
  font: {var("fw-600")} {var("fs-11-5")}/1 {var("font")};
  color: {var("fg-2")};
  border: 1px solid {var("line")};
}}
.allegro-chip svg {{ flex: none; width: 12px; height: 12px; color: currentColor; }}
.allegro-chip-sm {{ height: 18px; font-size: {var("fs-10-5")}; }}
.allegro-badge {{
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
  height: 19px;
  padding: 0 {var("sp-6")};
  font: {var("fw-700")} {var("fs-11")}/1 {var("font")};
  color: {var("fg-muted")};
}}
{_FAMILY_CSS}
.allegro-family-tool {{
  background: {var("tool-soft")};
  color: {var("tool-ink")};
  border: none;
}}
.allegro-family-draft {{
  background: none;
  color: {var("text-ink")};
  border: 1px dashed {var("text-line")};
}}
.allegro-dot {{
  position: relative;
  flex: none;
  width: {var("sp-8")};
  height: {var("sp-8")};
  border-radius: {var("r-pill")};
  background: currentColor;
}}
.allegro-badge .allegro-dot {{ width: {var("sp-6")}; height: {var("sp-6")}; }}
.allegro-status-live .allegro-dot {{ background: {var("ok")}; }}
.allegro-status-live .allegro-dot::after {{
  content: "";
  position: absolute;
  inset: 0;
  border-radius: inherit;
  animation: allegro-ping 2s infinite;
}}
@keyframes allegro-ping {{
  from {{ box-shadow: 0 0 0 0 {var("ping")}; }}
  to {{ box-shadow: 0 0 0 7px {var("ping")}; opacity: 0; }}
}}
.allegro-segments, .allegro-tabs .allegro-tab-list {{
  display: flex;
  flex-wrap: wrap;
  max-width: 100%;
  gap: {var("sp-2")};
}}
.allegro-segments {{
  padding: {var("v-3")} 3px;
  border-radius: {var("r-9")};
  background: {var("surface-2")};
}}
.allegro-segment, .allegro-tabs .allegro-tab {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: {var("v-6")} {var("sp-6")};
  max-width: 100%;
  min-height: 26px;
  padding: 0 {var("sp-10")};
  border: none;
  border-radius: {var("r-6")};
  color: {var("fg-muted")};
  background: none;
  font: {var("fw-600")} {var("fs-12-5")}/1.4 {var("font")};
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: pointer;
}}
.allegro-segment svg {{ flex: none; width: 13px; height: 13px; }}
.allegro-segment[aria-pressed="true"] {{
  background: {var("surface")};
  color: {var("fg")};
  box-shadow: inset 0 0 0 1px {var("control-line")}, {var("seg-shadow")};
}}
.allegro-tabs {{ width: 100%; min-width: 0; }}
.allegro-tabs > [role="tabpanel"][data-state="inactive"] {{ display: none; }}
.allegro-tabs .allegro-tab-list {{
  overflow: visible;
  border-bottom: 1px solid {var("line")};
  box-shadow: none;
}}
.allegro-tabs .allegro-tab {{
  position: relative;
  height: auto;
  min-height: 38px;
  font-size: {var("fs-13")};
}}
.allegro-tab .rt-TabsTriggerInner {{
  position: static;
  padding: {var("v-4")} 0;
  white-space: normal;
  color: inherit;
  font-weight: inherit;
  outline: none;
}}
.allegro-tab .rt-TabsTriggerInnerHidden, .allegro-tabs .allegro-tab::before {{
  display: none;
}}
.allegro-tabs .allegro-tab[aria-selected="true"] {{ color: {var("fg")}; }}
.allegro-tabs .allegro-tab[aria-selected="true"]::after {{
  content: "";
  position: absolute;
  inset: auto {var("sp-8")} 0;
  height: 2px;
  background: {var("tempo")};
  box-shadow: 0 -1px {var("fg")};
}}
.allegro-switch-label {{
  display: inline-flex;
  align-items: center;
  gap: {var("v-8")} {var("sp-8")};
  overflow-wrap: anywhere;
}}
.allegro-switch-label > span {{
  flex: none;
}}
.allegro-switch-label .allegro-switch {{
  flex: none;
  width: 34px;
  height: 24px;
  background: none;
  border: none;
  cursor: pointer;
}}
.allegro-switch-label .allegro-switch::before {{
  width: 34px;
  height: 20px;
  box-sizing: border-box;
  border: 1px solid {var("control-line")};
  border-radius: {var("r-pill")};
  background: {var("surface-3")};
  box-shadow: none;
  outline: none;
  cursor: inherit;
  transition: none;
}}
.allegro-switch-label .allegro-switch .rt-SwitchThumb {{
  width: 14px;
  height: 14px;
  left: 3px;
  border-radius: {var("r-pill")};
  background: {var("fg-subtle")};
  box-shadow: none;
  transform: none;
  transition: none;
}}
.allegro-switch[aria-checked="true"]:enabled::before {{
  border-color: {var("agent")};
  background: {var("agent-soft")};
}}
.allegro-switch-label .allegro-switch[aria-checked="true"] .rt-SwitchThumb {{
  transform: translateX(14px);
}}
.allegro-switch[aria-checked="true"]:enabled .rt-SwitchThumb {{ background: {var("agent")}; }}
.allegro-switch-label .allegro-switch:disabled {{ cursor: not-allowed; }}
.allegro-switch-label .allegro-switch:disabled::before {{ border-color: {var("line")}; }}
.allegro-control.allegro-select {{
  max-width: 100%;
  min-height: 34px;
  height: auto;
  gap: {var("v-8")} {var("sp-8")};
  padding: {var("v-7")} {var("sp-10")};
  border: 1px solid {var("control-line")};
  border-radius: {var("r-8")};
  background: {var("surface-2")};
  box-shadow: none;
  color: {var("fg")};
  font: {var("fs-13")}/1.4 {var("font")};
  cursor: pointer;
}}
.allegro-select .rt-SelectTriggerInner {{
  display: flex;
  align-items: center;
  gap: {var("v-8")} {var("sp-8")};
  white-space: normal;
  overflow-wrap: anywhere;
}}
.allegro-select .rt-SelectIcon, .allegro-popup .rt-SelectItemIndicator {{ display: none; }}
.allegro-select .rt-SelectTriggerInner > svg {{ flex: none; margin-left: auto; }}
.allegro-option svg {{ display: inline; margin-left: {var("sp-8")}; }}
.allegro-popup.rt-SelectContent {{
  animation: none;
  max-width: var(--radix-select-content-available-width);
  background: {var("surface")};
  border: 1px solid {var("control-line")};
  border-radius: {var("r-8")};
  box-shadow: {var("shadow")};
}}
.allegro-popup .allegro-option {{
  height: auto;
  min-height: 34px;
  border: none;
  color: {var("fg")};
  font: {var("fs-13")}/1.4 {var("font")};
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: pointer;
}}
.allegro-popup .allegro-option[data-highlighted] {{
  background: {var("hover")};
  color: {var("fg")};
}}
.allegro-popup .allegro-option:focus-visible {{
  outline: 2px solid {var("focus")};
  outline-offset: -2px;
}}
.allegro-popup .allegro-option svg, .allegro-select svg {{ color: inherit; }}
.allegro-slider-row {{
  width: 100%;
  display: flex;
  align-items: center;
  gap: {var("v-12")} {var("sp-12")};
  overflow-wrap: anywhere;
}}
.allegro-slider-row span {{
  font: {var("fs-13")}/1.4 {var("mono")};
  white-space: nowrap;
}}
.allegro-slider {{
  flex: 1;
  appearance: none;
  height: 28px;
  margin: 0;
  border: none;
  background: none;
  cursor: pointer;
  color: {var("voice")};
}}
.allegro-slider-ok {{ color: {var("ok")}; }}
{_RANGE_CSS}
.allegro-stepper {{
  display: inline-flex;
  align-items: center;
  border-radius: {var("r-8")};
  background: {var("surface-2")};
}}
.allegro-stepper span {{
  min-width: 3ch;
  text-align: center;
  font-variant-numeric: tabular-nums;
}}
.allegro-step {{
  display: inline-grid;
  place-items: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: none;
  border-radius: {var("r-7")};
  background: none;
  cursor: pointer;
}}
.allegro-step:enabled:hover {{ background: {var("hover")}; }}
.allegro-key {{
  padding: {var("v-3")} {var("sp-6")};
  border: 1px solid {var("line")};
  border-bottom-width: 2px;
  border-radius: {var("r-5")};
  background: {var("surface-2")};
  color: {var("fg-muted")};
  font: {var("fw-600")} {var("fs-11")}/1.4 {var("font")};
}}
.allegro-field {{
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  width: 100%;
  min-width: 0;
  gap: {var("v-6")} {var("sp-6")};
}}
.allegro-label-row, .allegro-hint {{
  display: flex;
  align-items: center;
  gap: {var("v-6")} {var("sp-6")};
  overflow-wrap: anywhere;
}}
.allegro-label-row {{ flex-wrap: wrap; }}
.allegro-label-row label {{
  font-size: {var("fs-12-5")};
  font-weight: {var("fw-600")};
  color: {var("fg-2")};
}}
.allegro-note {{
  margin-inline-start: auto;
  font-size: {var("fs-11-5")};
  color: {var("fg-subtle")};
}}
.allegro-hint, .allegro-error, .allegro-counter {{
  font-size: {var("fs-12")};
  color: {var("fg-subtle")};
  overflow-wrap: anywhere;
}}
.allegro-hint svg {{ flex: none; }}
.allegro-input-wrap {{ position: relative; }}
.allegro-input-wrap svg {{
  position: absolute;
  inset-inline-start: {var("sp-10")};
  top: 50%;
  transform: translateY(-50%);
  pointer-events: none;
  color: {var("fg-subtle")};
}}
.allegro-editor {{
  display: block;
  width: 100%;
  min-height: 34px;
  padding: {var("v-10")} {var("sp-12")};
  background: {var("code-bg")};
  color: {var("fg-2")};
  border-radius: {var("r-9")};
  font: {var("fs-12-5")}/1.6 {var("mono")};
}}
textarea.allegro-editor {{
  field-sizing: content;
  resize: none;
  overflow-y: auto;
  white-space: pre-wrap;
}}
.allegro-prose {{ font: {var("fs-13")}/1.5 {var("font")}; }}
.allegro-input {{
  padding: {var("v-7")} {var("sp-10")};
  border-radius: {var("r-8")};
  background: {var("surface-2")};
  color: {var("fg")};
  font: {var("fs-13")}/1.4 {var("font")};
}}
.allegro-input-wrap svg + .allegro-input {{ padding-inline-start: 32px; }}
.allegro-counter {{ font-variant-numeric: tabular-nums; }}
.allegro-counter[data-state="warning"] {{ color: {var("warn-ink")}; }}
.allegro-counter[data-state="overflow"], .allegro-error {{ color: {var("danger-ink")}; }}
.allegro-editor[aria-invalid="true"] {{ border-color: {var("danger")}; }}
.allegro-toast-region {{
  position: fixed;
  z-index: 100;
  inset: auto {var("sp-12")} {var("sp-24")};
  display: flex;
  justify-content: center;
  pointer-events: none;
}}
.allegro-toast {{
  box-sizing: border-box;
  max-width: 620px;
  min-width: 0;
  padding: {var("v-12")} {var("sp-16")};
  border-radius: {var("r-10")};
  background: {var("fg")};
  color: {var("bg")};
  font: {var("fw-600")} {var("fs-13")}/1.5 {var("font")};
  overflow-wrap: anywhere;
  pointer-events: auto;
  animation: allegro-toast-in 0.25s ease-out both;
}}
@keyframes allegro-toast-in {{
  from {{ opacity: 0; transform: translateY({var("sp-8")}); }}
  to {{ opacity: 1; transform: translateY(0); }}
}}
.allegro-stepper:has(.allegro-step:disabled):not(:has(.allegro-step:enabled)),
.allegro-control:disabled,
.allegro-control[aria-disabled="true"] {{
  background: {var("surface-3")};
  color: {var("fg-subtle")};
  border: 1px solid {var("line")};
  box-shadow: none;
  opacity: 1;
  cursor: not-allowed;
}}
.allegro-switch-label:has(:disabled), .allegro-slider-row:has(:disabled) {{
  color: {var("fg-subtle")};
  cursor: not-allowed;
}}
.allegro-select:disabled .allegro-chip {{
  color: inherit;
  background: none;
  border-color: {var("line")};
}}
@media (forced-colors: active) {{
  .allegro-control:focus-visible, .allegro-popup .allegro-option:focus-visible {{
    outline-color: Highlight;
  }}
  .allegro-button {{ border: 1px solid ButtonText; }}
  .allegro-segment[aria-pressed="true"] {{ border: 2px solid Highlight; }}
  .allegro-tabs .allegro-tab[aria-selected="true"]::after {{
    border-bottom: 2px solid Highlight;
  }}
  .allegro-switch-label .allegro-switch .rt-SwitchThumb {{
    box-sizing: border-box;
    border: 7px solid ButtonText;
  }}
  .allegro-slider {{ appearance: auto; }}
  .allegro-toast, .allegro-tooltip {{ border: 1px solid CanvasText; }}
}}
"""


def control_styles() -> rx.Component:
    """Mount once per page that uses shared controls."""
    return cast(rx.Component, rx.el.style(CONTROL_CSS, data_testid="control-styles"))
