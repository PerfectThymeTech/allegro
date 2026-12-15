"""Shared Console component factories for use by page owners."""

from .control_fields import byte_counter, field, text_input, textarea
from .control_selection import Choice, segmented, select_trigger, slider, stepper, switch, tabs
from .control_styles import control_styles as shared_control_styles
from .control_toast import toast_region
from .controls import button, chip, count_badge, icon_button, key_hint, status_dot

__all__ = [
    "Choice",
    "button",
    "byte_counter",
    "chip",
    "count_badge",
    "field",
    "icon_button",
    "key_hint",
    "segmented",
    "select_trigger",
    "shared_control_styles",
    "slider",
    "status_dot",
    "stepper",
    "switch",
    "tabs",
    "text_input",
    "textarea",
    "toast_region",
]
