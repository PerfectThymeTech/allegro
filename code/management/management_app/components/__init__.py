"""Shared Console component factories for use by page owners."""

from .control_fields import byte_counter, field, text_input, textarea
from .control_selection import Choice, segmented, select_trigger, slider, switch, tabs
from .control_styles import control_styles as shared_control_styles
from .controls import button, chip, count_badge, icon_button, status_dot

__all__ = [
    "Choice",
    "button",
    "byte_counter",
    "chip",
    "count_badge",
    "field",
    "icon_button",
    "segmented",
    "select_trigger",
    "shared_control_styles",
    "slider",
    "status_dot",
    "switch",
    "tabs",
    "text_input",
    "textarea",
]
