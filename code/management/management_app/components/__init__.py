"""Shared Console display primitives for page and component authors."""

from management_app.components.display import MeterSegment, meter
from management_app.components.icons import IconName, fallback_icon, icon, icon_tile

__all__ = ["IconName", "MeterSegment", "fallback_icon", "icon", "icon_tile", "meter"]
